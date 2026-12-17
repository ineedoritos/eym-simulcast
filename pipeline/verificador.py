"""Verificador determinista de legibilidad para páginas extraídas del corpus EYM.

Compara el Markdown extraído contra la capa de texto del PDF normal (si existe)
y evalúa señales de corrupción, pérdida de cobertura, fórmulas rotas o páginas
sin texto, para decidir si escalar a Marker (Nivel 1) o solicitar Nivel 3.
"""
from __future__ import annotations

import re
from typing import Any

CID_RE = re.compile(r"\(cid:\d+\)")
PALABRA_VALIDA_RE = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]{2,}")
BASURA_RE = re.compile(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]")
SIMBOLO_RARO_RE = re.compile(r"[^\w\s.,;:!?()\[\]{}+\-*/=^$<>%°\"'´`~@#&|\\ÁÉÍÓÚÜÑáéíóúüñ¿¡·±×÷≤≥≠≈∫∑√∂∇∞α-ωΑ-Ω]")


def _tokens_alfanumericos(texto: str) -> set[str]:
    """Extrae un conjunto de palabras normalizadas en minúsculas."""
    return {m.group(0).lower() for m in PALABRA_VALIDA_RE.finditer(texto)}


def evaluar_legibilidad(
    texto_md: str,
    *,
    texto_pdf_normal: str = "",
    tiene_contenido_visual: bool = False,
) -> dict[str, Any]:
    """Evalúa si ``texto_md`` es entendible respecto al PDF normal.

    Devuelve ``{"entendible": bool, "puntaje": float, "motivos": list[str]}``.
    """
    motivos: list[str] = []
    puntaje = 1.0
    limpio = texto_md.strip()
    pdf_limpio = texto_pdf_normal.strip()

    if not limpio:
        if len(pdf_limpio) >= 40 or tiene_contenido_visual:
            motivos.append("sin_texto_extraido")
            return {"entendible": False, "puntaje": 0.0, "motivos": motivos}
        return {"entendible": True, "puntaje": 1.0, "motivos": []}

    if CID_RE.search(limpio):
        motivos.append("glifo_cid_corrupto")
        puntaje -= 0.45

    n_basura = len(BASURA_RE.findall(limpio))
    if n_basura > 0 and (n_basura / max(1, len(limpio))) > 0.01:
        motivos.append("caracteres_reemplazo")
        puntaje -= 0.45

    n_raros = len(SIMBOLO_RARO_RE.findall(limpio))
    if (n_raros / max(1, len(limpio))) > 0.08:
        motivos.append("exceso_simbolos_raros")
        puntaje -= 0.35

    tokens_md = _tokens_alfanumericos(limpio)
    if len(limpio) >= 40 and len(tokens_md) < 3:
        motivos.append("sin_palabras_legibles")
        puntaje -= 0.45

    if len(pdf_limpio) >= 80:
        tokens_pdf = _tokens_alfanumericos(pdf_limpio)
        if len(tokens_pdf) >= 8:
            cobertura = len(tokens_md & tokens_pdf) / len(tokens_pdf)
            if cobertura < 0.55:
                motivos.append(f"perdida_cobertura_pdf({cobertura:.2f})")
                puntaje -= 0.45

    if limpio.count("$") % 2 != 0:
        motivos.append("delimitadores_latex_impares")
        puntaje -= 0.15

    puntaje = max(0.0, round(puntaje, 3))
    entendible = len(motivos) == 0 or (puntaje >= 0.70 and "perdida_cobertura_pdf" not in " ".join(motivos))
    return {"entendible": entendible, "puntaje": puntaje, "motivos": motivos}
