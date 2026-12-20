---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: target_domain_model
producedBy: designer
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Target Domain Model

> Modelo de dominio del sistema nuevo. Trazabilidad explícita hacia el legado (en `_encore_sdd/domain.md` o equivalente).

## Aggregates

### AGG-Pedido
- **Aggregate root**: Pedido
- **Invariantes**:
  - <invariante 1>
  - <invariante 2>
- **Comandos aceptados**: <lista>
- **Eventos publicados** (si el paradigma es event-driven): <lista>
- **Origen en el legado**: <ref a `domain.md` o equivalente>

<repetir por aggregate>

## Entidades

| Entidad | Aggregate dueño | Atributos principales | Origen en el legado |
|---|---|---|---|
| <nombre> | <agg> | <lista resumida> | <ref> |

## Value objects

| Value object | Atributos | Validaciones | Origen |
|---|---|---|---|
| <nombre> | <lista> | <reglas> | <ref> |

## Eventos de dominio
> Sección obligatoria si el paradigma es event-driven o híbrido.

| Evento | Publicado por | Consumido por | Schema (resumido) |
|---|---|---|---|
| <PedidoCriado> | AGG-Pedido | Pagamento, Estoque | <campos> |

## Reglas de dominio
> Mapeo de las reglas provenientes de `target_business_rules.md` (solo las MIGRAR) hacia los aggregates / servicios donde viven ahora.

| Regla (ID) | Lugar en el dominio nuevo | Origen (target_business_rules.md) |
|---|---|---|
| BR-MIGRAR-001 | AGG-Pedido.invariante <nombre> | BR-MIGRAR-001 |

## Trazabilidad hacia el legado

| Elemento nuevo | Origen en el legado | Tipo de mapeo |
|---|---|---|
| AGG-Pedido | `domain.md § Pedido` + `sdd/orders.md` | fusionado |
| <nuevo> | <ref> | 1 a 1 / fusionado / dividido / nuevo |

## Notas
<Observaciones de modelado adicionales.>
