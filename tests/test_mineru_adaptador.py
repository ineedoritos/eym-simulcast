"""Pruebas unitarias 100 % mockeadas para el adaptador de MinerU 4 y la flag --usar-mineru."""
from __future__ import annotations

import importlib
import json
import subprocess
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pymupdf

from pipeline.comun import escribir_json, sha256_archivo
from pipeline.mineru_adaptador import (
    extraer_paginas_mineru,
    validar_formulas_latex,
)

extraer = importlib.import_module("pipeline.10_extraer")


def _crear_pdf_paginas(ruta: Path, textos: list[str]) -> str:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for txt in textos:
        p = doc.new_page(width=595, height=842)
        if txt:
            p.insert_text((72, 72), txt, fontsize=11)
    doc.save(ruta)
    doc.close()
    return sha256_archivo(ruta)


def test_sin_flag_no_invoca_mineru(tmp_path: Path, monkeypatch) -> None:
    pdf_path = tmp_path / "fuente" / "doc.pdf"
    digest = _crear_pdf_paginas(pdf_path, ["Texto digital limpio de prueba."])
    doc_meta = {
        "slug": "doc-sin-mineru",
        "kind": "discusion",
        "source_path": "fuente/doc.pdf",
        "raw_path": "data/raw/discusiones/doc-sin-mineru.pdf",
        "sha256": digest,
        "clase": "digital_texto",
        "pages": 1,
        "estado": "pendiente",
    }

    def _prohibido(*args, **kwargs):
        raise AssertionError("No debe invocarse subprocess.run sin --usar-mineru")

    monkeypatch.setattr(subprocess, "run", _prohibido)

    res = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=tmp_path / "data" / "extracted",
        estrategia="nivel0",
        usar_mineru=False,
    )
    assert res["estado"] == "extraido"
    assert res["pages_procesadas"] == 1


def test_con_flag_falla_si_falta_binario(tmp_path: Path, capsys) -> None:
    catalogo_path = tmp_path / "data" / "catalogo.json"
    escribir_json(catalogo_path, {"documentos": []})
    bin_inexistente = tmp_path / "no_existe" / "mineru-kit.exe"

    rc = extraer.main(
        [
            "--catalogo",
            str(catalogo_path),
            "--usar-mineru",
            "--mineru-bin",
            str(bin_inexistente),
        ]
    )
    capturado = capsys.readouterr()
    assert rc == 2
    assert "no existe" in capturado.err.lower() or "mineru" in capturado.err.lower()


def test_adaptador_invoca_mineru_y_mapea_paginas(tmp_path: Path, monkeypatch) -> None:
    pdf_path = tmp_path / "libro.pdf"
    _crear_pdf_paginas(
        pdf_path,
        ["Pagina 1", "Pagina 2", "Pagina 3", "Pagina 4", "Pagina 5"],
    )
    fake_bin = tmp_path / "mineru-kit.exe"
    fake_bin.write_text("stub", encoding="utf-8")

    comandos_ejecutados: list[list[str]] = []

    def _fake_run(cmd, **kwargs):
        comandos_ejecutados.append(cmd)
        out_dir = Path(cmd[cmd.index("-o") + 1])
        zip_path = out_dir / "resultado.zip"
        middle_json = {
            "pdf_info": [
                {"para_blocks": [{"markdown": "Fórmula pág 2: $$E = k q / r^2$$"}]},
                {"para_blocks": [{"markdown": "Fórmula pág 5: $\\Phi = E A$"}]},
            ]
        }
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("markdown.md", "Fórmula pág 2\n\nFórmula pág 5")
            zf.writestr("middle_json.json", json.dumps(middle_json))
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    resultados = extraer_paginas_mineru(
        pdf_path,
        [1, 4],  # páginas 2 y 5 (base 0)
        slug="libro-test",
        images_dir=tmp_path / "images",
        tier="basic",
        mineru_bin=fake_bin,
        repo_root=tmp_path,
    )

    assert len(comandos_ejecutados) == 1
    cmd = comandos_ejecutados[0]
    assert "--tier" in cmd and cmd[cmd.index("--tier") + 1] == "basic"
    assert "--format" in cmd and cmd[cmd.index("--format") + 1] == "zip"

    assert set(resultados.keys()) == {2, 5}
    assert resultados[2].pagina_original == 2
    assert "k q / r^2" in resultados[2].markdown
    assert resultados[5].pagina_original == 5
    assert resultados[5].formula_warnings == []


