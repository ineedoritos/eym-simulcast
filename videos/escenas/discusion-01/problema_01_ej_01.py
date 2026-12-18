"""Escena ManimCE piloto (v2, corregida tras auditoría visual): discusion-01::problema-01#ej-01.

Problema: moneda de cobre de 3.11 g con carga neta +1.15e-7 C.
Sigue las 6 etapas pedagógicas definidas en docs/diseno/explicaciones-video.md.
Todas las constantes y expresiones matemáticas usan ``MathTex`` (sin glifos
Unicode rotos), tarjetas con alto contraste, leyendas de variables y derivación
algebraica sin saltos.

Si existe ``data/videos/_tts/discusion-01/problema_01_ej_01/manifest.json``,
añade y sincroniza automáticamente la narración de voz por etapa.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from videos.plantillas.componentes_eym import (
    PALETA_EYM,
    crear_carga_puntual,
    crear_encabezado_etapa,
)

EJERCICIO_ID = "discusion-01::problema-01#ej-01"
DURACION_OBJETIVO_SEG = 270
TTS_DIR = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "videos"
    / "_tts"
    / "discusion-01"
    / "problema_01_ej_01"
)

try:
    from manim import (
        DOWN,
        LEFT,
        RIGHT,
        UP,
        Arrow,
        Circle,
        FadeIn,
        FadeOut,
        Line,
        MathTex,
        RoundedRectangle,
        Scene,
        SurroundingRectangle,
        Text,
        VGroup,
        Write,
    )
except ImportError:  # Permite importar y validar sintaxis sin ManimCE instalado
    Scene = object  # type: ignore[misc,assignment]


def _cargar_manifest_tts() -> dict[int, dict[str, Any]]:
    manifest_path = TTS_DIR / "manifest.json"
    if not manifest_path.is_file():
        return {}
    datos = json.loads(manifest_path.read_text(encoding="utf-8"))
    mapa: dict[int, dict[str, Any]] = {}
    for item in datos.get("etapas", []):
        num = int(item["etapa"])
        archivo = TTS_DIR / str(item["archivo"])
        if archivo.is_file():
            mapa[num] = {
                "path": str(archivo),
                "duracion": float(item.get("duracion_seg") or 0.0),
            }
    return mapa


def _tarjeta(
    titulo: str,
    contenido: Any,
    *,
    color_borde: str,
    ancho: float = 5.8,
    alto: float | None = None,
    buff_y: float = 0.25,
    font_size_titulo: int = 21,
) -> Any:
    cab = Text(titulo, font_size=font_size_titulo, color=color_borde, weight="BOLD")
    interno = VGroup(cab, contenido).arrange(DOWN, buff=0.18, aligned_edge=LEFT)
    h = alto if alto is not None else (interno.height + buff_y * 2)
    marco = RoundedRectangle(
        corner_radius=0.15,
        width=max(ancho, interno.width + 0.55),
        height=h,
        stroke_color=color_borde,
        stroke_width=2,
        fill_color=PALETA_EYM["superficie"],
        fill_opacity=0.95,
    )
    interno.move_to(marco.get_center())
    if interno.width < marco.width - 0.5:
        interno.align_to(marco, LEFT).shift(RIGHT * 0.28)
    return VGroup(marco, interno)


def _tachar(mobject: Any, color: str = "#FF6B6B") -> Any:
    p1 = mobject.get_corner(DOWN + LEFT) + LEFT * 0.03 + DOWN * 0.02
    p2 = mobject.get_corner(UP + RIGHT) + RIGHT * 0.03 + UP * 0.02
    return Line(p1, p2, stroke_color=color, stroke_width=2.5)


class ClaseCuantizacionCarga(Scene):
    """Clase magistral de 6 etapas sobre cuantización de la carga eléctrica."""

    def _iniciar_audio(self, tts_map: dict[int, dict[str, Any]], etapa: int) -> float:
        info = tts_map.get(etapa)
        if not info:
            return 0.0
        self.add_sound(info["path"])
        return float(info["duracion"])

    def _esperar_resto(
        self, duracion_audio: float, tiempo_animado: float, *, minimo: float = 1.5
    ) -> None:
        if duracion_audio > 0:
            self.wait(max(0.6, duracion_audio - tiempo_animado + 0.5))
        else:
            self.wait(minimo)

    def _encabezado(self, numero: int, titulo: str, subtitulo: str = "") -> Any:
        return crear_encabezado_etapa(numero, titulo, subtitulo=subtitulo).shift(DOWN * 0.05)

    def construct(self) -> None:
        self.camera.background_color = PALETA_EYM["fondo"]
        tts_map = _cargar_manifest_tts()

        # =====================================================================
        # ETAPA 1: Lectura estratégica e intuición física
        # =====================================================================
        dur1 = self._iniciar_audio(tts_map, 1)
        h1 = self._encabezado(
            1,
            "Lectura estratégica e intuición física",
            "Moneda neutra de cobre (Cu) a la que se le retiran electrones",
        )

        # Diagrama de la moneda con cargas +/- equilibradas y electrones saliendo
        disco = Circle(
            radius=1.15,
            fill_color="#92400E",
            fill_opacity=0.82,
            stroke_color="#FCD34D",
            stroke_width=3,
        )
        lbl_cu = Text("Cu", font_size=34, color="#FEF3C7", weight="BOLD").move_to(
            disco.get_top() + DOWN * 0.42
        )
        cargas_antes = VGroup(
            MathTex(r"+", color="#FF8787", font_size=28),
            MathTex(r"-", color="#7DD3FC", font_size=30),
            MathTex(r"+", color="#FF8787", font_size=28),
            MathTex(r"-", color="#7DD3FC", font_size=30),
            MathTex(r"+", color="#FF8787", font_size=28),
            MathTex(r"-", color="#7DD3FC", font_size=30),
        ).arrange_in_grid(rows=2, cols=3, buff=0.22).move_to(disco.get_center() + DOWN * 0.22)
        lbl_neutra = Text(
            "Antes: neutra (#p⁺ = #e⁻)",
            font_size=18,
            color=PALETA_EYM["texto_suave"],
        ).next_to(disco, DOWN, buff=0.2)
        e1 = crear_carga_puntual("-", radio=0.2, etiqueta="e^-").move_to(
            disco.get_right() + RIGHT * 1.15 + UP * 0.45
        )
        e2 = crear_carga_puntual("-", radio=0.2).move_to(
            disco.get_right() + RIGHT * 1.55 + DOWN * 0.28
        )
        fl1 = Arrow(
            disco.get_right() + UP * 0.2,
            e1.get_left() + LEFT * 0.05,
            color=PALETA_EYM["campo_e"],
            buff=0.05,
            stroke_width=4,
        )
        fl2 = Arrow(
            disco.get_right() + DOWN * 0.15,
            e2.get_left() + LEFT * 0.05,
            color=PALETA_EYM["campo_e"],
            buff=0.05,
            stroke_width=4,
        )
        lbl_sale = Text(
            "Se retiran e⁻\n→ queda Q > 0",
            font_size=18,
            color=PALETA_EYM["carga_pos"],
            line_spacing=1.15,
        ).next_to(e2, DOWN, buff=0.28)
        diagrama = VGroup(disco, lbl_cu, cargas_antes, lbl_neutra, fl1, fl2, e1, e2, lbl_sale)
        diagrama.move_to(LEFT * 3.4 + DOWN * 0.45)

        # Tarjeta Datos
        filas_datos = VGroup(
            VGroup(
                MathTex(r"m = 3.11\ \mathrm{g}", font_size=26, color=PALETA_EYM["texto"]),
                Text("(masa de la moneda)", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
            VGroup(
                MathTex(r"Q = +1.15\times 10^{-7}\ \mathrm{C}", font_size=26, color=PALETA_EYM["carga_pos"]),
                Text("(carga neta final)", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
            VGroup(
                MathTex(r"Z = 29", font_size=26, color=PALETA_EYM["acento"]),
                Text("(electrones / átomo Cu)", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
            VGroup(
                MathTex(r"M = 63.5\ \mathrm{g/mol}", font_size=26, color=PALETA_EYM["campo_e"]),
                Text("(masa molar del Cu)", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
        ).arrange(DOWN, buff=0.16, aligned_edge=LEFT)
        t_datos = _tarjeta("DATOS", filas_datos, color_borde=PALETA_EYM["acento"], ancho=6.1)

        # Tarjeta Incógnitas
        filas_inc = VGroup(
            VGroup(
                MathTex(r"(a)\ N_{\mathrm{ret}} = \;?", font_size=26, color=PALETA_EYM["campo_e"]),
                Text("electrones retirados", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
            VGroup(
                MathTex(r"(b)\ f = \frac{N_{\mathrm{ret}}}{N_{e,\mathrm{total}}} = \;?", font_size=25, color=PALETA_EYM["verificacion"]),
                Text("fracción del total", font_size=17, color=PALETA_EYM["texto_suave"]),
            ).arrange(RIGHT, buff=0.2),
        ).arrange(DOWN, buff=0.18, aligned_edge=LEFT)
        t_inc = _tarjeta("INCÓGNITAS", filas_inc, color_borde=PALETA_EYM["verificacion"], ancho=6.1)

        nota_int = _tarjeta(
            "INTUICIÓN CLAVE",
            Text(
                "Cientos de miles de millones de e⁻, fracción minúscula del metal.",
                font_size=16,
                color=PALETA_EYM["texto"],
            ),
            color_borde=PALETA_EYM["campo_e"],
            ancho=6.1,
            buff_y=0.16,
            font_size_titulo=17,
        )
        t_datos[0].stretch_to_fit_width(6.6)
        t_inc[0].stretch_to_fit_width(6.6)
        nota_int[0].stretch_to_fit_width(6.6)
        for tar in (t_datos, t_inc, nota_int):
            tar[1].align_to(tar[0], LEFT).shift(RIGHT * 0.28)
        col_der = VGroup(t_datos, t_inc, nota_int).arrange(DOWN, buff=0.22, aligned_edge=LEFT).move_to(RIGHT * 3.05 + DOWN * 0.65)

        self.play(FadeIn(h1), FadeIn(disco), FadeIn(lbl_cu), FadeIn(cargas_antes), FadeIn(lbl_neutra), run_time=2.5)
        self.play(FadeIn(fl1), FadeIn(fl2), FadeIn(e1), FadeIn(e2), FadeIn(lbl_sale), run_time=2.0)
        self.play(FadeIn(t_datos), run_time=1.8)
        self.play(FadeIn(t_inc), FadeIn(nota_int), run_time=1.8)
        self._esperar_resto(dur1, 8.1)
        self.play(FadeOut(VGroup(h1, diagrama, col_der)), run_time=0.8)

        # =====================================================================
        # ETAPA 2: Modelo físico y leyes aplicables (todo MathTex, sin ■)
        # =====================================================================
        dur2 = self._iniciar_audio(tts_map, 2)
        h2 = self._encabezado(2, "Modelo físico y leyes aplicables")

        c1_body = VGroup(
            MathTex(r"Q = N_{\mathrm{ret}}\,e", font_size=36, color=PALETA_EYM["campo_e"]),
            MathTex(r"e = 1.602 \times 10^{-19}\ \mathrm{C}", font_size=26, color=PALETA_EYM["texto"]),
            Text("Q: carga neta  ·  N_ret: electrones retirados", font_size=16, color=PALETA_EYM["texto_suave"]),
            Text("e: carga elemental (valor fijo)", font_size=16, color=PALETA_EYM["texto_suave"]),
        ).arrange(DOWN, buff=0.14, aligned_edge=LEFT)
        t_cuant = _tarjeta("1. CUANTIZACIÓN DE LA CARGA", c1_body, color_borde=PALETA_EYM["campo_e"], ancho=5.8, alto=2.55)

        c2_body = VGroup(
            MathTex(r"N_{e,\mathrm{total}} = Z\left(\frac{m}{M}\right)N_A", font_size=34, color=PALETA_EYM["acento"]),
            MathTex(r"N_A = 6.022 \times 10^{23}\ \mathrm{mol^{-1}}", font_size=26, color=PALETA_EYM["texto"]),
            Text("m/M = moles (n)  ·  Z: e⁻ por átomo", font_size=16, color=PALETA_EYM["texto_suave"]),
            Text("N_A: constante de Avogadro (átomos/mol)", font_size=16, color=PALETA_EYM["texto_suave"]),
        ).arrange(DOWN, buff=0.14, aligned_edge=LEFT)
        t_esteq = _tarjeta("2. ESTEQUIOMETRÍA ATÓMICA", c2_body, color_borde=PALETA_EYM["acento"], ancho=5.9, alto=2.55)

        tarjetas_e2 = VGroup(t_cuant, t_esteq).arrange(RIGHT, buff=0.45).move_to(UP * 0.45)

        # Diagrama de flujo del conteo
        pasos_flujo = [
            ("Masa", r"m", PALETA_EYM["texto"]),
            ("Moles", r"n = m/M", PALETA_EYM["campo_e"]),
            ("Átomos", r"n\,N_A", PALETA_EYM["acento"]),
            ("Electrones", r"Z\,n\,N_A", PALETA_EYM["verificacion"]),
        ]
        nodos = VGroup()
        for idx, (tit, expr, col) in enumerate(pasos_flujo):
            lbl = Text(tit, font_size=17, color=col, weight="BOLD")
            ex = MathTex(expr, font_size=26, color=PALETA_EYM["texto"])
            box_txt = VGroup(lbl, ex).arrange(DOWN, buff=0.08)
            rect = RoundedRectangle(
                corner_radius=0.12,
                width=2.3,
                height=1.0,
                stroke_color=col,
                stroke_width=2,
                fill_color=PALETA_EYM["superficie"],
                fill_opacity=0.95,
            )
            box_txt.move_to(rect.get_center())
            nodos.add(VGroup(rect, box_txt))
            if idx < len(pasos_flujo) - 1:
                nodos.add(Arrow(LEFT * 0.28, RIGHT * 0.28, buff=0.0, color=PALETA_EYM["texto_suave"], stroke_width=3))
        cadena = nodos.arrange(RIGHT, buff=0.18).move_to(DOWN * 1.65)

        descartado = RoundedRectangle(
            corner_radius=0.12,
            width=11.6,
            height=0.68,
            stroke_color=PALETA_EYM["carga_pos"],
            stroke_width=1.8,
            fill_color="#2A1215",
            fill_opacity=0.9,
        ).move_to(DOWN * 2.95)
        txt_desc = Text(
            "Descartamos: Ley de Coulomb y Ley de Gauss — no hay fuerzas ni campos eléctricos.",
            font_size=19,
            color="#FCA5A5",
            weight="BOLD",
        ).move_to(descartado.get_center())
        banda_desc = VGroup(descartado, txt_desc)

        self.play(FadeIn(h2), FadeIn(banda_desc), run_time=1.8)
        self.play(FadeIn(t_cuant), run_time=2.2)
        self.wait(1.0 if dur2 > 0 else 0.3)
        self.play(FadeIn(t_esteq), run_time=2.2)
        self.play(FadeIn(cadena), run_time=2.0)
        self._esperar_resto(dur2, 9.2 if dur2 > 0 else 8.5)
        self.play(FadeOut(VGroup(h2, tarjetas_e2, cadena, banda_desc)), run_time=0.8)

        # =====================================================================
        # ETAPA 3: Derivación simbólica paso a paso (sin saltos algebraicos)
        # =====================================================================
        dur3 = self._iniciar_audio(tts_map, 3)
        h3 = self._encabezado(
            3,
            "Derivación paso a paso (en símbolos primero)",
            "Sustituir letras antes de números evita redondeos intermedios",
        )

        # Bloque (a)
        a_eq = VGroup(
            MathTex(r"Q", r"=", r"N_{\mathrm{ret}}", r"\,e", font_size=34),
            MathTex(r"\Longrightarrow", font_size=32, color=PALETA_EYM["texto_suave"]),
            MathTex(r"N_{\mathrm{ret}}", r"=", r"\frac{Q}{e}", font_size=36),
        ).arrange(RIGHT, buff=0.35)
        a_eq[0][0].set_color(PALETA_EYM["carga_pos"])
        a_eq[0][2].set_color(PALETA_EYM["campo_e"])
        a_eq[2][0].set_color(PALETA_EYM["campo_e"])
        a_eq[2][2].set_color(PALETA_EYM["texto"])
        box_a = SurroundingRectangle(a_eq[2], color=PALETA_EYM["campo_e"], buff=0.14, corner_radius=0.1)
        t_a = _tarjeta(
            "(a) DESPEJE DE ELECTRONES RETIRADOS",
            VGroup(a_eq, box_a),
            color_borde=PALETA_EYM["campo_e"],
            ancho=11.6,
            buff_y=0.22,
        )

        # Bloque (b) con paso intermedio explícito
        b_paso1 = MathTex(
            r"N_{e,\mathrm{total}} = Z \left(\frac{m}{M}\right) N_A",
            font_size=32,
            color=PALETA_EYM["acento"],
        )
        b_paso2 = MathTex(
            r"f = \frac{N_{\mathrm{ret}}}{N_{e,\mathrm{total}}} = \frac{Q / e}{Z\,(m / M)\,N_A}",
            font_size=34,
            color=PALETA_EYM["texto"],
        )
        b_paso3 = MathTex(
            r"f = \frac{Q\,M}{e\,Z\,m\,N_A}",
            font_size=40,
            color=PALETA_EYM["verificacion"],
        )
        box_b = SurroundingRectangle(b_paso3, color=PALETA_EYM["verificacion"], buff=0.14, corner_radius=0.1)
        nota_sube = Text(
            "← M pasa del denominador del denominador al numerador",
            font_size=17,
            color=PALETA_EYM["texto_suave"],
        )
        fila_b_final = VGroup(VGroup(b_paso3, box_b), nota_sube).arrange(RIGHT, buff=0.35)
        b_grupo = VGroup(b_paso1, b_paso2, fila_b_final).arrange(DOWN, buff=0.2, aligned_edge=LEFT)
        t_b = _tarjeta(
            "(b) FRACCIÓN DE ELECTRONES (PASO INTERMEDIO EXPLÍCITO)",
            b_grupo,
            color_borde=PALETA_EYM["verificacion"],
            ancho=11.6,
            buff_y=0.18,
        )

        nota_simb = Text(
            "Ventaja: una sola fórmula final sin pérdida de cifras significativas.",
            font_size=18,
            color=PALETA_EYM["acento"],
            weight="BOLD",
        )
        layout_e3 = VGroup(t_a, t_b, nota_simb).arrange(DOWN, buff=0.2).move_to(DOWN * 0.52).scale(0.9)

        self.play(FadeIn(h3), FadeIn(t_a[0]), FadeIn(t_a[1][0]), Write(a_eq[0]), run_time=2.2)
        self.play(Write(a_eq[1]), Write(a_eq[2]), FadeIn(box_a), run_time=2.0)
        self.play(FadeIn(t_b[0]), FadeIn(t_b[1][0]), Write(b_paso1), run_time=2.2)
        self.play(Write(b_paso2), run_time=2.4)
        self.play(Write(b_paso3), FadeIn(box_b), FadeIn(nota_sube), FadeIn(nota_simb), run_time=2.5)
        self._esperar_resto(dur3, 11.3)
        self.play(FadeOut(VGroup(h3, layout_e3)), run_time=0.8)

        # =====================================================================
        # ETAPA 4: Cálculo numérico, cancelación de unidades y redondeo claro
        # =====================================================================
        dur4 = self._iniciar_audio(tts_map, 4)
        h4 = self._encabezado(
            4,
            "Cálculo numérico y cancelación de unidades",
            "Se usan valores sin redondear para conservar 3 cifras significativas",
        )

        # Literal (a)
        eq4_a = MathTex(
            r"N_{\mathrm{ret}} = \frac{1.15 \times 10^{-7}\ \mathrm{C}}{1.602 \times 10^{-19}\ \mathrm{C}} = 7.18 \times 10^{11}\ \text{electrones}",
            font_size=30,
            color=PALETA_EYM["texto"],
        )
        # Literal (b) - total electrones
        eq4_ntot = MathTex(
            r"N_{e,\mathrm{total}} = 29\left(\frac{3.11\ \mathrm{g}}{63.5\ \mathrm{g/mol}}\right)\left(6.022\times 10^{23}\ \mathrm{mol^{-1}}\right) = 8.55\times 10^{23}\ \text{electrones}",
            font_size=26,
            color=PALETA_EYM["texto"],
        )
        nota_unidades = Text(
            "Cancelación de unidades:  C / C = 1   ·   g / g = 1   ·   mol · mol⁻¹ = 1",
            font_size=18,
            color=PALETA_EYM["campo_e"],
            weight="BOLD",
        )
        eq4_f = MathTex(
            r"f = \frac{Q\,M}{e\,Z\,m\,N_A} = \frac{7.179 \times 10^{11}}{8.553 \times 10^{23}} = 8.39 \times 10^{-13}",
            font_size=32,
            color="#4ADE80",
        )
        nota_red_tex = VGroup(
            Text("Sin redondeo intermedio:", font_size=17, color=PALETA_EYM["texto_suave"]),
            MathTex(r"7.179 / 8.553 = 0.8394 \Rightarrow 8.39 \times 10^{-13}", font_size=22, color="#4ADE80"),
        ).arrange(RIGHT, buff=0.18)

        t4_a = _tarjeta("(a) ELECTRONES RETIRADOS (OFICIAL)", eq4_a, color_borde=PALETA_EYM["campo_e"], ancho=12.0, buff_y=0.2)
        t4_b = _tarjeta(
            "(b) ELECTRONES TOTALES Y FRACCIÓN (OFICIAL)",
            VGroup(eq4_ntot, nota_unidades, eq4_f, nota_red_tex).arrange(DOWN, buff=0.2, aligned_edge=LEFT),
            color_borde=PALETA_EYM["verificacion"],
            ancho=12.0,
            buff_y=0.22,
        )
        layout_e4 = VGroup(t4_a, t4_b).arrange(DOWN, buff=0.35).move_to(DOWN * 0.55)

        self.play(FadeIn(h4), FadeIn(t4_a), run_time=2.5)
        self.wait(1.5 if dur4 > 0 else 0.4)
        self.play(FadeIn(t4_b[0]), FadeIn(t4_b[1][0]), Write(eq4_ntot), FadeIn(nota_unidades), run_time=3.0)
        self.wait(1.5 if dur4 > 0 else 0.4)
        self.play(Write(eq4_f), FadeIn(nota_red_tex), run_time=2.8)
        self._esperar_resto(dur4, 11.3 if dur4 > 0 else 9.0, minimo=2.0)
        self.play(FadeOut(VGroup(h4, layout_e4)), run_time=0.8)

        # =====================================================================
        # ETAPA 5: Verificaciones físicas (cuadrícula 2×2 en español + MathTex)
        # =====================================================================
        dur5 = self._iniciar_audio(tts_map, 5)
        h5 = self._encabezado(
            5,
            "Verificaciones físicas de nivel universitario",
            "Cuatro filtros rápidos para confirmar que la respuesta tiene sentido",
        )

        v_dim = _tarjeta(
            "1. ANÁLISIS DIMENSIONAL",
            VGroup(
                MathTex(r"[N_{\mathrm{ret}}] = \frac{\mathrm{C}}{\mathrm{C}} = 1", font_size=26, color=PALETA_EYM["texto"]),
                MathTex(r"[f] = \frac{\mathrm{C\cdot (g/mol)}}{\mathrm{C\cdot g\cdot mol^{-1}}} = 1", font_size=24, color=PALETA_EYM["verificacion"]),
            ).arrange(DOWN, buff=0.14, aligned_edge=LEFT),
            color_borde=PALETA_EYM["acento"],
            ancho=5.8,
            alto=2.1,
        )
        v_lim = _tarjeta(
            "2. CASOS LÍMITE",
            VGroup(
                MathTex(r"Q \to 0 \;\Longrightarrow\; N_{\mathrm{ret}} \to 0,\ f \to 0", font_size=24, color=PALETA_EYM["texto"]),
                MathTex(r"m \to \infty \;\Longrightarrow\; f \to 0\ (\text{más materia})", font_size=24, color=PALETA_EYM["texto"]),
            ).arrange(DOWN, buff=0.16, aligned_edge=LEFT),
            color_borde=PALETA_EYM["campo_e"],
            ancho=5.8,
            alto=2.1,
        )
        v_ord = _tarjeta(
            "3. ORDEN DE MAGNITUD",
            VGroup(
                MathTex(r"7.18\times 10^{11} \approx 10^{12},\quad 8.55\times 10^{23} \approx 10^{24}", font_size=22, color=PALETA_EYM["texto"]),
                MathTex(r"f \approx \frac{10^{12}}{10^{24}} = 10^{-12}\ (\text{vs } 8.39\times 10^{-13})", font_size=23, color=PALETA_EYM["verificacion"]),
            ).arrange(DOWN, buff=0.14, aligned_edge=LEFT),
            color_borde=PALETA_EYM["verificacion"],
            ancho=5.8,
            alto=2.1,
        )
        v_sig = _tarjeta(
            "4. SIGNO FÍSICO",
            VGroup(
                Text("Retirar electrones (cargas −)", font_size=20, color=PALETA_EYM["texto"]),
                MathTex(r"\Longrightarrow\; Q > 0\ (\text{moneda positiva})", font_size=24, color=PALETA_EYM["carga_pos"]),
            ).arrange(DOWN, buff=0.16, aligned_edge=LEFT),
            color_borde=PALETA_EYM["carga_pos"],
            ancho=5.8,
            alto=2.1,
        )

        grid_e5 = VGroup(v_dim, v_lim, v_ord, v_sig).arrange_in_grid(rows=2, cols=2, buff=0.35).move_to(DOWN * 0.6)
        self.play(FadeIn(h5), FadeIn(v_dim), FadeIn(v_lim), run_time=2.5)
        self.play(FadeIn(v_ord), FadeIn(v_sig), run_time=2.5)
        self._esperar_resto(dur5, 5.0, minimo=2.0)
        self.play(FadeOut(VGroup(h5, grid_e5)), run_time=0.8)

        # =====================================================================
        # ETAPA 6: Errores comunes y extensión comparativa (Cu vs Al)
        # =====================================================================
        dur6 = self._iniciar_audio(tts_map, 6)
        h6 = self._encabezado(
            6,
            "Errores comunes de examen y extensión",
            "Qué revisar antes de entregar tu respuesta",
        )

        err_body = VGroup(
            VGroup(
                Text("1. Olvidar multiplicar por Z = 29", font_size=21, color=PALETA_EYM["alerta"], weight="BOLD"),
                Text("Dividir solo entre átomos subestima los e⁻ casi 30×.", font_size=18, color=PALETA_EYM["texto"]),
            ).arrange(DOWN, buff=0.06, aligned_edge=LEFT),
            VGroup(
                Text("2. Redondear moles prematuramente", font_size=21, color=PALETA_EYM["alerta"], weight="BOLD"),
                MathTex(r"n = 0.0490 \neq 0.05\ \mathrm{mol} \Rightarrow \text{altera la 3ra cifra sig.}", font_size=23, color=PALETA_EYM["texto"]),
            ).arrange(DOWN, buff=0.06, aligned_edge=LEFT),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)
        t_err = _tarjeta(
            "ERRORES TÍPICOS DE EXAMEN",
            err_body,
            color_borde=PALETA_EYM["alerta"],
            ancho=11.8,
            buff_y=0.25,
        )

        reto_body = VGroup(
            Text(
                "Si la moneda fuera de aluminio (misma masa m y carga Q), ¿cambia mucho f?",
                font_size=19,
                color=PALETA_EYM["texto"],
            ),
            MathTex(
                r"\mathrm{Cu:}\ Z = 29,\ M = 63.5\ \mathrm{g/mol}\ \;\longrightarrow\;\ \frac{Z}{M} = \;?\qquad\quad"
                r"\mathrm{Al:}\ Z = 13,\ M = 27.0\ \mathrm{g/mol}\ \;\longrightarrow\;\ \frac{Z}{M} = \;?",
                font_size=24,
                color=PALETA_EYM["acento"],
            ),
            Text(
                "Pista: observa qué tan parecidas son las razones Z / M en ambos metales.",
                font_size=18,
                color=PALETA_EYM["texto_suave"],
            ),
        ).arrange(DOWN, buff=0.2, aligned_edge=LEFT)
        t_reto = _tarjeta(
            "RETO RÁPIDO: ¿COBRE O ALUMINIO?",
            reto_body,
            color_borde=PALETA_EYM["acento"],
            ancho=11.8,
            buff_y=0.25,
        )

        layout_e6 = VGroup(t_err, t_reto).arrange(DOWN, buff=0.4).move_to(DOWN * 0.55)
        self.play(FadeIn(h6), FadeIn(t_err), run_time=2.5)
        self.play(FadeIn(t_reto), run_time=2.5)
        self._esperar_resto(dur6, 5.0, minimo=2.5)
        self.play(FadeOut(VGroup(h6, layout_e6)), run_time=0.8)
