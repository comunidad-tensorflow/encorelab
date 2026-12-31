---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: pending_decisions
producedBy: orchestrator
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

# Pending Decisions

> Archivo transitorio usado durante las pausas humanas. Cada ítem describe una decisión abierta con contexto y opciones.
> Después de que el usuario responda, el ítem se mueve a `ambiguity_log.md` (o al artefacto dueño de la decisión) y este archivo puede borrarse.

## Decisiones abiertas

### PD-001
- **Agente que la solicitó**: paradigm_advisor | curator | strategist | designer | screen_translator | inspector
- **Tema**: <título corto>
- **Contexto**:
  <texto que explica por qué esta decisión es necesaria aquí>
- **Opciones**:
  1. <opción 1>
  2. <opción 2>
  3. <opción 3>
- **Default propuesto** (usado en `--auto`): <número de opción>
- **Impacto si se decide mal**: <texto>
- **Dónde se grabará la decisión**: <ej.: `paradigm_decision.md § Decisión del usuario`>

<repetir por decisión>

## Cómo responder

- En el chat: respondiendo directamente al agente con el número de la opción y la justificación.
- En archivo: editando este `pending_decisions.md`, agregando un campo `Respuesta:` en cada ítem.
