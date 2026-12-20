# Plan de construcción (contrato con /encorebuild)

| # | Paquete | Claims | Acepta | Riesgo |
|---|---|---|---|---|
| 1 | contrato-cli | C-proyecto-001 | `python3 -m shop` responde JSON a las 4 operaciones | bajo |
| 2 | cotizacion | C-pricing-001…009 | escenarios P-001…P-016 en verde contra el legado y el nuevo | alto (redondeo) |
| 3 | pedidos-y-rut | C-orders-001…006, C-customers-001…002 | escenarios de validación, estados y RUT en verde | medio |

Laguna ⛔ C-orders-008 (quién aprueba sobre 1.000.000): decisión del usuario, **replicar tal cual** y abrir
mejora para el ciclo 2 (`/encoreloop evolve`).
