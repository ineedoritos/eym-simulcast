# Registro de decisiones (ADR)

Cada decisión importante o difícil de revertir se añade al final con este formato:

```
## ADR-000 — Título
- **Fecha:** YYYY-MM-DD
- **Estado:** propuesta | aceptada | reemplazada por ADR-XXX
- **Contexto:** por qué había que decidir.
- **Decisión:** qué se eligió.
- **Consecuencias:** qué se gana y qué se sacrifica.
```

---

## ADR-001 — Sistema de contexto basado en estándar abierto
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** el proyecto necesitaba que cualquier sesión del agente tuviera el contexto completo sin depender de funciones exclusivas de Claude.
- **Decisión:** usar `AGENTS.md` como router siempre activo, reglas en `.agents/rules/`, skills en `.agents/skills/` (estándar Agent Skills) y conocimiento en `docs/`, con lectura bajo demanda (divulgación progresiva). Objetivo principal: Antigravity.
- **Consecuencias:** el contexto escala sin llenar la ventana de tokens y es portable a otras herramientas; exige disciplina de mantener `docs/` al día (skill `actualizar-contexto`).

## ADR-002 — Extracción en cascada por niveles y por página
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** el corpus mezcla documentos digitales, diapositivas con figuras vectoriales, escaneos, fotos y libros de 700–900 pp; el hardware no tiene GPU NVIDIA y el disco libre es limitado. Una sola herramienta no cubre todo sin gastar tokens o tiempo.
- **Decisión:** cascada Nivel 0 PyMuPDF4LLM (digital) → Nivel 1 MinerU/Docling local CPU solo en páginas `diapositiva_visual`/`escaneado`/`mixto` o con `needs_formula` → Nivel 2 RapidOCR + LaTeX-OCR para reparaciones → Nivel 3 visión por API solo con aprobación, tope 25 páginas/lote y caché. La decisión se toma por página, no por documento.
- **Consecuencias:** extracción base con 0 tokens de LLM, reanudable y en caché por hash; los modelos pesados del Nivel 1 se instalan en un venv aparte cuando el usuario lo apruebe.

## ADR-003 — Conocimiento en archivos + índice SQLite FTS5 incremental
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** el borrador base reconstruía la BD con `DROP TABLE` en cada corrida y solo guardaba lecciones, sin ejercicios ni soluciones.
- **Decisión:** Markdown y JSON validados (Pydantic) como artefactos en disco; SQLite + FTS5 (`unicode61 remove_diacritics 1`) como índice incremental con `UPSERT` por ID estable y procedencia (`doc`, `page`, `bbox`). Esquema de entidades en `docs/corpus/esquema-contenido.md`.
- **Consecuencias:** reindexar es idempotente y barato; la web y el agente leen la misma fuente; añade disciplina de versionar el esquema.

## ADR-004 — El LLM nunca lee PDFs; presupuesto explícito de tokens
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** leer PDFs crudos o libros completos en el chat agota el contexto y encarece el proyecto; además el usuario pidió expresamente optimizar tokens.
- **Decisión:** todo acceso del agente al corpus pasa por el ledger, manifiestos compactos, el CLI `kb.py` o fragmentos acotados. El LLM solo puede usarse en la etapa 4 (separar enunciados/soluciones) sobre lotes ya recortados (≤ ~6 000 tokens de entrada), con salida JSON validada y caché en `data/llm_cache/`.
- **Consecuencias:** costo casi nulo y comportamiento reproducible; los casos que la heurística no resuelva quedan `revisar` hasta que se decida usar LLM.

## ADR-005 — Documentación y código versionados en GitHub con Pull Requests
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** el proyecto necesitaba respaldo remoto, historial trazable y una forma de trabajar portable entre sesiones/máquinas; el repositorio público `ineedoritos/eym-simulcast` ya existe y el material del curso no debe publicarse.
- **Decisión:** usar `ineedoritos/eym-simulcast` (rama base `main`) como fuente versionada de documentos y código. Los cambios normales van en ramas cortas (`docs/`, `feat/`, `fix/`, `refactor/`, `test/`, `chore/`) con Conventional Commits, plantilla de PR y fusión por squash; el agente sigue la skill `flujo-github`. El corpus original, `data/`, secretos y entornos quedan excluidos por `.gitignore` y `.gitattributes` normaliza finales de línea.
- **Consecuencias:** historial revisable y respaldo remoto; se gana contexto compartido entre herramientas. Exige disciplina de ramas/PRs y verificar siempre que no se cuelen PDFs, datos derivados ni credenciales. CI y protección de rama en GitHub quedan como mejoras posteriores.

## ADR-006 — Issues con dependencias nativas y tareas de agentes en Discussions
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** el trabajo debe dividirse en issues ejecutables por agentes, con prerrequisitos que impidan empezar antes de tiempo y un canal donde compartir las tareas concretas sin saturar las propias issues.
- **Decisión:** usar los tipos nativos de GitHub (`Task`, `Bug`, `Feature`), etiquetas de área/prioridad y `agente`; modelar prerrequisitos con las relaciones nativas `blocked by`/`blocking` (sin etiquetas manuales de bloqueo); crear una GitHub Discussion por issue `agente` en la categoría `General` con título `[Tarea #N] ...` para publicar, reclamar y actualizar tareas. El cierre de una issue bloqueante (idealmente vía PR con `Closes #N`) desbloquea automáticamente a las dependientes. Todo lo anterior lo ejecutan las skills `gestionar-issues` y `tareas-agentes` y se documenta en `docs/operacion/issues-y-tareas-agentes.md`.
- **Consecuencias:** el orden de trabajo queda explícito y auditable; las Discussions son públicas, así que nunca deben contener secretos ni material del corpus; las tareas requieren disciplina de reclamar antes de empezar y de usar `Refs #N`/`Closes #N` correctamente en los PRs. La categoría dedicada de Discussions (si se crea) y los triggers de agente deberán reflejarse en el doc y en las skills.

## ADR-007 — Plantilla de PR con verificación de agente y prueba humana obligatoria
- **Fecha:** 2026-12-16
- **Estado:** aceptada
- **Contexto:** los PRs necesitaban una estructura común que separe lo que un agente verificó de lo que una persona probó realmente, evitando que un agente dé por probado o fusione un cambio sin revisión humana.
- **Decisión:** adoptar en `.github/pull_request_template.md` las secciones `Qué cambia`, `Verificaciones automáticas o de agente`, `Guion de prueba E2E` y `Prueba humana (Human in the loop)` (misma plantilla que `ineedoritos/dps104-equipo02-prototipoWeb`). Los agentes rellenan las tres primeras; la sección humana solo la completa una persona (persona, fecha, SHA probado, entorno, resultado/evidencia y casillas). Ningún agente hace merge a `main`, activa auto-merge, hace push directo a `main` ni aprueba PRs. Si hay un push posterior al SHA probado, la prueba queda vencida y debe repetirse.
- **Consecuencias:** ningún PR se fusiona sin prueba o revisión humana documentada sobre el SHA vigente; se gana trazabilidad para agentes y personas. Se actualizan la skill `flujo-github`, `docs/operacion/comandos.md` y `AGENTS.md`; el flujo es algo más lento, pero el merge queda reservado a una persona.
