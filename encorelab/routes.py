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

ORDER = ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift")
MEDIDA = "medida"                       # no entra en ORDER ni en SCENARIOS: los escenarios siguen siendo seis
MEDIDA_TITLE = "Ruta a la medida"
MEDIDA_LINE = ("¿Ninguna calza, o es algo puntual? Hay una séptima: la ruta a la medida, que arma el camino con los "
               "agentes justos para lo que necesitas. Detalle: encorelab rutas medida")
WIDTH = 100
NOTE = "* Oficio solo si hay interfaz; las fases de base de datos (datos, datos-objetivo), solo si hay base."
STAGE_WHAT = {
    "Preflight": "el brief: objetivo, métricas, ruta y Fiscales",
    "Idea": "la idea se vuelve esencia y specs por unidad",
    "Forja": "entender el sistema: specs con evidencia, Fiscales y ronda de seguridad",
    "Giro": "arquitectura, tecnología, base de datos y plan por partes",
    "Oficio": "diseño de la interfaz y prototipo",
    "Obra": "construcción verificada, control de seguridad y entrega",
    "Encore": "después del ciclo: revisar si sigue vigente o abrir otra vuelta",
}

SCENARIOS: dict[str, dict] = {
    "nuevo": {
        "title": "De una idea a un prototipo",
        "from": "una idea; todavía no hay sistema",
        "to": "un producto que funciona, construido en la carpeta de la versión nueva",
        "parity": "no aplica: no hay un sistema anterior con qué comparar",
        "mode": "piloto automático, con nivel ligero",
        "mode_why": "hay poco que proteger y la velocidad importa más que cada decisión",
        "tips": [
            "Si la idea está en bruto, antes: `/encore-brainstorm` (equipo a pedido) separa el problema de la solución y "
            "deja la idea lista para `/encoreidea`.",
            "La segunda vuelta no parte de cero: `/encoreloop evolve` abre otra vuelta de la idea sobre lo ya construido.",
        ],
    },
    "mejora": {
        "title": "De una idea a mejorar un sistema que ya existe",
        "from": "un sistema que funciona y una idea que toca una parte",
        "to": "la mejora construida en una copia aparte; tu sistema no se toca",
        "parity": "no exigida",
        "mode": "por etapas",
        "mode_why": "la Forja se limita al área que toca la idea (`scope`) y conviene revisar lo que encontró antes de diseñar",
        "tips": [
            "El brief lleva la idea y el área que toca (`scope`): la Forja no recorre todo el sistema.",
            "Para una función suelta, sin abrir un ciclo: `/encore-forward` (equipo a pedido).",
        ],
    },
    "forge": {
        "title": "Entender y documentar un sistema",
        "from": "un sistema que nadie tiene bien documentado",
        "to": "esencia, specs por unidad e informe de confianza, todo con evidencia; no se construye nada",
        "parity": "no aplica: esta ruta no construye",
        "mode": "etapa autónoma o piloto automático",
        "mode_why": "no se toca código, así que el riesgo es bajo; las dudas se responden juntas al cerrar la Forja",
        "tips": [
            "Es el primer ciclo de la forma conservadora de modernizar: entender primero, decidir después.",
            "Para mostrar el sistema a otros: `/encore-docs` (equipo a pedido) arma un mini-sitio con lo documentado.",
        ],
    },
    "evoluciona": {
        "title": "Evolucionar un sistema en su misma tecnología",
        "from": "un sistema que sirve y se queda en su tecnología",
        "to": "el mismo sistema mejorado por partes, en una copia aparte",
        "parity": "obligatoria: la entrega no cierra sin `encorelab parity` en verde en los dos lados",
        "mode": "por etapas hasta el Giro",
        "mode_why": "los cachos bloqueantes y el plan por partes cambian todo lo que viene después",
        "tips": [
            "Entre ciclos, una función nueva va con `/encore-forward` y un cambio chico con `/encore-code-express`; "
            "después, `/encoreloop check`.",
        ],
    },
    "rebuild": {
        "title": "De un legado a una versión modernizada",
        "from": "un sistema legado que hay que llevar a mejor tecnología",
        "to": "la versión nueva en su carpeta, con lo que el negocio necesita conservar",
        "parity": "recomendada",
        "mode": "por etapas hasta el Giro y después piloto automático",
        "mode_why": "los cachos bloqueantes y la elección de tecnología cambian todo lo que viene después",
        "tips": [
            "Conservadora, en dos ciclos: primero la ruta `forge`; después `/encoreloop evolve` con `rebuild` y "
            "`reuse_forge: true`, que se salta la Forja y parte en `/encoreshift`.",
            "Mixta, con piloto: `/encoreauto hasta arquitectura` corre el brief y la Forja y se detiene antes del Giro; "
            "revisas y vuelves a escribir `/encoreauto`.",
            "Si la migración cambia de paradigma o tiene muchas pantallas, dentro del Giro: `/encore-migrate` "
            "(equipo a pedido) profundiza en el destino de cada regla.",
        ],
    },
    "shift": {
        "title": "Migrar conservando el comportamiento exacto",
        "from": "un sistema que hay que llevar a otra tecnología sin cambiar lo que hace",
        "to": "la versión nueva, con el mismo comportamiento comprobado contra el original",
        "parity": "obligatoria: lo que el original hace es la referencia",
        "mode": "por etapas hasta el Giro y después piloto automático",
        "mode_why": "la estrategia de migración se decide en el Giro; después manda la paridad",
        "tips": [
            "Conservadora, en dos ciclos: primero la ruta `forge`; después `/encoreloop evolve` con `shift` y "
            "`reuse_forge: true`.",
            "Dentro del Giro, `/encore-migrate` (equipo a pedido) profundiza en el cambio de paradigma y las pantallas.",
        ],
    },
}

