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
from pipeline.marker_adapter import extraer_pagina_marker, localizar_marker_single
from pipeline.verificador import evaluar_legibilidad

EXTRACTOR_VERSION = "0.3.0-mix-marker"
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
TABLA_MENCION_RE = re.compile(r"\b(?:tabla|cuadro)\s*(?:no\.?|n°|#)?\s*\d+\b", re.IGNORECASE)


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
    """Detecta si una página contiene tablas para buscar su imagen o usar MarkItDown."""
    if kind == "rubrica":
        return True
    if TABLA_MD_RE.search(texto_md):
        return True
    if TABLA_MENCION_RE.search(texto_md):
        return True
    try:
        tablas = page.find_tables()
        if tablas and len(tablas.tables) > 0:
            return True
    except Exception:
        pass
    return False


def _renderizar_tablas_como_imagenes(
    page: pymupdf.Page,
    page_num: int,
    slug: str,
    images_dir: Path,
    hashes_guardados: dict[str, str],
    orden_inicial: int = 0,
    fallbacks_pagina: bool = False,
) -> list[dict[str, Any]]:
    """Si una página tiene tablas sin imagen ni Markdown, recorta la tabla como PNG."""
    figuras: list[dict[str, Any]] = []
    try:
        tablas = page.find_tables()
        bboxes = [pymupdf.Rect(t.bbox) for t in (tablas.tables if tablas else [])]
    except Exception:
        bboxes = []

    if not bboxes:
        if fallbacks_pagina:
            images_dir.mkdir(parents=True, exist_ok=True)
            pix = page.get_pixmap(dpi=VECTOR_DPI, alpha=False)
            png_bytes = pix.tobytes("png")
            img_hash = hashlib.sha256(png_bytes).hexdigest()[:10]
            if img_hash not in hashes_guardados:
                nombre = f"p{page_num:04d}_tab{orden_inicial + 1:02d}_{img_hash}.png"
                (images_dir / nombre).write_bytes(png_bytes)
                hashes_guardados[img_hash] = f"images/{nombre}"
                figuras.append(
                    {
                        "id": f"{slug}:fig:{page_num}:{orden_inicial + 1}",
                        "doc": slug,
                        "page": page_num,
                        "file": f"images/{nombre}",
                        "url": f"/media/{slug}/images/{nombre}",
                        "kind": "pagina_completa",
                        "caption": f"Tabla / Rúbrica (página {page_num})",
                        "caption_inferido": True,
                        "bbox": [0.0, 0.0, round(page.rect.width, 2), round(page.rect.height, 2)],
                        "width": pix.width,
                        "height": pix.height,
                    }
                )
        return figuras

    images_dir.mkdir(parents=True, exist_ok=True)
    for idx, rect in enumerate(bboxes, start=orden_inicial + 1):
        clip = (rect + (-6, -6, 6, 6)) & page.rect
        if clip.width < 40 or clip.height < 30:
            continue
        pix = page.get_pixmap(dpi=VECTOR_DPI, clip=clip, alpha=False)
        png_bytes = pix.tobytes("png")
        img_hash = hashlib.sha256(png_bytes).hexdigest()[:10]
        if img_hash in hashes_guardados:
            continue
        nombre = f"p{page_num:04d}_tab{idx:02d}_{img_hash}.png"
        (images_dir / nombre).write_bytes(png_bytes)
        hashes_guardados[img_hash] = f"images/{nombre}"
        figuras.append(
            {
                "id": f"{slug}:fig:{page_num}:{idx}",
                "doc": slug,
                "page": page_num,
                "file": f"images/{nombre}",
                "url": f"/media/{slug}/images/{nombre}",
                "kind": "vector",
                "caption": f"Tabla (página {page_num})",
                "caption_inferido": True,
                "bbox": [round(clip.x0, 2), round(clip.y0, 2), round(clip.x1, 2), round(clip.y1, 2)],
                "width": pix.width,
                "height": pix.height,
            }
        )
    return figuras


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
        if (width < MIN_FIGURA_PX and height < MIN_FIGURA_PX) or width < 24 or height < 24:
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
            if (pix.width < MIN_FIGURA_PX and pix.height < MIN_FIGURA_PX) or pix.width < 24 or pix.height < 24:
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


