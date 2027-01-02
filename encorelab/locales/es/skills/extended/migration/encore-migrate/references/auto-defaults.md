# Defaults de `--auto`

Cuando el usuario invoca `/encore-migrate --auto`, el orquestador salta las pausas humanas y aplica estos defaults. Antes de iniciar, el aviso al usuario lista cada uno de ellos. Cada ítem autoaplicado se registra en `ambiguity_log.md` con la etiqueta `auto-decidido` para revisión posterior.

> **Piloto automático y etapa autónoma.** Si `encorelab mode` dice `etapa` o `piloto`, estos defaults se aplican aunque
> nadie escriba `--auto`, y todo lo que aquí se dice del piloto vale en los dos modos. El aviso se imprime como
> bitácora, sin el «¿Confirmas?». Valen **salvo que el brief (`.encorelab/brief.json`) apunte a una opción mejor para su
> objetivo**: si la ruta o el objetivo piden conservar el comportamiento (`shift`,
> `evoluciona`, fidelidad al legado), pesa más el paradigma o la topología que lo preserva que el moderno. Los ítems
> del Curator (DECISIÓN HUMANA, 🔴 CACHO y ⚠️ AMBIGUO) tienen una sola regla en piloto, sea cual sea la ruta: la de
> la sección *Curator* de abajo. Cada default tomado, y cada desvío de un default, se registra como decisión, con
> `--claim <id>` si resuelve un cacho 🔴 del registro de claims (pasa a 🟡, nunca a 🟢; si es `blocking: true`,
> impacto `alto` y un escenario de paridad que delataría el error):
> `encorelab decide add --agent <agente que decide> --question "…" --option "…" --chosen "…" --why "…"
> --impact alto|medio|bajo`
> Donde este documento dice que se pide aprobación humana incluso en `--auto`, en piloto tampoco se pide: el cambio
> no se aplica y queda `pendiente`, anotado para la persona.

## Paradigm Advisor
- Elige la **opción 1: adoptar el paradigma natural del stack objetivo**.
- `derived_appetite` = `transformational`.

## Curator
- Los ítems DECISIÓN HUMANA se marcan como pendientes en `ambiguity_log.md` y no bloquean el pipeline.
- Ítems 🟡 AL OJÍMETRO → MIGRAR (con la nota "validar en el agente de codificación").
- Ítems 🔴 CACHO y ⚠️ AMBIGUO → DESCARTAR con la nota explícita "autodescartado, requiere revisión".
- **En piloto automático y en etapa autónoma** (`encorelab mode`) no valen las líneas de DECISIÓN HUMANA y de 🔴/⚠️ de
  arriba. Regla única: cada ítem DECISIÓN HUMANA, incluidos los 🔴 CACHO y ⚠️ AMBIGUO, se resuelve con la
  recomendación del Curator y lleva la etiqueta `auto-decidido`; ante la duda, MIGRAR con la nota "validar en el
  agente de codificación". Ninguno queda pendiente y ninguno se descarta en silencio: DESCARTAR solo cuando esa es
  la recomendación, con su justificación en `discard_log.md`. Lo registra el Curator, una decisión por ítem, con
  `encorelab decide add --agent encore-curator` (`--claim <id>` si es un cacho 🔴 del registro de claims; impacto
  `medio`, o `alto` si el cacho es `blocking: true`).

## Strategist
- Adopta la estrategia marcada como **recomendada**.
- Los riesgos `crítico` que dependerían de un owner humano quedan con `owner = "por definir"` en `risk_register.md`.

## Designer
- **Topología (Fase 1)**: acepta la topología moderna propuesta (opción 2). La justificación registrada en `topology_decision.md` es la del propio Designer; en `ambiguity_log.md` queda la etiqueta `auto-decidido` para revisión posterior. Fundamento: `--auto` es para usuarios que quieren el camino recomendado; negarse a decidir detendría el pipeline y violaría el contrato de `--auto`.
- **Arquitectura (Fase 2)**: aprueba la primera propuesta sin iteración.
- Los bounded contexts, eventos y ADRs se aceptan tal como se proponen.

## Screen Translator
- **Modo (Fase 1)**: adopta el modo recomendado por el agente para el par origen→destino detectado (literal para pares textuales; modernizado para cambios de plataforma; híbrido solo con lista explícita, por lo tanto nunca en `--auto`).
- **Generación (Fase 2)**: acepta el `target_screens.md` generado y propaga las deviations como `pendiente`. `--auto` no aprueba deviations por sí solo; quedan en `ambiguity_log.md` como `auto-decidido` para revisión posterior, sin bloquear el handoff (excepción a `--auto`: si una deviation es `tipo=correccion` en modo literal, el agente la rechaza y pide aprobación humana incluso en `--auto`, pues cambiar texto sin aval rompe la expectativa).
- **Captura de golden files**: no se automatiza en `--auto` (el driver del oráculo queda para v2). Solo emite `manifest.yaml` con comandos sugeridos.
- **Legado sin UI**: marca el estado `skipped` automáticamente, sin preguntar.
- **Prerrequisitos de Discovery ausentes** (`_encore_sdd/design-system/` o `_encore_sdd/ui/inventory.md`): crea un `tokens-derived.md` mínimo y construye el inventario solo a partir del código fuente; alerta en `ambiguity_log.md`.

## Inspector
- Usa criterios de paridad derivados directamente del paradigma elegido (ver `parity-coverage-matrix.md` en el agente).
- No negocia con el usuario el criterio de "paridad aceptada".

## Modificaciones manuales detectadas
- Adopta la **opción (a)**: preservar la versión modificada manualmente y abortar la regeneración de ese artefacto. Nunca destruye trabajo humano.

## Aviso obligatorio

Siempre antes de iniciar `--auto`, presenta:

> "⚠️ Modo `--auto` activado. Los defaults de abajo se aplicarán sin pausa para confirmación:
> - Paradigm Advisor: adoptar el paradigma natural del stack (transformacional).
> - Curator: los ítems ⚠️/🔴 serán DESCARTADOS con nota; los 🟡 serán MIGRADOS con nota.
> - Strategist: se adoptará la estrategia recomendada.
> - Designer (topología): se adoptará la topología moderna propuesta (opción 2).
> - Designer (arquitectura): se aceptará la primera propuesta de arquitectura.
> - Screen Translator (modo): adopta el modo recomendado para el par origen→destino. Modo híbrido nunca en `--auto`. En un legado sin UI, estado `skipped`.
> - Screen Translator (generación): las deviations quedan pendientes en `ambiguity_log.md` (no aprobadas). Captura de golden files no automatizada (solo manifiesto).
> - Inspector: criterios de paridad derivados del paradigma sin ajuste interactivo.
>
> El `handoff.md` final destacará todos los ítems autodecididos para revisión posterior.
> ¿Confirmas? (s/N)"

La pregunta final «¿Confirmas? (s/N)» es para el `--auto` que pide la persona en paso a paso. Cuando `encorelab mode` dice `etapa` o `piloto`, el aviso se imprime sin esa línea y el pipeline comienza.
En ese caso la línea del Curator del aviso dice: «Curator: los ítems DECISIÓN HUMANA, ⚠️ y 🔴 se resuelven con la
recomendación del Curator (ante la duda, MIGRAR con nota); los 🟡 serán MIGRADOS con nota».
