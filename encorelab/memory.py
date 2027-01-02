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
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR
from .idioma import constantes, texto

_K = constantes(globals(), "memory")

ROUTE_LABEL = _K("ROUTE_LABEL", lambda: {
    "nuevo": texto("memory.route_label.nuevo"),
    "mejora": texto("memory.route_label.mejora"),
    "forge": texto("memory.route_label.forge"),
    "evoluciona": texto("memory.route_label.evoluciona"),
    "rebuild": texto("memory.route_label.rebuild"),
    "shift": texto("memory.route_label.shift"),
})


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
    from .routes import phase_name
    from .state.machine import PHASES
    h = handoff or {}
    root, st = sm.root, sm.state
    mem = memory_dir(root, st)
    spec, nspec = PHASES.get(prev, {}), PHASES.get(nxt, {})
    at = _now()
    bit = _ensure_bitacora(root, st)
    entry = [texto("memory.record_advance.ciclo",
          replace=at[:16].replace('T', ' '), cycle=st.get('cycle', 1), prev=phase_name(prev), nxt=phase_name(nxt)),
             texto("memory.record_advance.agente",
                   dato=h.get('agent') or spec.get('agent') or '—', alias=spec.get('alias',
                       '')) + (texto("memory.record_advance.compuerta_forzada") if forced else ""),
             texto("memory.record_advance.que_hizo", dato=str(h.get('summary', '')).strip() or '—')]
    if h.get("artifacts"):
        entry.append(texto("memory.record_advance.archivos") + ", ".join(f"`{a}`" for a in h["artifacts"]))
    for key, label in (("decisions", texto("memory.record_advance.decisiones")), ("open_questions",
            texto("memory.record_advance.preguntas_abiertas")), ("risks", texto("memory.record_advance.riesgos"))):
        if h.get(key):
            entry += [f"- **{label}:**", *_bullets(h[key])]
    then = command_of(nxt) or nspec.get("command", "")       # el comando de la etapa: uno solo por etapa
    entry.append(texto("memory.record_advance.sigue_con",
          alias=nspec.get('alias', nxt), dato=nspec.get('agent') or '—', then=then))
    with bit.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(entry) + "\n")
    if h.get("decisions"):
        dec = mem / "decisiones.md"
        if not dec.exists():
            dec.write_text(texto("memory.record_advance.decisiones_del_ciclo_fecha_fase"), encoding="utf-8")
        with dec.open("a", encoding="utf-8") as fh:
            for d in h["decisions"]:
                fh.write(f"| {at[:10]} | {phase_name(prev)} | {h.get('agent', '—')} | {str(d).replace('|', '¦')} |\n")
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
        bit.write_text(texto("memory.ensure_bitacora.bitacora_la_escribe_el_kernel", dato=st.get('project') or 'EncoreLab'),
            encoding="utf-8")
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
    from .routes import phase_name
    st = sm.state
    bit = _ensure_bitacora(sm.root, st)
    kv = " · ".join(f"{k}={v}" for k, v in data.items() if k != "updated_at") or texto("memory.record_checkpoint.sin_datos")
    with bit.open("a", encoding="utf-8") as fh:
        fh.write(texto("memory.record_checkpoint.avance_en",
              replace=_now()[:16].replace('T', ' '), phase=phase_name(sm.phase), agent=agent, kv=kv))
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
        resp.write_text(texto("memory.record_answer.respuestas_a_los_cachos_fecha"),
                        encoding="utf-8")
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    with resp.open("a", encoding="utf-8") as fh:
        fh.write(f"| {_now()[:10]} | {claim_id} | {clean(question)} | {clean(note)} | {confidence} | {by} |\n")
    with (mem / "bitacora.md").open("a", encoding="utf-8") as fh:
        fh.write(texto("memory.record_answer.respuesta_a",
              replace=_now()[:16].replace('T', ' '), claim_id=claim_id, by=by, clean=clean(note)[:160]))


