#!/usr/bin/env python3
"""Etapa 5 del pipeline: indexación incremental en SQLite + FTS5.

Crea o actualiza ``data/eym.sqlite`` (WAL + foreign_keys=ON) con documentos,
unidades, figuras, ejercicios, soluciones, índices FTS5 con tolerancia a tildes
(``unicode61 remove_diacritics 1``) e historial ``ingest_runs``.

Valida cada registro con Pydantic (``pipeline/esquemas.py``) antes de insertarlo:
los registros inválidos se reportan y no entran en la base. Reejecutar sin cambios
es idempotente (UPSERT por ID estable, limpieza de huérfanos por documento).

Uso:
    python pipeline/40_indexar.py
    python pipeline/40_indexar.py --doc discusion-01 --actualizar-ledger
    python pipeline/40_indexar.py --db data/eym.sqlite
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.comun import (
    CATALOGO_PATH,
    CONTENT_DIR,
    DB_PATH,
    EXTRACTED_DIR,
    REPO_ROOT,
    UNITS_DIR,
    leer_json,
    resolver_ruta,
    sha256_texto,
)
from pipeline.esquemas import (
    Ejercicio,
    Figura,
    ManifiestoUnidades,
    Unidad,
)

LEDGER_PATH = REPO_ROOT / "docs" / "corpus" / "progreso.md"
PAGE_MARKER_RE = re.compile(r"<!--\s*page:\s*(\d+)\s*-->")

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    slug TEXT PRIMARY KEY,
    collection TEXT NOT NULL DEFAULT 'general',
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    source_path TEXT NOT NULL DEFAULT '',
    raw_path TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL DEFAULT '',
    pages INTEGER NOT NULL DEFAULT 0,
    clase TEXT NOT NULL DEFAULT 'digital_texto',
    nivel TEXT NOT NULL DEFAULT '0',
    estado TEXT NOT NULL DEFAULT 'pendiente',
    source_url TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS units (
    id TEXT PRIMARY KEY,
    doc TEXT NOT NULL REFERENCES documents(slug) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    order_num INTEGER NOT NULL,
    title TEXT NOT NULL,
    breadcrumb_json TEXT NOT NULL,
    page_start INTEGER NOT NULL,
    page_end INTEGER NOT NULL,
    markdown_file TEXT NOT NULL DEFAULT '',
    content_md TEXT NOT NULL,
    figures_json TEXT NOT NULL DEFAULT '[]',
    temas_json TEXT NOT NULL DEFAULT '[]',
    hash TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_units_doc_order ON units(doc, order_num);

CREATE TABLE IF NOT EXISTS figures (
    id TEXT PRIMARY KEY,
    doc TEXT NOT NULL REFERENCES documents(slug) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    file TEXT NOT NULL,
    url TEXT NOT NULL,
    kind TEXT NOT NULL,
    caption TEXT NOT NULL DEFAULT '',
    caption_inferido INTEGER NOT NULL DEFAULT 1,
    bbox_json TEXT NOT NULL DEFAULT '[0,0,0,0]',
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_figures_doc_page ON figures(doc, page);

CREATE TABLE IF NOT EXISTS exercises (
    id TEXT PRIMARY KEY,
    doc TEXT NOT NULL REFERENCES documents(slug) ON DELETE CASCADE,
    unit_id TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
    numero TEXT NOT NULL,
    titulo TEXT NOT NULL,
    enunciado_md TEXT NOT NULL,
    figuras_json TEXT NOT NULL DEFAULT '[]',
    temas_json TEXT NOT NULL DEFAULT '[]',
    dificultad TEXT,
    source_page INTEGER NOT NULL DEFAULT 0,
    source_bbox_json TEXT,
    solucion_estado TEXT NOT NULL DEFAULT 'sin_solucion',
    metodo TEXT NOT NULL DEFAULT 'regex',
    hash TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_exercises_doc ON exercises(doc);
CREATE INDEX IF NOT EXISTS idx_exercises_unit ON exercises(unit_id);
CREATE INDEX IF NOT EXISTS idx_exercises_estado ON exercises(solucion_estado);

CREATE TABLE IF NOT EXISTS solutions (
    exercise_id TEXT PRIMARY KEY REFERENCES exercises(id) ON DELETE CASCADE,
    estado TEXT NOT NULL,
    respuesta_final_latex TEXT,
    pasos_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS video_explanations (
    exercise_id TEXT PRIMARY KEY REFERENCES exercises(id) ON DELETE CASCADE,
    estado TEXT NOT NULL DEFAULT 'pendiente',
    titulo TEXT NOT NULL,
    duracion_seg INTEGER,
    guion_md TEXT NOT NULL DEFAULT '',
    url_video TEXT,
    ruta_local TEXT,
    origen TEXT NOT NULL DEFAULT 'ia_asistida',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingest_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type TEXT NOT NULL DEFAULT 'index',
    source TEXT NOT NULL DEFAULT '',
    slug TEXT,
    status TEXT NOT NULL DEFAULT 'en_cola',
    stage TEXT NOT NULL DEFAULT '',
    pages_count INTEGER NOT NULL DEFAULT 0,
    units_count INTEGER NOT NULL DEFAULT 0,
    exercises_count INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE VIRTUAL TABLE IF NOT EXISTS units_fts USING fts5(
    unit_id UNINDEXED,
    doc UNINDEXED,
    page_start UNINDEXED,
    title,
    breadcrumb,
    content,
    tags,
    tokenize = 'unicode61 remove_diacritics 1'
);

CREATE VIRTUAL TABLE IF NOT EXISTS exercises_fts USING fts5(
    exercise_id UNINDEXED,
    unit_id UNINDEXED,
    doc UNINDEXED,
    title,
    breadcrumb,
    content,
    tags,
    tokenize = 'unicode61 remove_diacritics 1'
);
"""


