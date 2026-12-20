"""Memoria compartida de los agentes: retomar después de ``/clear`` sabiendo dónde quedó el último.

El kernel la escribe solo, en cada ``encorelab state advance``, a partir del handoff del agente. Así no depende
de que el agente se acuerde: si la fase cerró, su entrada existe.

- ``<output>/memoria/bitacora.md``   historia legible del ciclo, una entrada por fase cerrada.
- ``<output>/memoria/decisiones.md`` decisiones declaradas en los handoffs (campo opcional ``decisions``).
- ``.encorelab/resume.json``          lo que lee la máquina: última fase, agente, archivos y siguiente paso.

``encorelab resume`` muestra el mapa de la ruta y el comando exacto para seguir.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR

ROUTE_LABEL = {
    "nuevo": "de una idea a algo nuevo",
    "mejora": "de una idea a mejorar un sistema existente (en copia aparte)",
    "forge": "entender y documentar un sistema",
    "evoluciona": "evolucionar el sistema en su misma tecnología",
    "rebuild": "reconstruir con mejor tecnología",
    "shift": "migrar conservando el comportamiento",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def memory_dir(root: Path, state: dict) -> Path:
    return Path(root) / (state.get("output_folder") or DEFAULT_OUTPUT) / "memoria"


def _bullets(items) -> list[str]:
    return [f"  - {x}" for x in (items or []) if str(x).strip()]


def record_advance(sm, prev: str, nxt: str, handoff: dict | None, forced: bool = False) -> None:
    """Agrega la entrada de la fase cerrada a la bitácora y actualiza ``resume.json``."""
    from .state.machine import PHASES
    h = handoff or {}
    root, st = sm.root, sm.state
    mem = memory_dir(root, st)
    mem.mkdir(parents=True, exist_ok=True)
    spec, nspec = PHASES.get(prev, {}), PHASES.get(nxt, {})
    at = _now()
    bit = mem / "bitacora.md"
    if not bit.exists():
        bit.write_text(f"# Bitácora · {st.get('project') or 'EncoreLab'}\n\n"
                       "_La escribe el kernel al cerrar cada fase. Todo agente la lee al entrar._\n", encoding="utf-8")
    entry = [f"\n## {at[:16].replace('T', ' ')} · ciclo {st.get('cycle', 1)} · {prev} → {nxt}",
             f"- **Agente:** {h.get('agent') or spec.get('agent') or '—'} ({spec.get('alias', '')})" + (" · ⚠ compuerta forzada" if forced else ""),
             f"- **Qué hizo:** {str(h.get('summary', '')).strip() or '—'}"]
    if h.get("artifacts"):
        entry.append("- **Archivos:** " + ", ".join(f"`{a}`" for a in h["artifacts"]))
    for key, label in (("decisions", "Decisiones"), ("open_questions", "Preguntas abiertas"), ("risks", "Riesgos")):
        if h.get(key):
            entry += [f"- **{label}:**", *_bullets(h[key])]
    entry.append(f"- **Sigue:** {nspec.get('alias', nxt)} (`{nspec.get('agent') or '—'}`) con `{nspec.get('command', '')}`")
    with bit.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry) + "\n")
    if h.get("decisions"):
        dec = mem / "decisiones.md"
        if not dec.exists():
            dec.write_text("# Decisiones del ciclo\n\n| Fecha | Fase | Quién | Decisión |\n|---|---|---|---|\n", encoding="utf-8")
        with dec.open("a", encoding="utf-8") as fh:
            for d in h["decisions"]:
                fh.write(f"| {at[:10]} | {prev} | {h.get('agent', '—')} | {str(d).replace('|', '¦')} |\n")
    resume = {"schema": "encorelab.resume/1", "updated_at": at, "project": st.get("project"),
              "route": st.get("route"), "cycle": st.get("cycle", 1), "last_phase": prev,
              "last_agent": h.get("agent"), "last_summary": h.get("summary"), "artifacts": h.get("artifacts", []),
              "open_questions": h.get("open_questions", []), "phase": nxt, "next_agent": nspec.get("agent"),
              "next_alias": nspec.get("alias"), "next_command": nspec.get("command")}
    p = Path(root) / ENCORE_DIR / "resume.json"
    p.write_text(json.dumps(resume, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _proposed_route(sm):
    for f in ("brief.json", "setup.json"):
        r = (_read_json(Path(sm.root) / ENCORE_DIR / f) or {}).get("route")
        if r in ROUTE_LABEL:
            return r
    return None


def resume_view(sm) -> dict:
    """Lo que necesita alguien (persona o agente) que llega en frío: dónde estamos y qué hacer ahora."""
    from .state.machine import PHASES
    st = sm.state
    seq = sm.plan()
    done = set(st.get("completed", []))
    steps = []
    cur = seq.index(sm.phase) if sm.phase in seq else -1
    for i, ph in enumerate(seq):
        spec = PHASES.get(ph, {})
        mark = "▶" if ph == sm.phase else ("✓" if ph in done or i < cur else "○")
        steps.append({"phase": ph, "mark": mark, "agent": spec.get("agent"), "alias": spec.get("alias"),
                      "command": spec.get("command")})
    last = _read_json(Path(sm.root) / ENCORE_DIR / "resume.json") or {}
    spec = PHASES.get(sm.phase, {})
    bit = memory_dir(sm.root, st) / "bitacora.md"
    route = st.get("route") or _proposed_route(sm)
    label = ROUTE_LABEL.get(route or "", "aún sin ruta (la fija el brief)")
    if route and not st.get("route"):
        label += " · propuesta, la confirma el brief"
    return {"project": st.get("project"), "route": route, "route_label": label,
            "cycle": st.get("cycle", 1), "phase": sm.phase, "agent": spec.get("agent"), "alias": spec.get("alias"),
            "command": spec.get("command"), "steps": steps, "last": last,
            "bitacora": bit.relative_to(sm.root).as_posix() if bit.exists() else None}


def render_resume(v: dict) -> str:
    out = [f"Proyecto: {v['project'] or '—'} · ciclo {v['cycle']}",
           f"Ruta: {v['route'] or '—'} · {v['route_label']}", ""]
    for s in v["steps"]:
        who = f"{s['alias']} ({s['agent']})" if s["agent"] else (s["alias"] or "")
        out.append(f"  {s['mark']} {s['phase']:<15} {who:<44} {s['command'] or ''}")
    last = v.get("last") or {}
    out.append("")
    if last.get("last_phase"):
        out.append(f"Último: {last.get('last_agent') or '—'} cerró «{last['last_phase']}»: {str(last.get('last_summary') or '').strip()[:200]}")
        if last.get("open_questions"):
            out.append("Preguntas abiertas: " + " · ".join(last["open_questions"][:3]))
    if v["phase"] == "concluido":
        out.append("Ciclo concluido. Siguiente: /encoreloop (otra ronda o un nuevo ciclo).")
    else:
        out.append(f"Ahora: {v['alias']} con {v['command']} (fase «{v['phase']}»). En piloto automático: /encoreauto")
    if v.get("bitacora"):
        out.append(f"Bitácora completa: {v['bitacora']}")
    return "\n".join(out)
