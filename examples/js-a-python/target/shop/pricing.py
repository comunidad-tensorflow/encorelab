"""Unidad `pricing`. Implementa C-pricing-001 … C-pricing-009."""
from __future__ import annotations

import math

IVA = 0.19                                   # C-pricing-001
TIERS = ((500_000, 0.10), (100_000, 0.05))   # C-pricing-002 (orden descendente: gana el primero)
WHOLESALE_EXTRA = 0.03                       # C-pricing-003
MAX_DISCOUNT = 0.15                          # C-pricing-004
COUPONS = {"BIENVENIDA": 0.10}               # C-pricing-005
FREE_SHIPPING_MIN = 50_000                   # C-pricing-006
FREE_SHIPPING_MIN_RM = 30_000
SHIPPING_RM = 4_990
SHIPPING_OTHER = 7_990


def round_half_up(x: float) -> int:
    """C-pricing-007: el legado usa Math.round (mitades hacia arriba), no el redondeo bancario de round()."""
    return math.floor(x + 0.5)


def subtotal(items: list[dict]) -> int:
    """C-pricing-009: suma de precio × cantidad."""
    return sum(it["price"] * it["qty"] for it in items)


def discount_rate(sub: int, customer: dict | None, coupon: str | None) -> float:
    """C-pricing-002/003/004/005."""
    rate = 0
    for minimum, pct in TIERS:
        if sub >= minimum:
            rate = pct
            break
    if customer and customer.get("type") == "mayorista":
        rate += WHOLESALE_EXTRA
    if coupon and coupon in COUPONS and customer and customer.get("orders") == 0:
        rate = max(rate, COUPONS[coupon])    # el cupón no se suma: gana el mayor
    return min(rate, MAX_DISCOUNT)


def shipping(net: int, region: str | None) -> int:
    """C-pricing-006."""
    if net >= FREE_SHIPPING_MIN:
        return 0
    if region == "RM" and net >= FREE_SHIPPING_MIN_RM:
        return 0
    return SHIPPING_RM if region == "RM" else SHIPPING_OTHER


def quote(order: dict) -> dict:
    """C-pricing-008: total = neto + IVA + despacho (el despacho no paga IVA)."""
    sub = subtotal(order["items"])
    rate = discount_rate(sub, order.get("customer"), order.get("coupon"))
    discount = round_half_up(sub * rate)
    net = sub - discount
    iva = round_half_up(net * IVA)
    ship = shipping(net, order.get("region"))
    return {"subtotal": sub, "discount_rate": rate, "discount": discount, "net": net,
            "iva": iva, "shipping": ship, "total": net + iva + ship}
