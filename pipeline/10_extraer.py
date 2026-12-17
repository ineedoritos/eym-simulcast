#!/usr/bin/env python3
"""Etapas 1 y 2 del pipeline: normalización a data/raw/ y extracción nivel 0.

Normaliza los documentos canónicos del catálogo en ``data/raw/`` (sin modificar
los originales) y extrae documentos ``digital_texto`` con PyMuPDF/PyMuPDF4LLM:
Markdown por página (``<!-- page: N -->``), figuras raster y vectoriales con
filtro de iconos (< 120x120 px) y detección de pie, bandera ``needs_formula``,
``state.json`` por página y caché por hash + versión del extractor.

Uso:
    python pipeline/10_extraer.py --doc discusion-01
    python pipeline/10_extraer.py --solo-pendientes --tipo guia_lab
    python pipeline/10_extraer.py --solo-normalizar
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import io
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf
import pymupdf4llm
from markitdown import MarkItDown

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CATALOGO_PATH,
    EXTRACTED_DIR,
    REPO_ROOT,
    escribir_json,
    escribir_texto,
    leer_json,
    normalizar_catalogo,
    normalizar_documento,
    resolver_ruta,
)

EXTRACTOR_VERSION = "0.2.0-nivel0-markitdown"
MIN_FIGURA_PX = 120
VECTOR_DPI = 150
VECTOR_MARGEN_AGRUPAR = 20.0
VECTOR_MIN_TRAZOS = 4
VECTOR_MIN_ANCHO_PT = 60.0
VECTOR_MIN_ALTO_PT = 45.0

CAPTION_RE = re.compile(
    r"^\s*(figura|fig\.?|tabla|gr[áa]fico|diagrama|esquema)\s*\d*",
    re.IGNORECASE,
)
FORMULA_SIMBOLOS_RE = re.compile(r"[∫∬∮∑∏√∂∇∆∈∞≈≠≤≥±⇒→αβγθλμ\u00b5ερστφωΩ]")
FUENTES_MATEMATICAS_RE = re.compile(
    r"(symbol|cambria\s*math|cmex|cmsy|cmmi|msam|msbm|mt\s*extra|stix|latinmodern-math)",
    re.IGNORECASE,
)
SALTOS_MULTIPLES_RE = re.compile(r"\n{3,}")
ESPACIOS_LINEA_RE = re.compile(r"[ \t]+")
TABLA_MD_RE = re.compile(r"^\s*\|.+\|\s*\n\s*\|[\s:|-]+\|", re.MULTILINE)


def _limpiar_texto_md(texto: str) -> str:
    """Normaliza saltos de línea sin alterar el contenido Markdown."""
    limpio = texto.replace("\r\n", "\n").replace("\r", "\n").strip()
    return SALTOS_MULTIPLES_RE.sub("\n\n", limpio)


def detectar_needs_formula(page: pymupdf.Page, texto: str) -> bool:
    """Indica si la página contiene símbolos o fuentes matemáticas."""
    if FORMULA_SIMBOLOS_RE.search(texto):
        return True
    for fuente in page.get_fonts(full=False):
        nombre_fuente = fuente[3] if len(fuente) > 3 else ""
        if nombre_fuente and FUENTES_MATEMATICAS_RE.search(nombre_fuente):
            return True
    return False


def _tiene_tablas_pagina(
    page: pymupdf.Page, texto_md: str, kind: str = ""
) -> bool:
    """Detecta si una página contiene tablas para delegarla a MarkItDown."""
    if kind == "rubrica":
        return True
    if TABLA_MD_RE.search(texto_md):
        return True
    try:
        tablas = page.find_tables()
        if tablas and len(tablas.tables) > 0:
            return True
    except Exception:
        pass
    return False


def extraer_pagina_con_markitdown(
    pdf_doc: pymupdf.Document,
    page_index: int,
    *,
    markitdown_client: MarkItDown | None = None,
) -> str | None:
    """Extrae una página PDF individual usando Microsoft MarkItDown."""
    single_doc = pymupdf.open()
    try:
        single_doc.insert_pdf(pdf_doc, from_page=page_index, to_page=page_index)
        pdf_bytes = single_doc.tobytes()
    finally:
        single_doc.close()

    cliente = markitdown_client or MarkItDown()
    try:
        resultado = cliente.convert_stream(
            io.BytesIO(pdf_bytes), file_extension=".pdf"
        )
        texto = getattr(resultado, "text_content", "")
        if isinstance(texto, str) and texto.strip():
            return _limpiar_texto_md(texto)
    except Exception:
        return None
    return None


def extraer_texto_nivel0(
    pdf_doc: pymupdf.Document,
    page: pymupdf.Page,
    page_index: int,
    *,
    kind: str = "",
    markitdown_client: MarkItDown | None = None,
) -> tuple[str, str, str]:
    """Extrae Markdown de una página en nivel 0 (usando MarkItDown si hay tablas).

    Devuelve ``(markdown, estado_pagina, table_extractor)``.
    """
    texto_base = ""
    estado_base = "revisar"
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            chunks = pymupdf4llm.to_markdown(
                pdf_doc,
                pages=[page_index],
                page_chunks=True,
                write_images=False,
                show_progress=False,
                use_ocr=False,
            )
        if isinstance(chunks, list) and chunks:
            texto = chunks[0].get("text", "")
            if isinstance(texto, str):
                texto_base = _limpiar_texto_md(texto)
                estado_base = "ok"
    except Exception:
        pass

    if estado_base != "ok":
        bloques = page.get_text("blocks")
        bloques_texto = [
            b for b in bloques if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()
        ]
        bloques_texto.sort(key=lambda b: (round(float(b[1]), 1), round(float(b[0]), 1)))
        partes = [str(b[4]).strip() for b in bloques_texto]
        texto_base = _limpiar_texto_md("\n\n".join(partes))

    if _tiene_tablas_pagina(page, texto_base, kind):
        texto_mk = extraer_pagina_con_markitdown(
            pdf_doc, page_index, markitdown_client=markitdown_client
        )
        if texto_mk:
            return texto_mk, "ok", "markitdown"

    return texto_base, estado_base, "none"


def _bloques_texto_pagina(page: pymupdf.Page) -> list[tuple[pymupdf.Rect, str]]:
    """Devuelve lista de ``(Rect, texto)`` de los bloques de texto de la página."""
    resultado: list[tuple[pymupdf.Rect, str]] = []
    for b in page.get_text("blocks"):
        if len(b) >= 7 and b[6] == 0:
            texto = ESPACIOS_LINEA_RE.sub(" ", str(b[4]).replace("\n", " ")).strip()
            if texto:
                resultado.append((pymupdf.Rect(b[0], b[1], b[2], b[3]), texto))
    return resultado


def buscar_pie_figura(
    bloques_texto: list[tuple[pymupdf.Rect, str]], fig_rect: pymupdf.Rect
) -> tuple[str, bool]:
    """Busca el pie explícito más cercano a ``fig_rect``.

    Si no encuentra un pie explícito (``Figura ...``, ``Tabla ...``, etc.),
    devuelve ``("", True)`` para no inventar texto.
    """
    candidatos: list[tuple[float, str]] = []
    for rect_txt, texto in bloques_texto:
        if not CAPTION_RE.match(texto):
            continue
        solape_x = min(rect_txt.x1, fig_rect.x1) - max(rect_txt.x0, fig_rect.x0)
        if solape_x < -30.0:
            continue
        dist_abajo = rect_txt.y0 - fig_rect.y1
        dist_arriba = fig_rect.y0 - rect_txt.y1
        if -8.0 <= dist_abajo <= 70.0:
            candidatos.append((abs(dist_abajo), texto))
        elif -8.0 <= dist_arriba <= 50.0:
            candidatos.append((abs(dist_arriba) + 10.0, texto))

    if not candidatos:
        return "", True
    candidatos.sort(key=lambda item: item[0])
    return candidatos[0][1], False


def _registrar_imagen_unica(
    png_bytes: bytes,
    nombre_base: str,
    images_dir: Path,
    hashes_guardados: dict[str, str],
) -> str:
    """Guarda ``png_bytes`` solo si su MD5 corto no fue guardado antes."""
    digest = hashlib.md5(png_bytes).hexdigest()[:10]
    if digest in hashes_guardados:
        return hashes_guardados[digest]
    rel_file = f"images/{nombre_base}_{digest}.png"
    destino = images_dir.parent / rel_file
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(png_bytes)
    hashes_guardados[digest] = rel_file
    return rel_file


def _construir_registro_figura(
    *,
    slug: str,
    page_num: int,
    orden: int,
    rel_file: str,
    kind: str,
    caption: str,
    caption_inferido: bool,
    bbox: pymupdf.Rect,
    width: int,
    height: int,
) -> dict[str, Any]:
    """Construye el diccionario de figura conforme a ``esquema-contenido.md``."""
    return {
        "id": f"{slug}:fig:{page_num}:{orden}",
        "doc": slug,
        "page": page_num,
        "file": rel_file,
        "url": f"/media/{slug}/{rel_file}",
        "kind": kind,
        "caption": caption,
        "caption_inferido": caption_inferido,
        "bbox": [
            round(float(bbox.x0), 2),
            round(float(bbox.y0), 2),
            round(float(bbox.x1), 2),
            round(float(bbox.y1), 2),
        ],
        "width": int(width),
        "height": int(height),
    }


def extraer_figuras_raster(
    pdf_doc: pymupdf.Document,
    page: pymupdf.Page,
    page_num: int,
    slug: str,
    images_dir: Path,
    bloques_texto: list[tuple[pymupdf.Rect, str]],
    hashes_guardados: dict[str, str],
) -> list[dict[str, Any]]:
    """Extrae imágenes raster de ``page``, filtrando iconos < 120x120 px."""
    figuras: list[dict[str, Any]] = []
    seen_xrefs: set[int] = set()
    img_idx = 0

    for img_info in page.get_images(full=True):
        xref = int(img_info[0])
        smask = int(img_info[1])
        width = int(img_info[2])
        height = int(img_info[3])
        if xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)
        if width < MIN_FIGURA_PX or height < MIN_FIGURA_PX:
            continue

        pix: pymupdf.Pixmap | None = None
        try:
            base_pix = pymupdf.Pixmap(pdf_doc, xref)
            if smask > 0:
                mask_pix = pymupdf.Pixmap(pdf_doc, smask)
                pix = pymupdf.Pixmap(base_pix, mask_pix)
            else:
                pix = base_pix
            if pix.colorspace is not None and pix.colorspace.n > 3:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            elif pix.n - pix.alpha > 3:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            if pix.width < MIN_FIGURA_PX or pix.height < MIN_FIGURA_PX:
                continue
            png_bytes = pix.tobytes("png")
            real_w, real_h = pix.width, pix.height
        except Exception:
            continue

        rects = page.get_image_rects(xref)
        bbox = rects[0] if rects else pymupdf.Rect(0.0, 0.0, float(real_w), float(real_h))
        img_idx += 1
        rel_file = _registrar_imagen_unica(
            png_bytes, f"p{page_num:04d}_img{img_idx:02d}", images_dir, hashes_guardados
        )
        caption, caption_inferido = buscar_pie_figura(bloques_texto, bbox)
        figuras.append(
            _construir_registro_figura(
                slug=slug,
                page_num=page_num,
                orden=img_idx,
                rel_file=rel_file,
                kind="raster",
                caption=caption,
                caption_inferido=caption_inferido,
                bbox=bbox,
                width=real_w,
                height=real_h,
            )
        )
    return figuras


def agrupar_rectangulos_vectoriales(
    rects: list[pymupdf.Rect], margen: float = VECTOR_MARGEN_AGRUPAR
) -> list[pymupdf.Rect]:
    """Agrupa rectángulos cercanos de dibujos vectoriales por cierre transitivo."""
    grupos = [pymupdf.Rect(r) for r in rects]
    cambio = True
    while cambio:
        cambio = False
        nuevos: list[pymupdf.Rect] = []
        usados = [False] * len(grupos)
        for i, base in enumerate(grupos):
            if usados[i]:
                continue
            actual = pymupdf.Rect(base)
            usados[i] = True
            for j in range(i + 1, len(grupos)):
                if usados[j]:
                    continue
                expandido = pymupdf.Rect(
                    actual.x0 - margen,
                    actual.y0 - margen,
                    actual.x1 + margen,
                    actual.y1 + margen,
                )
                if expandido.intersects(grupos[j]):
                    actual.include_rect(grupos[j])
                    usados[j] = True
                    cambio = True
            nuevos.append(actual)
        grupos = nuevos
    return grupos


def _solape_relativo(a: pymupdf.Rect, b: pymupdf.Rect) -> float:
    """Proporción del área de ``a`` cubierta por ``b``."""
    area_a = a.get_area()
    if area_a <= 0:
        return 0.0
    inter = a & b
    if inter.is_empty:
        return 0.0
    return inter.get_area() / area_a


def extraer_figuras_vectoriales(
    page: pymupdf.Page,
    page_num: int,
    slug: str,
    images_dir: Path,
    bloques_texto: list[tuple[pymupdf.Rect, str]],
    figuras_raster: list[dict[str, Any]],
    hashes_guardados: dict[str, str],
    orden_inicial: int,
) -> list[dict[str, Any]]:
    """Agrupa dibujos vectoriales relevantes y los renderiza como PNG."""
    page_rect = page.rect
    page_area = page_rect.get_area() or 1.0
    rects_con_peso: list[tuple[pymupdf.Rect, int]] = []
    total_trazos = 0
    for drawing in page.get_drawings():
        r = drawing.get("rect")
        if r is None:
            continue
        rect = pymupdf.Rect(r) & page_rect
        if rect.is_empty:
            continue
        if (rect.get_area() / page_area) > 0.85:
            continue
        if rect.width < 4.0 and rect.height < 4.0:
            continue
        peso = max(1, len(drawing.get("items", [])))
        rects_con_peso.append((rect, peso))
        total_trazos += peso

    if total_trazos < VECTOR_MIN_TRAZOS:
        return []

    grupos = agrupar_rectangulos_vectoriales([r for r, _ in rects_con_peso])
    raster_rects = [pymupdf.Rect(f["bbox"]) for f in figuras_raster]
    figuras: list[dict[str, Any]] = []
    vec_idx = 0
    orden = orden_inicial

    for grupo in grupos:
        if grupo.width < VECTOR_MIN_ANCHO_PT or grupo.height < VECTOR_MIN_ALTO_PT:
            continue
        if (grupo.get_area() / page_area) > 0.85:
            continue
        trazos_en_grupo = sum(peso for r, peso in rects_con_peso if grupo.intersects(r))
        if trazos_en_grupo < VECTOR_MIN_TRAZOS:
            continue
        if any(_solape_relativo(grupo, rr) > 0.70 for rr in raster_rects):
            continue

        clip = pymupdf.Rect(
            max(page_rect.x0, grupo.x0 - 4.0),
            max(page_rect.y0, grupo.y0 - 4.0),
            min(page_rect.x1, grupo.x1 + 4.0),
            min(page_rect.y1, grupo.y1 + 4.0),
        )
        pix = page.get_pixmap(clip=clip, dpi=VECTOR_DPI, colorspace=pymupdf.csRGB)
        if pix.width < MIN_FIGURA_PX or pix.height < MIN_FIGURA_PX:
            continue

        vec_idx += 1
        orden += 1
        png_bytes = pix.tobytes("png")
        rel_file = _registrar_imagen_unica(
            png_bytes, f"p{page_num:04d}_vec{vec_idx:02d}", images_dir, hashes_guardados
        )
        caption, caption_inferido = buscar_pie_figura(bloques_texto, clip)
        figuras.append(
            _construir_registro_figura(
                slug=slug,
                page_num=page_num,
                orden=orden,
                rel_file=rel_file,
                kind="vector",
                caption=caption,
                caption_inferido=caption_inferido,
                bbox=clip,
                width=pix.width,
                height=pix.height,
            )
        )
    return figuras


def reconstruir_doc_md(
    total_pages: int,
    pages_dir: Path,
    figuras_por_pagina: dict[int, list[dict[str, Any]]],
) -> str:
    """Reconstruye ``doc.md`` completo a partir de las páginas y figuras."""
    secciones: list[str] = []
    for page_num in range(1, total_pages + 1):
        page_file = pages_dir / f"p{page_num:04d}.md"
        texto = page_file.read_text(encoding="utf-8").strip() if page_file.is_file() else ""
        partes = [f"<!-- page: {page_num} -->"]
        if texto:
            partes.append(texto)
        for fig in figuras_por_pagina.get(page_num, []):
            caption = fig.get("caption", "")
            partes.append(f"![{caption}]({fig['file']})")
        secciones.append("\n\n".join(partes))
    return "\n\n".join(secciones).strip() + "\n"


def _limpiar_directorio(ruta: Path) -> None:
    """Elimina archivos existentes dentro de ``ruta`` sin borrar el directorio padre."""
    if not ruta.is_dir():
        return
    for item in ruta.iterdir():
        if item.is_file():
            item.unlink()


def extraer_documento_nivel0(
    doc: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    extracted_root: Path | None = None,
    forzar: bool = False,
) -> dict[str, Any]:
    """Ejecuta la normalización y extracción nivel 0 para un documento."""
    slug = doc["slug"]
    clase = doc.get("clase", "")
    if clase != "digital_texto":
        return {
            "slug": slug,
            "estado": "omitido_nivel",
            "clase": clase,
            "pages_total": doc.get("pages", 0),
            "pages_procesadas": 0,
            "pages_cache": 0,
            "figures": 0,
        }

    _, raw_path = normalizar_documento(doc, repo_root=repo_root)
    base_extracted = extracted_root or (repo_root / "data" / "extracted")
    out_dir = base_extracted / slug
    images_dir = out_dir / "images"
    pages_dir = out_dir / "pages"
    state_path = out_dir / "state.json"
    figures_path = out_dir / "figures.json"
    doc_md_path = out_dir / "doc.md"

    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    doc_hash = doc.get("sha256", "")
    state_prev: dict[str, Any] = {}
    figures_prev: list[dict[str, Any]] = []
    cache_valida = False

    if not forzar and state_path.is_file():
        state_prev = leer_json(state_path)
        cache_valida = (
            state_prev.get("hash") == doc_hash
            and state_prev.get("extractor_version") == EXTRACTOR_VERSION
        )

    if not cache_valida:
        _limpiar_directorio(images_dir)
        _limpiar_directorio(pages_dir)
        state_prev = {}
    elif figures_path.is_file():
        figures_prev = leer_json(figures_path)

    figuras_prev_por_pag: dict[int, list[dict[str, Any]]] = {}
    hashes_guardados: dict[str, str] = {}
    for fig in figures_prev:
        fig_file = out_dir / fig["file"]
        if fig_file.is_file():
            figuras_prev_por_pag.setdefault(int(fig["page"]), []).append(fig)
            digest = fig["file"].rsplit("_", 1)[-1].split(".")[0]
            hashes_guardados[digest] = fig["file"]

    pdf_doc = pymupdf.open(raw_path)
    try:
        if pdf_doc.is_encrypted:
            estado_error = {
                "slug": slug,
                "hash": doc_hash,
                "extractor_version": EXTRACTOR_VERSION,
                "error": "cifrado",
                "pages": {},
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            escribir_json(state_path, estado_error)
            return {
                "slug": slug,
                "estado": "error",
                "pages_total": len(pdf_doc),
                "pages_procesadas": 0,
                "pages_cache": 0,
                "figures": 0,
            }

        total_pages = len(pdf_doc)
        pages_state: dict[str, dict[str, Any]] = {}
        figuras_por_pagina: dict[int, list[dict[str, Any]]] = {}
        pages_procesadas = 0
        pages_cache = 0
        prev_pages = state_prev.get("pages", {})
        markitdown_client = MarkItDown()
        doc_kind = str(doc.get("kind", ""))

        for page_idx in range(total_pages):
            page_num = page_idx + 1
            page_key = str(page_num)
            page_file = pages_dir / f"p{page_num:04d}.md"
            prev_info = prev_pages.get(page_key)

            if (
                cache_valida
                and isinstance(prev_info, dict)
                and prev_info.get("estado") == "ok"
                and page_file.is_file()
            ):
                pages_state[page_key] = prev_info
                figuras_por_pagina[page_num] = figuras_prev_por_pag.get(page_num, [])
                pages_cache += 1
                continue

            page = pdf_doc[page_idx]
            texto_md, estado_pag, table_extractor = extraer_texto_nivel0(
                pdf_doc,
                page,
                page_idx,
                kind=doc_kind,
                markitdown_client=markitdown_client,
            )
            needs_formula = detectar_needs_formula(page, texto_md)
            bloques_texto = _bloques_texto_pagina(page)

            figs_raster = extraer_figuras_raster(
                pdf_doc, page, page_num, slug, images_dir, bloques_texto, hashes_guardados
            )
            figs_vector = extraer_figuras_vectoriales(
                page,
                page_num,
                slug,
                images_dir,
                bloques_texto,
                figs_raster,
                hashes_guardados,
                orden_inicial=len(figs_raster),
            )
            figs_pag = figs_raster + figs_vector
            for idx, fig in enumerate(figs_pag, start=1):
                fig["id"] = f"{slug}:fig:{page_num}:{idx}"

            escribir_texto(page_file, texto_md + ("\n" if texto_md else ""))
            figuras_por_pagina[page_num] = figs_pag
            pages_state[page_key] = {
                "nivel": 0,
                "estado": estado_pag,
                "chars": len(texto_md),
                "needs_formula": needs_formula,
                "table_extractor": table_extractor,
                "figures_count": len(figs_pag),
                "markdown_file": f"pages/p{page_num:04d}.md",
            }
            pages_procesadas += 1
    finally:
        pdf_doc.close()

    todas_figuras = [
        fig
        for page_num in range(1, total_pages + 1)
        for fig in figuras_por_pagina.get(page_num, [])
    ]

    if pages_procesadas > 0 or not doc_md_path.is_file() or not figures_path.is_file():
        doc_md = reconstruir_doc_md(total_pages, pages_dir, figuras_por_pagina)
        escribir_texto(doc_md_path, doc_md)
        escribir_json(figures_path, todas_figuras)

    estados_pag = {info["estado"] for info in pages_state.values()}
    if "error" in estados_pag:
        estado_doc = "error"
    elif "revisar" in estados_pag:
        estado_doc = "revisar"
    else:
        estado_doc = "extraido"

    estado_final = {
        "slug": slug,
        "hash": doc_hash,
        "extractor_version": EXTRACTOR_VERSION,
        "estado": estado_doc,
        "pages": pages_state,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if pages_procesadas > 0 or not state_path.is_file():
        escribir_json(state_path, estado_final)

    return {
        "slug": slug,
        "estado": estado_doc,
        "pages_total": total_pages,
        "pages_procesadas": pages_procesadas,
        "pages_cache": pages_cache,
        "figures": len(todas_figuras),
        "out_dir": str(out_dir),
    }


def _seleccionar_documentos(
    catalogo: dict[str, Any],
    *,
    docs_filtro: list[str] | None = None,
    solo_pendientes: bool = False,
    tipo: str | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Filtra documentos del catálogo según argumentos de CLI."""
    docs = catalogo.get("documentos", [])
    if docs_filtro:
        objetivos = set(docs_filtro)
        docs = [d for d in docs if d.get("slug") in objetivos]
    if tipo:
        docs = [d for d in docs if d.get("kind") == tipo]
    if solo_pendientes:
        docs = [d for d in docs if d.get("estado") in ("pendiente", "revisar", "error")]
    if limite is not None and limite >= 0:
        docs = docs[:limite]
    return docs


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Construye los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Normaliza fuentes a data/raw/ y extrae documentos digital_texto (nivel 0)."
    )
    parser.add_argument(
        "--catalogo",
        type=Path,
        default=CATALOGO_PATH,
        help="Ruta al catálogo JSON generado por 00_inventario.py.",
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a procesar (puede repetirse).",
    )
    parser.add_argument(
        "--solo-pendientes",
        action="store_true",
        help="Procesa solo documentos cuyo estado no sea extraido/ok.",
    )
    parser.add_argument(
        "--tipo",
        help="Filtra por kind (discusion, guia_lab, rubrica, repaso, libro, etc.).",
    )
    parser.add_argument(
        "--limite",
        type=int,
        default=None,
        help="Máximo número de documentos a procesar.",
    )
    parser.add_argument(
        "--solo-normalizar",
        action="store_true",
        help="Solo copia los documentos únicos seleccionados a data/raw/.",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Ignora la caché por hash/versión y reprocesa todas las páginas.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada CLI."""
    args = parse_args(argv)
    catalogo_path = resolver_ruta(args.catalogo)
    if not catalogo_path.is_file():
        if catalogo_path == CATALOGO_PATH.resolve():
            inv = importlib.import_module("pipeline.00_inventario")
            if inv.main(["--salida", str(catalogo_path)]) != 0 or not catalogo_path.is_file():
                print(f"Error: no se pudo generar el catálogo en {catalogo_path}", file=sys.stderr)
                return 1
        else:
            print(f"Error: no existe el catálogo en {catalogo_path}", file=sys.stderr)
            return 1

    catalogo = leer_json(catalogo_path)
    seleccion = _seleccionar_documentos(
        catalogo,
        docs_filtro=args.docs,
        solo_pendientes=args.solo_pendientes,
        tipo=args.tipo,
        limite=args.limite,
    )

    if args.docs:
        encontrados = {d["slug"] for d in seleccion}
        faltantes = [s for s in args.docs if s not in encontrados]
        if faltantes:
            print(f"Error: slugs no encontrados en catálogo: {', '.join(faltantes)}", file=sys.stderr)
            return 1

    if args.solo_normalizar:
        slugs = {d["slug"] for d in seleccion} if (args.docs or args.tipo or args.solo_pendientes or args.limite is not None) else None
        res = normalizar_catalogo(catalogo, repo_root=REPO_ROOT, slugs=slugs)
        print(
            f"Normalización -> total={res['total']} copiados={res['copiados']} "
            f"omitidos={res['omitidos']} destino={REPO_ROOT / 'data' / 'raw'}"
        )
        return 0

    extraidos = 0
    cache_total = 0
    omitidos_nivel = 0
    errores = 0
    catalogo_cambiado = False

    for doc in seleccion:
        res = extraer_documento_nivel0(
            doc,
            repo_root=REPO_ROOT,
            extracted_root=EXTRACTED_DIR,
            forzar=args.forzar,
        )
        estado = res["estado"]
        if estado == "omitido_nivel":
            omitidos_nivel += 1
            print(f"- {res['slug']}: omitido (clase={res['clase']} requiere nivel > 0)")
            continue
        if estado == "error":
            errores += 1
        else:
            extraidos += 1
        if res["pages_procesadas"] == 0 and res["pages_cache"] > 0:
            cache_total += 1
        if doc.get("estado") != estado:
            doc["estado"] = estado
            catalogo_cambiado = True
        print(
            f"- {res['slug']}: estado={estado} págs={res['pages_total']} "
            f"(nuevas={res['pages_procesadas']}, caché={res['pages_cache']}) "
            f"figuras={res['figures']} -> {res.get('out_dir', '')}"
        )

    if catalogo_cambiado:
        escribir_json(catalogo_path, catalogo)

    print(
        f"Resumen -> seleccionados={len(seleccion)} extraidos={extraidos} "
        f"sin_cambios={cache_total} omitidos_nivel={omitidos_nivel} errores={errores}"
    )
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
