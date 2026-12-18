"""Capa de acceso a datos SQLite/FTS5 para el backend FastAPI de EYM SIMULCAST."""
from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.comun import DB_PATH, EXTRACTED_DIR, sha256_texto, slugify
from pipeline.esquemas import Solucion, VideoExplicacion

# Cargar helpers compartidos de pipeline/40_indexar.py sin duplicar esquema
_INDEXAR_PATH = Path(__file__).resolve().parent.parent / "pipeline" / "40_indexar.py"
_spec = importlib.util.spec_from_file_location("_eym_indexar", _INDEXAR_PATH)
assert _spec and _spec.loader
_mod_indexar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod_indexar)

inicializar_bd = _mod_indexar.inicializar_bd
sincronizar_fts_unidad = _mod_indexar.sincronizar_fts_unidad
sincronizar_fts_ejercicio = _mod_indexar.sincronizar_fts_ejercicio

_KB_PATH = Path(__file__).resolve().parent.parent / "pipeline" / "kb.py"
_kb_spec = importlib.util.spec_from_file_location("_eym_kb", _KB_PATH)
assert _kb_spec and _kb_spec.loader
_mod_kb = importlib.util.module_from_spec(_kb_spec)
_kb_spec.loader.exec_module(_mod_kb)

construir_consulta_fts = _mod_kb.construir_consulta_fts

# 6 unidades oficiales de EYM (Universidad Don Bosco, ciclo 02-2026)
UNIDADES_TEMATICAS: list[dict[str, Any]] = [
    {
        "clave": "unidad-1",
        "romano": "I",
        "nombre": "Campo eléctrico y ley de Gauss",
        "temas": ["ley-de-coulomb", "carga-electrica", "campo-electrico", "ley-de-gauss", "dipolo-electrico"],
    },
    {
        "clave": "unidad-2",
        "romano": "II",
        "nombre": "Potencial eléctrico",
        "temas": ["potencial-electrico"],
    },
    {
        "clave": "unidad-3",
        "romano": "III",
        "nombre": "Capacitancia y dieléctricos",
        "temas": ["capacitancia", "dielectricos"],
    },
    {
        "clave": "unidad-4",
        "romano": "IV",
        "nombre": "Corriente eléctrica y circuitos CD",
        "temas": ["corriente-electrica", "circuitos-cd", "circuitos-rc", "instrumentos-medicion"],
    },
    {
        "clave": "unidad-5",
        "romano": "V",
        "nombre": "Campo magnético",
        "temas": ["campo-magnetico", "biot-savart", "ley-de-ampere"],
    },
    {
        "clave": "unidad-6",
        "romano": "VI",
        "nombre": "Inducción electromagnética y circuitos CA",
        "temas": ["ley-de-faraday", "induccion-electromagnetica", "circuitos-ca"],
    },
]


def get_db_path() -> Path:
    return Path(os.environ.get("EYM_DB_PATH", str(DB_PATH)))


def get_media_dir() -> Path:
    return Path(os.environ.get("EYM_MEDIA_DIR", str(EXTRACTED_DIR)))


def abrir_bd(db_path: Path | None = None) -> sqlite3.Connection:
    return inicializar_bd(db_path or get_db_path())


def _parse_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def listar_documentos(
    conn: sqlite3.Connection,
    *,
    kind: str | None = None,
    collection: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict[str, Any]]:
    sql = """
        SELECT d.*,
               (SELECT COUNT(*) FROM units u WHERE u.doc = d.slug) AS units_count,
               (SELECT COUNT(*) FROM exercises e WHERE e.doc = d.slug) AS exercises_count,
               (SELECT COUNT(*) FROM figures f WHERE f.doc = d.slug) AS figures_count
        FROM documents d
    """
    conds: list[str] = []
    params: list[Any] = []
    if kind:
        conds.append("d.kind = ?")
        params.append(kind)
    if collection:
        conds.append("d.collection = ?")
        params.append(collection)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY d.collection, d.kind, d.title LIMIT ? OFFSET ?"
    params.extend([max(1, min(limit, 500)), max(0, offset)])
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


