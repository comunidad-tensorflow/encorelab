"""Mismo contrato que el legado (C-proyecto-001): petición JSON por stdin, respuesta JSON por stdout."""
import json
import sys

from .orders import place, transition
from .pricing import quote
from .rut import valid_rut


def handle(req: dict) -> dict:
    op = req.get("op")
    if op == "quote":
        return quote(req["order"])
    if op == "place":
        return place(req["order"])
    if op == "transition":
        return transition(req.get("from"), req.get("to"))
    if op == "validate_rut":
        return {"valid": valid_rut(req.get("rut"))}
    return {"ok": False, "error": f"unknown op {op}"}


if __name__ == "__main__":
    sys.stdout.write(json.dumps(handle(json.load(sys.stdin)), ensure_ascii=False, separators=(",", ":")))
