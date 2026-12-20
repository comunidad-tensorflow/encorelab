# pricing — Requisitos

## Visión general

Cotiza un pedido en CLP enteros: descuento por tramo y tipo de cliente, cupón de primera compra, IVA 19 % sobre el neto
y despacho por región. Es el núcleo de dinero del sistema; cualquier diferencia de un peso es un defecto.

## Requisitos funcionales

| ID | Requisito | MoSCoW | Criterio de aceptación | Claims |
|---|---|---|---|---|
| RF-01 | Calcular subtotal, descuento, neto, IVA, despacho y total | Must | Mismos siete campos que el legado | C-pricing-009, C-pricing-008 |
| RF-02 | Descuento por tramo, extra mayorista y tope | Must | P-001, P-002 | C-pricing-002, C-pricing-003, C-pricing-004 |
| RF-03 | Cupón BIENVENIDA no acumulable, solo primera compra | Should | P-003, P-004, P-005 | C-pricing-005 |
| RF-04 | Despacho por región y umbral | Must | P-006, P-007, P-008 | C-pricing-006 |
| RF-05 | Redondeo de mitades hacia arriba en descuento e IVA | Must | P-009, P-010 | C-pricing-007 |

## Criterios de aceptación

```gherkin
Escenario: tramo de 5 % e IVA sobre el neto
  Dado un pedido de 2 unidades a 50.000 CLP de un cliente minorista con compras previas
  Cuando se cotiza
  Entonces el descuento es 5.000, el neto 95.000, el IVA 18.050 y el total 113.050
  # claims: C-pricing-001, C-pricing-002, C-pricing-008

Escenario: el cupón no se suma al descuento de mayorista
  Dado un mayorista en su primera compra con subtotal 800.000 y cupón BIENVENIDA
  Cuando se cotiza
  Entonces la tasa es 13 % (no 23 %)
  # claims: C-pricing-005

Escenario: mitad de peso redondea hacia arriba
  Dado un subtotal de 109.890 con 5 % de descuento (5.494,5)
  Cuando se cotiza
  Entonces el descuento es 5.495
  # claims: C-pricing-007
```

## Requisitos no funcionales

Sin evidencia de requisitos de rendimiento o disponibilidad en el código.
