# Checklist del `handoff.md`

Antes de cerrar el pipeline, el orquestador valida que `handoff.md` cumpla todos los ítems.

## Checklist obligatorio

- [ ] `paradigm_decision.md` aparece como **primer ítem** de la sección "Lectura obligatoria" y de "Orden de lectura recomendado".
- [ ] `topology_decision.md` aparece como **segundo ítem** de la sección "Lectura obligatoria".
- [ ] `screen_modernization_decision.md` aparece como **tercer ítem** cuando hay UI; en un legado sin UI (Screen Translator skipped), la entrada se omite con la nota explícita "Screen Translator omitido, legado sin UI".
- [ ] La lista de artefactos producidos está completa y refleja el contenido real de `_encore_sdd/migration/` y `_encore_sdd/screens/`.
- [ ] Las deviations pendientes en `screen_deviation_log.md` aparecen como bloqueadores; las deviations aprobadas están reflejadas en `parity_specs.md § Excepciones`.
- [ ] Los ítems DERIVADOS A CODIFICACIÓN de `ambiguity_log.md` aparecen en una sección dedicada de `handoff.md`.
- [ ] Bloqueadores listados o línea "ningún bloqueador, continuar".
- [ ] Los próximos pasos para el agente de codificación son específicos y accionables (no genéricos).
- [ ] En `--auto`: ítems autodecididos listados explícitamente.
- [ ] Estilo coherente con el engine instalado (formato adaptado, ej.: front-matter compatible).

## Estructura mínima

1. Banner de lectura obligatoria de `paradigm_decision.md`, `topology_decision.md` y (si hay UI) `screen_modernization_decision.md`.
2. Orden de lectura recomendado.
3. Lista de artefactos.
4. Bloqueadores.
5. Ítems derivados a codificación.
6. Próximos pasos para el agente de codificación.
7. Ítems autodecididos (solo si `--auto`).
8. Notas finales.

## Señalización fuerte al agente de codificación

La primera frase de `handoff.md` debe transmitir claridad inmediata. Patrón sugerido:

> "Sistema nuevo a construir en paradigma <X>, topología <Y>, pantallas en modo <Z>. Antes de cualquier línea de código, lee `paradigm_decision.md`, `topology_decision.md` y `screen_modernization_decision.md`."

En un legado sin UI (Screen Translator skipped), sustituye el fragmento de pantallas por: "pantallas: ninguna (sistema sin UI)".
