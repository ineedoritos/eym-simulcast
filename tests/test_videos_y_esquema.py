"""Pruebas para clases en video, guiones pedagógicos y pipeline ManimCE."""
from __future__ import annotations

import ast
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app import create_app
from pipeline.esquemas import (
    Ejercicio,
    VideoExplicacion,
    verificar_etapas_guion,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
GUION_PILOTO = REPO_ROOT / "videos" / "guiones" / "discusion-01" / "problema-01-ej-01.md"
ESCENA_PILOTO = REPO_ROOT / "videos" / "escenas" / "discusion-01" / "problema_01_ej_01.py"
COMPONENTES_EYM = REPO_ROOT / "videos" / "plantillas" / "componentes_eym.py"


def _cargar_modulo(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod
    spec.loader.exec_module(mod)
    return mod


mod_indexar = _cargar_modulo("eym_indexar_vid", REPO_ROOT / "pipeline" / "40_indexar.py")
mod_calidad = _cargar_modulo("eym_calidad_vid", REPO_ROOT / "pipeline" / "50_calidad.py")
mod_videos = _cargar_modulo("eym_videos", REPO_ROOT / "pipeline" / "60_videos.py")


def test_video_explicacion_validacion_y_compatibilidad() -> None:
    # Ejercicio sin video_explicacion sigue siendo válido
    ej_sin = Ejercicio.model_validate(
        {
            "id": "discusion-01::problema-01#ej-01",
            "doc": "discusion-01",
            "unit_id": "discusion-01::problema-01",
            "numero": "1",
            "titulo": "Carga en moneda",
            "enunciado_md": "Calcule $N = Q/e$.",
            "source": {"doc": "discusion-01", "page": 1},
            "solucion": {"estado": "sin_solucion", "respuesta_final_latex": None, "pasos": []},
            "hash": "sha256:abc",
        }
    )
    assert ej_sin.video_explicacion is None

    # Estado 'guion' requiere guion_md no vacío
    with pytest.raises(ValidationError):
        VideoExplicacion(estado="guion", titulo="Sin guion", guion_md="  ")

    # Estado 'generado' requiere url_video o ruta_local
    with pytest.raises(ValidationError):
        VideoExplicacion(estado="generado", titulo="Sin video", guion_md="## 1. Lectura")

    v_ok = VideoExplicacion(
        estado="generado",
        titulo="Clase piloto",
        duracion_seg=270,
        guion_md="## 1. Lectura",
        ruta_local="data/videos/discusion-01/problema_01_ej_01.mp4",
        origen="ia_asistida",
    )
    assert v_ok.estado == "generado"


def test_guion_piloto_y_sintaxis_manim() -> None:
    texto = GUION_PILOTO.read_text(encoding="utf-8")
    assert verificar_etapas_guion(texto) == []
    rep = mod_videos.verificar_guion_texto(texto, duracion_seg=270)
    assert rep["ok"] is True
    assert rep["errores_latex"] == []
    assert rep["advertencias"] == []

    # Validar sintaxis Python de plantillas y escena piloto sin necesitar ManimCE instalado
    ast.parse(COMPONENTES_EYM.read_text(encoding="utf-8"))
    ast.parse(ESCENA_PILOTO.read_text(encoding="utf-8"))

    # Validar generación de escena
    codigo = mod_videos.construir_codigo_escena(
        "discusion-01::problema-02#ej-01",
        "Anillo de oro",
        texto,
        duracion_seg=240,
    )
    ast.parse(codigo)
    assert "class ClaseDiscusion01Problema02Ej01" in codigo


def test_indexar_y_calidad_con_video_explicacion(tmp_path: Path) -> None:
    slug = "discusion-01"
    extracted = tmp_path / "extracted"
    units = tmp_path / "units"
    content = tmp_path / "content"
    db_path = tmp_path / "eym.sqlite"

    (extracted / slug).mkdir(parents=True)
    (extracted / slug / "doc.md").write_text("<!-- page: 1 -->\n# Problema 1\n", encoding="utf-8")
    (extracted / slug / "figures.json").write_text("[]", encoding="utf-8")
    (extracted / slug / "state.json").write_text(
        json.dumps({"pages": {"1": {"nivel": 0, "estado": "ok"}}}),
        encoding="utf-8",
    )

    (units / slug).mkdir(parents=True)
    md_unit = units / slug / "01_problema-01.md"
    md_unit.write_text("# Problema 1\nContenido de prueba.\n", encoding="utf-8")
    (units / slug / "manifest.json").write_text(
        json.dumps(
            {
                "doc": slug,
                "kind": "discusion",
                "title": "Discusión 1",
                "total_pages": 1,
                "ignored_pages": [],
                "units": [
                    {
                        "id": f"{slug}::problema-01",
                        "doc": slug,
                        "kind": "discusion",
                        "order": 1,
                        "title": "Problema 1",
                        "breadcrumb": ["Discusión 1", "Problema 1"],
                        "pages": [1, 1],
                        "markdown_file": str(md_unit),
                        "figures": [],
                        "temas": ["carga-electrica"],
                        "hash": "sha256:u1",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    guion_md = GUION_PILOTO.read_text(encoding="utf-8")
    content.mkdir(parents=True)
    (content / f"{slug}.ejercicios.json").write_text(
        json.dumps(
            {
                "doc": slug,
                "ejercicios": [
                    {
                        "id": f"{slug}::problema-01#ej-01",
                        "doc": slug,
                        "unit_id": f"{slug}::problema-01",
                        "numero": "1",
                        "titulo": "Moneda de cobre",
                        "enunciado_md": "Calcule $N = Q/e$.",
                        "figuras": [],
                        "temas": ["carga-electrica"],
                        "source": {"doc": slug, "page": 1},
                        "solucion": {"estado": "sin_solucion", "respuesta_final_latex": None, "pasos": []},
                        "video_explicacion": {
                            "estado": "guion",
                            "titulo": "Cuantización de la carga",
                            "duracion_seg": 270,
                            "guion_md": guion_md,
                            "origen": "ia_asistida",
                        },
                        "metodo": "regex",
                        "hash": "sha256:e1",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    conn = mod_indexar.inicializar_bd(db_path)
    try:
        res = mod_indexar.indexar_documento(
            conn,
            slug,
            extracted_dir=extracted,
            units_dir=units,
            content_dir=content,
            repo_root=tmp_path,
        )
        assert res["exercises"] == 1
        row = conn.execute(
            "SELECT estado, origen, duracion_seg FROM video_explanations WHERE exercise_id = ?",
            (f"{slug}::problema-01#ej-01",),
        ).fetchone()
        assert row is not None
        assert row["estado"] == "guion"
        assert row["origen"] == "ia_asistida"
        assert row["duracion_seg"] == 270
    finally:
        conn.close()

    rep_cal = mod_calidad.evaluar_documento(
        slug,
        extracted_dir=extracted,
        units_dir=units,
        content_dir=content,
        repo_root=tmp_path,
    )
    assert rep_cal["ok"] is True
    assert rep_cal["ejercicios_con_video"] == 1


def test_api_video_ui_fallback_y_media_seguro(tmp_path: Path) -> None:
    db_path = tmp_path / "eym.sqlite"
    media_dir = tmp_path / "extracted"
    videos_dir = tmp_path / "videos"
    v_file = videos_dir / "discusion-01" / "clase.mp4"
    v_file.parent.mkdir(parents=True, exist_ok=True)
    v_file.write_bytes(b"\x00\x00\x00\x18ftypmp42")

    app = create_app(
        db_path=db_path,
        media_dir=media_dir,
        videos_dir=videos_dir,
        data_dir=tmp_path,
    )
    client = TestClient(app)

    # Crear unidad y ejercicio
    r_u = client.post(
        "/api/units",
        json={
            "doc": "discusion-01",
            "title": "Problema 1",
            "kind": "discusion",
            "content_md": "Moneda de cobre.",
        },
    )
    assert r_u.status_code == 201
    unit_id = r_u.json()["id"]

    r_e = client.post(
        "/api/exercises",
        json={
            "unit_id": unit_id,
            "numero": "1",
            "titulo": "Moneda de cobre",
            "enunciado_md": "Calcule $N = Q/e$.",
            "solucion": {"estado": "sin_solucion", "respuesta_final_latex": None, "pasos": []},
        },
    )
    assert r_e.status_code == 201
    ex_id = r_e.json()["id"]
    ex_url = quote(ex_id, safe="")

    # 1. Adjuntar solo guion (fallback)
    guion_md = GUION_PILOTO.read_text(encoding="utf-8")
    r_v = client.put(
        f"/api/exercises/{ex_url}/video",
        json={
            "estado": "guion",
            "titulo": "Cuantización de la carga",
            "duracion_seg": 270,
            "guion_md": guion_md,
            "origen": "ia_asistida",
        },
    )
    assert r_v.status_code == 200
    assert r_v.json()["estado"] == "guion"

    html_guion = client.get(f"/leccion/{unit_id}").text
    assert "Ver clase de solución" in html_guion
    assert "Origen: IA asistida" in html_guion
    assert "no es material oficial de la cátedra" in html_guion
    assert "Aún no hay un video renderizado" in html_guion

    # 2. Actualizar a video generado y comprobar <video> + /media/videos seguro
    r_v2 = client.put(
        f"/api/exercises/{ex_url}/video",
        json={
            "estado": "generado",
            "titulo": "Cuantización de la carga",
            "duracion_seg": 270,
            "guion_md": guion_md,
            "ruta_local": "data/videos/discusion-01/clase.mp4",
            "origen": "docente",
        },
    )
    assert r_v2.status_code == 200
    assert r_v2.json()["play_url"] == "/media/videos/discusion-01/clase.mp4"

    html_vid = client.get(f"/leccion/{unit_id}").text
    assert "<video" in html_vid
    assert "/media/videos/discusion-01/clase.mp4" in html_vid
    assert "Origen: docente" in html_vid
    assert "no es material oficial de la cátedra" not in html_vid

    assert client.get("/media/videos/discusion-01/clase.mp4").status_code == 200
    assert client.get("/media/videos/discusion-01/../../secreto.mp4").status_code in (400, 404)
    assert client.get("/media/videos/discusion-01/archivo.exe").status_code == 400

    # 3. Rechazar fórmula rota en guion
    r_bad = client.put(
        f"/api/exercises/{ex_url}/video",
        json={
            "estado": "guion",
            "titulo": "Roto",
            "guion_md": "Fórmula sin cerrar $Q = Ne",
            "origen": "ia_asistida",
        },
    )
    assert r_bad.status_code == 422

    # 4. Borrar video_explicacion
    assert client.delete(f"/api/exercises/{ex_url}/video").status_code == 200
    assert client.get(f"/api/exercises/{ex_url}/video").status_code == 404


def test_cli_videos_estado_y_verificar_piloto() -> None:
    rc_env = mod_videos.main(["estado-entorno"])
    assert rc_env == 0
    rc_ver = mod_videos.main(["verificar", "--guion", str(GUION_PILOTO), "--duracion", "270"])
    assert rc_ver == 0

    narr_path = GUION_PILOTO.with_name("problema-01-ej-01.narracion.json")
    narr = json.loads(narr_path.read_text(encoding="utf-8"))
    assert narr["voz"] == "es-SV-RodrigoNeural"
    assert [e["etapa"] for e in narr["etapas"]] == [1, 2, 3, 4, 5, 6]
    assert all(e["texto"].strip() for e in narr["etapas"])
