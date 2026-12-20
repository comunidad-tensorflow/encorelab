# Plan de construcción (contrato con /encorebuild)

| # | Paquete | Claims | Acepta | Riesgo |
|---|---|---|---|---|
| 1 | contrato-y-modelo | C-inventario-001, 002, 022 | `python3 -m gilded_rose` responde JSON; Item sin cambios; misma lista y objetos | bajo |
| 2 | reglas-por-tipo | C-inventario-003…011, 013, 014 | escenarios de reglas y grilla de bordes en verde en ambos lados | alto (orden del día) |
| 3 | golden-master | C-proyecto-003, C-inventario-012, 024 | 30 días del fixture idénticos; casos fuera de rango replicados | medio |

Fuera de alcance: Conjured (C-inventario-017, ciclo 2, propuesta P-006).

## Ciclo 2 (encore) · Conjured

| # | Paquete | Claims | Acepta | Riesgo |
|---|---|---|---|---|
| 4 | conjured | C-inventario-017, C-inventario-026 | P-021…P-024 en verde (solo Python); P-014 y P-020 siguen verdes contra el legado; el resto en ambos lados | medio |

Cambio intencional: P-014 (Conjured como normal) y P-020 (golden master con Conjured) quedan solo para el legado;
P-025 es el golden master sin Conjured en ambos lados.
