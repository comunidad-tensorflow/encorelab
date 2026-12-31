"""Rutas recomendadas: qué camino seguir según de dónde se parte y qué se quiere tener al final.

Cada escenario corresponde a una ruta del kernel (``route`` del brief). La secuencia de etapas no se escribe aquí: se
calcula con ``route_sequence`` y ``STAGES``, las mismas piezas que mueven el ciclo, así que lo que se muestra es lo que
el kernel va a recorrer. Lo que sí vive aquí es la recomendación: para qué sirve cada ruta, en qué modo conviene
recorrerla, qué equipos a pedido se conectan con ella y qué hacer después.

- ``encorelab rutas``            los seis escenarios y, si la carpeta es un proyecto, la ruta que lleva. La séptima
                                ruta, a la medida, se arma con ``encorelab medida`` y no es un escenario fijo.
- ``encorelab rutas <ruta>``     una ruta en detalle: etapas, comandos, fases, quién trabaja, modo y lo que sigue.
- ``encorelab init``             muestra la ruta al terminar la entrevista y la recomienda a quien no sabe cuál elegir.

La Brújula usa el mismo texto en el resumen del brief (``encorelab rutas <ruta>``): la persona ve la misma ruta aunque
nunca haya corrido ``encorelab init``.
"""
from __future__ import annotations

import textwrap
from .idioma import constantes, texto

_K = constantes(globals(), "routes")

ORDER = ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift")
MEDIDA = "medida"                       # no entra en ORDER ni en SCENARIOS: los escenarios siguen siendo seis
MEDIDA_TITLE = _K("MEDIDA_TITLE")
MEDIDA_LINE = _K("MEDIDA_LINE")
WIDTH = 100
NOTE = _K("NOTE")
STAGE_WHAT = _K("STAGE_WHAT", lambda: {
    "Preflight": texto("routes.stage_what.preflight"),
    "Idea": texto("routes.stage_what.idea"),
    "Forja": texto("routes.stage_what.forja"),
    "Giro": texto("routes.stage_what.giro"),
    "Oficio": texto("routes.stage_what.oficio"),
    "Obra": texto("routes.stage_what.obra"),
    "Encore": texto("routes.stage_what.encore"),
})

SCENARIOS: dict[str, dict] = _K("SCENARIOS", lambda: {
    "nuevo": {
        "title": texto("routes.scenarios.nuevo.title"),
        "from": texto("routes.scenarios.nuevo.from"),
        "to": texto("routes.scenarios.nuevo.to"),
        "parity": texto("routes.scenarios.nuevo.parity"),
        "mode": texto("routes.scenarios.nuevo.mode"),
        "mode_why": texto("routes.scenarios.nuevo.mode_why"),
        "tips": [
            texto("routes.scenarios.nuevo.tips.0"),
            texto("routes.scenarios.nuevo.tips.1"),
        ],
    },
    "mejora": {
        "title": texto("routes.scenarios.mejora.title"),
        "from": texto("routes.scenarios.mejora.from"),
        "to": texto("routes.scenarios.mejora.to"),
        "parity": texto("routes.scenarios.mejora.parity"),
        "mode": texto("routes.scenarios.mejora.mode"),
        "mode_why": texto("routes.scenarios.mejora.mode_why"),
        "tips": [
            texto("routes.scenarios.mejora.tips.0"),
            texto("routes.scenarios.mejora.tips.1"),
        ],
    },
    "forge": {
        "title": texto("routes.scenarios.forge.title"),
        "from": texto("routes.scenarios.forge.from"),
        "to": texto("routes.scenarios.forge.to"),
        "parity": texto("routes.scenarios.forge.parity"),
        "mode": texto("routes.scenarios.forge.mode"),
        "mode_why": texto("routes.scenarios.forge.mode_why"),
        "tips": [
            texto("routes.scenarios.forge.tips.0"),
            texto("routes.scenarios.forge.tips.1"),
        ],
    },
    "evoluciona": {
        "title": texto("routes.scenarios.evoluciona.title"),
        "from": texto("routes.scenarios.evoluciona.from"),
        "to": texto("routes.scenarios.evoluciona.to"),
        "parity": texto("routes.scenarios.evoluciona.parity"),
        "mode": texto("routes.scenarios.evoluciona.mode"),
        "mode_why": texto("routes.scenarios.evoluciona.mode_why"),
        "tips": [
            texto("routes.scenarios.evoluciona.tips.0"),
        ],
    },
    "rebuild": {
        "title": texto("routes.scenarios.rebuild.title"),
        "from": texto("routes.scenarios.rebuild.from"),
        "to": texto("routes.scenarios.rebuild.to"),
        "parity": texto("routes.scenarios.rebuild.parity"),
        "mode": texto("routes.scenarios.rebuild.mode"),
        "mode_why": texto("routes.scenarios.rebuild.mode_why"),
        "tips": [
            texto("routes.scenarios.rebuild.tips.0"),
            texto("routes.scenarios.rebuild.tips.1"),
            texto("routes.scenarios.rebuild.tips.2"),
        ],
    },
    "shift": {
        "title": texto("routes.scenarios.shift.title"),
        "from": texto("routes.scenarios.shift.from"),
        "to": texto("routes.scenarios.shift.to"),
        "parity": texto("routes.scenarios.shift.parity"),
        "mode": texto("routes.scenarios.shift.mode"),
        "mode_why": texto("routes.scenarios.shift.mode_why"),
        "tips": [
            texto("routes.scenarios.shift.tips.0"),
            texto("routes.scenarios.shift.tips.1"),
        ],
    },
})

