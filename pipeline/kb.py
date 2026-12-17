#!/usr/bin/env python3
"""CLI compacto de consulta sobre ``data/eym.sqlite`` (0 PDFs abiertos).

Permite a los agentes y al usuario buscar y consultar unidades, índices y
ejercicios directamente desde SQLite/FTS5 con salidas compactas y truncadas.

Uso:
    python pipeline/kb.py buscar "coulomb" --limit 5
    python pipeline/kb.py indice discusion-01
    python pipeline/kb.py unidad discusion-01::problema-07 --max-chars 4000
    python pipeline/kb.py ejercicio discusion-01::problema-07#ej-01
    python pipeline/kb.py stats
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import DB_PATH

_TOKEN_RE = re.compile(r"[0-9A-Za-zÁÉÍÓÚáéíóúÑñÜü]+")


def resolver_db_path(cli_db: Path | None = None) -> Path:
    if cli_db is not None:
        return cli_db
    env_db = os.environ.get("EYM_DB_PATH")
    if env_db:
        return Path(env_db)
    return DB_PATH


def construir_consulta_fts(consulta: str) -> str:
    """Convierte texto libre en una expresión FTS5 segura (AND entre términos)."""
    tokens = _TOKEN_RE.findall(consulta.strip())
    if not tokens:
        return ""
    return " ".join(f'"{t}"*' for t in tokens)


def _abrir_solo_lectura(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise FileNotFoundError(
            f"No existe la base de conocimiento {db_path}. Ejecuta primero: python pipeline/40_indexar.py"
        )
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def buscar_unidades(
    conn: sqlite3.Connection,
    consulta: str,
    *,
    doc: str | None = None,
    tipo: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Busca en ``units_fts`` tolerando tildes y devuelve resultados compactos."""
    fts_query = construir_consulta_fts(consulta)
    if not fts_query:
        return []

    sql = """
        SELECT
            u.id AS unit_id,
            u.title AS titulo,
            u.doc AS doc,
            u.kind AS kind,
            u.page_start AS pagina,
            snippet(units_fts, 5, '[', ']', '...', 18) AS extracto
        FROM units_fts
        JOIN units u ON u.id = units_fts.unit_id
        WHERE units_fts MATCH ?
    """
    params: list[Any] = [fts_query]
    if doc:
        sql += " AND u.doc = ?"
        params.append(doc)
    if tipo:
        sql += " AND u.kind = ?"
        params.append(tipo)
    sql += " ORDER BY bm25(units_fts) LIMIT ?"
    params.append(max(1, min(limit, 50)))

    rows = conn.execute(sql, params).fetchall()
    return [
        {
            "unit_id": r["unit_id"],
            "titulo": r["titulo"],
            "doc": r["doc"],
            "kind": r["kind"],
            "pagina": r["pagina"],
            "extracto": (r["extracto"] or "").replace("\n", " ").strip(),
        }
        for r in rows
    ]


def obtener_unidad(
    conn: sqlite3.Connection,
    unit_id: str,
    *,
    max_chars: int = 4000,
) -> dict[str, Any] | None:
    """Devuelve el detalle compacto de una unidad recortado a ``max_chars``."""
    row = conn.execute(
        """
        SELECT id, doc, kind, order_num, title, breadcrumb_json,
               page_start, page_end, content_md, figures_json, temas_json
        FROM units
        WHERE id = ?
        """,
        (unit_id,),
    ).fetchone()
    if row is None:
        return None

    contenido = row["content_md"] or ""
    truncado = False
    if max_chars > 0 and len(contenido) > max_chars:
        contenido = contenido[:max_chars].rstrip() + "\n\n[... truncado ...]"
        truncado = True

    ejercicios = [
        {
            "id": er["id"],
            "numero": er["numero"],
            "titulo": er["titulo"],
            "solucion_estado": er["solucion_estado"],
        }
        for er in conn.execute(
            "SELECT id, numero, titulo, solucion_estado FROM exercises WHERE unit_id = ? ORDER BY id",
            (unit_id,),
        ).fetchall()
    ]

    return {
        "unit_id": row["id"],
        "doc": row["doc"],
        "kind": row["kind"],
        "order": row["order_num"],
        "titulo": row["title"],
        "breadcrumb": json.loads(row["breadcrumb_json"] or "[]"),
        "pages": [row["page_start"], row["page_end"]],
        "figures": json.loads(row["figures_json"] or "[]"),
        "temas": json.loads(row["temas_json"] or "[]"),
        "ejercicios": ejercicios,
        "truncado": truncado,
        "contenido_md": contenido,
    }


