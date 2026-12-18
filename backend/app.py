"""Aplicación FastAPI de EYM SIMULCAST (API REST + vistas Jinja2/HTMX + /media).

Arranque local:
    uvicorn backend.app:app --reload --port 8000
"""
from __future__ import annotations

import hashlib
import html
import os
import re
from pathlib import Path
from typing import Any

import markdown as md_lib
from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from backend.db import (
    UNIDADES_TEMATICAS,
    abrir_bd,
    buscar_duplicado_sha256,
    buscar_global,
    crear_ingest_run,
    crear_o_actualizar_ejercicio,
    crear_o_actualizar_unidad,
    eliminar_ejercicio,
    eliminar_unidad,
    eliminar_video_explicacion,
    get_db_path,
    get_media_dir,
    guardar_video_explicacion,
    listar_colecciones,
    listar_documentos,
    listar_ejercicios,
    listar_ingest_runs,
    obtener_documento,
    obtener_ejercicio_detalle,
    obtener_estado_extracciones,
    obtener_ingest_run,
    obtener_unidad_detalle,
    resumen_unidades_tematicas,
)
from backend.ingest import (
    EXTENSIONES_PERMITIDAS,
    GRUPO_POR_KIND,
    MAX_FILE_BYTES,
    procesar_archivo_ingesta,
    procesar_url_ingesta,
    validar_url_publica,
)
from backend.schemas import (
    EjercicioPayload,
    IngestUrlPayload,
    UnidadPayload,
    VideoExplicacionPayload,
)
from pipeline.comun import DATA_DIR, REPO_ROOT, slugify

BACKEND_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BACKEND_DIR / "templates"
STATIC_DIR = BACKEND_DIR / "static"

_MATH_BLOCK_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
_MATH_INLINE_RE = re.compile(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$")
_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_ON_ATTR_RE = re.compile(r"\son[a-z]+\s*=\s*(['\"]).*?\1", re.IGNORECASE)
_SLUG_SAFE_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".vtt"}


def format_duration(seconds: int | None) -> str:
    """Formatea segundos como m:ss (o cadena vacía si no está definido)."""
    if not seconds or seconds <= 0:
        return ""
    mins, secs = divmod(int(seconds), 60)
    return f"{mins}:{secs:02d}"


def renderizar_markdown_con_latex(texto: str) -> str:
    """Convierte Markdown a HTML protegiendo ``$$...$$`` y ``$...$`` para KaTeX."""
    if not texto:
        return ""

    placeholders: dict[str, str] = {}
    contador = 0

    def _guardar(match: re.Match[str], delimitador: str) -> str:
        nonlocal contador
        clave = f"EYMMATHPLACEHOLDER{contador}END"
        contador += 1
        contenido = html.escape(match.group(1), quote=False)
        placeholders[clave] = f"{delimitador}{contenido}{delimitador}"
        return clave

    protegido = _MATH_BLOCK_RE.sub(lambda m: _guardar(m, "$$"), texto)
    protegido = _MATH_INLINE_RE.sub(lambda m: _guardar(m, "$"), protegido)

    # Escapar etiquetas HTML crudas peligrosas en la entrada antes de convertir
    protegido = _SCRIPT_TAG_RE.sub("", protegido)
    html_render = md_lib.markdown(
        protegido,
        extensions=["tables", "fenced_code", "nl2br"],
    )
    html_render = _SCRIPT_TAG_RE.sub("", html_render)
    html_render = _ON_ATTR_RE.sub("", html_render)

    for clave, formula in placeholders.items():
        html_render = html_render.replace(clave, formula)
    return html_render


