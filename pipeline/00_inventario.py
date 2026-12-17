#!/usr/bin/env python3
"""Etapa 0 del pipeline: inventario y deduplicación del corpus EYM.

Recorre la carpeta fuente en modo solo lectura, calcula SHA-256, detecta
duplicados exactos por hash y casi duplicados por texto normalizado, extrae
metadatos básicos de PDFs y JPEGs, clasifica cada documento por tipo y nivel de
extracción y escribe el catálogo en ``data/catalogo.json``.

Uso:
    python pipeline/00_inventario.py
    python pipeline/00_inventario.py --fuente RUTA --salida RUTA
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf
from PIL import Image

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CATALOGO_PATH,
    CORPUS_DIR,
    REPO_ROOT,
    escribir_json,
    resolver_ruta,
    sha256_archivo,
    slugify,
)

EXTENSIONES_PDF = {".pdf"}
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png"}
EXTENSIONES_VALIDAS = EXTENSIONES_PDF | EXTENSIONES_IMAGEN

RAW_GRUPO_POR_KIND = {
    "libro": "libros",
    "presentacion": "presentaciones",
    "clase": "clases",
    "guia_lab": "guias",
    "rubrica": "rubricas",
    "discusion": "discusiones",
    "repaso": "repasos",
    "evaluacion": "evaluaciones",
    "imagen": "imagenes",
}

# Mapeo canónico estable (ruta relativa POSIX -> (slug, kind, título))
CANONICOS_CONOCIDOS: dict[str, tuple[str, str, str]] = {
    # Discusiones (6)
    "Discusiones/DISCUSION N1 - EYM.pdf": ("discusion-01", "discusion", "Discusión N1 — EYM"),
    "Discusiones/DISCUSIÓN N2 - EYM.pdf": ("discusion-02", "discusion", "Discusión N2 — EYM"),
    "Discusiones/DISCUSIÓN N3 - EYM.pdf": ("discusion-03", "discusion", "Discusión N3 — EYM"),
    "Discusiones/DISCUSIÓN N4 - EYM.pdf": ("discusion-04", "discusion", "Discusión N4 — EYM"),
    "Discusiones/DISCUSION N5 - EYM.pdf": ("discusion-05", "discusion", "Discusión N5 — EYM"),
    "Discusiones/DISCUSION N6 - EYM.pdf": ("discusion-06", "discusion", "Discusión N6 — EYM"),
    # Guías de laboratorio (9)
    "Guías de lab/GUIA DE  LABORATORIO 1.pdf": ("guia-lab-01", "guia_lab", "Guía de laboratorio 1"),
    "Guías de lab/GUIA DE LABORATORIO 2.pdf": ("guia-lab-02", "guia_lab", "Guía de laboratorio 2"),
    "Guías de lab/GUIA DE LABORATORIO 3.pdf": ("guia-lab-03", "guia_lab", "Guía de laboratorio 3"),
    "Guías de lab/GUIA DE LABORATORIO  4.pdf": ("guia-lab-04", "guia_lab", "Guía de laboratorio 4"),
    "Guías de lab/GUIA DE LABORATORIO 5.pdf": ("guia-lab-05", "guia_lab", "Guía de laboratorio 5"),
    "Guías de lab/GUIA DE LABORATORIO 6.pdf": ("guia-lab-06", "guia_lab", "Guía de laboratorio 6"),
    "Guías de lab/GUIA DE LABORATORIO 7.pdf": ("guia-lab-07", "guia_lab", "Guía de laboratorio 7"),
    "Guías de lab/GUIA DE LABORATORIO 8.pdf": ("guia-lab-08", "guia_lab", "Guía de laboratorio 8"),
    "Guías de lab/GUIA DE LABORATORIO 9.pdf": ("guia-lab-09", "guia_lab", "Guía de laboratorio 9"),
    # Rúbricas (9)
    "V2/Lab/Guia 1/RUBRICA.pdf": ("rubrica-lab-01", "rubrica", "Rúbrica de laboratorio 1"),
    "V2/Lab/Guia 2/RUBRICA.pdf": ("rubrica-lab-02", "rubrica", "Rúbrica de laboratorio 2"),
    "V2/Lab/Guia 3/RUBRICA.pdf": ("rubrica-lab-03", "rubrica", "Rúbrica de laboratorio 3"),
    "V2/Lab/Guia 4/RUBRICA.pdf": ("rubrica-lab-04", "rubrica", "Rúbrica de laboratorio 4"),
    "V2/Lab/Guia 5/RUBRICA.pdf": ("rubrica-lab-05", "rubrica", "Rúbrica de laboratorio 5"),
    "V2/Lab/Guia 6/RUBRICA.pdf": ("rubrica-lab-06", "rubrica", "Rúbrica de laboratorio 6"),
    "V2/Lab/Guia 7/RUBRICA 7.pdf": ("rubrica-lab-07", "rubrica", "Rúbrica de laboratorio 7"),
    "V2/Lab/Guia 8/RUBRICA.pdf": ("rubrica-lab-08", "rubrica", "Rúbrica de laboratorio 8"),
    "V2/Lab/Guia 9/RUBRICA.pdf": ("rubrica-lab-09", "rubrica", "Rúbrica de laboratorio 9"),
    # Presentaciones (13)
    "Presentaciones/Semana 1 - Ley de Coulomb.pdf": ("semana-01-ley-de-coulomb", "presentacion", "Semana 1 — Ley de Coulomb"),
    "Presentaciones/Semana 2 - Campo Eléctrico.pdf": ("semana-02-campo-electrico", "presentacion", "Semana 2 — Campo eléctrico"),
    "Presentaciones/Semana 3 Campo Eléctrico Cont.pdf": ("semana-03-campo-electrico-cont", "presentacion", "Semana 3 — Campo eléctrico (cont.)"),
    "Presentaciones/Semana 4 Dipolo Eléctrico - Flujo E - Ley de Gauss.pdf": ("semana-04-dipolo-flujo-gauss", "presentacion", "Semana 4 — Dipolo eléctrico, flujo y ley de Gauss"),
    "Presentaciones/Semana 5 Potencial E de Cargas Puntuales.pdf": ("semana-05-potencial-cargas-puntuales", "presentacion", "Semana 5 — Potencial de cargas puntuales"),
    "Presentaciones/Semana 7 V de Distribución Homogenea y S Equipotenciales.pdf": ("semana-07-potencial-distribucion-equipotenciales", "presentacion", "Semana 7 — Potencial de distribución y superficies equipotenciales"),
    "Presentaciones/Semana 8 Capacitancia y C Eq.pdf": ("semana-08-capacitancia-c-eq", "presentacion", "Semana 8 — Capacitancia y capacitores equivalentes"),
    "Presentaciones/Semana 10 Corriente Eléctrica y Resistencias.pdf": ("semana-10-corriente-resistencias", "presentacion", "Semana 10 — Corriente eléctrica y resistencias"),
    "Presentaciones/Semana 11 FEM y Circuitos CD.pdf": ("semana-11-fem-circuitos-cd", "presentacion", "Semana 11 — FEM y circuitos de CD"),
    "Presentaciones/Semana 12 Circuitos RC.pdf": ("semana-12-circuitos-rc", "presentacion", "Semana 12 — Circuitos RC"),
    "Presentaciones/Semana 13 Campo Magnetico.pdf": ("semana-13-campo-magnetico", "presentacion", "Semana 13 — Campo magnético"),
    "Presentaciones/Semana 14 Fuentes de M y Biot-Savart.pdf": ("semana-14-fuentes-m-biot-savart", "presentacion", "Semana 14 — Fuentes de campo magnético y Biot-Savart"),
    "Presentaciones/Semana 16 y 17 Ley de Faraday, Lens y FEM de Mov.pdf": ("semana-16-17-faraday-lenz-fem-mov", "presentacion", "Semana 16–17 — Faraday, Lenz y FEM de movimiento"),
    # Clases de teórico (17)
    "V2/Teórico/EYM CLASE 1 S1.pdf": ("clase-1-s1", "clase", "Clase 1 — Semana 1"),
    "V2/Teórico/EYM CLASE 2 S1.pdf": ("clase-2-s1", "clase", "Clase 2 — Semana 1"),
    "V2/Teórico/EYM CLASE 1 S2.pdf": ("clase-1-s2", "clase", "Clase 1 — Semana 2"),
    "V2/Teórico/EYM CLASE 2 S2.pdf": ("clase-2-s2", "clase", "Clase 2 — Semana 2"),
    "V2/Teórico/CLASE 1 Y 2 S3 EYM.pdf": ("clase-1-2-s3", "clase", "Clases 1 y 2 — Semana 3"),
    "V2/Teórico/EYM CLASE 1 Y 2 S4.pdf": ("clase-1-2-s4", "clase", "Clases 1 y 2 — Semana 4"),
    "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 5.pdf": ("clase-1-2-semana-05", "clase", "Clases 1 y 2 — Semana 5"),
    "V2/Teórico/EYM CLASE 1 SEMANA 6.pdf": ("clase-1-semana-06", "clase", "Clase 1 — Semana 6"),
    "V2/Teórico/CLASES ENERGIA Y POTENCIAL ELECTRICO SEMANA 7.pdf": ("clase-energia-potencial-semana-07", "clase", "Energía y potencial eléctrico — Semana 7"),
    "V2/Teórico/CLASES CAPACITORES PARTE I SEMANA 8.pdf": ("clase-capacitores-i-semana-08", "clase", "Capacitores parte I — Semana 8"),
    "V2/Teórico/CLASES CAPACITORES PARTE II SEMANA 10.pdf": ("clase-capacitores-ii-semana-10", "clase", "Capacitores parte II — Semana 10"),
    "V2/Teórico/CLASES CORRIENTE ELECTRICA Y FEM SEMANA 11.pdf": ("clase-corriente-fem-semana-11", "clase", "Corriente eléctrica y FEM — Semana 11"),
    "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 12.pdf": ("clase-1-2-semana-12", "clase", "Clases 1 y 2 — Semana 12"),
    "V2/Teórico/EYM CLASES 1 Y 2 SEMANA 14.pdf": ("clase-1-2-semana-14", "clase", "Clases 1 y 2 — Semana 14"),
    "V2/Teórico/EYM CLASE 1 Y 2 SEMANA 16.pdf": ("clase-1-2-semana-16", "clase", "Clases 1 y 2 — Semana 16"),
    "V2/Teórico/EYM CLASE 1 SEMANA 17.pdf": ("clase-1-semana-17", "clase", "Clase 1 — Semana 17"),
    "V2/Teórico/CONTINUACION LEY DE AMPERE Y LEY DE FARADAY PARTE I SEMANA 17.pdf": ("clase-ampere-faraday-i-semana-17", "clase", "Ley de Ampère y ley de Faraday (parte I) — Semana 17"),
    # Repasos (2)
    "V2/Teórico/Guías/EJERCICIOS REPASO PARCIAL I EYM.pdf": ("repaso-parcial-1", "repaso", "Ejercicios de repaso — Parcial I"),
    "V2/Teórico/Guías/PROBLEMAS REPASO PARCIAL II EYM.pdf": ("repaso-parcial-2", "repaso", "Problemas de repaso — Parcial II"),
    # Evaluación escaneada (1)
    "Parciales teóricos/Evaluaciones EYM 01-2025.pdf": ("evaluaciones-eym-01-2025", "evaluacion", "Evaluaciones EYM 01-2025"),
    # Imágenes canónicas (3)
    "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.32 PM.jpeg": ("trabajo-parcial-4-img-01", "imagen", "Trabajo autónomo Parcial IV — imagen 1"),
    "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.34 PM.jpeg": ("trabajo-parcial-4-img-02", "imagen", "Trabajo autónomo Parcial IV — imagen 2"),
    "Trabajos autónomos/Parcial IV/WhatsApp Image 2026-10-30 at 5.47.37 PlM.jpeg": ("trabajo-parcial-4-img-03", "imagen", "Trabajo autónomo Parcial IV — imagen 3"),
}

_ESPACIOS_RE = re.compile(r"\s+")


def _normalizar_texto(texto: str) -> str:
    return _ESPACIOS_RE.sub(" ", texto).strip().lower()


def _prioridad_ruta(rel_posix: str) -> tuple[int, int, str]:
    """Menor tupla = mayor prioridad para elegir el archivo principal."""
    es_conocido = 0 if rel_posix in CANONICOS_CONOCIDOS else 1
    if rel_posix.startswith("Discusiones/"):
        grupo = 0
    elif rel_posix.startswith("Guías de lab/"):
        grupo = 1
    elif rel_posix.startswith("Presentaciones/"):
        grupo = 2
    elif rel_posix.startswith("Parciales teóricos/"):
        grupo = 3
    elif rel_posix.startswith("Trabajos autónomos/"):
        grupo = 4
    elif rel_posix.startswith("V2/Teórico/"):
        grupo = 5
    elif rel_posix.startswith("V2/Lab/"):
        grupo = 6
    else:
        grupo = 7
    return (es_conocido, grupo, len(rel_posix), rel_posix)


def _inferir_identidad(rel_posix: str, slugs_usados: set[str]) -> tuple[str, str, str]:
    """Devuelve ``(slug, kind, title)`` estable para ``rel_posix``."""
    if rel_posix in CANONICOS_CONOCIDOS:
        slug, kind, title = CANONICOS_CONOCIDOS[rel_posix]
        slugs_usados.add(slug)
        return slug, kind, title

    p = Path(rel_posix)
    nombre = p.stem
    ext = p.suffix.lower()
    upper = rel_posix.upper()

    if ext in EXTENSIONES_IMAGEN:
        kind = "imagen"
    elif rel_posix.startswith("Discusiones/") or "DISCUSION" in upper or "DISCUSIÓN" in upper:
        kind = "discusion"
    elif "RUBRICA" in upper:
        kind = "rubrica"
    elif rel_posix.startswith("Guías de lab/") or rel_posix.startswith("V2/Lab/"):
        kind = "guia_lab"
    elif rel_posix.startswith("Presentaciones/"):
        kind = "presentacion"
    elif rel_posix.startswith("V2/Teórico/Guías/"):
        kind = "repaso"
    elif rel_posix.startswith("V2/Teórico/"):
        kind = "clase"
    elif rel_posix.startswith("Parciales"):
        kind = "evaluacion"
    elif "libros/" in rel_posix.lower():
        kind = "libro"
    else:
        kind = "libro"

    base_slug = slugify(nombre) or "documento"
    if kind == "libro" and not base_slug.startswith("libro-"):
        base_slug = f"libro-{base_slug}"

    slug = base_slug
    idx = 2
    while slug in slugs_usados:
        slug = f"{base_slug}-{idx}"
        idx += 1
    slugs_usados.add(slug)
    return slug, kind, nombre


def _clasificar_pdf(
    kind: str,
    chars_por_pagina: float,
    imagenes_por_pagina: float,
    dibujos_por_pagina: float,
) -> tuple[str, int]:
    """Aplica la heurística de clasificación de ``arquitectura-extraccion.md`` §4."""
    if chars_por_pagina < 50:
        return "escaneado", 1
    if chars_por_pagina >= 800:
        return "digital_texto", 0
    if kind in ("presentacion", "clase") or (
        50 <= chars_por_pagina <= 700 and (dibujos_por_pagina >= 5 or imagenes_por_pagina >= 1)
    ):
        return "diapositiva_visual", 1
    return "mixto", 1


def _analizar_pdf(ruta: Path, kind: str) -> tuple[dict[str, Any], str]:
    """Extrae metadatos de un PDF sin modificarlo y devuelve ``(meta, texto_norm)``."""
    with pymupdf.open(ruta) as doc:
        total_paginas = doc.page_count
        encrypted = bool(doc.is_encrypted)
        toc = [
            {"level": int(lvl), "title": str(tit).strip(), "page": int(pg)}
            for lvl, tit, pg in doc.get_toc(simple=True)
        ]

        if total_paginas <= 10:
            indices_muestra = list(range(total_paginas))
        else:
            paso = total_paginas / 10.0
            indices_muestra = sorted({min(total_paginas - 1, int(i * paso)) for i in range(10)})

        chars_muestra = 0
        imagenes_muestra = 0
        dibujos_muestra = 0
        for idx in indices_muestra:
            pagina = doc.load_page(idx)
            chars_muestra += len(pagina.get_text("text").strip())
            imagenes_muestra += len(pagina.get_images(full=True))
            dibujos_muestra += len(pagina.get_drawings())

        n_muestra = max(1, len(indices_muestra))
        chars_p = chars_muestra / n_muestra
        imgs_p = imagenes_muestra / n_muestra
        dibs_p = dibujos_muestra / n_muestra
        clase, nivel = _clasificar_pdf(kind, chars_p, imgs_p, dibs_p)

        texto_norm = ""
        if chars_p >= 200 and total_paginas <= 50:
            partes = [doc.load_page(i).get_text("text") for i in range(total_paginas)]
            texto_norm = _normalizar_texto("\n".join(partes))

    meta = {
        "pages": total_paginas,
        "encrypted": encrypted,
        "toc": toc,
        "clase": clase,
        "nivel": nivel,
        "chars_muestra": chars_muestra,
        "imagenes_muestra": imagenes_muestra,
        "dibujos_muestra": dibujos_muestra,
    }
    return meta, texto_norm


def _analizar_imagen(ruta: Path) -> dict[str, Any]:
    with Image.open(ruta) as img:
        width, height = img.size
    return {
        "pages": 1,
        "encrypted": False,
        "toc": [],
        "clase": "imagen",
        "nivel": 1,
        "width": width,
        "height": height,
    }


def _formatear_source_path(ruta: Path) -> str:
    try:
        return ruta.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return ruta.resolve().as_posix()


def construir_inventario(
    fuente: Path,
    *,
    umbral_similitud: float = 0.985,
) -> dict[str, Any]:
    """Recorre ``fuente`` y genera el diccionario completo del catálogo."""
    if not fuente.exists() or not fuente.is_dir():
        raise FileNotFoundError(f"La carpeta fuente no existe o no es un directorio: {fuente}")

    archivos = sorted(
        (
            p
            for p in fuente.rglob("*")
            if p.is_file() and p.suffix.lower() in EXTENSIONES_VALIDAS
        ),
        key=lambda p: p.relative_to(fuente).as_posix(),
    )
    if not archivos:
        raise ValueError(f"La carpeta fuente no contiene PDFs ni imágenes válidas: {fuente}")

    por_hash: dict[str, list[tuple[Path, str]]] = {}
    for archivo in archivos:
        rel_posix = archivo.relative_to(fuente).as_posix()
        digest = sha256_archivo(archivo)
        por_hash.setdefault(digest, []).append((archivo, rel_posix))

    pdfs_unicos_hash = 0
    imagenes_unicas_hash = 0
    slugs_usados: set[str] = set()
    duplicados_exactos_reg: list[dict[str, Any]] = []
    candidatos: list[dict[str, Any]] = []
    textos_por_rel: dict[str, str] = {}

    for digest, grupo in sorted(
        por_hash.items(),
        key=lambda item: min(_prioridad_ruta(rel) for _, rel in item[1]),
    ):
        grupo_ordenado = sorted(grupo, key=lambda item: _prioridad_ruta(item[1]))
        principal_path, principal_rel = grupo_ordenado[0]
        ext = principal_path.suffix.lower()
        if ext in EXTENSIONES_PDF:
            pdfs_unicos_hash += 1
        else:
            imagenes_unicas_hash += 1

        slug, kind, title = _inferir_identidad(principal_rel, slugs_usados)
        raw_grupo = RAW_GRUPO_POR_KIND[kind]
        raw_path = f"data/raw/{raw_grupo}/{slug}{ext}"

        dups_rel = [rel for _, rel in grupo_ordenado[1:]]
        for rel_dup in dups_rel:
            duplicados_exactos_reg.append(
                {
                    "canonico_slug": slug,
                    "canonico_source_path": _formatear_source_path(principal_path),
                    "source_path": _formatear_source_path(fuente / rel_dup),
                    "rel_path": rel_dup,
                    "sha256": digest,
                }
            )

        if ext in EXTENSIONES_PDF:
            meta, texto_norm = _analizar_pdf(principal_path, kind)
            if texto_norm:
                textos_por_rel[principal_rel] = texto_norm
        else:
            meta = _analizar_imagen(principal_path)

        entrada = {
            "slug": slug,
            "kind": kind,
            "title": title,
            "source_path": _formatear_source_path(principal_path),
            "rel_path": principal_rel,
            "raw_path": raw_path,
            "sha256": digest,
            **meta,
            "duplicates": [
                _formatear_source_path(fuente / rel_dup) for rel_dup in dups_rel
            ],
            "casi_duplicados": [],
            "estado": "pendiente",
        }
        candidatos.append(entrada)

    # Detección de casi duplicados por texto normalizado (p. ej. V2/Lab/Guia 2..9 vs Guías de lab/)
    candidatos_ordenados = sorted(
        candidatos, key=lambda d: _prioridad_ruta(d["rel_path"])
    )
    descartados_casi: set[str] = set()
    casi_duplicados_reg: list[dict[str, Any]] = []

    for i, base in enumerate(candidatos_ordenados):
        rel_base = base["rel_path"]
        if rel_base in descartados_casi:
            continue
        txt_base = textos_por_rel.get(rel_base, "")
        if len(txt_base) < 200 or base["kind"] == "rubrica":
            continue

        for otro in candidatos_ordenados[i + 1 :]:
            rel_otro = otro["rel_path"]
            if rel_otro in descartados_casi or otro["kind"] != base["kind"]:
                continue
            txt_otro = textos_por_rel.get(rel_otro, "")
            if len(txt_otro) < 200:
                continue
            largo_min = min(len(txt_base), len(txt_otro))
            largo_max = max(len(txt_base), len(txt_otro))
            if largo_min / largo_max < 0.85:
                continue

            similitud = difflib.SequenceMatcher(None, txt_base, txt_otro).ratio()
            if similitud >= umbral_similitud:
                descartados_casi.add(rel_otro)
                info_casi = {
                    "source_path": otro["source_path"],
                    "rel_path": rel_otro,
                    "sha256": otro["sha256"],
                    "similitud": round(similitud, 4),
                }
                base["casi_duplicados"].append(info_casi)
                casi_duplicados_reg.append(
                    {
                        "canonico_slug": base["slug"],
                        "canonico_source_path": base["source_path"],
                        **info_casi,
                    }
                )

    canonicos = [d for d in candidatos if d["rel_path"] not in descartados_casi]
    for doc in canonicos:
        doc.pop("rel_path", None)
    for item in duplicados_exactos_reg:
        item.pop("rel_path", None)
    for item in casi_duplicados_reg:
        item.pop("rel_path", None)

    por_kind = dict(sorted(Counter(d["kind"] for d in canonicos).items()))
    por_clase = dict(sorted(Counter(d["clase"] for d in canonicos).items()))

    return {
        "version": 1,
        "generado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fuente": _formatear_source_path(fuente),
        "resumen": {
            "total_archivos": len(archivos),
            "pdfs_unicos_hash": pdfs_unicos_hash,
            "imagenes_unicas_hash": imagenes_unicas_hash,
            "canonicos": len(canonicos),
            "duplicados_exactos": len(duplicados_exactos_reg),
            "casi_duplicados": len(casi_duplicados_reg),
            "por_kind": por_kind,
            "por_clase": por_clase,
        },
        "documentos": canonicos,
        "duplicados_exactos": duplicados_exactos_reg,
        "casi_duplicados": casi_duplicados_reg,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Etapa 0: inventaria y deduplica el corpus EYM hacia data/catalogo.json."
    )
    parser.add_argument(
        "--fuente",
        default=str(CORPUS_DIR),
        help="Carpeta fuente del corpus (solo lectura).",
    )
    parser.add_argument(
        "--salida",
        default=str(CATALOGO_PATH),
        help="Ruta del archivo catalogo.json de salida.",
    )
    parser.add_argument(
        "--umbral-similitud",
        type=float,
        default=0.985,
        help="Umbral de similitud [0-1] para detectar casi duplicados por texto.",
    )
    args = parser.parse_args(argv)

    fuente = resolver_ruta(args.fuente)
    salida = resolver_ruta(args.salida)

    try:
        catalogo = construir_inventario(
            fuente, umbral_similitud=args.umbral_similitud
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    escribir_json(salida, catalogo)
    r = catalogo["resumen"]
    print(f"Catálogo generado: {salida}")
    print(
        f"Archivos={r['total_archivos']} | PDFs únicos={r['pdfs_unicos_hash']} | "
        f"Imágenes únicas={r['imagenes_unicas_hash']}"
    )
    print(
        f"Canónicos={r['canonicos']} | Duplicados exactos={r['duplicados_exactos']} | "
        f"Casi duplicados={r['casi_duplicados']}"
    )
    print(f"Por kind: {r['por_kind']}")
    print(f"Por clase: {r['por_clase']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
