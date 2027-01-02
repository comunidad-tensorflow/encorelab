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
from . import routes
from .idioma import constantes, count, lectura, lectura_todos, texto

_K = constantes(globals(), "cards")

FILE = f"{ENCORE_DIR}/cards.json"
REPORT = "resumen-etapas.md"
WIDTH = 96               # ancho de la tarjeta: cabe en una terminal corriente sin cortar las líneas
LABEL = 12               # columna de las etiquetas: crece si una etiqueta del idioma activo no cabe (`routes.fit`)
MODE_LABEL = _K("MODE_LABEL", lambda: {"paso": texto("cards.mode_label.paso"), "etapa": texto("cards.mode_label.etapa"),
    "piloto": texto("cards.mode_label.piloto")})
SHOW = _K("SHOW")
PILOT_STAGE = _K("PILOT_STAGE")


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
        return texto("cards.dur.sin_dato")
    m = int(round(seconds / 60))
    if m < 1:
        return texto("cards.dur.menos_de_1_min")
    return texto("cards.dur.min", m=m) if m < 60 else texto("cards.dur.h_min", m=m // 60, m2=format(m % 60, '02d'))


def _decimal(number: str) -> str:
    """Un número escrito con punto, con el signo decimal del idioma activo (``lectura/cards.json`` → ``numeros``)."""
    mark = lectura("cards.numeros.decimal")
    return number.replace(".", mark) if isinstance(mark, str) and mark else number


def _measure(x) -> str:
    """Una medida (la complejidad, cuánto cambió) con el signo decimal del idioma activo. En español lleva punto,
    como siempre se mostró, y los tokens llevan coma: por eso es otra entrada de la tabla."""
    mark = lectura("cards.numeros.decimal_medidas")
    return str(x).replace(".", mark) if isinstance(mark, str) and mark else str(x)


def _tokens(n) -> str:
    if not isinstance(n, (int, float)) or n <= 0:
        return ""
    if n >= 1_000_000:
        shown = f"{n / 1_000_000:.1f}"
        # de 1 a menos de 2, contado como se muestra: hay idiomas que dicen ahí «1,5 milhão» y después «2,0 milhões»
        return (texto("cards.tokens.un_millon", n=_decimal(shown)) if float(shown) < 2
                else texto("cards.tokens.millones_de_tokens", n=_decimal(shown)))
    if n >= 1000:
        return texto("cards.tokens.mil_tokens", n=round(n / 1000))
    return texto("cards.tokens.un_token") if int(n) == 1 else texto("cards.tokens.tokens", n=int(n))


def _pct(x) -> str:
    if not isinstance(x, (int, float)):
        return texto("cards.pct.n_d")
    shape = lectura("cards.numeros.por_ciento")          # cómo se escribe un porcentaje en el idioma activo
    return (shape if isinstance(shape, str) and "{n}" in shape else "{n} %").replace("{n}", f"{x * 100:.0f}")


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _row(label: str, text: str, lines: int = 1, wide: int = LABEL) -> list[str]:
    """Una fila ``Etiqueta    texto``; si el texto no cabe sigue en la línea de abajo (hasta ``lines``), alineado."""
    body = textwrap.wrap(_flat(text) or "—", width=WIDTH - wide, max_lines=lines, placeholder="…",
                         break_on_hyphens=False) or ["—"]
    return [f"{label:<{wide}}{body[0]}", *(" " * wide + x for x in body[1:])]


def _rows(rows: list[tuple], wide: int | None = None) -> list[str]:
    """Las filas ``(etiqueta, texto, líneas)`` de una tarjeta, todas con la misma columna de etiquetas: la de siempre
    o, si una etiqueta del idioma activo no cabe, una más ancha."""
    wide = wide or routes.fit(LABEL, [r[0] for r in rows])
    return [line for label, text, lines in rows for line in _row(label, text, lines, wide)]


def _rule(title: str = "", ch: str = "━") -> str:
    if not title:
        return ch * WIDTH
    title = _cut(title, WIDTH - 8)
    return f"{ch * 2} {title} " + ch * max(2, WIDTH - len(title) - 4)


def _who(alias, agent) -> str:
    return f"{alias} ({agent})" if alias and agent else (agent or alias or "—")


def _alias(phase, saved=None):
    """El alias de quien trabaja en una fase, en el idioma de ahora. El registro guarda la fase y el agente, que no
    cambian; el alias que quedó escrito está en el idioma de ese día y solo vale si la fase ya no se conoce."""
    from .state.machine import PHASES
    return (PHASES.get(phase) or {}).get("alias") or saved


def shown(card: dict) -> dict:
    """Un registro de ``cards.json`` como se muestra hoy: los alias salen de la fase, no de lo que quedó escrito."""
    nxt = card.get("next") if isinstance(card.get("next"), dict) else None
    out = {**card, "alias": _alias(card.get("phase"), card.get("alias"))}
    if nxt is not None:
        out["next"] = {**nxt, "alias": _alias(nxt.get("phase"), nxt.get("alias"))}
    return out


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


def record_phase(sm, prev: str, nxt: str, handoff: dict | None = None, forced: bool = False) -> dict:
    """Arma el registro de la fase que se acaba de cerrar, lo guarda y lo devuelve."""
    from .hooks.check_policy import command_of, stage_of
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
                 "command": command_of(nxt)},
    }
    cards = [c for c in load(root) if not (c.get("cycle") == card["cycle"] and c.get("phase") == prev)]
    cards.append(card)
    _save(root, cards)
    return card


