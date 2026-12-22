"""Tarjetas en pantalla: lo que el kernel muestra al cerrar una fase, una etapa y el ciclo.

El detalle de cada fase ya queda en los archivos (handoff, bitácora, decisiones). La tarjeta es lo que la persona ve
sin abrir nada: qué se hizo, con cuánta confianza, qué se decidió por ella y qué sigue. La arma el kernel con lo que
consta en disco, no el agente de memoria, y es la misma en los tres modos de trabajo:

- **Fase**: una tarjeta de formato fijo cada vez que ``encorelab state advance`` cierra una fase a mitad de una etapa.
- **Etapa**: al cerrar la última fase de una etapa, en lugar de la tarjeta de esa fase (la incluye). En piloto
  automático es el aviso de que el vuelo pasó de una etapa a la siguiente; en los modos por etapas es donde el agente
  se detiene.
- **Ciclo**: al concluir, una fila por etapa, dónde quedó el producto, cómo ejecutarlo y el siguiente paso de la ruta.

``encorelab state advance`` las imprime y las guarda:

- ``.encorelab/cards.json``                  lo que lee la máquina: un registro por fase cerrada.
- ``<output>/memoria/resumen-etapas.md``     lo que lee la persona: las mismas tarjetas, en orden.

``encorelab recap`` las vuelve a mostrar: la última, una etapa o el ciclo completo (también a mitad de camino).
"""
from __future__ import annotations

import json
import textwrap
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR

FILE = f"{ENCORE_DIR}/cards.json"
REPORT = "resumen-etapas.md"
WIDTH = 96               # ancho de la tarjeta: cabe en una terminal corriente sin cortar las líneas
LABEL = 12               # columna de las etiquetas
MODE_LABEL = {"paso": "paso a paso", "etapa": "etapa autónoma", "piloto": "piloto automático"}
SHOW = "Muestra la tarjeta tal cual en tu respuesta, dentro de un bloque de código: es lo que la persona ve en pantalla."
PILOT_STAGE = ("Piloto automático: muestra la tarjeta y sigue con {stage} ({command}) sin detenerte. El paso de una etapa a "
               "otra tiene que verse en pantalla.")


# ------------------------------------------------------------------ utilidades
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ts(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def _read_json(p: Path):
    try:
        return json.loads(Path(p).read_bytes())
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _flat(text) -> str:
    return " ".join(str(text or "").split())


def _cut(text, n: int) -> str:
    text = _flat(text)
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def _texts(value) -> list[str]:
    """Lista de textos de un campo del handoff, que puede venir como texto suelto o como lista."""
    if isinstance(value, str):
        value = [value]
    return [_flat(x) for x in value if _flat(x)] if isinstance(value, list) else []


def _dur(seconds) -> str:
    if not isinstance(seconds, (int, float)) or seconds < 0:
        return "sin dato"
    m = int(round(seconds / 60))
    if m < 1:
        return "menos de 1 min"
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def _tokens(n) -> str:
    if not isinstance(n, (int, float)) or n <= 0:
        return ""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + " millones de tokens"
    return f"{round(n / 1000)} mil tokens" if n >= 1000 else f"{int(n)} tokens"


def _pct(x) -> str:
    return "n/d" if not isinstance(x, (int, float)) else f"{x * 100:.0f} %"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _row(label: str, text: str, lines: int = 1) -> list[str]:
    """Una fila ``Etiqueta    texto``; si el texto no cabe sigue en la línea de abajo (hasta ``lines``), alineado."""
    body = textwrap.wrap(_flat(text) or "—", width=WIDTH - LABEL, max_lines=lines, placeholder="…",
                         break_on_hyphens=False) or ["—"]
    return [f"{label:<{LABEL}}{body[0]}", *(" " * LABEL + x for x in body[1:])]


def _rule(title: str = "", ch: str = "━") -> str:
    if not title:
        return ch * WIDTH
    title = _cut(title, WIDTH - 8)
    return f"{ch * 2} {title} " + ch * max(2, WIDTH - len(title) - 4)


def _who(alias, agent) -> str:
    return f"{alias} ({agent})" if alias and agent else (agent or alias or "—")


# ------------------------------------------------------------------ registro
def load(root) -> list[dict]:
    data = _read_json(Path(root) / FILE)
    items = data.get("cards") if isinstance(data, dict) else None
    return [c for c in items if isinstance(c, dict)] if isinstance(items, list) else []


def _save(root: Path, cards: list[dict]) -> None:
    p = Path(root) / FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"schema": "encorelab.cards/1", "cards": cards}, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tmp.replace(p)


