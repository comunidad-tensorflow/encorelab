# Migración · Parallel Run

1. Adaptador de prueba del legado en `_encore_sdd/migration/adapters/legacy.js` (no toca `src/`).
2. Escenarios de paridad: reglas por claim (escritos desde las specs), grilla de bordes (P-002) y golden master de
   30 días del fixture (P-001). Todos en verde contra el legado **antes** de escribir Python.
3. Python en `_encore_next/` hasta paridad 100 %. 4. Retiro del JS: decisión del usuario fuera de este ciclo.

Riesgos: orden de las reglas (C-inventario-014), números no enteros (C-inventario-024), identidad de objetos (P-003).
