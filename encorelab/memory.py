"""Memoria compartida de los agentes: retomar después de ``/clear`` sabiendo dónde quedó el último.

El kernel la escribe solo, en cada ``encorelab state advance``, a partir del handoff del agente. Así no depende
de que el agente se acuerde: si la fase cerró, su entrada existe.

- ``<output>/memoria/bitacora.md``   historia legible del ciclo, una entrada por fase cerrada.
- ``<output>/memoria/decisiones.md`` decisiones declaradas en los handoffs (campo opcional ``decisions``).
- ``<output>/memoria/respuestas.md`` cada cacho que respondió una persona (``encorelab claims answer``).
- ``<output>/memoria/decisiones-piloto.md`` lo que el piloto automático decidió en vez de preguntar (``encorelab decide``).
- ``<output>/memoria/resumen-etapas.md`` las tarjetas que se muestran en pantalla al cerrar cada fase, cada etapa y el ciclo
  (``encorelab recap``; las arma ``cards.py``).
- Avance a mitad de fase: cada ``encorelab state checkpoint`` deja una línea en la bitácora.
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
        return json.loads(p.read_bytes())      # desde bytes: vale con BOM y en UTF-16 (lo que guarda PowerShell 5.1)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def memory_dir(root: Path, state: dict) -> Path:
    return Path(root) / (state.get("output_folder") or DEFAULT_OUTPUT) / "memoria"


def _bullets(items) -> list[str]:
    return [f"  - {x}" for x in (items or []) if str(x).strip()]


def record_advance(sm, prev: str, nxt: str, handoff: dict | None, forced: bool = False) -> None:
    """Agrega la entrada de la fase cerrada a la bitácora y actualiza ``resume.json``."""
    from .hooks.check_policy import command_of
    from .state.machine import PHASES
    h = handoff or {}
    root, st = sm.root, sm.state
    mem = memory_dir(root, st)
    spec, nspec = PHASES.get(prev, {}), PHASES.get(nxt, {})
    at = _now()
    bit = _ensure_bitacora(root, st)
    entry = [f"\n## {at[:16].replace('T', ' ')} · ciclo {st.get('cycle', 1)} · {prev} → {nxt}",
             f"- **Agente:** {h.get('agent') or spec.get('agent') or '—'} ({spec.get('alias', '')})" + (" · ⚠ compuerta forzada" if forced else ""),
             f"- **Qué hizo:** {str(h.get('summary', '')).strip() or '—'}"]
    if h.get("artifacts"):
        entry.append("- **Archivos:** " + ", ".join(f"`{a}`" for a in h["artifacts"]))
    for key, label in (("decisions", "Decisiones"), ("open_questions", "Preguntas abiertas"), ("risks", "Riesgos")):
        if h.get(key):
            entry += [f"- **{label}:**", *_bullets(h[key])]
    then = command_of(nxt) or nspec.get("command", "")       # el comando de la etapa: uno solo por etapa
    entry.append(f"- **Sigue:** {nspec.get('alias', nxt)} (`{nspec.get('agent') or '—'}`) con `{then}`")
    with bit.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry) + "\n")
    if h.get("decisions"):
        dec = mem / "decisiones.md"
        if not dec.exists():
            dec.write_text("# Decisiones del ciclo\n\n| Fecha | Fase | Quién | Decisión |\n|---|---|---|---|\n", encoding="utf-8")
        with dec.open("a", encoding="utf-8") as fh:
            for d in h["decisions"]:
                fh.write(f"| {at[:10]} | {prev} | {h.get('agent', '—')} | {str(d).replace('|', '¦')} |\n")
    old_progress = (_read_json(Path(root) / ENCORE_DIR / "resume.json") or {}).get("progress") or {}
    resume = {"schema": "encorelab.resume/1", "updated_at": at, "project": st.get("project"),
              "progress": {a: p for a, p in old_progress.items() if p.get("phase") not in (prev,)},
              "route": st.get("route"), "cycle": st.get("cycle", 1), "last_phase": prev,
              "last_agent": h.get("agent"), "last_summary": h.get("summary"), "artifacts": h.get("artifacts", []),
              "open_questions": h.get("open_questions", []), "phase": nxt, "next_agent": nspec.get("agent"),
              "next_alias": nspec.get("alias"), "next_command": then}
    p = Path(root) / ENCORE_DIR / "resume.json"
    p.write_text(json.dumps(resume, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _ensure_bitacora(root: Path, st: dict) -> Path:
    mem = memory_dir(root, st)
    mem.mkdir(parents=True, exist_ok=True)
    bit = mem / "bitacora.md"
    if not bit.exists():
        bit.write_text(f"# Bitácora · {st.get('project') or 'EncoreLab'}\n\n"
                       "_La escribe el kernel al cerrar cada fase. Todo agente la lee al entrar._\n", encoding="utf-8")
    return bit


def _update_resume(root: Path, **fields) -> None:
    p = Path(root) / ENCORE_DIR / "resume.json"
    data = _read_json(p)
    if not isinstance(data, dict) or not data:      # sin archivo, o con uno que no es un objeto: se empieza de nuevo
        data = {"schema": "encorelab.resume/1"}
    data.update(fields)
    data["updated_at"] = _now()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def record_checkpoint(sm, agent: str, data: dict) -> None:
    """Avance a mitad de fase: queda en la bitácora y en ``resume.json`` → ``progress``."""
    st = sm.state
    bit = _ensure_bitacora(sm.root, st)
    kv = " · ".join(f"{k}={v}" for k, v in data.items() if k != "updated_at") or "sin datos"
    with bit.open("a", encoding="utf-8") as fh:
        fh.write(f"\n- _{_now()[:16].replace('T', ' ')} · avance en «{sm.phase}» · {agent}: {kv}_\n")
    progress = saved_progress(sm.root)              # un `progress` que no es un objeto vale como si no hubiera avance
    progress[agent] = {"phase": sm.phase, **{k: v for k, v in data.items()}, "at": _now()}
    _update_resume(sm.root, progress=progress)


def saved_progress(root: Path) -> dict:
    """El avance a mitad de trabajo que guarda ``resume.json`` → ``progress``, por agente. Sin archivo, o con uno que no
    se puede leer o no trae esa forma: ``{}``."""
    data = _read_json(Path(root) / ENCORE_DIR / "resume.json")
    progress = data.get("progress") if isinstance(data, dict) else None
    return dict(progress) if isinstance(progress, dict) else {}


def put_progress(root: Path, entries: dict) -> None:
    """Deja en ``resume.json`` → ``progress`` el avance de cada agente como dice ``entries``: su entrada, o ``None`` para
    quitarla. Lo usa la ruta a la medida al terminar o al dejarse, para reponer el avance que había antes de ella y
    quitar el que nació mientras se recorría. Si nada cambia, no escribe nada."""
    progress = saved_progress(root)
    after = dict(progress)
    for agent, entry in entries.items():
        if isinstance(entry, dict):
            after[agent] = entry
        else:
            after.pop(agent, None)
    if after != progress:
        _update_resume(root, progress=after)


def forget_progress(root: Path, agents) -> None:
    """Quita de ``resume.json`` → ``progress`` el avance de esos agentes: su trabajo ya no está en curso. Sin archivo, o
    sin avance de esos agentes, no escribe nada."""
    put_progress(root, {agent: None for agent in agents})


def record_answer(root: Path, st: dict, claim_id: str, question: str | None, note: str, confidence: str, by: str) -> None:
    """Respuesta de una persona a un cacho: queda en ``respuestas.md`` y en la bitácora."""
    mem = memory_dir(root, st)
    _ensure_bitacora(root, st)
    resp = mem / "respuestas.md"
    if not resp.exists():
        resp.write_text("# Respuestas a los cachos\n\n| Fecha | Claim | Pregunta | Respuesta | Nueva confianza | Quién |\n|---|---|---|---|---|---|\n",
                        encoding="utf-8")
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    with resp.open("a", encoding="utf-8") as fh:
        fh.write(f"| {_now()[:10]} | {claim_id} | {clean(question)} | {clean(note)} | {confidence} | {by} |\n")
    with (mem / "bitacora.md").open("a", encoding="utf-8") as fh:
        fh.write(f"\n- _{_now()[:16].replace('T', ' ')} · respuesta a {claim_id} ({by}): {clean(note)[:160]}_\n")


def questions_view(root: Path, st: dict) -> dict:
    """Cachos pendientes y respondidos, leídos de las claims (la fuente de verdad)."""
    from .claims.store import ClaimStore
    out_dir = Path(root) / (st.get("output_folder") or DEFAULT_OUTPUT)
    pending, answered = [], []
    try:
        claims = ClaimStore(out_dir).load_all()
    except Exception:                                   # claims mal formadas no deben impedir retomar
        claims = []
    for c in claims:
        human = [h for h in c.history if h.get("by") == "human"]
        if c.confidence == "gap":
            pending.append({"id": c.id, "question": c.question or c.statement, "blocking": c.blocking})
        elif human or any(h.get("from") == "gap" for h in c.history):
            h = (human or [h for h in c.history if h.get("from") == "gap"])[-1]
            answered.append({"id": c.id, "answer": h.get("reason"), "at": h.get("at"), "by": h.get("by"),
                             "assumed": h.get("by") == "piloto"})
    try:
        from .render.markdown import unapplied_answers
        written = sorted(unapplied_answers(out_dir, claims))
        still = {q["id"] for q in pending}                  # lo que ya se supuso no se vuelve a suponer
        doubts = sorted(i for i in unapplied_answers(out_dir, claims, doubts=True) if i in still)
    except Exception:
        written = doubts = []
    pending.sort(key=lambda q: (not q["blocking"], q["id"]))
    answered.sort(key=lambda q: q.get("at") or "", reverse=True)
    # written: respondidas en questions.md, sin aplicar · doubts: ahí la persona escribió «no sé» o devolvió la pregunta
    return {"pending": pending, "answered": answered, "written": written, "doubts": doubts,
            "blocking": sum(1 for q in pending if q["blocking"])}


def brief_goal(root) -> dict:
    """El objetivo del ciclo y cómo se mide: lo que tiene delante quien decide en piloto automático y quien revisa.

    Sale del brief (``objective`` y ``success_metrics``). Si el brief aún no existe, vale lo que la persona dijo al
    preparar el proyecto (``setup.json`` → ``objective_hint``).
    """
    root = Path(root)
    brief = _read_json(root / ENCORE_DIR / "brief.json")
    brief = brief if isinstance(brief, dict) else {}
    objective = " ".join(str(brief.get("objective") or "").split())
    metrics = brief.get("success_metrics")
    metrics = [" ".join(str(m).split()) for m in metrics if str(m).strip()] if isinstance(metrics, list) else []
    source = "brief" if objective else None
    if not objective:
        setup = _read_json(root / ENCORE_DIR / "setup.json")
        objective = " ".join(str((setup if isinstance(setup, dict) else {}).get("objective_hint") or "").split())
        source = "setup" if objective else None
    return {"objective": objective, "metrics": metrics, "source": source}


def goal_line(goal: dict | None) -> str:
    """La línea que encabeza ``encorelab resume`` en piloto automático y ``decisiones-piloto.md``: la misma en ambos."""
    goal = goal or {}
    if not goal.get("objective"):
        return "Objetivo del brief: aún sin objetivo. Fíjalo en el brief antes de decidir lo demás."
    head = ("Objetivo del brief" if goal.get("source") == "brief" else
            "Objetivo que dio la persona al empezar (el brief aún no lo fija)")
    line = f"{head}: {goal['objective'][:400]}"
    if goal.get("metrics"):
        line += " · Métricas: " + "; ".join(m[:160] for m in goal["metrics"][:6])
    return line


def _proposed_route(sm):
    for f in ("brief.json", "setup.json"):
        r = (_read_json(Path(sm.root) / ENCORE_DIR / f) or {}).get("route")
        if r in ROUTE_LABEL:
            return r
    return None


def resume_view(sm) -> dict:
    """Lo que necesita alguien (persona o agente) que llega en frío: dónde estamos y qué hacer ahora."""
    from . import assisted
    from .hooks.check_policy import command_of, stage_closed
    from .state.machine import PHASES, effective_mode, stage_of
    st = sm.state
    mode = effective_mode(Path(sm.root), st)            # el modo que rige: el de la ruta a la medida, si manda una
    seq = sm.plan()
    done = set(st.get("completed", []))
    steps = []
    cur = seq.index(sm.phase) if sm.phase in seq else -1
    for i, ph in enumerate(seq):
        spec = PHASES.get(ph, {})
        mark = "▶" if ph == sm.phase else ("✓" if ph in done or i < cur else "○")
        steps.append({"phase": ph, "mark": mark, "agent": spec.get("agent"), "alias": spec.get("alias"),
                      "command": command_of(ph) or spec.get("command")})
    last = _read_json(Path(sm.root) / ENCORE_DIR / "resume.json") or {}
    spec = PHASES.get(sm.phase, {})
    bit = memory_dir(sm.root, st) / "bitacora.md"
    route = st.get("route") or _proposed_route(sm)
    label = ROUTE_LABEL.get(route or "", "aún sin ruta (la fija el brief)")
    if route and not st.get("route"):
        label += " · propuesta, la confirma el brief"
    progress = {a: p for a, p in (last.get("progress") or {}).items() if p.get("phase") == sm.phase}
    return {"project": st.get("project"), "route": route, "route_label": label,
            "cycle": st.get("cycle", 1), "phase": sm.phase, "next_folder": st.get("next_folder"),
            "idea_lap": sm.idea_lap(), "lap_file": f"{st.get('output_folder') or DEFAULT_OUTPUT}/{sm.lap_file()}",
            "agent": spec.get("agent"), "alias": spec.get("alias"),
            # `command`: el de la etapa, que es el que la persona escribe · `phase_command`: el propio de la fase, si lo tiene
            "command": command_of(sm.phase) or spec.get("command"), "phase_command": spec.get("command"),
            "steps": steps, "last": last, "progress": progress,
            "autopilot": mode == "piloto", "mode": mode, "stage": stage_of(sm.phase), "stage_closed": stage_closed(st),
            "assisted": assisted.resume_info(sm.root, st),
            "ask_mode": _ask_mode(sm), "setup_changes": _setup_changes(sm), "goal": brief_goal(sm.root), "questions": questions_view(sm.root, st),
            "decisions": _decisions(sm.root), "manual_hypotheses": _manual_hypotheses(sm.root),
            "notes": list(getattr(sm, "notes", [])),
            "outdated": _outdated(sm.root), "kernel_older": _kernel_older(sm.root), "hook_pending": _hook_pending(sm.root),
            "bitacora": bit.relative_to(sm.root).as_posix() if bit.exists() else None}


def _ask_mode(sm) -> bool:
    """¿Falta preguntarle a la persona cómo prefiere trabajar? Pasa cuando el proyecto se preparó solo (``init --yes``)
    y todavía no se cierra el brief: ``setup.json`` lo deja anotado con ``mode_chosen: false``."""
    from .state.machine import route_governs, work_mode
    if route_governs(Path(sm.root), sm.state) is not None:      # con una ruta a la medida abierta no se pide el modo
        return False
    setup = _read_json(Path(sm.root) / ENCORE_DIR / "setup.json")
    return (sm.phase in ("init", "preflight") and work_mode(sm.state) == "paso"
            and isinstance(setup, dict) and setup.get("mode_chosen") is False)


def _setup_changes(sm) -> dict:
    """Lo que la persona cambió con ``encorelab init --force`` cuando el brief ya estaba cerrado: entra en el siguiente."""
    setup = _read_json(Path(sm.root) / ENCORE_DIR / "setup.json")
    changes = setup.get("pending_changes") if isinstance(setup, dict) else None
    return {k: x for k, x in changes.items() if isinstance(x, list) and len(x) == 2} if isinstance(changes, dict) else {}


def _manual_hypotheses(root) -> list[str]:
    """Hipótesis que solo una persona puede cerrar (métrica fuera del sistema) y siguen abiertas."""
    try:
        from .hypothesis import OPEN, load
        return [h["id"] for h in load(Path(root)) if h.get("metric") == "manual" and h.get("status") in OPEN]
    except Exception:
        return []


def _outdated(root) -> str | None:
    """Versión de los agentes instalados en el proyecto si no coincide con la del kernel."""
    from . import __version__
    try:
        v = (Path(root) / ENCORE_DIR / "version").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return v if v and v != __version__ else None


def _kernel_older(root) -> bool:
    """¿El proyecto es de un kernel más nuevo que el instalado? Entonces lo que toca es actualizar el kernel."""
    try:
        from . import __version__
        from .agents.installer import compare_versions
        return compare_versions(_outdated(root), __version__) == 1
    except Exception:
        return False


def _hook_pending(root) -> str | None:
    """La frase de ``doctor`` cuando el bloqueo de Claude Code se pidió y no está registrado (o le falta una parte)."""
    try:
        from .agents.installer import hook_status
        h = hook_status(root)
        return h.get("text") if h.get("state") == "pendiente" else None
    except Exception:                                   # un settings.json raro no debe impedir retomar
        return None


def _decisions(root) -> dict:
    try:
        from .decisions import report_path, summary
        d = summary(Path(root))
        d["report"] = report_path(Path(root)).relative_to(root).as_posix()
        return d
    except Exception as e:                              # un archivo dañado no debe impedir retomar, pero se avisa
        return {"total": 0, "pending": [], "confirmed": 0, "to_apply": [], "to_apply_now": [], "answers": [], "unclear": [], "clash": {},
                "damaged": f"no pude leer las decisiones ({type(e).__name__}: {e})"}


AUTOPILOT_RULE = ("PILOTO AUTOMÁTICO: no preguntes ni esperes a la persona. Ante cada duda elige la opción que mejor sirve "
                  "al objetivo del brief, regístrala con `encorelab decide add --question … --chosen … --why …` y sigue. "
                  "En seguridad, dinero y datos manda la opción conservadora.")
STAGE_RULE = ("ETAPA AUTÓNOMA: corre la etapa {stage} completa ({command}) sin preguntar ni esperar a la persona, aunque "
              "tenga varias fases. Ante cada duda elige la opción que mejor sirve al objetivo del brief, regístrala con "
              "`encorelab decide add --question … --chosen … --why …` y sigue. En seguridad, dinero y datos manda la opción "
              "conservadora. Al cerrar la etapa detente: muestra la tarjeta de la etapa que imprime `encorelab state "
              "advance` (trae lo hecho y las decisiones de impacto alto) y di que se responden en {report}. No empieces la "
              "etapa siguiente.")
STEP_RULE = ("PASO A PASO: corre la etapa {stage} completa ({command}) y pregunta solo lo decisivo, de a una pregunta: lo "
             "que cambia el camino, no está escrito ni en la evidencia y obligaría a rehacer trabajo si te equivocas. Lo "
             "demás decídelo, regístralo con `encorelab decide add --question … --chosen … --why …` y sigue. {close}")
STEP_CLOSE = "Al cerrar la etapa detente, muestra su tarjeta y pide confirmación para la siguiente."
STEP_CLOSE_BRIEF = "Pide que confirme el brief: con ese sí empieza también la etapa siguiente, sin volver a preguntar."
CLOSED_RULE = ("La etapa {closed} cerró y {stage} todavía no empieza. Córrela si la persona escribió {command}, o si la etapa "
               "ya estaba cerrada al empezar este turno y escribió /encorelab, /encoreresume o «continuar». Si no, termina "
               "aquí: muestra la tarjeta de la etapa que cerró (`encorelab recap`) y di que la siguiente es {stage}, con "
               "{command}.")
LAP_PREFLIGHT = ("Este proyecto nació de una idea y ya tiene un producto en {folder}/. El encore natural es otra vuelta "
                 "de la idea (`route: nuevo`): Idea, Giro, Oficio y Obra sobre lo construido, solo lo que cambia. Para "
                 "documentar lo construido sin cambiarlo, `route: forge`. Las rutas que parten de un sistema (mejora, "
                 "evoluciona, rebuild, shift) piden otra carpeta en `target_path`.")
LAP_RULE = ("Vuelta {lap} de la idea: se trabaja sobre lo ya construido en {folder}/, no desde cero y sin Forja antes. La "
            "Idea escribe lo que cambia en {file} y actualiza la esencia y las specs que toca; el Giro ajusta la "
            "arquitectura; la Obra modifica el producto que existe.")
ASK_MODE = ("Falta saber cómo prefiere trabajar la persona. Pregúntaselo una sola vez, antes que lo demás, y guárdalo con "
            "`encorelab mode <valor>`: `paso` (por etapas, le preguntas solo lo decisivo) · `etapa` (por etapas, sin "
            "preguntas: guardas las dudas y las responde ella en el archivo) · `piloto` (todas las etapas seguidas, sin preguntas).")
# Con una ruta a la medida que terminó y el ciclo sin empezar, `resume` sigue mostrando lo que el ciclo pediría ahora
# (correr el Preflight, preguntar el modo). Esta línea va justo antes, para que quien retoma no lo tome como una orden.
CYCLE_LATER = "Lo que sigue es del ciclo completo: vale solo cuando la persona lo pida."
# En piloto automático y en etapa autónoma, la regla del modo que viene después dice «sin esperar a la persona». Esta
# otra línea dice cuál de las dos manda, para que no se lean como órdenes contrarias. Va solo en la fase `init`: con el
# Preflight ya abierto no se sabe si ella pidió el ciclo, y ahí no se frena.
CYCLE_LATER_ALONE = ("Eso manda también sobre {mode}: mientras ella no pida el ciclo, no lo abras ni corras el Preflight, "
                     "aunque la regla de abajo diga que no la esperes.")
ALONE_MODES = {"piloto": "el piloto automático", "etapa": "la etapa autónoma"}


def _render_assisted(v: dict) -> str:
    """``encorelab resume`` cuando manda una ruta a la medida: la ruta en lugar del mapa del ciclo."""
    a = v["assisted"]
    out = [f"Proyecto: {v['project'] or 'sin nombre'} · ciclo {v['cycle']}", f"Ruta: a la medida · {a['label']}", ""]
    out.extend(a["lines"])
    for note in v.get("notes") or []:
        out.append(f"⚠ {note}")
    if v.get("outdated") and v.get("kernel_older"):
        from . import __version__
        out.append(f"Este proyecto es de la versión {v['outdated']} de EncoreLab y tu kernel es la {__version__}: actualiza "
                   "el kernel con `encorelab upgrade` antes de seguir. No corras `encorelab update`: bajaría el proyecto de versión.")
    elif v.get("outdated"):
        from . import __version__
        out.append(f"Los agentes de este proyecto son de la versión {v['outdated']} y el kernel es {__version__}: "
                   "corre `encorelab update` para ponerlos al día (no toca tu trabajo ni lo que hayas modificado).")
    if v.get("hook_pending"):
        out.append(f"Bloqueo de Claude Code pendiente: {v['hook_pending']}")
    if v.get("bitacora"):
        out.append(f"Bitácora completa: {v['bitacora']}")
    return "\n".join(out)


def render_resume(v: dict) -> str:
    a = v.get("assisted")
    if a and a.get("open"):
        return _render_assisted(v)
    out = [f"Proyecto: {v['project'] or '—'} · ciclo {v['cycle']}",
           f"Ruta: {v['route'] or '—'} · {v['route_label']}", ""]
    # Una ruta a la medida que terminó, con el ciclo sin empezar: va antes del mapa y de las órdenes del ciclo, para
    # que quien retoma no pregunte el modo ni corra el Preflight por una ruta que ya se cerró.
    lead = bool(a) and not a.get("open") and bool(a.get("lead"))
    if lead:
        out.extend([*a["lines"], ""])
    for s in v["steps"]:
        who = f"{s['alias']} ({s['agent']})" if s["agent"] else (s["alias"] or "")
        out.append(f"  {s['mark']} {s['phase']:<15} {who:<44} {s['command'] or ''}")
    last = v.get("last") or {}
    out.append("")
    if v.get("idea_lap") and v["phase"] != "concluido":
        out.append(LAP_PREFLIGHT.format(folder=v.get("next_folder") or "_encore_next") if v["phase"] == "preflight" else
                   LAP_RULE.format(lap=v["idea_lap"], folder=v.get("next_folder") or "_encore_next", file=v.get("lap_file")))
    if last.get("last_phase"):
        out.append(f"Último: {last.get('last_agent') or '—'} cerró «{last['last_phase']}»: {str(last.get('last_summary') or '').strip()[:200]}")
    for agent, p in (v.get("progress") or {}).items():
        kv = " · ".join(f"{k}={x}" for k, x in p.items() if k not in ("phase", "at"))
        out.append(f"Avance en curso: {agent} → {kv} (no repitas lo ya hecho)")
    q = v.get("questions") or {}
    if q.get("pending") or q.get("answered"):
        out.append(f"Cachos: {len(q['pending'])} pendiente(s), {q['blocking']} bloqueante(s) · {len(q['answered'])} respondido(s)")
        for x in q["pending"][:3]:
            out.append(f"  🔴 {x['id']}{' ⛔' if x['blocking'] else ''}: {str(x['question'])[:110]}")
        for x in q["answered"][:3]:
            what = "resuelto por supuesto" if x.get("assumed") else "respondido"
            out.append(f"  ✓ {x['id']} {what}: {str(x['answer'] or '')[:110]}")
    clash = (v.get("decisions") or {}).get("clash") or {}
    written = [i for i in q.get("written") or [] if i not in clash.values()]
    if clash:
        out.append("La persona respondió algo distinto en cada archivo (" + ", ".join(f"{d} y {c}" for d, c in sorted(clash.items()))
                   + "): no apliques ninguna ni elijas por ella. Al cerrar, dile que deje una sola respuesta.")
    if written:
        out.append(f"La persona respondió en questions.md {len(written)} cacho(s) ({', '.join(written[:8])}): aplica "
                   "sus respuestas antes de suponer nada, con `encorelab claims answer <id> --confidence firme|ojimetro "
                   "--note \"…\" --by human`.")
    if q.get("doubts"):
        out.append(f"En questions.md hay {len(q['doubts'])} respuesta(s) que no dicen qué hacer ({', '.join(q['doubts'][:8])}), "
                   "como un «no sé» o una pregunta: léelas por si aclaran algo. El cacho sigue abierto y se puede suponer.")
    if not (q.get("pending") or q.get("answered")) and last.get("open_questions"):
        out.append("Preguntas abiertas: " + " · ".join(last["open_questions"][:3]))
    for note in v.get("notes") or []:
        out.append(f"⚠ {note}")
    d = v.get("decisions") or {}
    if d.get("damaged"):
        out.append(f"⚠ Decisiones: {d['damaged']}")
    if d.get("total"):
        out.append(f"Decisiones sin preguntar: {len(d['pending'])} por revisar · {d['confirmed']} confirmada(s) · "
                   f"{len(d['to_apply'])} cambiada(s) por aplicar → {d.get('report', '')} (`encorelab decide list`)")
    if d.get("answers"):
        out.append(f"La persona respondió en el archivo {len(d['answers'])} decisión(es) ({', '.join(d['answers'])}): "
                   "aplícalas con `encorelab decide review --from-file --by human`, que son respuestas suyas.")
    if d.get("unclear"):
        out.append(f"En el archivo hay {len(d['unclear'])} respuesta(s) que no dicen con claridad qué hacer "
                   f"({', '.join(d['unclear'])}): siguen pendientes, no las interpretes por la persona.")
    now = [i for i in d.get("to_apply") or [] if i in (d.get("to_apply_now") or [])]
    later = [i for i in d.get("to_apply") or [] if i not in now]
    if now:
        # lo que la persona cambió manda en este ciclo: se nombra, no solo se cuenta
        out.append(f"Aplica en este ciclo lo que la persona cambió: {', '.join(now)} "
                   "(`encorelab decide list --to-apply` muestra lo que indicó). Corrige primero lo que ya dependía de eso y "
                   f"anótalo con `encorelab decide applied {now[0]} --note \"qué corregiste\"`: sin eso el ciclo no concluye.")
    if later:                   # cambiadas durante el vuelo o con el ciclo concluido: entran en el siguiente encore
        out.append(f"Lo que la persona cambió en {', '.join(later)} se aplica en el siguiente encore (/encoreloop evolve), "
                   "no en este ciclo (`encorelab decide list --to-apply` muestra lo que indicó).")
    mh = v.get("manual_hypotheses") or []
    if mh:
        out.append(f"Hipótesis que cierra una persona (se miden fuera del sistema): {', '.join(mh)} → "
                   "`encorelab hypothesis close <id> --result confirmada|refutada|descartada --note …`")
    if v.get("outdated") and v.get("kernel_older"):
        from . import __version__
        out.append(f"Este proyecto es de la versión {v['outdated']} de EncoreLab y tu kernel es la {__version__}: actualiza "
                   "el kernel con `encorelab upgrade` antes de seguir. No corras `encorelab update`: bajaría el proyecto de versión.")
    elif v.get("outdated"):
        from . import __version__
        out.append(f"Los agentes de este proyecto son de la versión {v['outdated']} y el kernel es {__version__}: "
                   "corre `encorelab update` para ponerlos al día (no toca tu trabajo ni lo que hayas modificado).")
    if v.get("hook_pending"):
        out.append(f"Bloqueo de Claude Code pendiente: {v['hook_pending']}")
    # Una ruta a la medida que terminó y espera que la persona diga si quedó bien: esa línea va antes de preguntarle
    # cómo prefiere trabajar, que es lo primero que se le pide con el ciclo sin empezar.
    early = bool(a) and not a.get("open") and bool(a.get("confirm")) and v["phase"] != "concluido" and not lead
    if v["phase"] == "concluido":
        from .cards import next_step_line
        out.append(next_step_line({"route": v.get("route"), "next_folder": v.get("next_folder")}))
        out.append("El resumen del ciclo, con una fila por etapa: `encorelab recap --cycle`.")
        if d.get("pending"):
            out.append(f"Antes del siguiente ciclo, la persona responde las decisiones pendientes en {d.get('report', '')} "
                       "(o con `encorelab decide review <id> --ok | --change … --by human`)")
    else:
        mode = {"piloto": "piloto automático: sigue sin pausas con /encoreauto",
                "etapa": "etapa autónoma: la etapa corre sola y se detiene al cerrar",
                "paso": "paso a paso: pregunta solo lo decisivo y se detiene al cerrar la etapa"}[v.get("mode") or "paso"]
        if lead:                                    # lo que el ciclo pide ahora no es una orden mientras ella no lo pida
            out.append(CYCLE_LATER)
            if v.get("mode") in ALONE_MODES and v["phase"] == "init":    # con el Preflight ya abierto no se frena
                out.append(CYCLE_LATER_ALONE.format(mode=ALONE_MODES[v["mode"]]))
        out.append(f"Ahora: {v['alias']} con {v['command']} (fase «{v['phase']}») · modo {mode}")
        if v.get("autopilot"):
            out.append(AUTOPILOT_RULE)
        else:
            from .hooks.check_policy import STAGES
            stage = v.get("stage") or "Preflight"
            by_step = v.get("mode") != "etapa"
            if v.get("stage_closed") and not (by_step and v["stage_closed"] == "Preflight"):    # el sí al brief ya la lanzó
                out.append(CLOSED_RULE.format(closed=v["stage_closed"], stage=stage, command=STAGES[stage][0]))
            out.append((STAGE_RULE if v.get("mode") == "etapa" else STEP_RULE).format(
                stage=stage, command=STAGES[stage][0], close=STEP_CLOSE_BRIEF if stage == "Preflight" else STEP_CLOSE, report=d.get("report") or "memoria/decisiones-piloto.md"))
        if early:
            out.extend(a["lines"])
        if v.get("ask_mode"):
            out.append(ASK_MODE)
        if v.get("setup_changes") and v["phase"] in ("init", "preflight"):
            out.append("La persona cambió esto con `encorelab init --force` cuando el brief anterior ya estaba cerrado; "
                       "aplícalo en este: " + " · ".join(f"{k}: {x[0] or 'sin dato'} → {x[1] or 'sin dato'}" for k, x in v["setup_changes"].items()))
        if v.get("mode") != "paso":
            out.append(goal_line(v.get("goal")))
    if a and not a.get("open") and not early and not lead:
        out.extend(a["lines"])
    if v.get("bitacora"):
        out.append(f"Bitácora completa: {v['bitacora']}")
    return "\n".join(out)