def obtener_ejercicio(conn: sqlite3.Connection, exercise_id: str) -> dict[str, Any] | None:
    """Devuelve el JSON completo de un ejercicio y su solución."""
    row = conn.execute(
        """
        SELECT e.*, s.estado AS s_estado, s.respuesta_final_latex, s.pasos_json
        FROM exercises e
        LEFT JOIN solutions s ON s.exercise_id = e.id
        WHERE e.id = ?
        """,
        (exercise_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "doc": row["doc"],
        "unit_id": row["unit_id"],
        "numero": row["numero"],
        "titulo": row["titulo"],
        "enunciado_md": row["enunciado_md"],
        "figuras": json.loads(row["figuras_json"] or "[]"),
        "temas": json.loads(row["temas_json"] or "[]"),
        "dificultad": row["dificultad"],
        "source": {
            "doc": row["doc"],
            "page": row["source_page"],
            "bbox": json.loads(row["source_bbox_json"]) if row["source_bbox_json"] else None,
        },
        "solucion": {
            "estado": row["s_estado"] or row["solucion_estado"],
            "respuesta_final_latex": row["respuesta_final_latex"],
            "pasos": json.loads(row["pasos_json"] or "[]"),
        },
        "metodo": row["metodo"],
    }


def obtener_indice(conn: sqlite3.Connection, slug: str) -> dict[str, Any] | None:
    """Devuelve el mapa compacto de unidades (títulos y páginas) de un documento."""
    doc_row = conn.execute(
        "SELECT slug, kind, title, pages, estado FROM documents WHERE slug = ?",
        (slug,),
    ).fetchone()
    if doc_row is None:
        return None

    units = conn.execute(
        """
        SELECT u.id, u.order_num, u.title, u.page_start, u.page_end,
               COUNT(e.id) AS ejercicios_count
        FROM units u
        LEFT JOIN exercises e ON e.unit_id = u.id
        WHERE u.doc = ?
        GROUP BY u.id
        ORDER BY u.order_num ASC
        """,
        (slug,),
    ).fetchall()

    return {
        "slug": doc_row["slug"],
        "kind": doc_row["kind"],
        "title": doc_row["title"],
        "pages": doc_row["pages"],
        "estado": doc_row["estado"],
        "unidades": [
            {
                "unit_id": u["id"],
                "order": u["order_num"],
                "titulo": u["title"],
                "pages": [u["page_start"], u["page_end"]],
                "ejercicios": u["ejercicios_count"],
            }
            for u in units
        ],
    }


def obtener_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    return {
        "documents": conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
        "units": conn.execute("SELECT COUNT(*) FROM units").fetchone()[0],
        "figures": conn.execute("SELECT COUNT(*) FROM figures").fetchone()[0],
        "exercises": conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0],
        "exercises_con_solucion": conn.execute(
            "SELECT COUNT(*) FROM exercises WHERE solucion_estado != 'sin_solucion'"
        ).fetchone()[0],
    }


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kb.py",
        description="CLI compacto de consulta sobre la base SQLite/FTS5 del corpus EYM (0 PDFs abiertos).",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Ruta a la base SQLite (por defecto EYM_DB_PATH o data/eym.sqlite).",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p_buscar = sub.add_parser("buscar", help="Busca texto en el corpus (tolera tildes).")
    p_buscar.add_argument("consulta", help="Texto a buscar (p. ej. 'ley de gauss').")
    p_buscar.add_argument("--doc", default=None, help="Filtra por slug de documento.")
    p_buscar.add_argument("--tipo", default=None, help="Filtra por kind de documento.")
    p_buscar.add_argument("--limit", type=int, default=5, help="Máximo de resultados (defecto 5).")
    p_buscar.add_argument("--json", action="store_true", dest="como_json", help="Salida JSON.")

    p_unidad = sub.add_parser("unidad", help="Muestra el contenido de una unidad por ID.")
    p_unidad.add_argument("unit_id", help="ID de la unidad (p. ej. discusion-01::problema-07).")
    p_unidad.add_argument("--max-chars", type=int, default=4000, help="Máximo de caracteres.")
    p_unidad.add_argument("--json", action="store_true", dest="como_json", help="Salida JSON.")

    p_ej = sub.add_parser("ejercicio", help="Muestra el JSON de un ejercicio y su solución.")
    p_ej.add_argument("exercise_id", help="ID del ejercicio (p. ej. discusion-01::problema-07#ej-01).")

    p_ind = sub.add_parser("indice", help="Lista títulos y páginas de las unidades de un documento.")
    p_ind.add_argument("slug", help="Slug del documento (p. ej. discusion-01).")
    p_ind.add_argument("--json", action="store_true", dest="como_json", help="Salida JSON.")

    p_stats = sub.add_parser("stats", help="Resumen de conteos de la base de conocimiento.")
    p_stats.add_argument("--json", action="store_true", dest="como_json", help="Salida JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)
    db_path = resolver_db_path(args.db)

    try:
        conn = _abrir_solo_lectura(db_path)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    try:
        if args.comando == "buscar":
            resultados = buscar_unidades(
                conn, args.consulta, doc=args.doc, tipo=args.tipo, limit=args.limit
            )
            if args.como_json:
                print(json.dumps(resultados, ensure_ascii=False, indent=2))
            elif not resultados:
                print(f"Sin resultados para: {args.consulta!r}")
            else:
                for i, r in enumerate(resultados, start=1):
                    print(
                        f"{i}. [{r['unit_id']}] {r['titulo']} "
                        f"(doc={r['doc']}, p.{r['pagina']})\n   {r['extracto']}"
                    )
            return 0

        if args.comando == "unidad":
            u = obtener_unidad(conn, args.unit_id, max_chars=args.max_chars)
            if u is None:
                print(f"[ERROR] Unidad no encontrada: {args.unit_id}", file=sys.stderr)
                return 1
            if args.como_json:
                print(json.dumps(u, ensure_ascii=False, indent=2))
            else:
                print(f"[{u['unit_id']}] {u['titulo']} (págs {u['pages'][0]}–{u['pages'][1]})")
                print(" > ".join(u["breadcrumb"]))
                if u["temas"]:
                    print("Temas:", ", ".join(u["temas"]))
                print()
                print(u["contenido_md"])
            return 0

        if args.comando == "ejercicio":
            ej = obtener_ejercicio(conn, args.exercise_id)
            if ej is None:
                print(f"[ERROR] Ejercicio no encontrado: {args.exercise_id}", file=sys.stderr)
                return 1
            print(json.dumps(ej, ensure_ascii=False, indent=2))
            return 0

        if args.comando == "indice":
            ind = obtener_indice(conn, args.slug)
            if ind is None:
                print(f"[ERROR] Documento no encontrado: {args.slug}", file=sys.stderr)
                return 1
            if args.como_json:
                print(json.dumps(ind, ensure_ascii=False, indent=2))
            else:
                print(f"{ind['slug']} — {ind['title']} ({ind['kind']}, {ind['pages']} págs, {ind['estado']})")
                for u in ind["unidades"]:
                    print(
                        f"  {u['order']:02d}. [{u['unit_id']}] {u['titulo']} "
                        f"(p.{u['pages'][0]}–{u['pages'][1]}, ej={u['ejercicios']})"
                    )
            return 0

        if args.comando == "stats":
            st = obtener_stats(conn)
            if args.como_json:
                print(json.dumps(st, ensure_ascii=False, indent=2))
            else:
                print(
                    f"Docs: {st['documents']} · Unidades: {st['units']} · "
                    f"Figuras: {st['figures']} · Ejercicios: {st['exercises']} "
                    f"(con solución: {st['exercises_con_solucion']})"
                )
            return 0
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
