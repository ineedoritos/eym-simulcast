# Gestión del contexto

Cómo el agente entiende el proyecto "solo" en cada sesión, sin depender de funciones exclusivas de Claude ni de copiar/pegar contexto a mano.

## Las 4 piezas

| Pieza | Ubicación | Cuándo entra en contexto | Para qué sirve |
|---|---|---|---|
| **Router** | `AGENTS.md` | Siempre (se recarga en cada turno) | Reglas de oro del proyecto y a dónde mirar. Se mantiene corto (< 6 KB). |
| **Reglas** | `.agents/rules/*.md` | Según `trigger`: `always_on`, `model_decision`, `glob` o `manual` | Restricciones e invariantes. |
| **Skills** | `.agents/skills/<nombre>/SKILL.md` | El agente ve nombre + descripción siempre; el cuerpo solo cuando la tarea coincide o lo invocas con `/<nombre>` | Procedimientos paso a paso. |
| **Conocimiento** | `docs/**` | Solo cuando una skill o una regla lo indica | Datos reales del proyecto: `docs/corpus/` (Escena A), producto, arquitectura, diseño, operación y plan (Escena B). |

Flujo típico: `AGENTS.md` → skill `contexto-proyecto` → lee los 3 docs núcleo + los del área → ejecuta la tarea (p. ej. `ingerir-corpus` para el corpus; `planear-web` para la web) → skill `actualizar-contexto` → actualiza `docs/`.

## Reglas activas

| Regla | Trigger | Cuándo aplica |
|---|---|---|
| `documentacion-viva.md` | `always_on` | Siempre: `docs/` es la fuente de verdad. |
| `optimizacion-tokens.md` | `model_decision` | Al ingerir/extraer material del corpus; prohíbe leer PDFs crudos. |
| `seguridad.md` | `model_decision` | Secretos, material con derechos de autor, rutas admin. |
| `frontend-convenciones.md` | `glob` | Al tocar archivos de interfaz (Escena B). |

## Skills activas

| Skill | Cuándo se usa |
|---|---|
| `contexto-proyecto` | Siempre al empezar una tarea del proyecto. |
| `ingerir-corpus` | Procesar o incorporar material del corpus (Escena A). |
| `planear-web` | Planear la web de estudio (Escena B). |
| `flujo-github` | Ramas, commits, PRs y releases en GitHub. |
| `gestionar-issues` | Crear/planificar issues con etiquetas, criterios y dependencias bloqueantes. |
| `tareas-agentes` | Coordinar tareas de agentes en GitHub Discussions (reclamo, avance y cierre). |
| `actualizar-contexto` | Al cerrar una tarea que cambia decisiones o docs. |

## Por qué funciona en Antigravity

- Antigravity relee reglas y skills **antes de cada turno**: un archivo nuevo o editado aplica en el siguiente mensaje, sin reiniciar.
- Escanea `.agents/` **un nivel**: las reglas van directamente en `.agents/rules/` y cada skill directamente en `.agents/skills/<nombre>/`. No anides más (salvo `references/` dentro de una skill, que se lee a mano).
- Reglas en `.agents/rules/` **deben** empezar con frontmatter YAML y un `trigger` válido; si falta, se descartan en silencio.
- Límites: 24 000 bytes por regla y 20 000 tokens agregados para reglas `always_on`/`AGENTS.md`; 20 000 tokens de presupuesto de personalización compartido entre skills, subagentes, workflows y MCP. Por eso las descripciones de skills son cortas y el detalle vive en `references/` o en `docs/`.
- No busca `.agents/` en subcarpetas por debajo de la carpeta del proyecto: si algún día hay monorepo, usa `.agents/rules.json` o `.agents/skills.json` (manifiestos) para registrar rutas anidadas.

## Estándar abierto (portabilidad)

- `AGENTS.md` lo leen también Codex, Cursor y otros agentes.
- Las skills siguen el estándar abierto [Agent Skills](https://agentskills.io) (`SKILL.md` con frontmatter `name` + `description`), así que el contenido se puede reutilizar en otras herramientas copiando la carpeta o enlazándola en su ubicación de skills; no usamos nada específico de Claude (ni `.claude/`, ni plugins/hooks propietarios).

## Cómo comprobar que Antigravity lo cargó

- **App:** `Settings` → `Projects` → tu proyecto → sección `Customizations` (muestra skills, reglas y tokens usados). También `Customizations` → `Installed`.
- Si una regla o skill no aparece, revisa: ubicación, profundidad (un nivel), nombre del archivo (`SKILL.md`) y frontmatter (`trigger` válido en reglas).

## Cómo se mantiene

1. **Al planear:** skill `planear-web` rellena los docs.
2. **Al cerrar cada tarea:** skill `actualizar-contexto` toca solo el doc afectado.
3. **Cuando el usuario corrige algo repetible:** usar `/learn` de Antigravity (propone crear o actualizar una skill/regla y pide aprobación) o editar la regla/skill a mano.
4. **Cuando una skill crece:** pasa el detalle a `references/` y deja `SKILL.md` con los pasos y enlaces.

## Añadir piezas nuevas

- **Doc nuevo:** créalo en `docs/<área>/`, añádelo a la tabla del protocolo de `contexto-proyecto` y al mapa de `actualizar-contexto`.
- **Regla nueva:** archivo en `.agents/rules/` con frontmatter (`trigger`, `description`, `globs` si aplica).
- **Skill nueva:** carpeta en `.agents/skills/<nombre>/SKILL.md` con `name` y `description` (qué hace + cuándo usarla + "No usar para…").