ETIQUETAS_COLECCION: dict[str, dict[str, str]] = {
    "mock-eym": {
        "nombre": "Mock EYM (Curso UDB)",
        "descripcion": "Corpus inicial de prueba de Electricidad y Magnetismo separado de tus libros nuevos.",
    },
    "libros": {
        "nombre": "Libros de texto",
        "descripcion": "Libros largos incorporados en data/raw/libros/.",
    },
    "recursos-web": {
        "nombre": "Recursos web",
        "descripcion": "Artículos y páginas capturadas desde URLs públicas.",
    },
    "general": {
        "nombre": "General / Notas",
        "descripcion": "Material general o lecciones creadas manualmente.",
    },
}


def listar_colecciones(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Agrupa métricas reales por colección/carpeta definida en la BD."""
    rows = conn.execute(
        """
        SELECT
            d.collection,
            COUNT(DISTINCT d.slug) AS documents_count,
            COALESCE(SUM(d.pages), 0) AS pages_count,
            (SELECT COUNT(*) FROM units u JOIN documents d2 ON d2.slug = u.doc WHERE d2.collection = d.collection) AS units_count,
            (SELECT COUNT(*) FROM figures f JOIN documents d2 ON d2.slug = f.doc WHERE d2.collection = d.collection) AS figures_count,
            (SELECT COUNT(*) FROM exercises e JOIN documents d2 ON d2.slug = e.doc WHERE d2.collection = d.collection) AS exercises_count,
            (SELECT COUNT(*) FROM exercises e JOIN documents d2 ON d2.slug = e.doc WHERE d2.collection = d.collection AND e.solucion_estado != 'sin_solucion') AS exercises_with_sol
        FROM documents d
        GROUP BY d.collection
        ORDER BY CASE WHEN d.collection = 'mock-eym' THEN 1 ELSE 0 END, d.collection
        """
    ).fetchall()
    salida: list[dict[str, Any]] = []
    for r in rows:
        col = r["collection"]
        meta = ETIQUETAS_COLECCION.get(col, {})
        salida.append(
            {
                "slug": col,
                "nombre": meta.get("nombre") or col.replace("-", " ").title(),
                "descripcion": meta.get("descripcion") or f"Carpeta definida: {col}",
                "documents_count": r["documents_count"],
                "pages_count": r["pages_count"],
                "units_count": r["units_count"],
                "figures_count": r["figures_count"],
                "exercises_count": r["exercises_count"],
                "exercises_with_sol": r["exercises_with_sol"],
            }
        )
    return salida


def obtener_estado_extracciones(
    conn: sqlite3.Connection,
    *,
    media_dir: Path | None = None,
    collection: str | None = None,
) -> dict[str, Any]:
    """Devuelve el estado detallado de extracciones por colección y documento."""
    base_ext = media_dir or get_media_dir()
    docs = listar_documentos(conn, collection=collection, limit=500)
    colecciones = listar_colecciones(conn)

    por_coleccion: dict[str, list[dict[str, Any]]] = {}
    totales = {
        "collections": len(colecciones),
        "documents": 0,
        "pages": 0,
        "pages_ok": 0,
        "pages_revisar": 0,
        "pages_error": 0,
        "units": 0,
        "figures": 0,
        "exercises": 0,
    }

    for doc in docs:
        slug = doc["slug"]
        state_path = base_ext / slug / "state.json"
        p_ok = 0
        p_rev = 0
        p_err = 0
        niveles: dict[str, int] = {}
        estrategia = "nivel0"
        if state_path.is_file():
            try:
                st = json.loads(state_path.read_text(encoding="utf-8"))
                estrategia = str(st.get("estrategia") or "nivel0")
                for info in st.get("pages", {}).values():
                    niv = f"N{info.get('nivel', 0)}"
                    niveles[niv] = niveles.get(niv, 0) + 1
                    est = info.get("estado", "ok")
                    if est == "ok":
                        p_ok += 1
                    elif est == "revisar":
                        p_rev += 1
                    else:
                        p_err += 1
            except Exception:
                pass
        elif doc["estado"] in ("ok", "indexado"):
            p_ok = int(doc["pages"] or 0)

        item = {
            **doc,
            "estrategia": estrategia,
            "pages_ok": p_ok,
            "pages_revisar": p_rev,
            "pages_error": p_err,
            "niveles": niveles,
        }
        por_coleccion.setdefault(doc["collection"], []).append(item)

        totales["documents"] += 1
        totales["pages"] += int(doc["pages"] or 0)
        totales["pages_ok"] += p_ok
        totales["pages_revisar"] += p_rev
        totales["pages_error"] += p_err
        totales["units"] += int(doc["units_count"] or 0)
        totales["figures"] += int(doc["figures_count"] or 0)
        totales["exercises"] += int(doc["exercises_count"] or 0)

    return {
        "totales": totales,
        "collections": colecciones,
        "by_collection": por_coleccion,
    }


def obtener_documento(conn: sqlite3.Connection, slug: str) -> dict[str, Any] | None:
    doc = conn.execute("SELECT * FROM documents WHERE slug = ?", (slug,)).fetchone()
    if doc is None:
        return None
    units = conn.execute(
        """
        SELECT u.id, u.doc, u.kind, u.order_num, u.title, u.breadcrumb_json,
               u.page_start, u.page_end, u.temas_json,
               (SELECT COUNT(*) FROM exercises e WHERE e.unit_id = u.id) AS exercises_count
        FROM units u
        WHERE u.doc = ?
        ORDER BY u.order_num ASC, u.id ASC
        """,
        (slug,),
    ).fetchall()
    return {
        **dict(doc),
        "units": [
            {
                "id": u["id"],
                "doc": u["doc"],
                "kind": u["kind"],
                "order": u["order_num"],
                "title": u["title"],
                "breadcrumb": _parse_json_list(u["breadcrumb_json"]),
                "pages": [u["page_start"], u["page_end"]],
                "temas": _parse_json_list(u["temas_json"]),
                "exercises_count": u["exercises_count"],
            }
            for u in units
        ],
    }


def _normalizar_video_url(url_video: str | None, ruta_local: str | None) -> str | None:
    """Devuelve la URL utilizable por el reproductor web."""
    if url_video:
        return url_video
    if ruta_local:
        norm = ruta_local.replace("\\", "/").lstrip("/")
        if norm.startswith("data/videos/"):
            return "/media/videos/" + norm[len("data/videos/") :]
        if norm.startswith("videos/"):
            return "/media/videos/" + norm[len("videos/") :]
    return None


def _row_a_ejercicio(r: sqlite3.Row) -> dict[str, Any]:
    keys = r.keys()
    video: dict[str, Any] | None = None
    if "v_estado" in keys and r["v_estado"] is not None:
        video = {
            "estado": r["v_estado"],
            "titulo": r["v_titulo"],
            "duracion_seg": r["v_duracion_seg"],
            "guion_md": r["v_guion_md"] or "",
            "url_video": r["v_url_video"],
            "ruta_local": r["v_ruta_local"],
            "origen": r["v_origen"] or "ia_asistida",
            "play_url": _normalizar_video_url(r["v_url_video"], r["v_ruta_local"]),
        }
    return {
        "id": r["id"],
        "doc": r["doc"],
        "unit_id": r["unit_id"],
        "numero": r["numero"],
        "titulo": r["titulo"],
        "enunciado_md": r["enunciado_md"],
        "figuras": _parse_json_list(r["figuras_json"]),
        "temas": _parse_json_list(r["temas_json"]),
        "dificultad": r["dificultad"],
        "source": {
            "doc": r["doc"],
            "page": r["source_page"],
            "bbox": json.loads(r["source_bbox_json"]) if r["source_bbox_json"] else None,
        },
        "solucion": {
            "estado": r["s_estado"] or r["solucion_estado"],
            "respuesta_final_latex": r["respuesta_final_latex"],
            "pasos": _parse_json_list(r["pasos_json"]),
        },
        "video_explicacion": video,
        "metodo": r["metodo"],
    }


_SQL_EJERCICIO_SELECT = """
    SELECT e.*,
           s.estado AS s_estado, s.respuesta_final_latex, s.pasos_json,
           v.estado AS v_estado, v.titulo AS v_titulo,
           v.duracion_seg AS v_duracion_seg, v.guion_md AS v_guion_md,
           v.url_video AS v_url_video, v.ruta_local AS v_ruta_local,
           v.origen AS v_origen
    FROM exercises e
    LEFT JOIN solutions s ON s.exercise_id = e.id
    LEFT JOIN video_explanations v ON v.exercise_id = e.id
"""


def obtener_ejercicio_detalle(
    conn: sqlite3.Connection, exercise_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        f"{_SQL_EJERCICIO_SELECT} WHERE e.id = ?", (exercise_id,)
    ).fetchone()
    if row is None:
        return None
    return _row_a_ejercicio(row)


def obtener_unidad_detalle(conn: sqlite3.Connection, unit_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM units WHERE id = ?", (unit_id,)).fetchone()
    if row is None:
        return None

    doc_row = conn.execute(
        "SELECT slug, title, kind, source_url FROM documents WHERE slug = ?",
        (row["doc"],),
    ).fetchone()

    # Navegación anterior / siguiente dentro del mismo documento
    prev_row = conn.execute(
        "SELECT id, title FROM units WHERE doc = ? AND order_num < ? ORDER BY order_num DESC LIMIT 1",
        (row["doc"], row["order_num"]),
    ).fetchone()
    next_row = conn.execute(
        "SELECT id, title FROM units WHERE doc = ? AND order_num > ? ORDER BY order_num ASC LIMIT 1",
        (row["doc"], row["order_num"]),
    ).fetchone()

    fig_ids = _parse_json_list(row["figures_json"])
    figuras: list[dict[str, Any]] = []
    if fig_ids:
        placeholders = ",".join("?" for _ in fig_ids)
        fig_rows = conn.execute(
            f"SELECT * FROM figures WHERE id IN ({placeholders}) ORDER BY page, id",
            fig_ids,
        ).fetchall()
        figuras = [dict(f) for f in fig_rows]

    ej_rows = conn.execute(
        f"{_SQL_EJERCICIO_SELECT} WHERE e.unit_id = ? ORDER BY e.id ASC",
        (unit_id,),
    ).fetchall()

    return {
        "id": row["id"],
        "doc": row["doc"],
        "doc_title": doc_row["title"] if doc_row else row["doc"],
        "source_url": doc_row["source_url"] if doc_row else None,
        "kind": row["kind"],
        "order": row["order_num"],
        "title": row["title"],
        "breadcrumb": _parse_json_list(row["breadcrumb_json"]),
        "pages": [row["page_start"], row["page_end"]],
        "content_md": row["content_md"],
        "temas": _parse_json_list(row["temas_json"]),
        "figures": figuras,
        "exercises": [_row_a_ejercicio(e) for e in ej_rows],
        "prev_unit": dict(prev_row) if prev_row else None,
        "next_unit": dict(next_row) if next_row else None,
    }


def buscar_global(
    conn: sqlite3.Connection,
    consulta: str,
    *,
    doc: str | None = None,
    kind: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict[str, Any]:
    fts_query = construir_consulta_fts(consulta)
    if not fts_query:
        return {"query": consulta, "total": 0, "items": []}

    where = "WHERE units_fts MATCH ?"
    params: list[Any] = [fts_query]
    if doc:
        where += " AND u.doc = ?"
        params.append(doc)
    if kind:
        where += " AND u.kind = ?"
        params.append(kind)

    total = conn.execute(
        f"SELECT COUNT(*) FROM units_fts JOIN units u ON u.id = units_fts.unit_id {where}",
        params,
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        SELECT
            u.id AS unit_id,
            u.doc AS doc,
            d.title AS doc_title,
            u.kind AS kind,
            u.title AS title,
            u.page_start AS page_start,
            u.page_end AS page_end,
            u.temas_json AS temas_json,
            snippet(units_fts, 5, '<mark>', '</mark>', '…', 24) AS snippet_html
        FROM units_fts
        JOIN units u ON u.id = units_fts.unit_id
        LEFT JOIN documents d ON d.slug = u.doc
        {where}
        ORDER BY bm25(units_fts)
        LIMIT ? OFFSET ?
        """,
        [*params, max(1, min(limit, 100)), max(0, offset)],
    ).fetchall()

    return {
        "query": consulta,
        "total": total,
        "items": [
            {
                "unit_id": r["unit_id"],
                "doc": r["doc"],
                "doc_title": r["doc_title"] or r["doc"],
                "kind": r["kind"],
                "title": r["title"],
                "pages": [r["page_start"], r["page_end"]],
                "temas": _parse_json_list(r["temas_json"]),
                "snippet_html": r["snippet_html"] or "",
            }
            for r in rows
        ],
    }


