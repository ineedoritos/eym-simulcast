"""Módulo de ingesta de archivos (PDF/imágenes) y scraping de URLs web (/ingestar).

Reutiliza las etapas del pipeline de Escena A (10_extraer → 20_segmentar →
30_ejercicios → 40_indexar → 50_calidad) sobre ``data/`` sin modificar nunca
``EYM-20261216T210421Z-1-001/EYM/``.
"""
from __future__ import annotations

import hashlib
import importlib.util
import ipaddress
import re
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
import pymupdf
from bs4 import BeautifulSoup, Tag
from PIL import Image

from backend.db import abrir_bd, actualizar_ingest_run
from pipeline.comun import (
    CONTENT_DIR,
    EXTRACTED_DIR,
    RAW_DIR,
    REPO_ROOT,
    UNITS_DIR,
    escribir_json,
    escribir_texto,
    sha256_texto,
    slugify,
)

# Cargar módulos del pipeline con nombre numérico
def _cargar_modulo(nombre: str, archivo: str) -> Any:
    ruta = Path(__file__).resolve().parent.parent / "pipeline" / archivo
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_mod_extraer = _cargar_modulo("_eym_extraer", "10_extraer.py")
_mod_segmentar = _cargar_modulo("_eym_segmentar", "20_segmentar.py")
_mod_ejercicios = _cargar_modulo("_eym_ejercicios", "30_ejercicios.py")
_mod_indexar = _cargar_modulo("_eym_indexar_ing", "40_indexar.py")
_mod_calidad = _cargar_modulo("_eym_calidad", "50_calidad.py")

EXTENSIONES_PERMITIDAS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_FILE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_HTML_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_LIBRO_PAGINAS_SYNC = 100
MAX_IMAGENES_WEB = 15

GRUPO_POR_KIND = {
    "libro": "libros",
    "presentacion": "presentaciones",
    "clase": "clases",
    "guia_lab": "guias_lab",
    "rubrica": "rubricas",
    "discusion": "discusiones",
    "repaso": "repasos",
    "evaluacion": "evaluaciones",
    "imagen": "imagenes",
    "recurso_web": "web",
    "leccion": "manual",
}