def _claims(root: Path, st: dict, h: dict) -> dict | None:
    """Estado de las claims al cerrar la fase, contadas de los archivos (no de ``metrics.json``, que es de antes)."""
    try:
        from .claims.store import ClaimStore
        claims = ClaimStore(root / (st.get("output_folder") or DEFAULT_OUTPUT)).load_all()
    except Exception:                                   # claims mal formadas: la tarjeta sale igual, sin esa fila
        return None
    by = {k: sum(1 for c in claims if c.confidence == k) for k in ("confirmed", "inferred", "gap")}
    added = h.get("claims_added")
    return {"total": len(claims), **by, "blocking": sum(1 for c in claims if c.confidence == "gap" and c.blocking),
            "added": added if isinstance(added, int) and not isinstance(added, bool) and added >= 0 else None}


def _decisions_of(root: Path, st: dict, phase: str) -> dict | None:
    """Lo que el agente decidió sin preguntar en esta fase, y cuántas decisiones esperan a la persona en total."""
    try:
        from . import decisions as dc
        items = dc.load(root)
    except Exception:
        return None
    cyc = int(st.get("cycle") or 1)
    mine = [d for d in items if d.get("phase") == phase and int(d.get("cycle") or 1) == cyc]
    return {"ids": [d.get("id") for d in mine],
            "high": [{"id": d.get("id"), "question": _flat(d.get("question")), "chosen": _flat(d.get("chosen"))}
                     for d in mine if d.get("impact") == "alto"],
            "pending_total": sum(1 for d in items if d.get("status") == "pendiente")}


def _phase_seconds(st: dict, phase: str) -> float | None:
    """Tiempo de reloj de la fase: desde que se abrió hasta el avance que la cerró (incluye las esperas)."""
    evs = [e for e in st.get("events") or [] if isinstance(e, dict) and e.get("type") in ("created", "advance", "encore")]
    for i in range(len(evs) - 1, 0, -1):
        if evs[i].get("type") == "advance" and evs[i].get("from") == phase:
            a, b = _ts(evs[i - 1].get("at")), _ts(evs[i].get("at"))
            return round(b - a, 1) if a is not None and b is not None and b >= a else None
    return None


def _stage_command(stage) -> str | None:
    from .hooks.check_policy import STAGES
    return STAGES[stage][0] if stage in STAGES else None


def record_phase(sm, prev: str, nxt: str, handoff: dict | None = None, forced: bool = False) -> dict:
    """Arma el registro de la fase que se acaba de cerrar, lo guarda y lo devuelve."""
    from .hooks.check_policy import stage_of
    from .state.machine import PHASES, work_mode
    root, st = Path(sm.root), sm.state
    h = handoff if isinstance(handoff, dict) else {}
    spec, nspec = PHASES.get(prev, {}), PHASES.get(nxt, {})
    stage, after = stage_of(prev), stage_of(nxt)
    mine = [p for p in sm.sequence() if p != "init" and stage_of(p) == stage]
    usage = h.get("usage") if isinstance(h.get("usage"), dict) else {}
    tokens = sum(int(usage.get(k) or 0) for k in ("tokens_in", "tokens_out")
                 if isinstance(usage.get(k), (int, float)) and not isinstance(usage.get(k), bool))
    card = {
        "cycle": int(st.get("cycle") or 1), "phase": prev, "stage": stage, "at": _now(),
        "route": st.get("route"), "mode": work_mode(st),
        "agent": h.get("agent") if isinstance(h.get("agent"), str) and h.get("agent") else spec.get("agent"),
        "alias": spec.get("alias"), "forced": bool(forced),
        "position": [mine.index(prev) + 1, len(mine)] if prev in mine else None,
        "summary": _flat(h.get("summary")),
        "artifacts": [a for a in h.get("artifacts") or [] if isinstance(a, str) and a.strip()]
        if isinstance(h.get("artifacts"), list) else [],
        "claims": _claims(root, st, h), "decisions": _decisions_of(root, st, prev),
        "open_questions": _texts(h.get("open_questions")), "risks": _texts(h.get("risks")),
        "unresolved": _texts(h.get("unresolved")), "run": _texts(h.get("run")),
        "seconds": _phase_seconds(st, prev), "tokens": tokens or None,
        "next": {"phase": nxt, "stage": after, "agent": nspec.get("agent"), "alias": nspec.get("alias"),
                 "command": _stage_command(after)},
    }
    cards = [c for c in load(root) if not (c.get("cycle") == card["cycle"] and c.get("phase") == prev)]
    cards.append(card)
    _save(root, cards)
    return card