def _es_region_tabla(
    grupo: pymupdf.Rect,
    tablas_rects: list[pymupdf.Rect],
    bloques_texto: list[tuple[pymupdf.Rect, str]],
) -> bool:
    """Determina si un cúmulo vectorial corresponde a una tabla y no a una figura."""
    if any(
        _solape_relativo(grupo, tr) > 0.50 or _solape_relativo(tr, grupo) > 0.60
        for tr in tablas_rects
    ):
        return True
    textos_dentro = sum(1 for r_txt, _ in bloques_texto if grupo.intersects(r_txt))
    # Una tabla suele contener múltiples celdas de texto dentro del rectángulo de líneas
    if textos_dentro >= 6 and grupo.width >= 120.0:
        return True
    return False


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
    """Agrupa dibujos vectoriales relevantes y los renderiza como PNG (excluyendo tablas)."""
    page_rect = page.rect
    page_area = page_rect.get_area() or 1.0
    tablas_rects: list[pymupdf.Rect] = []
    try:
        tablas = page.find_tables()
        if tablas:
            tablas_rects = [pymupdf.Rect(t.bbox) for t in tablas.tables]
    except Exception:
        tablas_rects = []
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
        if _es_region_tabla(grupo, tablas_rects, bloques_texto):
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


def _intercalar_figuras_en_markdown(
    texto_md: str,
    figuras_pag: list[dict[str, Any]],
    bloques_texto: list[tuple[pymupdf.Rect, str]],
) -> str:
    """Inserta cada figura en el lugar del Markdown correspondiente a su posición vertical."""
    if not figuras_pag:
        return texto_md
    if not texto_md.strip():
        return "\n\n".join(
            f"![{fig.get('caption', '')}]({fig['file']})" for fig in figuras_pag
        )

    bloques_ord = sorted(bloques_texto, key=lambda item: (item[0].y0, item[0].x0))
    figs_ord = sorted(figuras_pag, key=lambda f: (f["bbox"][1], f["bbox"][0]))
    lineas = texto_md.splitlines()
    inserciones_despues_de: dict[int, list[str]] = {}
    al_inicio: list[str] = []
    al_final: list[str] = []

    for fig in figs_ord:
        marcador = f"![{fig.get('caption', '')}]({fig['file']})"
        fig_y0 = float(fig["bbox"][1])
        anteriores = [item for item in bloques_ord if item[0].y0 <= fig_y0 + 12.0]
        if not anteriores:
            al_inicio.append(marcador)
            continue

        texto_ancla = anteriores[-1][1]
        palabras = [w.strip(".,;:()[]*") for w in texto_ancla.split() if len(w.strip(".,;:()[]*")) >= 3]
        idx_encontrado = -1
        for k in range(min(4, len(palabras)), 0, -1):
            sub_palabras = palabras[-k:]
            for idx_l, linea in enumerate(lineas):
                linea_low = linea.lower()
                if all(p.lower() in linea_low for p in sub_palabras):
                    idx_encontrado = idx_l
                    break
            if idx_encontrado != -1:
                break

        if idx_encontrado != -1:
            # Nunca insertar una imagen en medio de una tabla Markdown
            while idx_encontrado + 1 < len(lineas) and lineas[idx_encontrado + 1].lstrip().startswith("|"):
                idx_encontrado += 1
            inserciones_despues_de.setdefault(idx_encontrado, []).append(marcador)
        else:
            al_final.append(marcador)

    resultado: list[str] = []
    if al_inicio:
        resultado.extend(al_inicio)
        resultado.append("")
    for idx_l, linea in enumerate(lineas):
        resultado.append(linea)
        if idx_l in inserciones_despues_de:
            resultado.append("")
            resultado.extend(inserciones_despues_de[idx_l])
            resultado.append("")
    if al_final:
        resultado.append("")
        resultado.extend(al_final)

    return _limpiar_texto_md("\n".join(resultado))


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
            if fig["file"] not in texto:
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


