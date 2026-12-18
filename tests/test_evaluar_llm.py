"""Pruebas unitarias para pipeline/55_evaluar_llm.py (sin red ni API key)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parent.parent / "pipeline" / "55_evaluar_llm.py"
SPEC = importlib.util.spec_from_file_location("evaluar_llm", MODULE_PATH)
assert SPEC and SPEC.loader
evaluar_llm = importlib.util.module_from_spec(SPEC)
sys.modules["evaluar_llm"] = evaluar_llm
SPEC.loader.exec_module(evaluar_llm)


def test_extraer_json_texto_con_bloque_markdown() -> None:
    raw = 'Aquí va:\n```json\n{"estado": "escalar", "puntaje": 3, "motivo": "Fórmulas rotas", "secciones_malas": ["Ej 2"]}\n```'
    datos = evaluar_llm.extraer_json_texto(raw)
    assert datos["estado"] == "escalar"
    assert datos["puntaje"] == 3


def test_evaluar_doc_llm_dry_run(tmp_path: Path) -> None:
    doc_dir = tmp_path / "discusion-01"
    doc_dir.mkdir()
    (doc_dir / "doc.md").write_text("# Título\nContenido de prueba.", encoding="utf-8")

    rep = evaluar_llm.evaluar_doc_llm(
        "discusion-01",
        extracted_dir=tmp_path,
        dry_run=True,
    )
    assert rep["ok"] is True
    assert rep["dry_run"] is True
    assert rep["chars_enviados"] == rep["chars_total"]


def test_evaluar_doc_llm_con_caller_mock(tmp_path: Path) -> None:
    doc_dir = tmp_path / "guia-lab-01"
    doc_dir.mkdir()
    (doc_dir / "doc.md").write_text("# Guía 1\nTexto válido.", encoding="utf-8")

    def fake_caller(**_kwargs: object) -> str:
        return '{"estado": "ok", "puntaje": 9, "motivo": "Limpio", "secciones_malas": []}'

    rep = evaluar_llm.evaluar_doc_llm(
        "guia-lab-01",
        extracted_dir=tmp_path,
        api_key="dummy-test-key",
        caller=fake_caller,
    )
    assert rep["ok"] is True
    assert rep["estado"] == "ok"
    assert rep["puntaje"] == 9
    assert rep["secciones_malas"] == []


def test_evaluar_doc_llm_sin_api_key(tmp_path: Path) -> None:
    doc_dir = tmp_path / "doc-sin-key"
    doc_dir.mkdir()
    (doc_dir / "doc.md").write_text("# Algo\nTexto.", encoding="utf-8")

    rep = evaluar_llm.evaluar_doc_llm(
        "doc-sin-key",
        extracted_dir=tmp_path,
        api_key="",
    )
    assert rep["ok"] is False
    assert "LLM_API_KEY" in rep["error"]
