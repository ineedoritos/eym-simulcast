#!/usr/bin/env python3
"""Regenera la carpeta data/ completa a partir del corpus fuente original.

Ejecuta en secuencia las etapas ya implementadas del pipeline:
1. Inventario y deduplicación (`00_inventario.py` -> `data/catalogo.json`)
2. Normalización de únicos (`10_extraer.py --solo-normalizar` -> `data/raw/`)
3. Extracción nivel 0 (`10_extraer.py` -> `data/extracted/<slug>/`), salvo `--sin-extraer`

Uso:
    python pipeline/regenerar_data.py
    python pipeline/regenerar_data.py --sin-extraer
    python pipeline/regenerar_data.py --doc discusion-01 --doc guia-lab-02
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import CATALOGO_PATH, CORPUS_DIR, resolver_ruta


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Construye los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Recrea data/ (catálogo, data/raw/ y extracción nivel 0) desde el corpus fuente."
    )
    parser.add_argument(
        "--fuente",
        type=Path,
        default=CORPUS_DIR,
        help="Carpeta fuente del corpus (solo lectura).",
    )
    parser.add_argument(
        "--catalogo",
        type=Path,
        default=CATALOGO_PATH,
        help="Ruta de salida para catalogo.json.",
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug específico a extraer (puede repetirse). Si se omite, extrae todos los digital_texto pendientes.",
    )
    parser.add_argument(
        "--limite",
        type=int,
        default=None,
        help="Máximo número de documentos a extraer.",
    )
    parser.add_argument(
        "--sin-extraer",
        action="store_true",
        help="Solo genera catalogo.json y normaliza data/raw/, sin extraer páginas.",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Fuerza reextracción ignorando caché previa.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Ejecuta inventario, normalización y extracción nivel 0."""
    args = parse_args(argv)
    fuente = resolver_ruta(args.fuente)
    catalogo = resolver_ruta(args.catalogo)

    inventario = importlib.import_module("pipeline.00_inventario")
    extraer = importlib.import_module("pipeline.10_extraer")

    rc_inv = inventario.main(["--fuente", str(fuente), "--salida", str(catalogo)])
    if rc_inv != 0:
        return rc_inv

    rc_norm = extraer.main(["--catalogo", str(catalogo), "--solo-normalizar"])
    if rc_norm != 0:
        return rc_norm

    if args.sin_extraer:
        return 0

    cmd_ext = ["--catalogo", str(catalogo)]
    if args.docs:
        for slug in args.docs:
            cmd_ext.extend(["--doc", slug])
    else:
        cmd_ext.append("--solo-pendientes")
    if args.limite is not None:
        cmd_ext.extend(["--limite", str(args.limite)])
    if args.forzar:
        cmd_ext.append("--forzar")

    return extraer.main(cmd_ext)


if __name__ == "__main__":
    raise SystemExit(main())
