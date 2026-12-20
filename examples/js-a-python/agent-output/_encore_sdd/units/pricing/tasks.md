# pricing — Tareas de reimplementación

| ID | Tarea | Depende de | Origen en el legado | Hecho cuando | Claims |
|---|---|---|---|---|---|
| T-01 | Constantes de negocio (IVA, tramos, extra, tope, cupones, tarifas) | — | `src/pricing/pricing.js:2-13` | valores idénticos | C-pricing-001…006 |
| T-02 | Función de redondeo mitad-hacia-arriba (no usar el redondeo por defecto del lenguaje) | — | `pricing.js:41-43` | P-009 y P-010 pasan | C-pricing-007 |
| T-03 | `subtotal` y `discount_rate` | T-01 | `pricing.js:15-30` | P-001…P-005 pasan | C-pricing-002…005, C-pricing-009 |
| T-04 | `shipping` | T-01 | `pricing.js:32-36` | P-006…P-008 pasan | C-pricing-006 |
| T-05 | `quote` con el mismo orden de cálculo | T-02, T-03, T-04 | `pricing.js:38-46` | P-001…P-010 pasan | C-pricing-008, C-pricing-009 |
