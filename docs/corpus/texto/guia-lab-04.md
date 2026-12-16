# guia-lab-04 — Guía de laboratorio 4

> **Tipo:** `guia_lab` · **Páginas:** 6 · **Caracteres de texto:** 10828 · **Estado:** `completo`
> **Fuente (no versionada):** `Guías de lab/GUIA DE LABORATORIO  4.pdf` · **SHA-256:** `385ec2810d1504770d3a64801bea974bca851aee1cc703ef8dce03d256fd9f8f`
> **Modo provisional de solo texto:** extracción local con PyMuPDF (0 tokens de LLM), sin figuras ni reconstrucción de fórmulas; se conserva lo que está en la capa de texto. No sustituye al pipeline oficial de la Fase 1.

<!-- page: 1 -->
CAPACITANCIA

COMPETENCIA

C1. Demuestra que la capacitancia depende únicamente de su diseño
C2. Calcula, de manera experimental, la capacitancia equivalente de un circuito

INDICADOR DE LOGRO

I1. Mide los parámetros geométricos de un capacitor de placas paralelas y aplica la ecuación
para calcular su capacitancia.
I2. Mide caídas de voltaje en un circuito serie, determina la carga almacenada y calcula el
valor de un capacitor desconocido dentro del arreglo.
I3. Mide diferencias de potencial y calcula la carga total en el circuito, conociendo los datos
nominales de los capacitores.
I4. Divide la carga total entre el voltaje total medido para calcular la capacitancia equivalente
de un circuito mixto.

FUNDAMENTO TEÓRICO

Un Capacitor es un dispositivo que consta de dos cuerpos conductores idénticos de cualquier
forma, colocados a una corta distancia entre sí y a los cuales, se les aplica cargas iguales pero
de signo contrario. Este dispositivo se utiliza para almacenar carga eléctrica y esta capacidad
está relacionada con la propiedad denominada Capacitancia (C) y que operacionalmente se
define como:
𝐶𝐶= 𝑄𝑄
𝑉𝑉

Donde Q representa el valor absoluto de la carga en cualquiera de los cuerpos antes
mencionados (placas del capacitor) y V es la magnitud de la diferencia de potencial entre estos.
En el Sistema Internacional, la unidad de medida de la capacitancia es el Faradio:
1 Faradio = 1 Coulomb/voltio ó 1F = 1 C/V Sin embargo, esta unidad de medida es una cantidad
muy grande en término prácticos, razón por la cual se usan los siguientes múltiplos:

1μF = 1x10–6 F
1nF = 1x10–9 F
1pF = 1x10–12 F

No obstante ante la definición de capacitancia; C=Q/V, se puede demostrar que ésta es
independiente de la carga y de la diferencia de potencial que puede tener un capacitor.
La capacitancia depende de factores geométricos. Para el caso particular de un capacitor de
placas paralelas su capacitancia está dada por:

𝐶𝐶= 𝑘𝑘𝑘𝑘0𝐴𝐴
𝑑𝑑

En donde k, es la constante dieléctrica del material entre las placas, ɛ0 es la permisividad en el
vacío (8.85 x10–12 F/m), A es el área de las placas y d, es la distancia de separación entre éstas.
En su aplicación técnica los capacitores pueden encontrarse conectados en serie o en paralelo.

Situación
Problema:

En el circuito anterior
se dañó el capacitor Cx
y es necesario
cambiarlo; el dato de
placa de dicho
capacitor ya no se logra
visualizar, mientras que
los valores nominales
de C1, C2 y C3, se
conocen.
¿Cómo se puede
obtener el valor de
dicho capacitor?

¡DEFINICIÓN!
CAPACITANCIA
Capacitancia o
capacidad eléctrica es
la propiedad que tienen
los cuerpos para
mantener una carga
eléctrica. También es
una medida de la
cantidad de energía
eléctrica almacenada
para una diferencia de
potencial eléctrico
dada.

<!-- page: 2 -->
>CAPACITORES EN SERIE<
A partir del Principio de Conservación de la
Energía, se sabe que la suma de las diferencias de
potencial en cada uno de los capacitores tiene que ser
igual a la diferencia de potencial de la fuente. Además
para el arreglo de la figura 2, el valor de la carga es el
mismo para cada uno de los capacitores.

Estas
dos
afirmaciones
se
pueden
plantear
matemáticamente así:

𝑄𝑄1 = 𝑄𝑄1 = ⋯ 𝑄𝑄𝑛𝑛= 𝑄𝑄

𝑉𝑉𝑇𝑇 = 𝑉𝑉1 + 𝑉𝑉1 + ⋯+ 𝑉𝑉𝑛𝑛
Entonces:

𝑉𝑉𝑇𝑇 = 𝑄𝑄
𝐶𝐶1
+ 𝑄𝑄
𝐶𝐶2
+ ⋯+ 𝑄𝑄
𝐶𝐶𝑛𝑛

