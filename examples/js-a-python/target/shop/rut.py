"""Unidad `customers`. Implementa C-customers-001 y C-customers-002."""
from __future__ import annotations

import re

_FORMAT = re.compile(r"^\d{7,8}[0-9K]$")


def clean_rut(rut) -> str:
    """C-customers-002: ignora puntos, guiones y espacios; K en mayúscula."""
    return re.sub(r"[.\-\s]", "", str(rut or "")).upper()


def valid_rut(rut) -> bool:
    """C-customers-001: dígito verificador módulo 11 con multiplicadores 2..7 desde la derecha."""
    r = clean_rut(rut)
    if not _FORMAT.match(r):
        return False
    body, dv = r[:-1], r[-1]
    total, mul = 0, 2
    for digit in reversed(body):
        total += int(digit) * mul
        mul = 2 if mul == 7 else mul + 1
    res = 11 - (total % 11)
    expected = "0" if res == 11 else "K" if res == 10 else str(res)
    return dv == expected
