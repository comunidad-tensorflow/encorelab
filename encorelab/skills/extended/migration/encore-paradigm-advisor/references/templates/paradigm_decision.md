---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: paradigm_decision
producedBy: paradigm_advisor
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

# Paradigm Decision

> Decisión consciente sobre cómo tratar el cambio (o la ausencia de cambio) de paradigma entre el legado y el stack objetivo.
> Este artefacto es de lectura obligatoria, primero para cualquier agente posterior y para el agente de codificación.

## Paradigma del legado detectado
- **Paradigma principal**: <procedural | OO clásico | OO con DI | funcional | event-driven | actor model | dataflow | híbrido: ...>
- **Confianza**: 🟢 FIRME | 🟡 AL OJÍMETRO | 🔴 CACHO | ⚠️ AMBIGUO
- **Evidencias**:
  - <evidencia 1, con referencia a un artefacto de `_encore_sdd/`>
  - <evidencia 2>
- **Variaciones observadas** (si es híbrido):
  - <componente A: paradigma X, evidencia>
  - <componente B: paradigma Y, evidencia>

## Stack objetivo declarado
- Lenguaje: <de migration_brief.md>
- Framework: <de migration_brief.md>
- Infra: <de migration_brief.md>

## Paradigma natural inferido
- **Paradigma**: <inferido vía paradigm_catalog>
- **Justificación**: <por qué ese stack tiene ese paradigma natural>
- **Alternativas viables**: <ej.: OO con DI también es viable en Node, con costo X>

## Gap identificado
- **Severidad**: alto | medio | bajo | ninguno
- **Implicaciones concretas** (no en abstracto; con ejemplo del propio sistema legado):
  - <implicación 1, citando la regla/flujo del legado afectado>
  - <implicación 2>
  - <implicación 3>
  - <implicación 4>

## Opciones presentadas al usuario
1. **Adoptar el paradigma natural del stack** (transformacional)
   - Consecuencias: <lista>
2. **Forzar un paradigma similar al del legado** (conservador)
   - Consecuencias: <lista>
3. **Híbrido** (equilibrado)
   - Consecuencias: <lista>

## Decisión del usuario
- **Elección**: <1 | 2 | 3>
- **Justificación del usuario**: <texto libre>
- **Decidido el**: <ISO-8601>

## Apetito derivado
- `derived_appetite`: conservative | balanced | transformational

## Implicaciones pendientes para los próximos agentes
| Agente | Implicación | Cómo honrarla |
|---|---|---|
| Curator | <implicación> | <acción esperada> |
| Strategist | <implicación> | <acción esperada> |
| Designer | <implicación> | <acción esperada> |
| Inspector | <implicación> | <acción esperada> |

## Notas
<Cualquier punto adicional que el agente de codificación necesite saber sobre el paradigma objetivo.>
