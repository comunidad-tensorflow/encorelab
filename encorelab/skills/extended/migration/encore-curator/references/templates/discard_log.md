---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: discard_log
producedBy: curator
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Discard Log

> Registro completo de lo que se descartó de la migración y por qué. Cada ítem tiene trazabilidad hasta su origen en el legado.

## Ítems descartados

### BR-DESCARTAR-001
- **Origen**: `_encore_sdd/<unit>/{requirements,design}.md` § <sección>
- **Descripción**: <regla o comportamiento descartado>
- **Justificación**: <texto>
- **Vinculado a paradigma**: sí | no
  - Si es sí: <qué paradigma y cómo el paradigma destino absorbe el caso>
- **Reposición en el sistema nuevo**: <none | sustituido por X>
- **Riesgo de descartar**: bajo | medio | alto, con nota explicativa

<repetir por ítem>

## Ítems descartados por cambio de paradigma (subsección dedicada)

> Lista solo los ítems con `Vinculado a paradigma = sí`. Auditoría explícita para el agente de codificación.

| ID | Origen | Paradigma legado | Sustituto en el paradigma destino |
|---|---|---|---|
| BR-DESCARTAR-XXX | <ref> | <ej: lock pesimista síncrono> | <ej: idempotencia vía event ID> |

## Notas
<Observaciones finales del Curator sobre el conjunto descartado.>
