# Guías de UI (Escena B)

> **Estado:** BORRADOR · Última actualización: 2026-12-16 · Marca y estilos se definen en la entrevista de `planear-web`.

## Tono y personalidad
- Claro, directo, cercano y académico sin ser rígido. Textos en español.

## Marca (por definir)
- **Logo / nombre visible:** EYM (por confirmar si "EYM SIMULCAST" o "EYM · Electricidad y Magnetismo").
- **Colores:** por definir (propuesta: paleta clara con un color de acento, modo oscuro opcional).
- **Tipografía:** sans legible para UI; KaTeX para matemática.

## Principios por defecto (vigentes hasta que se decida otra cosa)
- **Mobile-first y accesible:** HTML semántico, foco visible, contraste suficiente, etiquetas en inputs, `alt` en figuras.
- **Fórmulas con KaTeX:** `$...$` en línea, `$$...$$` en bloque; nunca mostrar LaTeX crudo si falla el render (mostrar aviso).
- **Ejercicios:** enunciado siempre visible; solución **oculta** tras "Ver solución", revelada paso a paso (título + fórmula + explicación) y respuesta final destacada al final.
- **Figuras:** dentro del texto y en panel lateral; clic para ampliar (lightbox) con su pie.
- **Estados explícitos** de carga, vacío y error en cada pantalla con datos.
- **Progreso visible** en la barra lateral o cabecera de la lección.
- Sin dependencias visuales pesadas; la interfaz debe funcionar bien en un portátil modesto y en celular.