def validar_url_publica(url: str) -> str:
    """Valida que la URL use http/https y no apunte a direcciones privadas/loopback."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL inválida: debe usar http:// o https:// con host válido.")
    host = (parsed.hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        raise ValueError("No se permite scrapear hosts locales.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("No se permite scrapear direcciones IP privadas o reservadas.")
    except ValueError as exc:
        if "privadas" in str(exc) or "locales" in str(exc):
            raise
        # Es un dominio; verificar si resuelve solo en caso necesario (no bloquear tests mockeados)
        try:
            infos = socket.getaddrinfo(host, None)
            for info in infos:
                addr = ipaddress.ip_address(info[4][0])
                if addr.is_private or addr.is_loopback or addr.is_link_local:
                    raise ValueError("El dominio resuelve a una red privada no permitida.")
        except socket.gaierror:
            pass
    return url.strip()


def _asegurar_dentro_de(ruta: Path, base: Path) -> Path:
    resuelta = ruta.resolve()
    base_res = base.resolve()
    try:
        resuelta.relative_to(base_res)
    except ValueError as exc:
        raise ValueError("Ruta fuera del directorio permitido.") from exc
    return resuelta


def _html_a_markdown(
    soup: BeautifulSoup,
    base_url: str,
    slug: str,
    images_dir: Path,
    *,
    descargar_imagenes: bool = True,
    http_client: httpx.Client | None = None,
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Convierte el contenido principal de un HTML en Markdown limpio y descarga imágenes."""
    for etiqueta in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "iframe"]):
        etiqueta.decompose()

    principal = soup.find("article") or soup.find("main") or soup.body or soup
    bloques: list[str] = []
    figuras: list[dict[str, Any]] = []
    img_idx = 0

    def _descargar_img(src: str, alt: str) -> str | None:
        nonlocal img_idx
        if not descargar_imagenes or img_idx >= MAX_IMAGENES_WEB:
            return None
        abs_url = urljoin(base_url, src)
        if not abs_url.startswith(("http://", "https://")):
            return None
        try:
            cliente = http_client
            if cliente is None:
                with httpx.Client(timeout=10.0, follow_redirects=True) as c:
                    resp = c.get(abs_url)
            else:
                resp = cliente.get(abs_url)
            if resp.status_code != 200 or len(resp.content) > 5 * 1024 * 1024:
                return None
            ctype = resp.headers.get("content-type", "").lower()
            if "image/" not in ctype:
                return None
            ext = ".png"
            if "jpeg" in ctype or "jpg" in ctype:
                ext = ".jpg"
            elif "webp" in ctype:
                ext = ".webp"
            elif "gif" in ctype:
                ext = ".gif"
            img_idx += 1
            digest = hashlib.sha256(resp.content).hexdigest()[:10]
            nombre = f"p0001_web{img_idx:02d}_{digest}{ext}"
            images_dir.mkdir(parents=True, exist_ok=True)
            destino = _asegurar_dentro_de(images_dir / nombre, images_dir)
            destino.write_bytes(resp.content)
            w, h = 0, 0
            try:
                with Image.open(destino) as im:
                    w, h = im.size
            except Exception:
                pass
            fig_id = f"{slug}:fig:1:{img_idx}"
            url_local = f"/media/{slug}/images/{nombre}"
            figuras.append(
                {
                    "id": fig_id,
                    "doc": slug,
                    "page": 1,
                    "file": f"images/{nombre}",
                    "url": url_local,
                    "kind": "raster",
                    "caption": alt.strip(),
                    "caption_inferido": not bool(alt.strip()),
                    "bbox": [0.0, 0.0, 0.0, 0.0],
                    "width": w,
                    "height": h,
                }
            )
            return url_local
        except Exception:
            return None

    elementos = principal.find_all(
        ["h1", "h2", "h3", "h4", "p", "ul", "ol", "pre", "blockquote", "table", "img"],
        recursive=True,
    )
    vistos: set[int] = set()
    for el in elementos:
        if not isinstance(el, Tag):
            continue
        if any(id(anc) in vistos for anc in el.parents):
            continue
        tag = el.name.lower()
        if tag in ("h1", "h2", "h3", "h4"):
            txt = el.get_text(" ", strip=True)
            if txt:
                nivel = min(int(tag[1]), 3)
                bloques.append(f"{'#' * max(2, nivel)} {txt}")
            vistos.add(id(el))
        elif tag == "p":
            txt = el.get_text(" ", strip=True)
            if txt:
                bloques.append(txt)
            for im in el.find_all("img"):
                src = im.get("src")
                if src:
                    url_loc = _descargar_img(str(src), str(im.get("alt") or ""))
                    if url_loc:
                        bloques.append(f"![{str(im.get('alt') or '').strip()}]({url_loc})")
            vistos.add(id(el))
        elif tag in ("ul", "ol"):
            items = []
            for i, li in enumerate(el.find_all("li", recursive=False), start=1):
                t = li.get_text(" ", strip=True)
                if t:
                    pref = f"{i}." if tag == "ol" else "-"
                    items.append(f"{pref} {t}")
            if items:
                bloques.append("\n".join(items))
            vistos.add(id(el))
        elif tag == "pre":
            code = el.get_text("\n", strip=True)
            if code:
                bloques.append(f"```\n{code}\n```")
            vistos.add(id(el))
        elif tag == "blockquote":
            txt = el.get_text(" ", strip=True)
            if txt:
                bloques.append("> " + txt)
            vistos.add(id(el))
        elif tag == "table":
            filas_md: list[str] = []
            for r_idx, tr in enumerate(el.find_all("tr")):
                celdas = [c.get_text(" ", strip=True).replace("|", "\\|") for c in tr.find_all(["th", "td"])]
                if not celdas:
                    continue
                filas_md.append("| " + " | ".join(celdas) + " |")
                if r_idx == 0:
                    filas_md.append("| " + " | ".join("---" for _ in celdas) + " |")
            if filas_md:
                bloques.append("\n".join(filas_md))
            vistos.add(id(el))
        elif tag == "img":
            src = el.get("src")
            if src:
                url_loc = _descargar_img(str(src), str(el.get("alt") or ""))
                if url_loc:
                    bloques.append(f"![{str(el.get('alt') or '').strip()}]({url_loc})")
            vistos.add(id(el))

    md = "\n\n".join(bloques).strip()
    if not md:
        md = principal.get_text("\n", strip=True)
    # Normalizar delimitadores LaTeX comunes \(...\) y \[...\] a $ y $$
    md = re.sub(r"\\\[(.+?)\\\]", r"$$\1$$", md, flags=re.DOTALL)
    md = re.sub(r"\\\((.+?)\\\)", r"$\1$", md, flags=re.DOTALL)
    return md, figuras, []


