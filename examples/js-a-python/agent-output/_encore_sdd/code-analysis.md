# Análisis de código

> Escrito por `encore-archaeologist`. Las afirmaciones con su evidencia están en `claims/encore-archaeologist.jsonl`;
> las tablas por unidad las genera `encorelab render` en `units/`.

## pricing

**Propósito.** Calcula la cotización de un pedido: subtotal, descuento, neto, IVA, despacho y total, en CLP enteros.

**Archivos.** `src/pricing/pricing.js` (49 líneas, sin dependencias).

**Algoritmo de `quote`** (C-pricing-009):
1. Subtotal = Σ precio × cantidad.
2. Tasa de descuento: primer tramo que aplica (10 % ≥ 500.000; 5 % ≥ 100.000) (C-pricing-002), +3 pp si es mayorista
   (C-pricing-003), cupón BIENVENIDA solo en la primera compra y por máximo, no por suma (C-pricing-005), tope 15 % (C-pricing-004).
3. Descuento = **Math.round**(subtotal × tasa) (C-pricing-007). Neto = subtotal − descuento.
4. IVA = **Math.round**(neto × 0,19) (C-pricing-001, C-pricing-007).
5. Despacho según neto y región (C-pricing-006). Total = neto + IVA + despacho (C-pricing-008).

**Riesgo para una migración:** `Math.round` redondea las mitades hacia arriba. Lenguajes con redondeo bancario por
defecto (Python `round`, C# `Math.Round`, `BigDecimal.HALF_EVEN`) producen un peso menos en los casos `,5`.

## customers

**Propósito.** Validar RUT chileno. `src/customers/rut.js`.
Limpieza de formato (C-customers-002) y dígito verificador módulo 11 (C-customers-001).

## orders

**Propósito.** Validar y crear pedidos, y controlar sus transiciones de estado. `src/orders/orders.js`, depende de
`pricing` y `customers`.

- `validate`: ítems no vacíos (C-orders-001), cantidad entera 1–999 (C-orders-002), precio > 0 (C-orders-003), RUT válido
  (C-orders-004). El primer error encontrado es el que se devuelve.
- `place`: cotiza y decide `placed` o `pending_approval` según el límite de 1.000.000 (C-orders-005).
- `transition`: tabla de transiciones fija (C-orders-006).
