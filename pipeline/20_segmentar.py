#!/usr/bin/env python3
"""Etapa 3 del pipeline: segmentación de documentos extraídos en unidades atómicas.

Lee ``data/extracted/<slug>/doc.md``, ``figures.json`` y ``state.json`` y genera
``data/units/<slug>/manifest.json`` junto con un archivo Markdown limpio por unidad
(empezando con ``# {title}``), validado contra ``pipeline/esquemas.py``.

Uso:
    python pipeline/20_segmentar.py --doc discusion-01
    python pipeline/20_segmentar.py --doc discusion-01 --doc guia-lab-02
    python pipeline/20_segmentar.py --todos
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CATALOGO_PATH,
    EXTRACTED_DIR,
    REPO_ROOT,
    UNITS_DIR,
    escribir_json,
    escribir_texto,
    leer_json,
    sha256_texto,
    slugify,
)
from pipeline.esquemas import ManifiestoUnidades, Unidad

PAGE_MARKER_RE = re.compile(r"<!--\s*page:\s*(\d+)\s*-->")
MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")
PROBLEMA_RE = re.compile(
    r"^(?:[-*]\s+)?(?:#{1,3}\s*)?(?:\*{1,2})?(?:(?:problema|ejercicio|pregunta)\s*(?:no\.?|n°|#)?\s*)?(\d{1,3})\s*(?:[\.\)](?=\s|\*)|\-(?!\d))\s*(?:\*{1,2})?\s*(.+)$",
    re.IGNORECASE,
)
RESPUESTAS_SECCION_RE = re.compile(
    r"^(?:#{1,3}\s*)?(?:[*_`]|</?u>|\s)*RESPUESTAS(?:\s+(?:DE\s+)?(?:LA\s+)?DISCUSI[OÓ]N\s*\d*)?(?:[*_`]|</?u>|\s|:)*$",
    re.IGNORECASE,
)
SUBSECCION_NUM_RE = re.compile(
    r"^(?:#{1,4}\s*)?(?:[*_`]|</?u>|\s)*\d+\.\d+(?:\.\d+)?\.?\s+[A-ZÁÉÍÓÚÑ]"
)
UNIDAD_ENCABEZADO_RE = re.compile(
    r"^(?:#{1,4}\s*)?(?:[*_`]|</?u>|\s)*UNIDAD\s+[IVX0-9]+",
    re.IGNORECASE,
)
GUIA_SECCION_KEYWORDS = (
    "COMPETENCIA",
    "INDICADOR DE LOGRO",
    "INDICADORES DE LOGRO",
    "OBJETIVO",
    "OBJETIVOS",
    "FUNDAMENTO TE",
    "MARCO TE",
    "INTRODUCCI",
    "TAREA PREVIA",
    "RECURSOS",
    "MATERIALES",
    "EQUIPO",
    "PROCEDIMIENTO",
    "DESARROLLO",
    "ANÁLISIS DE RESULTADOS",
    "ANALISIS DE RESULTADOS",
    "CUESTIONARIO",
    "PREGUNTAS",
    "CONCLUSIONES",
    "BIBLIOGRAF",
    "INVESTIGACIÓN COMPLEMENTARIA",
    "INVESTIGACION COMPLEMENTARIA",
)
CAPITULO_RE = re.compile(
    r"^(?:#{1,2}\s*)?(?:cap[ií]tulo|chapter|unidad)\s+([IVX0-9]+)\b(.*)$",
    re.IGNORECASE,
)

TIPOS_SOPORTADOS = {
    "discusion",
    "repaso",
    "evaluacion",
    "guia_lab",
    "rubrica",
    "presentacion",
    "clase",
    "libro",
    "imagen",
    "recurso_web",
    "leccion",
}

# Vocabulario controlado de temas EYM (kebab-case) → patrones en minúsculas
TEMAS_PATRONES: list[tuple[str, tuple[str, ...]]] = [
    ("ley-de-coulomb", ("coulomb", "fuerza electrica", "fuerza eléctrica", "carga puntual", "cargas puntuales")),
    ("carga-electrica", ("cuantizacion", "cuantización", "carga electrica", "carga eléctrica", "electrones")),
    ("campo-electrico", ("campo electrico", "campo eléctrico", "lineas de campo", "líneas de campo")),
    ("ley-de-gauss", ("gauss", "flujo electrico", "flujo eléctrico", "superficie gaussiana")),
    ("dipolo-electrico", ("dipolo",)),
    ("potencial-electrico", ("potencial electrico", "potencial eléctrico", "equipotencial", "diferencia de potencial")),
    ("capacitancia", ("capacitancia", "capacitor", "condensador", "capacitores")),
    ("dielectricos", ("dielectrico", "dieléctrico", "dielectricos", "dieléctricos")),
    ("corriente-electrica", ("corriente electrica", "corriente eléctrica", "ley de ohm", "resistividad", "resistencia")),
    ("circuitos-cd", ("kirchhoff", "fem", "circuito cd", "circuitos cd", "serie y paralelo", "amperimetro", "amperímetro", "voltimetro", "voltímetro")),
    ("circuitos-rc", ("circuito rc", "circuitos rc", "constante de tiempo")),
    ("campo-magnetico", ("campo magnetico", "campo magnético", "fuerza magnetica", "fuerza magnética", "lorentz")),
    ("biot-savart", ("biot-savart", "biot savart")),
    ("ley-de-ampere", ("ampere", "ampère", "solenoide", "toroide")),
    ("ley-de-faraday", ("faraday", "lenz", "fem inducida", "flujo magnetico", "flujo magnético")),
    ("induccion-electromagnetica", ("induccion", "inducción", "inductancia", "inductor")),
    ("circuitos-ca", ("corriente alterna", "circuito ca", "circuitos ca", "rlc", "impedancia", "fasor")),
    ("instrumentos-medicion", ("multimetro", "multímetro", "amperimetro", "amperímetro", "osciloscopio", "medicion electrica", "medición eléctrica")),
]


def inferir_temas(texto: str, titulo_doc: str = "", slug: str = "") -> list[str]:
    """Infiere etiquetas de tema EYM en kebab-case a partir del texto."""
    combinado = f"{titulo_doc} {slug.replace('-', ' ')} {texto}".lower()
    encontrados: list[str] = []
    for tema, patrones in TEMAS_PATRONES:
        if any(p in combinado for p in patrones):
            encontrados.append(tema)
    return encontrados[:6]


def parsear_paginas_doc_md(doc_md_texto: str) -> dict[int, str]:
    """Divide ``doc.md`` en un diccionario ``{num_pagina: markdown_pagina}``."""
    marcadores = list(PAGE_MARKER_RE.finditer(doc_md_texto))
    if not marcadores:
        limpio = doc_md_texto.strip()
        return {1: limpio} if limpio else {}

    paginas: dict[int, str] = {}
    for idx, match in enumerate(marcadores):
        num = int(match.group(1))
        inicio = match.end()
        fin = marcadores[idx + 1].start() if idx + 1 < len(marcadores) else len(doc_md_texto)
        paginas[num] = doc_md_texto[inicio:fin].strip()
    return paginas


def _resumir_titulo(texto: str, max_len: int = 72) -> str:
    """Construye un título corto y legible a partir de una línea de texto."""
    limpio = re.sub(r"[#*_`]+", "", texto).strip()
    limpio = re.sub(r"\s+", " ", limpio)
    if len(limpio) <= max_len:
        return limpio
    corte = limpio[:max_len].rsplit(" ", 1)[0].rstrip(",;:")
    return (corte or limpio[:max_len]).strip() + "…"


def _figuras_por_pagina(figuras: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    por_pag: dict[int, list[dict[str, Any]]] = {}
    for fig in figuras:
        pag = int(fig.get("page", 0))
        por_pag.setdefault(pag, []).append(fig)
    return por_pag


def _recolectar_figuras_rango(
    por_pag: dict[int, list[dict[str, Any]]], pag_ini: int, pag_fin: int
) -> list[dict[str, Any]]:
    salida: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for p in range(pag_ini, pag_fin + 1):
        for fig in por_pag.get(p, []):
            fid = str(fig.get("id", ""))
            if fid and fid not in vistos:
                vistos.add(fid)
                salida.append(fig)
    return salida


def _construir_md_unidad(
    titulo: str,
    cuerpo: str,
    figuras: list[dict[str, Any]],
    slug: str,
) -> str:
    """Construye el Markdown final de una unidad empezando por ``# {titulo}``."""
    lineas_cuerpo = cuerpo.strip()
    # Evitar encabezados `# ` duplicados dentro del cuerpo
    lineas_norm: list[str] = []
    for linea in lineas_cuerpo.splitlines():
        if re.match(r"^#\s+", linea):
            lineas_norm.append("## " + linea[2:].strip())
        else:
            lineas_norm.append(linea)
    cuerpo_limpio = "\n".join(lineas_norm).strip()

    partes = [f"# {titulo}"]
    if cuerpo_limpio:
        partes.append(cuerpo_limpio)

    # Adjuntar figuras de la unidad que no estén ya referenciadas en el Markdown
    figs_extra: list[str] = []
    for fig in figuras:
        archivo = str(fig.get("file", "")).lstrip("/")
        if not archivo:
            continue
        nombre = Path(archivo).name
        if nombre in cuerpo_limpio or archivo in cuerpo_limpio:
            continue
        caption = str(fig.get("caption", "")).strip()
        url = str(fig.get("url") or f"/media/{slug}/{archivo}")
        figs_extra.append(f"![{caption}]({url})")

    if figs_extra:
        partes.append("## Figuras\n\n" + "\n\n".join(figs_extra))

    return "\n\n".join(partes).strip() + "\n"