def conectar_bd(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Abre conexión SQLite con WAL, foreign_keys y ``Row`` factory."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def inferir_coleccion(slug: str, doc_meta: dict[str, Any]) -> str:
    """Determina la colección/carpeta lógica de un documento."""
    col = str(doc_meta.get("collection") or "").strip()
    if col:
        return col
    source_path = str(doc_meta.get("source_path") or "")
    raw_path = str(doc_meta.get("raw_path") or "")
    kind = str(doc_meta.get("kind") or "")
    if "EYM-20261216T210421Z-1-001" in source_path:
        return "mock-eym"
    if kind == "libro" or "/libros/" in raw_path.replace("\\", "/"):
        return "libros"
    if kind == "recurso_web" or doc_meta.get("source_url"):
        return "recursos-web"
    return "general"


def inicializar_bd(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Crea tablas e índices FTS5 si no existen, migra columnas nuevas y devuelve la conexión."""
    conn = conectar_bd(db_path)
    conn.executescript(SCHEMA_SQL)
    cols_doc = {
        r["name"] for r in conn.execute("PRAGMA table_info(documents)").fetchall()
    }
    if "collection" not in cols_doc:
        conn.execute(
            "ALTER TABLE documents ADD COLUMN collection TEXT NOT NULL DEFAULT 'general'"
        )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_documents_collection ON documents(collection)")
    conn.commit()
    return conn


def sincronizar_fts_unidad(conn: sqlite3.Connection, unit_id: str) -> None:
    """Actualiza la entrada FTS5 de una unidad específica."""
    conn.execute("DELETE FROM units_fts WHERE unit_id = ?", (unit_id,))
    row = conn.execute(
        "SELECT id, doc, page_start, title, breadcrumb_json, content_md, temas_json "
        "FROM units WHERE id = ?",
        (unit_id,),
    ).fetchone()
    if row is None:
        return
    breadcrumb = " > ".join(json.loads(row["breadcrumb_json"] or "[]"))
    tags = " ".join(json.loads(row["temas_json"] or "[]"))
    conn.execute(
        "INSERT INTO units_fts(unit_id, doc, page_start, title, breadcrumb, content, tags) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            row["id"],
            row["doc"],
            row["page_start"],
            row["title"],
            breadcrumb,
            row["content_md"],
            tags,
        ),
    )


def sincronizar_fts_ejercicio(conn: sqlite3.Connection, exercise_id: str) -> None:
    """Actualiza la entrada FTS5 de un ejercicio específico."""
    conn.execute("DELETE FROM exercises_fts WHERE exercise_id = ?", (exercise_id,))
    row = conn.execute(
        "SELECT e.id, e.unit_id, e.doc, e.titulo, e.enunciado_md, e.temas_json, "
        "u.breadcrumb_json, s.pasos_json, s.respuesta_final_latex "
        "FROM exercises e "
        "LEFT JOIN units u ON u.id = e.unit_id "
        "LEFT JOIN solutions s ON s.exercise_id = e.id "
        "WHERE e.id = ?",
        (exercise_id,),
    ).fetchone()
    if row is None:
        return
    breadcrumb = " > ".join(json.loads(row["breadcrumb_json"] or "[]"))
    tags = " ".join(json.loads(row["temas_json"] or "[]"))
    pasos = json.loads(row["pasos_json"] or "[]")
    texto_sol = " ".join(
        f"{p.get('titulo', '')} {p.get('explicacion', '')}" for p in pasos
    )
    if row["respuesta_final_latex"]:
        texto_sol = f"{texto_sol} {row['respuesta_final_latex']}".strip()
    contenido = f"{row['enunciado_md']}\n{texto_sol}".strip()
    conn.execute(
        "INSERT INTO exercises_fts(exercise_id, unit_id, doc, title, breadcrumb, content, tags) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            row["id"],
            row["unit_id"],
            row["doc"],
            row["titulo"],
            breadcrumb,
            contenido,
            tags,
        ),
    )


def _unidades_fallback_desde_extracted(
    slug: str, doc_meta: dict[str, Any], extracted_dir: Path
) -> list[tuple[Unidad, str]]:
    """Si un documento fue extraído pero aún no segmentado, genera unidades por página."""
    doc_md = extracted_dir / slug / "doc.md"
    if not doc_md.is_file():
        return []
    texto = doc_md.read_text(encoding="utf-8")
    marcadores = list(PAGE_MARKER_RE.finditer(texto))
    paginas: dict[int, str] = {}
    if not marcadores:
        if texto.strip():
            paginas[1] = texto.strip()
    else:
        for idx, m in enumerate(marcadores):
            p = int(m.group(1))
            ini = m.end()
            fin = marcadores[idx + 1].start() if idx + 1 < len(marcadores) else len(texto)
            cuerpo = texto[ini:fin].strip()
            if cuerpo:
                paginas[p] = cuerpo

    kind = str(doc_meta.get("kind", "discusion"))
    titulo_doc = str(doc_meta.get("title") or slug)
    salida: list[tuple[Unidad, str]] = []
    for orden, pag in enumerate(sorted(paginas.keys()), start=1):
        cuerpo = paginas[pag]
        md = f"# {titulo_doc} — Página {pag}\n\n{cuerpo}\n"
        unidad = Unidad(
            id=f"{slug}::pag-{pag:03d}",
            doc=slug,
            kind=kind,  # type: ignore[arg-type]
            order=orden,
            title=f"{titulo_doc} — Página {pag}",
            breadcrumb=[titulo_doc, f"Página {pag}"],
            pages=[pag, pag],
            markdown_file=f"data/extracted/{slug}/doc.md",
            figures=[],
            temas=[],
            hash=f"sha256:{sha256_texto(md)}",
        )
        salida.append((unidad, md))
    return salida


def indexar_documento(
    conn: sqlite3.Connection,
    slug: str,
    *,
    doc_meta: dict[str, Any] | None = None,
    extracted_dir: Path = EXTRACTED_DIR,
    units_dir: Path = UNITS_DIR,
    content_dir: Path = CONTENT_DIR,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Indexa un documento de forma incremental, validando cada registro con Pydantic."""
    ahora = datetime.now(timezone.utc).isoformat()
    meta = dict(doc_meta or {})
    carpeta_ext = extracted_dir / slug
    manifest_path = units_dir / slug / "manifest.json"
    ejercicios_path = content_dir / f"{slug}.ejercicios.json"
    figures_path = carpeta_ext / "figures.json"

    if not manifest_path.is_file() and not (carpeta_ext / "doc.md").is_file():
        raise FileNotFoundError(
            f"No hay datos extraídos ni segmentados para {slug!r}."
        )

    errores_validacion: list[str] = []
    unidades_con_md: list[tuple[Unidad, str]] = []

    if manifest_path.is_file():
        raw_manifest = leer_json(manifest_path)
        meta.setdefault("kind", raw_manifest.get("kind", "discusion"))
        meta.setdefault("title", raw_manifest.get("title", slug))
        meta.setdefault("pages", raw_manifest.get("total_pages", 0))
        try:
            manifiesto = ManifiestoUnidades.model_validate(raw_manifest)
            for u in manifiesto.units:
                md_path = resolver_ruta(u.markdown_file, base=repo_root)
                if not md_path.is_file():
                    candidato = units_dir / slug / Path(u.markdown_file).name
                    md_path = candidato
                contenido_md = (
                    md_path.read_text(encoding="utf-8") if md_path.is_file() else f"# {u.title}\n"
                )
                unidades_con_md.append((u, contenido_md))
        except ValidationError as exc:
            errores_validacion.append(f"manifest.json inválido: {exc.errors()[0]['msg']}")
    else:
        unidades_con_md = _unidades_fallback_desde_extracted(slug, meta, extracted_dir)

    # Validar figuras
    figuras_validas: list[Figura] = []
    if figures_path.is_file():
        for idx, raw_fig in enumerate(leer_json(figures_path)):
            try:
                figuras_validas.append(Figura.model_validate(raw_fig))
            except ValidationError as exc:
                errores_validacion.append(f"figura[{idx}] inválida: {exc.errors()[0]['msg']}")

    # Validar ejercicios
    ejercicios_validos: list[Ejercicio] = []
    if ejercicios_path.is_file():
        raw_ej_data = leer_json(ejercicios_path)
        lista_ej = (
            raw_ej_data.get("ejercicios", [])
            if isinstance(raw_ej_data, dict)
            else raw_ej_data
        )
        for idx, raw_ej in enumerate(lista_ej):
            try:
                ejercicios_validos.append(Ejercicio.model_validate(raw_ej))
            except ValidationError as exc:
                errores_validacion.append(
                    f"ejercicio[{idx}] inválido: {exc.errors()[0]['msg']}"
                )

    estado_doc = "indexado" if unidades_con_md else str(meta.get("estado", "extraido"))
    collection = inferir_coleccion(slug, meta)
    pages_total = int(meta.get("pages") or 0)
    if not pages_total and unidades_con_md:
        pages_total = max(u.pages[1] for u, _ in unidades_con_md)

    with conn:
        # 1. UPSERT documento
        conn.execute(
            """
            INSERT INTO documents (
                slug, collection, kind, title, source_path, raw_path, sha256, pages,
                clase, nivel, estado, source_url, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                collection = excluded.collection,
                kind = excluded.kind,
                title = excluded.title,
                source_path = excluded.source_path,
                raw_path = excluded.raw_path,
                sha256 = excluded.sha256,
                pages = excluded.pages,
                clase = excluded.clase,
                nivel = excluded.nivel,
                estado = excluded.estado,
                source_url = excluded.source_url,
                updated_at = excluded.updated_at
            """,
            (
                slug,
                collection,
                str(meta.get("kind", "discusion")),
                str(meta.get("title") or slug),
                str(meta.get("source_path", "")),
                str(meta.get("raw_path", "")),
                str(meta.get("sha256", "")),
                pages_total,
                str(meta.get("clase", "digital_texto")),
                str(meta.get("nivel", "0")),
                estado_doc,
                meta.get("source_url"),
                ahora,
            ),
        )

        # 2. Figuras: reemplazar solo las que ya no existen + UPSERT
        ids_figs = {f.id for f in figuras_validas}
        existentes_figs = {
            r["id"]
            for r in conn.execute("SELECT id FROM figures WHERE doc = ?", (slug,))
        }
        for obsoleta in existentes_figs - ids_figs:
            conn.execute("DELETE FROM figures WHERE id = ?", (obsoleta,))

        for fig in figuras_validas:
            conn.execute(
                """
                INSERT INTO figures (
                    id, doc, page, file, url, kind, caption, caption_inferido,
                    bbox_json, width, height
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    page = excluded.page,
                    file = excluded.file,
                    url = excluded.url,
                    kind = excluded.kind,
                    caption = excluded.caption,
                    caption_inferido = excluded.caption_inferido,
                    bbox_json = excluded.bbox_json,
                    width = excluded.width,
                    height = excluded.height
                """,
                (
                    fig.id,
                    fig.doc,
                    fig.page,
                    fig.file,
                    fig.url,
                    fig.kind,
                    fig.caption,
                    1 if fig.caption_inferido else 0,
                    json.dumps(fig.bbox),
                    fig.width,
                    fig.height,
                ),
            )

        # 3. Unidades: UPSERT y limpiar obsoletas + FTS5
        ids_units = {u.id for u, _ in unidades_con_md}
        existentes_units = {
            r["id"] for r in conn.execute("SELECT id FROM units WHERE doc = ?", (slug,))
        }
        for obsoleta in existentes_units - ids_units:
            conn.execute("DELETE FROM units_fts WHERE unit_id = ?", (obsoleta,))
            conn.execute("DELETE FROM units WHERE id = ?", (obsoleta,))

        for u, contenido_md in unidades_con_md:
            conn.execute(
                """
                INSERT INTO units (
                    id, doc, kind, order_num, title, breadcrumb_json,
                    page_start, page_end, markdown_file, content_md,
                    figures_json, temas_json, hash, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    kind = excluded.kind,
                    order_num = excluded.order_num,
                    title = excluded.title,
                    breadcrumb_json = excluded.breadcrumb_json,
                    page_start = excluded.page_start,
                    page_end = excluded.page_end,
                    markdown_file = excluded.markdown_file,
                    content_md = excluded.content_md,
                    figures_json = excluded.figures_json,
                    temas_json = excluded.temas_json,
                    hash = excluded.hash,
                    updated_at = excluded.updated_at
                """,
                (
                    u.id,
                    u.doc,
                    u.kind,
                    u.order,
                    u.title,
                    json.dumps(u.breadcrumb, ensure_ascii=False),
                    u.pages[0],
                    u.pages[1],
                    u.markdown_file,
                    contenido_md,
                    json.dumps(u.figures, ensure_ascii=False),
                    json.dumps(u.temas, ensure_ascii=False),
                    u.hash,
                    ahora,
                ),
            )
            sincronizar_fts_unidad(conn, u.id)

        # 4. Ejercicios y soluciones: solo los que apuntan a unidades válidas
        ejercicios_aplicables = [e for e in ejercicios_validos if e.unit_id in ids_units]
        ids_ej = {e.id for e in ejercicios_aplicables}
        existentes_ej = {
            r["id"]
            for r in conn.execute("SELECT id FROM exercises WHERE doc = ?", (slug,))
        }
        for obsoleto in existentes_ej - ids_ej:
            conn.execute("DELETE FROM exercises_fts WHERE exercise_id = ?", (obsoleto,))
            conn.execute("DELETE FROM exercises WHERE id = ?", (obsoleto,))

        for ej in ejercicios_aplicables:
            conn.execute(
                """
                INSERT INTO exercises (
                    id, doc, unit_id, numero, titulo, enunciado_md,
                    figuras_json, temas_json, dificultad, source_page,
                    source_bbox_json, solucion_estado, metodo, hash, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    unit_id = excluded.unit_id,
                    numero = excluded.numero,
                    titulo = excluded.titulo,
                    enunciado_md = excluded.enunciado_md,
                    figuras_json = excluded.figuras_json,
                    temas_json = excluded.temas_json,
                    dificultad = excluded.dificultad,
                    source_page = excluded.source_page,
                    source_bbox_json = excluded.source_bbox_json,
                    solucion_estado = excluded.solucion_estado,
                    metodo = excluded.metodo,
                    hash = excluded.hash,
                    updated_at = excluded.updated_at
                """,
                (
                    ej.id,
                    ej.doc,
                    ej.unit_id,
                    ej.numero,
                    ej.titulo,
                    ej.enunciado_md,
                    json.dumps(ej.figuras, ensure_ascii=False),
                    json.dumps(ej.temas, ensure_ascii=False),
                    ej.dificultad,
                    ej.source.page,
                    json.dumps(ej.source.bbox) if ej.source.bbox is not None else None,
                    ej.solucion.estado,
                    ej.metodo,
                    ej.hash,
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
                    ej.id,
                    ej.solucion.estado,
                    ej.solucion.respuesta_final_latex,
                    json.dumps(
                        [p.model_dump() for p in ej.solucion.pasos], ensure_ascii=False
                    ),
                    ahora,
                ),
            )
            if ej.video_explicacion is not None:
                vid = ej.video_explicacion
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
                        ej.id,
                        vid.estado,
                        vid.titulo,
                        vid.duracion_seg,
                        vid.guion_md,
                        vid.url_video,
                        vid.ruta_local,
                        vid.origen,
                        ahora,
                    ),
                )
            else:
                conn.execute(
                    "DELETE FROM video_explanations WHERE exercise_id = ?", (ej.id,)
                )
            sincronizar_fts_ejercicio(conn, ej.id)

        # 5. Registrar corrida
        conn.execute(
            """
            INSERT INTO ingest_runs (
                run_type, source, slug, status, stage,
                pages_count, units_count, exercises_count, message,
                started_at, finished_at
            )
            VALUES ('index', ?, ?, ?, 'indexado', ?, ?, ?, ?, ?, ?)
            """,
            (
                str(meta.get("source_path") or slug),
                slug,
                "revisar" if errores_validacion else "ok",
                pages_total,
                len(unidades_con_md),
                len(ejercicios_aplicables),
                "; ".join(errores_validacion) if errores_validacion else "Indexación completada",
                ahora,
                ahora,
            ),
        )

    return {
        "slug": slug,
        "estado": estado_doc,
        "units": len(unidades_con_md),
        "figures": len(figuras_validas),
        "exercises": len(ejercicios_aplicables),
        "validation_errors": errores_validacion,
    }


