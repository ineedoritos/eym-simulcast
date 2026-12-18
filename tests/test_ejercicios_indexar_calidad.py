"""Pruebas de 30_ejercicios.py, 40_indexar.py, kb.py y 50_calidad.py (Issues #7, #8, #10, #11)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from pipeline.comun import escribir_json, escribir_texto


def _cargar(nombre: str, archivo: str):
    ruta = Path(__file__).resolve().parent.parent / "pipeline" / archivo
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


seg = _cargar("t_seg", "20_segmentar.py")
ej_mod = _cargar("t_ej", "30_ejercicios.py")
idx_mod = _cargar("t_idx", "40_indexar.py")
kb_mod = _cargar("t_kb", "kb.py")
cal_mod = _cargar("t_cal", "50_calidad.py")


def _preparar_doc_prueba(tmp_path: Path):
    ext_dir = tmp_path / "extracted"
    units_dir = tmp_path / "units"
    content_dir = tmp_path / "content"
    db_path = tmp_path / "eym.sqlite"

    d1 = ext_dir / "discusion-01"
    escribir_texto(
        d1 / "doc.md",
        """<!-- page: 1 -->
1. Calcule la fuerza eléctrica entre dos cargas de $2\\,\\mu\\mathrm{C}$ usando la ley de Coulomb.

Solución:
Paso 1: Identificar datos $q_1 = q_2 = 2\\,\\mu\\mathrm{C}$ y $r = 1.0\\,\\mathrm{m}$.
Paso 2: Aplicar $F = k_e \\frac{|q_1 q_2|}{r^2}$.
Respuesta: $F = 0.036\\,\\mathrm{N}$