def _es_encabezado_guia(linea: str) -> str | None:
    """Detecta encabezados de sección en guías de laboratorio."""
    s = linea.strip()
    if not s or len(s) > 100:
        return None
    m_md = MD_HEADING_RE.match(s)
    if m_md:
        return m_md.group(2).strip()
    sin_formato = re.sub(r"[*_`#]+", "", s).strip().rstrip(":")
    if not sin_formato or len(sin_formato) < 4:
        return None
    upper = sin_formato.upper()
    if any(upper.startswith(kw) for kw in GUIA_SECCION_KEYWORDS):
        return sin_formato.title() if sin_formato.isupper() else sin_formato
    # Línea completamente en mayúsculas de 2 a 7 palabras sin punto final
    if (
        sin_formato.isupper()
        and not sin_formato.endswith(".")
        and 1 <= len(sin_formato.split()) <= 7
        and any(c.isalpha() for c in sin_formato)
        and not re.match(r"^[IVX]+\.?$", sin_formato)
    ):
        return sin_formato.title()
    return None


def _segmentar_discusion(
    paginas: dict[int, str],
    doc_title: str,
    kind: str,
) -> tuple[list[dict[str, Any]], list[int], str]:
    """Segmenta discusiones, repasos y evaluaciones en problemas numerados.

    Separa la sección final de respuestas (p. ej. ``RESPUESTAS DISCUSIÓN 1``)
    para no crear unidades basura y devolverla aparte a ``30_ejercicios.py``.
    """
    prefijo_ruta = "pregunta" if kind == "evaluacion" else "problema"
    prefijo_titulo = "Pregunta" if kind == "evaluacion" else "Problema"

    bloques: list[dict[str, Any]] = []
    actual: dict[str, Any] | None = None
    subtema_actual: str | None = None
    paginas_con_unidad: set[int] = set()
    preambulo_lineas: list[tuple[int, str]] = []
    respuestas_lineas: list[str] = []
    en_respuestas = False

    for pag in sorted(paginas.keys()):
        texto = paginas[pag]
        if not texto.strip():
            continue
        for linea in texto.splitlines():
            s = linea.strip()
            if en_respuestas:
                respuestas_lineas.append(linea)
                paginas_con_unidad.add(pag)
                continue

            if RESPUESTAS_SECCION_RE.match(s):
                en_respuestas = True
                respuestas_lineas.append(s)
                paginas_con_unidad.add(pag)
                continue

            if not s:
                if actual is not None:
                    actual["lineas"].append("")
                continue

            # Detectar subtema (e.g. "UNIDAD I: ...", "**2.1 Trabajo...**", "2.1.2 Diferencia...")
            if UNIDAD_ENCABEZADO_RE.match(s) or SUBSECCION_NUM_RE.match(s):
                subtema_actual = _resumir_titulo(s, 80)
                if actual is None:
                    preambulo_lineas.append((pag, s))
                continue

            m_prob = PROBLEMA_RE.match(s)
            if m_prob and not SUBSECCION_NUM_RE.match(s):
                num = int(m_prob.group(1))
                # Evitar falsos positivos de listas sueltas con número repetido
                if actual is not None and num == actual["numero"]:
                    actual["lineas"].append(s)
                    actual["pages"].add(pag)
                    continue

                if actual is not None:
                    bloques.append(actual)

                enunciado_ini = m_prob.group(2).strip()
                resumen = _resumir_titulo(enunciado_ini, 60)
                crumb = [doc_title]
                if subtema_actual:
                    crumb.append(subtema_actual)
                crumb.append(f"{prefijo_titulo} {num}")

                actual = {
                    "ruta": f"{prefijo_ruta}-{num:02d}",
                    "numero": num,
                    "title": f"{prefijo_titulo} {num} — {resumen}",
                    "breadcrumb": crumb,
                    "pages": {pag},
                    "lineas": [f"{num}. {enunciado_ini}"],
                }
            else:
                if actual is not None:
                    actual["lineas"].append(linea)
                    actual["pages"].add(pag)
                else:
                    preambulo_lineas.append((pag, linea))

    if actual is not None:
        bloques.append(actual)

    # Si no se detectaron problemas numerados, crear unidades por página no vacía
    if not bloques:
        for pag in sorted(paginas.keys()):
            cuerpo = paginas[pag].strip()
            if not cuerpo:
                continue
            primera = next((ln.strip() for ln in cuerpo.splitlines() if ln.strip()), f"Página {pag}")
            bloques.append(
                {
                    "ruta": f"pag-{pag:03d}",
                    "title": f"{doc_title} — {_resumir_titulo(primera, 56)}",
                    "breadcrumb": [doc_title, f"Página {pag}"],
                    "pages": {pag},
                    "lineas": cuerpo.splitlines(),
                }
            )

    for b in bloques:
        paginas_con_unidad.update(b["pages"])

    # Si hubo preámbulo sustancial en páginas no cubiertas, agregar como introducción
    paginas_preambulo = sorted({p for p, _ in preambulo_lineas if p not in paginas_con_unidad})
    if paginas_preambulo:
        texto_pre = "\n".join(ln for p, ln in preambulo_lineas if p in paginas_preambulo).strip()
        if len(texto_pre) >= 80:
            bloques.insert(
                0,
                {
                    "ruta": "introduccion",
                    "title": f"{doc_title} — Introducción",
                    "breadcrumb": [doc_title, "Introducción"],
                    "pages": set(paginas_preambulo),
                    "lineas": texto_pre.splitlines(),
                },
            )
            paginas_con_unidad.update(paginas_preambulo)

    ignoradas = sorted(p for p in paginas.keys() if p not in paginas_con_unidad)
    return bloques, ignoradas, "\n".join(respuestas_lineas).strip()


