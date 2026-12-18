"""Esquemas Pydantic de entrada/salida para la API FastAPI de EYM SIMULCAST."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from pipeline.esquemas import (
    DificultadEjercicio,
    KindDocumento,
    PasoSolucion,
    Solucion,
    VideoExplicacion,
    validar_formulas_latex,
)


class UnidadPayload(BaseModel):
    doc: str = Field(min_length=1, max_length=120)
    collection: str = Field(default="general", min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    kind: KindDocumento = "leccion"
    content_md: str = Field(min_length=1)
    breadcrumb: list[str] = Field(default_factory=list)
    temas: list[str] = Field(default_factory=list)
    page_start: int = Field(default=1, ge=0)
    page_end: int = Field(default=1, ge=0)
    order_num: int | None = Field(default=None, ge=1)

    @field_validator("content_md")
    @classmethod
    def _validar_formulas(cls, valor: str) -> str:
        errores = validar_formulas_latex(valor)
        if errores:
            raise ValueError("Error en fórmulas LaTeX: " + "; ".join(errores))
        return valor


class EjercicioPayload(BaseModel):
    unit_id: str = Field(min_length=1)
    numero: str = Field(default="1", min_length=1, max_length=20)
    titulo: str = Field(min_length=1, max_length=200)
    enunciado_md: str = Field(min_length=1)
    temas: list[str] = Field(default_factory=list)
    dificultad: DificultadEjercicio | None = None
    source_page: int = Field(default=1, ge=0)
    solucion: Solucion
    video_explicacion: VideoExplicacion | None = None

    @field_validator("enunciado_md")
    @classmethod
    def _validar_enunciado(cls, valor: str) -> str:
        errores = validar_formulas_latex(valor)
        if errores:
            raise ValueError("Error en fórmulas del enunciado: " + "; ".join(errores))
        return valor


class VideoExplicacionPayload(VideoExplicacion):
    """Payload de creación/actualización de la clase en video de un ejercicio."""

    @field_validator("guion_md")
    @classmethod
    def _validar_formulas_guion(cls, valor: str) -> str:
        if not valor:
            return valor
        errores = validar_formulas_latex(valor)
        if errores:
            raise ValueError("Error en fórmulas del guion: " + "; ".join(errores))
        return valor


class IngestUrlPayload(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    kind: KindDocumento = "recurso_web"
    collection: str = Field(default="recursos-web", min_length=1, max_length=80)
    title: str | None = Field(default=None, max_length=200)
    unidad_tematica: str | None = Field(default=None, max_length=32)

    @field_validator("url")
    @classmethod
    def _validar_url(cls, valor: str) -> str:
        v = valor.strip()
        if not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("La URL debe comenzar con http:// o https://")
        return v
