"""Unidad `orders`. Implementa C-orders-001 … C-orders-006."""
from __future__ import annotations

from .pricing import quote
from .rut import valid_rut

TRANSITIONS = {                              # C-orders-006
    "draft": ["placed", "cancelled"],
    "placed": ["paid", "cancelled"],
    "pending_approval": ["placed", "cancelled"],
    "paid": ["shipped"],
    "shipped": [],
    "cancelled": [],
}
APPROVAL_LIMIT = 1_000_000                   # C-orders-005
MAX_QTY = 999                                # C-orders-002


def _is_int(v) -> bool:
    """Equivalente a Number.isInteger de JS: 3.0 es entero; True no lo es."""
    if isinstance(v, bool):
        return False
    return isinstance(v, int) or (isinstance(v, float) and v.is_integer())


def validate(order: dict) -> str | None:
    """C-orders-001/002/003/004, en el mismo orden que el legado (el primer error gana)."""
    items = order.get("items") or []
    if not items:
        return "order has no items"
    for it in items:
        qty = it.get("qty")
        if not _is_int(qty) or qty < 1 or qty > MAX_QTY:
            return f"invalid qty for {it.get('sku')}"
        price = it.get("price")
        if not (isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0):
            return f"invalid price for {it.get('sku')}"
    customer = order.get("customer")
    if not customer or not valid_rut(customer.get("rut")):
        return "invalid customer rut"
    return None


def place(order: dict) -> dict:
    """C-orders-005: sobre el límite y sin approved_by queda pending_approval."""
    err = validate(order)
    if err:
        return {"ok": False, "error": err}
    q = quote(order)
    status = "pending_approval" if q["total"] > APPROVAL_LIMIT and not order.get("approved_by") else "placed"
    return {"ok": True, "status": status, "quote": q}


def transition(frm: str, to: str) -> dict:
    """C-orders-006. C-orders-007 (notificar al despachar) sigue abierta en el legado: no se implementa."""
    if frm not in TRANSITIONS:
        return {"ok": False, "error": f"unknown state {frm}"}
    if to not in TRANSITIONS[frm]:
        return {"ok": False, "error": f"transition {frm} -> {to} not allowed"}
    return {"ok": True, "status": to}