def actualizar_ledger_progreso(
    ledger_path: Path,
    actualizaciones: dict[str, dict[str, Any]],
) -> bool:
    """Actualiza solo las filas afectadas en ``docs/corpus/progreso.md`` y su resumen."""
    if not ledger_path.is_file() or not actualizaciones:
        return False

    lineas = ledger_path.read_text(encoding="utf-8").splitlines()
    nuevas: list[str] = []
    conteo_estados: dict[str, int] = {
        "pendiente": 0,
        "extraido": 0,
        "segmentado": 0,
        "indexado": 0,
        "ok": 0,
        "revisar": 0,
        "error": 0,
    }

    en_tabla_resumen = False
    for linea in lineas:
        if linea.startswith("## Resumen"):
            en_tabla_resumen = True
            nuevas.append(linea)
            continue
        if en_tabla_resumen and linea.startswith("## "):
            en_tabla_resumen = False

        if not en_tabla_resumen and linea.startswith("| ") and not linea.startswith("|---"):
            celdas = [c.strip() for c in linea.strip("|").split("|")]
            if len(celdas) == 7 and celdas[0] != "slug" and not celdas[0].startswith("("):
                slug = celdas[0]
                if slug in actualizaciones:
                    info = actualizaciones[slug]
                    celdas[5] = str(info.get("estado", celdas[5]))
                    nota_extra = (
                        f"{info['units']} unidades, {info['exercises']} ejercicios, "
                        f"{info['figures']} figuras"
                    )
                    if nota_extra not in celdas[6]:
                        celdas[6] = nota_extra
                    linea = "| " + " | ".join(celdas) + " |"
                est = celdas[5]
                if est in conteo_estados:
                    conteo_estados[est] += 1
        nuevas.append(linea)

    # Actualizar contadores del bloque ## Resumen
    finales: list[str] = []
    for linea in nuevas:
        if linea.startswith("| `pendiente` |"):
            finales.append(f"| `pendiente` | {conteo_estados['pendiente']} |")
        elif linea.startswith("| `extraido` |"):
            finales.append(
                f"| `extraido` | {conteo_estados['extraido'] + conteo_estados['segmentado']} |"
            )
        elif linea.startswith("| `indexado` |"):
            finales.append(f"| `indexado` | {conteo_estados['indexado']} |")
        elif linea.startswith("| `ok` |"):
            if not any(l.startswith("| `indexado` |") for l in nuevas) and conteo_estados["indexado"] > 0:
                finales.append(f"| `indexado` | {conteo_estados['indexado']} |")
            finales.append(f"| `ok` | {conteo_estados['ok']} |")
        elif linea.startswith("| `revisar` / `error` |"):
            finales.append(
                f"| `revisar` / `error` | {conteo_estados['revisar'] + conteo_estados['error']} |"
            )
        else:
            finales.append(linea)

    ledger_path.write_text("\n".join(finales) + "\n", encoding="utf-8", newline="\n")
    return True