# ------------------------------------------------------------------ filas comunes
def _claims_text(c: dict | None, added: bool = True) -> str:
    if c is None:
        return "no pude leer las claims (corre `encorelab verify`)"
    if not c.get("total"):
        return "todavía no hay claims"
    text = f"🟢 {c['confirmed']} firme · 🟡 {c['inferred']} al ojímetro · 🔴 {c['gap']} cacho"
    if c.get("blocking"):
        text += f" ({_plural(c['blocking'], 'bloqueante', 'bloqueantes')})"
    if added and c.get("added"):
        text += f" · +{c['added']} en esta fase"
    return text


def _open_text(cards: list[dict]) -> str:
    """Lo que las fases dejaron abierto: cuántas preguntas, riesgos y puntos sin resolver, y el primero de ellos."""
    parts, first = [], ""
    for key, one, many in (("open_questions", "pregunta abierta", "preguntas abiertas"), ("risks", "riesgo", "riesgos"),
                           ("unresolved", "punto sin resolver", "puntos sin resolver")):
        items = [x for c in cards for x in c.get(key) or []]
        if items:
            parts.append(_plural(len(items), one, many))
            first = first or items[0]
    text = " · ".join(parts) + f" · «{_cut(first, 70)}»" if parts else "nada quedó abierto"
    forced = [c.get("phase") for c in cards if c.get("forced")]
    return (f"⚠ compuerta forzada en {', '.join(str(x) for x in forced)} · " if forced else "") + text


def _cost_text(seconds, tokens) -> str:
    tok = _tokens(tokens)
    return _dur(seconds) + (f" · {tok} declarados" if tok else "")


# ------------------------------------------------------------------ tarjeta de fase
def render_phase(card: dict) -> str:
    """La tarjeta de una fase: siempre las mismas ocho filas, en el mismo orden."""
    pos, nxt, d = card.get("position"), card.get("next") or {}, card.get("decisions")
    where = " · ".join(x for x in (
        card.get("stage") or "—", f"fase {pos[0]} de {pos[1]}" if pos else "", f"ciclo {card.get('cycle', 1)}",
        f"ruta {card['route']}" if card.get("route") else "", MODE_LABEL.get(card.get("mode"), "")) if x)
    arts = card.get("artifacts") or []
    files = "ninguno declarado" if not arts else (
        f"{len(arts)} · " + ", ".join(arts[:2]) + (f" (+{len(arts) - 2})" if len(arts) > 2 else ""))
    if d is None:
        dec = "no pude leer el registro (`encorelab decide list`)"
    else:
        high = [x["id"] for x in d.get("high") or []]
        dec = (f"{len(d['ids'])} sin preguntar en esta fase" + (f" (impacto alto: {', '.join(high)})" if high else "")
               if d.get("ids") else "ninguna en esta fase")
        if d.get("pending_total"):
            dec += f" · {d['pending_total']} por revisar en total"
    if not nxt.get("stage"):
        then = "ciclo concluido"
    elif nxt["stage"] == card.get("stage"):
        then = f"{nxt['phase']} · {_who(nxt.get('alias'), nxt.get('agent'))} · misma etapa, sin pausa"
    else:
        then = f"etapa {nxt['stage']} con {nxt.get('command')} · {nxt['phase']} · {_who(nxt.get('alias'), nxt.get('agent'))}"
    return "\n".join([
        _rule(f"Fase cerrada · {card.get('phase')} · {_who(card.get('alias'), card.get('agent'))}"),
        *_row("Etapa", where),
        *_row("Qué hizo", card.get("summary") or "avanzó sin handoff: no hay resumen de esta fase", lines=2),
        *_row("Archivos", files),
        *_row("Claims", _claims_text(card.get("claims"))),
        *_row("Decisiones", dec),
        *_row("Pendiente", _open_text([card]), lines=2),
        *_row("Duración", _cost_text(card.get("seconds"), card.get("tokens"))),
        *_row("Sigue", then),
        _rule(),
    ])


