# Arquitectura objetivo · pedidos en Python

Decisión del usuario (ADR-001): **Python 3, biblioteca estándar**, mismo contrato CLI JSON. Estrategia: **Parallel Run**
(ambos lados responden a los mismos escenarios hasta que la paridad es 100 %).

```mermaid
flowchart LR
  stdin[(JSON stdin)] --> main[shop.__main__]
  main --> pricing[shop.pricing]
  main --> orders[shop.orders]
  main --> rut[shop.rut]
  orders --> pricing
  orders --> rut
  main --> stdout[(JSON stdout)]
```

| Unidad legado | Módulo nuevo | Claims que porta |
|---|---|---|
| `src/pricing/pricing.js` | `shop/pricing.py` | C-pricing-001…009 |
| `src/customers/rut.js` | `shop/rut.py` | C-customers-001, 002 |
| `src/orders/orders.js` | `shop/orders.py` | C-orders-001…006 |
| `cli.js` | `shop/__main__.py` | C-proyecto-001 |

Riesgo principal: el redondeo (C-pricing-007). `round()` de Python redondea al par; se usa `floor(x + 0.5)`.