# ------------------------------------------------------------------ filas comunes
def _claims_text(c: dict | None, added: bool = True) -> str:
    if c is None:
        return texto("cards.claims_text.no_pude_leer_las_claims")
    if not c.get("total"):
        return texto("cards.claims_text.todavia_no_hay_claims")
    text = texto("cards.claims_text.firme_al_ojimetro_cacho", confirmed=c['confirmed'], inferred=c['inferred'], gap=c['gap'])
    if c.get("blocking"):
        text += f" ({_plural(c['blocking'], texto('cards.claims_text.bloqueante'), texto('cards.claims_text.bloqueantes'))})"
    if added and c.get("added"):
        text += texto("cards.claims_text.en_esta_fase", added=c['added'])
    return text


def _open_text(cards: list[dict]) -> str:
    """Lo que las fases dejaron abierto: cuántas preguntas, riesgos y puntos sin resolver, y el primero de ellos."""
    parts, first = [], ""
    for key, one, many in (("open_questions", texto("cards.open_text.pregunta_abierta"),
        texto("cards.open_text.preguntas_abiertas")), ("risks", texto("cards.open_text.riesgo"),
        texto("cards.open_text.riesgos")),
                           ("unresolved", texto("cards.open_text.punto_sin_resolver"),
                                   texto("cards.open_text.puntos_sin_resolver"))):
        items = [x for c in cards for x in c.get(key) or []]
        if items:
            parts.append(_plural(len(items), one, many))
            first = first or items[0]
    text = (" · ".join(parts) + texto("cards.open_text.el_primero", first=_cut(first, 70)) if parts
            else texto("cards.open_text.nada_quedo_abierto"))
    forced = [c.get("phase") for c in cards if c.get("forced")]
    return (texto("cards.open_text.compuerta_forzada_en", forced=', '.join(str(routes.phase_name(x)) for x in forced)) if forced else "") + text


def _cost_text(seconds, tokens) -> str:
    tok = _tokens(tokens)
    return _dur(seconds) + (texto("cards.cost_text.declarados", tok=tok) if tok else "")


