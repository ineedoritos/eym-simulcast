"""Pruebas de Escena B: API FastAPI, frontend Jinja2/HTMX, /editar e /ingestar (Issues #20, #21, #46, #47)."""
from __future__ import annotations

from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.db import abrir_bd, crear_ingest_run
from backend.ingest import procesar_url_ingesta


def _crear_pdf_minimo(texto: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), texto)
    data = doc.tobytes()
    doc.close()
    return data


def test_api_frontend_editar_y_media_seguro(tmp_path: Path):
    db_path = tmp_path / "eym.sqlite"
    media_dir = tmp_path / "extracted"
    img_dir = media_dir / "notas-eym" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    (img_dir / "diagrama.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")

    app = create_app(db_path=db_path, media_dir=media_dir, data_dir=tmp_path)
    client = TestClient(app)

    # 1. Health y páginas vacías sin error
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/extracciones").status_code == 200
    assert client.get("/ejercicios").status_code == 200
    assert client.get("/progreso").status_code == 200
    assert client.get("/nuevo").status_code == 200
    assert client.get("/ingestar").status_code == 200

    # 2. Crear lección vía API (#46) en una colección personalizada
    r_create = client.post(
        "/api/units",
        json={
            "doc": "notas-eym",
            "collection": "calculo-vectorial",
            "title": "Ley de Coulomb básica",
            "kind": "leccion",
            "temas": ["ley-de-coulomb", "campo-electrico"],
            "content_md": "La fuerza eléctrica cumple $F = k_e \\frac{|q_1 q_2|}{r^2}$.",
        },
    )
    assert r_create.status_code == 201
    unit = r_create.json()
    unit_id = unit["id"]

    cols = client.get("/api/collections").json()["items"]
    assert any(c["slug"] == "calculo-vectorial" for c in cols)
    ext_res = client.get("/api/extractions").json()
    assert "calculo-vectorial" in ext_res["by_collection"]
    assert client.get("/extracciones", params={"collection": "calculo-vectorial"}).status_code == 200

    # Rechazar fórmula LaTeX inválida (422)
    r_bad = client.post(
        "/api/units",
        json={
            "doc": "notas-eym",
            "title": "Rota",
            "kind": "leccion",
            "content_md": "Fórmula sin cerrar $E = mc^2",
        },
    )
    assert r_bad.status_code == 422

    # 3. Crear dos ejercicios: uno con solución y otro sin_solucion
    r_ex1 = client.post(
        "/api/exercises",
        json={
            "unit_id": unit_id,
            "numero": "1",
            "titulo": "Dos cargas puntuales",
            "enunciado_md": "Calcule la fuerza para $q_1 = 1\\,\\mu\\mathrm{C}$.",
            "solucion": {
                "estado": "completa",
                "respuesta_final_latex": "F = 9.0\\times 10^{-3}\\,\\mathrm{N}",
                "pasos": [
                    {
                        "n": 1,
                        "titulo": "Sustitución",
                        "latex": "F = k_e q^2 / r^2",
                        "explicacion": "Sustituimos valores en el SI.",
                    }
                ],
            },
        },
    )
    assert r_ex1.status_code == 201

    r_ex2 = client.post(
        "/api/exercises",
        json={
            "unit_id": unit_id,
            "numero": "2",
            "titulo": "Ejercicio propuesto",
            "enunciado_md": "Calcule el campo en el punto medio.",
            "solucion": {"estado": "sin_solucion", "respuesta_final_latex": None, "pasos": []},
        },
    )
    assert r_ex2.status_code == 201

    # Rechazar ejercicio con solución completa sin pasos (422)
    r_ex_bad = client.post(
        "/api/exercises",
        json={
            "unit_id": unit_id,
            "numero": "3",
            "titulo": "Inválido",
            "enunciado_md": "Texto",
            "solucion": {"estado": "completa", "respuesta_final_latex": "1", "pasos": []},
        },
    )
    assert r_ex_bad.status_code == 422

    # 4. Búsqueda FTS5 tolerante a tildes (#20)
    s_sin = client.get("/api/search", params={"q": "electrica"}).json()
    s_con = client.get("/api/search", params={"q": "eléctrica"}).json()
    assert s_sin["total"] >= 1
    assert s_con["total"] >= 1

    # 5. Vistas HTML de lección, libro, búsqueda y edición (#21, #46)
    html_leccion = client.get(f"/leccion/{unit_id}")
    assert html_leccion.status_code == 200
    assert "Ver solución" in html_leccion.text
    assert "Sin solución en la fuente" in html_leccion.text
    assert 'class="solution-box" hidden' in html_leccion.text

    assert client.get("/libro/notas-eym").status_code == 200
    assert client.get(f"/editar/{unit_id}").status_code == 200
    assert client.get("/buscar", params={"q": "coulomb"}).status_code == 200
    assert client.get("/leccion/no-existe::x").status_code == 404

    # 6. Media seguro: permite archivo válido, bloquea path traversal y devuelve 404
    assert client.get("/media/notas-eym/images/diagrama.png").status_code == 200
    assert client.get("/media/notas-eym/images/no-existe.png").status_code == 404
    assert client.get("/media/notas-eym/images/..%2F..%2Feym.sqlite").status_code in (400, 404)


