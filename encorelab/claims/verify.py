"""Verificación de evidencia: el kernel abre cada referencia y comprueba que existe.

Resultados por evidencia:
- ``ok``        : el archivo existe, el rango de líneas cabe y el hash coincide.
- ``unstamped`` : sin hash todavía (``encorelab verify --stamp`` lo rellena).
- ``drifted``   : el hash ya no coincide (el código cambió desde la extracción).
- ``missing``   : el archivo o el rango no existen.

Regla dura: una claim ``confirmed`` sin al menos una evidencia ``ok``/``unstamped``
de código es una violación; el verificador propone bajarla a ``inferred``.
"""
from __future__ import annotations

import os
from pathlib import Path

from .model import Claim, Evidence, hash_lines, now_iso
from ..idioma import texto

_FILE_CACHE: dict[str, list[str] | None] = {}


def split_lines(text: str) -> list[str]:
    """Líneas de un archivo, numeradas como las muestra un editor: solo cortan ``\\n``, ``\\r\\n`` y ``\\r``.

    ``str.splitlines()`` corta además en el salto de página, U+0085, U+2028 y U+2029, y corre la numeración de todo lo
    que viene después. El salto final del archivo no cuenta como una línea más.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _read_lines(root: Path, rel: str) -> list[str] | None:
    key = str(root / rel)
    if key in _FILE_CACHE:
        return _FILE_CACHE[key]
    p = root / rel
    if not p.is_file() and "\\" in rel:
        p = root / rel.replace("\\", "/")      # evidencia anotada con ruta de Windows y verificada en otro sistema
    if not p.is_file():
        _FILE_CACHE[key] = None
        return None
    try:
        lines = split_lines(p.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        lines = None
    _FILE_CACHE[key] = lines
    return lines


def check_evidence(root: Path, ev: Evidence) -> tuple[str, str | None]:
    """Devuelve (estado, hash_actual)."""
    if ev.kind in ("user", "external", "git"):
        return "ok", None  # no verificable contra el árbol; se acepta como declarada
    lines = _read_lines(root, ev.path)
    if lines is None:
        return "missing", None
    if ev.line_start is None:
        return ("ok" if ev.hash is None else "ok"), None
    start = ev.line_start
    end = ev.line_end or ev.line_start
    if start < 1 or end > len(lines):
        # Un sello de la 1.4 puede citar líneas que con la cuenta nueva ya no existen: la cuenta antigua daba más
        # líneas a un archivo con saltos de página. Si el archivo sigue igual, la evidencia no falta.
        if ev.hash is not None and _stamped_by_1_4(root, ev, start, end):
            return "ok", ev.hash
        return "missing", None
    current = hash_lines(lines[start - 1:end])
    if ev.hash is None:
        return "unstamped", current
    if ev.hash != current and _stamped_by_1_4(root, ev, start, end):
        return "ok", current
    return ("ok" if ev.hash == current else "drifted"), current


def _stamped_by_1_4(root: Path, ev: Evidence, start: int, end: int) -> bool:
    """¿El sello es de la 1.4 y el archivo sigue igual?

    Hasta la 1.4 las líneas se contaban con ``str.splitlines()``, que también corta en el salto de página, U+0085,
    U+2028 y U+2029. En un archivo con esos caracteres, un sello de la 1.4 corresponde a otras líneas y se vería
    como desplazado sin que el código haya cambiado. Si el hash guardado coincide con el rango contado a la manera
    antigua, la evidencia está intacta.
    """
    p = root / ev.path
    if not p.is_file() and "\\" in ev.path:
        p = root / ev.path.replace("\\", "/")
    try:
        old = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    return 1 <= start and end <= len(old) and hash_lines(old[start - 1:end]) == ev.hash


def stamp_evidence(root: str | os.PathLike, claims: list[Claim]) -> int:
    """Rellena el hash de las evidencias sin sello. Devuelve cuántas selló."""
    root = Path(root)
    n = 0
    for c in claims:
        for ev in c.evidence:
            if ev.hash is None and ev.line_start is not None:
                state, cur = check_evidence(root, ev)
                if state == "unstamped" and cur:
                    ev.hash = cur
                    n += 1
    return n


def verify_claims(root: str | os.PathLike, claims: list[Claim], strict: bool = False) -> dict:
    """Verifica un conjunto de claims. Devuelve informe serializable.

    ``strict``: también cuenta como violación la evidencia ``unstamped`` y las
    claims ``inferred`` sin ninguna evidencia (ni siquiera una nota).
    """
    root = Path(root)
    _FILE_CACHE.clear()
    violations: list[dict] = []
    warnings: list[dict] = []
    suggestions: list[dict] = []
    ev_counter = {"ok": 0, "unstamped": 0, "drifted": 0, "missing": 0}
    ids_seen: set[str] = set()

    for c in claims:
        for err in c.validate():
            violations.append({"claim": c.id, "type": "schema", "detail": err})
        if c.id in ids_seen:
            violations.append({"claim": c.id, "type": "duplicate_id",
                "detail": texto("claims_verify.verify_claims.id_repetido")})
        ids_seen.add(c.id)

        states = []
        for ev in c.evidence:
            state, _ = check_evidence(root, ev)
            ev_counter[state] = ev_counter.get(state, 0) + 1
            states.append((ev, state))
            if state in ("missing", "drifted"):
                (violations if c.confidence == "confirmed" else warnings).append(
                    {"claim": c.id, "type": f"evidence_{state}", "detail": ev.ref()})
            elif state == "unstamped" and strict:
                warnings.append({"claim": c.id, "type": "evidence_unstamped", "detail": ev.ref()})

        code_ok = [ev for ev, st in states if st in ("ok", "unstamped") and ev.kind in ("code", "artifact", "user")]
        if c.confidence == "confirmed" and not code_ok:
            suggestions.append({"claim": c.id, "from": "confirmed", "to": "inferred",
                                "reason": texto("claims_verify.verify_claims.sin_evidencia_verificable_vigente")})
        if c.confidence == "inferred" and not c.evidence and strict:
            warnings.append({"claim": c.id, "type": "inferred_without_evidence",
                "detail": texto("claims_verify.verify_claims.inferida_sin_ninguna_referencia")})

    report = {
        "schema": "encorelab.verification/1",
        "verified_at": now_iso(),
        "claims": len(claims),
        "evidence": ev_counter,
        "violations": violations,
        "warnings": warnings,
        "suggestions": suggestions,
        "passed": not violations,
    }
    return report


def apply_suggestions(claims: list[Claim], report: dict, by: str = "encore-verify") -> int:
    """Aplica las reclasificaciones sugeridas (solo bajadas automáticas)."""
    idx = {c.id: c for c in claims}
    n = 0
    for s in report.get("suggestions", []):
        c = idx.get(s["claim"])
        if c and s["from"] == "confirmed" and s["to"] == "inferred" and c.confidence == "confirmed":
            c.reclassify("inferred", s["reason"], by)
            n += 1
    return n