AFTER = [
    ("Otra vuelta de mejora", "responder las decisiones → `/encoreloop evolve`"),
    ("Saber si las specs siguen vigentes", "`/encoreloop check`, cada vez que el código cambie"),
    ("Otra revisión sin abrir ciclo", "`/encoreloop fiscales`, por ejemplo al cambiar de modelo"),
    ("Una función nueva entre ciclos", "`/encore-forward` → `/encoreloop check`"),
    ("Un cambio chico", "`/encore-code-express` → `/encoreloop check`"),
    ("Un error", "`/encore-debugger` → `/encore-debugger-fix`"),
    ("Mejorar el código por dentro", "`/encore-refactor`"),
    ("Mostrar el sistema a otros", "`/encore-docs`"),
]

# Lo que la persona puede querer, para recomendarle una ruta sin que tenga que conocer sus nombres.
WANTS = (
    ("entender", "Entenderlo y dejarlo documentado, sin cambiarlo"),
    ("parte", "Mejorar o agregar una parte, a partir de una idea"),
    ("mismo", "El mismo sistema, mejorado, en la tecnología que ya tiene"),
    ("otro", "Reconstruirlo en una tecnología mejor"),
    ("nuevo", "Algo que hoy no existe"),
)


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
        return "nuevo", "no partes de un sistema: la idea se convierte en specs y de ahí en un producto"
    if want == "entender":
        return "forge", "solo necesitas entenderlo: esta ruta lo documenta con evidencia y no construye nada"
    if want == "parte":
        return "mejora", "la idea toca una parte: se estudia solo esa área y se construye en una copia aparte"
    if want == "mismo":
        return "evoluciona", "se queda en su tecnología: se mejora por partes y la paridad comprueba que nada se rompe"
    if same_behaviour:
        return "shift", "cambia la tecnología pero no lo que hace: la paridad con el original es obligatoria"
    return "rebuild", "cambia la tecnología y puede cambiar lo que hace: se reconstruye con lo que el negocio necesita conservar"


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
                        "what": "el brief de la idea: objetivo, métricas y Fiscales" if idea_door else STAGE_WHAT.get(stage, "")})
        row = out[-1]
        row["phases"].append(phase + ("*" if database is None and phase in DB_PHASES else ""))
        alias = PHASES[phase].get("alias")
        if alias and alias not in row["who"]:
            row["who"].append(alias)
    for row in out:
        row["optional"] = ui is None and row["stage"] == "Oficio"
        if row["stage"] == "Giro" and database is False:
            row["what"] = "arquitectura, tecnología y plan por partes"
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
    out = [f"Tu ruta: {route} · {sc['title']}"]
    for i, s in enumerate(rows, 1):
        out.append(f"  {i}. {s['stage'] + ('*' if s['optional'] else ''):<10} {s['command']:<14} {s['what']}")
    if any(s["optional"] for s in rows) or any(p.endswith("*") for s in rows for p in s["phases"]):
        out.append("  " + NOTE)
    if mode == "piloto":
        out += _kv("", "En piloto automático no escribes cada comando: `/encoreauto` recorre todas las etapas y muestra "
                       "una tarjeta al pasar de una a otra.", pad=0)
    else:
        out += _kv("", f"Cada etapa se detiene al cerrar y muestra su tarjeta. Para esta ruta conviene: {sc['mode']}.", pad=0)
    out += _kv("", f"La Brújula confirma la ruta en el brief. Detalle: encorelab rutas {route}", pad=0)
    return out