# ------------------------------------------------------------------ lo propio de cada etapa
def _hypotheses(root: Path) -> list[dict]:
    try:
        from . import hypothesis
        return [x for x in hypothesis.load(root) if isinstance(x, dict)]
    except Exception:
        return []


def _run_text(root: Path, st: dict, cards: list[dict]) -> str:
    """Dónde quedó el producto y cómo se ejecuta: lo declara la entrega (campo ``run`` del handoff)."""
    folder = st.get("next_folder") or DEFAULT_NEXT
    run = next((c["run"] for c in reversed(cards) if c.get("run")), None)
    readme = next((f"{folder}/{n}" for n in ("README.md", "LEEME.md", "readme.md") if (root / folder / n).exists()), None)
    if not (root / folder).exists():
        return f"{folder}/ todavía no existe"
    if run:
        how = "cómo ejecutarlo: " + " ; ".join(run[:3])
    else:
        how = "la entrega no declaró cómo ejecutarlo" + ("" if readme else " (pídeselo a /encorebuild)")
    return f"{folder}/ · {how}" + (f" · guía: {readme}" if readme else "")


def _stage_facts(root: Path, st: dict, stage: str, cards: list[dict]) -> list[tuple[str, str, int]]:
    """Filas que solo tienen sentido en una etapa: lo que midió el kernel ahí. Una fila solo si el dato existe."""
    enc, rows = root / ENCORE_DIR, []
    if stage == "Preflight":
        from .memory import ROUTE_LABEL, brief_goal
        route = st.get("route")
        if route:
            rows.append(("Ruta", f"{route} · {ROUTE_LABEL.get(route, '')}", 1))
        goal = brief_goal(root)
        if goal.get("objective"):
            rows.append(("Objetivo", goal["objective"], 2))
    if stage == "Forja":
        rec = _read_json(enc / "review" / "reconcile.json")
        if isinstance(rec, dict):
            rows.append(("Fiscales", f"{_plural(int(rec.get('reviewers') or 0), 'fiscal', 'fiscales')} · muestra de "
                         f"{rec.get('sampled', 0)} claims · acuerdo {_pct(rec.get('agreement_rate'))} · alucinación "
                         f"{_pct(rec.get('hallucination_rate'))}", 1))
        db = _read_json(enc / "db-legacy.json")
        if isinstance(db, dict):
            rows.append(("Datos", f"{_plural(len(db.get('tables') or []), 'tabla', 'tablas')} en la base del sistema · "
                         f"{_plural(len(db.get('findings') or []), 'hallazgo', 'hallazgos')}", 1))
        sec = _read_json(enc / "security-legacy.json")
        if isinstance(sec, dict):
            n = sec.get("counts") or {}
            rows.append(("Seguridad", f"sistema original: {_plural(int(sec.get('total') or 0), 'hallazgo', 'hallazgos')} "
                         f"({n.get('critica', 0)} críticos, {n.get('alta', 0)} altos). No se toca: pasan a ser requisitos "
                         "de la versión nueva", 2))
    if stage == "Giro":
        hyp = _hypotheses(root)
        if hyp:
            rows.append(("Hipótesis", f"{_plural(len(hyp), 'apuesta declarada', 'apuestas declaradas')}: "
                         + ", ".join(str(x.get("id")) for x in hyp[:6]) + (" …" if len(hyp) > 6 else ""), 1))
        db = _read_json(enc / "db-target.json")
        if isinstance(db, dict):
            rows.append(("Datos", f"esquema nuevo con {_plural(len(db.get('tables') or []), 'tabla', 'tablas')} · "
                         f"{int(db.get('open_high') or 0)} problemas altos sin corregir", 1))
    if stage == "Obra":
        rows += _delivery_facts(root, st, cards)
    return rows


