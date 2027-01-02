"""Medición de costo: tiempo y tokens por fase, agente y fiscal.

Tres fuentes, todas deterministas:

1. **Fases** (siempre): la máquina de estados guarda cuándo empezó y cerró cada fase; de ahí salen los
   segundos por fase y por agente.
2. **Fiscales** (siempre que se llama a un engine): ``review run`` y ``review delivery`` registran duración,
   tamaño del prompt y tokens en ``.encorelab/usage.jsonl``. Codex informa los tokens; si un engine no los
   informa se estiman (caracteres / 4) y se marcan como ``estimado``.
3. **Claude Code** (opcional, ``encorelab usage --claude``): lee las transcripciones locales del proyecto
   (``~/.claude/projects/<carpeta>/*.jsonl``), que traen el uso real de tokens de cada respuesta, y lo
   reparte en las fases según la hora. No sale nada de la máquina.

``handoff.usage`` (opcional) permite que un agente de otro harness informe sus propios tokens.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from . import ENCORE_DIR
from .idioma import lectura, texto
from .routes import phase_name

USAGE_FILE = f"{ENCORE_DIR}/usage.jsonl"
_CODEX_TOKENS = re.compile(r"tokens used\s*[:\n]\s*([\d.,]+)", re.I)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ts(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_engine_tokens(engine: str, stdout: str, stderr: str) -> int | None:
    m = _CODEX_TOKENS.search((stderr or "") + "\n" + (stdout or ""))
    if m:
        return int(re.sub(r"[^\d]", "", m.group(1)) or 0)
    return None


def record(root: Path, entry: dict) -> None:
    p = Path(root) / USAGE_FILE
    if not (Path(root) / ENCORE_DIR).exists():
        return
    entry = {"at": _now(), **entry}
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def record_engine_call(root: Path, res: dict, role: str, phase: str | None) -> dict:
    tokens = parse_engine_tokens(res.get("engine", ""), res.get("stdout", ""), res.get("stderr", ""))
    estimated = tokens is None
    if estimated:
        tokens = (res.get("prompt_chars", 0) + len(res.get("stdout", ""))) // 4
    e = {"kind": "engine", "engine": res.get("engine"), "role": role, "phase": phase, "seconds": res.get("seconds"),
         "prompt_chars": res.get("prompt_chars"), "tokens_total": tokens, "estimated": estimated}
    record(root, e)
    return e


def load(root: Path) -> list[dict]:
    p = Path(root) / USAGE_FILE
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").split("\n"):    # solo «\n» separa registros (U+2028 puede venir dentro de uno)
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def phase_windows(state: dict) -> list[dict]:
    """Ventanas [inicio, fin) de cada fase recorrida, con el agente que la cerró."""
    evs = [e for e in state.get("events", []) if e.get("type") in ("created", "advance")]
    wins: list[dict] = []
    cur_phase, cur_start, cycle = "init", None, state.get("cycle", 1)
    for e in evs:
        t = _ts(e.get("at"))
        if e["type"] == "created":
            cur_phase, cur_start = "init", t
            continue
        wins.append({"phase": e.get("from", cur_phase), "start": cur_start, "end": t, "agent": e.get("agent")})
        cur_phase, cur_start = e.get("to"), t
    if cur_phase and cur_phase != "concluido":
        wins.append({"phase": cur_phase, "start": cur_start, "end": None, "agent": None, "open": True})
    for w in wins:
        w["seconds"] = round((w["end"] or datetime.now(timezone.utc).timestamp()) - w["start"], 1) if w["start"] else None
        w["cycle"] = cycle
    return wins


def claude_project_dir(root: Path) -> Path:
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return home / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(Path(root).resolve()))


def claude_usage(root: Path, since: float | None = None) -> list[dict]:
    """Uso real de tokens de las sesiones de Claude Code abiertas en ``root`` (solo lectura, local)."""
    d = claude_project_dir(root)
    rows = []
    if not d.exists():
        return rows
    for f in d.glob("*.jsonl"):
        for line in f.open(encoding="utf-8", errors="replace"):
            if '"usage"' not in line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = ev.get("message") or {}
            u = msg.get("usage") if isinstance(msg, dict) else None
            t = _ts(ev.get("timestamp"))
            if not u or t is None or (since and t < since):
                continue
            rows.append({"t": t, "model": msg.get("model"), "in": u.get("input_tokens", 0) or 0,
                         "out": u.get("output_tokens", 0) or 0,
                         "cache": (u.get("cache_read_input_tokens", 0) or 0) + (u.get("cache_creation_input_tokens", 0) or 0)})
    return rows


def summarize(root: Path, state: dict, include_claude: bool = False) -> dict:
    wins = phase_windows(state)
    entries = load(root)
    by_phase: dict[str, dict] = defaultdict(lambda: {"seconds": 0.0, "agent": None, "engine_calls": 0, "engine_seconds": 0.0,
                                                    "engine_tokens": 0, "claude_in": 0, "claude_out": 0, "claude_cache": 0,
                                                    "reported_tokens": 0})
    for w in wins:
        b = by_phase[w["phase"]]
        b["seconds"] += w["seconds"] or 0
        b["agent"] = b["agent"] or w.get("agent")
    for e in entries:
        ph = e.get("phase") or "?"
        b = by_phase[ph]
        if e.get("kind") == "engine":
            b["engine_calls"] += 1
            b["engine_seconds"] += e.get("seconds") or 0
            b["engine_tokens"] += e.get("tokens_total") or 0
        elif e.get("kind") == "handoff":
            b["reported_tokens"] += (e.get("tokens_in") or 0) + (e.get("tokens_out") or 0)
    claude_rows = 0
    if include_claude and wins:
        start = wins[0]["start"]
        for r in claude_usage(root, since=start):
            ph = next((w["phase"] for w in wins if w["start"] and r["t"] >= w["start"] and (w["end"] is None or r["t"] < w["end"])), None)
            if ph is None:
                continue
            b = by_phase[ph]
            b["claude_in"] += r["in"]; b["claude_out"] += r["out"]; b["claude_cache"] += r["cache"]
            claude_rows += 1
    phases = []
    for ph, b in by_phase.items():
        b = dict(b)
        b["seconds"] = round(b["seconds"], 1); b["engine_seconds"] = round(b["engine_seconds"], 1)
        phases.append({"phase": ph, **b})
    order = [w["phase"] for w in wins]
    phases.sort(key=lambda x: order.index(x["phase"]) if x["phase"] in order else 99)
    tot = {k: round(sum(p[k] for p in phases), 1) for k in ("seconds", "engine_calls", "engine_seconds", "engine_tokens",
                                                            "claude_in", "claude_out", "claude_cache", "reported_tokens")}
    return {"phases": phases, "total": tot, "claude_messages": claude_rows, "claude_included": include_claude}


def render_table(s: dict) -> str:
    # Los signos de los números son de cada idioma: salen de `lectura/telemetry.json` (1.234 en español, 1,234 en inglés)
    thousands = str(lectura("telemetry.numeros.miles") or ".")
    decimal = str(lectura("telemetry.numeros.decimal") or ".")

    def f(n):
        return f"{int(n):,}".replace(",", thousands) if n else "·"

    def minutes(seconds):
        return format(seconds / 60, '.1f').replace(".", decimal)
    lines = [texto("telemetry.render_table.fase_agente_tiempo_llamadas_a"),
             "|---|---|---|---|---|---|"]
    for p in s["phases"]:
        mins = texto("telemetry.render_table.min", seconds=minutes(p['seconds'])) if p["seconds"] else "·"
        cl = f"{f(p['claude_in'])} / {f(p['claude_out'])} / {f(p['claude_cache'])}" if s["claude_included"] else "—"
        lines.append(f"| {phase_name(p['phase'])} | {p['agent'] or '·'} | {mins} | {p['engine_calls'] or '·'} | {f(p['engine_tokens'])} | {cl} |")
    t = s["total"]
    cl = f"{f(t['claude_in'])} / {f(t['claude_out'])} / {f(t['claude_cache'])}" if s["claude_included"] else "—"
    lines.append(texto("telemetry.render_table.total_min",
          seconds=minutes(t['seconds']), engine_calls=int(t['engine_calls']), f=f(t['engine_tokens']), cl=cl))
    return "\n".join(lines)
