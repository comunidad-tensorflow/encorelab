# Schema de la oportunidad y de la transformación

Contrato mínimo de los artefactos que escribe el equipo Code Quality. Front matter YAML + cuerpo en Markdown. Escritura atómica (tempfile + rename, UTF-8 sin BOM).

## opportunities/<id>.md

```yaml
---
schema_version: 1
id: OPP-<YYYYMMDD>-<sufijo>          # sufijo: 4 chars base32 del hash de título+fecha
display_number: <n>                  # apodo humano global, el mayor existente + 1
context: <slug-del-contexto>
verb: restructure | modularize | decouple | optimize | simplify | standardize | prune
title: <frase corta>
target:
  files: [<ruta>, ...]
  symbol: <opcional: función/clase/módulo>
smell: <code smell o motivo objetivo>
roi:
  confidence: green | yellow | red    # 🟢 cubierto y comprendido | 🟡 parcial | 🔴 sin prueba
  impact: <por qué vale la pena: hotpath, acoplamiento, riesgo, claridad>
  cost: low | medium | high
  est_return: <retorno esperado en una frase>
state: proposed | approved | applied | reverted | declined
traceability:
  soul: [<locator en esencia.md>, ...]   # reglas/decisiones del alma que tocan el objetivo
  specs: [<ruta#ancla>, ...]          # secciones de spec confirmadas relacionadas
---

<descripción de la oportunidad, con el antes observado y la transformación propuesta>
```

## transformations/OPP-.../transformation.md

```yaml
---
schema_version: 1
id: OPP-<...>
verb: <el mismo de la oportunidad>
state: applied | reverted
safety_net:
  kind: existing | characterization | none
  green_before: true | false
  green_after: true | false
preservation:
  method: tests | equivalence-proof | death-proof | pattern-only
  evidence: [<ruta relativa>, ...]
measurement:                          # obligatorio para optimize/decouple/simplify
  before: <complejidad/acoplamiento/tiempo antes>
  after: <después>
change_set:
  - chg: CHG-001
    file: <ruta>
    purpose: <qué cambia>
approval:
  by: user | piloto                   # piloto: la aplicó el piloto automático; el cuerpo cita su D-00N
  at: <ISO 8601>
reversible_via: [CHG-001.diff, ...]
---

<qué se hizo, por etapa, con enlaces relativos a las evidencias>
```

## Reglas

- El `soul` y las `specs` confirmadas que tocan el objetivo se consultan siempre. Una regla de negocio confirmada nunca se hiere ni se trata como código muerto.
- Los estados son monotónicos en el sentido de auditoría: `declined` y `reverted` preservan el historial, nunca borran el registro.
- `prune` solo marca `state: applied` con `preservation.method: death-proof` y la prueba adjunta. Un huérfano sospechoso queda `proposed` con `promoted_to: null`.