def _delivery_facts(root: Path, st: dict, cards: list[dict]) -> list[tuple[str, str, int]]:
    enc, rows = root / ENCORE_DIR, []
    par = _read_json(enc / "parity-report.json")
    if isinstance(par, dict) and par.get("scenarios"):
        rows.append(("Paridad", f"{par.get('passed', 0)} de {par['scenarios']} escenarios pasan"
                     + ("" if par.get("ok") else " · ⚠ no cierra: " + _cut("; ".join(par.get("reasons") or []), 60)), 1))
    sec = _read_json(enc / "security-target.json")
    if isinstance(sec, dict):
        rows.append(("Seguridad", f"versión nueva: {int(sec.get('open_blocking') or 0)} críticos o altos abiertos · "
                     f"{_plural(int(sec.get('total') or 0), 'hallazgo', 'hallazgos')} en total", 1))
    hyp = _hypotheses(root)
    if hyp:
        by = {s: sum(1 for x in hyp if x.get("status") == s) for s in ("confirmada", "refutada", "descartada", "abierta", "inconclusa")}
        names = {"confirmada": ("confirmada", "confirmadas"), "refutada": ("refutada", "refutadas"),
                 "descartada": ("retirada", "retiradas"), "abierta": ("abierta", "abiertas"),
                 "inconclusa": ("inconclusa", "inconclusas")}
        rows.append(("Hipótesis", " · ".join(_plural(n, *names[s]) for s, n in by.items() if n) or "sin estado", 1))
    q = (_read_json(enc / "quality.json") or {}).get("delta") if isinstance(_read_json(enc / "quality.json"), dict) else None
    cc = (q or {}).get("cc_per_function") if isinstance(q, dict) else None
    if isinstance(cc, dict) and cc.get("change_pct") is not None:
        rows.append(("Calidad", f"complejidad por función: {cc.get('before')} antes, {cc.get('after')} ahora "
                     f"({cc['change_pct']:+g} %)", 1))
    if st.get("route") != "forge":
        rows.append(("Producto", _run_text(root, st, cards), 2))
    return rows


# ------------------------------------------------------------------ tarjeta de etapa
def stage_cards(cards: list[dict], cycle: int, stage: str) -> list[dict]:
    return [c for c in cards if c.get("cycle") == cycle and c.get("stage") == stage]


def _decisions_total(root: Path) -> tuple[int, str]:
    try:
        from . import decisions as dc
        return len(dc.summary(root)["pending"]), dc.report_path(root).relative_to(root).as_posix()
    except Exception:
        return 0, f"{DEFAULT_OUTPUT}/memoria/decisiones-piloto.md"


