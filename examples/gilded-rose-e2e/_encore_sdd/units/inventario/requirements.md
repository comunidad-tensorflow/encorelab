# inventario — Requisitos

_Prosa del Writer arriba de este bloque; afirmaciones verificadas abajo._

## Propósito
Avanzar un día el inventario: cada artículo ajusta su `quality` según su tipo y descuenta un día de `sellIn`.

## Escenarios (Gherkin)

```gherkin
Característica: paso de un día en el inventario

  Escenario: artículo normal antes de la fecha           # C-inventario-003
    Dado "+5 Dexterity Vest" con sellIn 10 y quality 20
    Cuando pasa un día
    Entonces queda con sellIn 9 y quality 19

  Escenario: artículo normal vencido degrada al doble    # C-inventario-004, 005
    Dado "Elixir of the Mongoose" con sellIn 0 y quality 1
    Cuando pasa un día
    Entonces queda con sellIn -1 y quality 0

  Escenario: Aged Brie vencido mejora al doble           # C-inventario-007
    Dado "Aged Brie" con sellIn 0 y quality 48
    Cuando pasa un día
    Entonces queda con sellIn -1 y quality 50

  Escenario: Backstage el día del concierto              # C-inventario-014
    Dado "Backstage passes to a TAFKAL80ETC concert" con sellIn 0 y quality 20
    Cuando pasa un día
    Entonces queda con sellIn -1 y quality 0

  Escenario: Sulfuras no cambia                          # C-inventario-010
    Dado "Sulfuras, Hand of Ragnaros" con sellIn -1 y quality 80
    Cuando pasa un día
    Entonces queda con sellIn -1 y quality 80
```

## Abierto
Conjured (C-inventario-017 ⛔) y el tope de 50 al ingreso (C-inventario-018): ver `questions.md`.


<!-- encorelab:claims:begin -->
> Bloque generado por `encorelab render` a partir de `claims/`. No editar a mano: edite las claims.

### Reglas de negocio
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-003 | Un artículo normal (ni Aged Brie, ni Backstage passes, ni Sulfuras) pierde 1 de quality por día mientras su quality sea mayor que 0. | 🟢 CONFIRMADO | `src/gilded_rose.js:15-20` |
| C-inventario-004 | Un artículo normal con sellIn bajo 0 tras el descuento del día pierde 1 de quality antes del descuento y 1 más después (2 por día), sin bajar de 0. | 🟡 INFERIDO | `src/gilded_rose.js:15-20`, `src/gilded_rose.js:38-48` |
| C-inventario-005 | La quality de un artículo normal nunca se vuelve negativa por el proceso diario: cada descuento exige quality mayor que 0. | 🟡 INFERIDO | `src/gilded_rose.js:16`, `src/gilded_rose.js:44` |
| C-inventario-006 | Aged Brie gana 1 de quality por día mientras quality sea menor que 50. | 🟢 CONFIRMADO | `src/gilded_rose.js:15-23` |
| C-inventario-007 | Aged Brie gana 1 de quality y, si sellIn queda bajo 0 tras el descuento del día, 1 más (2 por día tras la fecha); cada aumento exige quality menor que 50. | 🟢 CONFIRMADO | `src/gilded_rose.js:15-23`, `src/gilded_rose.js:38-42`, `src/gilded_rose.js:52-55` |
| C-inventario-008 | Backstage passes gana 1 de quality por día; 2 si sellIn (antes de descontar el día) es menor que 11; 3 si es menor que 6; cada aumento exige quality menor que 50. | 🟢 CONFIRMADO | `src/gilded_rose.js:15`, `src/gilded_rose.js:21-40` |
| C-inventario-009 | Backstage passes queda en quality 0 cuando sellIn queda bajo 0 después del descuento del día. | 🟢 CONFIRMADO | `src/gilded_rose.js:38-51` |
| C-inventario-010 | Sulfuras, Hand of Ragnaros nunca cambia: ni su quality ni su sellIn se modifican. | 🟢 CONFIRMADO | `src/gilded_rose.js:17`, `src/gilded_rose.js:38-40`, `src/gilded_rose.js:45` |
| C-inventario-011 | Todos los artículos salvo Sulfuras descuentan 1 a sellIn por día; el descuento ocurre después del primer ajuste de quality y antes de las reglas de vencimiento. | 🟢 CONFIRMADO | `src/gilded_rose.js:14-41` |
| C-inventario-012 | El tope de 50 solo impide aumentar: un artículo que ya tiene quality mayor que 50 (p.ej. Aged Brie creado con 60) la conserva, y Sulfuras queda en 80. | 🟡 INFERIDO | `src/gilded_rose.js:22`, `src/gilded_rose.js:53` |
| C-inventario-013 | Los tipos de artículo se reconocen por comparación exacta del nombre completo; cualquier otro nombre, incluido 'Conjured Mana Cake' o 'Backstage passes' de otro concierto, se trata como artículo normal. | 🟢 CONFIRMADO | `src/gilded_rose.js:15`, `src/gilded_rose.js:24`, `src/gilded_rose.js:42-43` |
| C-inventario-014 | Las alzas de Backstage passes usan sellIn antes del descuento del día, mientras que el vencimiento (ponerlo en 0) se evalúa después del descuento; un pase con sellIn 0 sube 3 y luego cae a 0 el mismo día. | 🟢 CONFIRMADO | `src/gilded_rose.js:25-34`, `src/gilded_rose.js:38-51` |
| C-inventario-019 | Los requisitos confirman las reglas implementadas de degradación al doble tras la fecha, piso 0, Aged Brie que mejora (y al doble tras la fecha), Backstage +2 con 10 días o menos, +3 con 5 o menos y 0 después del concierto. | 🟢 CONFIRMADO | `_encore_sdd/inputs/GildedRoseRequirements_es.md:18-28`, `src/gilded_rose.js:15-57` |
| C-inventario-021 | Sulfuras tiene quality inmutable de 80 según los requisitos; el código no la fija en 80, solo no la modifica, así que respeta el valor con que se creó. | 🟡 INFERIDO | `_encore_sdd/inputs/GildedRoseRequirements_es.md:41`, `src/gilded_rose.js:17` |