def create_app(
    *,
    db_path: Path | None = None,
    media_dir: Path | None = None,
    videos_dir: Path | None = None,
    data_dir: Path | None = None,
) -> FastAPI:
    """Crea la instancia de FastAPI con rutas configurables (ideal para tests y local)."""
    app = FastAPI(
        title="EYM SIMULCAST",
        description="Plataforma local de estudio de Electricidad y Magnetismo.",
        version="0.1.0",
    )

    resolved_db = db_path or get_db_path()
    resolved_media = media_dir or get_media_dir()
    resolved_data = data_dir or (resolved_db.parent if db_path else DATA_DIR)
    resolved_videos = videos_dir or Path(
        os.environ.get("EYM_VIDEOS_DIR", str(resolved_data / "videos"))
    )

    app.state.db_path = resolved_db
    app.state.media_dir = resolved_media
    app.state.videos_dir = resolved_videos
    app.state.data_dir = resolved_data

    # Inicializar BD al crear app para que las rutas nunca fallen en vacío
    conn_init = abrir_bd(resolved_db)
    conn_init.close()

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.filters["md_latex"] = renderizar_markdown_con_latex
    templates.env.filters["duracion"] = format_duration

    def _conn():
        return abrir_bd(app.state.db_path)

    # =========================================================================
    # API REST — Lectura (Issue #20)
    # =========================================================================

    @app.get("/api/health")
    def api_health() -> dict[str, Any]:
        conn = _conn()
        try:
            integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
            docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            units = conn.execute("SELECT COUNT(*) FROM units").fetchone()[0]
            exercises = conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
            return {
                "status": "ok" if integrity == "ok" else "error",
                "integrity": integrity,
                "documents": docs,
                "units": units,
                "exercises": exercises,
            }
        finally:
            conn.close()

    @app.get("/api/books")
    def api_books(
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            items = listar_documentos(conn, kind="libro", limit=limit, offset=offset)
            return {"items": items, "count": len(items), "limit": limit, "offset": offset}
        finally:
            conn.close()

    @app.get("/api/documents")
    def api_documents(
        kind: str | None = Query(None),
        collection: str | None = Query(None),
        limit: int = Query(100, ge=1, le=500),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            items = listar_documentos(
                conn, kind=kind, collection=collection, limit=limit, offset=offset
            )
            return {"items": items, "count": len(items), "limit": limit, "offset": offset}
        finally:
            conn.close()

    @app.get("/api/collections")
    def api_collections() -> dict[str, Any]:
        conn = _conn()
        try:
            return {"items": listar_colecciones(conn)}
        finally:
            conn.close()

    @app.get("/api/extractions")
    def api_extractions(collection: str | None = Query(None)) -> dict[str, Any]:
        conn = _conn()
        try:
            data = obtener_estado_extracciones(
                conn, media_dir=app.state.media_dir, collection=collection
            )
            data["jobs"] = listar_ingest_runs(conn, limit=25)
            return data
        finally:
            conn.close()

    @app.get("/api/documents/{slug}")
    def api_document_detail(slug: str) -> dict[str, Any]:
        conn = _conn()
        try:
            doc = obtener_documento(conn, slug)
            if doc is None:
                raise HTTPException(status_code=404, detail=f"Documento no encontrado: {slug}")
            return doc
        finally:
            conn.close()

    @app.get("/api/topics")
    def api_topics() -> dict[str, Any]:
        conn = _conn()
        try:
            return {"items": resumen_unidades_tematicas(conn)}
        finally:
            conn.close()

    @app.get("/api/units/{unit_id:path}")
    def api_unit_detail(unit_id: str) -> dict[str, Any]:
        conn = _conn()
        try:
            unidad = obtener_unidad_detalle(conn, unit_id)
            if unidad is None:
                raise HTTPException(status_code=404, detail=f"Unidad no encontrada: {unit_id}")
            return unidad
        finally:
            conn.close()

    @app.get("/api/search")
    def api_search(
        q: str = Query("", max_length=200),
        doc: str | None = Query(None),
        kind: str | None = Query(None),
        limit: int = Query(20, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            return buscar_global(conn, q, doc=doc, kind=kind, limit=limit, offset=offset)
        finally:
            conn.close()

    @app.get("/api/exercises")
    def api_exercises(
        unit: str | None = Query(None),
        doc: str | None = Query(None),
        tema: str | None = Query(None),
        estado: str | None = Query(None),
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0),
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            return listar_ejercicios(
                conn,
                unit_id=unit,
                doc=doc,
                tema=tema,
                estado=estado,
                limit=limit,
                offset=offset,
            )
        finally:
            conn.close()

    # =========================================================================
    # Servicio seguro de /media/<slug>/images/<archivo> (Issue #20)
    # =========================================================================

    @app.get("/media/videos/{slug}/{filename:path}")
    def serve_video_media(slug: str, filename: str) -> FileResponse:
        if not _SLUG_SAFE_RE.match(slug):
            raise HTTPException(status_code=400, detail="Slug de video inválido.")
        if ".." in filename or filename.startswith(("/", "\\")) or "\\" in filename:
            raise HTTPException(status_code=400, detail="Ruta de video inválida.")
        ext = Path(filename).suffix.lower()
        if ext not in _VIDEO_EXTENSIONS:
            raise HTTPException(status_code=400, detail="Extensión de video no permitida.")

        base_videos = (app.state.videos_dir / slug).resolve()
        objetivo = (base_videos / filename).resolve()
        try:
            objetivo.relative_to(base_videos)
        except ValueError:
            raise HTTPException(status_code=400, detail="Acceso fuera del directorio de videos.")

        if not objetivo.is_file():
            raise HTTPException(status_code=404, detail="Video no encontrado.")
        return FileResponse(path=str(objetivo))

    @app.get("/media/{slug}/images/{filename:path}")
    def serve_media(slug: str, filename: str) -> FileResponse:
        if not _SLUG_SAFE_RE.match(slug):
            raise HTTPException(status_code=400, detail="Slug de media inválido.")
        if ".." in filename or filename.startswith(("/", "\\")) or "\\" in filename:
            raise HTTPException(status_code=400, detail="Ruta de imagen inválida.")

        base_images = (app.state.media_dir / slug / "images").resolve()
        objetivo = (base_images / filename).resolve()
        try:
            objetivo.relative_to(base_images)
        except ValueError:
            raise HTTPException(status_code=400, detail="Acceso fuera del directorio de imágenes.")

        if not objetivo.is_file():
            raise HTTPException(status_code=404, detail="Imagen no encontrada.")
        return FileResponse(path=str(objetivo))

    # =========================================================================
    # API REST — Edición directa CRUD (Issue #46, sin login, uso local)
    # =========================================================================

    @app.post("/api/units", status_code=201)
    def api_create_unit(payload: UnidadPayload) -> dict[str, Any]:
        conn = _conn()
        try:
            return crear_o_actualizar_unidad(
                conn,
                unit_id=None,
                doc=payload.doc,
                collection=payload.collection,
                title=payload.title,
                kind=payload.kind,
                content_md=payload.content_md,
                breadcrumb=payload.breadcrumb,
                temas=payload.temas,
                page_start=payload.page_start,
                page_end=payload.page_end,
                order_num=payload.order_num,
            )
        finally:
            conn.close()

    @app.put("/api/units/{unit_id:path}")
    def api_update_unit(unit_id: str, payload: UnidadPayload) -> dict[str, Any]:
        conn = _conn()
        try:
            return crear_o_actualizar_unidad(
                conn,
                unit_id=unit_id,
                doc=payload.doc,
                collection=payload.collection,
                title=payload.title,
                kind=payload.kind,
                content_md=payload.content_md,
                breadcrumb=payload.breadcrumb,
                temas=payload.temas,
                page_start=payload.page_start,
                page_end=payload.page_end,
                order_num=payload.order_num,
            )
        finally:
            conn.close()

    @app.delete("/api/units/{unit_id:path}")
    def api_delete_unit(unit_id: str) -> dict[str, Any]:
        conn = _conn()
        try:
            if not eliminar_unidad(conn, unit_id):
                raise HTTPException(status_code=404, detail=f"Unidad no encontrada: {unit_id}")
            return {"deleted": True, "id": unit_id}
        finally:
            conn.close()

    @app.post("/api/exercises", status_code=201)
    def api_create_exercise(payload: EjercicioPayload) -> dict[str, Any]:
        conn = _conn()
        try:
            return crear_o_actualizar_ejercicio(
                conn,
                exercise_id=None,
                unit_id=payload.unit_id,
                numero=payload.numero,
                titulo=payload.titulo,
                enunciado_md=payload.enunciado_md,
                solucion=payload.solucion,
                temas=payload.temas,
                dificultad=payload.dificultad,
                source_page=payload.source_page,
                video_explicacion=payload.video_explicacion,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        finally:
            conn.close()

    @app.get("/api/exercises/{exercise_id:path}/video")
    def api_get_exercise_video(exercise_id: str) -> dict[str, Any]:
        conn = _conn()
        try:
            ej = obtener_ejercicio_detalle(conn, exercise_id)
            if ej is None:
                raise HTTPException(
                    status_code=404, detail=f"Ejercicio no encontrado: {exercise_id}"
                )
            if ej["video_explicacion"] is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"El ejercicio no tiene clase en video: {exercise_id}",
                )
            return ej["video_explicacion"]
        finally:
            conn.close()

    @app.put("/api/exercises/{exercise_id:path}/video")
    def api_put_exercise_video(
        exercise_id: str, payload: VideoExplicacionPayload
    ) -> dict[str, Any]:
        conn = _conn()
        try:
            return guardar_video_explicacion(conn, exercise_id, payload)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        finally:
            conn.close()

    @app.delete("/api/exercises/{exercise_id:path}/video")
    def api_delete_exercise_video(exercise_id: str) -> dict[str, Any]:
        conn = _conn()
        try:
            if not eliminar_video_explicacion(conn, exercise_id):
                raise HTTPException(
                    status_code=404,
                    detail=f"No hay clase en video para: {exercise_id}",
                )
            return {"deleted": True, "exercise_id": exercise_id}
        finally:
            conn.close()

    @app.put("/api/exercises/{exercise_id:path}")
    def api_update_exercise(exercise_id: str, payload: EjercicioPayload) -> dict[str, Any]:
        conn = _conn()
        try:
            return crear_o_actualizar_ejercicio(
                conn,
                exercise_id=exercise_id,
                unit_id=payload.unit_id,
                numero=payload.numero,
                titulo=payload.titulo,
                enunciado_md=payload.enunciado_md,
                solucion=payload.solucion,
                temas=payload.temas,
                dificultad=payload.dificultad,
                source_page=payload.source_page,
                video_explicacion=payload.video_explicacion,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        finally:
            conn.close()

    @app.delete("/api/exercises/{exercise_id:path}")
    def api_delete_exercise(exercise_id: str) -> dict[str, Any]:
        conn = _conn()
        try:
            if not eliminar_ejercicio(conn, exercise_id):
                raise HTTPException(
                    status_code=404, detail=f"Ejercicio no encontrado: {exercise_id}"
                )
            return {"deleted": True, "id": exercise_id}
        finally:
            conn.close()

    # =========================================================================
    # API REST — Ingesta de archivos y scraping URL (Issue #47)
    # =========================================================================

    @app.post("/api/ingest/file", status_code=202)
    async def api_ingest_file(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        kind: str = Form("discusion"),
        collection: str = Form(""),
        title: str = Form(""),
        unidad_tematica: str = Form(""),
    ) -> dict[str, Any]:
        nombre_orig = Path(file.filename or "documento.pdf").name
        ext = Path(nombre_orig).suffix.lower()
        if ext not in EXTENSIONES_PERMITIDAS:
            raise HTTPException(
                status_code=400,
                detail=f"Extensión no permitida ({ext}). Usa PDF, PNG o JPEG.",
            )

        contenido = await file.read()
        if not contenido:
            raise HTTPException(status_code=400, detail="El archivo está vacío.")
        if len(contenido) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"El archivo excede el límite de {MAX_FILE_BYTES // (1024 * 1024)} MB.",
            )

        digest = hashlib.sha256(contenido).hexdigest()
        conn = _conn()
        try:
            dup = buscar_duplicado_sha256(conn, digest)
            if dup is not None:
                run_id = crear_ingest_run(
                    conn,
                    run_type="file",
                    source=nombre_orig,
                    slug=dup["slug"],
                    status="ok",
                    stage="duplicado",
                    message=f"Archivo duplicado exacto ya indexado como '{dup['slug']}' ({dup['title']}).",
                )
                return {
                    "run_id": run_id,
                    "duplicate": True,
                    "slug": dup["slug"],
                    "message": f"Ya existe en el corpus como '{dup['slug']}'. No se reprocesó.",
                }

            titulo_final = title.strip() or Path(nombre_orig).stem.replace("_", " ").replace("-", " ")
            slug_base = slugify(titulo_final) or f"doc-{digest[:8]}"
            grupo = GRUPO_POR_KIND.get(kind, "manual")
            col_final = slugify(collection) if collection.strip() else ("libros" if kind == "libro" else grupo)
            carpeta_raw = "libros" if kind == "libro" else col_final
            raw_dir = (app.state.data_dir / "raw" / carpeta_raw).resolve()
            raw_dir.mkdir(parents=True, exist_ok=True)
            destino = (raw_dir / f"{slug_base}{ext}").resolve()
            destino.relative_to(raw_dir)  # seguridad anti path traversal
            destino.write_bytes(contenido)

            run_id = crear_ingest_run(
                conn,
                run_type="file",
                source=nombre_orig,
                slug=slug_base,
                status="en_cola",
                stage="guardando",
                message=f"[{col_final}] Archivo guardado; iniciando pipeline.",
            )
        finally:
            conn.close()

        background_tasks.add_task(
            procesar_archivo_ingesta,
            run_id=run_id,
            slug=slug_base,
            raw_path=destino,
            kind=kind,
            collection=col_final,
            title=titulo_final,
            digest=digest,
            db_path=app.state.db_path,
            extracted_dir=app.state.media_dir,
            units_dir=app.state.data_dir / "units",
            content_dir=app.state.data_dir / "content",
            repo_root=REPO_ROOT,
        )
        return {
            "run_id": run_id,
            "duplicate": False,
            "slug": slug_base,
            "collection": col_final,
            "status": "en_cola",
        }

    @app.post("/api/ingest/url", status_code=202)
    def api_ingest_url(
        payload: IngestUrlPayload,
        background_tasks: BackgroundTasks,
    ) -> dict[str, Any]:
        try:
            url_limpia = validar_url_publica(payload.url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        conn = _conn()
        try:
            run_id = crear_ingest_run(
                conn,
                run_type="url",
                source=url_limpia,
                status="en_cola",
                stage="en_cola",
                message="URL en cola para scraping.",
            )
        finally:
            conn.close()

        col_final = slugify(payload.collection) or "recursos-web"
        background_tasks.add_task(
            procesar_url_ingesta,
            run_id=run_id,
            url=url_limpia,
            kind=payload.kind,
            collection=col_final,
            title=payload.title,
            db_path=app.state.db_path,
            extracted_dir=app.state.media_dir,
            units_dir=app.state.data_dir / "units",
            content_dir=app.state.data_dir / "content",
            repo_root=REPO_ROOT,
        )
        return {"run_id": run_id, "url": url_limpia, "collection": col_final, "status": "en_cola"}

    @app.get("/api/ingest/jobs")
    def api_ingest_jobs(limit: int = Query(25, ge=1, le=100)) -> dict[str, Any]:
        conn = _conn()
        try:
            items = listar_ingest_runs(conn, limit=limit)
            activos = any(
                r["status"] in ("en_cola", "guardando", "extrayendo", "segmentando", "indexando")
                for r in items
            )
            return {"items": items, "has_active": activos}
        finally:
            conn.close()

    @app.get("/api/ingest/jobs/{run_id}")
    def api_ingest_job_detail(run_id: int) -> dict[str, Any]:
        conn = _conn()
        try:
            job = obtener_ingest_run(conn, run_id)
            if job is None:
                raise HTTPException(status_code=404, detail=f"Trabajo no encontrado: {run_id}")
            return job
        finally:
            conn.close()

    # =========================================================================
    # Vistas HTML — Jinja2 + HTMX + KaTeX (Issues #21, #46, #47)
    # =========================================================================

    @app.get("/", response_class=HTMLResponse)
    def page_home(request: Request, collection: str | None = Query(None)) -> HTMLResponse:
        conn = _conn()
        try:
            colecciones = listar_colecciones(conn)
            docs = listar_documentos(conn, collection=collection or None, limit=300)
            topics = resumen_unidades_tematicas(conn)
            tiene_temas_eym = any(t["units_count"] > 0 for t in topics)
            stats = {
                "collections": len(colecciones),
                "documents": conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                "units": conn.execute("SELECT COUNT(*) FROM units").fetchone()[0],
                "exercises": conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0],
            }
            return templates.TemplateResponse(
                request,
                "home.html",
                {
                    "collections": colecciones,
                    "collection_filter": collection or "",
                    "topics": topics,
                    "tiene_temas_eym": tiene_temas_eym,
                    "docs": docs,
                    "stats": stats,
                },
            )
        finally:
            conn.close()

    @app.get("/extracciones", response_class=HTMLResponse)
    def page_extractions(request: Request, collection: str | None = Query(None)) -> HTMLResponse:
        conn = _conn()
        try:
            resumen = obtener_estado_extracciones(
                conn, media_dir=app.state.media_dir, collection=collection or None
            )
            jobs = listar_ingest_runs(conn, limit=25)
            has_active = any(
                j["status"] in ("en_cola", "guardando", "extrayendo", "segmentando", "indexando")
                for j in jobs
            )
            return templates.TemplateResponse(
                request,
                "extracciones.html",
                {
                    "resumen": resumen,
                    "collection_filter": collection or "",
                    "jobs": jobs,
                    "has_active": has_active,
                },
            )
        finally:
            conn.close()

    @app.get("/buscar", response_class=HTMLResponse)
    def page_search(
        request: Request,
        q: str = Query(""),
        doc: str | None = Query(None),
        kind: str | None = Query(None),
    ) -> HTMLResponse:
        conn = _conn()
        try:
            resultados = buscar_global(conn, q, doc=doc or None, kind=kind or None, limit=30) if q.strip() else {"query": "", "total": 0, "items": []}
            docs = listar_documentos(conn, limit=100)
            return templates.TemplateResponse(
                request,
                "buscar.html",
                {
                    "q": q,
                    "doc_filter": doc or "",
                    "kind_filter": kind or "",
                    "resultados": resultados,
                    "docs": docs,
                },
            )
        finally:
            conn.close()

    @app.get("/leccion/{unit_id:path}", response_class=HTMLResponse)
    def page_lesson(request: Request, unit_id: str) -> HTMLResponse:
        conn = _conn()
        try:
            unidad = obtener_unidad_detalle(conn, unit_id)
            if unidad is None:
                return templates.TemplateResponse(
                    request,
                    "error.html",
                    {"titulo": "Lección no encontrada", "mensaje": f"No existe la lección '{unit_id}'."},
                    status_code=404,
                )
            return templates.TemplateResponse(
                request,
                "leccion.html",
                {"unidad": unidad},
            )
        finally:
            conn.close()

    @app.get("/libro/{slug}", response_class=HTMLResponse)
    def page_book(request: Request, slug: str) -> HTMLResponse:
        conn = _conn()
        try:
            doc = obtener_documento(conn, slug)
            if doc is None:
                return templates.TemplateResponse(
                    request,
                    "error.html",
                    {"titulo": "Fuente no encontrada", "mensaje": f"No existe el documento '{slug}'."},
                    status_code=404,
                )
            return templates.TemplateResponse(
                request,
                "libro.html",
                {"doc": doc},
            )
        finally:
            conn.close()

    @app.get("/ejercicios", response_class=HTMLResponse)
    def page_exercises(
        request: Request,
        doc: str | None = Query(None),
        tema: str | None = Query(None),
        estado: str | None = Query(None),
    ) -> HTMLResponse:
        conn = _conn()
        try:
            data = listar_ejercicios(
                conn,
                doc=doc or None,
                tema=tema or None,
                estado=estado or None,
                limit=80,
            )
            docs = listar_documentos(conn, limit=100)
            return templates.TemplateResponse(
                request,
                "ejercicios.html",
                {
                    "ejercicios": data["items"],
                    "total": data["total"],
                    "docs": docs,
                    "doc_filter": doc or "",
                    "tema_filter": tema or "",
                    "estado_filter": estado or "",
                },
            )
        finally:
            conn.close()

    @app.get("/progreso", response_class=HTMLResponse)
    def page_progress(request: Request) -> HTMLResponse:
        conn = _conn()
        try:
            total_units = conn.execute("SELECT COUNT(*) FROM units").fetchone()[0]
            total_exercises = conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
            return templates.TemplateResponse(
                request,
                "progreso.html",
                {"total_units": total_units, "total_exercises": total_exercises},
            )
        finally:
            conn.close()

    @app.get("/nuevo", response_class=HTMLResponse)
    def page_new_unit(request: Request) -> HTMLResponse:
        conn = _conn()
        try:
            docs = listar_documentos(conn, limit=200)
            colecciones = listar_colecciones(conn)
            return templates.TemplateResponse(
                request,
                "editar.html",
                {"unidad": None, "docs": docs, "collections": colecciones, "es_nuevo": True},
            )
        finally:
            conn.close()

    @app.get("/editar/{unit_id:path}", response_class=HTMLResponse)
    def page_edit_unit(request: Request, unit_id: str) -> HTMLResponse:
        conn = _conn()
        try:
            unidad = obtener_unidad_detalle(conn, unit_id)
            if unidad is None:
                return templates.TemplateResponse(
                    request,
                    "error.html",
                    {"titulo": "Lección no encontrada", "mensaje": f"No se encontró '{unit_id}' para editar."},
                    status_code=404,
                )
            docs = listar_documentos(conn, limit=200)
            colecciones = listar_colecciones(conn)
            return templates.TemplateResponse(
                request,
                "editar.html",
                {"unidad": unidad, "docs": docs, "collections": colecciones, "es_nuevo": False},
            )
        finally:
            conn.close()

    @app.get("/ingestar", response_class=HTMLResponse)
    def page_ingest(request: Request) -> HTMLResponse:
        conn = _conn()
        try:
            jobs = listar_ingest_runs(conn, limit=25)
            colecciones = listar_colecciones(conn)
            has_active = any(
                j["status"] in ("en_cola", "guardando", "extrayendo", "segmentando", "indexando")
                for j in jobs
            )
            return templates.TemplateResponse(
                request,
                "ingestar.html",
                {
                    "jobs": jobs,
                    "collections": colecciones,
                    "has_active": has_active,
                    "unidades_tematicas": UNIDADES_TEMATICAS,
                },
            )
        finally:
            conn.close()

    @app.get("/ingestar/jobs", response_class=HTMLResponse)
    def fragment_ingest_jobs(request: Request) -> HTMLResponse:
        conn = _conn()
        try:
            jobs = listar_ingest_runs(conn, limit=25)
            has_active = any(
                j["status"] in ("en_cola", "guardando", "extrayendo", "segmentando", "indexando")
                for j in jobs
            )
            return templates.TemplateResponse(
                request,
                "partials/ingest_jobs.html",
                {"jobs": jobs, "has_active": has_active},
            )
        finally:
            conn.close()

    return app


app = create_app()
