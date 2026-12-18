#!/usr/bin/env python3
"""Etapa 7 del pipeline: control de calidad determinista del corpus procesado.

Inspecciona los artefactos generados en ``data/`` (sin modificarlos, sin LLM ni red)
y produce un reporte compacto por documento con métricas de extracción, figuras,
fórmulas LaTeX, unidades y validación Pydantic de ejercicios.

Devuelve código de salida distinto de 0 cuando detecta errores graves:
páginas en estado ``error``, JSON inválido contra Pydantic, fórmulas desbalanceadas
o unidades vacías.

Uso:
    python pipeline/50_calidad.py
    python pipeline/50_calidad.py --doc discusion-01 --json-out data/calidad.json
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CATALOGO_PATH,
    CONTENT_DIR,
    EXTRACTED_DIR,
    REPO_ROOT,
    UNITS_DIR,
    escribir_json,
    leer_json,
    resolver_ruta,
)
from pipeline.esquemas import (
    ConjuntoEjercicios,
    Figura,
    ManifiestoUnidades,
    validar_formulas_latex,
)


def evaluar_documento(
    slug: str,
    *,
    doc_meta: dict[str, Any] | None = None,
    extracted_dir: Path = EXTRACTED_DIR,
    units_dir: Path = UNITS_DIR,
    content_dir: Path = CONTENT_DIR,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Calcula métricas de calidad para ``slug`` sin modificar archivos."""
    carpeta_ext = extracted_dir / slug
    state_path = carpeta_ext / "state.json"
    figures_path = carpeta_ext / "figures.json"
    doc_md_path = carpeta_ext / "doc.md"
    manifest_path = units_dir / slug / "manifest.json"
    ejercicios_path = content_dir / f"{slug}.ejercicios.json"

    errores_graves: list[str] = []
    advertencias: list[str] = []

    # 1. Páginas y niveles desde state.json
    paginas_totales = int((doc_meta or {}).get("pages", 0))
    paginas_procesadas = 0
    niveles: dict[str, int] = {}
    paginas_ok = 0
    paginas_revisar: list[int] = []
    paginas_error: list[int] = []

    if state_path.is_file():
        try:
            state = leer_json(state_path)
            pages_map = state.get("pages", {})
            paginas_procesadas = len(pages_map)
            paginas_totales = max(paginas_totales, paginas_procesadas)
            for p_str, info in sorted(pages_map.items(), key=lambda kv: int(kv[0])):
                p_num = int(p_str)
                niv = str(info.get("nivel", 0))
                niveles[niv] = niveles.get(niv, 0) + 1
                est = str(info.get("estado", "error"))
                if est == "ok":
                    paginas_ok += 1
                elif est == "revisar":
                    paginas_revisar.append(p_num)
                else:
                    paginas_error.append(p_num)
        except Exception as exc:
            errores_graves.append(f"state.json ilegible: {exc}")

    if paginas_error:
        errores_graves.append(f"Páginas en error: {paginas_error}")

    porcentaje_niveles = {
        niv: round(cnt * 100.0 / paginas_procesadas, 1)
        for niv, cnt in sorted(niveles.items())
    } if paginas_procesadas else {}

    # 2. Figuras
    figuras_total = 0
    figuras_con_pie = 0
    figuras_sin_pie = 0
    if figures_path.is_file():
        try:
            raw_figs = leer_json(figures_path)
            figuras_total = len(raw_figs)
            for idx, rf in enumerate(raw_figs):
                try:
                    fig = Figura.model_validate(rf)
                    if fig.caption.strip():
                        figuras_con_pie += 1
                    else:
                        figuras_sin_pie += 1
                except ValidationError as exc:
                    errores_graves.append(
                        f"figures.json[{idx}] inválido: {exc.errors()[0]['msg']}"
                    )
        except Exception as exc:
            errores_graves.append(f"figures.json ilegible: {exc}")

    # 3. Fórmulas en doc.md
    errores_formulas: list[str] = []
    if doc_md_path.is_file():
        doc_txt = doc_md_path.read_text(encoding="utf-8")
        for err in validar_formulas_latex(doc_txt):
            errores_formulas.append(f"doc.md: {err}")

    # 4. Unidades y cobertura de páginas
    unidades_total = 0
    unidades_vacias = 0
    paginas_sin_cobertura: list[int] = []
    if manifest_path.is_file():
        try:
            manifiesto = ManifiestoUnidades.model_validate(leer_json(manifest_path))
            unidades_total = len(manifiesto.units)
            cubiertas: set[int] = set(manifiesto.ignored_pages)
            for u in manifiesto.units:
                for p_num in range(u.pages[0], u.pages[1] + 1):
                    cubiertas.add(p_num)
                md_path = resolver_ruta(u.markdown_file, base=repo_root)
                if not md_path.is_file():
                    md_path = units_dir / slug / Path(u.markdown_file).name
                if not md_path.is_file():
                    unidades_vacias += 1
                    errores_graves.append(f"Unidad sin archivo Markdown: {u.id}")
                    continue
                contenido = md_path.read_text(encoding="utf-8").strip()
                lineas_utiles = [
                    ln for ln in contenido.splitlines() if ln.strip() and not ln.startswith("# ")
                ]
                if not lineas_utiles and not u.figures:
                    unidades_vacias += 1
                    errores_graves.append(f"Unidad vacía: {u.id}")
                for err in validar_formulas_latex(contenido):
                    errores_formulas.append(f"{u.id}: {err}")
            if manifiesto.total_pages > 0:
                paginas_sin_cobertura = sorted(
                    p for p in range(1, manifiesto.total_pages + 1) if p not in cubiertas
                )
                if paginas_sin_cobertura:
                    errores_graves.append(
                        f"Páginas sin cobertura en manifest.json: {paginas_sin_cobertura}"
                    )
        except (ValidationError, Exception) as exc:
            errores_graves.append(f"manifest.json inválido: {exc}")

    # 5. Ejercicios
    ejercicios_total = 0
    ejercicios_validos = 0
    ejercicios_invalidos = 0
    ejercicios_con_solucion = 0
    ejercicios_con_video = 0
    if ejercicios_path.is_file():
        try:
            raw_ej = leer_json(ejercicios_path)
            conjunto = ConjuntoEjercicios.model_validate(raw_ej)
            ejercicios_total = len(conjunto.ejercicios)
            ejercicios_validos = ejercicios_total
            for ej in conjunto.ejercicios:
                if ej.solucion.estado != "sin_solucion":
                    ejercicios_con_solucion += 1
                for err in validar_formulas_latex(ej.enunciado_md):
                    errores_formulas.append(f"{ej.id}: {err}")
                for paso in ej.solucion.pasos:
                    for err in validar_formulas_latex(paso.explicacion):
                        errores_formulas.append(f"{ej.id}#paso-{paso.n}: {err}")
                if ej.solucion.respuesta_final_latex:
                    for err in validar_formulas_latex(ej.solucion.respuesta_final_latex):
                        errores_formulas.append(f"{ej.id}#respuesta: {err}")
                if ej.video_explicacion is not None:
                    ejercicios_con_video += 1
                    if ej.video_explicacion.guion_md:
                        for err in validar_formulas_latex(ej.video_explicacion.guion_md):
                            errores_formulas.append(f"{ej.id}#guion: {err}")
        except (ValidationError, Exception) as exc:
            ejercicios_invalidos += 1
            errores_graves.append(f"ejercicios.json inválido: {exc}")

    if errores_formulas:
        errores_graves.append(
            f"Fórmulas desbalanceadas ({len(errores_formulas)}): {errores_formulas[0]}"
        )
    if paginas_revisar:
        advertencias.append(f"Páginas marcadas revisar: {paginas_revisar}")
    if figuras_sin_pie:
        advertencias.append(f"{figuras_sin_pie} figura(s) sin pie")

    pct_solucion = (
        round(ejercicios_con_solucion * 100.0 / ejercicios_validos, 1)
        if ejercicios_validos
        else 0.0
    )

    return {
        "slug": slug,
        "paginas_procesadas": paginas_procesadas,
        "paginas_totales": paginas_totales,
        "paginas_ok": paginas_ok,
        "paginas_revisar": paginas_revisar,
        "paginas_error": paginas_error,
        "porcentaje_niveles": porcentaje_niveles,
        "figuras_total": figuras_total,
        "figuras_con_pie": figuras_con_pie,
        "figuras_sin_pie": figuras_sin_pie,
        "unidades_total": unidades_total,
        "unidades_vacias": unidades_vacias,
        "paginas_sin_cobertura": paginas_sin_cobertura,
        "ejercicios_total": ejercicios_total,
        "ejercicios_validos": ejercicios_validos,
        "ejercicios_invalidos": ejercicios_invalidos,
        "ejercicios_con_solucion_pct": pct_solucion,
        "ejercicios_con_video": ejercicios_con_video,
        "errores_formulas": errores_formulas,
        "advertencias": advertencias,
        "errores_graves": errores_graves,
        "ok": len(errores_graves) == 0,
    }


