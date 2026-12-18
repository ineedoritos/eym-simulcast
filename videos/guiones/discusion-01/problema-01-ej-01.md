# Clase de solución — Cuantización de la carga en una moneda de cobre

**Ejercicio:** `discusion-01::problema-01#ej-01`  
**Duración objetivo:** 4:30 (270 s)

## 1. Lectura estratégica e intuición física

Una moneda de cobre de masa $m = 3.11\ \mathrm{g}$ es inicialmente neutra: contiene igual número de protones y electrones. Al retirar una pequeña fracción de electrones, el material queda con carga neta positiva $Q = +1.15 \times 10^{-7}\ \mathrm{C}$.

- **Qué se pide:** (a) el número de electrones retirados $N_{\mathrm{ret}}$, y (b) la fracción $f = N_{\mathrm{ret}} / N_{e,\mathrm{total}}$ respecto a todos los electrones de la moneda.
- **Datos relevantes:** $m = 3.11\ \mathrm{g}$, $Q = +1.15 \times 10^{-7}\ \mathrm{C}$, número atómico del cobre $Z = 29$ y masa molar $M = 63.5\ \mathrm{g/mol}$.
- **Intuición clave:** incluso una carga macroscópica de decenas de nanocoulombs involucra cientos de miles de millones de electrones, pero sigue siendo una fracción minúscula del mar de electrones del metal.

## 2. Modelo físico y leyes aplicables

Se aplican dos principios fundamentales:

1. **Cuantización de la carga eléctrica:** la carga neta siempre es un múltiplo entero de la carga elemental $e = 1.602 \times 10^{-19}\ \mathrm{C}$:
   $$Q = N_{\mathrm{ret}}\,e$$
2. **Estequiometría atómica:** el número de átomos en una muestra pura se obtiene a partir del número de moles y la constante de Avogadro $N_A = 6.022 \times 10^{23}\ \mathrm{mol^{-1}}$:
   $$N_{\mathrm{at}} = \frac{m}{M} N_A, \qquad N_{e,\mathrm{total}} = Z\,N_{\mathrm{at}}$$

No se requiere ley de Coulomb ni ley de Gauss porque no hay fuerzas ni campos involucrados; es un problema puro de contabilidad de carga y materia.

## 3. Derivación paso a paso (simbólica primero)

Para el literal (a), despejamos directamente el número de electrones retirados:

$$N_{\mathrm{ret}} = \frac{Q}{e}$$

Para el literal (b), combinamos el número de electrones retirados con el número total de electrones en los átomos neutros de cobre:

$$N_{e,\mathrm{total}} = Z \left(\frac{m}{M}\right) N_A$$

Por lo tanto, la fracción buscada en forma simbólica es:

$$f = \frac{N_{\mathrm{ret}}}{N_{e,\mathrm{total}}} = \frac{Q\,M}{e\,Z\,m\,N_A}$$

Observe la limpieza de resolver en símbolos: evita errores de redondeo intermedio y deja explícito cómo depende $f$ de cada variable.

## 4. Cálculo numérico y unidades

Sustituyendo los valores en unidades consistentes (los gramos de $m$ y $M$ se cancelan directamente):

**Literal (a):**

$$N_{\mathrm{ret}} = \frac{1.15 \times 10^{-7}\ \mathrm{C}}{1.602 \times 10^{-19}\ \mathrm{C}} = 7.18 \times 10^{11}\ \text{electrones}$$

**Literal (b):**

$$n = \frac{3.11\ \mathrm{g}}{63.5\ \mathrm{g/mol}} = 4.90 \times 10^{-2}\ \mathrm{mol}$$

$$N_{e,\mathrm{total}} = 29 \times (4.90 \times 10^{-2}\ \mathrm{mol}) \times (6.022 \times 10^{23}\ \mathrm{mol^{-1}}) = 8.55 \times 10^{23}\ \text{electrones}$$

$$f = \frac{7.18 \times 10^{11}}{8.55 \times 10^{23}} = 8.39 \times 10^{-13}$$

Con tres cifras significativas, ambos resultados coinciden con la respuesta oficial de la discusión: (a) $7.18 \times 10^{11}$ y (b) $8.39 \times 10^{-13}$.

## 5. Verificación de nivel universitario (sanity checks)

- **Análisis dimensional:** $[Q]/[e] = \mathrm{C}/\mathrm{C} = 1$ (número adimensional de electrones). En $f$, $\mathrm{C} \cdot (\mathrm{g/mol})$ dividido por $\mathrm{C} \cdot \mathrm{g} \cdot \mathrm{mol^{-1}}$ también es adimensional.
- **Casos límite:** si $Q \to 0$, entonces $N_{\mathrm{ret}} \to 0$ y $f \to 0$ (moneda neutra). Si $m \to \infty$, la fracción $f \to 0$ porque la misma carga se reparte sobre más materia.
- **Orden de magnitud:** una moneda macroscópica contiene $\sim 10^{24}$ electrones; retirar $\sim 10^{12}$ electrones produce una fracción $\sim 10^{-12}$, consistente con $8.39 \times 10^{-13}$.
- **Signo físico:** la moneda queda positiva porque se *retiran* electrones (cargas negativas).

## 6. Errores comunes y extensión

- **Trampa 1:** olvidar el número atómico $Z = 29$ y dividir entre el número de átomos en lugar del número total de electrones.
- **Trampa 2:** confundir masa molar con masa de un átomo o redondear prematuramente $n$ a $0.05\ \mathrm{mol}$ (lo que altera la tercera cifra significativa).
- **Extensión rápida:** si en lugar de cobre ($Z=29, M=63.5$) la moneda fuera de aluminio ($Z=13, M=27.0$) con la misma masa y carga, ¿la fracción $f$ cambiaría mucho? Calcule la razón $Z/M$ para ambos metales.
