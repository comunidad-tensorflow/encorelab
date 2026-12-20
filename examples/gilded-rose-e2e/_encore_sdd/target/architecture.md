# Arquitectura objetivo · Gilded Rose en Python

ADR-001 (usuario): Python 3 stdlib. ADR-002: estrategia **Parallel Run** con paridad legado ↔ Python antes de
retirar el JS. ADR-003 (propuesta P-004 aceptada): reglas por tipo en funciones separadas, `Item` intacta.

```mermaid
flowchart LR
  main[gilded_rose.__main__\nJSON stdin → JSON stdout] --> shop[Shop.update_quality]
  shop --> rules{regla por nombre exacto}
  rules --> normal[normal]
  rules --> brie[Aged Brie]
  rules --> pass[Backstage passes]
  rules --> sulf[Sulfuras]
  shop --> item[Item (sin cambios)]
```

| Unidad legado | Módulo nuevo | Claims que porta |
|---|---|---|
| `src/gilded_rose.js` · `Item` | `gilded_rose/item.py` | C-inventario-001, 022 |
| `src/gilded_rose.js` · `Shop.updateQuality` | `gilded_rose/shop.py` + `gilded_rose/rules.py` | C-inventario-002…014 |
| (adaptador de paridad) | `gilded_rose/__main__.py` | contrato de prueba |

**Invariantes a preservar** (riesgo alto): orden del día (C-inventario-011, 014), alzas de Backstage con sellIn
previo (C-inventario-008), mutación en el lugar e identidad de objetos (C-inventario-002, P-003), quality no
entera sin validar (C-inventario-024, se replica).