# El motivo que ``decisions._answer_claim`` guarda en la claim es fijo, en español: se busca al releerla. Aquí solo se muestra.
_BY_DECISION = re.compile(r"respuesta de la persona a (D-\d+): (.*)", re.DOTALL)


def _shown_answer(reason):
    """El motivo con que se resolvió un cacho, como se muestra: si respondió una decisión, en el idioma activo."""
    m = _BY_DECISION.fullmatch(reason) if isinstance(reason, str) else None
    return texto("memory.render_resume.respuesta_a", id=m.group(1), answer=m.group(2)) if m else reason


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
            answered.append({"id": c.id, "answer": _shown_answer(h.get("reason")), "at": h.get("at"), "by": h.get("by"),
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
        return texto("memory.goal_line.objetivo_del_brief_aun_sin")
    head = (texto("memory.goal_line.objetivo_del_brief") if goal.get("source") == "brief" else
            texto("memory.goal_line.objetivo_que_dio_la_persona"))
    line = f"{head}: {goal['objective'][:400]}"
    if goal.get("metrics"):
        line += texto("memory.goal_line.metricas") + "; ".join(m[:160] for m in goal["metrics"][:6])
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
    if isinstance(last, dict) and "next_alias" in last and last.get("phase") in PHASES:
        # el alias que quedó escrito está en el idioma de ese día: el de ahora sale de la fase, que no cambia
        last = {**last, "next_alias": PHASES[last["phase"]].get("alias")}
    spec = PHASES.get(sm.phase, {})
    bit = memory_dir(sm.root, st) / "bitacora.md"
    route = st.get("route") or _proposed_route(sm)
    label = ROUTE_LABEL.get(route or "", texto("memory.resume_view.aun_sin_ruta_la_fija"))
    if route and not st.get("route"):
        label += texto("memory.resume_view.propuesta_la_confirma_el_brief")
    progress = {a: p for a, p in (last.get("progress") or {}).items() if p.get("phase") == sm.phase}
    from . import idioma
    return {"project": st.get("project"), "route": route, "route_label": label,
            # el idioma del proyecto y el idioma en que el asistente le responde a la persona (la regla que se muestra).
            # Uno anotado y sin publicar no vale: el programa habla español en ese proyecto, y aquí se dice lo mismo
            "lang": idioma.publicado(st.get("lang")) or idioma.BASE,
            "chat_language": st.get("chat_language") or idioma.publicado(st.get("lang")) or idioma.BASE,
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
    """Lo que la persona cambió con ``encorelab init --force`` cuando el brief ya estaba cerrado: entra en el siguiente.

    ``{campo: [antes, ahora]}`` con la clave del campo (``route``, ``objective``…), también si ``setup.json`` lo
    guardó con el rótulo en español, como hacía la 1.7.0. El rótulo se pone al mostrar (``BRIEF_FIELDS``)."""
    from .setup_wizard import noted_changes
    setup = _read_json(Path(sm.root) / ENCORE_DIR / "setup.json")
    return noted_changes(setup) if isinstance(setup, dict) else {}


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
                "damaged": texto("memory.decisions.no_pude_leer_las_decisiones", name=type(e).__name__, e=e)}


AUTOPILOT_RULE = _K("AUTOPILOT_RULE")
STAGE_RULE = _K("STAGE_RULE")
STEP_RULE = _K("STEP_RULE")
STEP_CLOSE = _K("STEP_CLOSE")
STEP_CLOSE_BRIEF = _K("STEP_CLOSE_BRIEF")
CLOSED_RULE = _K("CLOSED_RULE")
LAP_PREFLIGHT = _K("LAP_PREFLIGHT")
LAP_RULE = _K("LAP_RULE")
ASK_MODE = _K("ASK_MODE")
# Con una ruta a la medida que terminó y el ciclo sin empezar, `resume` sigue mostrando lo que el ciclo pediría ahora
# (correr el Preflight, preguntar el modo). Esta línea va justo antes, para que quien retoma no lo tome como una orden.
CYCLE_LATER = _K("CYCLE_LATER")
# En piloto automático y en etapa autónoma, la regla del modo que viene después dice «sin esperar a la persona». Esta
# otra línea dice cuál de las dos manda, para que no se lean como órdenes contrarias. Va solo en la fase `init`: con el
# Preflight ya abierto no se sabe si ella pidió el ciclo, y ahí no se frena.
CYCLE_LATER_ALONE = _K("CYCLE_LATER_ALONE")
ALONE_MODES = _K("ALONE_MODES", lambda: {"piloto": texto("memory.alone_modes.piloto"),
    "etapa": texto("memory.alone_modes.etapa")})


def _language_rule(v: dict) -> str:
    """La regla del idioma en que se le responde a la persona: la misma línea con que empiezan las reglas del
    asistente (``CLAUDE.md``, ``AGENTS.md``). Sale de ``chat_language``, y es lo que el agente lee al retomar."""
    from .agents.installer import language_rule
    return language_rule(v.get("chat_language"))


def _render_assisted(v: dict) -> str:
    """``encorelab resume`` cuando manda una ruta a la medida: la ruta en lugar del mapa del ciclo."""
    a = v["assisted"]
    out = [texto("memory.render_assisted.proyecto_ciclo",
          dato=v['project'] or texto("memory.render_assisted.sin_nombre"), cycle=v['cycle']),
              texto("memory.render_assisted.ruta_a_la_medida",
          label=a['label']), _language_rule(v), ""]
    out.extend(a["lines"])
    for note in v.get("notes") or []:
        out.append(f"⚠ {note}")
    if v.get("outdated") and v.get("kernel_older"):
        from . import __version__
        out.append(texto("memory.render_assisted.este_proyecto_es_de_la", outdated=v['outdated'], version=__version__))
    elif v.get("outdated"):
        from . import __version__
        out.append(texto("memory.render_assisted.los_agentes_de_este_proyecto", outdated=v['outdated'], version=__version__))
    if v.get("hook_pending"):
        out.append(texto("memory.render_assisted.bloqueo_de_claude_code_pendiente", hook_pending=v['hook_pending']))
    if v.get("bitacora"):
        out.append(texto("memory.render_assisted.bitacora_completa", bitacora=v['bitacora']))
    return "\n".join(out)


def render_resume(v: dict) -> str:
    a = v.get("assisted")
    if a and a.get("open"):
        return _render_assisted(v)
    out = [texto("memory.render_resume.proyecto_ciclo", dato=v['project'] or '—', cycle=v['cycle']),
           texto("memory.render_resume.ruta", dato=v['route'] or '—', route_label=v['route_label']),
           _language_rule(v), ""]
    # Una ruta a la medida que terminó, con el ciclo sin empezar: va antes del mapa y de las órdenes del ciclo, para
    # que quien retoma no pregunte el modo ni corra el Preflight por una ruta que ya se cerró.
    lead = bool(a) and not a.get("open") and bool(a.get("lead"))
    if lead:
        out.extend([*a["lines"], ""])
    from . import routes
    who = [f"{s['alias']} ({s['agent']})" if s["agent"] else (s["alias"] or "") for s in v["steps"]]
    wide = routes.fit(44, who)                      # la columna de siempre, o más ancha si un alias de este idioma no cabe
    names = [routes.phase_name(s["phase"]) for s in v["steps"]]
    first = routes.fit(15, names, 1)
    for s, phase, name in zip(v["steps"], names, who):
        out.append(f"  {s['mark']} {phase:<{first}} {name:<{wide}} {s['command'] or ''}")
    last = v.get("last") or {}
    out.append("")
    if v.get("idea_lap") and v["phase"] != "concluido":
        out.append(LAP_PREFLIGHT.format(folder=v.get("next_folder") or "_encore_next") if v["phase"] == "preflight" else
                   LAP_RULE.format(lap=v["idea_lap"], folder=v.get("next_folder") or "_encore_next", file=v.get("lap_file")))
    if last.get("last_phase"):
        out.append(texto("memory.render_resume.ultimo_cerro",
              dato=last.get('last_agent') or '—', last_phase=routes.phase_name(last['last_phase']),
              dato2=str(last.get('last_summary') or '').strip()[:200]))
    for agent, p in (v.get("progress") or {}).items():
        kv = " · ".join(f"{k}={x}" for k, x in p.items() if k not in ("phase", "at"))
        out.append(texto("memory.render_resume.avance_en_curso_no_repitas", agent=agent, kv=kv))
    q = v.get("questions") or {}
    if q.get("pending") or q.get("answered"):
        out.append(texto("memory.render_resume.cachos_pendiente_s_bloqueante_s",
              n_pending=len(q['pending']), blocking=q['blocking'], n_answered=len(q['answered'])))
        for x in q["pending"][:3]:
            out.append(f"  🔴 {x['id']}{' ⛔' if x['blocking'] else ''}: {str(x['question'])[:110]}")
        for x in q["answered"][:3]:
            what = texto("memory.render_resume.resuelto_por_supuesto") if x.get("assumed") else texto("memory.render_resume.respondido")
            out.append(f"  ✓ {x['id']} {what}: {str(x['answer'] or '')[:110]}")
    clash = (v.get("decisions") or {}).get("clash") or {}
    written = [i for i in q.get("written") or [] if i not in clash.values()]
    if clash:
        out.append(texto("memory.render_resume.la_persona_respondio_algo_distinto") + ", ".join(texto("memory.render_resume.y",
              d=d, c=c) for d, c in sorted(clash.items()))
                   + texto("memory.render_resume.no_apliques_ninguna_ni_elijas"))
    if written:
        out.append(texto("memory.render_resume.la_persona_respondio_en_questions",
              n_written=len(written), written=', '.join(written[:8])))
    if q.get("doubts"):
        out.append(texto("memory.render_resume.en_questions_md_hay_respuesta",
              n_doubts=len(q['doubts']), doubts=', '.join(q['doubts'][:8])))
    if not (q.get("pending") or q.get("answered")) and last.get("open_questions"):
        out.append(texto("memory.render_resume.preguntas_abiertas") + " · ".join(last["open_questions"][:3]))
    for note in v.get("notes") or []:
        out.append(f"⚠ {note}")
    d = v.get("decisions") or {}
    if d.get("damaged"):
        out.append(texto("memory.render_resume.decisiones", damaged=d['damaged']))
    if d.get("total"):
        out.append(texto("memory.render_resume.decisiones_sin_preguntar_por_revisar",
              n_pending=len(d['pending']), confirmed=d['confirmed'], n_to_apply=len(d['to_apply']),
              report=d.get('report', '')))
    if d.get("answers"):
        out.append(texto("memory.render_resume.la_persona_respondio_en_el",
              n_answers=len(d['answers']), answers=', '.join(d['answers'])))
    if d.get("unclear"):
        out.append(texto("memory.render_resume.en_el_archivo_hay_respuesta",
              n_unclear=len(d['unclear']), unclear=', '.join(d['unclear'])))
    now = [i for i in d.get("to_apply") or [] if i in (d.get("to_apply_now") or [])]
    later = [i for i in d.get("to_apply") or [] if i not in now]
    if now:
        # lo que la persona cambió manda en este ciclo: se nombra, no solo se cuenta
        out.append(texto("memory.render_resume.aplica_en_este_ciclo_lo", now=', '.join(now), now2=now[0]))
    if later:                   # cambiadas durante el vuelo o con el ciclo concluido: entran en el siguiente encore
        out.append(texto("memory.render_resume.lo_que_la_persona_cambio", later=', '.join(later)))
    mh = v.get("manual_hypotheses") or []
    if mh:
        out.append(texto("memory.render_resume.hipotesis_que_cierra_una_persona", mh=', '.join(mh)))
    if v.get("outdated") and v.get("kernel_older"):
        from . import __version__
        out.append(texto("memory.render_resume.este_proyecto_es_de_la", outdated=v['outdated'], version=__version__))
    elif v.get("outdated"):
        from . import __version__
        out.append(texto("memory.render_resume.los_agentes_de_este_proyecto", outdated=v['outdated'], version=__version__))
    if v.get("hook_pending"):
        out.append(texto("memory.render_resume.bloqueo_de_claude_code_pendiente", hook_pending=v['hook_pending']))
    # Una ruta a la medida que terminó y espera que la persona diga si quedó bien: esa línea va antes de preguntarle
    # cómo prefiere trabajar, que es lo primero que se le pide con el ciclo sin empezar.
    early = bool(a) and not a.get("open") and bool(a.get("confirm")) and v["phase"] != "concluido" and not lead
    if v["phase"] == "concluido":
        from .cards import next_step_line
        out.append(next_step_line({"route": v.get("route"), "next_folder": v.get("next_folder")}))
        out.append(texto("memory.render_resume.el_resumen_del_ciclo_con"))
        if d.get("pending"):
            out.append(texto("memory.render_resume.antes_del_siguiente_ciclo_la", report=d.get('report', '')))
    else:
        mode = {"piloto": texto("memory.render_resume.piloto_automatico_sigue_sin_pausas"),
                "etapa": texto("memory.render_resume.etapa_autonoma_la_etapa_corre"),
                "paso": texto("memory.render_resume.paso_a_paso_pregunta_solo")}[v.get("mode") or "paso"]
        if lead:                                    # lo que el ciclo pide ahora no es una orden mientras ella no lo pida
            out.append(CYCLE_LATER)
            if v.get("mode") in ALONE_MODES and v["phase"] == "init":    # con el Preflight ya abierto no se frena
                out.append(CYCLE_LATER_ALONE.format(mode=ALONE_MODES[v["mode"]]))
        out.append(texto("memory.render_resume.ahora_con_fase_modo",
              alias=v['alias'], command=v['command'], phase=routes.phase_name(v['phase']), mode=mode))
        if v.get("autopilot"):
            out.append(AUTOPILOT_RULE)
        else:
            from .hooks.check_policy import STAGES
            stage = v.get("stage") or "Preflight"
            by_step = v.get("mode") != "etapa"
            name = routes.stage_name(stage)         # la clave de la etapa se compara; su nombre es lo que se muestra
            if v.get("stage_closed") and not (by_step and v["stage_closed"] == "Preflight"):    # el sí al brief ya la lanzó
                out.append(CLOSED_RULE.format(closed=routes.stage_name(v["stage_closed"]), stage=name, command=STAGES[stage][0]))
            out.append((STAGE_RULE if v.get("mode") == "etapa" else STEP_RULE).format(
                stage=name, command=STAGES[stage][0], close=STEP_CLOSE_BRIEF if stage == "Preflight" else STEP_CLOSE, report=d.get("report") or "memoria/decisiones-piloto.md"))
        if early:
            out.extend(a["lines"])
        if v.get("ask_mode"):
            out.append(ASK_MODE)
        if v.get("setup_changes") and v["phase"] in ("init", "preflight"):
            from . import setup_wizard
            none = texto("memory.render_resume.sin_dato")
            out.append(texto("memory.render_resume.la_persona_cambio_esto_con") + " · ".join(
                f"{setup_wizard.BRIEF_FIELDS.get(k, k)}: {x[0] or none} → {x[1] or none}" for k, x in v["setup_changes"].items()))
        if v.get("mode") != "paso":
            out.append(goal_line(v.get("goal")))
    if a and not a.get("open") and not early and not lead:
        out.extend(a["lines"])
    if v.get("bitacora"):
        out.append(texto("memory.render_resume.bitacora_completa", bitacora=v['bitacora']))
    return "\n".join(out)