def render_stage(root, st: dict, stage: str, cards: list[dict] | None = None, closed: bool = True) -> str:
    """La tarjeta de una etapa: lo que dejaron sus fases, lo que midió el kernel y la etapa que sigue."""
    from .hooks.check_policy import STAGES
    root = Path(root)
    cyc = int(st.get("cycle") or 1)
    mine = stage_cards(load(root) if cards is None else cards, cyc, stage)
    if not mine:
        return f"La etapa {stage} no tiene fases cerradas en el ciclo {cyc}."
    last = mine[-1]
    high = [h for c in mine for h in (c.get("decisions") or {}).get("high") or []]
    taken = sum(len((c.get("decisions") or {}).get("ids") or []) for c in mine)
    pending, report = _decisions_total(root)
    dec = f"{taken} sin preguntar en la etapa" if taken else "ninguna sin preguntar en la etapa"
    if pending:
        dec += f" · {pending} por revisar → {report}"
    secs = [c["seconds"] for c in mine if isinstance(c.get("seconds"), (int, float))]
    toks = sum(c.get("tokens") or 0 for c in mine)
    arts = list(dict.fromkeys(a for c in mine for a in c.get("artifacts") or []))
    nxt = last.get("next") or {}
    if not closed:
        then = f"la etapa sigue abierta: falta {nxt.get('phase')}"
    elif nxt.get("stage"):
        phases = [p for p in STAGES[nxt["stage"]][1] if p != "init"] if nxt["stage"] in STAGES else []
        then = f"{nxt['stage']} con {nxt.get('command')}" + (f": {', '.join(phases)}" if phases else "")
    else:
        then = "el ciclo concluyó: mira la tarjeta del ciclo"
    command = STAGES[stage][0] if stage in STAGES else ""
    head = " · ".join(x for x in (f"Etapa {'cerrada' if closed else 'en curso'} · {stage} ({command})", f"ciclo {cyc}",
                                  f"ruta {st['route']}" if st.get("route") else "") if x)
    out = [_rule(head, "═"),
           *_row("Fases", f"{len(mine)}: " + ", ".join(c["phase"] for c in mine)),
           *_row("Resultado", last.get("summary") or "la última fase avanzó sin handoff", lines=2),
           *_row("Archivos", _plural(len(arts), "entregado", "entregados") + " en la etapa" if arts else "ninguno declarado"),
           *_row("Claims", _claims_text(last.get("claims"), added=False))]
    for label, text, lines in _stage_facts(root, st, stage, mine):
        out += _row(label, text, lines=lines)
    out += [*_row("Pendiente", _open_text(mine), lines=2), *_row("Decisiones", dec, lines=2)]
    for h in high[:3]:
        out += _row("  alto", f"{h['id']} · {_cut(h['question'], 60)} → {_cut(h['chosen'], 50)}", lines=2)
    if len(high) > 3:
        out += _row("", f"y {len(high) - 3} más de impacto alto (`encorelab decide list`)")
    out += [*_row("Duración", _cost_text(sum(secs) if secs else None, toks)), *_row("Sigue", then), _rule("", "═")]
    return "\n".join(out)


# ------------------------------------------------------------------ el siguiente paso, según la ruta
def next_step(st: dict) -> dict:
    """Qué hacer con el ciclo concluido. Depende de la ruta: no es lo mismo terminar de entender que terminar de construir."""
    route, folder = st.get("route"), st.get("next_folder") or DEFAULT_NEXT
    if route == "forge":
        return {"command": "/encoreloop evolve",
                "what": "abre el ciclo que construye a partir de esta documentación: ahí eliges evolucionar, reconstruir o migrar",
                "why": "esta ruta entiende y documenta el sistema, no construye nada. El ciclo siguiente puede reutilizar "
                       "la Forja en vez de repetirla",
                "first": "",
                "also": "si solo buscabas la documentación, el trabajo termina aquí: `/encoreloop check` la pone al día "
                        "cuando el código cambie"}
    if route == "nuevo":
        return {"command": "/encoreloop evolve",
                "what": f"abre la siguiente vuelta de la idea sobre lo ya construido en {folder}/ (Idea, Giro, Oficio y Obra, "
                        "solo lo que cambia)",
                "why": "aquí no hay un sistema anterior que forjar: mejorar el producto es dar otra vuelta a la idea",
                "first": f"prueba el producto en {folder}/ y responde las decisiones que quedaron por revisar",
                "also": ""}
    return {"command": "/encoreloop evolve",
            "what": "abre el siguiente encore con lo aprendido en este ciclo",
            "why": "el sistema ya está forjado, así que `/encoreforge` no hace falta otra vez: el ciclo siguiente reutiliza "
                   "esa Forja, y `/encoreloop check` avisa si las specs dejaron de coincidir con el código",
            "first": f"revisa la versión nueva en {folder}/ y responde las decisiones que quedaron por revisar",
            "also": ""}


