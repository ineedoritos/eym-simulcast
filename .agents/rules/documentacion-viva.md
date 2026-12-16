---
trigger: always_on
description: "Mantiene docs/ como fuente de verdad: leer el contexto antes de actuar y actualizarlo tras cada decisión o cambio."
---

# Documentación viva

- `docs/` es la fuente de verdad del proyecto. El código y los docs deben contar la misma historia.
- Antes de planear, diseñar, implementar o revisar algo, sigue el protocolo de la skill `contexto-proyecto`.
- Si tomas o recibes una decisión que cambia producto, arquitectura, diseño, datos u operación, actualiza el doc correspondiente en el mismo turno (skill `actualizar-contexto`).
- Las decisiones importantes o difíciles de revertir se registran como ADR en `docs/arquitectura/decisiones.md`.
- No inventes datos del proyecto: si un doc está marcado como `PENDIENTE` o `BORRADOR`, pregunta o declara el supuesto explícitamente antes de usarlo.
- No dupliques información entre docs: si un dato vive en un doc, los demás lo referencian.
- Responde en español, con frases claras y sin relleno.