def _cargar_catalogo_map(catalogo_path: Path) -> dict[str, dict[str, Any]]:
    if not catalogo_path.is_file():
        return {}
    datos = leer_json(catalogo_path)
    return {d["slug"]: d for d in datos.get("documentos", []) if d.get("slug")}


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Etapa 5: indexación incremental de unidades, figuras y ejercicios en SQLite/FTS5."
    )
    parser.add_argument(
        "--doc",
        action="append",
        dest="docs",
        help="Slug del documento a indexar (repetible). Si se omite, indexa todos los disponibles.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DB_PATH,
        help="Ruta a la base SQLite (por defecto data/eym.sqlite).",
    )
    parser.add_argument(
        "--catalogo",
        type=Path,
        default=CATALOGO_PATH,
        help="Ruta a data/catalogo.json.",
    )
    parser.add_argument(
        "--extracted-dir",
        type=Path,
        default=EXTRACTED_DIR,
        help="Directorio de extracción (por defecto data/extracted).",
    )
    parser.add_argument(
        "--units-dir",
        type=Path,
        default=UNITS_DIR,
        help="Directorio de unidades (por defecto data/units).",
    )
    parser.add_argument(
        "--content-dir",
        type=Path,
        default=CONTENT_DIR,
        help="Directorio de ejercicios JSON (por defecto data/content).",
    )
    parser.add_argument(
        "--actualizar-ledger",
        action="store_true",
        help="Actualiza las filas procesadas en docs/corpus/progreso.md.",
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=LEDGER_PATH,
        help="Ruta al ledger progreso.md.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    catalogo_map = _cargar_catalogo_map(args.catalogo)
    if args.docs:
        slugs = list(dict.fromkeys(args.docs))
    else:
        disponibles: set[str] = set()
        if args.units_dir.is_dir():
            for p in args.units_dir.iterdir():
                if p.is_dir() and (p / "manifest.json").is_file():
                    disponibles.add(p.name)
        if args.extracted_dir.is_dir():
            for p in args.extracted_dir.iterdir():
                if p.is_dir() and (p / "doc.md").is_file():
                    disponibles.add(p.name)
        slugs = sorted(disponibles)

    conn = inicializar_bd(args.db)
    try:
        actualizaciones: dict[str, dict[str, Any]] = {}
        errores = 0
        for slug in slugs:
            try:
                res = indexar_documento(
                    conn,
                    slug,
                    doc_meta=catalogo_map.get(slug),
                    extracted_dir=args.extracted_dir,
                    units_dir=args.units_dir,
                    content_dir=args.content_dir,
                )
                actualizaciones[slug] = res
                aviso = (
                    f" [validación: {len(res['validation_errors'])} aviso(s)]"
                    if res["validation_errors"]
                    else ""
                )
                print(
                    f"[OK] {slug}: {res['units']} unidades, {res['figures']} figuras, "
                    f"{res['exercises']} ejercicios{aviso}"
                )
            except Exception as exc:
                errores += 1
                print(f"[ERROR] {slug}: {exc}", file=sys.stderr)

        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        if integrity != "ok":
            print(f"[ERROR] PRAGMA integrity_check devolvió: {integrity}", file=sys.stderr)
            return 1

        if args.actualizar_ledger and actualizaciones:
            actualizar_ledger_progreso(args.ledger, actualizaciones)

        print(f"SQLite listo ({args.db}) · integrity_check={integrity} · docs={len(actualizaciones)}")
        return 1 if errores else 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