def next_step_line(st: dict) -> str:
    """Una línea para ``encorelab resume`` con el ciclo concluido."""
    n = next_step(st)
    return (f"Ciclo concluido. Siguiente: {n['command']}, que {n['what']}. Por qué: {n['why']}."
            + (f" Antes: {n['first']}." if n["first"] else "") + (f" Además: {n['also']}." if n["also"] else ""))


# ------------------------------------------------------------------ tarjeta del ciclo
def render_cycle(root, st: dict, cards: list[dict] | None = None) -> str:
    """El resumen del ciclo en una pantalla: una fila por etapa, lo que midió el kernel, el producto y lo que sigue."""
    from .hooks.check_policy import STAGES
    from .memory import ROUTE_LABEL
    root = Path(root)
    cyc = int(st.get("cycle") or 1)
    mine = [c for c in (load(root) if cards is None else cards) if c.get("cycle") == cyc]
    done = st.get("phase") == "concluido"
    route = st.get("route")
    head = f"Ciclo {cyc} {'concluido' if done else 'en curso'}" + (f" · ruta {route}: {ROUTE_LABEL.get(route, '')}" if route else "")
    out = [_rule(head, "═"), f"{'Etapa':<{LABEL}}{'Fases':<7}{'Duración':<16}{'Decis.':<8}Qué dejó"]
    phases = seconds = taken = 0
    for stage in STAGES:
        rows = stage_cards(mine, cyc, stage)
        if not rows:
            continue
        secs = [c["seconds"] for c in rows if isinstance(c.get("seconds"), (int, float))]
        n = sum(len((c.get("decisions") or {}).get("ids") or []) for c in rows)
        phases, seconds, taken = phases + len(rows), seconds + sum(secs), taken + n
        out.append(f"{stage:<{LABEL}}{len(rows):<7}{_dur(sum(secs) if secs else None):<16}{n:<8}"
                   + _cut(rows[-1].get("summary") or "sin resumen", WIDTH - LABEL - 31))
    if not mine:
        out.append("Todavía no se cierra ninguna fase en este ciclo.")
        return "\n".join([*out, _rule("", "═")])
    out.append(f"{'Total':<{LABEL}}{phases:<7}{_dur(seconds):<16}{taken:<8}"
               + (_tokens(sum(c.get("tokens") or 0 for c in mine)) + " declarados" if any(c.get("tokens") for c in mine) else ""))
    out.append(_rule("", "─"))
    out += _row("Claims", _claims_text(mine[-1].get("claims"), added=False))
    facts = _delivery_facts(root, st, mine) if any(c.get("stage") == "Obra" for c in mine) else []
    if route == "forge" or not facts:
        folder = st.get("output_folder") or DEFAULT_OUTPUT
        facts = [x for x in _stage_facts(root, st, "Forja", mine) if x[0] != "Datos"] if any(c.get("stage") == "Forja" for c in mine) else []
        if route == "forge":
            facts.append(("Producto", f"la documentación del sistema en {folder}/ (empieza por {folder}/confidence-report.md)", 2))
    for label, text, lines in facts:
        out += _row(label, text, lines=lines)
    pending, report = _decisions_total(root)
    high = [h for c in mine for h in (c.get("decisions") or {}).get("high") or []]
    dec = f"{taken} sin preguntar" + (f" ({len(high)} de impacto alto)" if high else "")
    out += _row("Decisiones", dec + (f" · {pending} por revisar → {report}" if pending else " · ninguna por revisar"), lines=2)
    forced = [c["phase"] for c in mine if c.get("forced")]
    if forced:
        out += _row("Alertas", "⚠ compuertas forzadas en: " + ", ".join(forced))
    if done:
        n = next_step(st)
        out += [*_row("Siguiente", f"{n['command']} · {n['what']}", lines=2), *_row("Por qué", n["why"], lines=2)]
        for label, key in (("Antes", "first"), ("Además", "also")):
            if n[key]:
                out += _row(label, n[key], lines=2)
    else:
        last = mine[-1].get("next") or {}
        out += _row("Sigue", f"{last.get('stage') or '—'} con {last.get('command') or '—'} (fase {last.get('phase')})")
    return "\n".join([*out, _rule("", "═")])