2. Un dipolo eléctrico se encuentra en un campo uniforme. Determine el torque máximo.
""",
    )
    escribir_json(
        d1 / "figures.json",
        [
            {
                "id": "discusion-01:fig:1:1",
                "doc": "discusion-01",
                "page": 1,
                "file": "images/p0001_img01.png",
                "url": "/media/discusion-01/images/p0001_img01.png",
                "kind": "raster",
                "caption": "",
                "caption_inferido": True,
                "bbox": [0, 0, 100, 100],
                "width": 200,
                "height": 200,
            }
        ],
    )
    escribir_json(
        d1 / "state.json",
        {
            "slug": "discusion-01",
            "pages": {
                "1": {"nivel": 0, "estado": "ok", "chars": 320, "needs_formula": True}
            },
        },
    )
    return ext_dir, units_dir, content_dir, db_path


def test_flujo_completo_ejercicios_indexar_kb_calidad(tmp_path: Path):
    ext_dir, units_dir, content_dir, db_path = _preparar_doc_prueba(tmp_path)
    meta = {"slug": "discusion-01", "kind": "discusion", "title": "Discusión 1", "pages": 1}

    seg.segmentar_documento(
        "discusion-01",
        doc_meta=meta,
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    conjunto = ej_mod.extraer_ejercicios_documento(
        "discusion-01",
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    assert len(conjunto.ejercicios) == 2

    # Problema 1 tiene solución completa con 2 pasos y respuesta final
    e1 = conjunto.ejercicios[0]
    assert e1.solucion.estado == "completa"
    assert len(e1.solucion.pasos) == 2
    assert e1.solucion.respuesta_final_latex == "F = 0.036\\,\\mathrm{N}"

    # Problema 2 NO tiene solución -> debe quedar sin_solucion sin inventar nada
    e2 = conjunto.ejercicios[1]
    assert e2.solucion.estado == "sin_solucion"
    assert e2.solucion.pasos == []
    assert e2.solucion.respuesta_final_latex is None

    # Indexar en SQLite/FTS5
    conn = idx_mod.inicializar_bd(db_path)
    try:
        res1 = idx_mod.indexar_documento(
            conn,
            "discusion-01",
            doc_meta=meta,
            extracted_dir=ext_dir,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=tmp_path,
        )
        assert res1["units"] == 2
        assert res1["exercises"] == 2
        assert res1["figures"] == 1
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA journal_mode;").fetchone()[0].lower() == "wal"

        # Idempotencia al reindexar
        idx_mod.indexar_documento(
            conn,
            "discusion-01",
            doc_meta=meta,
            extracted_dir=ext_dir,
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=tmp_path,
        )
        assert conn.execute("SELECT COUNT(*) FROM units").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 2
    finally:
        conn.close()

    # Consultas vía kb.py (con y sin tildes)
    conn_ro = kb_mod._abrir_solo_lectura(db_path)
    try:
        r_sin_tilde = kb_mod.buscar_unidades(conn_ro, "electrico")
        r_con_tilde = kb_mod.buscar_unidades(conn_ro, "eléctrico")
        assert len(r_sin_tilde) >= 1
        assert len(r_con_tilde) >= 1

        u = kb_mod.obtener_unidad(conn_ro, "discusion-01::problema-01", max_chars=200)
        assert u is not None
        assert len(u["ejercicios"]) == 1

        ex = kb_mod.obtener_ejercicio(conn_ro, "discusion-01::problema-01#ej-01")
        assert ex is not None
        assert ex["solucion"]["estado"] == "completa"

        ind = kb_mod.obtener_indice(conn_ro, "discusion-01")
        assert ind is not None
        assert len(ind["unidades"]) == 2
    finally:
        conn_ro.close()

    # Calidad sin errores graves
    rep = cal_mod.evaluar_documento(
        "discusion-01",
        doc_meta=meta,
        extracted_dir=ext_dir,
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    assert rep["ok"] is True
    assert rep["figuras_sin_pie"] == 1
    assert rep["ejercicios_con_solucion_pct"] == 50.0


def test_calidad_detecta_errores_graves_y_codigo_salida(tmp_path: Path):
    ext_dir, units_dir, content_dir, _ = _preparar_doc_prueba(tmp_path)
    # Romper fórmula en doc.md y marcar página en error
    escribir_texto(ext_dir / "discusion-01" / "doc.md", "<!-- page: 1 -->\nFórmula rota $E = mc^2\n")
    escribir_json(
        ext_dir / "discusion-01" / "state.json",
        {"slug": "discusion-01", "pages": {"1": {"nivel": 0, "estado": "error", "chars": 10}}},
    )
    json_out = tmp_path / "calidad.json"
    code = cal_mod.main(
        [
            "--doc",
            "discusion-01",
            "--extracted-dir",
            str(ext_dir),
            "--units-dir",
            str(units_dir),
            "--content-dir",
            str(content_dir),
            "--json-out",
            str(json_out),
        ]
    )
    assert code == 1
    assert json_out.is_file()


def test_calidad_detecta_json_invalido_unidad_vacia_y_cobertura(tmp_path: Path):
    ext_dir, units_dir, content_dir, _ = _preparar_doc_prueba(tmp_path)
    meta = {"slug": "discusion-01", "kind": "discusion", "title": "Discusión 1", "pages": 2}

    # Crear manifest con página 2 sin cobertura y una unidad vacía
    u_dir = units_dir / "discusion-01"
    escribir_texto(u_dir / "001-problema-01.md", "# Problema 1\n")
    escribir_json(
        u_dir / "manifest.json",
        {
            "doc": "discusion-01",
            "kind": "discusion",
            "title": "Discusión 1",
            "total_pages": 2,
            "ignored_pages": [],
            "units": [
                {
                    "id": "discusion-01::problema-01",
                    "doc": "discusion-01",
                    "kind": "discusion",
                    "order": 1,
                    "title": "Problema 1",
                    "breadcrumb": ["Discusión 1", "Problema 1"],
                    "pages": [1, 1],
                    "markdown_file": str(u_dir / "001-problema-01.md"),
                    "figures": [],
                    "temas": [],
                    "hash": "sha256:" + "a" * 64,
                }
            ],
        },
    )
    # Crear ejercicios.json inválido contra Pydantic (completa sin pasos)
    escribir_json(
        content_dir / "discusion-01.ejercicios.json",
        {
            "doc": "discusion-01",
            "ejercicios": [
                {
                    "id": "discusion-01::problema-01#ej-01",
                    "doc": "discusion-01",
                    "unit_id": "discusion-01::problema-01",
                    "numero": "1",
                    "titulo": "Prueba",
                    "enunciado_md": "Enunciado",
                    "source": {"doc": "discusion-01", "page": 1},
                    "solucion": {
                        "estado": "completa",
                        "respuesta_final_latex": "1",
                        "pasos": [],
                    },
                    "hash": "sha256:" + "b" * 64,
                }
            ],
        },
    )

    rep1 = cal_mod.evaluar_documento(
        "discusion-01",
        doc_meta=meta,
        extracted_dir=ext_dir,
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    rep2 = cal_mod.evaluar_documento(
        "discusion-01",
        doc_meta=meta,
        extracted_dir=ext_dir,
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    assert rep1 == rep2  # Determinista
    assert rep1["ok"] is False
    assert rep1["unidades_vacias"] == 1
    assert rep1["paginas_sin_cobertura"] == [2]
    assert rep1["ejercicios_invalidos"] == 1
    assert any("ejercicios.json inválido" in e for e in rep1["errores_graves"])
    assert any("Páginas sin cobertura" in e for e in rep1["errores_graves"])


def test_actualizar_ledger_solo_toca_filas_procesadas(tmp_path: Path):
    ledger = tmp_path / "progreso.md"
    ledger.write_text(
        """# Progreso