def _segmentar_guia_lab(
    paginas: dict[int, str],
    doc_title: str,
) -> tuple[list[dict[str, Any]], list[int]]:
    """Segmenta una guía de laboratorio por sus secciones principales."""
    bloques: list[dict[str, Any]] = []
    actual: dict[str, Any] | None = None
    rutas_usadas: set[str] = set()

    def _nueva_ruta(titulo: str, idx: int) -> str:
        base = slugify(titulo)[:40] or f"seccion-{idx:02d}"
        candidata = f"sec-{idx:02d}-{base}"
        while candidata in rutas_usadas:
            idx += 1
            candidata = f"sec-{idx:02d}-{base}"
        rutas_usadas.add(candidata)
        return candidata

    for pag in sorted(paginas.keys()):
        texto = paginas[pag]
        if not texto.strip():
            continue
        for linea in texto.splitlines():
            encabezado = _es_encabezado_guia(linea)
            if encabezado:
                # Si la sección actual solo tenía título sin cuerpo, absorber o iniciar nueva
                if actual is not None and "\n".join(actual["lineas"]).strip():
                    bloques.append(actual)
                    actual = None
                idx = len(bloques) + 1
                actual = {
                    "ruta": _nueva_ruta(encabezado, idx),
                    "title": encabezado,
                    "breadcrumb": [doc_title, encabezado],
                    "pages": {pag},
                    "lineas": [],
                }
            else:
                if actual is None:
                    if not linea.strip():
                        continue
                    idx = len(bloques) + 1
                    actual = {
                        "ruta": _nueva_ruta("introduccion", idx),
                        "title": "Introducción",
                        "breadcrumb": [doc_title, "Introducción"],
                        "pages": {pag},
                        "lineas": [linea],
                    }
                else:
                    actual["lineas"].append(linea)
                    actual["pages"].add(pag)

    if actual is not None and "\n".join(actual["lineas"]).strip():
        bloques.append(actual)

    # Garantizar cobertura de páginas con contenido
    cubiertas: set[int] = set()
    for b in bloques:
        cubiertas.update(b["pages"])
    ignoradas = sorted(p for p in paginas.keys() if p not in cubiertas)
    return bloques, ignoradas