𝑉𝑉𝑇𝑇 = 𝑄𝑄൬1
𝐶𝐶1
+ 1
𝐶𝐶2
+ ⋯+ 1
𝐶𝐶𝑛𝑛
൰

𝑉𝑉𝑇𝑇
𝑄𝑄 = 1
𝐶𝐶1
+ 1
𝐶𝐶2
+ ⋯+ 1
𝐶𝐶𝑛𝑛

1
𝐶𝐶𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸
= 1
𝐶𝐶1
+ 1
𝐶𝐶2
+ ⋯+ 1
𝐶𝐶𝑛𝑛
= ෍1
𝐶𝐶𝑖𝑖
𝑛𝑛
𝑖𝑖

𝐶𝐶𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸 =
1
ቀ1
𝐶𝐶1 + 1
𝐶𝐶2 + ⋯+ 1
𝐶𝐶𝑛𝑛ቁ

Esta última ecuación permite calcular la capacitancia del conjunto de capacitores en serie, lo
que significa que nos dará el valor de la capacitancia de un capacitor que podría sustituir el
arreglo de los n capacitores en serie. Por lo tanto, en un arreglo serie de capacitores, el capacitor
equivalente siempre será menor que cualquiera de los capacitores que constituyen el arreglo.

¡RECUERDE!
Para cualquier
capacitor con vacío, la
capacitancia C sólo
depende de las formas,
las dimensiones y la
separación de los
conductores que
constituyen el
capacitor.

La energía potencial
eléctrica U que
almacena un capacitor
puede calcularse así:
Q2/2C =½CV2=½QV

Los capacitores por lo
general llevan
indicados un voltaje de
operación que indica el
voltaje máximo
soportado para que el
dieléctrico no permita
conducción de carga.
Figura 1
Interior de un Capacitor Cerámico
Figura 2
Capacitores en Serie

<!-- page: 3 -->
>CAPACITORES EN PARALELO<
En el arreglo paralelo mostrado en la figura 3, se debe cumplir la propiedad de que la diferencia
de potencial en cada uno de los elementos conectados es la misma, a partir de lo cual tenemos
lo siguiente:
𝑉𝑉𝑇𝑇 = 𝑉𝑉1 = 𝑉𝑉2 = ⋯= 𝑉𝑉𝑛𝑛

Por otra parte, la carga en cada uno de los capacitores depende de las capacitancias respectivas.
Esto quiere decir, que la suma de las cargas de cada uno de los capacitores tiene que ser igual
a la carga total entregada por la fuente de energía.

𝑄𝑄𝑇𝑇 = 𝑄𝑄1 + 𝑄𝑄2 + ⋯+ 𝑄𝑄𝑛𝑛

Por definición, la carga en términos de la diferencia de potencial y capacitancia es:

𝑄𝑄 = 𝐶𝐶𝐶𝐶

𝐶𝐶𝑇𝑇𝑉𝑉𝑇𝑇 = 𝐶𝐶1𝑉𝑉1 + 𝐶𝐶2𝑉𝑉2 + ⋯+ 𝐶𝐶𝑛𝑛𝑉𝑉𝑛𝑛

𝐶𝐶𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸𝐸 = 𝐶𝐶1 + 𝐶𝐶2 + ⋯+ 𝐶𝐶𝑛𝑛

Entonces,
la
capacitancia
total
(Equivalente) del arreglo paralelo es igual
a la suma de las capacitancias de todos los
capacitores en paralelo. Por lo tanto en un
arreglo paralelo de capacitores, el
capacitor equivalente será mayor que
cualquiera
de
los
capacitores
que
constituyen el arreglo.

TAREA PREVIA

1. Explique, ¿Qué es un dieléctrico?
2. En electrónica, en ocasiones se maneja el término “voltaje de ruptura” del capacitor
Investigue a qué se refieren con ese término.
3. Sobre la base de la geometría. ¿Cuál es la expresión matemática, de la capacitancia de un
capacitor de placas paralelas con dieléctrico de constante k que llene completamente el
espacio entre las dos placas?
4. Un capacitor de 0.4μF y otro de 8μF están conectados en paralelo con una batería de 24V
¿Cuáles son las carga y el voltaje a través de cada condensador? ¿Cuál sería el capacitor
equivalente de este arreglo?
5. ¿Cuánta energía potencial U almacenaría el capacitor equivalente del arreglo anterior?
6. Determine la capacitancia equivalente entre los puntos a y b del siguiente arreglo de
capacitores.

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
¡CONSTANTES
DIELÉCTRICAS DE
ALGUNOS
MATERIALES!

Material κ
Vacío
1
Aire
1.00059
Teflón
2.1
Polietileno
2.25
Benceno
2.28
Mica
3 – 6
Mylar
3.1
Plexiglás
3.4
Vidrio
5 – 10
Agua
80.4
Poliestireno
19.7
Parafina
13.9
Papel
Parafinado
32 – 40

Figura 3
Capacitores en Paralelo

