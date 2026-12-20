# Preguntas para validación humana

> Una por laguna 🔴. Responda en el campo **Respuesta**; luego `encorelab claims answer <id> --confidence confirmed|inferred --note "..."`.

## C-inventario-018

- **Unidad:** `inventario` · **Tipo:** business_rule · **Estado:** open
- **Afirmación:** Los requisitos dicen que la quality nunca supera 50 (salvo Sulfuras, fija en 80), pero el código solo frena los aumentos: un artículo creado con más de 50 lo conserva.
- **Pregunta:** ¿Un artículo puede ingresar al inventario con quality mayor que 50 (aparte de Sulfuras)? Si no, ¿se valida al crearlo o se recorta?
- **Evidencia parcial:** `_encore_sdd/inputs/GildedRoseRequirements_es.md:41`, `src/gilded_rose.js:22`
- **Respuesta:** 

## C-inventario-023

- **Unidad:** `inventario` · **Tipo:** other · **Estado:** open
- **Afirmación:** Diferencia de terminología: los requisitos dicen que el sistema 'decrementa ambos valores' al final del día, pero Aged Brie y Backstage aumentan y Sulfuras no cambia; el texto general es una simplificación.
- **Pregunta:** ¿El proceso corre exactamente una vez al final de cada día? (si corre dos veces, los valores avanzan dos días)
- **Evidencia parcial:** `_encore_sdd/inputs/GildedRoseRequirements_es.md:16`, `src/gilded_rose.js:21-23`
- **Respuesta:** 

## C-inventario-024

- **Unidad:** `inventario` · **Tipo:** business_rule · **Estado:** open
- **Afirmación:** El sistema asume quality entera sin validarlo: con quality fraccionaria (p.ej. 0.5) los descuentos dejan valores negativos y se rompe la regla 'nunca negativa'. Hallazgo del fiscal Codex.
- **Pregunta:** ¿quality es siempre un entero? ¿la nueva versión debe validarlo o replicar el comportamiento actual?
- **Evidencia parcial:** `src/gilded_rose.js:16-18`, `src/gilded_rose.js:44-46`
- **Respuesta:** 

## C-proyecto-008

- **Unidad:** `proyecto` · **Tipo:** other · **Estado:** open
- **Afirmación:** Se desconoce quién consume la biblioteca (qué sistema llama a updateQuality y cada cuánto).
- **Pregunta:** ¿Qué sistema o proceso llama a updateQuality, y se ejecuta una vez al día?
- **Evidencia parcial:** —
- **Respuesta:** 

