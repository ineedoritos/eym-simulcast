"""Pruebas unitarias para normalización y extracción nivel 0 (pipeline/10_extraer.py)."""
from __future__ import annotations

import importlib
import io
import json
import re
from pathlib import Path

import pymupdf
from PIL import Image

from pipeline.comun import normalizar_catalogo, sha256_archivo

extraer = importlib.import_module("pipeline.10_extraer")


def _png_bytes(width: int, height: int, color: tuple[int, int, int] = (30, 90, 180)) -> bytes:
    """Genera un PNG en memoria con las dimensiones indicadas."""
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _crear_pdf_prueba(ruta: Path) -> None:
    """Crea un PDF sintético con texto, imagen grande, icono, fórmula y vector."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()

    # Página 1: texto digital + imagen grande (>=120px) + icono (<120px) + pie
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((72, 72), "Ley de Coulomb y cargas puntuales en el vacio.", fontsize=12)
    p1.insert_image(pymupdf.Rect(72, 110, 272, 270), stream=_png_bytes(200, 160, (20, 100, 160)))
    p1.insert_text((72, 285), "Figura 1.1: Circuito de prueba", fontsize=10)
    # Icono pequeno (<120x120 px) que debe filtrarse
    p1.insert_image(pymupdf.Rect(400, 110, 440, 150), stream=_png_bytes(40, 40, (200, 40, 40)))

    # Página 2: texto con símbolo matemático + diagrama vectorial agrupado
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((72, 72), "Flujo electrico: E · dA = q / ε0 (± 5 µC)", fontsize=12)
    shape = p2.new_shape()
    shape.draw_rect(pymupdf.Rect(100, 150, 260, 270))
    shape.draw_line((100, 150), (260, 270))
    shape.draw_line((100, 270), (260, 150))
    shape.draw_circle((180, 210), 30)
    shape.draw_rect(pymupdf.Rect(150, 180, 210, 240))
    shape.finish(color=(0, 0, 0), width=1.5)
    shape.commit()

    doc.save(ruta)
    doc.close()


def test_normalizar_catalogo_e_idempotencia(tmp_path: Path) -> None:
    fuente = tmp_path / "fuente" / "doc.pdf"
    _crear_pdf_prueba(fuente)
    digest = sha256_archivo(fuente)

    catalogo = {
        "documentos": [
            {
                "slug": "doc-prueba",
                "kind": "discusion",
                "source_path": "fuente/doc.pdf",
                "raw_path": "data/raw/discusiones/doc-prueba.pdf",
                "sha256": digest,
                "clase": "digital_texto",
                "pages": 2,
                "estado": "pendiente",
            }
        ]
    }

    res1 = normalizar_catalogo(catalogo, repo_root=tmp_path)
    assert res1 == {"total": 1, "copiados": 1, "omitidos": 0}
    destino = tmp_path / "data" / "raw" / "discusiones" / "doc-prueba.pdf"
    assert destino.is_file()
    assert sha256_archivo(destino) == digest

    res2 = normalizar_catalogo(catalogo, repo_root=tmp_path)
    assert res2 == {"total": 1, "copiados": 0, "omitidos": 1}


def test_extraccion_nivel0_figuras_filtro_y_cache(tmp_path: Path, monkeypatch) -> None:
    fuente = tmp_path / "fuente" / "prueba.pdf"
    _crear_pdf_prueba(fuente)
    digest = sha256_archivo(fuente)

    doc_meta = {
        "slug": "doc-prueba",
        "kind": "discusion",
        "source_path": "fuente/prueba.pdf",
        "raw_path": "data/raw/discusiones/doc-prueba.pdf",
        "sha256": digest,
        "clase": "digital_texto",
        "pages": 2,
        "estado": "pendiente",
    }
    extracted_root = tmp_path / "data" / "extracted"

    res1 = extraer.extraer_documento_nivel0(
        doc_meta, repo_root=tmp_path, extracted_root=extracted_root
    )
    assert res1["estado"] == "extraido"
    assert res1["pages_total"] == 2
    assert res1["pages_procesadas"] == 2
    assert res1["pages_cache"] == 0

    out_dir = extracted_root / "doc-prueba"
    state = json.loads((out_dir / "state.json").read_text(encoding="utf-8"))
    figs = json.loads((out_dir / "figures.json").read_text(encoding="utf-8"))
    doc_md = (out_dir / "doc.md").read_text(encoding="utf-8")

    assert state["pages"]["1"]["estado"] == "ok"
    assert state["pages"]["2"]["estado"] == "ok"
    assert state["pages"]["1"]["needs_formula"] is False
    assert state["pages"]["2"]["needs_formula"] is True
    assert "<!-- page: 1 -->" in doc_md
    assert "<!-- page: 2 -->" in doc_md

    # El icono de 40x40 px debe haberse filtrado; quedan raster (200x160) y vector
    kinds = {f["kind"] for f in figs}
    assert "raster" in kinds
    assert "vector" in kinds
    for fig in figs:
        assert fig["width"] >= 120 and fig["height"] >= 120
        assert (out_dir / fig["file"]).is_file()

    raster_figs = [f for f in figs if f["kind"] == "raster"]
    assert len(raster_figs) == 1
    assert raster_figs[0]["caption"] == "Figura 1.1: Circuito de prueba"
    assert raster_figs[0]["caption_inferido"] is False

    # Sin figuras huérfanas entre doc.md y figures.json
    refs_md = set(re.findall(r"!\[[^\]]*\]\((images/[^)]+)\)", doc_md))
    files_json = {f["file"] for f in figs}
    assert refs_md == files_json

    # Reejecución sin cambios: 100 % caché, sin duplicar figuras
    res2 = extraer.extraer_documento_nivel0(
        doc_meta, repo_root=tmp_path, extracted_root=extracted_root
    )
    assert res2["pages_procesadas"] == 0
    assert res2["pages_cache"] == 2
    assert res2["figures"] == len(figs)

    # Cambio de hash invalida la caché
    doc_hash_nuevo = dict(doc_meta, sha256="0" * 64)
    res3 = extraer.extraer_documento_nivel0(
        doc_hash_nuevo, repo_root=tmp_path, extracted_root=extracted_root
    )
    assert res3["pages_procesadas"] == 2
    assert res3["figures"] == len(figs)

    # Cambio de versión del extractor invalida la caché
    monkeypatch.setattr(extraer, "EXTRACTOR_VERSION", "9.9.9-test")
    res4 = extraer.extraer_documento_nivel0(
        doc_hash_nuevo, repo_root=tmp_path, extracted_root=extracted_root
    )
    assert res4["pages_procesadas"] == 2


def test_omitir_documento_nivel_superior(tmp_path: Path) -> None:
    doc_meta = {
        "slug": "semana-01-ley-de-coulomb",
        "kind": "presentacion",
        "clase": "diapositiva_visual",
        "pages": 39,
    }
    res = extraer.extraer_documento_nivel0(doc_meta, repo_root=tmp_path)
    assert res["estado"] == "omitido_nivel"
    assert res["pages_procesadas"] == 0


def test_tablas_usan_markitdown_automaticamente(tmp_path: Path) -> None:
    fuente = tmp_path / "fuente" / "con_tabla.pdf"
    fuente.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()

    # Página 1: sin tabla
    p1 = pdf.new_page(width=595, height=842)
    p1.insert_text((72, 72), "Introduccion sin tablas.", fontsize=12)

    # Página 2: tabla con cuadrícula explícita + celdas
    p2 = pdf.new_page(width=595, height=842)
    x0, y0, col_w, row_h = 72, 100, 140, 28
    shape = p2.new_shape()
    for r in range(3):
        for c in range(2):
            shape.draw_rect(
                pymupdf.Rect(x0 + c * col_w, y0 + r * row_h, x0 + (c + 1) * col_w, y0 + (r + 1) * row_h)
            )
    shape.finish(color=(0, 0, 0), width=1.0)
    shape.commit()
    p2.insert_text((x0 + 8, y0 + 18), "Magnitud", fontsize=10)
    p2.insert_text((x0 + col_w + 8, y0 + 18), "Unidad", fontsize=10)
    p2.insert_text((x0 + 8, y0 + row_h + 18), "Carga", fontsize=10)
    p2.insert_text((x0 + col_w + 8, y0 + row_h + 18), "C", fontsize=10)
    p2.insert_text((x0 + 8, y0 + 2 * row_h + 18), "Campo", fontsize=10)
    p2.insert_text((x0 + col_w + 8, y0 + 2 * row_h + 18), "N/C", fontsize=10)

    pdf.save(fuente)
    pdf.close()

    doc_meta = {
        "slug": "doc-con-tabla",
        "kind": "guia_lab",
        "source_path": "fuente/con_tabla.pdf",
        "raw_path": "data/raw/guias/doc-con-tabla.pdf",
        "sha256": sha256_archivo(fuente),
        "clase": "digital_texto",
        "pages": 2,
        "estado": "pendiente",
    }
    extracted_root = tmp_path / "data" / "extracted"
    res = extraer.extraer_documento_nivel0(
        doc_meta, repo_root=tmp_path, extracted_root=extracted_root
    )
    assert res["estado"] == "extraido"

    state = json.loads((extracted_root / "doc-con-tabla" / "state.json").read_text(encoding="utf-8"))
    figs = json.loads((extracted_root / "doc-con-tabla" / "figures.json").read_text(encoding="utf-8"))
    doc_md = (extracted_root / "doc-con-tabla" / "doc.md").read_text(encoding="utf-8")
    assert state["pages"]["1"]["table_extractor"] == "none"
    assert state["pages"]["2"]["table_extractor"] == "markitdown"
    assert figs == []
    assert "Magnitud" in doc_md
    assert "Unidad" in doc_md


def test_regenerar_data_desde_cero(tmp_path: Path, monkeypatch) -> None:
    regenerar = importlib.import_module("pipeline.regenerar_data")
    inv = importlib.import_module("pipeline.00_inventario")

    fuente_dir = tmp_path / "EYM"
    pdf_path = fuente_dir / "Discusiones" / "DISCUSION N1 - EYM.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    texto_largo = "Ley de Coulomb y campo electrico en el vacio. " * 25
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 780), texto_largo, fontsize=11)
    doc.save(pdf_path)
    doc.close()

    catalogo_path = tmp_path / "data" / "catalogo.json"
    extracted_dir = tmp_path / "data" / "extracted"

    monkeypatch.setattr(inv, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(extraer, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(extraer, "EXTRACTED_DIR", extracted_dir)

    rc = regenerar.main(
        ["--fuente", str(fuente_dir), "--catalogo", str(catalogo_path)]
    )
    assert rc == 0
    assert catalogo_path.is_file()
    assert (tmp_path / "data" / "raw" / "discusiones" / "discusion-01.pdf").is_file()
    assert (extracted_dir / "discusion-01" / "doc.md").is_file()
    assert (extracted_dir / "discusion-01" / "state.json").is_file()


def test_verificador_legibilidad_y_rescate_nivel3(tmp_path: Path, monkeypatch) -> None:
    verificador = importlib.import_module("pipeline.verificador")

    ok = verificador.evaluar_legibilidad(
        "Ley de Coulomb y fuerza entre cargas puntuales.",
        texto_pdf_normal="Ley de Coulomb y fuerza entre cargas puntuales.",
    )
    assert ok["entendible"] is True

    corrupto = verificador.evaluar_legibilidad(
        "(cid:12)(cid:14) ???",
        texto_pdf_normal="Texto largo y claro del documento original sobre campo electrico y flujo.",
    )
    assert corrupto["entendible"] is False
    assert "glifo_cid_corrupto" in corrupto["motivos"]

    # Simular PDF escaneado (sin capa de texto, con dibujo) donde Marker también falla -> genera revisar_manual.pdf
    fuente = tmp_path / "fuente" / "escaneo.pdf"
    fuente.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()
    p1 = pdf.new_page(width=400, height=400)
    p1.insert_image(pymupdf.Rect(20, 20, 220, 220), stream=_png_bytes(150, 150))
    pdf.save(fuente)
    pdf.close()

    doc_meta = {
        "slug": "doc-escaneo",
        "kind": "evaluacion",
        "source_path": "fuente/escaneo.pdf",
        "raw_path": "data/raw/evaluaciones/doc-escaneo.pdf",
        "sha256": sha256_archivo(fuente),
        "clase": "escaneado",
        "pages": 1,
        "estado": "pendiente",
    }
    monkeypatch.setattr(extraer, "localizar_marker_single", lambda repo_root=None: Path("marker_single"))
    monkeypatch.setattr(extraer, "extraer_pagina_marker", lambda *a, **kw: None)

    extracted_root = tmp_path / "data" / "extracted"
    res = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=extracted_root,
        estrategia="mix",
    )
    assert res["estado"] == "revisar"
    assert res["requiere_nivel3"] == 1
    out_dir = extracted_root / "doc-escaneo"
    assert (out_dir / "revisar_nivel3.json").is_file()
    assert (out_dir / "revisar_manual.pdf").is_file()
    assert (out_dir / "revisar_pages" / "p0001.png").is_file()


def test_estrategia_mix_y_marker_escalan_correctamente(tmp_path: Path, monkeypatch) -> None:
    fuente = tmp_path / "fuente" / "mixto.pdf"
    fuente.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()
    p1 = pdf.new_page(width=400, height=400)
    p1.insert_image(pymupdf.Rect(20, 20, 220, 220), stream=_png_bytes(150, 150))
    pdf.save(fuente)
    pdf.close()

    doc_meta = {
        "slug": "doc-mix",
        "kind": "presentacion",
        "source_path": "fuente/mixto.pdf",
        "raw_path": "data/raw/presentaciones/doc-mix.pdf",
        "sha256": sha256_archivo(fuente),
        "clase": "diapositiva_visual",
        "pages": 1,
        "estado": "pendiente",
    }
    monkeypatch.setattr(extraer, "localizar_marker_single", lambda repo_root=None: Path("marker_single"))
    monkeypatch.setattr(
        extraer,
        "extraer_pagina_marker",
        lambda *a, **kw: "Contenido recuperado de diapositiva con Marker en LaTeX $E = k q / r^2$.",
    )

    extracted_root = tmp_path / "data" / "extracted"
    res = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=extracted_root,
        estrategia="marker",
    )
    assert res["estado"] == "extraido"
    assert res["requiere_nivel3"] == 0
    state = json.loads((extracted_root / "doc-mix" / "state.json").read_text(encoding="utf-8"))
    assert state["pages"]["1"]["extractor"] == "marker"
    assert not (extracted_root / "doc-mix" / "revisar_manual.pdf").exists()