def listar_ejercicios(
    conn: sqlite3.Connection,
    *,
    unit_id: str | None = None,
    doc: str | None = None,
    tema: str | None = None,
    estado: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    conds: list[str] = []
    params: list[Any] = []
    if unit_id:
        conds.append("e.unit_id = ?")
        params.append(unit_id)
    if doc:
        conds.append("e.doc = ?")
        params.append(doc)
    if estado:
        conds.append("e.solucion_estado = ?")
        params.append(estado)
    if tema:
        conds.append("e.temas_json LIKE ?")
        params.append(f'%"{tema}"%')

    where = ("WHERE " + " AND ".join(conds)) if conds else ""
    total = conn.execute(
        f"SELECT COUNT(*) FROM exercises e {where}", params
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        {_SQL_EJERCICIO_SELECT}
        {where}
        ORDER BY e.doc, e.id
        LIMIT ? OFFSET ?
        """,
        [*params, max(1, min(limit, 200)), max(0, offset)],
    ).fetchall()
    return {"total": total, "items": [_row_a_ejercicio(r) for r in rows]}


def resumen_unidades_tematicas(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Agrupa lecciones y ejercicios por las 6 unidades temáticas de EYM."""
    unidades = conn.execute(
        "SELECT id, doc, title, temas_json FROM units ORDER BY doc, order_num"
    ).fetchall()
    ejercicios = conn.execute(
        "SELECT id, unit_id, temas_json, solucion_estado FROM exercises"
    ).fetchall()

    resultado: list[dict[str, Any]] = []
    for ut in UNIDADES_TEMATICAS:
        set_temas = set(ut["temas"])
        u_match = [
            {"id": u["id"], "doc": u["doc"], "title": u["title"]}
            for u in unidades
            if set_temas.intersection(_parse_json_list(u["temas_json"]))
        ]
        e_match = [
            e
            for e in ejercicios
            if set_temas.intersection(_parse_json_list(e["temas_json"]))
        ]
        resultado.append(
            {
                **ut,
                "units_count": len(u_match),
                "exercises_count": len(e_match),
                "sample_units": u_match[:6],
            }
        )
    return resultado


def crear_o_actualizar_unidad(
    conn: sqlite3.Connection,
    *,
    unit_id: str | None,
    doc: str,
    title: str,
    kind: str,
    content_md: str,
    collection: str = "general",
    breadcrumb: list[str] | None = None,
    temas: list[str] | None = None,
    page_start: int = 1,
    page_end: int = 1,
    order_num: int | None = None,
) -> dict[str, Any]:
    """Crea o actualiza una unidad directamente en SQLite + FTS5 (sin login)."""
    ahora = datetime.now(timezone.utc).isoformat()
    doc_slug = slugify(doc) or "notas-personales"
    col_slug = slugify(collection) or "general"
    temas_limpios = [slugify(t) for t in (temas or []) if slugify(t)]

    with conn:
        # Asegurar que el documento padre exista
        existe_doc = conn.execute(
            "SELECT slug, title FROM documents WHERE slug = ?", (doc_slug,)
        ).fetchone()
        if existe_doc is None:
            conn.execute(
                """
                INSERT INTO documents (
                    slug, collection, kind, title, source_path, raw_path, sha256,
                    pages, clase, nivel, estado, updated_at
                )
                VALUES (?, ?, ?, ?, '', '', '', 1, 'manual', '0', 'ok', ?)
                """,
                (doc_slug, col_slug, kind, doc if doc != doc_slug else doc_slug.replace("-", " ").title(), ahora),
            )

        if unit_id:
            uid = unit_id
            prev = conn.execute(
                "SELECT order_num FROM units WHERE id = ?", (uid,)
            ).fetchone()
            orden = order_num or (prev["order_num"] if prev else 1)
        else:
            max_ord = conn.execute(
                "SELECT COALESCE(MAX(order_num), 0) FROM units WHERE doc = ?", (doc_slug,)
            ).fetchone()[0]
            orden = order_num or (int(max_ord) + 1)
            base_ruta = slugify(title)[:48] or f"leccion-{orden:03d}"
            uid = f"{doc_slug}::{base_ruta}"
            sufijo = 2
            while conn.execute("SELECT 1 FROM units WHERE id = ?", (uid,)).fetchone():
                uid = f"{doc_slug}::{base_ruta}-{sufijo}"
                sufijo += 1

        md_final = content_md.strip()
        if not md_final.startswith("# "):
            md_final = f"# {title}\n\n{md_final}"
        md_final += "\n"

        crumb = breadcrumb if breadcrumb else [doc_slug, title]
        hash_u = f"sha256:{sha256_texto(md_final)}"

        conn.execute(
            """
            INSERT INTO units (
                id, doc, kind, order_num, title, breadcrumb_json,
                page_start, page_end, markdown_file, content_md,
                figures_json, temas_json, hash, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', ?, '[]', ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                kind = excluded.kind,
                order_num = excluded.order_num,
                title = excluded.title,
                breadcrumb_json = excluded.breadcrumb_json,
                page_start = excluded.page_start,
                page_end = excluded.page_end,
                content_md = excluded.content_md,
                temas_json = excluded.temas_json,
                hash = excluded.hash,
                updated_at = excluded.updated_at
            """,
            (
                uid,
                doc_slug,
                kind,
                orden,
                title.strip(),
                json.dumps(crumb, ensure_ascii=False),
                page_start,
                max(page_start, page_end),
                md_final,
                json.dumps(temas_limpios, ensure_ascii=False),
                hash_u,
                ahora,
            ),
        )
        sincronizar_fts_unidad(conn, uid)

    detalle = obtener_unidad_detalle(conn, uid)
    assert detalle is not None
    return detalle


def eliminar_unidad(conn: sqlite3.Connection, unit_id: str) -> bool:
    with conn:
        existe = conn.execute("SELECT 1 FROM units WHERE id = ?", (unit_id,)).fetchone()
        if not existe:
            return False
        for er in conn.execute("SELECT id FROM exercises WHERE unit_id = ?", (unit_id,)).fetchall():
            conn.execute("DELETE FROM exercises_fts WHERE exercise_id = ?", (er["id"],))
        conn.execute("DELETE FROM units_fts WHERE unit_id = ?", (unit_id,))
        conn.execute("DELETE FROM units WHERE id = ?", (unit_id,))
    return True


def crear_o_actualizar_ejercicio(
    conn: sqlite3.Connection,
    *,
    exercise_id: str | None,
    unit_id: str,
    numero: str,
    titulo: str,
    enunciado_md: str,
    solucion: Solucion,
    temas: list[str] | None = None,
    dificultad: str | None = None,
    source_page: int = 1,
    video_explicacion: VideoExplicacion | None = None,
) -> dict[str, Any]:
    """Crea o actualiza un ejercicio validado en SQLite + FTS5."""
    unit_row = conn.execute(
        "SELECT id, doc, page_start FROM units WHERE id = ?", (unit_id,)
    ).fetchone()
    if unit_row is None:
        raise ValueError(f"La unidad no existe: {unit_id}")

    ahora = datetime.now(timezone.utc).isoformat()
    doc_slug = unit_row["doc"]
    temas_limpios = [slugify(t) for t in (temas or []) if slugify(t)]

    with conn:
        if exercise_id:
            eid = exercise_id
        else:
            existentes = conn.execute(
                "SELECT COUNT(*) FROM exercises WHERE unit_id = ?", (unit_id,)
            ).fetchone()[0]
            idx = int(existentes) + 1
            eid = f"{unit_id}#ej-{idx:02d}"
            while conn.execute("SELECT 1 FROM exercises WHERE id = ?", (eid,)).fetchone():
                idx += 1
                eid = f"{unit_id}#ej-{idx:02d}"

        payload_hash = f"sha256:{sha256_texto(f'{eid}|{enunciado_md}|{solucion.model_dump_json()}')}"
        conn.execute(
            """
            INSERT INTO exercises (
                id, doc, unit_id, numero, titulo, enunciado_md,
                figuras_json, temas_json, dificultad, source_page,
                source_bbox_json, solucion_estado, metodo, hash, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, '[]', ?, ?, ?, NULL, ?, 'manual', ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                numero = excluded.numero,
                titulo = excluded.titulo,
                enunciado_md = excluded.enunciado_md,
                temas_json = excluded.temas_json,
                dificultad = excluded.dificultad,
                source_page = excluded.source_page,
                solucion_estado = excluded.solucion_estado,
                metodo = 'manual',
                hash = excluded.hash,
                updated_at = excluded.updated_at
            """,
            (
                eid,
                doc_slug,
                unit_id,
                numero.strip(),
                titulo.strip(),
                enunciado_md.strip(),
                json.dumps(temas_limpios, ensure_ascii=False),
                dificultad,
                source_page or unit_row["page_start"],
                solucion.estado,
                payload_hash,
                ahora,
            ),
        )
        conn.execute(
            """
            INSERT INTO solutions (
                exercise_id, estado, respuesta_final_latex, pasos_json, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(exercise_id) DO UPDATE SET
                estado = excluded.estado,
                respuesta_final_latex = excluded.respuesta_final_latex,
                pasos_json = excluded.pasos_json,
                updated_at = excluded.updated_at
            """,
            (
                eid,
                solucion.estado,
                solucion.respuesta_final_latex,
                json.dumps([p.model_dump() for p in solucion.pasos], ensure_ascii=False),
                ahora,
            ),
        )
        if video_explicacion is not None:
            conn.execute(
                """
                INSERT INTO video_explanations (
                    exercise_id, estado, titulo, duracion_seg,
                    guion_md, url_video, ruta_local, origen, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(exercise_id) DO UPDATE SET
                    estado = excluded.estado,
                    titulo = excluded.titulo,
                    duracion_seg = excluded.duracion_seg,
                    guion_md = excluded.guion_md,
                    url_video = excluded.url_video,
                    ruta_local = excluded.ruta_local,
                    origen = excluded.origen,
                    updated_at = excluded.updated_at
                """,
                (
                    eid,
                    video_explicacion.estado,
                    video_explicacion.titulo,
                    video_explicacion.duracion_seg,
                    video_explicacion.guion_md,
                    video_explicacion.url_video,
                    video_explicacion.ruta_local,
                    video_explicacion.origen,
                    ahora,
                ),
            )
        sincronizar_fts_ejercicio(conn, eid)

    detalle = obtener_ejercicio_detalle(conn, eid)
    assert detalle is not None
    return detalle


def guardar_video_explicacion(
    conn: sqlite3.Connection,
    exercise_id: str,
    video: VideoExplicacion,
) -> dict[str, Any]:
    """Crea o actualiza la clase en video asociada a un ejercicio existente."""
    existe = conn.execute(
        "SELECT 1 FROM exercises WHERE id = ?", (exercise_id,)
    ).fetchone()
    if existe is None:
        raise ValueError(f"El ejercicio no existe: {exercise_id}")
    ahora = datetime.now(timezone.utc).isoformat()
    with conn:
        conn.execute(
            """
            INSERT INTO video_explanations (
                exercise_id, estado, titulo, duracion_seg,
                guion_md, url_video, ruta_local, origen, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(exercise_id) DO UPDATE SET
                estado = excluded.estado,
                titulo = excluded.titulo,
                duracion_seg = excluded.duracion_seg,
                guion_md = excluded.guion_md,
                url_video = excluded.url_video,
                ruta_local = excluded.ruta_local,
                origen = excluded.origen,
                updated_at = excluded.updated_at
            """,
            (
                exercise_id,
                video.estado,
                video.titulo,
                video.duracion_seg,
                video.guion_md,
                video.url_video,
                video.ruta_local,
                video.origen,
                ahora,
            ),
        )
    detalle = obtener_ejercicio_detalle(conn, exercise_id)
    assert detalle is not None
    return detalle["video_explicacion"]


def eliminar_video_explicacion(conn: sqlite3.Connection, exercise_id: str) -> bool:
    with conn:
        cur = conn.execute(
            "DELETE FROM video_explanations WHERE exercise_id = ?", (exercise_id,)
        )
        return cur.rowcount > 0


def eliminar_ejercicio(conn: sqlite3.Connection, exercise_id: str) -> bool:
    with conn:
        existe = conn.execute(
            "SELECT 1 FROM exercises WHERE id = ?", (exercise_id,)
        ).fetchone()
        if not existe:
            return False
        conn.execute("DELETE FROM exercises_fts WHERE exercise_id = ?", (exercise_id,))
        conn.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))
    return True


