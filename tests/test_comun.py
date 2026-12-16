"""Pruebas de humo para ``pipeline.comun`` (sin acceso a red ni modelos pesados)."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from pipeline.comun import (
    REPO_ROOT,
    escribir_json,
    leer_json,
    resolver_ruta,
    sha256_archivo,
    sha256_texto,
    slugify,
)


class TestComun(unittest.TestCase):
    def test_repo_root_y_resolver_ruta(self) -> None:
        self.assertTrue((REPO_ROOT / "pyproject.toml").is_file())
        rel = resolver_ruta("pipeline/comun.py")
        self.assertEqual(rel, (REPO_ROOT / "pipeline" / "comun.py").resolve())

    def test_slugify_estable(self) -> None:
        self.assertEqual(
            slugify("Discusión N° 1 — Ley de Coulomb"),
            "discusion-n-1-ley-de-coulomb",
        )
        self.assertEqual(slugify("  ÁÉÍÓÚ üñ  "), "aeiou-un")
        self.assertEqual(slugify("..."), "")

    def test_sha256_archivo_y_texto(self) -> None:
        contenido = b"Campo electrico y ley de Gauss\n"
        esperado = hashlib.sha256(contenido).hexdigest()
        self.assertEqual(sha256_texto(contenido.decode("utf-8")), esperado)

        with tempfile.TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "muestra.txt"
            archivo.write_bytes(contenido)
            self.assertEqual(sha256_archivo(archivo), esperado)

    def test_json_utf8_sin_bom(self) -> None:
        datos = {"titulo": "Física II — EYM", "unidades": [1, 2, 3]}
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "sub" / "datos.json"
            escribir_json(destino, datos)
            crudo = destino.read_bytes()
            self.assertFalse(crudo.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(leer_json(destino), datos)


if __name__ == "__main__":
    unittest.main()
