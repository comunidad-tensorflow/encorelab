# Defaults de `--auto`

Cuando el usuario invoca `/encore-migrate --auto`, el orquestador salta las pausas humanas y aplica estos defaults. Antes de iniciar, el aviso al usuario lista cada uno de ellos. Cada ítem autoaplicado se registra en `ambiguity_log.md` con la etiqueta `auto-decidido` para revisión posterior.

## Paradigm Advisor
- Elige la **opción 1: adoptar el paradigma natural del stack objetivo**.
- `derived_appetite` = `transformational`.

## Curator
- Los ítems DECISIÓN HUMANA se marcan como pendientes en `ambiguity_log.md` y no bloquean el pipeline.
- Ítems 🟡 AL OJÍMETRO → MIGRAR (con la nota "validar en el agente de codificación").
- Ítems 🔴 CACHO y ⚠️ AMBIGUO → DESCARTAR con la nota explícita "autodescartado, requiere revisión".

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
- **Captura de golden files**: no se automatiza en `--auto` (el driver del oráculo es OQ-02). Solo emite `manifest.yaml` con comandos sugeridos.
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
