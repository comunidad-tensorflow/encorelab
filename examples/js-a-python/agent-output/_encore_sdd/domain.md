# Dominio

> Escrito por `encore-detective`. Sin historial git disponible: todo el porqué sale del código y sus comentarios.

## Glosario

| Término | Definición | Claims |
|---|---|---|
| Neto | Subtotal menos descuento; base del IVA y del umbral de despacho | C-pricing-001, C-pricing-006 |
| Tramo | Rango de subtotal que fija el descuento base | C-pricing-002 |
| Mayorista | Tipo de cliente con 3 pp extra de descuento | C-pricing-003 |
| BIENVENIDA | Cupón de primera compra, 10 %, no acumulable | C-pricing-005 |
| RM | Región Metropolitana; tiene umbral y tarifa de despacho propios | C-pricing-006 |
| Pendiente de aprobación | Pedido sobre 1.000.000 CLP sin aprobador | C-orders-005, C-orders-008 |

## Máquina de estados del pedido (C-orders-006)

```mermaid
stateDiagram-v2
    [*] --> draft
    [*] --> placed: place() ≤ 1.000.000 o aprobado
    [*] --> pending_approval: place() > 1.000.000 sin approved_by
    draft --> placed
    draft --> cancelled
    placed --> paid
    placed --> cancelled
    pending_approval --> placed
    pending_approval --> cancelled
    paid --> shipped
    shipped --> [*]
    cancelled --> [*]
```

## Lo que el código no responde

- **Quién aprueba** (C-orders-008, ⛔ bloqueante): `approved_by` acepta cualquier texto. Reimplementarlo tal cual es
  reproducir un agujero de control.
- **IVA del despacho** (C-pricing-010): el despacho se suma fuera del IVA; puede ser una decisión tributaria o un error.
- **Notificación de despacho** (C-orders-007): TODO desde 2019.