## Resumen

| Estado | Docs |
|---|---|
| `pendiente` | 2 |
| `extraido` | 0 |
| `ok` | 0 |
| `revisar` / `error` | 0 |

## Discusiones

| slug | tipo | págs | clase | nivel | estado | notas |
|---|---|---|---|---|---|---|
| discusion-01 | discusion | 10 | digital_texto | 0 | pendiente | |
| discusion-02 | discusion | 6 | digital_texto | 0 | pendiente | intacta |
""",
        encoding="utf-8",
    )
    ok = idx_mod.actualizar_ledger_progreso(
        ledger,
        {"discusion-01": {"estado": "indexado", "units": 12, "exercises": 12, "figures": 4}},
    )
    assert ok is True
    texto = ledger.read_text(encoding="utf-8")
    assert "| discusion-01 | discusion | 10 | digital_texto | 0 | indexado |" in texto
    assert "| discusion-02 | discusion | 6 | digital_texto | 0 | pendiente | intacta |" in texto
    assert "| `indexado` | 1 |" in texto
    assert "| `pendiente` | 1 |" in texto


def test_discusion_con_respuestas_al_final_y_formato_guion(tmp_path: Path):
    ext_dir = tmp_path / "extracted"
    units_dir = tmp_path / "units"
    content_dir = tmp_path / "content"

    # Caso A: respuestas al final en 2 columnas (estilo discusion-01)
    d1 = ext_dir / "discusion-01"
    escribir_texto(
        d1 / "doc.md",
        """<!-- page: 1 -->
1. Calcule la carga en la moneda de cobre.
2. Calcule el número de protones en el anillo.

<!-- page: 2 -->
# **<u>RESPUESTAS DISCUSIÓN 1</u>**

**1) a) 7.18 x 10**<sup>**11**</sup> **2)** 4.27x10<sup>24</sup> protones
""",
    )
    escribir_json(d1 / "figures.json", [])
    escribir_json(d1 / "state.json", {"pages": {"1": {"estado": "ok"}, "2": {"estado": "ok"}}})

    m1 = seg.segmentar_documento(
        "discusion-01",
        doc_meta={"kind": "discusion", "title": "Discusión 1", "pages": 2},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    assert len(m1.units) == 2
    ej1 = ej_mod.extraer_ejercicios_documento(
        "discusion-01",
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    assert len(ej1.ejercicios) == 2
    assert ej1.ejercicios[0].solucion.estado == "parcial"
    assert "7.18" in (ej1.ejercicios[0].solucion.respuesta_final_latex or "")
    assert ej1.ejercicios[1].solucion.estado == "parcial"
    assert "4.27" in (ej1.ejercicios[1].solucion.respuesta_final_latex or "")

    # Caso B: guion y R/ inline (estilo discusion-02..06)
    d2 = ext_dir / "discusion-02"
    escribir_texto(
        d2 / "doc.md",
        """<!-- page: 1 -->