### Requisitos funcionales
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-017 | Los requisitos piden que los artículos Conjured degraden su quality el doble de rápido que los normales; el código no lo implementa: 'Conjured Mana Cake' cae en la rama de artículo normal. ⛔ | 🟢 CONFIRMADO | `_encore_sdd/inputs/GildedRoseRequirements_es.md:35`, `src/gilded_rose.js:15-18`, `questions.md` |

### Requisitos no funcionales
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-016 | No se valida la entrada: una quality inicial negativa o un sellIn no numérico se procesan sin error. | 🟡 INFERIDO | `src/gilded_rose.js:2-6`, `src/gilded_rose.js:16` |

### Permisos y roles
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-022 | Restricción del cambio: la clase Item y sus propiedades no se pueden modificar (según los requisitos, pertenecen a otro dueño, 'un duende'). | 🟢 CONFIRMADO | `_encore_sdd/inputs/GildedRoseRequirements_es.md:37` |

### Lagunas (validación humana)
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-inventario-018 | Los requisitos dicen que la quality nunca supera 50 (salvo Sulfuras, fija en 80), pero el código solo frena los aumentos: un artículo creado con más de 50 lo conserva. — **Pregunta:** ¿Un artículo puede ingresar al inventario con quality mayor que 50 (aparte de Sulfuras)? Si no, ¿se valida al crearlo o se recorta? | 🔴 LAGUNA | `_encore_sdd/inputs/GildedRoseRequirements_es.md:41`, `src/gilded_rose.js:22` |
| C-inventario-023 | Diferencia de terminología: los requisitos dicen que el sistema 'decrementa ambos valores' al final del día, pero Aged Brie y Backstage aumentan y Sulfuras no cambia; el texto general es una simplificación. — **Pregunta:** ¿El proceso corre exactamente una vez al final de cada día? (si corre dos veces, los valores avanzan dos días) | 🔴 LAGUNA | `_encore_sdd/inputs/GildedRoseRequirements_es.md:16`, `src/gilded_rose.js:21-23` |
| C-inventario-024 | El sistema asume quality entera sin validarlo: con quality fraccionaria (p.ej. 0.5) los descuentos dejan valores negativos y se rompe la regla 'nunca negativa'. Hallazgo del fiscal Codex. — **Pregunta:** ¿quality es siempre un entero? ¿la nueva versión debe validarlo o replicar el comportamiento actual? | 🔴 LAGUNA | `src/gilded_rose.js:16-18`, `src/gilded_rose.js:44-46` |

_Resumen de la unidad `inventario`: 🟢 14 · 🟡 7 · 🔴 3_
<!-- encorelab:claims:end -->
