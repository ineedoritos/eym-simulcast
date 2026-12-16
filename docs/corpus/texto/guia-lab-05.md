# guia-lab-05 — Guía de laboratorio 5

> **Tipo:** `guia_lab` · **Páginas:** 5 · **Caracteres de texto:** 9392 · **Estado:** `completo`
> **Fuente (no versionada):** `Guías de lab/GUIA DE LABORATORIO 5.pdf` · **SHA-256:** `444ac4726edd87c8447dc9635d9d27d49cd45f707758b2bf7839374ad05f0387`
> **Modo provisional de solo texto:** extracción local con PyMuPDF (0 tokens de LLM), sin figuras ni reconstrucción de fórmulas; se conserva lo que está en la capa de texto. No sustituye al pipeline oficial de la Fase 1.

<!-- page: 1 -->
RESISTIVIDAD ELÉCTRICA

COMPETENCIA

Calcula de manera experimental el valor de la resistividad eléctrica de un alambre conductor
de corriente eléctrica.

INDICADOR DE LOGRO

I1.Mide la resistencia y los parámetros geométricos de un alambre y aplica la relación que
define resistividad eléctrica.
I2. Mide el flujo de corriente que circula por un conductor eléctrico y su diferencia de
potencial y determina la relación V/I.

FUNDAMENTO TEÓRICO

La Resistividad Eléctrica ρ es una propiedad intrínseca de los materiales. Su valor no depende
de la forma ni de la masa del cuerpo. Sino más bien, su dependencia es únicamente de las
propiedades microscópicas de la sustancia de la que está hecho el cuerpo. A esta propiedad se
le clasifica como intensiva.

No se debe confundir resistividad eléctrica con resistencia eléctrica. Son dos conceptos
diferentes. La Resistencia Eléctrica R depende de las dimensiones de un cuerpo.

Estos dos conceptos se pueden ilustrar con un ejemplo, imagínese que se tiene una barra de
cobre de longitud L, Resistencia R y Resistividad ρ y luego, esta barra se corta a la mitad. ¿Qué
sucede con la resistencia y que con la resistividad? El resultado es que el valor de la resistencia
disminuye a la mitad, y el valor de la resistividad no cambia.

Experimentalmente se encuentra que la resistencia R de una barra metálica o de un alambre es
directamente proporcional a su longitud L e inversamente proporcional al área A de su sección
transversal.
𝑅𝑅= 𝜌𝜌𝐿𝐿
𝐴𝐴
En esta expresión ρ es una constante de proporcionalidad que se denomina Resistividad del
Material, ya que es una propiedad exclusiva de cada material, independientemente del metal
de que esta hecho, su cálculo viene dado por:
𝜌𝜌= 𝑅𝑅
𝐴𝐴
𝐿𝐿

Las cantidades macroscópicas V, I y R son de mayor interés cuando hacemos mediciones
eléctricas en un circuito. Son las cantidades que leemos directamente en los medidores. Vemos
las cantidades microscópicas E, J y ρ cuando estamos interesados en las propiedades eléctricas
fundamentales de los materiales.

>VARIACIÓN DE LA RESISTIVIDAD CON LA TEMPERATURA<
La relación entre la temperatura y resistividad para los metales en general, es bastante lineal en
un intervalo amplio de temperatura. Para estas relaciones lineales podemos escribir una
aproximación empírica, que es suficientemente buena para la mayor parte de los fines en
ingeniería:
𝜌𝜌= 𝜌𝜌𝑜𝑜(1 + 𝛼𝛼∆𝑇𝑇)

Aquí, To (Temperatura Inicial) es una temperatura seleccionada de referencia (generalmente
20°C) y ρo es la resistividad a esa temperatura.
Situación
Problema:

Se necesita clasificar el
nivel de conductividad
eléctrica de tres
muestras de cables
conductores, los tres
tienen la misma
longitud, pero no se
sabe de qué material
están hechos.
En el laboratorio
únicamente se cuenta
con un multímetro y un
micrómetro.

¿Cuál sería el
procedimiento a
implementar para
catalogar el nivel de
conductividad de
dichas muestras?