def crear_ingest_run(
    conn: sqlite3.Connection,
    *,
    run_type: str,
    source: str,
    slug: str | None = None,
    status: str = "en_cola",
    stage: str = "en_cola",
    message: str = "",
) -> int:
    ahora = datetime.now(timezone.utc).isoformat()
    with conn:
        cur = conn.execute(
            """
            INSERT INTO ingest_runs (
                run_type, source, slug, status, stage, message, started_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (run_type, source, slug, status, stage, message, ahora),
        )
        return int(cur.lastrowid)


def actualizar_ingest_run(
    conn: sqlite3.Connection,
    run_id: int,
    *,
    status: str,
    stage: str,
    slug: str | None = None,
    pages_count: int | None = None,
    units_count: int | None = None,
    exercises_count: int | None = None,
    message: str | None = None,
    terminado: bool = False,
) -> None:
    campos = ["status = ?", "stage = ?"]
    valores: list[Any] = [status, stage]
    if slug is not None:
        campos.append("slug = ?")
        valores.append(slug)
    if pages_count is not None:
        campos.append("pages_count = ?")
        valores.append(pages_count)
    if units_count is not None:
        campos.append("units_count = ?")
        valores.append(units_count)
    if exercises_count is not None:
        campos.append("exercises_count = ?")
        valores.append(exercises_count)
    if message is not None:
        campos.append("message = ?")
        valores.append(message)
    if terminado:
        campos.append("finished_at = ?")
        valores.append(datetime.now(timezone.utc).isoformat())

    valores.append(run_id)
    with conn:
        conn.execute(
            f"UPDATE ingest_runs SET {', '.join(campos)} WHERE id = ?", valores
        )


def listar_ingest_runs(conn: sqlite3.Connection, limit: int = 25) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM ingest_runs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 100)),)
    ).fetchall()
    return [dict(r) for r in rows]


def obtener_ingest_run(conn: sqlite3.Connection, run_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM ingest_runs WHERE id = ?", (run_id,)).fetchone()
    return dict(row) if row else None


def buscar_duplicado_sha256(conn: sqlite3.Connection, digest: str) -> dict[str, Any] | None:
    if not digest:
        return None
    row = conn.execute(
        "SELECT slug, title, kind, estado FROM documents WHERE sha256 = ? LIMIT 1",
        (digest,),
    ).fetchone()
    return dict(row) if row else None