def _segmentar_rubrica(
    paginas: dict[int, str],
    doc_title: str,
) -> tuple[list[dict[str, Any]], list[int]]:
    """Segmenta una rúbrica conservando sus tablas/criterios por sección o bloque único."""
    pags_no_vacias = [p for p in sorted(paginas.keys()) if paginas[p].strip()]
    if not pags_no_vacias:
        return [], sorted(paginas.keys())

    lineas_totales: list[str] = []
    for p in pags_no_vacias:
        lineas_totales.append(paginas[p].strip())
    bloque = {
        "ruta": "criterios",
        "title": f"{doc_title} — Criterios de evaluación",
        "breadcrumb": [doc_title, "Criterios de evaluación"],
        "pages": set(pags_no_vacias),
        "lineas": "\n\n".join(lineas_totales).splitlines(),
    }
    ignoradas = sorted(p for p in paginas.keys() if p not in pags_no_vacias)
    return [bloque], ignoradas


def _segmentar_diapositivas(
    paginas: dict[int, str],
    doc_title: str,
    figuras_por_pag: dict[int, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[int]]:
    """Segmenta presentaciones y clases por diapositiva (1 unidad por página)."""
    bloques: list[dict[str, Any]] = []
    ignoradas: list[int] = []
    for pag in sorted(paginas.keys()):
        cuerpo = paginas[pag].strip()
        figs = figuras_por_pag.get(pag, [])
        if not cuerpo and not figs:
            ignoradas.append(pag)
            continue
        primera = next((ln.strip() for ln in cuerpo.splitlines() if ln.strip()), "")
        if primera:
            m_md = MD_HEADING_RE.match(primera)
            titulo = _resumir_titulo(m_md.group(2) if m_md else primera, 72)
        else:
            titulo = f"Diapositiva {pag}"
        bloques.append(
            {
                "ruta": f"slide-{pag:03d}",
                "title": f"Diapositiva {pag} — {titulo}" if titulo != f"Diapositiva {pag}" else titulo,
                "breadcrumb": [doc_title, f"Diapositiva {pag}"],
                "pages": {pag},
                "lineas": cuerpo.splitlines(),
            }
        )
    return bloques, ignoradas


def _segmentar_libro_o_web(
    paginas: dict[int, str],
    doc_title: str,
    toc: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[int]]:
    """Segmenta libros por TOC o encabezados/capítulos, y recursos web por secciones."""
    if toc:
        entradas = [
            e for e in toc
            if isinstance(e, dict) and int(e.get("level", 99)) <= 2 and int(e.get("page", 0)) >= 1
        ]
        if entradas:
            total = max(paginas.keys()) if paginas else 0
            bloques: list[dict[str, Any]] = []
            cubiertas: set[int] = set()
            for idx, entrada in enumerate(entradas, start=1):
                p_ini = int(entrada["page"])
                p_fin = (
                    max(p_ini, int(entradas[idx]["page"]) - 1)
                    if idx < len(entradas)
                    else total
                )
                titulo = _resumir_titulo(str(entrada.get("title", f"Sección {idx}")), 80)
                pags = [p for p in range(p_ini, p_fin + 1) if p in paginas]
                cuerpo = "\n\n".join(paginas[p] for p in pags if paginas[p].strip()).strip()
                if not cuerpo:
                    continue
                ruta = f"sec-{idx:03d}-{slugify(titulo)[:36] or 'seccion'}"
                bloques.append(
                    {
                        "ruta": ruta,
                        "title": titulo,
                        "breadcrumb": [doc_title, titulo],
                        "pages": set(pags),
                        "lineas": cuerpo.splitlines(),
                    }
                )
                cubiertas.update(pags)
            if bloques:
                ignoradas = sorted(p for p in paginas.keys() if p not in cubiertas)
                return bloques, ignoradas

    # Respaldo: encabezados Markdown o regex de capítulo
    bloques = []
    actual: dict[str, Any] | None = None
    for pag in sorted(paginas.keys()):
        texto = paginas[pag]
        if not texto.strip():
            continue
        for linea in texto.splitlines():
            m_md = MD_HEADING_RE.match(linea.strip())
            m_cap = CAPITULO_RE.match(linea.strip())
            if m_md and len(m_md.group(1)) <= 2:
                titulo = _resumir_titulo(m_md.group(2), 80)
                if actual is not None and "\n".join(actual["lineas"]).strip():
                    bloques.append(actual)
                idx = len(bloques) + 1
                actual = {
                    "ruta": f"sec-{idx:03d}-{slugify(titulo)[:36] or 'seccion'}",
                    "title": titulo,
                    "breadcrumb": [doc_title, titulo],
                    "pages": {pag},
                    "lineas": [],
                }
            elif m_cap:
                titulo = _resumir_titulo(linea.strip(), 80)
                if actual is not None and "\n".join(actual["lineas"]).strip():
                    bloques.append(actual)
                idx = len(bloques) + 1
                actual = {
                    "ruta": f"cap-{idx:03d}-{slugify(titulo)[:36] or 'capitulo'}",
                    "title": titulo,
                    "breadcrumb": [doc_title, titulo],
                    "pages": {pag},
                    "lineas": [],
                }
            else:
                if actual is None:
                    if not linea.strip():
                        continue
                    actual = {
                        "ruta": "sec-001-contenido",
                        "title": doc_title,
                        "breadcrumb": [doc_title],
                        "pages": {pag},
                        "lineas": [linea],
                    }
                else:
                    actual["lineas"].append(linea)
                    actual["pages"].add(pag)

    if actual is not None and "\n".join(actual["lineas"]).strip():
        bloques.append(actual)

    cubiertas = set()
    for b in bloques:
        cubiertas.update(b["pages"])
    ignoradas = sorted(p for p in paginas.keys() if p not in cubiertas)
    return bloques, ignoradas


def _segmentar_imagen(
    paginas: dict[int, str],
    doc_title: str,
    figuras_por_pag: dict[int, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[int]]:
    """Segmenta un documento de imagen como 1 unidad."""
    cuerpo = "\n\n".join(v for _, v in sorted(paginas.items()) if v.strip()).strip()
    pags = sorted(paginas.keys()) or [1]
    if not cuerpo and not any(figuras_por_pag.values()):
        cuerpo = "*Imagen pendiente de transcripción OCR.*"
    bloque = {
        "ruta": "imagen-01",
        "title": doc_title,
        "breadcrumb": [doc_title],
        "pages": set(pags),
        "lineas": cuerpo.splitlines(),
    }
    return [bloque], []


def segmentar_documento(
    slug: str,
    *,
    doc_meta: dict[str, Any] | None = None,
    extracted_dir: Path = EXTRACTED_DIR,
    units_dir: Path = UNITS_DIR,
    repo_root: Path = REPO_ROOT,
) -> ManifiestoUnidades:
    """Segmenta un documento ya extraído en ``data/units/<slug>/``."""
    carpeta_ext = extracted_dir / slug
    doc_md_path = carpeta_ext / "doc.md"
    if not doc_md_path.is_file():
        raise FileNotFoundError(
            f"No existe {doc_md_path}. Ejecuta primero 10_extraer.py --doc {slug}"
        )

    meta = dict(doc_meta or {})
    kind = str(meta.get("kind", "discusion"))
    if kind not in TIPOS_SOPORTADOS:
        raise ValueError(
            f"Tipo de documento no soportado para segmentación: {kind!r} (slug={slug!r})"
        )

    doc_title = str(meta.get("title") or slug)
    doc_md_texto = doc_md_path.read_text(encoding="utf-8")
    paginas = parsear_paginas_doc_md(doc_md_texto)

    state_path = carpeta_ext / "state.json"
    state_pages = {}
    if state_path.is_file():
        state_data = leer_json(state_path)
        state_pages = state_data.get("pages", {})
    total_pages = max(
        [int(meta.get("pages", 0)), len(state_pages), *(paginas.keys() or [0])]
    )
    # Asegurar que todas las páginas 1..total_pages existan en el dict
    for p in range(1, total_pages + 1):
        paginas.setdefault(p, "")

    figures_path = carpeta_ext / "figures.json"
    figuras: list[dict[str, Any]] = leer_json(figures_path) if figures_path.is_file() else []
    figuras_por_pag = _figuras_por_pagina(figuras)

    respuestas_finales_md = ""
    if kind in ("discusion", "repaso", "evaluacion"):
        bloques, ignoradas, respuestas_finales_md = _segmentar_discusion(
            paginas, doc_title, kind
        )
    elif kind == "guia_lab":
        bloques, ignoradas = _segmentar_guia_lab(paginas, doc_title)
    elif kind == "rubrica":
        bloques, ignoradas = _segmentar_rubrica(paginas, doc_title)
    elif kind in ("presentacion", "clase"):
        bloques, ignoradas = _segmentar_diapositivas(paginas, doc_title, figuras_por_pag)
    elif kind in ("libro", "recurso_web", "leccion"):
        bloques, ignoradas = _segmentar_libro_o_web(paginas, doc_title, meta.get("toc"))
    elif kind == "imagen":
        bloques, ignoradas = _segmentar_imagen(paginas, doc_title, figuras_por_pag)
    else:
        raise ValueError(f"Tipo de documento no soportado: {kind!r}")

    carpeta_units = units_dir / slug
    carpeta_units.mkdir(parents=True, exist_ok=True)

    unidades: list[Unidad] = []
    archivos_esperados: set[str] = {"manifest.json"}
    rutas_vistas: set[str] = set()

    for orden, bloque in enumerate(bloques, start=1):
        cuerpo = "\n".join(bloque["lineas"]).strip()
        pags_bloque = sorted(bloque["pages"])
        pag_ini, pag_fin = pags_bloque[0], pags_bloque[-1]
        figs_bloque = _recolectar_figuras_rango(figuras_por_pag, pag_ini, pag_fin)
        if not cuerpo and not figs_bloque:
            continue

        ruta = str(bloque["ruta"])
        if ruta in rutas_vistas:
            ruta = f"{ruta}-{orden:02d}"
        rutas_vistas.add(ruta)

        titulo = str(bloque["title"]).strip()
        md_final = _construir_md_unidad(titulo, cuerpo, figs_bloque, slug)
        nombre_archivo = f"{orden:03d}-{ruta}.md"
        ruta_archivo = carpeta_units / nombre_archivo
        escribir_texto(ruta_archivo, md_final)
        archivos_esperados.add(nombre_archivo)

        try:
            md_rel = ruta_archivo.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            md_rel = ruta_archivo.as_posix()

        temas = inferir_temas(
            f"{' '.join(bloque['breadcrumb'])} {cuerpo}", doc_title, slug
        )
        unidad = Unidad(
            id=f"{slug}::{ruta}",
            doc=slug,
            kind=kind,  # type: ignore[arg-type]
            order=len(unidades) + 1,
            title=titulo,
            breadcrumb=list(bloque["breadcrumb"]),
            pages=[pag_ini, pag_fin],
            markdown_file=md_rel,
            figures=[str(f["id"]) for f in figs_bloque if f.get("id")],
            temas=temas,
            hash=f"sha256:{sha256_texto(md_final)}",
        )
        unidades.append(unidad)

    # Limpiar archivos .md obsoletos de corridas previas (idempotencia)
    for existente in carpeta_units.glob("*.md"):
        if existente.name not in archivos_esperados:
            existente.unlink()

    # Recalcular páginas cubiertas vs ignoradas
    cubiertas: set[int] = set()
    for u in unidades:
        for p in range(u.pages[0], u.pages[1] + 1):
            cubiertas.add(p)
    ignoradas_final = sorted(
        p for p in range(1, total_pages + 1) if p not in cubiertas
    )

    manifiesto = ManifiestoUnidades(
        doc=slug,
        kind=kind,  # type: ignore[arg-type]
        title=doc_title,
        total_pages=total_pages,
        ignored_pages=ignoradas_final,
        units=unidades,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
    payload_manifiesto = manifiesto.model_dump()
    if respuestas_finales_md:
        payload_manifiesto["respuestas_finales_md"] = respuestas_finales_md
    escribir_json(carpeta_units / "manifest.json", payload_manifiesto)
    return manifiesto


def _cargar_catalogo_por_slug(catalogo_path: Path) -> dict[str, dict[str, Any]]:
    if not catalogo_path.is_file():
        return {}
    datos = leer_json(catalogo_path)
    return {d["slug"]: d for d in datos.get("documentos", []) if d.get("slug")}


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Etapa 3: segmenta documentos extraídos en unidades atómicas (data/units/<slug>/)."
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a segmentar (repetible).",
    )
    parser.add_argument(
        "--todos",
        action="store_true",
        help="Segmenta todos los documentos disponibles en data/extracted/.",
    )
    parser.add_argument(
        "--catalogo",
        type=Path,
        default=CATALOGO_PATH,
        help="Ruta al archivo catalogo.json (por defecto data/catalogo.json).",
    )
    parser.add_argument(
        "--extracted-dir",
        type=Path,
        default=EXTRACTED_DIR,
        help="Directorio de salida de 10_extraer.py (por defecto data/extracted).",
    )
    parser.add_argument(
        "--units-dir",
        type=Path,
        default=UNITS_DIR,
        help="Directorio destino de unidades (por defecto data/units).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    catalogo_map = _cargar_catalogo_por_slug(args.catalogo)
    slugs: list[str] = []
    if args.docs:
        slugs = list(dict.fromkeys(args.docs))
    elif args.todos:
        if args.extracted_dir.is_dir():
            slugs = sorted(
                p.name for p in args.extracted_dir.iterdir()
                if p.is_dir() and (p / "doc.md").is_file()
            )
    else:
        parser.error("Indica al menos un --doc <slug> o usa --todos.")

    if not slugs:
        print("No se encontraron documentos extraídos para segmentar.")
        return 0

    errores = 0
    for slug in slugs:
        try:
            manifiesto = segmentar_documento(
                slug,
                doc_meta=catalogo_map.get(slug),
                extracted_dir=args.extracted_dir,
                units_dir=args.units_dir,
            )
            print(
                f"[OK] {slug} ({manifiesto.kind}): {len(manifiesto.units)} unidades, "
                f"{manifiesto.total_pages} págs (ignoradas: {len(manifiesto.ignored_pages)})"
            )
        except Exception as exc:
            errores += 1
            print(f"[ERROR] {slug}: {exc}", file=sys.stderr)

    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
