---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: migration_brief
producedBy: orchestrator
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Migration Brief

> Documento de criterios de migración recogidos en entrevista al inicio de `/encore-migrate`.
> Lo consumen los seis agentes del Equipo de Migración. No pregunta el paradigma (responsabilidad del Paradigm Advisor) ni el apetito (derivado en `paradigm_decision.md`).

## Objetivo de la migración
<¿Por qué existe esta migración? Qué cambia en el negocio si ocurre o no.>

## Métricas de éxito
- <métrica 1, con objetivo numérico o cualitativo claro>
- <métrica 2>
- <métrica 3>

## Restricciones
- **Plazo**: <fecha o ventana>
- **Presupuesto**: <rango, equipo, contratación involucrada>
- **Técnicas**: <APIs externas que no pueden cambiar, contratos, reglas regulatorias>
- **Operativas**: <ventanas de mantenimiento, SLAs durante la migración>

## Factores de riesgo conocidos
- <riesgo 1: descripción corta>
- <riesgo 2>

## Stakeholders
| Nombre / rol | Responsabilidad en la migración |
|---|---|
| <nombre> | <responsabilidad> |

## Stack destino
- **Lenguaje**: <ej: Node.js 20>
- **Framework**: <ej: Fastify>
- **Base de datos**: <ej: PostgreSQL 16>
- **Mensajería** (si existe): <ej: SQS, Kafka, none>
- **Infra**: <ej: AWS Lambda, Kubernetes, on-premise>
- **Otros componentes relevantes**: <cache, observabilidad, gateway>

## Alcance declarado
- **Incluido**: <módulos del legado que entran>
- **Excluido**: <módulos que quedan fuera o se descontinuarán>

## Notas libres
<Cualquier contexto que el usuario quiera dejar registrado para que lo lean los agentes.>