def test_validador_latex_detecta_errores(tmp_path: Path) -> None:
    md_ok = r"Campo: $\vec{E} = \frac{1}{4\pi\varepsilon_0}\frac{q}{r^2}\hat{r}$"
    assert validar_formulas_latex(md_ok, repo_root=tmp_path) == []

    md_roto = (
        r"Llave sin cerrar: $\frac{1}{2$ y "
        r"paréntesis roto: $\left( a + b $ y $ suelto"
    )
    errores = validar_formulas_latex(md_roto, repo_root=tmp_path)
    mensajes = " | ".join(e["error"] for e in errores)
    assert "Llaves" in mensajes or "Delimitadores" in mensajes
    assert "Delimitadores '$' impares" in mensajes

    md_left = r"$$\left( x + y$$"
    errores_left = validar_formulas_latex(md_left, repo_root=tmp_path)
    assert any("\\left" in e["error"] for e in errores_left)


def test_idempotencia_cache_por_nivel(tmp_path: Path, monkeypatch) -> None:
    pdf_path = tmp_path / "fuente" / "guia.pdf"
    digest = _crear_pdf_paginas(pdf_path, ["Campo con simbolo µC y integral."])
    doc_meta = {
        "slug": "guia-cache",
        "kind": "guia_lab",
        "source_path": "fuente/guia.pdf",
        "raw_path": "data/raw/guias/guia-cache.pdf",
        "sha256": digest,
        "clase": "digital_texto",
        "pages": 1,
        "estado": "pendiente",
    }
    extracted_root = tmp_path / "data" / "extracted"

    # 1) Corrida en Nivel 0 (sin MinerU)
    res_n0 = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=extracted_root,
        estrategia="nivel0",
        usar_mineru=False,
    )
    assert res_n0["estado"] == "extraido"
    assert res_n0["pages_procesadas"] == 1

    llamadas_mineru = 0
    fake_bin = tmp_path / "mineru-kit.exe"
    fake_bin.write_text("stub", encoding="utf-8")

    def _fake_mineru(*args, **kwargs):
        nonlocal llamadas_mineru
        llamadas_mineru += 1
        from pipeline.mineru_adaptador import ResultadoPaginaMinerU

        return {
            1: ResultadoPaginaMinerU(
                pagina_original=1,
                markdown=r"Campo con fórmula $$\vec{E} = \frac{q}{4\pi\varepsilon_0 r^2}$$",
                formulas_detectadas=1,
                formula_warnings=[],
                figuras=[],
                tier="standard",
            )
        }

    import pipeline.mineru_adaptador as ma

    monkeypatch.setattr(ma, "extraer_paginas_mineru", _fake_mineru)

    # 2) Activar --usar-mineru sobre página que estaba en Nivel 0 -> sí se actualiza a Nivel 1
    res_n1 = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=extracted_root,
        estrategia="nivel0",
        usar_mineru=True,
        mineru_bin=fake_bin,
        mineru_tier="standard",
        mineru_solo_formulas=True,
    )
    assert llamadas_mineru == 1
    assert res_n1["estado"] == "extraido"

    # 3) Reejecutar con mismo hash y tier -> caché hit, NO vuelve a llamar a MinerU
    res_n1_cache = extraer.extraer_documento_nivel0(
        doc_meta,
        repo_root=tmp_path,
        extracted_root=extracted_root,
        estrategia="nivel0",
        usar_mineru=True,
        mineru_bin=fake_bin,
        mineru_tier="standard",
        mineru_solo_formulas=True,
    )
    assert llamadas_mineru == 1
    assert res_n1_cache["pages_cache"] == 1
    assert res_n1_cache["pages_procesadas"] == 0
