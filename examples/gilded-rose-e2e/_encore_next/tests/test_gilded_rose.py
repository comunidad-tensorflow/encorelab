"""Pruebas de la nueva versión, escritas antes del código (TDD). Cada prueba cita su claim."""
import unittest

from gilded_rose import Item, Shop

V, B, S = "+5 Dexterity Vest", "Aged Brie", "Sulfuras, Hand of Ragnaros"
N = "Backstage passes to a TAFKAL80ETC concert"


def day(name, sellIn, quality, days=1):
    item = Item(name, sellIn, quality)
    shop = Shop([item])
    for _ in range(days):
        shop.update_quality()
    return item.sellIn, item.quality


class Reglas(unittest.TestCase):
    def test_normal(self):                      # C-inventario-003, 004, 005
        self.assertEqual(day(V, 10, 20), (9, 19))
        self.assertEqual(day(V, 0, 10), (-1, 8))
        self.assertEqual(day(V, 0, 0), (-1, 0))
        self.assertEqual(day(V, -3, 1), (-4, 0))

    def test_aged_brie(self):                   # C-inventario-006, 007
        self.assertEqual(day(B, 5, 10), (4, 11))
        self.assertEqual(day(B, 0, 10), (-1, 12))
        self.assertEqual(day(B, -2, 49), (-3, 50))

    def test_backstage(self):                   # C-inventario-008, 009, 014
        self.assertEqual(day(N, 15, 20), (14, 21))
        self.assertEqual(day(N, 10, 20), (9, 22))
        self.assertEqual(day(N, 5, 20), (4, 23))
        self.assertEqual(day(N, 5, 49), (4, 50))
        self.assertEqual(day(N, 0, 20), (-1, 0))

    def test_sulfuras(self):                    # C-inventario-010
        self.assertEqual(day(S, -1, 80, days=5), (-1, 80))

    def test_nombres_no_reconocidos_son_normales(self):   # C-inventario-013
        self.assertEqual(day("Backstage passes to another concert", 5, 20), (4, 19))

    def test_conjured_degrada_el_doble(self):   # ciclo 2: C-inventario-017, 026
        self.assertEqual(day("Conjured Mana Cake", 3, 6), (2, 4))
        self.assertEqual(day("Conjured Mana Cake", 0, 6), (-1, 2))
        self.assertEqual(day("Conjured Mana Cake", 0, 3), (-1, 0))
        self.assertEqual(day("Conjured Mana Cake", 5, 1), (4, 0))
        self.assertEqual(day("Conjured Mana Cake", 0, 2.5), (-1, 0))     # piso estricto (hallazgo Codex)

    def test_nombre_no_textual_es_normal(self):  # C-inventario-013 (hallazgo Codex: no romper con None)
        self.assertEqual(day(None, 3, 6), (2, 5))

    def test_fuera_de_rango_se_replica(self):   # C-inventario-012, 024
        self.assertEqual(day(B, 5, 60), (4, 60))
        self.assertEqual(day(V, 0, 0.5), (-1, -0.5))


class Contrato(unittest.TestCase):
    def test_misma_lista_y_objetos(self):       # C-inventario-002, propuesta P-003
        items = [Item(V, 1, 1)]
        shop = Shop(items)
        self.assertIs(shop.update_quality(), items)
        self.assertIs(shop.items[0], items[0])

    def test_item_sin_cambios(self):            # C-inventario-001, 022
        self.assertEqual(vars(Item("x", 1, 2)), {"name": "x", "sellIn": 1, "quality": 2})


if __name__ == "__main__":
    unittest.main()