# ------------------------------------------------------------------ lo que se guarda para la persona
def report_path(root, st: dict) -> Path:
    return Path(root) / (st.get("output_folder") or DEFAULT_OUTPUT) / "memoria" / REPORT


def append_report(root, st: dict, title: str, text: str) -> Path:
    """Deja la tarjeta en ``memoria/resumen-etapas.md``, tal como se mostró en pantalla."""
    p = report_path(root, st)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text(f"# Resumen por etapas · {st.get('project') or 'EncoreLab'}\n\n"
                     "_Lo escribe el kernel al cerrar cada fase, cada etapa y el ciclo. Son las mismas tarjetas que se "
                     "muestran en pantalla; el detalle está en `bitacora.md` y en los handoffs._\n", encoding="utf-8")
    with p.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {_now()[:16].replace('T', ' ')} · ciclo {st.get('cycle', 1)} · {title}\n\n```text\n{text}\n```\n")
    return p


def on_advance(sm, prev: str, nxt: str, handoff: dict | None = None, forced: bool = False) -> list[str]:
    """Lo que ``encorelab state advance`` muestra al cerrar una fase: su tarjeta, la de la etapa si cerró y la del
    ciclo si concluyó, cada una seguida de lo que el agente tiene que hacer con ella. También las guarda."""
    from .hooks.check_policy import stage_of
    from .state.machine import work_mode
    root, st = Path(sm.root), sm.state
    card = record_phase(sm, prev, nxt, handoff, forced)
    cards = load(root)
    stage, after = stage_of(prev), stage_of(nxt)
    if stage and stage != after:                         # cerró la etapa: su tarjeta incluye lo de esta última fase
        out = [render_stage(root, st, stage, cards)]
        append_report(root, st, f"etapa {stage} cerrada (última fase: {prev})", out[0])
    else:
        out = [render_phase(card)]
        append_report(root, st, f"fase {prev}", out[0])
    if nxt == "concluido":
        text = render_cycle(root, st, cards)
        append_report(root, st, "ciclo concluido", text)
        out.append(text)
    out.append(SHOW if len(out) == 1 else SHOW.replace("la tarjeta", "las tarjetas").replace("es lo que", "son lo que"))
    if work_mode(st) == "piloto" and stage and after and stage != after:
        out.append(PILOT_STAGE.format(stage=after, command=_stage_command(after)))
    return out


def recap(sm, what: str = "last", stage: str | None = None) -> str:
    """Vuelve a mostrar las tarjetas: la última fase (``last``), una etapa (``stage``) o el ciclo (``cycle``)."""
    from .hooks.check_policy import stage_of
    root, st = Path(sm.root), sm.state
    cards = load(root)
    cyc = int(st.get("cycle") or 1)
    mine = [c for c in cards if c.get("cycle") == cyc]
    if what == "cycle":
        return render_cycle(root, st, cards)
    if what == "stage":
        name = stage or (mine[-1].get("stage") if mine else None)
        if not name:
            return f"Todavía no se cierra ninguna fase en el ciclo {cyc}."
        closed = stage_of(st.get("phase")) != name
        return render_stage(root, st, name, cards, closed=closed)
    if not mine:
        return f"Todavía no se cierra ninguna fase en el ciclo {cyc}."
    last = mine[-1]
    after = (last.get("next") or {}).get("stage")
    closed = bool(last.get("stage")) and last.get("stage") != after and stage_of(st.get("phase")) != last.get("stage")
    out = [render_stage(root, st, last["stage"], cards) if closed else render_phase(last)]
    if st.get("phase") == "concluido":
        out.append(render_cycle(root, st, cards))
    return "\n".join(out)
