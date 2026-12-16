# Visión del producto

> **Estado:** vigente en lo esencial · Última actualización: 2026-12-16 · Detalles de la web por confirmar en la entrevista de `planear-web`.

## En una frase
**EYM SIMULCAST** es una plataforma de estudio de **Electricidad y Magnetismo (EYM)** que convierte el material de la materia (libros, presentaciones, guías, discusiones, evaluaciones) en lecciones y ejercicios con soluciones paso a paso, renderizados con fórmulas y figuras.

## Contexto
- Materia universitaria de **Electricidad y Magnetismo** (Universidad Don Bosco, ciclo 02-2026), organizada en 6 unidades: campo eléctrico y ley de Gauss; potencial eléctrico; capacitancia y dieléctricos; corriente eléctrica y circuitos CD; campo magnético; inducción electromagnética y circuitos CA.
- Fuentes actuales: presentaciones, clases de teórico, guías de laboratorio con rúbricas, discusiones de problemas, repasos y evaluaciones escaneadas. **Se incorporarán varios libros de texto de 700–900 páginas.**

## Las dos escenas

| Escena | Qué resuelve | Resultado |
|---|---|---|
| **A — Corpus** | Extraer de forma local, barata y trazable todo el contenido de los documentos | Markdown con LaTeX + figuras + JSON de lecciones/ejercicios + base SQLite FTS5 |
| **B — Web** | Estudiar y gestionar ese contenido con una interfaz amena | Lecciones con KaTeX, figuras ampliables, ejercicios con solución oculta paso a paso, buscador global |

## Propuesta de valor
- Un solo lugar para estudiar la materia con el material real del curso y de los libros, sin abrir 10 PDFs.
- Soluciones desarrolladas **paso a paso**, no solo la respuesta final.
- Extracción **gratis en tokens** (local, CPU) y reusable: el mismo corpus alimenta al agente y a la web.
- Cada dato muestra su procedencia (documento, página, figura).

## Público
- Principal: el estudiante autor del proyecto y compañeros de la materia. **Por confirmar** si será público general.
- Secundario: el agente de IA que consulta la base de conocimiento con muy pocos tokens.

## Principios
1. Local-first y bajo costo (sin GPU dedicada, sin servicios de pago obligatorios).
2. El agente nunca lee PDFs crudos; los scripts extraen, el agente consulta.
3. Procedencia y validación de todo lo generado.
4. Interfaz en español, mobile-first, enfocada en estudiar.

## Preguntas abiertas
- ¿Web pública con cuentas o uso personal/local?
- ¿Quién puede añadir o editar lecciones y ejercicios?
- Marca, colores y tono visual.
