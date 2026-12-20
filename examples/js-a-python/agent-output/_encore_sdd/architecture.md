# Arquitectura

> Escrito por `encore-cartographer`. Las flechas salen de `facts.json → module_edges` (C-proyecto-005).

```mermaid
flowchart LR
    caller[[Sistema que invoca<br/>C-proyecto-004 🔴]] -- JSON stdin/stdout --> cli[cli.js]
    cli --> pricing[src/pricing]
    cli --> orders[src/orders]
    cli --> customers[src/customers]
    orders --> pricing
    orders --> customers
```

- **Estilo:** biblioteca de funciones puras + adaptador CLI. Sin estado, sin persistencia, sin red (C-proyecto-001, C-proyecto-002).
- **Contrato externo:** un proceso por petición, `{"op": …}` → objeto JSON (C-proyecto-001). Es el contrato que la
  reimplementación debe conservar para que los llamadores no cambien.
- **Deuda:** reglas de negocio fijas en el código (C-proyecto-006); sin pruebas (C-proyecto-003).

Fuentes: C-proyecto-001, C-proyecto-002, C-proyecto-003, C-proyecto-005, C-proyecto-006; `facts.json → module_edges`.
