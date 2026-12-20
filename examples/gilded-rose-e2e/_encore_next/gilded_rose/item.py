"""Item: tal como en el legado (C-inventario-001). Restricción C-inventario-022: ni la clase ni sus propiedades
cambian, por eso se conserva `sellIn` (no `sell_in`) aunque no siga PEP 8. Hallazgo del fiscal Codex en la entrega."""


class Item:
    def __init__(self, name, sellIn, quality):
        self.name = name
        self.sellIn = sellIn
        self.quality = quality

    def __repr__(self):
        return "%s, %s, %s" % (self.name, self.sellIn, self.quality)
