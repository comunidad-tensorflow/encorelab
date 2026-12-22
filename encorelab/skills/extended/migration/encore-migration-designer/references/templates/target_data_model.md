---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: target_data_model
producedBy: designer
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Target Data Model

> Modelo de datos del sistema nuevo. Schema, relaciones y restricciones.

## Visión general
<Texto corto: tipo de base de datos principal, división por bounded context, roles (OLTP / OLAP / event store).>

## Entidades de datos

| Entidad | Tabla / colección | Aggregate dueño | PK | Bounded context |
|---|---|---|---|---|
| <nombre> | <ref> | <AGG> | <campo> | <BC> |

## Schema (DDL o equivalente)

```sql
-- Reemplazar por el DDL real del sistema objetivo.
CREATE TABLE pedidos (
    id UUID PRIMARY KEY,
    cliente_id UUID NOT NULL,
    status TEXT NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

## Relaciones

| Origen | Destino | Cardinalidad | Integridad | Notas |
|---|---|---|---|---|
| pedidos.cliente_id | clientes.id | N:1 | FK ON DELETE RESTRICT | |

## Restricciones

- **Unicidad**: <lista>
- **Integridad referencial**: <activada / desactivada y por qué>
- **Particionamiento / sharding** (si aplica): <descripción>
- **Índices críticos**: <lista>

## Consideraciones específicas del paradigma objetivo

> Sección dedicada cuando el paradigma objetivo es event-driven, funcional u otro con implicación directa en el modelo de datos.

- <ej.: event-driven → tabla de outbox para garantizar at-least-once>
- <ej.: event sourcing → store de eventos como fuente de verdad, proyecciones derivadas>
- <ej.: inmutabilidad → eventos / snapshots inmutables, sin updates>

## Origen en el legado

| Tabla / colección nueva | Origen en el legado | Transformación |
|---|---|---|
| pedidos | `<schema legado>.tb_pedidos` | renombrado + tipos normalizados |

## Notas
<Observaciones adicionales sobre el modelo de datos.>
