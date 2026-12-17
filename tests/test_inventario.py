"""Pruebas unitarias para ``pipeline.00_inventario`` con fixtures sintéticas."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

import pymupdf
from PIL import Image

from pipeline.comun import REPO_ROOT, leer_json


def _cargar_modulo_inventario():
    ruta = REPO_ROOT / "pipeline" / "00_inventario.py"
    spec = importlib.util.spec_from_file_location("pipeline.inventario_00", ruta)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


inventario = _cargar_modulo_inventario()


def _crear_pdf(ruta: Path, texto: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    pagina = doc.new_page()
    pagina.insert_textbox((72, 72, 520, 720), texto)
    doc.save(ruta)
    doc.close()


def _crear_jpeg(ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (64, 64), color=(10, 20, 30))
    img.save(ruta, format="JPEG")


class TestInventario(unittest.TestCase):
    def test_carpeta_ausente_o_vacia_falla_con_mensaje(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vacia = Path(tmp) / "vacia"
            vacia.mkdir()
            salida = Path(tmp) / "catalogo.json"
            rc_inexistente = inventario.main(
                ["--fuente", str(Path(tmp) / "no-existe"), "--salida", str(salida)]
            )
            rc_vacia = inventario.main(["--fuente", str(vacia), "--salida", str(salida)])
            self.assertNotEqual(rc_inexistente, 0)
            self.assertNotEqual(rc_vacia, 0)
            self.assertFalse(salida.exists())

    def test_deduplicacion_exacta_casi_duplicados_e_idempotencia(self) -> None:
        texto_base = (
            "Universidad Don Bosco. Electricidad y Magnetismo. "
            "Guia de laboratorio sobre ley de Coulomb, campo electrico y potencial. "
        ) * 15

        with tempfile.TemporaryDirectory() as tmp:
            fuente = Path(tmp) / "EYM"
            salida = Path(tmp) / "catalogo.json"

            # Canónico + duplicado exacto (mismo contenido binario)
            pdf_canon = fuente / "Guías de lab" / "GUIA DE LABORATORIO 2.pdf"
            _crear_pdf(pdf_canon, texto_base)
            pdf_exacto = fuente / "V2" / "Lab" / "Guia 2" / "COPIA.pdf"
            pdf_exacto.parent.mkdir(parents=True, exist_ok=True)
            pdf_exacto.write_bytes(pdf_canon.read_bytes())

            # Casi duplicado (mismo texto con espacio extra, distinto PDF binario)
            pdf_casi = fuente / "V2" / "Lab" / "Guia 2" / "GUIA 2.pdf"
            _crear_pdf(pdf_casi, texto_base + "   ")

            # Rúbricas similares deben conservarse como únicas
            _crear_pdf(fuente / "V2" / "Lab" / "Guia 1" / "RUBRICA.pdf", texto_base)
            _crear_pdf(fuente / "V2" / "Lab" / "Guia 2" / "RUBRICA.pdf", texto_base + " ")

            # Imagen JPEG
            _crear_jpeg(fuente / "Trabajos autónomos" / "Parcial IV" / "foto.jpeg")

            rc1 = inventario.main(["--fuente", str(fuente), "--salida", str(salida)])
            self.assertEqual(rc1, 0)
            cat1 = leer_json(salida)

            res = cat1["resumen"]
            self.assertEqual(res["total_archivos"], 6)
            self.assertEqual(res["duplicados_exactos"], 1)
            self.assertEqual(res["casi_duplicados"], 1)
            self.assertEqual(res["canonicos"], 4)

            # Reejecución idempotente
            rc2 = inventario.main(["--fuente", str(fuente), "--salida", str(salida)])
            self.assertEqual(rc2, 0)
            cat2 = leer_json(salida)
            self.assertEqual(
                [(d["slug"], d["sha256"]) for d in cat1["documentos"]],
                [(d["slug"], d["sha256"]) for d in cat2["documentos"]],
            )


if __name__ == "__main__":
    unittest.main()
