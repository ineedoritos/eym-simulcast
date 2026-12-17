# EYM SIMULCAST — Contexto para agentes

Proyecto de **Electricidad y Magnetismo (EYM)** (Universidad Don Bosco). Dos escenas:

- **Escena A — Corpus:** convertir libros (700–900 pp), presentaciones, guías, rúbricas, discusiones, evaluaciones y fotos en Markdown + LaTeX + figuras + JSON de lecciones/ejercicios, con **extracción local y casi cero tokens de LLM**. Ver `docs/corpus/`.
- **Escena B — Web:** plataforma de estudio para ver lecciones con fórmulas (KaTeX), resolver ejercicios con soluciones paso a paso y añadir contenido. Ver `docs/diseno/` y `docs/producto/`.

Estado actual: **Fases 0–2 del pipeline (`pipeline/`) y Fase 5 web local (`backend/` FastAPI + Jinja2/HTMX + KaTeX) implementadas y probadas con `pytest`**. Fases 3–4 (lote masivo nivel 1 y libros de 700–900 pp) quedan pendientes de las decisiones #12 y #16. El puente provisional de solo texto sigue disponible en `docs/corpus/texto/` (`pipeline/modo_texto.py`, ADR-007).

## Regla de oro

1. Antes de planear, diseñar, implementar o revisar algo, carga el contexto con la skill **`contexto-proyecto`**.
2. `docs/` es la fuente de verdad. Si algo no está en `docs/`, no existe: pregúntalo o márcalo como supuesto.
3. Si una tarea cambia una decisión, actualiza `docs/` en el mismo turno con la skill **`actualizar-contexto`**.
4. Para cualquier trabajo sobre documentos del corpus (PDF, diapositivas, escaneos, ejercicios) sigue la skill **`ingerir-corpus`** y la regla `optimizacion-tokens`: **el agente nunca lee PDFs crudos**.
5. Responde en **español**, claro y sin relleno. No avances en fases que necesiten decisión del usuario sin confirmarla.
6. Todo cambio versionado sigue la skill **`flujo-github`**: rama corta, Conventional Commits y Pull Request con la plantilla del repo (incluida la sección **Prueba humana (Human in the loop)**, que solo completa una persona). Ningún agente hace merge a `main`; todo PR requiere prueba humana antes del merge. Nunca se suben secretos, `data/` ni el corpus original.
7. Las issues y tareas de agentes se planifican con **`gestionar-issues`** y **`tareas-agentes`**: dependencias nativas (`blocked by`), Discussions públicas y confirmación del plan antes de crear.

## Mapa rápido

| Quiero… | Skill | Docs que se leerán |
|---|---|---|
| Retomar contexto o hacer cualquier cambio | `contexto-proyecto` | Núcleo + docs del área |
| Ingerir/extraer material del corpus | `ingerir-corpus` | `docs/corpus/arquitectura-extraccion.md`, `inventario.md`, `progreso.md`, `esquema-contenido.md` |
| Consultar el contenido del corpus sin abrir PDFs | `contexto-proyecto` | `docs/corpus/README.md` + `docs/corpus/texto/README.md` y el `.md` del slug |
| Planear la web de estudio | `planear-web` | Todos los docs de producto/diseño y corpus |
| Trabajar con Git/GitHub: ramas, commits, PRs, releases | `flujo-github` | `docs/operacion/comandos.md` (sección GitHub) + ADR-005 |
| Crear issues con dependencias y tareas de agentes | `gestionar-issues` + `tareas-agentes` | `docs/operacion/issues-y-tareas-agentes.md` + ADR-006 |
| Coordinar tareas en GitHub Discussions | `tareas-agentes` | `docs/operacion/issues-y-tareas-agentes.md` (sección 7) |
| Cerrar una tarea y dejar el contexto al día | `actualizar-contexto` | Doc afectado + plan maestro |

## Estructura

- `docs/` → conocimiento del proyecto.
  - `docs/corpus/` → mapa en `README.md`; inventario real, arquitectura de extracción paso a paso, esquema de contenido, progreso y texto provisional en `texto/`.
  - `docs/producto/`, `docs/arquitectura/`, `docs/diseno/`, `docs/operacion/`, `docs/plan/`.
- `.agents/rules/` → restricciones que Antigravity activa solo según `trigger` (`always_on`, `model_decision`, `glob`).
- `.agents/skills/` → procedimientos que el agente carga cuando la tarea coincide.
- `.github/` → plantilla de Pull Request y, más adelante, workflows de CI.
- `EYM-20261216T210421Z-1-001/EYM/` → material fuente original (72 PDFs + 4 JPEG); **solo lectura**.
- `arquitectura_de_extracci_n_base_de_datos_y_web_de_lecciones_de_f_sica.md` → documento base resumido del usuario; referencia histórica. La versión operativa es `docs/corpus/arquitectura-extraccion.md`.
- `docs/gestion-del-contexto.md` → cómo funciona y se mantiene este sistema.

## Skills del proyecto (`.agents/skills/`)

- `contexto-proyecto` — protocolo de lectura antes de actuar.
- `ingerir-corpus` — pipeline de extracción de principio a fin (escena A).
- `planear-web` — entrevista y planificación de la plataforma (escena B).
- `flujo-github` — ramas, Conventional Commits, Pull Requests, revisión y releases.
- `gestionar-issues` — crear issues con tipos, etiquetas, criterios de aceptación y dependencias bloqueantes.
- `tareas-agentes` — publicar, reclamar y actualizar tareas de agentes en GitHub Discussions.
- `actualizar-contexto` — sincronizar docs tras decisiones o cambios.