AFTER = _K("AFTER", lambda: [
    (texto("routes.after.0.0"), texto("routes.after.0.1")),
    (texto("routes.after.1.0"), texto("routes.after.1.1")),
    (texto("routes.after.2.0"), texto("routes.after.2.1")),
    (texto("routes.after.3.0"), "`/encore-forward` → `/encoreloop check`"),
    (texto("routes.after.4.0"), "`/encore-code-express` → `/encoreloop check`"),
    (texto("routes.after.5.0"), "`/encore-debugger` → `/encore-debugger-fix`"),
    (texto("routes.after.6.0"), "`/encore-refactor`"),
    (texto("routes.after.7.0"), "`/encore-docs`"),
])

# Lo que la persona puede querer, para recomendarle una ruta sin que tenga que conocer sus nombres.
WANTS = _K("WANTS", lambda: ((
    ("entender", texto("routes.wants.0.entender")),
    ("parte", texto("routes.wants.1.parte")),
    ("mismo", texto("routes.wants.2.mismo")),
    ("otro", texto("routes.wants.3.otro")),
    ("nuevo", texto("routes.wants.4.nuevo")),
)))


def _kv(label: str, text: str, indent: int = 2, pad: int = 12) -> list[str]:
    """``  Etiqueta    texto``, cortado al ancho con sangría bajo el texto."""
    first = " " * indent + f"{label:<{pad}}"
    return textwrap.wrap(text, WIDTH, initial_indent=first, subsequent_indent=" " * len(first),
                         break_on_hyphens=False, break_long_words=False) or [first.rstrip()]


def _bullet(text: str, indent: int = 2) -> list[str]:
    return textwrap.wrap(text, WIDTH, initial_indent=" " * indent + "- ", subsequent_indent=" " * (indent + 2),
                         break_on_hyphens=False, break_long_words=False)


def recommend(has_system: bool, want: str | None = None, same_behaviour: bool = False) -> tuple[str, str]:
    """La ruta que conviene y por qué, a partir de tres respuestas cerradas. No usa IA ni lee el código: recomienda
    por lo que la persona responde; la validación contra los hechos del repositorio la hace La Brújula en el brief."""
    if not has_system or want == "nuevo":
        return "nuevo", texto("routes.recommend.no_partes_de_un_sistema")
    if want == "entender":
        return "forge", texto("routes.recommend.solo_necesitas_entenderlo_esta_ruta")
    if want == "parte":
        return "mejora", texto("routes.recommend.la_idea_toca_una_parte")
    if want == "mismo":
        return "evoluciona", texto("routes.recommend.se_queda_en_su_tecnologia")
    if same_behaviour:
        return "shift", texto("routes.recommend.cambia_la_tecnologia_pero_no")
    return "rebuild", texto("routes.recommend.cambia_la_tecnologia_y_puede")


