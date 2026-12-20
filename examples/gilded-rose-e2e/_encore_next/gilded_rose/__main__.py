"""Adaptador del contrato de paridad: JSON por stdin → JSON por stdout (mismo formato que el adaptador JS)."""
import json
import sys

from . import Item, Shop


def _out(items):
    return [{"name": i.name, "sellIn": i.sellIn, "quality": i.quality} for i in items]


def main():
    req = json.load(sys.stdin)
    items = [Item(i["name"], i["sellIn"], i["quality"]) for i in req["items"]]
    shop = Shop(items)
    ret = items
    for _ in range(req.get("days", 1)):
        ret = shop.update_quality()
    out = {"items": _out(items), "same_list": ret is items}
    if req.get("trace"):
        it2 = [Item(i["name"], i["sellIn"], i["quality"]) for i in req["items"]]
        s2, days = Shop(it2), []
        for _ in range(req["trace"] + 1):
            days.append([[i.name, i.sellIn, i.quality] for i in it2])
            s2.update_quality()
        out["trace"] = days
    print(json.dumps(out))


if __name__ == "__main__":
    main()