def render_route(route: str, ui: bool | None = None, database: bool | None = None, state: dict | None = None) -> str:
    """Una ruta en detalle."""
    from .cards import next_step
    sc = SCENARIOS[route]
    rows = stages(route, ui, database)
    out = [f"Ruta {route} · {sc['title']}", ""]
    out += _kv("Parte de", sc["from"]) + _kv("Llega a", sc["to"]) + _kv("Camino", path_line(route, ui, database)) + [""]
    for i, s in enumerate(rows, 1):
        name = s["stage"] + ("*" if s["optional"] else "")
        out.append(f"  {i}. {name:<10} {s['command']:<14} {s['what']}")
        if s["phases"]:
            out += _kv("fases:", ", ".join(s["phases"]), indent=31, pad=10)
            out += _kv("trabajan:", ", ".join(s["who"]), indent=31, pad=10)
    if any(s["optional"] for s in rows) or any(p.endswith("*") for s in rows for p in s["phases"]):
        out += ["", "  " + NOTE]
    n = next_step({"route": route, **({"next_folder": state.get("next_folder")} if state else {})})
    out.append("")
    out += _kv("Paridad", sc["parity"])
    out += _kv("Modo", f"{sc['mode']}: {sc['mode_why']}")
    out += _kv("Empieza", f"por etapas, con `{start_command(route)}`; en piloto automático, con `/encoreauto <pedido>`")
    out += _kv("Después", f"`{n['command']}`, que {n['what']}")
    out += _kv("", f"Por qué: {n['why']}")
    if n["first"]:
        out += _kv("", f"Antes: {n['first']}")
    if n["also"]:
        out += _kv("", f"Además: {n['also']}")
    if sc["tips"]:
        out += ["", "  Consejos"]
        for t in sc["tips"]:
            out += _bullet(t)
    return "\n".join(out)


def render_index(current: str | None = None, ui: bool | None = None, database: bool | None = None,
                 medida: bool = False) -> str:
    """Los seis escenarios en una pantalla. Con ``medida`` nombra al final la séptima ruta, a la medida, que se arma
    con ``encorelab medida`` y no es un escenario fijo."""
    from .hooks.check_policy import STAGES
    out = ["Rutas de EncoreLab: elige por lo que tienes y por lo que quieres tener al final.", "",
           f"  {'Ruta':<12}{'Escenario':<50}Camino"]
    for route in ORDER:
        mine = route == current
        line = path_line(route, ui if mine else None, database if mine else None)
        out.append(f"{'▶' if mine else ' '} {route:<12}{SCENARIOS[route]['title']:<50}{line}")
    out += ["", "  " + NOTE,
            "  Todas terminan en el Encore: respondes las decisiones y sigues con `/encoreloop`.", "",
            *_kv("", "Cada etapa es un comando: " + " · ".join(f"{name} {cmd}" for name, (cmd, _) in STAGES.items())
                 + " · Encore /encoreloop", pad=0),
            "  En piloto automático cualquiera se lanza con una sola línea: /encoreauto <pedido>", "",
            "  Después del ciclo"]
    for need, what in AFTER:
        out += _bullet(f"{need}: {what}")
    out += ["", "  Una ruta en detalle: encorelab rutas <ruta>" + (f"   (este proyecto va por `{current}`)" if current else "")]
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