def stages(route: str, ui: bool | None = None, database: bool | None = None) -> list[dict]:
    """Las etapas que recorre la ruta, en orden, con su comando, sus fases y quién trabaja.

    ``ui`` y ``database`` en ``False`` quitan lo que el kernel omite. En ``None`` todavía no se sabe (lo fija el
    brief): se muestran, marcadas con ``optional``."""
    from .hooks.check_policy import STAGES, stage_of
    from .state.machine import DB_PHASES, PHASES, route_sequence
    seq = [p for p in route_sequence(route) if p not in ("init", "concluido")]
    if ui is False:
        seq = [p for p in seq if p != "diseno"]
    if database is False:
        seq = [p for p in seq if p not in DB_PHASES]
    out: list[dict] = []
    for phase in seq:
        stage = stage_of(phase)
        if not out or out[-1]["stage"] != stage:
            # en la ruta nuevo la puerta es /encoreidea, que hace también el brief
            idea_door = route == "nuevo" and stage == "Preflight"
            out.append({"stage": stage, "command": "/encoreidea" if idea_door else STAGES[stage][0], "phases": [],
                        "who": [], "optional": False,
                        "what": texto("routes.stages.el_brief_de_la_idea") if idea_door else STAGE_WHAT.get(stage, "")})
        row = out[-1]
        row["phases"].append(phase + ("*" if database is None and phase in DB_PHASES else ""))
        alias = PHASES[phase].get("alias")
        if alias and alias not in row["who"]:
            row["who"].append(alias)
    for row in out:
        row["optional"] = ui is None and row["stage"] == "Oficio"
        if row["stage"] == "Giro" and database is False:
            row["what"] = texto("routes.stages.arquitectura_tecnologia_y_plan_por")
    out.append({"stage": "Encore", "command": "/encoreloop", "phases": [], "who": [], "optional": False,
                "what": STAGE_WHAT["Encore"]})
    return out


def path_line(route: str, ui: bool | None = None, database: bool | None = None) -> str:
    """``Preflight → Forja → Giro → Oficio* → Obra → Encore``."""
    return " → ".join(s["stage"] + ("*" if s["optional"] else "") for s in stages(route, ui, database))


def start_command(route: str, mode: str | None = None) -> str:
    """El comando con el que se empieza: el piloto recorre todo; por etapas, la primera es siempre el brief."""
    if mode == "piloto":
        return "/encoreauto"
    return "/encoreidea" if route == "nuevo" else "/encorelab"


def plan_lines(route: str, ui: bool | None = None, database: bool | None = None, mode: str | None = None) -> list[str]:
    """La ruta en pocas líneas, una por etapa: lo que muestra ``encorelab init`` al terminar la entrevista."""
    sc = SCENARIOS[route]
    rows = stages(route, ui, database)
    out = [texto("routes.plan_lines.tu_ruta", route=route, title=sc['title'])]
    for i, s in enumerate(rows, 1):
        out.append(f"  {i}. {s['stage'] + ('*' if s['optional'] else ''):<10} {s['command']:<14} {s['what']}")
    if any(s["optional"] for s in rows) or any(p.endswith("*") for s in rows for p in s["phases"]):
        out.append("  " + NOTE)
    if mode == "piloto":
        out += _kv("", texto("routes.plan_lines.en_piloto_automatico_no_escribes"), pad=0)
    else:
        out += _kv("", texto("routes.plan_lines.cada_etapa_se_detiene_al", mode=sc['mode']), pad=0)
    out += _kv("", texto("routes.plan_lines.la_brujula_confirma_la_ruta", route=route), pad=0)
    return out