def procesar_archivo_ingesta(
    *,
    run_id: int,
    slug: str,
    raw_path: Path,
    kind: str,
    title: str,
    digest: str,
    db_path: Path,
    collection: str = "general",
    extracted_dir: Path = EXTRACTED_DIR,
    units_dir: Path = UNITS_DIR,
    content_dir: Path = CONTENT_DIR,
    repo_root: Path = REPO_ROOT,
) -> None:
    """Ejecuta el pipeline completo sobre un archivo subido (PDF o imagen)."""
    conn = abrir_bd(db_path)
    try:
        ext = raw_path.suffix.lower()
        actualizar_ingest_run(conn, run_id, status="extrayendo", stage="extrayendo", slug=slug)

        carpeta_ext = extracted_dir / slug
        carpeta_ext.mkdir(parents=True, exist_ok=True)
        images_dir = carpeta_ext / "images"
        images_dir.mkdir(parents=True, exist_ok=True)

        pages_count = 1
        doc_meta: dict[str, Any] = {
            "slug": slug,
            "collection": collection,
            "kind": kind,
            "title": title,
            "source_path": raw_path.as_posix(),
            "raw_path": raw_path.as_posix(),
            "sha256": digest,
            "clase": "imagen" if ext != ".pdf" else "digital_texto",
            "nivel": 0,
            "estado": "extrayendo",
        }

        if ext == ".pdf":
            with pymupdf.open(str(raw_path)) as pdf:
                pages_count = pdf.page_count
            doc_meta["pages"] = pages_count

            if pages_count > MAX_LIBRO_PAGINAS_SYNC:
                # Registrar libro largo sin saturar RAM/CPU en la petición web
                doc_meta["estado"] = "pendiente"
                ahora = datetime.now(timezone.utc).isoformat()
                with conn:
                    conn.execute(
                        """
                        INSERT INTO documents (
                            slug, collection, kind, title, source_path, raw_path, sha256,
                            pages, clase, nivel, estado, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'digital_texto', '0', 'pendiente', ?)
                        ON CONFLICT(slug) DO UPDATE SET
                            collection = excluded.collection,
                            title = excluded.title,
                            pages = excluded.pages,
                            updated_at = excluded.updated_at
                        """,
                        (slug, collection, kind, title, raw_path.as_posix(), raw_path.as_posix(), digest, pages_count, ahora),
                    )
                actualizar_ingest_run(
                    conn,
                    run_id,
                    status="revisar",
                    stage="libro_largo",
                    slug=slug,
                    pages_count=pages_count,
                    message=(
                        f"Libro largo ({pages_count} págs > {MAX_LIBRO_PAGINAS_SYNC}). "
                        f"Guardado en {raw_path.name}; ejecuta desde CLI: "
                        f"python pipeline/10_extraer.py --doc {slug}"
                    ),
                    terminado=True,
                )
                return

            # Extraer nivel 0 usando el extractor oficial del pipeline
            _mod_extraer.extraer_documento_nivel0(
                doc_meta,
                extracted_root=extracted_dir,
                repo_root=repo_root,
                forzar=True,
                estrategia="nivel0",
            )
        else:
            # Imagen PNG/JPEG
            nombre_img = f"p0001_img01_{digest[:10]}{ext}"
            destino_img = _asegurar_dentro_de(images_dir / nombre_img, images_dir)
            destino_img.write_bytes(raw_path.read_bytes())
            w, h = 0, 0
            try:
                with Image.open(destino_img) as im:
                    w, h = im.size
            except Exception:
                pass
            figuras = [
                {
                    "id": f"{slug}:fig:1:1",
                    "doc": slug,
                    "page": 1,
                    "file": f"images/{nombre_img}",
                    "url": f"/media/{slug}/images/{nombre_img}",
                    "kind": "pagina_completa",
                    "caption": title,
                    "caption_inferido": False,
                    "bbox": [0.0, 0.0, float(w), float(h)],
                    "width": w,
                    "height": h,
                }
            ]
            escribir_json(carpeta_ext / "figures.json", figuras)
            escribir_texto(
                carpeta_ext / "doc.md",
                f"<!-- page: 1 -->\n\n![{title}](/media/{slug}/images/{nombre_img})\n",
            )
            escribir_json(
                carpeta_ext / "state.json",
                {
                    "slug": slug,
                    "hash": digest,
                    "extractor_version": "web-image-0.1",
                    "estado": "extraido",
                    "pages": {"1": {"nivel": 0, "estado": "revisar", "chars": 0, "needs_formula": False}},
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            doc_meta["pages"] = 1

        # Segmentación
        actualizar_ingest_run(
            conn, run_id, status="segmentando", stage="segmentando", slug=slug, pages_count=pages_count
        )
        manifiesto = _mod_segmentar.segmentar_documento(
            slug,
            doc_meta=doc_meta,
            extracted_dir=extracted_dir,
            units_dir=units_dir,
            repo_root=repo_root,
        )

        # Ejercicios
        conjunto = _mod_ejercicios.extraer_ejercicios_documento(
            slug,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=repo_root,
        )

        # Indexación
        actualizar_ingest_run(
            conn,
            run_id,
            status="indexando",
            stage="indexando",
            slug=slug,
            pages_count=pages_count,
            units_count=len(manifiesto.units),
            exercises_count=len(conjunto.ejercicios),
        )
        res_idx = _mod_indexar.indexar_documento(
            conn,
            slug,
            doc_meta=doc_meta,
            extracted_dir=extracted_dir,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=repo_root,
        )

        # Calidad
        rep_calidad = _mod_calidad.evaluar_documento(
            slug,
            doc_meta=doc_meta,
            extracted_dir=extracted_dir,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=repo_root,
        )
        estado_final = "ok" if rep_calidad["ok"] else "revisar"
        msg = (
            f"Listo: {res_idx['units']} unidades, {res_idx['exercises']} ejercicios."
            if rep_calidad["ok"]
            else f"Indexado con avisos de calidad: {'; '.join(rep_calidad['errores_graves'][:2])}"
        )
        actualizar_ingest_run(
            conn,
            run_id,
            status=estado_final,
            stage="completado",
            slug=slug,
            pages_count=pages_count,
            units_count=res_idx["units"],
            exercises_count=res_idx["exercises"],
            message=msg,
            terminado=True,
        )
    except Exception as exc:
        actualizar_ingest_run(
            conn,
            run_id,
            status="error",
            stage="error",
            slug=slug,
            message=str(exc),
            terminado=True,
        )
    finally:
        conn.close()


def procesar_url_ingesta(
    *,
    run_id: int,
    url: str,
    kind: str,
    title: str | None,
    db_path: Path,
    collection: str = "recursos-web",
    extracted_dir: Path = EXTRACTED_DIR,
    units_dir: Path = UNITS_DIR,
    content_dir: Path = CONTENT_DIR,
    repo_root: Path = REPO_ROOT,
    html_override: str | None = None,
    descargar_imagenes: bool = True,
) -> dict[str, Any]:
    """Descarga una URL HTML pública, convierte a Markdown+LaTeX e indexa en SQLite."""
    conn = abrir_bd(db_path)
    slug = ""
    try:
        url_limpia = validar_url_publica(url)
        actualizar_ingest_run(conn, run_id, status="extrayendo", stage="descargando_url")

        if html_override is not None:
            html_texto = html_override
        else:
            with httpx.Client(
                timeout=15.0,
                follow_redirects=True,
                headers={"User-Agent": "EYM-SIMULCAST/0.1 (local-study-tool)"},
            ) as client:
                resp = client.get(url_limpia)
                resp.raise_for_status()
                if len(resp.content) > MAX_HTML_BYTES:
                    raise ValueError(f"La página supera el límite de {MAX_HTML_BYTES // (1024*1024)} MB.")
                html_texto = resp.text

        soup = BeautifulSoup(html_texto, "html.parser")
        titulo_detectado = (
            title.strip()
            if title and title.strip()
            else (soup.title.get_text(" ", strip=True) if soup.title else urlparse(url_limpia).netloc)
        )
        slug = slugify(f"web-{titulo_detectado}")[:60] or f"web-{sha256_texto(url_limpia)[:10]}"
        carpeta_ext = extracted_dir / slug
        images_dir = carpeta_ext / "images"
        carpeta_ext.mkdir(parents=True, exist_ok=True)

        md_cuerpo, figuras, _ = _html_a_markdown(
            soup,
            url_limpia,
            slug,
            images_dir,
            descargar_imagenes=descargar_imagenes,
        )
        capturado_en = datetime.now(timezone.utc).isoformat()
        doc_md = (
            f"<!-- page: 1 -->\n"
            f"> Fuente web: {url_limpia} · Capturado: {capturado_en}\n\n"
            f"{md_cuerpo}\n"
        )
        digest = sha256_texto(doc_md)
        escribir_texto(carpeta_ext / "doc.md", doc_md)
        escribir_json(carpeta_ext / "figures.json", figuras)
        escribir_json(
            carpeta_ext / "state.json",
            {
                "slug": slug,
                "hash": digest,
                "extractor_version": "web-scraper-0.1",
                "estado": "extraido",
                "source_url": url_limpia,
                "captured_at": capturado_en,
                "pages": {"1": {"nivel": 0, "estado": "ok", "chars": len(md_cuerpo), "needs_formula": False}},
                "updated_at": capturado_en,
            },
        )

        doc_meta = {
            "slug": slug,
            "collection": collection,
            "kind": kind,
            "title": titulo_detectado,
            "source_path": url_limpia,
            "raw_path": "",
            "sha256": digest,
            "pages": 1,
            "clase": "web",
            "nivel": 0,
            "estado": "extraido",
            "source_url": url_limpia,
        }

        actualizar_ingest_run(conn, run_id, status="segmentando", stage="segmentando", slug=slug, pages_count=1)
        manifiesto = _mod_segmentar.segmentar_documento(
            slug,
            doc_meta=doc_meta,
            extracted_dir=extracted_dir,
            units_dir=units_dir,
            repo_root=repo_root,
        )
        conjunto = _mod_ejercicios.extraer_ejercicios_documento(
            slug,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=repo_root,
        )
        actualizar_ingest_run(
            conn,
            run_id,
            status="indexando",
            stage="indexando",
            slug=slug,
            pages_count=1,
            units_count=len(manifiesto.units),
            exercises_count=len(conjunto.ejercicios),
        )
        res_idx = _mod_indexar.indexar_documento(
            conn,
            slug,
            doc_meta=doc_meta,
            extracted_dir=extracted_dir,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=repo_root,
        )
        actualizar_ingest_run(
            conn,
            run_id,
            status="ok",
            stage="completado",
            slug=slug,
            pages_count=1,
            units_count=res_idx["units"],
            exercises_count=res_idx["exercises"],
            message=f"URL scrapeada e indexada: {res_idx['units']} unidades, {len(figuras)} figuras.",
            terminado=True,
        )
        return {"slug": slug, "units": res_idx["units"], "figures": len(figuras)}
    except Exception as exc:
        actualizar_ingest_run(
            conn,
            run_id,
            status="error",
            stage="error",
            slug=slug or None,
            message=str(exc),
            terminado=True,
        )
        return {"slug": slug, "error": str(exc)}
    finally:
        conn.close()
