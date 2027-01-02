---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: ambiguity_log
producedBy: orchestrator
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Ambiguity Log

> Consolidación de todos los ítems ⚠️ AMBIGUO o pendientes detectados por los agentes a lo largo del pipeline.
> Estado final esperado cuando el pipeline concluye: ningún ítem PENDIENTE.

## Resumen
- Total de ítems: <N>
- PENDIENTES: <n>
- RESUELTOS CON DECISIÓN HUMANA: <n>
- DERIVADOS A CODIFICACIÓN: <n>

## Ítems

### AMB-001
- **Descripción**: <texto>
- **Detectado por**: paradigm_advisor | curator | strategist | designer | screen_translator | inspector
- **Origen**: <referencia al artefacto y sección>
- **Estado**: PENDIENTE | RESUELTO CON DECISIÓN HUMANA | DERIVADO A CODIFICACIÓN
- **Decisión tomada** (si existe):
  - **Elección**: <texto>
  - **Decisor**: <nombre>
  - **Cuándo**: <ISO-8601>
  - **Justificación**: <texto>

<repetir por ítem>

## Ítems derivados a codificación
> Lista solo los ítems con estado `DERIVADO A CODIFICACIÓN`. Aparecen destacados en `handoff.md`.

- AMB-XXX: <descripción corta>

## Notas
<Observaciones finales del orquestador.>
