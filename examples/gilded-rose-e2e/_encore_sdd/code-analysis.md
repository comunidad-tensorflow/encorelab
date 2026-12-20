# Análisis de código

## inventario

**Propósito.** Avanzar un día el inventario de la posada: ajustar `quality` y `sellIn` de cada artículo según su tipo.

**Archivo.** `src/gilded_rose.js` (67 líneas): clases `Item` (C-inventario-001) y `Shop` con `updateQuality` (C-inventario-002).

**Algoritmos que importan.**
1. Degradación normal: −1 por día, −2 tras la fecha, piso 0 (C-inventario-003, 004, 005).
2. Aged Brie: +1 por día, +2 tras la fecha, techo 50 (C-inventario-006, 007).
3. Backstage passes: +1/+2/+3 según días al concierto, 0 después (C-inventario-008, 009, 014).
4. Sulfuras: inmutable (C-inventario-010).
5. Orden del día: calidad → descuento de `sellIn` → reglas de vencimiento (C-inventario-011, 014).

**Dependencias.** Ninguna. El tipo se decide por nombre exacto (C-inventario-013), lo que deja a *Conjured* en la
rama normal.