# ------------------------------------------------------------------ tarjeta de fase
def render_phase(card: dict) -> str:
    """La tarjeta de una fase: siempre las mismas ocho filas, en el mismo orden."""
    card = shown(card)
    pos, nxt, d = card.get("position"), card.get("next") or {}, card.get("decisions")
    where = " · ".join(x for x in (
        routes.stage_name(card.get("stage")) or "—", texto("cards.render_phase.fase_de", pos=pos[0], pos2=pos[1]) if pos else "",
            texto("cards.render_phase.ciclo",
              cycle=card.get('cycle', 1)),
        texto("cards.render_phase.ruta", route=card['route']) if card.get("route") else "", MODE_LABEL.get(card.get("mode"),
            "")) if x)
    arts = card.get("artifacts") or []
    files = texto("cards.render_phase.ninguno_declarado") if not arts else (
        f"{len(arts)} · " + ", ".join(arts[:2]) + (f" (+{len(arts) - 2})" if len(arts) > 2 else ""))
    if d is None:
        dec = texto("cards.render_phase.no_pude_leer_el_registro")
    else:
        high = [x["id"] for x in d.get("high") or []]
        dec = (texto("cards.render_phase.sin_preguntar_en_esta_fase",
            n_ids=len(d['ids'])) + (texto("cards.render_phase.impacto_alto",
              high=', '.join(high)) if high else "")
               if d.get("ids") else texto("cards.render_phase.ninguna_en_esta_fase"))
        if d.get("pending_total"):
            dec += texto("cards.render_phase.por_revisar_en_total", pending_total=d['pending_total'])
    if not nxt.get("stage"):
        then = texto("cards.render_phase.ciclo_concluido")
    elif nxt["stage"] == card.get("stage"):
        then = texto("cards.render_phase.misma_etapa_sin_pausa",
              phase=routes.phase_name(nxt['phase']), who=_who(nxt.get('alias'), nxt.get('agent')))
    else:
        then = texto("cards.render_phase.etapa_con",
              stage=routes.stage_name(nxt['stage']), command=nxt.get('command'), phase=routes.phase_name(nxt['phase']),
              who=_who(nxt.get('alias'), nxt.get('agent')))
    return "\n".join([
        _rule(texto("cards.render_phase.fase_cerrada",
              phase=routes.phase_name(card.get('phase')), who=_who(card.get('alias'), card.get('agent')))),
        *_rows([
            (texto("cards.render_phase.etapa"), where, 1),
            (texto("cards.render_phase.que_hizo"),
                card.get("summary") or texto("cards.render_phase.avanzo_sin_handoff_no_hay"), 2),
            (texto("cards.render_phase.archivos"), files, 1),
            (texto("cards.render_phase.claims"), _claims_text(card.get("claims")), 1),
            (texto("cards.render_phase.decisiones"), dec, 1),
            (texto("cards.render_phase.pendiente"), _open_text([card]), 2),
            (texto("cards.render_phase.duracion"), _cost_text(card.get("seconds"), card.get("tokens")), 1),
            (texto("cards.render_phase.sigue"), then, 1),
        ]),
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
    # el nombre de la guía lo elige quien construye: se reconoce el de cualquier idioma (`lectura/cards.json` → `guias`)
    readme = next((f"{folder}/{n}" for n in lectura_todos("cards.guias") if (root / folder / n).exists()), None)
    if not (root / folder).exists():
        return texto("cards.run_text.todavia_no_existe", folder=folder)
    if run:
        how = texto("cards.run_text.como_ejecutarlo") + " ; ".join(run[:3])
    else:
        how = texto("cards.run_text.la_entrega_no_declaro_como") + ("" if readme else texto("cards.run_text.pideselo_a_encorebuild"))
    return f"{folder}/ · {how}" + (texto("cards.run_text.guia", readme=readme) if readme else "")


def _stage_facts(root: Path, st: dict, stage: str, cards: list[dict]) -> list[tuple[str, str, str, int]]:
    """Filas que solo tienen sentido en una etapa: lo que midió el kernel ahí. Una fila solo si el dato existe.

    Cada fila es ``(código, etiqueta, texto, líneas)``. El código (``datos``, ``seguridad``…) no cambia con el idioma:
    con él se elige o se descarta una fila; la etiqueta es solo lo que se muestra."""
    enc, rows = root / ENCORE_DIR, []
    if stage == "Preflight":
        from .memory import ROUTE_LABEL, brief_goal
        route = st.get("route")
        if route:
            rows.append(("ruta", texto("cards.stage_facts.ruta"), f"{route} · {ROUTE_LABEL.get(route, '')}", 1))
        goal = brief_goal(root)
        if goal.get("objective"):
            rows.append(("objetivo", texto("cards.stage_facts.objetivo"), goal["objective"], 2))
    if stage == "Forja":
        rec = _read_json(enc / "review" / "reconcile.json")
        if isinstance(rec, dict):
            who = _plural(int(rec.get("reviewers") or 0), texto("cards.stage_facts.fiscal"), texto("cards.stage_facts.fiscales_2"))
            agree, made_up = _pct(rec.get("agreement_rate")), _pct(rec.get("hallucination_rate"))
            rows.append(("fiscales", texto("cards.stage_facts.fiscales"), count(rec.get("sampled", 0),
                texto("cards.stage_facts.muestra_de_una_claim", plural=who, pct=agree, pct2=made_up),
                texto("cards.stage_facts.muestra_de_claims_acuerdo_alucinacion",
                      plural=who, sampled=rec.get("sampled", 0), pct=agree, pct2=made_up)), 1))
        db = _read_json(enc / "db-legacy.json")
        if isinstance(db, dict):
            rows.append(("datos", texto("cards.stage_facts.datos"), texto("cards.stage_facts.en_la_base_del_sistema",
                  plural=_plural(len(db.get('tables') or []), texto("cards.stage_facts.tabla"),
                      texto("cards.stage_facts.tablas")),
                  plural2=_plural(len(db.get('findings') or []), texto("cards.stage_facts.hallazgo"),
                      texto("cards.stage_facts.hallazgos"))), 1))
        sec = _read_json(enc / "security-legacy.json")
        if isinstance(sec, dict):
            n = sec.get("counts") or {}
            rows.append(("seguridad", texto("cards.stage_facts.seguridad"), texto("cards.stage_facts.sistema_original_no_se_toca",
                  plural=_plural(int(sec.get('total') or 0), texto("cards.stage_facts.hallazgo"),
                      texto("cards.stage_facts.hallazgos")),
                  critica=count(n.get("critica", 0), texto("cards.stage_facts.un_critico"),
                                texto("cards.stage_facts.criticos", n=n.get("critica", 0))),
                  alta=count(n.get("alta", 0), texto("cards.stage_facts.un_alto"),
                             texto("cards.stage_facts.altos", n=n.get("alta", 0)))), 2))
    if stage == "Giro":
        hyp = _hypotheses(root)
        if hyp:
            rows.append(("hipotesis", texto("cards.stage_facts.hipotesis"),
                f"{_plural(len(hyp), texto('cards.stage_facts.apuesta_declarada'), texto('cards.stage_facts.apuestas_declaradas'))}: "
                         + ", ".join(str(x.get("id")) for x in hyp[:6]) + (" …" if len(hyp) > 6 else ""), 1))
        db = _read_json(enc / "db-target.json")
        if isinstance(db, dict):
            tables = _plural(len(db.get("tables") or []), texto("cards.stage_facts.tabla"), texto("cards.stage_facts.tablas"))
            high = int(db.get("open_high") or 0)
            rows.append(("datos", texto("cards.stage_facts.datos"), count(high,
                texto("cards.stage_facts.esquema_nuevo_con_un_problema_alto", plural=tables),
                texto("cards.stage_facts.esquema_nuevo_con_problemas_altos", plural=tables, dato=high)), 1))
    if stage == "Obra":
        rows += _delivery_facts(root, st, cards)
    return rows


def _delivery_facts(root: Path, st: dict, cards: list[dict]) -> list[tuple[str, str, str, int]]:
    enc, rows = root / ENCORE_DIR, []
    par = _read_json(enc / "parity-report.json")
    if isinstance(par, dict) and par.get("scenarios"):
        rows.append(("paridad", texto("cards.delivery_facts.paridad"), count(par["scenarios"],
            texto("cards.delivery_facts.de_un_escenario_pasa", passed=par.get("passed", 0)),
            texto("cards.delivery_facts.de_escenarios_pasan", passed=par.get("passed", 0), scenarios=par["scenarios"]))
                     + ("" if par.get("ok") else texto("cards.delivery_facts.no_cierra") + _cut("; ".join(par.get("reasons") or []),
                         60)), 1))
    sec = _read_json(enc / "security-target.json")
    if isinstance(sec, dict):
        found = _plural(int(sec.get("total") or 0), texto("cards.delivery_facts.hallazgo"), texto("cards.delivery_facts.hallazgos"))
        left = int(sec.get("open_blocking") or 0)
        rows.append(("seguridad", texto("cards.delivery_facts.seguridad"), count(left,
            texto("cards.delivery_facts.version_nueva_un_critico_o_alto", plural=found),
            texto("cards.delivery_facts.version_nueva_criticos_o_altos", dato=left, plural=found)), 1))
    hyp = _hypotheses(root)
    if hyp:
        by = {s: sum(1 for x in hyp if x.get("status") == s) for s in ("confirmada", "refutada", "descartada", "abierta", "inconclusa")}
        names = {"confirmada": (texto("cards.delivery_facts.confirmada"), texto("cards.delivery_facts.confirmadas")),
            "refutada": (texto("cards.delivery_facts.refutada"), texto("cards.delivery_facts.refutadas")),
                 "descartada": (texto("cards.delivery_facts.retirada"), texto("cards.delivery_facts.retiradas")),
                     "abierta": (texto("cards.delivery_facts.abierta"), texto("cards.delivery_facts.abiertas")),
                 "inconclusa": (texto("cards.delivery_facts.inconclusa"), texto("cards.delivery_facts.inconclusas"))}
        rows.append(("hipotesis", texto("cards.delivery_facts.hipotesis"), " · ".join(_plural(n, *names[s]) for s,
            n in by.items() if n) or texto("cards.delivery_facts.sin_estado"), 1))
    q = (_read_json(enc / "quality.json") or {}).get("delta") if isinstance(_read_json(enc / "quality.json"), dict) else None
    cc = (q or {}).get("cc_per_function") if isinstance(q, dict) else None
    if isinstance(cc, dict) and cc.get("change_pct") is not None:
        rows.append(("calidad", texto("cards.delivery_facts.calidad"), texto("cards.delivery_facts.complejidad_por_funcion_antes_ahora",
              before=_measure(cc.get('before')), after=_measure(cc.get('after')),
              change_pct=_measure(format(cc['change_pct'], '+g'))), 1))
    if st.get("route") != "forge":
        rows.append(("producto", texto("cards.delivery_facts.producto"), _run_text(root, st, cards), 2))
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
        return texto("cards.render_stage.la_etapa_no_tiene_fases", stage=routes.stage_name(stage), cyc=cyc)
    last = mine[-1]
    high = [h for c in mine for h in (c.get("decisions") or {}).get("high") or []]
    taken = sum(len((c.get("decisions") or {}).get("ids") or []) for c in mine)
    pending, report = _decisions_total(root)
    dec = texto("cards.render_stage.sin_preguntar_en_la_etapa",
        taken=taken) if taken else texto("cards.render_stage.ninguna_sin_preguntar_en_la")
    if pending:
        dec += texto("cards.render_stage.por_revisar", pending=pending, report=report)
    secs = [c["seconds"] for c in mine if isinstance(c.get("seconds"), (int, float))]
    toks = sum(c.get("tokens") or 0 for c in mine)
    arts = list(dict.fromkeys(a for c in mine for a in c.get("artifacts") or []))
    nxt = last.get("next") or {}
    if not closed:
        then = texto("cards.render_stage.la_etapa_sigue_abierta_falta", phase=routes.phase_name(nxt.get('phase')))
    elif nxt.get("stage"):
        phases = [routes.phase_name(p) for p in STAGES[nxt["stage"]][1] if p != "init"] if nxt["stage"] in STAGES else []
        then = texto("cards.render_stage.con", stage=routes.stage_name(nxt['stage']),
            command=nxt.get('command')) + (f": {', '.join(phases)}" if phases else "")
    else:
        then = texto("cards.render_stage.el_ciclo_concluyo_mira_la")
    command = STAGES[stage][0] if stage in STAGES else ""
    head = " · ".join(x for x in (texto("cards.render_stage.etapa",
          dato=texto("cards.render_stage.cerrada") if closed else texto("cards.render_stage.en_curso"),
          stage=routes.stage_name(stage), command=command), texto("cards.render_stage.ciclo",
          cyc=cyc),
                                  texto("cards.render_stage.ruta", route=st['route']) if st.get("route") else "") if x)
    rows = [(texto("cards.render_stage.fases"), f"{len(mine)}: " + ", ".join(routes.phase_name(c["phase"]) for c in mine), 1),
            (texto("cards.render_stage.resultado"),
                last.get("summary") or texto("cards.render_stage.la_ultima_fase_avanzo_sin"), 2),
            (texto("cards.render_stage.archivos"), _plural(len(arts), texto("cards.render_stage.entregado"),
                texto("cards.render_stage.entregados")) + texto("cards.render_stage.en_la_etapa") if arts else texto("cards.render_stage.ninguno_declarado"), 1),
            (texto("cards.render_stage.claims"), _claims_text(last.get("claims"), added=False), 1)]
    rows += [fact[1:] for fact in _stage_facts(root, st, stage, mine)]
    rows += [(texto("cards.render_stage.pendiente"), _open_text(mine), 2),
             (texto("cards.render_stage.decisiones"), dec, 2)]
    for h in high[:3]:
        rows.append((texto("cards.render_stage.alto"), f"{h['id']} · {_cut(h['question'], 60)} → {_cut(h['chosen'], 50)}", 2))
    if len(high) > 3:
        rows.append(("", texto("cards.render_stage.y_mas_de_impacto_alto", n_high=len(high) - 3), 1))
    rows += [(texto("cards.render_stage.duracion"), _cost_text(sum(secs) if secs else None, toks), 1),
             (texto("cards.render_stage.sigue"), then, 1)]
    return "\n".join([_rule(head, "═"), *_rows(rows), _rule("", "═")])


# ------------------------------------------------------------------ el siguiente paso, según la ruta
def next_step(st: dict) -> dict:
    """Qué hacer con el ciclo concluido. Depende de la ruta: no es lo mismo terminar de entender que terminar de construir."""
    route, folder = st.get("route"), st.get("next_folder") or DEFAULT_NEXT
    if route == "forge":
        return {"command": "/encoreloop evolve",
                "what": texto("cards.next_step.abre_el_ciclo_que_construye"),
                "why": texto("cards.next_step.esta_ruta_entiende_y_documenta"),
                "first": "",
                "also": texto("cards.next_step.si_solo_buscabas_la_documentacion")}
    if route == "nuevo":
        return {"command": "/encoreloop evolve",
                "what": texto("cards.next_step.abre_la_siguiente_vuelta_de", folder=folder),
                "why": texto("cards.next_step.aqui_no_hay_un_sistema"),
                "first": texto("cards.next_step.prueba_el_producto_en_y", folder=folder),
                "also": ""}
    return {"command": "/encoreloop evolve",
            "what": texto("cards.next_step.abre_el_siguiente_encore_con"),
            "why": texto("cards.next_step.el_sistema_ya_esta_forjado"),
            "first": texto("cards.next_step.revisa_la_version_nueva_en", folder=folder),
            "also": ""}


def next_step_line(st: dict) -> str:
    """Una línea para ``encorelab resume`` con el ciclo concluido."""
    n = next_step(st)
    return (texto("cards.next_step_line.ciclo_concluido_siguiente_que_por",
          command=n['command'], what=n['what'], why=n['why'])
            + (texto("cards.next_step_line.antes",
                first=n['first']) if n["first"] else "") + (texto("cards.next_step_line.ademas",
                also=n['also']) if n["also"] else ""))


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
    head = texto("cards.render_cycle.ciclo",
          cyc=cyc,
              dato=texto("cards.render_cycle.concluido") if done else texto("cards.render_cycle.en_curso")) + (texto("cards.render_cycle.ruta",
          route=route, route_label=ROUTE_LABEL.get(route, '')) if route else "")
    # Primero se junta todo lo que va en la tarjeta y después se escribe: así las columnas tienen el ancho de siempre
    # o, si un rótulo o un nombre del idioma activo no cabe, el que haga falta para que nada quede pegado.
    table, phases, seconds, taken = [], 0, 0, 0
    for stage in STAGES:
        found = stage_cards(mine, cyc, stage)
        if not found:
            continue
        secs = [c["seconds"] for c in found if isinstance(c.get("seconds"), (int, float))]
        n = sum(len((c.get("decisions") or {}).get("ids") or []) for c in found)
        phases, seconds, taken = phases + len(found), seconds + sum(secs), taken + n
        table.append((routes.stage_name(stage), len(found), _dur(sum(secs) if secs else None), n,
                      found[-1].get("summary") or texto("cards.render_cycle.sin_resumen")))
    rows: list[tuple] = []
    if mine:
        rows.append((texto("cards.render_cycle.claims"), _claims_text(mine[-1].get("claims"), added=False), 1))
        facts = _delivery_facts(root, st, mine) if any(c.get("stage") == "Obra" for c in mine) else []
        if route == "forge" or not facts:
            folder = st.get("output_folder") or DEFAULT_OUTPUT
            # la fila de la base de datos se elige por su código, no por su rótulo, que cambia con el idioma
            facts = [x for x in _stage_facts(root, st, "Forja", mine) if x[0] != "datos"] if any(c.get("stage") == "Forja" for c in mine) else []
            if route == "forge":
                facts.append(("producto", texto("cards.render_cycle.producto"),
                    texto("cards.render_cycle.la_documentacion_del_sistema_en", folder=folder), 2))
        rows += [fact[1:] for fact in facts]
        pending, report = _decisions_total(root)
        high = [h for c in mine for h in (c.get("decisions") or {}).get("high") or []]
        dec = texto("cards.render_cycle.sin_preguntar", taken=taken) + (texto("cards.render_cycle.de_impacto_alto",
            n_high=len(high)) if high else "")
        rows.append((texto("cards.render_cycle.decisiones"), dec + (texto("cards.render_cycle.por_revisar", pending=pending,
            report=report) if pending else texto("cards.render_cycle.ninguna_por_revisar")), 2))
        forced = [routes.phase_name(c["phase"]) for c in mine if c.get("forced")]
        if forced:
            rows.append((texto("cards.render_cycle.alertas"),
                texto("cards.render_cycle.compuertas_forzadas_en") + ", ".join(forced), 1))
        if done:
            n = next_step(st)
            rows += [(texto("cards.render_cycle.siguiente"), f"{n['command']} · {n['what']}", 2),
                     (texto("cards.render_cycle.por_que"), n["why"], 2)]
            for label, key in ((texto("cards.render_cycle.antes"), "first"), (texto("cards.render_cycle.ademas"), "also")):
                if n[key]:
                    rows.append((label, n[key], 2))
        else:
            last = mine[-1].get("next") or {}
            rows.append((texto("cards.render_cycle.sigue"), texto("cards.render_cycle.con_fase",
                  dato=routes.stage_name(last.get('stage')) or '—', dato2=last.get('command') or '—', phase=routes.phase_name(last.get('phase'))), 1))
    total = texto("cards.render_cycle.total")
    heads = (texto("cards.render_cycle.etapa"), texto("cards.render_cycle.fases"), texto("cards.render_cycle.duracion"),
             texto("cards.render_cycle.decis"))
    wide = routes.fit(LABEL, [heads[0], total, *(t[0] for t in table), *(r[0] for r in rows)])
    cols = (routes.fit(7, [heads[1]]), routes.fit(16, [heads[2], _dur(seconds), *(t[2] for t in table)]),
            routes.fit(8, [heads[3]]))
    out = [_rule(head, "═"), texto("cards.render_cycle.que_dejo",
          dato=format(heads[0], f"<{wide}"), dato2=format(heads[1], f"<{cols[0]}"),
          dato3=format(heads[2], f"<{cols[1]}"), dato4=format(heads[3], f"<{cols[2]}"))]
    for name, closed, took, n, summary in table:
        out.append(f"{name:<{wide}}{closed:<{cols[0]}}{took:<{cols[1]}}{n:<{cols[2]}}"
                   + _cut(summary, WIDTH - wide - sum(cols)))
    if not mine:
        out.append(texto("cards.render_cycle.todavia_no_se_cierra_ninguna"))
        return "\n".join([*out, _rule("", "═")])
    out.append(f"{total:<{wide}}{phases:<{cols[0]}}{_dur(seconds):<{cols[1]}}{taken:<{cols[2]}}"
               + (_tokens(sum(c.get("tokens") or 0 for c in mine)) + texto("cards.render_cycle.declarados") if any(c.get("tokens") for c in mine) else ""))
    out.append(_rule("", "─"))
    return "\n".join([*out, *_rows(rows, wide), _rule("", "═")])


# ------------------------------------------------------------------ lo que se guarda para la persona
def report_path(root, st: dict) -> Path:
    return Path(root) / (st.get("output_folder") or DEFAULT_OUTPUT) / "memoria" / REPORT


def append_report(root, st: dict, title: str, text: str) -> Path:
    """Deja la tarjeta en ``memoria/resumen-etapas.md``, tal como se mostró en pantalla."""
    p = report_path(root, st)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text(texto("cards.append_report.resumen_por_etapas_lo_escribe", dato=st.get('project') or 'EncoreLab'),
            encoding="utf-8")
    with p.open("a", encoding="utf-8") as fh:
        fh.write(texto("cards.append_report.ciclo_text",
              replace=_now()[:16].replace('T', ' '), cycle=st.get('cycle', 1), title=title, text=text))
    return p


def on_advance(sm, prev: str, nxt: str, handoff: dict | None = None, forced: bool = False) -> list[str]:
    """Lo que ``encorelab state advance`` muestra al cerrar una fase: su tarjeta, la de la etapa si cerró y la del
    ciclo si concluyó, cada una seguida de lo que el agente tiene que hacer con ella. También las guarda."""
    from .hooks.check_policy import command_of, stage_of
    from .state.machine import work_mode
    root, st = Path(sm.root), sm.state
    card = record_phase(sm, prev, nxt, handoff, forced)
    cards = load(root)
    stage, after = stage_of(prev), stage_of(nxt)
    if stage and stage != after:                         # cerró la etapa: su tarjeta incluye lo de esta última fase
        out = [render_stage(root, st, stage, cards)]
        append_report(root, st, texto("cards.on_advance.etapa_cerrada_ultima_fase", stage=routes.stage_name(stage),
            prev=routes.phase_name(prev)), out[0])
    else:
        out = [render_phase(card)]
        append_report(root, st, texto("cards.on_advance.fase", prev=routes.phase_name(prev)), out[0])
    if nxt == "concluido":
        text = render_cycle(root, st, cards)
        append_report(root, st, texto("cards.on_advance.ciclo_concluido"), text)
        out.append(text)
    out.append(SHOW if len(out) == 1 else texto("cards.show_varias"))
    if work_mode(st) == "piloto" and stage and after and stage != after:
        out.append(PILOT_STAGE.format(stage=routes.stage_name(after), command=command_of(nxt)))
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
            return texto("cards.recap.todavia_no_se_cierra_ninguna", cyc=cyc)
        closed = stage_of(st.get("phase")) != name
        return render_stage(root, st, name, cards, closed=closed)
    if not mine:
        return texto("cards.recap.todavia_no_se_cierra_ninguna", cyc=cyc)
    last = mine[-1]
    after = (last.get("next") or {}).get("stage")
    closed = bool(last.get("stage")) and last.get("stage") != after and stage_of(st.get("phase")) != last.get("stage")
    out = [render_stage(root, st, last["stage"], cards) if closed else render_phase(last)]
    if st.get("phase") == "concluido":
        out.append(render_cycle(root, st, cards))
    return "\n".join(out)
