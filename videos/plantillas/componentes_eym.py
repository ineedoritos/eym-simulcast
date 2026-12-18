"""Componentes reutilizables de EYM para escenas de ManimCE.

Este módulo puede importarse incluso si ManimCE aún no está instalado (p. ej.
en pruebas unitarias o validación de sintaxis). Las funciones constructoras
importan ``manim`` de forma perezosa y lanzan un ``RuntimeError`` claro con la
instrucción de instalación si falta el paquete.
"""
from __future__ import annotations

from typing import Any

PALETA_EYM: dict[str, str] = {
    "fondo": "#0B1120",
    "texto": "#F1F5F9",
    "texto_suave": "#94A3B8",
    "acento": "#60A5FA",
    "carga_pos": "#EF4444",
    "carga_neg": "#38BDF8",
    "campo_e": "#FBBF24",
    "campo_b": "#34D399",
    "verificacion": "#10B981",
    "alerta": "#F59E0B",
    "borde": "#334155",
    "superficie": "#111827",
}


def manim_disponible() -> bool:
    """Indica si el paquete ``manim`` (ManimCE) está disponible en este entorno."""
    try:
        import manim  # noqa: F401
    except ImportError:
        return False
    return True


def _importar_manim() -> Any:
    try:
        import manim
    except ImportError as exc:
        raise RuntimeError(
            "ManimCE no está instalado en este entorno. "
            "Consulta docs/arquitectura/pipeline-video-manim.md para crear .venv-manim "
            "después de verificar el espacio libre en disco."
        ) from exc
    return manim


def crear_encabezado_etapa(numero: int, titulo: str, *, subtitulo: str = "") -> Any:
    """Crea un encabezado superior consistente para cada etapa pedagógica (1–6)."""
    m = _importar_manim()
    etiqueta = m.Text(
        f"ETAPA {numero} · {titulo.upper()}",
        font_size=22,
        color=PALETA_EYM["acento"],
        weight=m.BOLD,
    )
    linea = m.Line(
        m.LEFT * 6.2,
        m.RIGHT * 6.2,
        stroke_color=PALETA_EYM["borde"],
        stroke_width=2,
    )
    grupo = m.VGroup(etiqueta, linea).arrange(m.DOWN, buff=0.12, aligned_edge=m.LEFT)
    if subtitulo:
        sub = m.Text(subtitulo, font_size=18, color=PALETA_EYM["texto_suave"])
        grupo.add(sub)
        grupo.arrange(m.DOWN, buff=0.1, aligned_edge=m.LEFT)
    grupo.to_edge(m.UP, buff=0.35).to_edge(m.LEFT, buff=0.55)
    return grupo


def crear_carga_puntual(
    signo: str = "+",
    *,
    radio: float = 0.34,
    etiqueta: str | None = None,
) -> Any:
    """Dibuja una carga puntual positiva o negativa con color consistente."""
    m = _importar_manim()
    es_pos = signo.strip() != "-"
    color = PALETA_EYM["carga_pos"] if es_pos else PALETA_EYM["carga_neg"]
    circulo = m.Circle(
        radius=radio,
        fill_color=color,
        fill_opacity=0.88,
        stroke_color=PALETA_EYM["texto"],
        stroke_width=2,
    )
    simbolo = m.Text(
        "+" if es_pos else "−",
        font_size=int(radio * 95),
        color=PALETA_EYM["texto"],
        weight=m.BOLD,
    )
    carga = m.VGroup(circulo, simbolo)
    if etiqueta:
        lbl = m.MathTex(etiqueta, font_size=28, color=PALETA_EYM["texto"])
        lbl.next_to(circulo, m.DOWN, buff=0.15)
        carga.add(lbl)
    return carga


def crear_flecha_campo(
    inicio: Any,
    fin: Any,
    *,
    tipo: str = "E",
    etiqueta: str | None = None,
) -> Any:
    """Dibuja un vector de campo eléctrico (``E``) o magnético (``B``)."""
    m = _importar_manim()
    color = PALETA_EYM["campo_e"] if tipo.upper() == "E" else PALETA_EYM["campo_b"]
    flecha = m.Arrow(
        start=inicio,
        end=fin,
        buff=0.05,
        color=color,
        stroke_width=4,
        max_tip_length_to_length_ratio=0.18,
    )
    if etiqueta:
        lbl = m.MathTex(etiqueta, font_size=28, color=color)
        lbl.next_to(flecha.get_end(), m.UR, buff=0.1)
        return m.VGroup(flecha, lbl)
    return flecha


def crear_ejes_eym(
    *,
    x_range: tuple[float, float, float] = (-3, 3, 1),
    y_range: tuple[float, float, float] = (-2, 2, 1),
    x_length: float = 6.0,
    y_length: float = 4.0,
) -> Any:
    """Crea un par de ejes cartesianos limpios con el estilo EYM."""
    m = _importar_manim()
    ejes = m.Axes(
        x_range=list(x_range),
        y_range=list(y_range),
        x_length=x_length,
        y_length=y_length,
        axis_config={"color": PALETA_EYM["texto_suave"], "stroke_width": 2},
        tips=True,
    )
    return ejes


def crear_bloque_paso(titulo: str, latex: str, *, nota: str = "") -> Any:
    """Agrupa un título corto, una ecuación LaTeX y una nota breve."""
    m = _importar_manim()
    cab = m.Text(titulo, font_size=24, color=PALETA_EYM["acento"], weight=m.BOLD)
    eq = m.MathTex(latex, font_size=36, color=PALETA_EYM["texto"])
    partes = [cab, eq]
    if nota:
        partes.append(m.Text(nota, font_size=20, color=PALETA_EYM["texto_suave"]))
    return m.VGroup(*partes).arrange(m.DOWN, buff=0.22)


def crear_tarjeta_verificacion(items: list[str], *, titulo: str = "Verificación") -> Any:
    """Crea una tarjeta de sanity checks (dimensiones, límites, orden de magnitud)."""
    m = _importar_manim()
    cab = m.Text(
        titulo,
        font_size=24,
        color=PALETA_EYM["verificacion"],
        weight=m.BOLD,
    )
    filas = [
        m.Text(f"• {txt}", font_size=20, color=PALETA_EYM["texto"])
        for txt in items
    ]
    contenido = m.VGroup(cab, *filas).arrange(m.DOWN, buff=0.18, aligned_edge=m.LEFT)
    marco = m.RoundedRectangle(
        corner_radius=0.18,
        width=contenido.width + 0.7,
        height=contenido.height + 0.55,
        stroke_color=PALETA_EYM["verificacion"],
        stroke_width=2,
        fill_color=PALETA_EYM["superficie"],
        fill_opacity=0.92,
    )
    contenido.move_to(marco.get_center())
    return m.VGroup(marco, contenido)