¡DEFINICIÓN!
RESISTIVIDAD
Es la resistencia
eléctrica específica de
cada material para
oponerse al paso de una
corriente eléctrica.

<!-- page: 2 -->
TAREA PREVIA

1. Explique los siguientes conceptos: Resistencia, Conductores, Material Óhmico y No
Óhmico.
2. ¿Puede un alambre de cobre y uno de aluminio del mismo diámetro tener la misma
resistencia? Explique.
3. ¿Cómo se relacionan entre sí la resistividad y la conductividad?
4. En general, ¿Cómo cambia la resistencia de un alambre conductor al aumentar su
temperatura?
5. ¿Cómo se relaciona la resistividad ρ con el campo eléctrico E y con la densidad de
corriente J en un conductor?
6. ¿Por qué la resistividad se considera una cantidad microscópica y no macroscópica?
7. ¿Qué es el coeficiente térmico de resistividad α de una sustancia?

RECURSOS

1
Fuente DC/AC (variable)
2
Multímetro Digital
1
Muestra de alambre
1
Micrómetro
8
Cables de conducción
1
Muestra de alambre conductor

¡RECUERDE!
La Resistividad ρ de
un material se define
como la razón de las
magnitudes del campo
eléctrico E y la
densidad de corriente J.

ρ = E/J

Por tanto podemos
deducir las unidades
para la resistividad así:
(V/m)/(A/m2) = V.m/A
La relación V/A da
como resultado Ω, por
tanto la resistividad
tiene unidades de Ω.m

El reciproco de la
resistividad es la
Conductividad σ. Sus
unidades son (Ω.m)–1

El reciproco de la
resistencia se conoce
como Conductancia
G, su unidad es el
Siemens S

¡BIBLIOGRAFÍA
SUGERIDA!

“Física para Ciencias
e Ingeniería” 7a
Edición. Raymond A.
Serway

“Fundamentos de
Física” 4a Edición.
Robert Resnick

“Física Universitaria”
12a Edición. Sears
Zemansky

<!-- page: 3 -->
PROCEDIMIENTO EXPERIMENTAL

PARTE A: Relación Resistencia – Longitud

1. Mida el diámetro de la muestra de alambre que se le ha proporcionado (Si tiene duda
del uso del micrómetro consulte a su instructor):

d=____________ (m)

2. Realice 6 mediciones de resistencia, para 6 valores diferentes de longitud, para ello,
coloque el multímetro en la función Óhmetro, con la escala mínima (recuerde ajustarlo
antes de tomar la medición), luego coloque los cables para hacer las mediciones de
resistencia como se indica en la figura 1. Coloque una de las terminales de un alambre
de conducción azul en la terminal del extremo marcado con 0 cm y la otra punta en el
COM del medidor. Coloque un alambre de conducción rojo en la terminal móvil del
puente y la terminal contraria a la terminal indicada con Ω en el medidor. (Ver Fig. 1)

3. Lea el valor de la resistencia que indica el óhmetro, para cada longitud y anótelo en la
tabla No1 de la sección de ANÁLISIS DE RESULTADOS.
4. Realice el mismo procedimiento para cada una de las longitudes que se indican en la
tabla No1

PARTE B: Relación Voltaje - Corriente

1. Arme el circuito presentado en la figura 2. Note que es un circuito serie conformado
por la muestra de alambre, Amperímetro y Fuente de Alimentación. NOTA: No
encienda ninguno de los dispositivos hasta haber concluido con el montaje del equipo
y que su instructor le haya autorizado.
2. En la figura 2 se presenta el esquema eléctrico de la conexión a implementar.
3. Seleccione la escala MAXIMA de corriente en el amperímetro, la escala seleccionada
en el amperímetro debe coincidir con la terminal correspondiente.

¡COMENTARIO!
Para el desarrollo de
este laboratorio
haremos las siguientes
aproximaciones:

•
El material es
homogéneo y
uniforme.
•
La temperatura se
considera
constante.
•
Para la tabla 2, el
valor de la
resistencia de la
relación V/R se
utilizará sin
decimales.
¡RESISTIVIDADES DE
ALGUNOS
MATERIALES!

