"""Pruebas unitarias para pipeline/65_revisar_video_llm.py (sin red ni API key)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parent.parent / "pipeline" / "65_revisar_video_llm.py"
SPEC = importlib.util.spec_from_file_location("revisar_video_llm", MODULE_PATH)
assert SPEC and SPEC.loader
mod_qa = importlib.util.module_from_spec(SPEC)
sys.modules["revisar_video_llm"] = mod_qa
SPEC.loader.exec_module(mod_qa)


def test_calcular_timestamps_etapas() -> None:
    manifest = {
        "etapas": [
            {"etapa": 1, "duracion_seg": 30.0},
            {"etapa": 2, "duracion_seg": 25.0},
        ]
    }
    pts = mod_qa.calcular_timestamps_etapas(manifest, offset_fin_seg=2.0, pausa_transicion_seg=1.0)
    assert len(pts) == 2
    assert pts[0]["timestamp_seg"] == 28.0
    assert pts[1]["inicio_seg"] == 31.0
    assert pts[1]["timestamp_seg"] == 54.0


def test_evaluar_frames_vlm_dry_run_y_mock(tmp_path: Path) -> None:
    for n in (1, 2):
        (tmp_path / f"etapa_{n}.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    narr = tmp_path / "narracion.json"
    narr.write_text(
        json.dumps({"etapas": [{"etapa": 1, "texto": "Hola"}, {"etapa": 2, "texto": "Ley"}]}),
        encoding="utf-8",
    )

    rep_dry = mod_qa.evaluar_frames_vlm(tmp_path, narracion_path=narr, dry_run=True)
    assert rep_dry["ok"] is True
    assert rep_dry["dry_run"] is True
    assert rep_dry["frames"] == ["etapa_1.png", "etapa_2.png"]

    def fake_caller(**kwargs: object) -> str:
        etapa = int(kwargs["etapa"])
        if etapa == 1:
            return '{"etapa": 1, "estado": "aprobar", "puntaje": 9, "problemas": [], "correcciones": []}'
        return '```json\n{"etapa": 2, "estado": "corregir", "puntaje": 5, "problemas": ["Salto"], "correcciones": ["Agregar paso"]}\n```'

    rep = mod_qa.evaluar_frames_vlm(
        tmp_path,
        narracion_path=narr,
        api_key="dummy",
        caller=fake_caller,
    )
    assert rep["ok"] is False
    assert rep["aprobadas"] == 1
    assert rep["total"] == 2
    assert rep["veredictos"][1]["estado"] == "corregir"


def test_evaluar_frames_vlm_sin_api_key(tmp_path: Path) -> None:
    (tmp_path / "etapa_1.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    rep = mod_qa.evaluar_frames_vlm(tmp_path, api_key="")
    assert rep["ok"] is False
    assert "LLM_API_KEY" in rep["error"]


def test_evaluar_regla_parada_iteraciones() -> None:
    # Todas >= 8.5 y aprobadas -> aprobar de inmediato
    ok_todas = [{"etapa": i, "estado": "aprobar", "puntaje": 9} for i in range(1, 7)]
    assert mod_qa.evaluar_regla_parada(ok_todas, iteracion=1)["accion"] == "aprobar"

    # En iteración 1 con fallos -> iterar
    con_fallo = [
        {"etapa": 1, "estado": "aprobar", "puntaje": 9},
        {"etapa": 2, "estado": "corregir", "puntaje": 6},
    ]
    assert mod_qa.evaluar_regla_parada(con_fallo, iteracion=1)["accion"] == "iterar"

    # En iteración 2 con < 8.5 y < 85% -> permite 3.ª iteración
    assert mod_qa.evaluar_regla_parada(con_fallo, iteracion=2)["accion"] == "iterar"

    # En iteración 2 con todas >= 8.5 -> detiene y aprueba (ahorra 3.ª iteración)
    altas_con_detalle = [
        {"etapa": 1, "estado": "aprobar", "puntaje": 9},
        {"etapa": 2, "estado": "corregir", "puntaje": 9},
    ]
    assert mod_qa.evaluar_regla_parada(altas_con_detalle, iteracion=2)["accion"] == "aprobar"

    # En iteración 3 con fallos -> siempre detiene y escala a revisión humana
    assert mod_qa.evaluar_regla_parada(con_fallo, iteracion=3)["accion"] == "revision_humana"
