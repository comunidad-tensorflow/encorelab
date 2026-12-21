# Schema del bug.md (schema_version: 1)

Contrato compartido por todos los comandos del Equipo EncoreLab Bugs. El `bug.md` es la source of truth;
todo lo que está en `generated/` es proyección. Las referencias entre documentos usan siempre el ID canónico, nunca una ruta.

## Front matter

```yaml
---
schema_version: 1
id: BUG-20260715-A7K3        # BUG-<YYYYMMDD>-<4 chars base32>, inmutable, merge-safe
display_number: 7            # apodo humano; los comandos aceptan ID o display_number
title: Descuento aplicado dos veces al cerrar el pedido
status: open                 # open | active | resolved (la carpeta NUNCA lleva el status)
phase: triaging              # triaging | mitigating | reproducing | diagnosing | planning |
                             # testing | patching | delivering | observing | awaiting-human
severity: high               # critical | high | medium | low  (tamaño del daño)
priority: P1                 # P0 | P1 | P2 | P3               (urgencia de corrección)
created: 2026-07-15
updated: 2026-07-15

origin:
  type: manual-report        # manual-report | github-issue | gitlab-issue | ci-failure |
                             # telemetry | alert | support | customer | security-advisory |
                             # inspection | other
  external_ref: null         # {provider, id} cuando exista

area: ventas                 # valores de taxonomy.yaml o unclassified
module: checkout
feature: descuento
labels: []                   # ej.: spec-gap, financiero

visibility: normal           # normal | internal | restricted (seguridad: fuera de las vistas públicas)
security_suspected: false

reproduction:
  classification: deterministic   # deterministic | intermittent | environment-dependent |
                                  # not-reproduced | unknown
  rate: "10/10"                   # intentos con falla / intentos
  suspected_triggers: []          # para intermitentes

blocking: []                 # condiciones que traban el bug; is_blocked se DERIVA, nunca es status
# - kind: bug
#   target: BUG-20260701-Q2R8
# - kind: external
#   reason: "Esperando credenciales del proveedor"
#   since: 2026-07-15

relationships: []            # aristas canónicas, grabadas UNA sola vez; las inversas se derivan en las vistas
# - bug: BUG-20260701-Q2R8
#   type: caused-by          # direccionales: caused-by, blocked-by, duplicate-of, regression-of
#   state: proposed          # proposed | supported | confirmed | rejected
#   evidence: []             # obligatorio para state >= supported
# tipos simétricos: related-to, conflicts-with
# prohibido: autorrelación, ID inexistente, ciclo de duplicate-of

traceability:
  specs: []                  # locators "ruta#ancla" en la spec EFECTIVA (original + adendos vigentes)
  affected_code: []          # dónde el bug APARECE
  root_cause: null           # dónde el bug NACIÓ, con estado epistemológico (lo completa el fix):
  # root_cause:
  #   state: hypothesized    # hypothesized | supported | confirmed | rejected
  #   hypothesis: "..."
  #   causal_path: []
  #   evidence: [{ref, observation}]
  #   code_refs: [{file, symbol, commit}]
  reproduction_tests: []     # prueban que el defecto reportado aparece
  regression_tests: []       # protegen lo que no puede volver a romperse (conceptos DISTINTOS)

spec_verdict: null           # spec-correcta | spec-desactualizada | spec-gap (decisión HUMANA registrada; en piloto, veredicto por revisar: ver encore-debugger-fix paso 8)

change_set: []               # cambios correctivos tipados (lo completa el fix)
# - id: CHG-001
#   kind: test | code | configuration | migration | data-repair | dependency | infrastructure |
#         feature-flag | api-contract | cache | observability | specification | documentation | other
#   artifact: ruta
#   purpose: frase corta
#   diff: fix/CHG-001.diff

closure:
  policy: local-software     # local-software | package | production-service (del README del registro)
  satisfied: false
resolution_kind: null        # fixed | duplicate | invalid | cannot-reproduce | spec-only |
                             # instrumentation-required
---
```

Bloques opcionales (solo cuando el contexto existe): `express: true` (bug registrado por la ruta
exprés de `/encore-debugger`; activa el modo exprés del fix), `mitigation` (kind, applied_at, temporary),
`data_impact` / `data_repair` (código curado no es sistema curado), `regression_analysis`
(last_known_good, first_known_bad, bisect, culprit_commit), `versions` / `backports`,
`ownership` (inferido de CODEOWNERS, nunca inventado; sin evidencia usa unclassified),
`delivery` (branch, PR, CI, merge), `post_fix_observation`, `change_risk`
(classification baja|media|alta + motivos).

## Cuerpo (secciones en orden)

Los nombres de sección en inglés son identificadores fijos del formato; no los traduzcas.

1. `# <título>`
2. `## Summary`
3. `## Expected Behavior` (citando la spec efectiva; si es spec-gap, decirlo explícitamente)
4. `## Actual Behavior`
5. `## Steps to Reproduce`
6. `## Evidence` (rutas relativas a la carpeta del bug, ej.: `evidence/fechamento.log`)
7. `## Suspected Area`
8. `## Acceptance Criteria`
9. `## Traceability` (espejo legible del bloque YAML)
10. `## Resolution` (la completa el fix: root cause, veredicto de spec aprobado, resolution_kind,
    tabla del change set, diffs de código y spec JUNTOS, pruebas de reproducción y regresión)
11. `## Agent Notes` (restricciones para quien vaya a corregir; propuestas de taxonomía)

## Candado de cierre (DONE.md)

Cuando se satisface la closure policy, el fix graba `DONE.md` en la carpeta del bug (fecha, `resolution_kind`
y el aviso de solo lectura). Una carpeta con `DONE.md` es INTOCABLE para cualquier agente: reabrir exige que el
usuario quite el candado, o un bug nuevo con `regression-of`.

## Invariantes (el /encore-debugger-graph los valida y SE DETIENE con error, nunca repara en silencio)

- `status: resolved` exige `resolution_kind` completo y `closure.satisfied: true`
- `DONE.md` sin `status: resolved`, o `resolved` + `closure.satisfied` sin `DONE.md`, es una inconsistencia
- `resolution_kind: fixed` exige `root_cause.state: confirmed`, `regression_tests` no vacío y `spec_verdict` completo
- ID duplicado, referencia a un ID inexistente, autorrelación y ciclo de `duplicate-of` son errores
- Una relación `proposed` nunca entra en la priorización automática ni en el impact score
