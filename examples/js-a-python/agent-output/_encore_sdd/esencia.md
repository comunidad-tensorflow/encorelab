# Esencia del sistema · tienda (legado JavaScript)

> Escrito por `encore-writer`. Cada afirmación cita su claim; lo que no tiene claim no va aquí.

**Propósito.** Cotizar y registrar pedidos de una tienda chilena con las reglas tributarias y comerciales del negocio:
IVA, descuentos por tramo y tipo de cliente, despacho por región y aprobación de pedidos grandes (C-pricing-009,
C-orders-005).

**Para quién.** Otros sistemas o personas que llaman al CLI con una petición JSON (C-proyecto-001). No se sabe si
existen otros consumidores (C-proyecto-004, 🔴).

## Capacidades centrales

| Capacidad | Regla principal | Claims |
|---|---|---|
| Cotizar | Neto = subtotal − descuento; IVA 19 % sobre el neto; despacho fuera del IVA | C-pricing-001, C-pricing-008 |
| Descontar | Tramos 5 % y 10 %, +3 pp mayorista, tope 15 %, cupón BIENVENIDA no acumulable | C-pricing-002 a C-pricing-005 |
| Despachar | Gratis desde 50.000 (30.000 en RM); si no, 4.990 RM o 7.990 regiones | C-pricing-006 |
| Registrar pedido | Validaciones en orden (ítems, cantidad, precio, RUT) y aprobación sobre 1.000.000 | C-orders-001 a C-orders-005 |
| Validar RUT | Módulo 11 con limpieza previa | C-customers-001, C-customers-002 |
| Ciclo del pedido | Máquina de estados draft → placed → paid → shipped | C-orders-006 |

## Datos que maneja

Pedidos (ítems, montos en CLP enteros, C-pricing-011) y el **RUT del cliente**, un dato personal: El Sereno debe
revisarlo (C-orders-004).

## Decisiones fundadoras y lo que se conserva

- Montos enteros en CLP y redondeo con las mitades hacia arriba, no bancario (C-pricing-007, C-pricing-011).
- CLI JSON por stdin/stdout sin dependencias (C-proyecto-001, C-proyecto-002).
- **Se conserva** todo el comportamiento de precios y estados: la ruta es `shift` (paridad obligatoria).
- **Se puede mejorar**: reglas fijas en el código (C-proyecto-006), tope de descuento que nunca actúa (C-pricing-012) y
  la aprobación sin validar quién aprueba (C-orders-008, ⛔).

## Lo que no hace

No notifica despachos (C-orders-007, pendiente desde 2019) ni tiene pruebas automatizadas (C-proyecto-003).
