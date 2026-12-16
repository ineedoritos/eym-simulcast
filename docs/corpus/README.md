# Corpus EYM — mapa de docs

> **Estado:** vigente · Última actualización: 2026-12-16

Punto de entrada a la documentación de la **Escena A — Corpus**.

| Doc | Para qué sirve |
|---|---|
| [inventario.md](inventario.md) | Qué material existe, cuántos canónicos/duplicados, hallazgos por grupo y cobertura temática (unidades I–VI). |
| [arquitectura-extraccion.md](arquitectura-extraccion.md) | Especificación operativa del pipeline por niveles y etapas (0–7) y restricciones del entorno. |
| [esquema-contenido.md](esquema-contenido.md) | Esquema de IDs, `catalogo.json`, unidades, figuras, ejercicios/soluciones y convenciones Markdown/LaTeX. |
| [progreso.md](progreso.md) | Ledger oficial del estado de ingesta por documento (`pendiente` → `ok`). |
| [texto/README.md](texto/README.md) | **Modo provisional de solo texto:** un `.md` por documento canónico con la capa de texto extraída (sin figuras ni OCR), para que el agente consulte sin abrir PDFs. |

## Reglas rápidas para agentes

- No leer PDFs crudos ni `data/` sin necesidad; primero busca en `docs/corpus/texto/<slug>.md` o en el ledger.
- El corpus original (`EYM-20261216T210421Z-1-001/`) es **solo lectura** y no se versiona.
- `docs/corpus/texto/` es un **puente provisional** generado por `python pipeline/modo_texto.py` (ADR-007); no sustituye al pipeline oficial ni cambia los estados de `progreso.md`.
- Al procesar un documento oficialmente, actualiza solo su fila en `progreso.md` y sigue la skill `ingerir-corpus`.
