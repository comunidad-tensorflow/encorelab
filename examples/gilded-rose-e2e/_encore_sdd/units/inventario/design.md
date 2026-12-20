# inventario — Diseño

_Prosa del Writer arriba de este bloque; afirmaciones verificadas abajo._

<!-- encorelab:claims:begin -->
> Bloque generado por `encorelab render` a partir de `claims/`. No editar a mano: edite las claims.

### Entidades y datos
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-001 | Item tiene tres campos (name, sellIn, quality) que el constructor asigna sin validar. | 🟢 CONFIRMADO | `src/gilded_rose.js:1-7` |

### Funciones y algoritmos
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-002 | Shop.updateQuality recorre todos los ítems, modifica quality y sellIn en el mismo objeto y devuelve la misma lista. | 🟢 CONFIRMADO | `src/gilded_rose.js:13-18`, `src/gilded_rose.js:38-40`, `src/gilded_rose.js:58-61` |

### Decisiones y deuda
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-015 | Los nombres de artículo especiales están repetidos como literales en 7 comparaciones y la función anida hasta 5 niveles de if: agregar un tipo nuevo exige tocar varias ramas. | 🟡 INFERIDO | `src/gilded_rose.js:15`, `src/gilded_rose.js:17`, `src/gilded_rose.js:24`, +2 |
| C-inventario-020 | El porqué de las reglas es comercial: quality representa el valor de venta; un pase de concierto vale más a medida que se acerca la fecha y nada después; el queso añejo gana valor con el tiempo. | 🟡 INFERIDO | `_encore_sdd/inputs/GildedRoseRequirements_es.md:7-8`, `_encore_sdd/inputs/GildedRoseRequirements_es.md:20-28` |

_Resumen de la unidad `inventario`: 🟢 14 · 🟡 7 · 🔴 3_
<!-- encorelab:claims:end -->
