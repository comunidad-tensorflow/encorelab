"""Hipótesis verificables: el tiempo 2 del Método Encore (HDD, Hypothesis-Driven Development).

Cada cambio importante se declara como una apuesta que se puede refutar::

    H-001 · si: separamos el cálculo de calidad por tipo de ítem
            entonces: la complejidad por función baja al menos 30 %
            métrica: quality.cc_per_function  <=  -30%

El kernel guarda las hipótesis en ``.encorelab/hypotheses.json`` y las resume en ``<output>/hipotesis.md``.
``encorelab hypothesis check`` las evalúa con números que ya mide sin IA:

- ``quality.<campo>``  → ``.encorelab/quality.json`` (``loc``, ``functions``, ``cc_total``, ``cc_per_function``,
  ``cc_per_100_loc``, ``test_ratio``, ``files``). El objetivo puede ser absoluto (``2.5``) o relativo al legado
  (``-30%``, ``+10%``).
- ``parity.ratio`` / ``parity.passed`` / ``parity.failed`` → ``.encorelab/parity-report.json``.
- ``security.open_blocking`` / ``security.total`` → ``.encorelab/security-target.json``.
- ``db.open_high`` → ``.encorelab/db-target.json``.
- ``manual`` → la métrica vive fuera del kernel (encuesta, tiempo de un proceso, ventas): la cierra una persona con
  ``encorelab hypothesis close H-001 --result confirmada|refutada --note …``.

Compuertas (las aplica ``state advance``):

- ``arquitectura`` no cierra sin al menos una hipótesis con métrica (salvo ruta ``forge``, que no construye).
- ``entrega`` no cierra con hipótesis ``abierta`` o ``inconclusa``. Una hipótesis **refutada sí deja entregar**: es
  aprendizaje para el siguiente encore, y queda escrita.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR

FILE = f"{ENCORE_DIR}/hypotheses.json"
OPS = {"<=": lambda v, t: v <= t, ">=": lambda v, t: v >= t, "<": lambda v, t: v < t,
       ">": lambda v, t: v > t, "==": lambda v, t: v == t}
STATUSES = ("abierta", "confirmada", "refutada", "inconclusa", "descartada")
OPEN = ("abierta", "inconclusa")
QUALITY_KEYS = ("files", "loc", "functions", "cc_total", "cc_per_function", "cc_per_100_loc", "test_ratio")
SOURCES = {
    "quality": QUALITY_KEYS,
    "parity": ("ratio", "passed", "failed"),
    "security": ("open_blocking", "total"),
    "db": ("open_high",),
}
ID_RE = re.compile(r"H-\d{3,}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _state(root: Path) -> dict:
    return _read_json(root / ENCORE_DIR / "state.json") or {}


def load(root: Path) -> list[dict]:
    data = _read_json(Path(root) / FILE) or {}
    return data.get("hypotheses", [])


def _save(root: Path, items: list[dict]) -> None:
    p = Path(root) / FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": "encorelab.hypotheses/1", "hypotheses": items}, indent=2, ensure_ascii=False),
                 encoding="utf-8")
    _render(Path(root), items)


def validate_metric(metric: str) -> str | None:
    """Devuelve un error si la métrica no es ``manual`` ni ``fuente.campo`` conocido."""
    if metric == "manual":
        return None
    src, _, key = metric.partition(".")
    if src not in SOURCES or key not in SOURCES[src]:
        known = ", ".join(f"{s}.{k}" for s, ks in SOURCES.items() for k in ks)
        return f"métrica desconocida '{metric}'. Usa `manual` o una de: {known}"
    return None


def _parse_target(target: str | float | None) -> tuple[float | None, bool]:
    """``-30%`` → (-30.0, True) relativo; ``2.5`` → (2.5, False) absoluto."""
    if target is None or target == "":
        return None, False
    s = str(target).strip().replace(",", ".")
    if s.endswith("%"):
        return float(s[:-1]), True
    return float(s), False


def add(root: Path, si: str, entonces: str, metric: str, op: str = "<=", target: str | None = None,
        author: str = "human", hid: str | None = None) -> dict:
    root = Path(root)
    if len((si or "").strip()) < 5 or len((entonces or "").strip()) < 5:
        raise ValueError("una hipótesis necesita `--si` (qué haremos) y `--entonces` (qué esperamos), con texto")
    err = validate_metric(metric)
    if err:
        raise ValueError(err)
    if metric != "manual":
        if op not in OPS:
            raise ValueError(f"operador '{op}' inválido: usa uno de {', '.join(OPS)}")
        value, relative = _parse_target(target)
        if value is None:
            raise ValueError("falta `--target` (número, o porcentaje relativo al legado como -30%)")
        if relative and not metric.startswith("quality."):
            raise ValueError("un objetivo relativo (%) solo vale para métricas `quality.*`, que miden el antes y el después")
    items = load(root)
    if hid is None:
        nums = [int(h["id"][2:]) for h in items if ID_RE.fullmatch(h["id"])]
        hid = f"H-{(max(nums) + 1) if nums else 1:03d}"
    elif not ID_RE.fullmatch(hid):
        raise ValueError("el id debe tener la forma H-001")
    if any(h["id"] == hid for h in items):
        raise ValueError(f"ya existe {hid}")
    h = {"id": hid, "si": si.strip(), "entonces": entonces.strip(), "metric": metric,
         "op": op if metric != "manual" else None, "target": str(target) if metric != "manual" else None,
         "status": "abierta", "author": author, "phase": _state(root).get("phase"), "created_at": _now(),
         "value": None, "baseline": None, "note": None, "evaluated_at": None}
    items.append(h)
    _save(root, items)
    _log(root, f"hipótesis {hid} registrada ({author}): si {h['si'][:80]} → {h['entonces'][:80]}")
    return h


def _measure(root: Path, metric: str) -> tuple[float | None, float | None, str | None]:
    """(valor actual, línea base o None, motivo si no hay datos)."""
    src, _, key = metric.partition(".")
    enc = root / ENCORE_DIR
    if src == "quality":
        q = _read_json(enc / "quality.json")
        if not q:
            return None, None, "falta `encorelab quality` (no hay .encorelab/quality.json)"
        after = (q.get("after") or {}).get(key)
        before = (q.get("before") or {}).get(key)
        return after, before, None if after is not None else f"quality.json no tiene '{key}' de la versión nueva"
    if src == "parity":
        r = _read_json(enc / "parity-report.json")
        if not r:
            return None, None, "falta `encorelab parity`"
        # Sin los dos lados no hay paridad que medir: un informe con un lado omitido o de un solo lado (--side)
        # no confirma ni refuta nada, aunque ese lado pase todos sus escenarios.
        if r.get("sides_skipped"):
            return None, None, "la última paridad no corrió todos los lados (" + "; ".join(
                f"{n}: {w}" for n, w in r["sides_skipped"].items()) + ")"
        if r.get("partial"):
            return None, None, "la última paridad corrió un solo lado; corre `encorelab parity` sin --side"
        if key == "ratio":
            return (round(r["passed"] / r["scenarios"], 3) if r.get("scenarios") else None), None, None
        return r.get(key), None, None
    if src == "security":
        r = _read_json(enc / "security-target.json")
        if not r:
            return None, None, "falta `encorelab security --target`"
        return r.get(key), None, None
    if src == "db":
        r = _read_json(enc / "db-target.json")
        if not r:
            return None, None, "falta `encorelab db --target`"
        return r.get(key), None, None
    return None, None, "métrica manual: la cierra una persona"


def evaluate(h: dict, root: Path) -> dict:
    """Evalúa una hipótesis sin modificar el archivo."""
    if h["status"] in ("descartada",) or h["metric"] == "manual":
        return h
    value, base, why = _measure(root, h["metric"])
    target, relative = _parse_target(h["target"])
    res = dict(h, evaluated_at=_now(), baseline=base)
    if value is None:
        res.update(status="inconclusa", value=None, note=why)
        return res
    if relative:
        if not base:
            res.update(status="inconclusa", value=value, note="no hay línea base del legado para un objetivo relativo")
            return res
        change = round(100 * (value - base) / base, 1)
        ok = OPS[h["op"]](change, target)
        res.update(value=value, note=f"cambio {change:+.1f}% (legado {base} → nueva {value}); objetivo {h['op']} {target:+.0f}%")
    else:
        ok = OPS[h["op"]](float(value), target)
        res.update(value=value, note=f"valor {value}; objetivo {h['op']} {target:g}")
    res["status"] = "confirmada" if ok else "refutada"
    return res


def check(root: Path) -> dict:
    root = Path(root)
    items = load(root)
    out = []
    for h in items:
        if h["status"] in ("descartada",) or h["metric"] == "manual":
            out.append(h)
            continue
        r = evaluate(h, root)
        if r["status"] != h["status"]:
            _log(root, f"hipótesis {h['id']}: {r['status']} · {r.get('note') or ''}")
        out.append(r)
    _save(root, out)
    counts = {s: sum(1 for h in out if h["status"] == s) for s in STATUSES}
    return {"hypotheses": out, "counts": counts, "open": [h["id"] for h in out if h["status"] in OPEN],
            "markdown": f"{_output(root).name}/hipotesis.md"}


def close(root: Path, hid: str, result: str, note: str, by: str = "human") -> dict:
    """Cierre por una persona: métricas manuales, hipótesis inconclusas o descartadas."""
    root = Path(root)
    if result not in ("confirmada", "refutada", "descartada"):
        raise ValueError("el resultado debe ser confirmada, refutada o descartada")
    if len((note or "").strip()) < 10:
        raise ValueError("cerrar una hipótesis exige `--note` con el porqué (10 caracteres o más)")
    if by != "human":
        raise ValueError("solo una persona cierra una hipótesis a mano (by=human)")
    items = load(root)
    for h in items:
        if h["id"] == hid:
            h.update(status=result, note=note.strip(), evaluated_at=_now(), closed_by=by)
            _save(root, items)
            _log(root, f"hipótesis {hid} cerrada por una persona: {result} · {note.strip()[:120]}")
            return h
    raise ValueError(f"no existe {hid}")


def known_ids(root: Path) -> set[str]:
    return {h["id"] for h in load(root)}


def gate_reasons(root: Path, phase: str, route: str | None, autopilot: bool = False) -> list[str]:
    """``autopilot``: las hipótesis ``manual`` (se miden fuera del sistema y las cierra una persona) no frenan la
    entrega; quedan abiertas y `encorelab resume` se las recuerda a la persona. Las medibles se exigen igual."""
    items = load(root)
    if phase == "arquitectura" and route != "forge":
        if not [h for h in items if h["status"] != "descartada"]:
            return ["Método Encore: falta al menos una hipótesis con métrica (`encorelab hypothesis add --si … "
                    "--entonces … --metric … --target …`)"]
    if phase == "entrega" and items:
        # no se confía en el estado guardado: las medibles se vuelven a medir aquí
        items = [h if h["metric"] == "manual" or h["status"] == "descartada" else evaluate(h, Path(root)) for h in items]
        open_ = [h["id"] for h in items if h["status"] in OPEN and not (autopilot and h["metric"] == "manual")]
        if open_:
            return [f"Método Encore: {len(open_)} hipótesis sin resolver ({', '.join(open_)}). Corre "
                    "`encorelab hypothesis check`, o ciérralas con `encorelab hypothesis close <id> --result … --note …`"]
    return []


def carry_over(root: Path, cycle: int) -> None:
    """Al pasar al siguiente encore: lo aprendido queda en la memoria y el ciclo nuevo parte en limpio."""
    root = Path(root)
    items = load(root)
    if not items:
        return
    st = _state(root)
    try:
        from .memory import memory_dir
        mem = memory_dir(root, st)
        mem.mkdir(parents=True, exist_ok=True)
        p = mem / "aprendizajes.md"
        if not p.exists():
            p.write_text("# Aprendizajes por ciclo\n\n> Las hipótesis de cada encore y lo que resultó. Las refutadas son el punto "
                         "de partida del siguiente.\n", encoding="utf-8")
        lines = [f"\n## Ciclo {cycle}"]
        for h in items:
            lines.append(f"- {ICON.get(h['status'], '?')} **{h['id']} {h['status']}**: si {h['si']}, entonces {h['entonces']}"
                         + (f" · {h['note']}" if h.get("note") else ""))
        with p.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass
    _save(root, [])


# ------------------------------------------------------------------ salida legible y memoria
def _output(root: Path) -> Path:
    return root / (_state(root).get("output_folder") or DEFAULT_OUTPUT)


ICON = {"abierta": "○", "confirmada": "🟢", "refutada": "🔴", "inconclusa": "🟡", "descartada": "⊘"}


def _render(root: Path, items: list[dict]) -> None:
    out = _output(root)
    out.mkdir(parents=True, exist_ok=True)
    lines = ["# Hipótesis del ciclo", "",
             "> Tiempo 2 del Método Encore. Cada cambio importante es una apuesta que se puede refutar.",
             "> Archivo generado por `encorelab hypothesis`; la fuente es `.encorelab/hypotheses.json`.", "",
             "| | ID | Si… | Entonces… | Métrica | Objetivo | Resultado |", "|---|---|---|---|---|---|---|"]
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    for h in items:
        goal = "persona" if h["metric"] == "manual" else f"{h['op']} {h['target']}"
        lines.append(f"| {ICON.get(h['status'], '?')} | {h['id']} | {clean(h['si'])} | {clean(h['entonces'])} | "
                     f"`{h['metric']}` | {goal} | {h['status']}: {clean(h.get('note'))} |")
    if not items:
        lines.append("| | — | (sin hipótesis todavía) | | | | |")
    (out / "hipotesis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _log(root: Path, text: str) -> None:
    try:
        from .memory import _ensure_bitacora, memory_dir
        st = _state(root)
        if not st:
            return
        _ensure_bitacora(root, st)
        with (memory_dir(root, st) / "bitacora.md").open("a", encoding="utf-8") as fh:
            fh.write(f"\n- _{_now()[:16].replace('T', ' ')} · {text}_\n")
    except OSError:
        pass
