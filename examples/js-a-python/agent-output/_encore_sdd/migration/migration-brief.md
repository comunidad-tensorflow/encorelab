# Migración JavaScript → Python — decisión

> Rol de `encore-paradigm-advisor` + `encore-strategist`, resumido.

- **Paradigma:** se mantiene (funciones puras + adaptador CLI). No hay razón para introducir clases ni persistencia.
- **Contrato:** idéntico (`{"op": …}` por stdin → JSON por stdout), para que los llamadores no cambien (C-proyecto-001).
- **Estrategia:** *Parallel Run*. Los dos lados responden los mismos escenarios (`parity.json`) hasta que todo pase;
  luego se cambia el comando que usan los llamadores.
- **Antes de migrar** resolver C-orders-008 (⛔ quién aprueba). Mientras tanto la reimplementación replica el
  comportamiento actual y lo deja marcado.
- **Riesgo principal:** redondeo (C-pricing-007). Cubierto por P-009 y P-010.