<!-- page: 4 -->
7. Investigue sobre la importancia que tiene la inserción de un dieléctrico entre los cuerpos
que forman un capacitor. ¿Cómo se ven afectados: El campo eléctrico, la diferencia de
potencial y la capacitancia?

RECURSOS

1
Fuente AC/DC variable
1
Multímetro Digital
2
Placa metálica de aluminio con separadores
1
Micrómetro
1
Muestra de separador de las placas de aluminio
1
Placa de conexiones
2
Capacitor tipo cerámico (0.1μF, 500V, Tolerancia 10%)
2
Capacitor tipo cerámico (valores que el instructor indique)
-
Puentes de conexión
-
Cables de conexión

PROCEDIMIENTO EXPERIMENTAL

PARTE A: Capacitor de Placas Paralelas

1. Mida, con la cinta métrica, la longitud de uno de los lados de la placa cuadrada.
(exprésela en metros)

L=____________ (m)

2. Mida, con el micrómetro, el espesor de la muestra del separador que su instructor le
proporcione. El espesor del separador corresponde a la distancia de separación d entre
las placas.

d = ______________ (mm)

PARTE B: Capacitores en Serie

1. Conectar los capacitores C1 y C2 de 0.1μF en serie con el capacitor de Placas Paralelas
utilizado en la parte A (Cp) tal como se muestra en la figura 3.

¡COMENTARIO!
Para el desarrollo de
este laboratorio
haremos las siguientes
aproximaciones:

•
El campo eléctrico
entre las placas es
uniforme.
•
La constante
dieléctrica es 1
considerando la
del aire.
•
La carga está
distribuida
uniformemente en
las placas.
•
La distancia de
separación entre
las placas es
uniforme.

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
instructor le comente.

Si tiene dudas, siempre
pregunte a su
instructor.

<!-- page: 5 -->
2. Alimentar el circuito con 12V AC. NOTA: Note
que la fuente tiene una perilla escalonada de
voltaje de corriente alterna, por tanto, verifique
con el voltímetro en AC, la salida de la fuente de
voltaje, si el voltaje es relativamente superior o
inferior al indicado (12V) entonces utilícelo tal
cual.
3. Medir la diferencia de potencial ΔV de cada
capacitor y anotar en la tabla No1 de los
resultados obtenidos.

PARTE C: Capacitores en un arreglo Mixto

1. Arme el siguiente circuito, con la alimentación de voltaje indicado.
2. Mida la diferencia de potencial en cada capacitor y anótelo en la tabla No2.

RESULTADOS OBTENIDOS

TABLA No1

TABLA No2

CAPACITOR (F)
ΔV (V)
CARGA Q (nC)
C1= 0.1x10-6

C2= 0.1x10-6

Cp= ?

CAPACITOR
CAPACITANCIA
FARADIOS (F)
ΔV (V)
CARGA Q
(Coulomb)
C1
1x10-6

C2
2.2x10-6

C3
0.1x10-6

C4
0.1x10-6

¡OJO!

En su reporte, deje
constancia de todos los
cálculos realizados y
tablas de toma de datos.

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

<!-- page: 6 -->
ANÁLISIS DE RESULTADOS

PARTE I:
1. A partir de las dimensiones geométricas, calcule la capacitancia del capacitor de placas
paralelas Cp. Exprese el dato en pF.
𝐶𝐶𝐶𝐶 = 𝑘𝑘𝜀𝜀0𝐴𝐴
𝑑𝑑

Cp = ______________ pF

ɛ0: Permisividad del espacio vacío (aire) = 8.85 pF/m
Cp: Capacitor de Placas Paralelas (Capacitor Experimental)

2. Calcule la carga almacenada en cada capacitor y complete la tabla 1.
3. Aplicando el concepto de carga almacenada y diferencia de potencial, calcule de nuevo la
capacitancia del capacitor de placas paralelas y nómbrela Cp’ (Deje evidencia operacional)

Cp’=________________ pF

Cp’: Es la capacitancia del capacitor de placas paralelas calculada usando parámetros
eléctricos Q y V

4. Determine el porcentaje de error obtenido, tomando en cuenta las condiciones en las cuales
se realizó la práctica y los factores que pudieron haber influido en dicho dato. Explique y
justifique su respuesta.

PARTE II:
1. Calcular la carga almacenada por cada capacitor y completar la tabla No2
2. Determine la capacitancia equivalente Ceq, de la conexión mixta C1, C2, C3 y C4 a partir de
sus valore nominales (capacitancias).
3. Determine la capacitancia equivalente (Ceq’) de la conexión mixta, pero ahora, a partir de
las magnitudes eléctricas (Carga total y Voltaje total).
4. Compare el valor de la Ceq´ (experimental) y Ceq (nominal) y calcule el porcentaje de error.
¿Qué puede concluir con el porcentaje de error obtenido?

PONGA EN
PRÁCTICA LO
EXPERIMENTADO

Un capacitor tiene
vacío en el espacio
entre los dos
conductores. Si se
duplica la cantidad de
carga en cada
conductor, ¿Qué pasa
con la capacitancia?