def test_ingesta_archivo_dedupe_y_scraping_url(tmp_path: Path):
    db_path = tmp_path / "eym.sqlite"
    media_dir = tmp_path / "extracted"
    app = create_app(db_path=db_path, media_dir=media_dir, data_dir=tmp_path)
    client = TestClient(app)

    # 1. Subir PDF válido a una colección específica ("mi-libro")
    pdf_bytes = _crear_pdf_minimo(
        "1. Calcule la fuerza electrica de Coulomb entre dos cargas de 3 uC."
    )
    r_up = client.post(
        "/api/ingest/file",
        files={"file": ("discusion_test.pdf", pdf_bytes, "application/pdf")},
        data={"kind": "discusion", "collection": "mi-libro", "title": "Discusion Test"},
    )
    assert r_up.status_code == 202
    data_up = r_up.json()
    assert data_up["duplicate"] is False
    assert data_up["collection"] == "mi-libro"
    slug = data_up["slug"]

    # Verificar que el trabajo terminó y quedó buscable en FTS5
    jobs = client.get("/api/ingest/jobs").json()["items"]
    assert any(j["slug"] == slug and j["status"] in ("ok", "revisar") for j in jobs)
    search_res = client.get("/api/search", params={"q": "Coulomb"}).json()
    assert search_res["total"] >= 1

    # 2. Resubir el mismo PDF -> dedupe exacto por SHA-256
    r_dup = client.post(
        "/api/ingest/file",
        files={"file": ("copia.pdf", pdf_bytes, "application/pdf")},
        data={"kind": "discusion", "title": "Copia"},
    )
    assert r_dup.status_code == 202
    assert r_dup.json()["duplicate"] is True

    # 3. Extensión prohibida -> 400
    r_exe = client.post(
        "/api/ingest/file",
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        data={"kind": "discusion"},
    )
    assert r_exe.status_code == 400

    # 4. Bloqueo de URL localhost (SSRF)
    r_local = client.post(
        "/api/ingest/url",
        json={"url": "http://127.0.0.1:8000/secreto", "kind": "recurso_web"},
    )
    assert r_local.status_code == 400

    # 5. Scraping HTML mockeado (sin red) + trazabilidad source_url
    conn = abrir_bd(db_path)
    try:
        run_id = crear_ingest_run(conn, run_type="url", source="https://fisica.example.org/gauss")
    finally:
        conn.close()

    html_sample = """
    <html><head><title>Ley de Gauss</title></head>
    <body><article>
      <h1>Ley de Gauss</h1>
      <p>El flujo eléctrico a través de una superficie cerrada es \\(\\Phi_E = \\frac{q_{enc}}{\\varepsilon_0}\\).</p>
    </article></body></html>
    """
    res_web = procesar_url_ingesta(
        run_id=run_id,
        url="https://fisica.example.org/gauss",
        kind="recurso_web",
        title="Ley de Gauss Web",
        db_path=db_path,
        extracted_dir=media_dir,
        units_dir=tmp_path / "units",
        content_dir=tmp_path / "content",
        repo_root=tmp_path,
        html_override=html_sample,
        descargar_imagenes=False,
    )
    assert "error" not in res_web
    doc_web = client.get(f"/api/documents/{res_web['slug']}").json()
    assert doc_web["source_url"] == "https://fisica.example.org/gauss"
    assert client.get("/ingestar/jobs").status_code == 200