def _generar_rescate_nivel3(
    pdf_doc: pymupdf.Document,
    slug: str,
    out_dir: Path,
    paginas_fallidas: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Genera PNGs, PDF combinado y manifiesto para páginas ilegibles (Nivel 3)."""
    rescate_json = out_dir / "revisar_nivel3.json"
    rescate_pdf = out_dir / "revisar_manual.pdf"
    rescate_pages_dir = out_dir / "revisar_pages"

    if not paginas_fallidas:
        if rescate_json.is_file():
            rescate_json.unlink()
        if rescate_pdf.is_file():
            rescate_pdf.unlink()
        _limpiar_directorio(rescate_pages_dir)
        return None

    rescate_pages_dir.mkdir(parents=True, exist_ok=True)
    _limpiar_directorio(rescate_pages_dir)

    pdf_rescate = pymupdf.open()
    entradas: list[dict[str, Any]] = []
    try:
        for item in paginas_fallidas:
            page_num = int(item["page"])
            page_idx = page_num - 1
            page = pdf_doc[page_idx]
            pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csRGB)
            png_rel = f"revisar_pages/p{page_num:04d}.png"
            pix.save(out_dir / png_rel)
            pdf_rescate.insert_pdf(pdf_doc, from_page=page_idx, to_page=page_idx)
            entradas.append(
                {
                    "page": page_num,
                    "motivos": item["motivos"],
                    "puntaje": item["puntaje"],
                    "image": png_rel,
                }
            )
        pdf_rescate.save(rescate_pdf)
    finally:
        pdf_rescate.close()

    manifiesto = {
        "slug": slug,
        "total_paginas_revisar": len(entradas),
        "pdf_manual": "revisar_manual.pdf",
        "instruccion": "Transcribir manualmente o con Nivel 3 (visión) y regenerar.",
        "paginas": entradas,
    }
    escribir_json(rescate_json, manifiesto)
    return manifiesto


def _extraer_con_estrategia(
    pdf_doc: pymupdf.Document,
    raw_path: Path,
    page: pymupdf.Page,
    page_idx: int,
    *,
    doc_kind: str,
    doc_clase: str,
    estrategia: str,
    marker_mode: str,
    markitdown_client: MarkItDown | None,
    repo_root: Path,
) -> dict[str, Any]:
    """Ejecuta la estrategia ``mix``, ``marker`` o ``nivel0`` sobre una página."""
    texto_pdf_normal = page.get_text("text") or ""
    tiene_visual = bool(page.get_images(full=False) or page.get_drawings())
    marker_disp = localizar_marker_single(repo_root=repo_root) is not None

    if estrategia == "marker" and _tiene_tablas_pagina(page, "", doc_kind):
        texto_mk_tab = extraer_pagina_con_markitdown(
            pdf_doc, page_idx, markitdown_client=markitdown_client
        )
        if texto_mk_tab:
            verif_tab = evaluar_legibilidad(
                texto_mk_tab,
                texto_pdf_normal=texto_pdf_normal,
                tiene_contenido_visual=tiene_visual,
            )
            if verif_tab["entendible"]:
                return {
                    "texto_md": texto_mk_tab,
                    "estado": "ok",
                    "nivel": 0,
                    "extractor": "markitdown",
                    "table_extractor": "markitdown",
                    "needs_formula": detectar_needs_formula(page, texto_mk_tab),
                    "legibilidad": verif_tab,
                    "requiere_nivel3": False,
                }

    if estrategia == "marker" and marker_disp:
        texto_mk = extraer_pagina_marker(
            raw_path, page_idx, mode=marker_mode, repo_root=repo_root
        )
        if texto_mk:
            verif_mk = evaluar_legibilidad(
                texto_mk,
                texto_pdf_normal=texto_pdf_normal,
                tiene_contenido_visual=tiene_visual,
            )
            if verif_mk["entendible"]:
                return {
                    "texto_md": _limpiar_texto_md(texto_mk),
                    "estado": "ok",
                    "nivel": 1,
                    "extractor": "marker",
                    "table_extractor": "marker",
                    "needs_formula": detectar_needs_formula(page, texto_mk),
                    "legibilidad": verif_mk,
                    "requiere_nivel3": False,
                }

    texto_n0, estado_n0, table_ext = extraer_texto_nivel0(
        pdf_doc,
        page,
        page_idx,
        kind=doc_kind,
        markitdown_client=markitdown_client,
    )
    needs_formula = detectar_needs_formula(page, texto_n0)
    verif_n0 = evaluar_legibilidad(
        texto_n0,
        texto_pdf_normal=texto_pdf_normal,
        tiene_contenido_visual=tiene_visual,
    )

    debe_escalar_marker = (
        estrategia in ("mix", "marker")
        and marker_disp
        and (
            not verif_n0["entendible"]
            or needs_formula
            or doc_clase in ("diapositiva_visual", "escaneado", "mixto")
        )
    )

    if debe_escalar_marker:
        texto_marker = extraer_pagina_marker(
            raw_path, page_idx, mode=marker_mode, repo_root=repo_root
        )
        if texto_marker:
            verif_marker = evaluar_legibilidad(
                texto_marker,
                texto_pdf_normal=texto_pdf_normal,
                tiene_contenido_visual=tiene_visual,
            )
            if verif_marker["entendible"] or not verif_n0["entendible"]:
                estado_final = "ok" if verif_marker["entendible"] else "revisar"
                return {
                    "texto_md": _limpiar_texto_md(texto_marker),
                    "estado": estado_final,
                    "nivel": 1,
                    "extractor": "marker",
                    "table_extractor": "marker" if table_ext == "none" else table_ext,
                    "needs_formula": needs_formula or detectar_needs_formula(page, texto_marker),
                    "legibilidad": verif_marker,
                    "requiere_nivel3": not verif_marker["entendible"],
                }

    estado_final = estado_n0 if verif_n0["entendible"] else "revisar"
    return {
        "texto_md": texto_n0,
        "estado": estado_final,
        "nivel": 0,
        "extractor": "markitdown" if table_ext == "markitdown" else "pymupdf4llm",
        "table_extractor": table_ext,
        "needs_formula": needs_formula,
        "legibilidad": verif_n0,
        "requiere_nivel3": not verif_n0["entendible"],
    }


def extraer_documento_nivel0(
    doc: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    extracted_root: Path | None = None,
    forzar: bool = False,
    estrategia: str = "nivel0",
    marker_mode: str = "fast",
    usar_mineru: bool = False,
    mineru_tier: str = "standard",
    mineru_bin: Path | None = None,
    mineru_solo_formulas: bool = False,
) -> dict[str, Any]:
    """Ejecuta la normalización y extracción para un documento según estrategia/flags."""
    slug = doc["slug"]
    clase = doc.get("clase", "")
    clases_pdf = {"digital_texto", "diapositiva_visual", "escaneado", "mixto"}
    if clase not in clases_pdf or (
        not usar_mineru and estrategia == "nivel0" and clase != "digital_texto"
    ):
        return {
            "slug": slug,
            "estado": "omitido_nivel",
            "clase": clase,
            "pages_total": doc.get("pages", 0),
            "pages_procesadas": 0,
            "pages_cache": 0,
            "figures": 0,
            "requiere_nivel3": 0,
        }

    version_actual = f"nivel1-mineru4-{mineru_tier}" if usar_mineru else EXTRACTOR_VERSION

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
        prev_version = state_prev.get("extractor_version", "")
        if state_prev.get("hash") == doc_hash:
            if usar_mineru:
                cache_valida = prev_version == version_actual
            else:
                cache_valida = (
                    prev_version == EXTRACTOR_VERSION
                    and state_prev.get("estrategia", "nivel0") == estrategia
                ) or prev_version.startswith("nivel1-mineru4-")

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
        paginas_fallidas: list[dict[str, Any]] = []
        paginas_para_mineru: list[int] = []
        bloques_por_pagina: dict[int, list[tuple[pymupdf.Rect, str]]] = {}

        for page_idx in range(total_pages):
            page_num = page_idx + 1
            page_key = str(page_num)
            page_file = pages_dir / f"p{page_num:04d}.md"
            prev_info = prev_pages.get(page_key)

            if (
                not forzar
                and state_prev.get("hash") == doc_hash
                and isinstance(prev_info, dict)
                and prev_info.get("estado") == "ok"
                and page_file.is_file()
                and (
                    (not usar_mineru and (cache_valida or int(prev_info.get("nivel", 0)) >= 1))
                    or (usar_mineru and cache_valida and int(prev_info.get("nivel", 0)) >= 1)
                )
            ):
                pages_state[page_key] = prev_info
                figuras_por_pagina[page_num] = figuras_prev_por_pag.get(page_num, [])
                pages_cache += 1
                continue

            page = pdf_doc[page_idx]
            bloques_texto = _bloques_texto_pagina(page)
            bloques_por_pagina[page_num] = bloques_texto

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
            figuras_por_pagina[page_num] = figs_pag

            if (
                usar_mineru
                and clase in ("escaneado", "imagen", "diapositiva_visual")
                and not mineru_solo_formulas
            ):
                paginas_para_mineru.append(page_idx)
                continue

            res_pag = _extraer_con_estrategia(
                pdf_doc,
                raw_path,
                page,
                page_idx,
                doc_kind=doc_kind,
                doc_clase=clase,
                estrategia="nivel0" if usar_mineru else estrategia,
                marker_mode=marker_mode,
                markitdown_client=markitdown_client,
                repo_root=repo_root,
            )
            texto_md = res_pag["texto_md"]

            # Regla de tablas: buscar imagen primero; si no está, usar MarkItDown (y en rúbricas/tablas vectoriales sin bbox, renderizar respaldo visual)
            if _tiene_tablas_pagina(page, texto_md, doc_kind):
                tiene_img_tabla = any(
                    "tabla" in str(f.get("caption", "")).lower()
                    or "rúbrica" in str(f.get("caption", "")).lower()
                    or f.get("kind") == "pagina_completa"
                    for f in figs_pag
                )
                if not tiene_img_tabla and res_pag["table_extractor"] != "markitdown":
                    texto_mk = extraer_pagina_con_markitdown(
                        pdf_doc, page_idx, markitdown_client=markitdown_client
                    )
                    if texto_mk:
                        texto_md = texto_mk
                        res_pag["table_extractor"] = "markitdown"

                if not tiene_img_tabla and (
                    doc_kind == "rubrica"
                    or (res_pag["table_extractor"] != "markitdown" and not figs_pag)
                ):
                    figs_tab = _renderizar_tablas_como_imagenes(
                        page,
                        page_num,
                        slug,
                        images_dir,
                        hashes_guardados,
                        orden_inicial=len(figs_pag),
                        fallbacks_pagina=(doc_kind == "rubrica"),
                    )
                    if figs_tab:
                        figs_pag.extend(figs_tab)
                        for idx_f, fig in enumerate(figs_pag, start=1):
                            fig["id"] = f"{slug}:fig:{page_num}:{idx_f}"
                        figuras_por_pagina[page_num] = figs_pag

            if usar_mineru and (res_pag["needs_formula"] or not res_pag["legibilidad"]["entendible"]):
                paginas_para_mineru.append(page_idx)

            texto_con_figuras = _intercalar_figuras_en_markdown(
                texto_md, figs_pag, bloques_texto
            )
            escribir_texto(page_file, texto_con_figuras + ("\n" if texto_con_figuras else ""))
            pages_state[page_key] = {
                "nivel": res_pag["nivel"],
                "estado": res_pag["estado"],
                "chars": len(texto_md),
                "needs_formula": res_pag["needs_formula"],
                "extractor": res_pag["extractor"],
                "table_extractor": res_pag["table_extractor"],
                "legibilidad": res_pag["legibilidad"],
                "requiere_nivel3": res_pag["requiere_nivel3"],
                "figures_count": len(figs_pag),
                "markdown_file": f"pages/p{page_num:04d}.md",
            }
            if res_pag["requiere_nivel3"] and not usar_mineru:
                paginas_fallidas.append(
                    {
                        "page": page_num,
                        "motivos": res_pag["legibilidad"]["motivos"],
                        "puntaje": res_pag["legibilidad"]["puntaje"],
                    }
                )
            pages_procesadas += 1

        if usar_mineru and paginas_para_mineru:
            from pipeline.mineru_adaptador import extraer_paginas_mineru

            res_mineru_map = extraer_paginas_mineru(
                raw_path,
                paginas_para_mineru,
                slug=slug,
                images_dir=images_dir,
                tier=mineru_tier,
                mineru_bin=mineru_bin,
                repo_root=repo_root,
            )
            for page_idx in paginas_para_mineru:
                page_num = page_idx + 1
                page_key = str(page_num)
                page_file = pages_dir / f"p{page_num:04d}.md"
                res_m = res_mineru_map.get(page_num)
                if res_m is None:
                    continue
                figs_pag = figuras_por_pagina.get(page_num, [])
                bloques_texto = bloques_por_pagina.get(page_num, [])
                md_base = res_m.markdown
                if figs_pag:
                    # Reemplazar referencias crudas de MinerU por las figuras limpias de PyMuPDF intercaladas
                    md_sin_imgs = re.sub(r"!\[[^\]]*\]\(images/[^)]+\)\s*", "", md_base).strip()
                    texto_con_figuras = _intercalar_figuras_en_markdown(
                        md_sin_imgs, figs_pag, bloques_texto
                    )
                else:
                    figs_pag = res_m.figuras
                    figuras_por_pagina[page_num] = figs_pag
                    # Si el Markdown de MinerU ya referencia sus imágenes, no duplicarlas arriba
                    if re.search(r"!\[[^\]]*\]\(images/[^)]+\)", md_base):
                        texto_con_figuras = _limpiar_texto_md(md_base)
                    else:
                        texto_con_figuras = _intercalar_figuras_en_markdown(
                            md_base, figs_pag, bloques_texto
                        )
                escribir_texto(page_file, texto_con_figuras + ("\n" if texto_con_figuras else ""))
                estado_m = "revisar" if res_m.formula_warnings else "ok"
                ya_contada = page_key in pages_state
                pages_state[page_key] = {
                    "nivel": 1,
                    "estado": estado_m,
                    "chars": len(res_m.markdown),
                    "needs_formula": res_m.formulas_detectadas > 0,
                    "extractor": f"mineru4-{mineru_tier}",
                    "table_extractor": "mineru4",
                    "formula_warnings": res_m.formula_warnings,
                    "requiere_nivel3": False,
                    "figures_count": len(figs_pag),
                    "markdown_file": f"pages/p{page_num:04d}.md",
                }
                if not ya_contada:
                    pages_procesadas += 1

        if pages_procesadas > 0:
            _generar_rescate_nivel3(pdf_doc, slug, out_dir, paginas_fallidas)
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
        "extractor_version": version_actual,
        "estrategia": estrategia,
        "estado": estado_doc,
        "pages": pages_state,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if pages_procesadas > 0 or not state_path.is_file():
        escribir_json(state_path, estado_final)

    n_nivel3 = sum(1 for info in pages_state.values() if info.get("requiere_nivel3"))
    return {
        "slug": slug,
        "estado": estado_doc,
        "pages_total": total_pages,
        "pages_procesadas": pages_procesadas,
        "pages_cache": pages_cache,
        "figures": len(todas_figuras),
        "requiere_nivel3": n_nivel3,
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
        "--estrategia",
        choices=["mix", "marker", "nivel0"],
        default="mix",
        help="Estrategia de extracción: mix (nivel0 + Marker si hace falta), marker o nivel0.",
    )
    parser.add_argument(
        "--marker-mode",
        choices=["fast", "balanced", "accurate", "no_ocr"],
        default="fast",
        help="Modo de datalab-to/marker en .venv-nivel1 (por defecto fast en CPU).",
    )
    parser.add_argument(
        "--usar-mineru",
        action="store_true",
        help="Activa MinerU 4 (Nivel 1, requiere .venv-mineru o EYM_MINERU_BIN).",
    )
    parser.add_argument(
        "--mineru-tier",
        choices=["flash", "basic", "standard", "advanced"],
        default="standard",
        help="Tier de calidad de MinerU 4 cuando --usar-mineru está activo.",
    )
    parser.add_argument(
        "--mineru-bin",
        type=Path,
        default=None,
        help="Ruta explícita al ejecutable mineru-kit.",
    )
    parser.add_argument(
        "--mineru-solo-formulas",
        action="store_true",
        help="Envía a MinerU solo las páginas marcadas con needs_formula=true.",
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

    if args.usar_mineru:
        from pipeline.mineru_adaptador import (
            MinerUNoDisponibleError,
            resolver_binario_mineru,
        )

        try:
            resolver_binario_mineru(args.mineru_bin, repo_root=REPO_ROOT)
        except MinerUNoDisponibleError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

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
            estrategia=args.estrategia,
            marker_mode=args.marker_mode,
            usar_mineru=args.usar_mineru,
            mineru_tier=args.mineru_tier,
            mineru_bin=args.mineru_bin,
            mineru_solo_formulas=args.mineru_solo_formulas,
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
        aviso_n3 = ""
        if res.get("requiere_nivel3", 0) > 0:
            aviso_n3 = f" [AVISO Nivel 3: {res['requiere_nivel3']} pág(s) -> revisar_manual.pdf]"
        print(
            f"- {res['slug']}: estado={estado} págs={res['pages_total']} "
            f"(nuevas={res['pages_procesadas']}, caché={res['pages_cache']}) "
            f"figuras={res['figures']}{aviso_n3} -> {res.get('out_dir', '')}"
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
