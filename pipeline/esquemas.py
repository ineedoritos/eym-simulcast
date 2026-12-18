"""Modelos Pydantic v2 y validadores del esquema de contenido EYM.

Fuente de verdad: ``docs/corpus/esquema-contenido.md`` (§1–§7).
Usado por ``20_segmentar.py``, ``30_ejercicios.py``, ``40_indexar.py``,
``50_calidad.py`` y el backend FastAPI.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

KindDocumento = Literal[
    "libro",
    "presentacion",
    "clase",
    "guia_lab",
    "rubrica",
    "discusion",
    "repaso",
    "evaluacion",
    "imagen",
    "recurso_web",
    "leccion",
]

ClaseDocumento = Literal[
    "digital_texto",
    "diapositiva_visual",
    "escaneado",
    "mixto",
    "imagen",
    "revisar",
    "web",
    "manual",
]

EstadoDocumento = Literal[
    "pendiente",
    "extrayendo",
    "extraido",
    "segmentado",
    "indexado",
    "ok",
    "revisar",
    "error",
]

KindFigura = Literal["raster", "vector", "pagina_completa"]
EstadoSolucion = Literal["completa", "parcial", "sin_solucion"]
EstadoVideo = Literal["pendiente", "guion", "generado", "revisado"]
OrigenVideo = Literal["docente", "ia_asistida", "curado"]
MetodoEjercicio = Literal["regex", "llm", "manual"]
DificultadEjercicio = Literal["basica", "intermedia", "avanzada"]

ETAPAS_GUION_VIDEO: tuple[tuple[str, str], ...] = (
    ("1", "Lectura estratégica e intuición física"),
    ("2", "Modelo físico y leyes aplicables"),
    ("3", "Derivación paso a paso"),
    ("4", "Cálculo numérico y unidades"),
    ("5", "Verificación de nivel universitario"),
    ("6", "Errores comunes y extensión"),
)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TEMA_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HASH_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")

_BEGIN_RE = re.compile(r"\\begin\{([a-zA-Z0-9*_-]+)\}")
_END_RE = re.compile(r"\\end\{([a-zA-Z0-9*_-]+)\}")
_LEFT_RE = re.compile(r"\\left(?![a-zA-Z])")
_RIGHT_RE = re.compile(r"\\right(?![a-zA-Z])")
_PROHIBIDO_INLINE_RE = re.compile(r"\\\(|\\\)")
_PROHIBIDO_BLOCK_RE = re.compile(r"\\\[|\\\]")
_CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def validar_formulas_latex(texto: str) -> list[str]:
    """Valida convenciones LaTeX/KaTeX de ``esquema-contenido.md`` §6–§7.

    Devuelve una lista de advertencias/errores (vacía si todo está balanceado).
    """
    if not texto:
        return []

    sin_codigo = _CODE_FENCE_RE.sub("", texto)
    sin_codigo = _INLINE_CODE_RE.sub("", sin_codigo)
    errores: list[str] = []

    if _PROHIBIDO_INLINE_RE.search(sin_codigo):
        errores.append("Usa delimitadores prohibidos \\(...\\); usa $...$")
    if _PROHIBIDO_BLOCK_RE.search(sin_codigo):
        errores.append("Usa delimitadores prohibidos \\[...\\]; usa $$...$$")

    # Contar $$ y $ sin escapar (ignorando \$)
    i = 0
    n = len(sin_codigo)
    bloques = 0
    en_linea = 0
    en_bloque = False
    while i < n:
        ch = sin_codigo[i]
        if ch == "\\" and i + 1 < n and sin_codigo[i + 1] == "$":
            i += 2
            continue
        if ch == "$":
            if i + 1 < n and sin_codigo[i + 1] == "$":
                bloques += 1
                en_bloque = not en_bloque
                i += 2
                continue
            if not en_bloque:
                en_linea += 1
        i += 1

    if bloques % 2 != 0:
        errores.append(f"Delimitadores de bloque $$ impares ({bloques})")
    if en_linea % 2 != 0:
        errores.append(f"Delimitadores en línea $ impares ({en_linea})")

    n_left = len(_LEFT_RE.findall(sin_codigo))
    n_right = len(_RIGHT_RE.findall(sin_codigo))
    if n_left != n_right:
        errores.append(f"\\left ({n_left}) y \\right ({n_right}) desbalanceados")

    pila: list[str] = []
    tokens = sorted(
        [(m.start(), "begin", m.group(1)) for m in _BEGIN_RE.finditer(sin_codigo)]
        + [(m.start(), "end", m.group(1)) for m in _END_RE.finditer(sin_codigo)],
        key=lambda t: t[0],
    )
    for _, tipo, env in tokens:
        if tipo == "begin":
            pila.append(env)
        else:
            if not pila:
                errores.append(f"\\end{{{env}}} sin \\begin correspondiente")
            elif pila[-1] != env:
                errores.append(
                    f"Entorno LaTeX desbalanceado: esperaba \\end{{{pila[-1]}}}, llegó \\end{{{env}}}"
                )
                pila.pop()
            else:
                pila.pop()
    for abierto in pila:
        errores.append(f"\\begin{{{abierto}}} sin \\end correspondiente")

    return errores


class EntradaToc(BaseModel):
    model_config = ConfigDict(extra="allow")

    level: int = Field(ge=1)
    title: str = Field(min_length=1)
    page: int = Field(ge=1)


class DocumentoCatalogo(BaseModel):
    model_config = ConfigDict(extra="allow")

    slug: str
    collection: str = "general"
    kind: KindDocumento
    title: str = Field(min_length=1)
    source_path: str = ""
    raw_path: str = ""
    sha256: str = ""
    pages: int = Field(default=0, ge=0)
    clase: ClaseDocumento = "digital_texto"
    nivel: int | str = 0
    toc: list[EntradaToc | dict[str, Any]] = Field(default_factory=list)
    duplicates: list[Any] = Field(default_factory=list)
    estado: EstadoDocumento = "pendiente"
    source_url: str | None = None

    @field_validator("slug")
    @classmethod
    def _validar_slug(cls, valor: str) -> str:
        if not SLUG_RE.match(valor):
            raise ValueError(f"Slug inválido (debe ser kebab-case ASCII): {valor!r}")
        return valor


class Figura(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    doc: str = Field(min_length=1)
    page: int = Field(ge=0)
    file: str = Field(min_length=1)
    url: str = ""
    kind: KindFigura = "raster"
    caption: str = ""
    caption_inferido: bool = True
    bbox: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0])
    width: int = Field(default=0, ge=0)
    height: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _completar_url(self) -> Figura:
        if not self.url:
            ruta = self.file.lstrip("/")
            self.url = f"/media/{self.doc}/{ruta}"
        return self


class Unidad(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    doc: str = Field(min_length=1)
    kind: KindDocumento
    order: int = Field(ge=1)
    title: str = Field(min_length=1)
    breadcrumb: list[str] = Field(min_length=1)
    pages: list[int] = Field(min_length=2, max_length=2)
    markdown_file: str = Field(min_length=1)
    figures: list[str] = Field(default_factory=list)
    temas: list[str] = Field(default_factory=list)
    hash: str = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        if "::" not in valor:
            raise ValueError(f"ID de unidad debe seguir '<doc>::<ruta>': {valor!r}")
        return valor

    @field_validator("pages")
    @classmethod
    def _validar_pages(cls, valor: list[int]) -> list[int]:
        ini, fin = valor
        if ini < 0 or fin < ini:
            raise ValueError(f"Rango de páginas inválido: {valor!r}")
        return valor

    @field_validator("temas")
    @classmethod
    def _validar_temas(cls, valor: list[str]) -> list[str]:
        limpios: list[str] = []
        for tema in valor:
            t = tema.strip().lower()
            if not t:
                continue
            if not TEMA_RE.match(t):
                raise ValueError(f"Tema debe ser kebab-case ASCII: {tema!r}")
            if t not in limpios:
                limpios.append(t)
        return limpios


class ManifiestoUnidades(BaseModel):
    model_config = ConfigDict(extra="allow")

    doc: str = Field(min_length=1)
    kind: KindDocumento
    title: str = Field(min_length=1)
    total_pages: int = Field(ge=0)
    ignored_pages: list[int] = Field(default_factory=list)
    units: list[Unidad] = Field(default_factory=list)
    generated_at: str = ""


class PasoSolucion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    n: int = Field(ge=1)
    titulo: str = Field(min_length=1)
    latex: str = ""
    explicacion: str = Field(min_length=1)


class Solucion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: EstadoSolucion
    respuesta_final_latex: str | None = None
    pasos: list[PasoSolucion] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_consistencia(self) -> Solucion:
        if self.estado in ("completa", "parcial"):
            if not self.pasos:
                raise ValueError(
                    f"Una solución con estado '{self.estado}' debe tener al menos un paso"
                )
        elif self.estado == "sin_solucion":
            if self.pasos:
                raise ValueError(
                    "Una solución con estado 'sin_solucion' no puede contener pasos"
                )
            if self.respuesta_final_latex is not None:
                raise ValueError(
                    "Una solución con estado 'sin_solucion' debe tener respuesta_final_latex=null"
                )
        return self


class VideoExplicacion(BaseModel):
    """Metadatos, guion pedagógico y referencia de video de un ejercicio."""

    model_config = ConfigDict(extra="forbid")

    estado: EstadoVideo = "pendiente"
    titulo: str = Field(min_length=1)
    duracion_seg: int | None = Field(default=None, ge=1)
    guion_md: str = ""
    url_video: str | None = None
    ruta_local: str | None = None
    origen: OrigenVideo = "ia_asistida"

    @field_validator("url_video", "ruta_local")
    @classmethod
    def _normalizar_opcional(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        limpio = valor.strip()
        return limpio or None

    @model_validator(mode="after")
    def _validar_consistencia(self) -> VideoExplicacion:
        if self.estado == "guion" and not self.guion_md.strip():
            raise ValueError(
                "Una video_explicacion con estado 'guion' debe incluir guion_md no vacío"
            )
        if self.estado == "generado" and not (self.url_video or self.ruta_local):
            raise ValueError(
                "Una video_explicacion con estado 'generado' debe indicar url_video o ruta_local"
            )
        if self.estado == "revisado" and not (
            self.guion_md.strip() or self.url_video or self.ruta_local
        ):
            raise ValueError(
                "Una video_explicacion con estado 'revisado' debe incluir guion_md o video"
            )
        return self


def verificar_etapas_guion(guion_md: str) -> list[str]:
    """Devuelve las etapas pedagógicas (1–6) que faltan en ``guion_md``."""
    import unicodedata

    def _norm(txt: str) -> str:
        sin_tildes = "".join(
            c
            for c in unicodedata.normalize("NFD", txt.lower())
            if unicodedata.category(c) != "Mn"
        )
        return sin_tildes

    encabezados = [
        _norm(ln.lstrip("#").strip())
        for ln in guion_md.splitlines()
        if ln.lstrip().startswith("#")
    ]
    patrones: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("1", ("lectura", "intuicion", "estrategica")),
        ("2", ("modelo fisico", "leyes aplicables", "leyes")),
        ("3", ("derivacion", "paso a paso", "simbolica")),
        ("4", ("calculo numerico", "unidades", "sustitucion")),
        ("5", ("verificacion", "sanity", "dimensional")),
        ("6", ("errores comunes", "extension", "trampas")),
    )
    faltantes: list[str] = []
    for (num, nombre), (_, claves) in zip(ETAPAS_GUION_VIDEO, patrones):
        encontrada = any(
            re.match(rf"^{num}[\.\)\s:-]", h) or any(clave in h for clave in claves)
            for h in encabezados
        )
        if not encontrada:
            faltantes.append(f"{num}. {nombre}")
    return faltantes


class ProcedenciaEjercicio(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc: str = Field(min_length=1)
    page: int = Field(ge=0)
    bbox: list[float] | None = None


class Ejercicio(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    doc: str = Field(min_length=1)
    unit_id: str = Field(min_length=1)
    numero: str = Field(min_length=1)
    titulo: str = Field(min_length=1)
    enunciado_md: str = Field(min_length=1)
    figuras: list[str] = Field(default_factory=list)
    temas: list[str] = Field(default_factory=list)
    dificultad: DificultadEjercicio | None = None
    source: ProcedenciaEjercicio
    solucion: Solucion
    video_explicacion: VideoExplicacion | None = None
    metodo: MetodoEjercicio = "regex"
    hash: str = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        if "#ej-" not in valor:
            raise ValueError(
                f"ID de ejercicio debe seguir '<unit_id>#ej-NN': {valor!r}"
            )
        return valor

    @model_validator(mode="after")
    def _validar_unidad_y_doc(self) -> Ejercicio:
        if not self.id.startswith(f"{self.unit_id}#"):
            raise ValueError(
                f"El ID del ejercicio ({self.id!r}) debe comenzar con unit_id ({self.unit_id!r})"
            )
        if self.source.doc != self.doc:
            raise ValueError(
                f"source.doc ({self.source.doc!r}) debe coincidir con doc ({self.doc!r})"
            )
        return self


class ConjuntoEjercicios(BaseModel):
    model_config = ConfigDict(extra="allow")

    doc: str = Field(min_length=1)
    ejercicios: list[Ejercicio] = Field(default_factory=list)
    generated_at: str = ""
