"""Reglas por tipo de artículo (ADR-003, propuesta P-004).

Cada regla recibe el ítem y aplica un día completo en el MISMO orden que el legado
(C-inventario-011, 014): ajuste de quality → descuento de sellIn → reglas de vencimiento.
Los topes se aplican solo a los cambios, nunca recortan el valor de entrada (C-inventario-012, 024).
"""

AGED_BRIE = "Aged Brie"                                   # C-inventario-013: nombre exacto
BACKSTAGE = "Backstage passes to a TAFKAL80ETC concert"
SULFURAS = "Sulfuras, Hand of Ragnaros"
CONJURED_PREFIX = "Conjured"
MAX_QUALITY = 50


def _increase(item):
    if item.quality < MAX_QUALITY:
        item.quality += 1


def _decrease(item):
    if item.quality > 0:                                  # C-inventario-005 (piso para enteros)
        item.quality -= 1


def normal(item):                                         # C-inventario-003, 004
    _decrease(item)
    item.sellIn -= 1
    if item.sellIn < 0:
        _decrease(item)


def aged_brie(item):                                      # C-inventario-006, 007
    _increase(item)
    item.sellIn -= 1
    if item.sellIn < 0:
        _increase(item)


def backstage(item):                                      # C-inventario-008, 009, 014
    _increase(item)
    if item.sellIn < 11:
        _increase(item)
    if item.sellIn < 6:
        _increase(item)
    item.sellIn -= 1
    if item.sellIn < 0:
        item.quality = item.quality - item.quality       # igual que el legado (C-inventario-009)


def conjured(item):                                       # ciclo 2: C-inventario-017, 026
    """Degrada el doble que un normal: −2 por día, −4 tras la fecha, con piso 0 estricto.

    Regla nueva (sin legado que replicar): el piso vale también para quality fraccionaria
    (hallazgo del fiscal Codex, ronda de entrega del ciclo 2)."""
    item.quality = max(0, item.quality - 2) if item.quality > 0 else item.quality
    item.sellIn -= 1
    if item.sellIn < 0 and item.quality > 0:
        item.quality = max(0, item.quality - 2)


def sulfuras(item):                                       # C-inventario-010
    pass


RULES = {AGED_BRIE: aged_brie, BACKSTAGE: backstage, SULFURAS: sulfuras}


def rule_for(name):
    """Nombre exacto para los tipos del legado (C-inventario-013); prefijo 'Conjured' (decisión del usuario,
    ciclo 2); cualquier otro nombre es normal."""
    if name in RULES:
        return RULES[name]
    if isinstance(name, str) and name.startswith(CONJURED_PREFIX):   # nombres no textuales: normal, como el legado
        return conjured
    return normal