def _formatear_linea_resumen(m: dict[str, Any]) -> str:
    estado = "OK" if m["ok"] else "ERROR"
    niveles_txt = (
        ", ".join(f"N{k}:{v}%" for k, v in m["porcentaje_niveles"].items()) or "N/A"
    )
    linea = (
        f"[{estado}] {m['slug']} | págs {m['paginas_procesadas']}/{m['paginas_totales']} "
        f"({niveles_txt}) | revisar={len(m['paginas_revisar'])} error={len(m['paginas_error'])} | "
        f"figs={m['figuras_total']} (sin_pie={m['figuras_sin_pie']}) | "
        f"unidades={m['unidades_total']} (vacías={m['unidades_vacias']}) | "
        f"ej={m['ejercicios_validos']}/{m['ejercicios_total']} "
        f"(sol={m['ejercicios_con_solucion_pct']}%) | "
        f"fórmulas_err={len(m['errores_formulas'])}"
    )
    if m["errores_graves"]:
        linea += "\n   ! " + " ; ".join(m["errores_graves"])
    return linea


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Etapa 7: reporte compacto de control de calidad del corpus EYM."
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a auditar (repetible). Si se omite, audita todos los disponibles.",
    )
    parser.add_argument("--catalogo", type=Path, default=CATALOGO_PATH)
    parser.add_argument("--extracted-dir", type=Path, default=EXTRACTED_DIR)
    parser.add_argument("--units-dir", type=Path, default=UNITS_DIR)
    parser.add_argument("--content-dir", type=Path, default=CONTENT_DIR)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Ruta opcional para guardar el reporte JSON (p. ej. data/calidad.json).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    catalogo_map: dict[str, dict[str, Any]] = {}
    if args.catalogo.is_file():
        catalogo_map = {
            d["slug"]: d
            for d in leer_json(args.catalogo).get("documentos", [])
            if d.get("slug")
        }

    if args.docs:
        slugs = list(dict.fromkeys(args.docs))
    else:
        disponibles: set[str] = set()
        for carpeta in (args.extracted_dir, args.units_dir):
            if carpeta.is_dir():
                for p in carpeta.iterdir():
                    if p.is_dir():
                        disponibles.add(p.name)
        slugs = sorted(disponibles)

    reportes = [
        evaluar_documento(
            slug,
            doc_meta=catalogo_map.get(slug),
            extracted_dir=args.extracted_dir,
            units_dir=args.units_dir,
            content_dir=args.content_dir,
        )
        for slug in slugs
    ]

    for rep in reportes:
        print(_formatear_linea_resumen(rep))

    resumen = {
        "documentos": len(reportes),
        "ok": sum(1 for r in reportes if r["ok"]),
        "con_errores_graves": sum(1 for r in reportes if not r["ok"]),
        "reportes": reportes,
    }
    if len(reportes) > 1:
        tot_pags = sum(r["paginas_procesadas"] for r in reportes)
        tot_figs = sum(r["figuras_total"] for r in reportes)
        tot_sin_pie = sum(r["figuras_sin_pie"] for r in reportes)
        tot_units = sum(r["unidades_total"] for r in reportes)
        tot_ej = sum(r["ejercicios_total"] for r in reportes)
        print(
            f"TOTAL: {resumen['documentos']} docs ({resumen['ok']} OK, "
            f"{resumen['con_errores_graves']} con errores) | págs={tot_pags} | "
            f"figs={tot_figs} (sin_pie={tot_sin_pie}) | unidades={tot_units} | ej={tot_ej}"
        )
    if args.json_out is not None:
        escribir_json(args.json_out, resumen)
        print(f"Reporte JSON escrito en {args.json_out}")

    return 1 if resumen["con_errores_graves"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
