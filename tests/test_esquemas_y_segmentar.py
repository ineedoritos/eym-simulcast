"""Pruebas de pipeline/esquemas.py y pipeline/20_segmentar.py (Issues #9 y #10)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from pipeline.comun import escribir_json, escribir_texto
from pipeline.esquemas import (
    Ejercicio,
    PasoSolucion,
    ProcedenciaEjercicio,
    Solucion,
    validar_formulas_latex,
)


def _cargar_segmentar():
    ruta = Path(__file__).resolve().parent.parent / "pipeline" / "20_segmentar.py"
    spec = importlib.util.spec_from_file_location("mod_20_segmentar", ruta)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


seg = _cargar_segmentar()


def test_validacion_solucion_pydantic():
    # Completa sin pasos debe fallar
    with pytest.raises(ValidationError):
        Solucion(estado="completa", respuesta_final_latex="F = 1\\,\\mathrm{N}", pasos=[])

    # sin_solucion con pasos o respuesta debe fallar
    with pytest.raises(ValidationError):
        Solucion(
            estado="sin_solucion",
            respuesta_final_latex="F = 1\\,\\mathrm{N}",
            pasos=[],
        )
    with pytest.raises(ValidationError):
        Solucion(
            estado="sin_solucion",
            respuesta_final_latex=None,
            pasos=[PasoSolucion(n=1, titulo="Paso 1", latex="", explicacion="Texto")],
        )

    # Casos válidos
    s_vacia = Solucion(estado="sin_solucion", respuesta_final_latex=None, pasos=[])
    assert s_vacia.estado == "sin_solucion"

    ej = Ejercicio(
        id="discusion-01::problema-01#ej-01",
        doc="discusion-01",
        unit_id="discusion-01::problema-01",
        numero="1",
        titulo="Moneda de cobre",
        enunciado_md="Calcule la carga $q$.",
        source=ProcedenciaEjercicio(doc="discusion-01", page=1),
        solucion=s_vacia,
        hash="sha256:" + "0" * 64,
    )
    assert ej.metodo == "regex"


def test_validar_formulas_latex():
    assert validar_formulas_latex("Fuerza $F = k \\frac{q_1 q_2}{r^2}$ y $$E = \\left( \\frac{F}{q} \\right)$$") == []
    assert validar_formulas_latex("Precio \\$10 y fórmula $q = 2\\,\\mathrm{C}$") == []

    errs_impar = validar_formulas_latex("Fórmula rota $F = ma")
    assert any("impares" in e for e in errs_impar)

    errs_left = validar_formulas_latex("$$\\left( a + b $$")
    assert any("\\left" in e for e in errs_left)

    errs_env = validar_formulas_latex("$$\\begin{aligned} x = 1$$")
    assert any("\\begin{aligned}" in e for e in errs_env)

    errs_prohib = validar_formulas_latex("Usa \\(x^2\\) aquí")
    assert any("prohibidos" in e for e in errs_prohib)


def test_segmentar_discusion_guia_presentacion_e_idempotencia(tmp_path: Path):
    ext_dir = tmp_path / "extracted"
    units_dir = tmp_path / "units"

    # 1. Discusión con 2 páginas y 3 problemas
    d1 = ext_dir / "discusion-01"
    escribir_texto(
        d1 / "doc.md",
        """<!-- page: 1 -->
UNIDAD I: CAMPO ELÉCTRICO Y LEY DE GAUSS
1.6 Ley de Coulomb.
1. Dos cargas puntuales de $2\\,\\mu\\mathrm{C}$ están separadas $1.0\\,\\mathrm{m}$. Calcule la fuerza.

2. En un triángulo equilátero se ubican tres cargas. Determine la fuerza neta.

<!-- page: 2 -->
3. Una carga en un campo eléctrico uniforme experimenta aceleración.
""",
    )
    escribir_json(
        d1 / "figures.json",
        [
            {
                "id": "discusion-01:fig:1:1",
                "doc": "discusion-01",
                "page": 1,
                "file": "images/p0001_fig1.png",
                "url": "/media/discusion-01/images/p0001_fig1.png",
                "kind": "raster",
                "caption": "Figura 1: Cargas",
                "caption_inferido": False,
                "bbox": [0, 0, 100, 100],
                "width": 200,
                "height": 150,
            }
        ],
    )
    escribir_json(d1 / "state.json", {"pages": {"1": {"estado": "ok"}, "2": {"estado": "ok"}}})

    m1 = seg.segmentar_documento(
        "discusion-01",
        doc_meta={"kind": "discusion", "title": "Discusión 1", "pages": 2},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    assert len(m1.units) == 3
    assert m1.units[0].id == "discusion-01::problema-01"
    assert "discusion-01:fig:1:1" in m1.units[0].figures
    assert m1.ignored_pages == []
    assert "ley-de-coulomb" in m1.units[0].temas

    # Idempotencia: reejecutar produce los mismos IDs y hashes
    m1_rep = seg.segmentar_documento(
        "discusion-01",
        doc_meta={"kind": "discusion", "title": "Discusión 1", "pages": 2},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    assert [u.id for u in m1.units] == [u.id for u in m1_rep.units]
    assert [u.hash for u in m1.units] == [u.hash for u in m1_rep.units]

    # 2. Guía de laboratorio con secciones
    g2 = ext_dir / "guia-lab-02"
    escribir_texto(
        g2 / "doc.md",
        """<!-- page: 1 -->
COMPETENCIA
C1. Mide corriente eléctrica en un circuito CD.

FUNDAMENTO TEÓRICO
El amperímetro se conecta siempre en serie.

<!-- page: 2 -->
TAREA PREVIA
1. ¿Por qué se usa la escala máxima primero?
2. ¿Cómo se conecta un amperímetro?
""",
    )
    escribir_json(g2 / "figures.json", [])
    escribir_json(g2 / "state.json", {"pages": {"1": {"estado": "ok"}, "2": {"estado": "ok"}}})

    mg = seg.segmentar_documento(
        "guia-lab-02",
        doc_meta={"kind": "guia_lab", "title": "Guía de laboratorio 2", "pages": 2},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    assert len(mg.units) == 3
    assert mg.ignored_pages == []
    assert all((tmp_path / u.markdown_file).read_text(encoding="utf-8").startswith("# ") for u in mg.units)

    # 3. Tipo no soportado debe lanzar ValueError claro
    with pytest.raises(ValueError, match="no soportado"):
        seg.segmentar_documento(
            "discusion-01",
            doc_meta={"kind": "video_desconocido", "title": "X", "pages": 2},
            extracted_dir=ext_dir,
            units_dir=units_dir,
            repo_root=tmp_path,
        )
