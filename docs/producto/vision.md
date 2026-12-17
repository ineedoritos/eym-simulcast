# Visión del producto

> **Estado:** vigente · Última actualización: 2026-12-16 · Entrevista `planear-web` cerrada.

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
- Principal: **uso personal y local** (`localhost`) — cada estudiante ejecuta la herramienta nativamente en su propia computadora, sin cuentas ni servidor público.
- Secundario: el agente de IA que consulta la base de conocimiento con muy pocos tokens.

## Principios
1. Local-first y bajo costo (sin GPU dedicada, sin servicios de pago obligatorios).
2. El agente nunca lee PDFs crudos; los scripts extraen, el agente consulta.
3. Procedencia y validación de todo lo generado.
4. Interfaz en español, mobile-first, enfocada en estudiar.

## Decisiones cerradas (`planear-web`)
- **Acceso y ejecución:** programa personal que corre **nativamente en local** (`localhost`), sin cuentas, sin login y sin panel admin.
- **Edición e ingesta:** el usuario crea, edita o ingesta/scrapea material directamente desde la interfaz.
- **Estilo:** claro minimalista de estudio con acentos azul/pizarra y opción de modo oscuro.
