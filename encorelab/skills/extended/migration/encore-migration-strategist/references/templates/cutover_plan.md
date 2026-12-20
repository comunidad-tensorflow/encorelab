---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: cutover_plan
producedBy: strategist
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Cutover Plan

> Plan de corte del legado al sistema nuevo, alineado con la estrategia elegida en `migration_strategy.md`.

## Estrategia base
- **Estrategia confirmada**: <referencia a migration_strategy.md>

## Prerrequisitos
- [ ] <prerrequisito 1: ej. paridad de comportamiento ≥ X% durante N días>
- [ ] <prerrequisito 2>
- [ ] <prerrequisito 3>

## Ventana de cutover
- **Fecha objetivo**: <ISO-8601 o ventana>
- **Duración estimada**: <horas>
- **Ambiente afectado**: <producción / staging / otro>
- **Comunicación previa**: <stakeholders avisados, plazo>

## Pasos del cutover

| # | Paso | Owner | Duración | ¿Reversible? |
|---|---|---|---|---|
| 1 | <ej: congelar escrituras en el legado> | | | |
| 2 | <ej: ETL final de los datos> | | | |
| 3 | <ej: enrutamiento DNS> | | | |
| 4 | <ej: smoke tests en el nuevo> | | | |

## Plan de rollback
- **Criterios de activación**: <cuándo se decide el rollback>
- **Pasos**:
  1. <paso>
  2. <paso>
- **Tiempo máximo aceptable hasta el rollback**: <minutos / horas>
- **Owner del rollback**: <nombre / rol>

## Criterios de go / no-go
- **Go**:
  - <criterio 1>
  - <criterio 2>
- **No-go**:
  - <criterio 1>
  - <criterio 2>

## Post-cutover
- [ ] Monitoreo extendido por <período>
- [ ] Validación de paridad según `parity_specs.md`
- [ ] Decommission del legado en <fecha>

## Notas
<Observaciones adicionales.>