18-Una esfera metálica de 15 cm tiene carga de 3 uC.
R/ a) 1.2x10^6 V/m b) 1.80x10^5 V
""",
    )
    escribir_json(d2 / "figures.json", [])
    escribir_json(d2 / "state.json", {"pages": {"1": {"estado": "ok"}}})
    m2 = seg.segmentar_documento(
        "discusion-02",
        doc_meta={"kind": "discusion", "title": "Discusión 2", "pages": 1},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    assert len(m2.units) == 1
    ej2 = ej_mod.extraer_ejercicios_documento(
        "discusion-02",
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    assert len(ej2.ejercicios) == 1
    assert ej2.ejercicios[0].numero == "18"
    assert ej2.ejercicios[0].solucion.estado == "parcial"
    assert "1.2x10^6" in (ej2.ejercicios[0].solucion.respuesta_final_latex or "")


def test_ejercicios_respuestas_picture_text_espacios_idempotencia_y_no_escribe_invalido(tmp_path: Path):
    import pytest
    from pydantic import ValidationError

    ext_dir = tmp_path / "extracted"
    units_dir = tmp_path / "units"
    content_dir = tmp_path / "content"

    # Respuestas con <br>, picture text, números seguidos ("28) 2)") y "R /" con encabezado
    d1 = ext_dir / "discusion-06"
    escribir_texto(
        d1 / "doc.md",
        """<!-- page: 1 -->
1. Primer problema con respuesta en columna.
2. Segundo problema con respuesta tras número seguido.
3. Tercer problema con respuesta en bloque de imagen.
<!-- Start of picture text -->
a b<br>R/ C = e0*A/(a - b)<br><!-- End of picture text -->
4. Cuarto problema con respuesta en encabezado.
## **R / b) 3.00 N, 6.00 W**

<!-- page: 2 -->
# **<u>RESPUESTAS DISCUSIÓN 6</u>**
**1)** 10 N **28) 2)** 4.27x10<sup>24</sup> protones
<!-- Start of picture text -->
<br>24) 0.24 m<br><!-- End of picture text -->
""",
    )
    escribir_json(d1 / "figures.json", [])
    escribir_json(d1 / "state.json", {"pages": {"1": {"estado": "ok"}, "2": {"estado": "ok"}}})

    seg.segmentar_documento(
        "discusion-06",
        doc_meta={"kind": "discusion", "title": "Discusión 6", "pages": 2},
        extracted_dir=ext_dir,
        units_dir=units_dir,
        repo_root=tmp_path,
    )
    c1 = ej_mod.extraer_ejercicios_documento(
        "discusion-06",
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    c2 = ej_mod.extraer_ejercicios_documento(
        "discusion-06",
        units_dir=units_dir,
        content_dir=content_dir,
        repo_root=tmp_path,
    )
    # Idempotencia de IDs y hashes
    assert [e.id for e in c1.ejercicios] == [e.id for e in c2.ejercicios]
    assert [e.hash for e in c1.ejercicios] == [e.hash for e in c2.ejercicios]
    assert all(e.solucion.estado == "parcial" for e in c1.ejercicios)
    assert "4.27" in (c1.ejercicios[1].solucion.respuesta_final_latex or "")
    assert "e0*A" in (c1.ejercicios[2].solucion.respuesta_final_latex or "")
    assert "3.00 N" in (c1.ejercicios[3].solucion.respuesta_final_latex or "")

    # Manifiesto inválido -> ValidationError y NO escribe archivo .ejercicios.json
    bad_dir = units_dir / "doc-invalido"
    escribir_json(bad_dir / "manifest.json", {"doc": "doc-invalido", "kind": "tipo_invalido"})
    with pytest.raises(ValidationError):
        ej_mod.extraer_ejercicios_documento(
            "doc-invalido",
            units_dir=units_dir,
            content_dir=content_dir,
            repo_root=tmp_path,
        )
    assert not (content_dir / "doc-invalido.ejercicios.json").exists()