Material
ρ(Ω.m)
METALES
Plata
1.47 x10–8
Cobre
1.72 x10–8
Oro
2.44 x10–8
Aluminio
2.75 x10–8
Tungsteno
5.25 x10–8
Acero
20 x10–8
Plomo
22 x10–8
Mercurio
95 x10–8
ALEACIONES
Estaño
11.5 x10–8
Constantán
49 x10–8
Nicromel
100 x10–8
Figura 1
Resistencia en función de la
longitud

<!-- page: 4 -->
4. Encienda la fuente de voltaje y ajústela para obtener una salida de 0.5V, lea el valor de
corriente que registre el amperímetro y anótelo en la tabla No2 de la sección
“resultados obtenidos”.
5. Repita el paso anterior para los valores de voltaje que se le indican en la tabla No2
hasta completarla.

¡CUIDADO!
Siga al pie de la letra
las indicaciones que su
instructor le explique
en cuanto al uso del
equipo.

Manipule con cuidado
las perillas de la fuente.

No toque el equipo sin
previa autorización de
su instructor.

Aplique las normas de
seguridad que su
instructor le indique.

Si tiene dudas, siempre
pregunte a su
instructor.

<!-- page: 5 -->
RESULTADOS OBTENIDOS

TABLA No1

TABLA No2

ANÁLISIS DE RESULTADOS

PARTE A:

1. Elabore en papel milimetrado el grafico R vs L.
2. ¿Qué tipo de relación de proporcionalidad existe entre las variables R y L?
3. Determine la ecuación experimental para el gráfico anterior, dejando constancia de la
deducción realizada.
4. Calcule la resistividad del alambre conductor de la práctica, haciendo uso exclusivo de la
pendiente del gráfico.
5. En base a los resultados obtenidos en el numeral 4 ¿A qué material pertenece la muestra
del conductor (verifique la tabla de materiales proporcionada en la guía)?
6.
Calcule el porcentaje de error, tomando como referencia el dato nominal del material
con el cual clasifico la muestra de alambre utilizada en este laboratorio. A que atribuye el
porcentaje de error obtenido, justifique su respuesta.

PARTE B:

1. Elabore en papel milimetrado el gráfico V vs I
2. A partir del gráfico anterior construya la ecuación experimental que relaciona las variables
V vs I.
3. ¿ Qué representa físicamente la constante de proporcionalidad de la relación V vs I?
4. Determine la resistividad del alambre conductor, ahora, sustituyendo la constante de
proporcionalidad de la ecuación anterior en 𝜌𝜌= 𝑅𝑅𝑅𝑅/𝐿𝐿 .
5. Calcule el porcentaje de error tomando como dato teórico el que tomó en la parte A.
6. En base a la relación V vs I ¿Se puede concluir que el material analizado en ésta práctica es
un material óhmico? Explique y Justifique con los datos obtenidos en la tabla 2.

LONGITUD
(cm)
RESISTENCIA
(Ω)
20

30

40

50

60

70

VOLTAJE
(V)
CORRIENTE
(A)
RELACIÓN
V/I (Ω)
0.5

1.0

1.5

2.0

2.5

3.0

¡OJO!

En su reporte, deje
constancia de todos los
cálculos realizados.

Las conclusiones,
justificaciones y
comentarios deben
hacer referencia a los
datos obtenidos y la
tendencia de éstos, ya
que son resultados de la
experiencia
desarrollada en el
laboratorio.

Es esencial que se
maneje claramente el
fenómeno
experimentado y las
variables físicas de las
cuales depende.

Como saber previo es
importante recordar los
términos de: ecuación
experimental,
pendiente de una
gráfica, análisis
dimensional, constante
de proporcionalidad y
formular una ecuación
experimental.

PONGA EN
PRÁCTICA LO
EXPERIMENTADO

Si un sólido
rectangular de
aluminio tiene lados
con longitudes a, 2a y
3a, ¿Cómo conectaría
los cables
provenientes de una
batería para obtener la
menor resistencia?