def render_route(route: str, ui: bool | None = None, database: bool | None = None, state: dict | None = None) -> str:
    """Una ruta en detalle."""
    from .cards import next_step
    sc = SCENARIOS[route]
    rows = stages(route, ui, database)
    out = [texto("routes.render_route.ruta", route=route, title=sc['title']), ""]
    out += _kv(texto("routes.render_route.parte_de"), sc["from"]) + _kv(texto("routes.render_route.llega_a"),
        sc["to"]) + _kv(texto("routes.render_route.camino"), path_line(route, ui, database)) + [""]
    for i, s in enumerate(rows, 1):
        name = s["stage"] + ("*" if s["optional"] else "")
        out.append(f"  {i}. {name:<10} {s['command']:<14} {s['what']}")
        if s["phases"]:
            out += _kv(texto("routes.render_route.fases"), ", ".join(s["phases"]), indent=31, pad=10)
            out += _kv(texto("routes.render_route.trabajan"), ", ".join(s["who"]), indent=31, pad=10)
    if any(s["optional"] for s in rows) or any(p.endswith("*") for s in rows for p in s["phases"]):
        out += ["", "  " + NOTE]
    n = next_step({"route": route, **({"next_folder": state.get("next_folder")} if state else {})})
    out.append("")
    out += _kv(texto("routes.render_route.paridad"), sc["parity"])
    out += _kv(texto("routes.render_route.modo"), f"{sc['mode']}: {sc['mode_why']}")
    out += _kv(texto("routes.render_route.empieza"), texto("routes.render_route.por_etapas_con_en_piloto",
        start_command=start_command(route)))
    out += _kv(texto("routes.render_route.despues"), texto("routes.render_route.que", command=n['command'], what=n['what']))
    out += _kv("", texto("routes.render_route.por_que", why=n['why']))
    if n["first"]:
        out += _kv("", texto("routes.render_route.antes", first=n['first']))
    if n["also"]:
        out += _kv("", texto("routes.render_route.ademas", also=n['also']))
    if sc["tips"]:
        out += ["", texto("routes.render_route.consejos")]
        for t in sc["tips"]:
            out += _bullet(t)
    return "\n".join(out)


def render_index(current: str | None = None, ui: bool | None = None, database: bool | None = None,
                 medida: bool = False) -> str:
    """Los seis escenarios en una pantalla. Con ``medida`` nombra al final la séptima ruta, a la medida, que se arma
    con ``encorelab medida`` y no es un escenario fijo."""
    from .hooks.check_policy import STAGES
    out = [texto("routes.render_index.rutas_de_encorelab_elige_por"), "",
           texto("routes.render_index.camino",
                 dato=format(texto("routes.render_index.ruta"), '<12'),
                 dato2=format(texto("routes.render_index.escenario"), '<50'))]
    for route in ORDER:
        mine = route == current
        line = path_line(route, ui if mine else None, database if mine else None)
        out.append(f"{'▶' if mine else ' '} {route:<12}{SCENARIOS[route]['title']:<50}{line}")
    out += ["", "  " + NOTE,
            texto("routes.render_index.todas_terminan_en_el_encore"), "",
            *_kv("", texto("routes.render_index.cada_etapa_es_un_comando") + " · ".join(f"{name} {cmd}" for name, (cmd,
                _) in STAGES.items())
                 + " · Encore /encoreloop", pad=0),
            texto("routes.render_index.en_piloto_automatico_cualquiera_se"), "",
            texto("routes.render_index.despues_del_ciclo")]
    for need, what in AFTER:
        out += _bullet(f"{need}: {what}")
    out += ["",
        texto("routes.render_index.una_ruta_en_detalle_encorelab") + (texto("routes.render_index.este_proyecto_va_por",
          current=current) if current else "")]
    if medida:
        out += ["", "  " + MEDIDA_LINE]
    return "\n".join(out)


def as_data(route: str, ui: bool | None = None, database: bool | None = None, state: dict | None = None) -> dict:
    from .cards import next_step
    sc = SCENARIOS[route]
    return {"route": route, "title": sc["title"], "from": sc["from"], "to": sc["to"], "path": path_line(route, ui, database),
            "stages": stages(route, ui, database), "parity": sc["parity"], "mode": sc["mode"], "mode_why": sc["mode_why"],
            "start": {"by_stage": start_command(route), "pilot": "/encoreauto"}, "tips": sc["tips"],
            "after": next_step({"route": route, **({"next_folder": state.get("next_folder")} if state else {})})}
