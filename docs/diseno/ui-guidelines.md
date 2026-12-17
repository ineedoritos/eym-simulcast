# Guías de UI (Escena B)

> **Estado:** vigente · Última actualización: 2026-12-16 · Ver arquitectura UX completa en [ux-arquitectura.md](ux-arquitectura.md).

## Tono y personalidad
- Claro, directo, cercano y académico sin ser rígido. Textos en español.

## Marca y tema visual
- **Nombre visible:** EYM SIMULCAST (subtítulo opcional: *Electricidad y Magnetismo*).
- **Paleta:** claro minimalista de estudio por defecto, con **toggle a modo oscuro** y acentos **azul / pizarra**.
- **Tipografía:** sans legible para UI; KaTeX para matemática.

## Principios por defecto (vigentes hasta que se decida otra cosa)
- **Mobile-first y accesible:** HTML semántico, foco visible, contraste suficiente, etiquetas en inputs, `alt` en figuras.
- **Fórmulas con KaTeX:** `$...$` en línea, `$$...$$` en bloque; nunca mostrar LaTeX crudo si falla el render (mostrar aviso).
- **Ejercicios:** enunciado siempre visible; solución **oculta** tras "Ver solución", revelada paso a paso (título + fórmula + explicación) y respuesta final destacada al final. Si no trae solución en la fuente, mostrar etiqueta *"Sin solución en la fuente"*.
- **Figuras:** dentro del texto y en panel lateral; clic para ampliar (lightbox) con su pie.
- **Estados explícitos** de carga, vacío y error en cada pantalla con datos.
- **Progreso visible** en la barra lateral o cabecera de la lección.
- Sin dependencias visuales pesadas; la interfaz debe funcionar bien en un portátil modesto y en celular.
