"""Utilidades comunes para el pipeline de extracción del corpus EYM.

Incluye resolución de rutas respecto a la raíz del repositorio, generación
determinista de slugs ASCII, cálculo de hashes SHA-256 y lectura/escritura de
archivos JSON y texto en UTF-8 sin BOM.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unicodedata
from hashlib import sha256
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = REPO_ROOT / "EYM-20261216T210421Z-1-001" / "EYM"
DATA_DIR = REPO_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXTRACTED_DIR = DATA_DIR / "extracted"
UNITS_DIR = DATA_DIR / "units"
CONTENT_DIR = DATA_DIR / "content"
LLM_CACHE_DIR = DATA_DIR / "llm_cache"
CATALOGO_PATH = DATA_DIR / "catalogo.json"
DB_PATH = DATA_DIR / "eym.sqlite"
MINERU_VENV_DIR = REPO_ROOT / ".venv-mineru"

_NO_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def resolver_ruta(ruta: str | Path, *, base: Path = REPO_ROOT) -> Path:
    """Resuelve una ruta relativa respecto a ``base`` (por defecto ``REPO_ROOT``)."""
    destino = Path(ruta)
    if destino.is_absolute():
        return destino.resolve()
    return (base / destino).resolve()


def slugify(texto: str) -> str:
    """Convierte ``texto`` en un slug ASCII ``kebab-case`` estable."""
    normalizado = unicodedata.normalize("NFKD", texto)
    sin_acentos = "".join(
        caracter for caracter in normalizado if not unicodedata.combining(caracter)
    )
    limpio = _NO_ALNUM_RE.sub("-", sin_acentos.lower()).strip("-")
    return limpio


def sha256_texto(texto: str) -> str:
    """Devuelve el hash SHA-256 hexadecimal en minúsculas de ``texto`` (UTF-8)."""
    return sha256(texto.encode("utf-8")).hexdigest()


def sha256_archivo(ruta: str | Path, *, chunk_size: int = 1024 * 1024) -> str:
    """Calcula el hash SHA-256 de un archivo leyéndolo por bloques."""
    path = Path(ruta)
    digest = sha256()
    with path.open("rb") as fh:
        while bloque := fh.read(chunk_size):
            digest.update(bloque)
    return digest.hexdigest()


def leer_json(ruta: str | Path) -> Any:
    """Lee un archivo JSON codificado en UTF-8 sin BOM."""
    path = Path(ruta)
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def escribir_json(ruta: str | Path, datos: Any, *, indent: int = 2) -> Path:
    """Escribe ``datos`` como JSON UTF-8 sin BOM de forma atómica."""
    path = Path(ruta)
    path.parent.mkdir(parents=True, exist_ok=True)
    contenido = json.dumps(datos, ensure_ascii=False, indent=indent) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(contenido)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
    return path


def escribir_texto(ruta: str | Path, contenido: str) -> Path:
    """Escribe texto UTF-8 sin BOM creando directorios padre si faltan."""
    path = Path(ruta)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contenido, encoding="utf-8", newline="\n")
    return path


def normalizar_documento(
    doc: dict[str, Any], *, repo_root: Path = REPO_ROOT
) -> tuple[str, Path]:
    """Copia un documento canónico a su ``raw_path`` sin tocar el original.

    Si el archivo destino ya existe con el mismo ``sha256``, no se recopia.
    Devuelve ``("copiado" | "omitido", ruta_destino)``.
    """
    origen = resolver_ruta(doc["source_path"], base=repo_root)
    destino = resolver_ruta(doc["raw_path"], base=repo_root)
    if not origen.is_file():
        raise FileNotFoundError(f"No existe el archivo fuente: {origen}")

    hash_esperado = doc.get("sha256")
    if destino.is_file() and hash_esperado and sha256_archivo(destino) == hash_esperado:
        return "omitido", destino

    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origen, destino)
    return "copiado", destino


def normalizar_catalogo(
    catalogo: dict[str, Any],
    *,
    repo_root: Path = REPO_ROOT,
    slugs: set[str] | None = None,
) -> dict[str, int]:
    """Normaliza a ``data/raw/`` todos los documentos canónicos del catálogo."""
    contadores = {"total": 0, "copiados": 0, "omitidos": 0}
    for doc in catalogo.get("documentos", []):
        if slugs is not None and doc.get("slug") not in slugs:
            continue
        contadores["total"] += 1
        estado, _ = normalizar_documento(doc, repo_root=repo_root)
        if estado == "copiado":
            contadores["copiados"] += 1
        else:
            contadores["omitidos"] += 1
    return contadores
