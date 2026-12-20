---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: risk_register
producedBy: strategist
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Risk Register

> Registro de riesgos de la migración con probabilidad, impacto, mitigación y responsable.

## Riesgos

### RISK-001
- **Descripción**: <texto>
- **Categoría**: técnico | operacional | organizacional | regulatorio | financiero
- **Probabilidad**: baja | media | alta
- **Impacto**: bajo | medio | alto | crítico
- **Severidad combinada**: <calculada a partir de los dos anteriores>
- **Trigger / señal de alerta**: <qué indicaría que el riesgo se está materializando>
- **Mitigación**: <acciones concretas>
- **Plan de contingencia**: <si la mitigación falla>
- **Owner**: <nombre / rol>
- **Estado**: abierto | mitigando | aceptado | cerrado

<repetir por riesgo>

## Resumen por severidad

| Severidad | Cantidad | IDs |
|---|---|---|
| Crítica | | |
| Alta | | |
| Media | | |
| Baja | | |

## Riesgos relacionados con el paradigma destino

> Subsección dedicada cuando hay cambio de paradigma. Listar solo los riesgos cuyo origen directo es el gap registrado en `paradigm_decision.md`.

- <RISK-XXX: descripción>
