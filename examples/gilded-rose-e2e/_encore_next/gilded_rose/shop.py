"""Shop: el paso de un día (C-inventario-002): modifica los mismos objetos y devuelve la misma lista."""
from .rules import rule_for


class Shop:
    def __init__(self, items=None):
        self.items = items if items is not None else []

    def update_quality(self):
        for item in self.items:
            rule_for(item.name)(item)
        return self.items
