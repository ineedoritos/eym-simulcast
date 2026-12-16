# EYM SIMULCAST

Proyecto de **Electricidad y Magnetismo (EYM)** de la Universidad Don Bosco, con dos escenas:

- **Escena A — Corpus:** extracción local y barata (casi 0 tokens de LLM) de presentaciones, clases, guías de laboratorio, rúbricas, discusiones, evaluaciones, fotos y futuros libros de 700–900 pp hacia Markdown + LaTeX + figuras + JSON + SQLite/FTS5.
- **Escena B — Web:** plataforma de estudio para ver lecciones con fórmulas (KaTeX), figuras ampliables y ejercicios con soluciones paso a paso, además de añadir contenido.

Estado actual: **documentación, inventario y arquitectura listos y versionados en GitHub; pipeline oficial aún sin implementar**. Mientras tanto hay un puente provisional de solo texto: `docs/corpus/texto/` (generado con `python pipeline/modo_texto.py`, ADR-007). Siguiente paso: Fase 1 del plan (pipeline base del corpus).

## Repositorio

- GitHub: [ineedoritos/eym-simulcast](https://github.com/ineedoritos/eym-simulcast) (público, rama base `main`).
- Flujo de trabajo (ramas, Conventional Commits, Pull Requests): skill `flujo-github` y `docs/operacion/comandos.md`.
- Issues con dependencias bloqueantes y tareas de agentes en Discussions: skills `gestionar-issues` y `tareas-agentes`; protocolo en `docs/operacion/issues-y-tareas-agentes.md`.
- El corpus original (`EYM-20261216T210421Z-1-001/`), `data/`, secretos y entornos están en `.gitignore`: **no se suben** al repositorio.

## Para el agente

- Empieza por `AGENTS.md`.
- El contexto vive en `docs/`; la extracción del corpus en `docs/corpus/`.
- Reglas en `.agents/rules/` y skills en `.agents/skills/` (estándar abierto, portable; pensado para Antigravity).
- Cómo funciona el sistema: `docs/gestion-del-contexto.md`.

## Para la persona

1. Abre esta carpeta como proyecto en Antigravity.
2. Invoca `/contexto-proyecto` para cargar el contexto.
3. Para procesar material del corpus, usa `/ingerir-corpus`.
4. Para planear la web de estudio, usa `/planear-web`.
5. Para ramas, commits y Pull Requests, usa `/flujo-github`.
6. Para crear issues con dependencias, usa `/gestionar-issues`; para las tareas de agentes en Discussions, `/tareas-agentes`.
7. Al cerrar una tarea, pide "actualiza el contexto" (skill `actualizar-contexto`).

## Material fuente

`EYM-20261216T210421Z-1-001/EYM/` contiene el material original (72 PDFs + 4 JPEG; **solo lectura**). El inventario y los duplicados están en `docs/corpus/inventario.md`. El contenido de solo texto de los 60 documentos canónicos está versionado en `docs/corpus/texto/` (provisional, sin figuras ni OCR). Los libros de texto (700–900 pp) se incorporarán más adelante.

## Documento base histórico

`arquitectura_de_extracci_n_base_de_datos_y_web_de_lecciones_de_f_sica.md` es el resumen inicial del usuario; la versión operativa y detallada es `docs/corpus/arquitectura-extraccion.md`.
