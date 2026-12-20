# Dominio · Gilded Rose

**Glosario.** *Item*: artículo del inventario (`name`, `sellIn`, `quality`). *sellIn*: días que quedan para venderlo;
negativo = vencido. *quality*: valor comercial, entre 0 y 50 (Sulfuras: 80). *Día*: una llamada a `updateQuality`.

**Tipos de artículo** (por nombre exacto, C-inventario-013): normal · Aged Brie · Backstage passes to a TAFKAL80ETC
concert · Sulfuras, Hand of Ragnaros · (Conjured: pedido, no implementado, C-inventario-017 ⛔).

**Por qué** (C-inventario-020): quality es precio. El queso añejo gana valor; un pase vale más cerca del concierto y
nada después; lo legendario no se vende ni se degrada.

**Lo que el documento y el código no dicen igual**
- Conjured: requisito sin implementar (C-inventario-017, bloqueante para decidir el alcance).
- Tope de 50: el documento lo pone como invariante; el código solo frena aumentos (C-inventario-012, 018).
- Sulfuras = 80: el código no lo garantiza, solo no lo cambia (C-inventario-021).

**Restricción de gobierno**: `Item` no se toca (C-inventario-022).
