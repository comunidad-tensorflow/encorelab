"""Instalador de EncoreLab en modo texto, a la antigua: ``encorelab init``.

Pantalla de terminal con banner, pasos numerados y opciones con número. Solo biblioteca estándar.
Pregunta lo que el Acto 0 necesita para no partir de cero (proyecto, empresa, objetivo, modelos,
nivel y modo), instala los agentes en el proyecto y deja todo en ``.encorelab/setup.json`` y en
``_encore_sdd/inputs/contexto.md`` para que La Brújula lo lea.

Sin terminal interactiva (CI, tests) o con ``--yes`` usa los valores de los argumentos.

Sobre un proyecto ya preparado no hace nada y apunta a ``encorelab update``. Con ``--force`` vuelve a preguntar (lo ya
respondido es el valor por defecto) y a instalar los agentes, pero el ciclo sigue donde estaba: ``--force`` nunca lo
reinicia. El nivel y el modo nuevos valen desde ese momento. Lo que fija el brief (camino, objetivo, modelos) entra en
el brief si todavía no se cierra; si ya se cerró, se avisa y queda anotado para el del siguiente ciclo.

Con un brief ya cerrado hay dos cosas distintas, y no se mezclan:

- **antes**: lo vigente, que es lo que dice ese brief (y el estado, para el camino y el nivel). ``setup.json`` solo
  completa lo que falte ahí: el proyecto se pudo preparar solo y las respuestas se las dio la persona a La Brújula.
- **ahora**: lo que se pide en un argumento o en la entrevista; si no se pide nada, lo que ya estaba anotado para el
  ciclo siguiente (``pending_changes``); si no hay nada anotado, lo vigente.

Es un cambio lo que alguien pidió y no es igual a lo vigente. Se conserva anotado hasta que el brief siguiente lo adopta.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_FORWARD, DEFAULT_OUTPUT, ENCORE_DIR, __version__
from . import routes as route_plan

AGENTS_ROOT = Path(__file__).resolve().parent / "skills"        # el catálogo de agentes que trae el paquete
AMBER, DIM, BOLD, GREEN, RED, RESET = "\033[38;5;42m", "\033[2m", "\033[1m", "\033[32m", "\033[31m", "\033[0m"

BANNER = r"""
 ███████╗███╗   ██╗ ██████╗ ██████╗ ██████╗ ███████╗██╗      █████╗ ██████╗
 ██╔════╝████╗  ██║██╔════╝██╔═══██╗██╔══██╗██╔════╝██║     ██╔══██╗██╔══██╗
 █████╗  ██╔██╗ ██║██║     ██║   ██║██████╔╝█████╗  ██║     ███████║██████╔╝
 ██╔══╝  ██║╚██╗██║██║     ██║   ██║██╔══██╗██╔══╝  ██║     ██╔══██║██╔══██╗
 ███████╗██║ ╚████║╚██████╗╚██████╔╝██║  ██║███████╗███████╗██║  ██║██████╔╝
 ╚══════╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═╝╚═════╝"""

MODELS = {
    "claude": {"label": "Claude (Claude Code)", "bin": "claude", "engine": "claude-code"},
    "codex": {"label": "Codex (OpenAI)", "bin": "codex", "engine": "codex"},
    "gemini": {"label": "Gemini CLI (Google)", "bin": "gemini", "engine": "gemini-cli"},
}
LEVELS = {
    "ligero": {"doc_level": "esencial", "sample": 10, "help": "rápido y barato: lo esencial, muestra de 10 claims por fiscal"},
    "completo": {"doc_level": "completo", "sample": 20, "help": "equilibrado (recomendado): specs completas, muestra de 20"},
    "detallado": {"doc_level": "detallado", "sample": 40, "help": "máximo detalle: más evidencia y muestra de 40"},
}
ROUTES = {
    "nuevo": "Una idea → construir algo nuevo",
    "mejora": "Una idea → mejorar un sistema que ya tengo (en copia aparte)",
    "forge": "Un sistema → entenderlo y documentarlo (specs y esencia)",
    "evoluciona": "Un sistema → evolucionarlo en su misma tecnología",
    "rebuild": "Un sistema → reconstruirlo con mejor tecnología",
}
# `shift` no es una de las cinco opciones: entra con `--route shift`, por el brief o por la recomendación («No sé»,
# cuando la persona dice que la versión nueva debe hacer exactamente lo mismo). Se ofrece en la lista a quien ya va por ahí.
ROUTE_TEXT = {**ROUTES, "shift": "Un sistema → reconstruirlo con el mismo comportamiento exacto"}
ASK_ME = "recomienda"                  # la opción «No sé»: tres preguntas cerradas y el kernel propone la ruta
# Va bajo la opción «No sé», en letra tenue: la ruta a la medida no se elige en este menú, se arma en el asistente.
ASSISTED_NOTE = ("¿Es algo puntual, o ninguna calza? Deja el camino propuesto: la ruta a la medida se arma después,\n"
                 "      en tu asistente, con /encorelab medida. Detalle: encorelab rutas medida")
MODES = {
    "paso": "Por etapas, preguntándome solo lo decisivo (más lento)",
    "etapa": "Por etapas, sin preguntas: guarda las dudas y las respondo juntas al final de cada etapa",
    "piloto": "Piloto automático: todas las etapas seguidas, sin preguntas; las reviso al final",
}
MODES_HELP = (
    "Una etapa es un comando: brief, Forja, Giro, Oficio, Obra. En los tres modos EncoreLab decide lo que puede",
    "esperar y lo deja escrito en _encore_sdd/memoria/decisiones-piloto.md, donde lo respondes cuando quieras.",
)
MODE_SHORT = {"paso": "por etapas, pregunta lo decisivo", "etapa": "por etapas, sin preguntas", "piloto": "piloto automático"}
# Lo que fija el brief: si ya se cerró, un cambio en `init --force` no entra en el ciclo en curso.
BRIEF_FIELDS = {"route": "camino", "idea": "idea", "scope": "área que toca", "objective": "objetivo",
                "models": "modelos", "sample": "muestra de Los Fiscales"}


def _vt_enabled() -> bool:
    """En Windows la consola clásica solo entiende colores ANSI si se activa el modo de terminal virtual."""
    if os.name != "nt":
        return True
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-11)                       # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not k32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(mode.value & 0x0004 or k32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def use_color(stream=None) -> bool:
    """Color solo en una terminal de verdad que lo entiende; nunca con NO_COLOR, TERM=dumb ni salida redirigida."""
    stream = stream or sys.stdout
    try:
        tty = stream.isatty()
    except Exception:
        tty = False
    if not tty or os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    return _vt_enabled()


class UI:
    def __init__(self, color: bool):
        self.color = color

    def c(self, code: str, text: str) -> str:
        return f"{code}{text}{RESET}" if self.color else text

    def out(self, text: str = "") -> None:
        print(text, flush=True)

    def type(self, text: str, delay: float = 0.004) -> None:
        if not self.color:
            return self.out(text)
        for ch in text:
            sys.stdout.write(ch); sys.stdout.flush(); time.sleep(delay)
        sys.stdout.write("\n")

    def rule(self) -> None:
        self.out(self.c(DIM, " " + "─" * 74))

    def step(self, n: int, total: int, title: str) -> None:
        self.out()
        self.out(self.c(AMBER, f" [{n}/{total}] ") + self.c(BOLD, title.upper()))
        self.rule()

    def ask(self, label: str, default: str = "", required: bool = False) -> str:
        hint = self.c(DIM, f" [{default}]") if default else ""
        while True:
            try:
                v = input(f"   {label}{hint}\n   {self.c(AMBER, '›')} ").strip()
            except EOFError:
                v = ""
            v = v or default
            if v or not required:
                return v
            self.out(self.c(RED, "   (este dato es obligatorio)"))

    def choose(self, label: str, options: list[tuple[str, str]], default: int = 1) -> str:
        self.out(f"   {label}")
        for i, (_, text) in enumerate(options, 1):
            mark = self.c(AMBER, f"   {i})") if i == default else f"   {i})"
            self.out(f"{mark} {text}")
        while True:
            try:
                v = input(f"   {self.c(AMBER, '›')} " + self.c(DIM, f"[{default}] ")).strip()
            except EOFError:
                v = ""
            if not v:
                return options[default - 1][0]
            if v.isdigit() and 1 <= int(v) <= len(options):
                return options[int(v) - 1][0]
            self.out(self.c(RED, f"   elige un número entre 1 y {len(options)}"))

    def yes(self, label: str, default: bool = True) -> bool:
        d = "S/n" if default else "s/N"
        try:
            v = input(f"   {label} {self.c(DIM, f'[{d}]')} {self.c(AMBER, '›')} ").strip().lower()
        except EOFError:
            v = ""
        return default if not v else v in ("s", "si", "sí", "y", "yes")

    def progress(self, label: str, fn):
        bar = 30
        if self.color:
            for i in range(bar + 1):
                sys.stdout.write(f"\r   {label:<42} [{'▓' * i}{'░' * (bar - i)}]"); sys.stdout.flush(); time.sleep(0.008)
        res = fn()
        self.out(("\r   " if self.color else "   ") + f"{label:<42} " + self.c(GREEN, "[ OK ]") + " " * 26)
        return res


def detect_models() -> dict[str, bool]:
    return {k: shutil.which(v["bin"]) is not None for k, v in MODELS.items()}


def banner(ui: UI) -> None:
    ui.out(ui.c(AMBER, BANNER))
    ui.out(ui.c(DIM, f"  v{__version__}") + "   " + ui.c(BOLD, "Re-desarrollar software, ") + ui.c(AMBER, "otra vez y mejor") + ui.c(BOLD, ", con gobierno."))
    ui.out(ui.c(DIM, "         El agente declara, el kernel verifica."))


def menu(ui: UI) -> None:
    banner(ui)
    ui.out()
    ui.out("  " + ui.c(AMBER, "encorelab setup") + "       una vez por computador: /encorelab disponible en todos tus proyectos")
    ui.out("  " + ui.c(AMBER, "encorelab init") + "        preparar este proyecto con el asistente (o escribe /encorelab en tu asistente)")
    ui.out("  " + ui.c(AMBER, "encorelab doctor") + "      revisar la instalación: sistema, Python, asistentes y agentes")
    ui.out("  " + ui.c(AMBER, "encorelab resume") + "      ver en qué va el ciclo y qué comando sigue")
    ui.out("  " + ui.c(AMBER, "encorelab upgrade") + "     buscar e instalar una versión nueva de EncoreLab")
    ui.out("  " + ui.c(AMBER, "encorelab usage") + "       costo: tiempo y tokens por fase")
    ui.out("  " + ui.c(AMBER, "encorelab --help") + "      todos los comandos")
    ui.out()


def _has_code(root: Path) -> bool:
    """¿Hay un sistema en la carpeta? (para proponer el camino por defecto)."""
    skip = {".git", ENCORE_DIR, "node_modules", ".claude", ".agents"}
    for p in root.iterdir() if root.exists() else []:
        if p.name in skip or p.name.startswith("_encore"):
            continue
        if p.is_dir() or p.suffix.lower() in {".py", ".js", ".ts", ".java", ".cs", ".go", ".rb", ".php", ".sql", ".html"}:
            return True
    return False


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_bytes())
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _state_readable(root: Path) -> bool:
    try:
        return isinstance(json.loads((root / ENCORE_DIR / "state.json").read_bytes()), dict)
    except (OSError, UnicodeDecodeError, ValueError):
        return False


def keep_or_backup_state(root: Path, say) -> bool:
    """``init --force`` sobre un proyecto ya preparado: ¿se conserva el estado del ciclo?

    True si ``state.json`` se puede leer: se deja tal cual (fase, eventos, piloto automático). Si no se puede leer,
    se aparta con fecha en el nombre (no se borra), se avisa con ``say`` y se devuelve False para que se cree uno nuevo.
    """
    path = root / ENCORE_DIR / "state.json"
    if not path.exists():
        return False
    if _state_readable(root):
        return True
    backup = path.with_name(f"state.json.respaldo-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
    os.replace(path, backup)
    say(f"{ENCORE_DIR}/state.json no se podía leer: lo dejé como {ENCORE_DIR}/{backup.name} y empiezo un estado nuevo.")
    return False


def asked_level(args) -> str | None:
    """El nivel pedido en un argumento de ``init``: ``--level`` o, con el nombre que guarda el estado, ``--doc-level``."""
    level = getattr(args, "level", None)
    if level:
        return level
    doc = getattr(args, "doc_level", None)
    return next((k for k, v in LEVELS.items() if v["doc_level"] == doc), None) if doc else None


def asked_languages(args) -> dict:
    """Los idiomas que se pidieron en un argumento de ``init`` (``--chat-language``, ``--doc-language``).

    Solo los que traen valor. Sin pedirlo, un proyecto nuevo parte en «es» y uno ya preparado sigue con el que tenía,
    también si se cambió con ``encorelab state set``.
    """
    return {k: v for k in ("chat_language", "doc_language") for v in [str(getattr(args, k, None) or "").strip()] if v}


def apply_languages(sm, langs: dict) -> bool:
    """Deja en un estado ya existente los idiomas pedidos que no sean los suyos. True si cambió algo (falta guardar).

    Lo anota igual que ``encorelab state set``. La fase, los eventos anteriores y el modo no se tocan.
    """
    new = {k: v for k, v in langs.items() if sm.state.get(k) != v}
    if new:
        sm.state.update(new)
        sm.event("set", fields=sorted(new))
    return bool(new)


def _line(value) -> str:
    return " ".join(str(value or "").split())


def _scope_text(value) -> str:
    return ", ".join(x for x in map(_line, value if isinstance(value, list) else [value]) if x)


def _models_text(first, second) -> str:
    return " + ".join(x for x in (first, second) if x and x != "none")


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _one_of(value, options):
    """El valor si es una de las opciones; None si no, también con un tipo inesperado (una lista, un número)."""
    return value if isinstance(value, str) and value in options else None


def _setup_answers(setup: dict) -> dict:
    """Lo que guarda ``setup.json`` de lo que después fija el brief."""
    models = _dict(setup.get("models"))
    primary, secondary = _one_of(models.get("primary"), MODELS), _one_of(models.get("secondary"), MODELS)
    if primary and not secondary:
        secondary = "none"                     # se respondió: un solo modelo
    return {"route": _one_of(setup.get("route"), ROUTE_TEXT), "idea": _line(setup.get("idea")),
            "scope": _scope_text(setup.get("scope")), "objective": _line(setup.get("objective_hint")),
            "primary": primary, "secondary": secondary, "models": _models_text(primary, secondary),
            "sample": _dict(setup.get("reviewers")).get("sample")}


def _brief_answers(root: Path, state: dict) -> dict:
    """Lo mismo, según el último brief que se cerró. Mientras se prepara el de un ciclo nuevo es el del ciclo anterior,
    archivado al abrirlo: el de ``.encorelab/brief.json`` puede estar a medio escribir."""
    base, cycle = root / ENCORE_DIR, state.get("cycle")
    brief = {}
    if state.get("phase") == "preflight" and isinstance(cycle, int):
        brief = _read_json(base / "cycles" / f"{cycle - 1:02d}" / "brief.json")
    brief = brief or _read_json(base / "brief.json")
    rev = _dict(brief.get("reviewers"))
    critic = _one_of(rev.get("critic"), (*MODELS, "human"))
    cross = _one_of(rev.get("cross"), (*MODELS, "human")) if rev.get("mode") == "dual" else None    # con un fiscal no se usa
    route = _one_of(state.get("route"), ROUTE_TEXT) or _one_of(brief.get("route"), ROUTE_TEXT)
    return {"route": route, "idea": _line(brief.get("idea")), "scope": _scope_text(brief.get("scope")),
            "objective": _line(brief.get("objective")), "primary": critic if critic in MODELS else None,
            "secondary": (cross if cross in MODELS else "none") if critic else None,
            "models": _models_text(critic, cross) if critic else "", "sample": rev.get("sample")}


def _noted_changes(setup: dict) -> dict:
    """Lo que un ``init --force`` anterior dejó para el brief siguiente: ``{nombre: [antes, ahora]}``."""
    noted = _dict(setup.get("pending_changes"))
    return {label: noted[label] for label in BRIEF_FIELDS.values()
            if isinstance(noted.get(label), list) and len(noted[label]) == 2}


def _brief_now(a: dict) -> dict:
    """Las respuestas de ahora, en la forma en que se comparan."""
    return {"route": a["route"], "idea": _line(a["idea"]), "scope": _scope_text(a["scope"].split(",")),
            "objective": _line(a["objective"]), "models": _models_text(a["primary"], a["secondary"]),
            "sample": LEVELS[a["level"]]["sample"] if a["level"] in LEVELS else None}


def _brief_changes(brief: dict, setup: dict, noted: dict, now: dict, asked: set) -> dict:
    """Qué cambia de lo que fija el brief: ``{nombre: [antes, ahora]}``. ``asked``: lo que se pidió esta vez.

    Lo que nadie pidió no es un cambio aunque ``setup.json`` diga otra cosa. Lo que volvió a como estaba deja de contar.
    """
    out = {}
    for k, label in BRIEF_FIELDS.items():
        if k in asked or label in noted:
            was = brief.get(k) or (noted[label][0] if label in noted else setup.get(k)) or ""
            if was != (now[k] or ""):
                out[label] = [was, now[k] or ""]
    return out


def _context_head(setup: dict, scope_sep: str = ", ", routes: dict = ROUTE_TEXT) -> str:
    """La parte de ``inputs/contexto.md`` que escribe EncoreLab. Sale solo de ``setup.json``: así se reconoce después."""
    company = _dict(setup.get("company"))
    scope = setup.get("scope") if isinstance(setup.get("scope"), list) else []
    scope = scope_sep.join(str(x) for x in scope)
    return (f"# Contexto inicial · {setup.get('project')}\n\n"
            f"- **Camino:** {setup.get('route')} · {routes.get(_one_of(setup.get('route'), routes), '')}\n"
            + (f"- **Idea:** {setup['idea']}\n" if setup.get("idea") else "")
            + (f"- **Área que toca la mejora:** {scope}\n" if scope else "")
            + f"- **Sistema:** {setup.get('system') or '(por completar)'}\n"
            f"- **Empresa:** {company.get('name') or '(por completar)'} · {company.get('industry') or 'rubro por completar'}"
            f" · {company.get('country') or ''}\n"
            f"- **Objetivo del ciclo (borrador):** {setup.get('objective_hint') or '(lo afina La Brújula en el Acto 0)'}\n")


CONTEXT_TAIL = ("\nAgrega aquí lo que el código no cuenta: capturas de pantalla, dump de la base de datos, manuales,\n"
                "quién conoce las reglas del negocio. La Brújula lo lee antes de preguntar.\n")


def _context_quoted(output: Path, phase: str) -> bool:
    """¿Las claims citan ``contexto.md``? Lo citan por línea y con su huella: cambiarlo las dejaría desplazadas. En la
    ideación El Inventor lo está leyendo para eso."""
    if phase == "ideacion":
        return True
    for p in sorted((output / "claims").glob("*.jsonl")):
        try:
            if b"contexto.md" in p.read_bytes():
                return True
        except OSError:
            continue
    return False


def write_context(path: Path, setup: dict, prev: dict, quoted: bool = False) -> str:
    """Escribe ``inputs/contexto.md`` o lo pone al día con las respuestas nuevas. Lo que agregó la persona no se toca.

    Solo se reemplaza la cabecera que escribió EncoreLab, y solo si sigue tal cual. Devuelve ``guardado``, ``igual``
    (nada que cambiar), ``citado`` (ver ``_context_quoted``) o ``editado`` (la cabecera ya no es la de EncoreLab).
    """
    head = _context_head(setup)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(head + CONTEXT_TAIL, encoding="utf-8")
        return "guardado"
    if _context_head(prev) == head:
        return "igual"
    if quoted:
        return "citado"
    data = path.read_bytes()                       # en bytes: lo demás queda idéntico, con sus fines de línea
    # la 1.5.0 dejaba el área como se tecleó y `shift` sin explicación
    known = [_context_head(prev, sep, routes) for sep in (", ", ",") for routes in (ROUTE_TEXT, ROUTES)] if prev else []
    for eol in (b"\n", b"\r\n"):
        new = head.encode("utf-8").replace(b"\n", eol)
        if new in data:
            return "igual"
        for old in known:
            block = old.encode("utf-8").replace(b"\n", eol)
            if block in data:
                path.write_bytes(data.replace(block, new, 1))
                return "guardado"
    return "editado"


def run_wizard(root: Path, args) -> int:
    writing: list[bool] = []                   # deja de estar vacía cuando se empieza a escribir en la carpeta
    try:
        return _run_wizard(root, args, writing)
    except KeyboardInterrupt:                  # Ctrl-C: una línea que diga cómo quedó, no un volcado de Python
        print("\nQuedó a medias. Para completarlo: encorelab init --force" if writing else
              "\nCancelado. No se escribió nada.", file=sys.stderr)
        return 130


def _known(brief: dict) -> tuple:
    """Lo que el brief ya dice de la interfaz y de la base de datos (``None``: todavía no se sabe)."""
    return tuple(brief.get(k) if isinstance(brief.get(k), bool) else None for k in ("ui", "database"))


def _choose_route(ui: "UI", root: Path, routes: dict, current: str) -> str:
    """El paso 2 de la entrevista: elegir la ruta, o pedir una recomendación con tres preguntas cerradas."""
    while True:
        keys = list(routes)
        options = [(k, f"{k:<11} {v}") for k, v in routes.items()] + [
            (ASK_ME, "No sé: recomiéndame una ruta\n" + ui.c(DIM, "      " + ASSISTED_NOTE))]
        picked = ui.choose("Elige el camino", options, default=keys.index(current) + 1 if current in keys else 1)
        if picked != ASK_ME:
            return picked
        ui.out()
        has_system = ui.yes("¿Ya existe un sistema (con código) del que partir?", _has_code(root))
        want, same = None, False
        if has_system:
            want = ui.choose("¿Qué quieres tener al final?", list(route_plan.WANTS), default=4)
            if want == "otro":
                same = ui.yes("¿La versión nueva tiene que hacer exactamente lo mismo que el sistema actual?", False)
        route, why = route_plan.recommend(has_system, want, same)
        ui.out()
        ui.out("   Te recomiendo " + ui.c(AMBER, route) + f": {route_plan.SCENARIOS[route]['title']}.")
        ui.out(ui.c(DIM, f"   Por qué: {why}."))
        ui.out(ui.c(DIM, f"   Modo que conviene: {route_plan.SCENARIOS[route]['mode']}."))
        if ui.yes("¿Vamos por esta ruta?", True):
            return route
        routes, current = ({**routes, route: ROUTE_TEXT[route]} if route not in routes else routes), route
        ui.out()


def _run_wizard(root: Path, args, writing: list) -> int:
    from .agents.installer import (MANIFEST, catalogue_problem, compare_versions, install, location_problem,
                                   manifest_status, newer_message, update)
    from .agents.registry import ENGINES
    from .state.machine import StateMachine, cycle_running, in_assistant_session, person_at_terminal, work_mode

    # dentro de una sesión de asistente quien corre el comando es el agente, aunque haya una terminal: no se le pregunta
    interactive = sys.stdin.isatty() and not getattr(args, "yes", False) and not in_assistant_session()
    color = use_color()
    ui = UI(color)
    det = detect_models()
    total = 7

    problem = location_problem(root, nested=getattr(args, "nested", False))
    if problem:                        # carpeta de usuario, raíz del disco o subcarpeta de un proyecto ya preparado
        print(f"✗ {problem}", file=sys.stderr)
        return 2
    prepared = (root / ENCORE_DIR / "state.json").exists()
    if prepared and not args.force:
        ui.out(f"Este proyecto ya está preparado ({ENCORE_DIR}/ existe en {root}). Para ponerlo al día: encorelab update")
        ui.out("Para volver a instalar los agentes sin tocar el ciclo: encorelab init --force")
        return 1
    if prepared:
        before = manifest_status(root).get("version")
        if compare_versions(before, __version__) == 1:         # un proyecto más nuevo no se reinstala con un kernel viejo
            print(f"✗ {newer_message(before)}", file=sys.stderr)
            return 1
    agents_root = AGENTS_ROOT
    problem = catalogue_problem(root, agents_root)
    if problem:                        # carpeta de agentes vacía o sin las puertas: se dice antes de preguntar o escribir
        print(f"✗ {problem}", file=sys.stderr)
        return 1
    # con --force sobre un proyecto preparado el ciclo se conserva y lo que ya se respondió es el valor por defecto
    kept = prepared and _state_readable(root)
    state0 = _read_json(root / ENCORE_DIR / "state.json") if kept else {}
    prev = _read_json(root / ENCORE_DIR / "setup.json") if prepared else {}
    company0 = _dict(prev.get("company"))
    manifest = _read_json(root / MANIFEST) if prepared else {}
    registered = manifest.get("engines") if isinstance(manifest.get("engines"), list) else []
    registered = [e for e in registered if _one_of(e, ENGINES)]

    # Lo que fija el brief: «antes» es lo vigente y «ahora» lo que se propone (ver el principio de este archivo). Hay un
    # brief cerrado si el ciclo pasó del preflight, si ya concluyó o si es el segundo o uno posterior.
    phase0 = state0.get("phase") or "init"
    # una ruta a la medida abierta: el cierre la nombra. Aceptada o en curso manda sobre el ciclo y el cierre manda a
    # retomarla; a medio armar no lo frena, y el cierre solo avisa. Si el archivo de ruta está dañado, el cierre
    # muestra la misma línea que `encorelab resume`, con el comando que lo guarda aparte
    from . import assisted
    from .hooks.check_policy import ROUTE_BLOCKING
    assisted0 = assisted.resume_info(root, state0) if kept else None
    damaged0 = list(assisted0["lines"]) if assisted0 and assisted0.get("label") == "dañada" else []
    assisted0 = assisted0 if assisted0 and assisted0.get("open") else None
    blocking0 = bool(assisted0) and assisted0.get("status") in ROUTE_BLOCKING
    noted, saved = _noted_changes(prev), _setup_answers(prev)
    closed = bool(noted) or (kept and (phase0 not in ("init", "preflight") or (state0.get("cycle") or 1) != 1))
    brief0 = _brief_answers(root, state0) if closed else {}
    # el modelo del proyecto; sin setup.json (se instaló a mano o se dañó), el de su primer asistente
    own = saved["primary"] or next((m for e in registered for m, v in MODELS.items() if v["engine"] == e), None)
    if own and brief0.get("primary") and MODELS[brief0["primary"]]["engine"] not in registered:
        # La plantilla del brief trae a Claude como primer fiscal. Si el proyecto no lo usa, el modelo principal sigue
        # siendo el suyo y el del brief queda, a lo más, como segundo (antes, uno que el proyecto ya tenga).
        others = [m for m in (brief0["primary"], brief0["secondary"]) if m in MODELS and m != own]
        others.sort(key=lambda m: MODELS[m]["engine"] not in registered)
        brief0.update(primary=own, secondary=others[0] if others and brief0["secondary"] != "none" else "none")
    if brief0.get("secondary") == "none" and saved["secondary"] in MODELS:
        # Los agentes dejan el brief con un solo fiscal cuando el segundo falta o falla: no es que la persona renunciara
        brief0.update(primary=saved["primary"], secondary=saved["secondary"])

    def offered(key: str):
        label = BRIEF_FIELDS.get(key) or BRIEF_FIELDS["models"]        # `primary` y `secondary` son los modelos
        first, second = (saved, brief0) if label in noted else (brief0, saved)
        return first.get(key) or second.get(key)

    # El nivel vigente es el del estado, que es lo que leen los agentes en cada fase.
    said_level = _one_of(prev.get("level"), LEVELS)
    level0 = next((k for k, v in LEVELS.items() if v["doc_level"] == state0.get("doc_level")), None) or said_level
    # El modo vigente, también si el estado se dañó: la persona ya lo eligió.
    mode0 = work_mode(state0) if kept else (_one_of(prev.get("mode"), MODES) or (
                                            "piloto" if prev.get("autopilot") is True else "paso" if prev else None))

    a = {
        "project": args.project or state0.get("project") or prev.get("project") or root.name,
        "system": getattr(args, "system", "") or prev.get("system") or "",
        "company": getattr(args, "company", "") or company0.get("name") or "",
        "industry": getattr(args, "industry", "") or company0.get("industry") or "",
        "country": getattr(args, "country", "") or company0.get("country") or "",
        "objective": getattr(args, "objective", "") or offered("objective") or "",
        "primary": getattr(args, "primary", None) or offered("primary") or own or next((k for k in MODELS if det[k]), "claude"),
        "secondary": getattr(args, "secondary", None) or offered("secondary") or "none",
        "level": asked_level(args) or level0 or "completo",
        "mode": getattr(args, "mode", None) or ("piloto" if getattr(args, "autopilot", False) else None) or mode0 or "paso",
        # Quien ya dijo que no al bloqueo no lo recibe por repetir la instalación. Sin setup.json ni un rechazo anotado
        # nunca se le preguntó: ese `false` lo deja `agents install` cuando no se le pide el bloqueo
        "hook": not getattr(args, "no_hook", False) and not (manifest.get("claude_hook") is False and (
            manifest.get("claude_hook_refused") or (root / ENCORE_DIR / "setup.json").exists())),
        "extended": bool(getattr(args, "extended", False)),
        "route": getattr(args, "route", None) or offered("route") or ("nuevo" if not _has_code(root) else "rebuild"),
        "idea": getattr(args, "idea", "") or offered("idea") or "",
        "scope": offered("scope") or "",
    }
    asked_mode = getattr(args, "mode", None) or ("piloto" if getattr(args, "autopilot", False) else None)
    # Quién cambia el modo: la misma regla de `encorelab mode`. Salir del piloto con el ciclo en curso tiene su propio
    # comando; salir de él antes de empezar o después de concluir, o volver a un modo que pregunta, lo hace una persona.
    mode_locked = kept and mode0 == "piloto" and cycle_running(state0)
    stops_more = (mode0 == "piloto" and a["mode"] != "piloto") or (mode0 == "etapa" and a["mode"] == "paso")
    mode_denied = stops_more and (mode_locked or not (interactive or person_at_terminal()))
    if mode_denied:
        a["mode"] = mode0
    # lo que se pidió esta vez de lo que fija el brief
    asked = {k for k in ("route", "idea", "objective") if getattr(args, k, None)}
    if getattr(args, "primary", None) or getattr(args, "secondary", None):
        asked.add("models")
    proposed = _brief_now(a)
    said_other = (f"{ENCORE_DIR}/setup.json decía nivel {said_level}, pero el ciclo va en {level0} y así se propone."
                  if kept and said_level and said_level != level0 and not asked_level(args) else "")

    if interactive:
        if color:
            sys.stdout.write("\033[2J\033[H")
        banner(ui)
        ui.out()
        ui.type(f"   Instalando en {ui.c(BOLD, str(root))}")
        ui.type("   Nada de tu código se modifica: EncoreLab escribe solo en .encorelab/ y _encore_*.")

        ui.step(1, total, "El proyecto")
        a["project"] = ui.ask("Nombre del proyecto", a["project"], required=True)
        a["system"] = ui.ask("¿Qué hace el sistema, en una línea? (ej. facturación para farmacias)", a["system"])

        ui.step(2, total, "¿Desde dónde partes?")
        routes = ROUTE_TEXT if "shift" in (a["route"], brief0.get("route")) else ROUTES
        a["route"] = _choose_route(ui, root, routes, a["route"])
        ui.out(ui.c(DIM, "   Etapas: " + route_plan.path_line(a["route"], *_known(brief0))
                    + f"   (detalle: encorelab rutas {a['route']})"))
        if a["route"] in ("nuevo", "mejora"):
            a["idea"] = ui.ask("Describe la idea en una o dos frases", a["idea"], required=True)
        if a["route"] == "mejora":
            a["scope"] = ui.ask("¿Qué parte del sistema toca? (módulos o carpetas, separados por coma)", a["scope"])
            ui.out(ui.c(DIM, "   La mejora se construye siempre en una copia aparte (_encore_next/); tu sistema no se toca."))

        ui.step(3, total, "La empresa (contexto para La Brújula)")
        a["company"] = ui.ask("Empresa u organización", a["company"])
        a["industry"] = ui.ask("Rubro", a["industry"])
        a["country"] = ui.ask("País", a["country"] or "Chile")
        a["objective"] = ui.ask("¿Qué quieres lograr en este ciclo? (puedes afinarlo después)", a["objective"])

        ui.step(4, total, "Modelo primario")
        opts = [(k, f"{v['label']:<24} " + (ui.c(GREEN, "✓ instalado") if det[k] else ui.c(DIM, "no encontrado"))) for k, v in MODELS.items()]
        a["primary"] = ui.choose("¿Qué modelo hace el trabajo principal?", opts, default=list(MODELS).index(a["primary"]) + 1)

        ui.step(5, total, "Modelo secundario (opcional)")
        ui.out(ui.c(DIM, "   Con dos modelos se complementan: uno revisa al otro, propone mejoras y lo ayuda a corregir."))
        sec = [("none", "Ninguno: un solo modelo (más barato)")] + [
            (k, f"{v['label']:<24} " + (ui.c(GREEN, "✓ instalado") if det[k] else ui.c(DIM, "no encontrado")))
            for k, v in MODELS.items() if k != a["primary"]]
        default_sec = next((i + 2 for i, (k, _) in enumerate(sec[1:]) if det.get(k)), 1)
        if offered("primary"):         # lo que ya se respondió es el valor por defecto
            default_sec = next((i for i, (k, _) in enumerate(sec, 1) if k == a["secondary"]), 1)
        a["secondary"] = ui.choose("¿Quieres un segundo modelo como fiscal?", sec, default=default_sec)

        ui.step(6, total, "Nivel de trabajo")
        if said_other:
            ui.out(ui.c(DIM, f"   {said_other}"))
        a["level"] = ui.choose("¿Qué tan profundo?", [(k, f"{k:<10} {v['help']}") for k, v in LEVELS.items()],
                               default=list(LEVELS).index(a["level"]) + 1 if a["level"] in LEVELS else 2)

        ui.step(7, total, "Cómo prefieres trabajar")
        if mode_locked:
            ui.out(ui.c(DIM, "   El ciclo ya empezó y sigue en piloto automático. Se cambia aparte, con"))
            ui.out(ui.c(DIM, "   encorelab mode paso --by human  o  encorelab mode etapa --by human"))
        else:
            for line in MODES_HELP:
                ui.out(ui.c(DIM, "   " + line))
            a["mode"] = ui.choose("¿Qué hacemos con las dudas que aparezcan en el camino?", list(MODES.items()),
                                  default=list(MODES).index(a["mode"]) + 1)
        a["hook"] = ui.yes("¿Bloquear en Claude Code cualquier escritura fuera de las carpetas de EncoreLab?", a["hook"])
        a["extended"] = ui.yes("¿Instalar también los 64 agentes extendidos (migración, docs, n8n, etc.)?", False)

        ui.out()
        ui.out(ui.c(AMBER, " ┌─ RESUMEN " + "─" * 64 + "┐"))
        for k, v in (("Proyecto", a["project"]), ("Camino", ROUTE_TEXT.get(a["route"], a["route"])),
                     ("Etapas", route_plan.path_line(a["route"], *_known(brief0))), ("Empresa", " · ".join(x for x in (a["company"], a["industry"], a["country"]) if x) or "sin datos"),
                     ("Primario", MODELS[a["primary"]]["label"]),
                     ("Secundario", MODELS[a["secondary"]]["label"] if a["secondary"] != "none" else "ninguno"),
                     ("Nivel", a["level"]), ("Modo", MODE_SHORT[a["mode"]])):
            ui.out(ui.c(AMBER, " │ ") + f"{k:<11} {str(v)[:60]:<61}" + ui.c(AMBER, "│"))
        ui.out(ui.c(AMBER, " └" + "─" * 74 + "┘"))
        if not ui.yes("¿Instalar con esta configuración?", True):
            ui.out("   Cancelado. No se escribió nada.")
            return 1
        ui.out()

    if a["secondary"] == "auto":       # el segundo modelo que esté instalado, si hay: dos modelos se revisan entre sí
        a["secondary"] = next((k for k in MODELS if k != a["primary"] and det.get(k)), "none")
    if a["primary"] not in MODELS or (a["secondary"] != "none" and a["secondary"] not in MODELS):
        print(f"modelo desconocido; usa {', '.join(MODELS)} o none", file=sys.stderr)
        return 2
    if a["secondary"] == a["primary"]:
        a["secondary"] = "none"
    if a["level"] not in LEVELS:
        print(f"nivel desconocido; usa {', '.join(LEVELS)}", file=sys.stderr)
        return 2

    engines = [MODELS[a["primary"]]["engine"]] + ([MODELS[a["secondary"]]["engine"]] if a["secondary"] != "none" else [])
    engines = [e for e in dict.fromkeys(engines) if e in ENGINES]
    if registered and not interactive and "models" not in asked:       # sin pedirlo, no se suma un asistente al proyecto
        engines = [e for e in engines if e in registered] or registered
    lvl = LEVELS[a["level"]]
    buckets = ("core", "extended", "vendored") if a["extended"] else ("core",)
    # un ciclo en curso sigue escribiendo donde ya escribía
    out_folder = (state0.get("output_folder") if kept else None) or getattr(args, "output", DEFAULT_OUTPUT) or DEFAULT_OUTPUT
    fwd_folder = (state0.get("forward_folder") if kept else None) or DEFAULT_FORWARD
    # el bloqueo: se pide, se descarta (--no-hook) o, si no hay Claude Code, ni se anota
    hook = None if "claude-code" not in engines else bool(a["hook"])

    # El nivel vale desde ahora aunque el ciclo esté en curso: los agentes lo leen del estado en cada fase.
    doc_level = lvl["doc_level"]
    langs = asked_languages(args)      # el idioma del chat y el de los documentos: solo lo que se pidió
    now = _brief_now(a)
    if interactive:                    # en la entrevista, un Enter acepta lo propuesto: pedir algo es cambiarlo
        asked |= {k for k in BRIEF_FIELDS if k != "sample" and now[k] != proposed[k]}
    if a["level"] != level0:           # la muestra viene con el nivel: cambia solo si él cambia
        asked.add("sample")
    pending = _brief_changes(brief0, saved, noted, now, asked) if closed else {}
    context = root / out_folder / "inputs" / "contexto.md"

    def do_state():
        if kept:                       # --force no reinicia el ciclo: la fase y los eventos quedan como estaban
            sm = StateMachine(root)
            was = (sm.state.get("doc_level"), sm.state.get("project"), work_mode(sm.state))
            changed = was != (doc_level, a["project"], a["mode"])
            if changed:
                sm.state.update(doc_level=doc_level, project=a["project"])
                sm.set_mode(a["mode"])
                sm.event("setup", doc_level=doc_level, mode=a["mode"])
            if apply_languages(sm, langs) or changed:      # los idiomas: solo los que se pidieron en un argumento
                sm.save()
            return
        if prepared:                   # un state.json ilegible no se borra: se aparta con fecha en el nombre
            keep_or_backup_state(root, lambda t: ui.out("\n" + ui.c(RED, f"   ! {t}")))
        sm = StateMachine(root)
        sm.state = StateMachine.fresh(project=a["project"], user=str(getattr(args, "user", "") or "").strip(),
                                      doc_level=lvl["doc_level"], engines=engines, output_folder=out_folder,
                                      chat_language=langs.get("chat_language", "es"),
                                      doc_language=langs.get("doc_language", "es"))
        sm.set_mode(a["mode"])
        sm.save()

    def do_agents():
        # --force sobre un proyecto preparado: primero todo lo que ya estaba queda en esta versión (lo mismo que hace
        # `encorelab update`) y después se instala lo que se eligió ahora
        # (si no se quiere el bloqueo, `update` lo anota y avisa cuando sus entradas siguen en settings.json)
        first = update(root, agents_root, claude_hook=False if hook is False else None) if prepared else {}
        res = install(root, agents_root, engines, buckets=buckets, project=a["project"], output_folder=out_folder,
                      forward_folder=fwd_folder, claude_hook=hook, refresh=prepared)
        if first.get("manifest") is not False:      # sin instalación anterior no hay nada que sumar
            for key in ("updated", "kept", "notes"):
                res[key] = list(dict.fromkeys((first.get(key) or []) + res[key]))
        return res

    def do_context():
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        setup = {
            "schema": "encorelab.setup/1", "version": __version__,
            "created_at": prev.get("created_at") or at, **({"updated_at": at} if prev else {}),
            "project": a["project"], "system": a["system"],
            "company": {"name": a["company"], "industry": a["industry"], "country": a["country"]},
            "objective_hint": a["objective"],
            "models": {"primary": a["primary"], "secondary": None if a["secondary"] == "none" else a["secondary"]},
            "reviewers": {"mode": "dual" if a["secondary"] != "none" else "single", "critic": a["primary"],
                          "cross": None if a["secondary"] == "none" else a["secondary"],
                          "optimizer": a["secondary"] if a["secondary"] != "none" else a["primary"], "sample": lvl["sample"]},
            "level": a["level"], "doc_level": doc_level,
            "autopilot": a["mode"] == "piloto", "mode": a["mode"],
            # ¿lo eligió la persona? Si no, La Brújula se lo pregunta al empezar
            "mode_chosen": bool(interactive or asked_mode or prev.get("mode_chosen", bool(prev))),
            "route": a["route"], "idea": a["idea"],
            "scope": [s.strip() for s in a["scope"].split(",") if s.strip()],
        }
        if pending:
            setup["pending_changes"] = pending
        (root / ENCORE_DIR / "setup.json").write_text(json.dumps(setup, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return write_context(context, setup, prev, _context_quoted(root / out_folder, phase0))

    writing.append(True)
    try:
        ui.progress("Conservando el ciclo en curso (.encorelab/)" if kept else "Creando .encorelab/", do_state)
        res = ui.progress(f"Instalando agentes ({', '.join(engines)})", do_agents)
        wrote = ui.progress("Guardando contexto del proyecto", do_context)
    except PermissionError as e:       # carpeta de solo lectura o de otro usuario: mensaje, no un volcado de Python
        ui.out()
        print(f"✗ no pude escribir en {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
        return 1
    hook_text = res["hook"]["text"] if res["hook"]["state"] == "pendiente" else None
    hook_pending = bool(hook_text) and hook is not False          # a quien no lo quiere no le falta
    for n in res.get("notes", []):
        if n != hook_text:         # eso va más abajo, y no en letra chica
            ui.out(ui.c(DIM, f"   • {n}"))

    ui.out()
    ui.out(ui.c(GREEN, "   ✓ Listo. ") + f"{res['agents']} agentes instalados."
           + (f" El ciclo sigue donde estaba (fase {state0.get('phase')})." if kept else ""))
    if res.get("kept"):
        ui.out(f"   {len(res['kept'])} carpeta(s) de agente no se tocaron porque las modificaste: {', '.join(res['kept'][:5])}"
               + (" y otras" if len(res["kept"]) > 5 else ""))
    if kept and level0 and level0 != a["level"]:
        ui.out(f"   Nivel: {level0} → {a['level']}. Vale desde ahora; lo que ya está escrito no se rehace.")
    elif said_other and not interactive:
        ui.out(f"   {ENCORE_DIR}/setup.json decía nivel {said_level}, pero el ciclo iba en {level0} y sigue en {level0}.")
        ui.out(f"   Para cambiarlo: encorelab init --force --level {said_level}")
    if mode0 and mode0 != a["mode"]:
        ui.out(f"   Modo: {MODE_SHORT[mode0]} → {MODE_SHORT[a['mode']]}.")
    elif mode_denied:
        ui.out(ui.c(RED, "   ! ") + f"El modo no cambió: sigue en {MODE_SHORT[a['mode']]}. Si lo pides tú: "
               f"encorelab mode {asked_mode} --by human")
    if hook is False and not interactive and not getattr(args, "no_hook", False) and res["hook"]["state"] == "no_aplica":
        ui.out("   El bloqueo de Claude Code sigue desactivado en este proyecto. Para activarlo: encorelab update --claude-hook")
    if pending:                        # el brief ya se adoptó: decirlo, y no dar a entender que el ciclo cambió
        if phase0 in ("init", "preflight"):
            title = "Estos cambios entran en el brief que se está preparando:"
            after = "Quedan guardados, y para La Brújula mandan sobre el brief del ciclo anterior."
        elif phase0 == "concluido":
            title = "El ciclo ya concluyó: estos cambios entran en el que abras con /encoreloop evolve."
            after = "Quedan guardados, y La Brújula los aplica ahí."
        else:
            title = f"El plan de este ciclo ya está cerrado (fase {phase0}): estos cambios no entran en él."
            after = "Quedan guardados, y La Brújula los aplica al abrir el ciclo siguiente con /encoreloop evolve."
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, title))
        for key, (was, new) in pending.items():
            ui.out(f"     {key}: {was or 'sin dato'} → {new or 'sin dato'}")
        ui.out(f"     {after}")
    if hook_pending:                   # se pidió el bloqueo y no quedó: que no pase por un detalle
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, res["hook"]["text"]))
        ui.out("     Mientras tanto, en Claude Code nada impide escribir fuera de las carpetas de EncoreLab.")
    ui.out()
    if damaged0:                                # el archivo de ruta está dañado: lo mismo que dice `encorelab resume`
        for line in damaged0:
            ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, line))
        ui.out()
    if assisted0:                               # hay una ruta a la medida abierta: decirlo antes del primer comando
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, f"Este proyecto lleva una ruta a la medida ({assisted0['label']})."))
        if blocking0:
            ui.out("     Tu asistente la retoma donde quedó, con el comando de abajo. Para verla: encorelab medida")
            ui.out("     Para dejarla y usar el ciclo completo: encorelab medida leave --by human")
        else:
            typed = "$encorelab medida" if engines[:1] == ["codex"] else "/encorelab medida"
            ui.out(f"     Para seguirla: {typed}. Si empiezas el ciclo, se archiva sola.")
        ui.out()
    if phase0 in ("init", "preflight") and not blocking0:   # la ruta completa, antes del primer comando: etapas y comandos
        for line in route_plan.plan_lines(a["route"], *_known(brief0), mode=a["mode"]):
            ui.out("   " + line)
        ui.out()
    start = "/encorelab" if blocking0 else route_plan.start_command(a["route"], a["mode"])
    # primero el asistente principal, con el comando para abrirlo; después, cómo se escribe en el otro
    how = {"claude-code": ("Claude Code", "claude", start), "codex": ("Codex", "codex", "$" + start.lstrip("/")),
           "gemini-cli": ("Gemini CLI", "gemini", start)}
    for i, eng in enumerate(e for e in engines if e in how):
        label, binary, typed = how[eng]
        if i == 0:
            ui.out(f"   Abre {label} aquí y escribe " + ui.c(AMBER, typed) + ":")
            ui.out(ui.c(DIM, "     $ ") + binary)
        else:
            ui.out(f"   En {label}: " + ui.c(AMBER, typed))
    if a["secondary"] != "none" and not det.get(a["secondary"]):
        ui.out(ui.c(RED, f"   ! {MODELS[a['secondary']]['label']} no está instalado: el segundo fiscal no podrá correr hasta que lo instales."))
    if blocking0:                               # manda la ruta: el modo del proyecto no se cambia ahora
        ui.out(ui.c(DIM, "   Mientras dure la ruta a la medida manda cómo se recorre la ruta, no el modo del proyecto."))
        ui.out(ui.c(DIM, "   Para cambiarlo: encorelab medida mode por-etapas | seguidas --by human"))
    elif a["mode"] == "piloto":
        if hook_pending and "claude-code" in engines:    # sin el bloqueo, en Claude Code la regla de no preguntar es solo una instrucción
            ui.out("   Piloto automático: los agentes tienen la instrucción de no preguntarte, pero sin el bloqueo Claude Code")
            ui.out("   no se lo impide. Lo que decidan queda en " + f"{out_folder}/memoria/decisiones-piloto.md")
        else:
            ui.out(ui.c(DIM, f"   Piloto automático: no te va a preguntar. Lo que decida queda en {out_folder}/memoria/decisiones-piloto.md"))
        ui.out(ui.c(DIM, "   para que lo respondas ahí mismo. Para volver a trabajar por etapas: encorelab mode paso --by human"))
    else:
        what = "te pregunta solo lo decisivo" if a["mode"] == "paso" else "no te pregunta"
        ui.out(ui.c(DIM, f"   Por etapas: cada etapa corre sola, {what} y se detiene al cerrar. Las dudas y decisiones quedan en"))
        ui.out(ui.c(DIM, f"   {out_folder}/memoria/decisiones-piloto.md: respóndelas ahí. Para cambiar: encorelab mode paso | etapa | piloto"))
    where = f"{out_folder}/inputs/contexto.md"
    if wrote in ("citado", "editado"):
        why = "los agentes ya lo citan por línea" if wrote == "citado" else "no coincide con lo que respondiste antes" if prev else "ya existía"
        ui.out(f"   {where}: {why} y no lo cambié. Si algo difiere, vale lo último que respondiste.")
    ui.out(ui.c(DIM, f"   Contexto guardado en {where}: agrega ahí capturas, dumps o documentos." if wrote == "guardado" else
                f"   En {where} puedes agregar capturas, dumps o documentos."))
    try:
        from . import global_setup
        if not global_setup.load():
            ui.out(ui.c(DIM, "   ¿Otros proyectos? Con `encorelab setup` (una sola vez) /encorelab queda disponible en todos"))
            ui.out(ui.c(DIM, "   y cada proyecto se prepara solo la primera vez que lo usas."))
    except Exception:
        pass
    ui.out()
    return 0
