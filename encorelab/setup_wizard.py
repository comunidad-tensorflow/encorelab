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


def _brief_changes(prev: dict, a: dict, lvl: dict) -> dict:
    """Qué cambió entre lo que se respondió antes y ahora de lo que fija el brief: ``{nombre: [antes, ahora]}``.

    Suma lo que quedó anotado en un ``init --force`` anterior: se compara con lo que valía cuando se cerró el brief, y
    lo que volvió a como estaba deja de contar.
    """
    rev = prev.get("reviewers") if isinstance(prev.get("reviewers"), dict) else {}
    models = prev.get("models") if isinstance(prev.get("models"), dict) else {}
    scope = prev.get("scope") if isinstance(prev.get("scope"), list) else []
    names = lambda first, second: " + ".join(x for x in (first, second) if x and x != "none") or "sin datos"
    now = {"route": a["route"], "idea": a["idea"], "scope": ", ".join(s.strip() for s in a["scope"].split(",") if s.strip()),
           "objective": a["objective"], "models": names(a["primary"], a["secondary"]), "sample": lvl["sample"]}
    before = {"route": prev.get("route"), "idea": prev.get("idea"), "scope": ", ".join(str(x) for x in scope),
              "objective": prev.get("objective_hint"), "models": names(models.get("primary"), models.get("secondary")),
              "sample": rev.get("sample")}
    noted = prev.get("pending_changes") if isinstance(prev.get("pending_changes"), dict) else {}
    out = {}
    for k, label in BRIEF_FIELDS.items():
        first = noted[label][0] if isinstance(noted.get(label), list) and noted[label] else before[k]
        if (first or "") != (now[k] or ""):
            out[label] = [first or "", now[k] or ""]
    return out


def run_wizard(root: Path, args) -> int:
    from .agents.installer import compare_versions, install, location_problem, manifest_status, newer_message, update
    from .agents.registry import ENGINES
    from .state.machine import StateMachine, cycle_running, in_assistant_session, work_mode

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
    # con --force sobre un proyecto preparado el ciclo se conserva y lo que ya se respondió es el valor por defecto
    kept = prepared and _state_readable(root)
    state0 = _read_json(root / ENCORE_DIR / "state.json") if kept else {}
    prev = _read_json(root / ENCORE_DIR / "setup.json") if prepared else {}
    company0 = prev.get("company") if isinstance(prev.get("company"), dict) else {}
    models0 = prev.get("models") if isinstance(prev.get("models"), dict) else {}
    scope0 = prev.get("scope") if isinstance(prev.get("scope"), list) else []

    a = {
        "project": args.project or state0.get("project") or prev.get("project") or root.name,
        "system": getattr(args, "system", "") or prev.get("system") or "",
        "company": getattr(args, "company", "") or company0.get("name") or "",
        "industry": getattr(args, "industry", "") or company0.get("industry") or "",
        "country": getattr(args, "country", "") or company0.get("country") or "",
        "objective": getattr(args, "objective", "") or prev.get("objective_hint") or "",
        "primary": getattr(args, "primary", None) or (models0.get("primary") if models0.get("primary") in MODELS else None)
                   or next((k for k in MODELS if det[k]), "claude"),
        "secondary": getattr(args, "secondary", None) or (models0.get("secondary") if models0.get("secondary") in MODELS else None)
                     or "none",
        "level": getattr(args, "level", None) or (prev.get("level") if prev.get("level") in LEVELS else None) or "completo",
        "mode": getattr(args, "mode", None) or ("piloto" if getattr(args, "autopilot", False) else "paso"),
        "hook": not getattr(args, "no_hook", False),
        "extended": bool(getattr(args, "extended", False)),
        "route": getattr(args, "route", None) or (prev.get("route") if prev.get("route") in ROUTES else None)
                 or ("nuevo" if not _has_code(root) else "rebuild"),
        "idea": getattr(args, "idea", "") or prev.get("idea") or "",
        "scope": ", ".join(str(x) for x in scope0),
    }
    asked_mode = getattr(args, "mode", None) or ("piloto" if getattr(args, "autopilot", False) else None)
    mode0 = work_mode(state0) if kept else None
    # salir del piloto con el ciclo en curso tiene su propio comando, que exige que lo pida la persona
    mode_locked = kept and mode0 == "piloto" and cycle_running(state0)
    # de un modo que no pregunta a uno que sí, sin una persona tecleando, tampoco
    if kept and (mode_locked or not asked_mode or (mode0 != "paso" and asked_mode == "paso" and not interactive)):
        a["mode"] = mode0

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
        keys = list(ROUTES)
        a["route"] = ui.choose("Elige el camino", [(k, f"{k:<11} {v}") for k, v in ROUTES.items()],
                               default=keys.index(a["route"]) + 1 if a["route"] in keys else 1)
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
        if prepared and models0:       # lo que ya se respondió es el valor por defecto
            default_sec = next((i for i, (k, _) in enumerate(sec, 1) if k == a["secondary"]), 1)
        a["secondary"] = ui.choose("¿Quieres un segundo modelo como fiscal?", sec, default=default_sec)

        ui.step(6, total, "Nivel de trabajo")
        a["level"] = ui.choose("¿Qué tan profundo?", [(k, f"{k:<10} {v['help']}") for k, v in LEVELS.items()],
                               default=list(LEVELS).index(a["level"]) + 1 if a["level"] in LEVELS else 2)

        ui.step(7, total, "Cómo prefieres trabajar")
        if mode_locked:
            ui.out(ui.c(DIM, "   El ciclo ya empezó y sigue en piloto automático. Se cambia con: encorelab mode paso --by human"))
        else:
            for line in MODES_HELP:
                ui.out(ui.c(DIM, "   " + line))
            a["mode"] = ui.choose("¿Qué hacemos con las dudas que aparezcan en el camino?", list(MODES.items()),
                                  default=list(MODES).index(a["mode"]) + 1)
        a["hook"] = ui.yes("¿Bloquear en Claude Code cualquier escritura fuera de las carpetas de EncoreLab?", True)
        a["extended"] = ui.yes("¿Instalar también los 63 agentes extendidos (migración, docs, n8n, etc.)?", False)

        ui.out()
        ui.out(ui.c(AMBER, " ┌─ RESUMEN " + "─" * 64 + "┐"))
        for k, v in (("Proyecto", a["project"]), ("Camino", ROUTES.get(a["route"], a["route"])), ("Empresa", " · ".join(x for x in (a["company"], a["industry"], a["country"]) if x) or "sin datos"),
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
    lvl = LEVELS[a["level"]]
    agents_root = Path(__file__).resolve().parent / "skills"
    buckets = ("core", "extended", "vendored") if a["extended"] else ("core",)
    # un ciclo en curso sigue escribiendo donde ya escribía
    out_folder = (state0.get("output_folder") if kept else None) or getattr(args, "output", DEFAULT_OUTPUT) or DEFAULT_OUTPUT
    fwd_folder = (state0.get("forward_folder") if kept else None) or DEFAULT_FORWARD
    # el bloqueo: se pide, se descarta (--no-hook) o, si no hay Claude Code, ni se anota
    hook = None if "claude-code" not in engines else bool(a["hook"])

    # El nivel vale desde ahora aunque el ciclo esté en curso: los agentes lo leen del estado en cada fase. Solo cambia
    # si se eligió uno distinto del que había; si no, se respeta lo que diga el estado.
    level0 = prev.get("level") if prev.get("level") in LEVELS else None
    new_level = kept and (a["level"] != level0 if level0 else bool(getattr(args, "level", None) or interactive))
    doc_level = lvl["doc_level"] if new_level or not kept else state0.get("doc_level") or lvl["doc_level"]
    closed = kept and cycle_running(state0) and state0.get("phase") != "preflight"      # el brief de este ciclo ya se adoptó
    pending = _brief_changes(prev, a, lvl) if closed else {}

    def do_state():
        if kept:                       # --force no reinicia el ciclo: la fase y los eventos quedan como estaban
            sm = StateMachine(root)
            if (sm.state.get("doc_level"), sm.state.get("project"), work_mode(sm.state)) != (doc_level, a["project"], a["mode"]):
                sm.state.update(doc_level=doc_level, project=a["project"])
                sm.set_mode(a["mode"])
                sm.event("setup", doc_level=doc_level, mode=a["mode"])
                sm.save()
            return
        if prepared:                   # un state.json ilegible no se borra: se aparta con fecha en el nombre
            keep_or_backup_state(root, lambda t: ui.out("\n" + ui.c(RED, f"   ! {t}")))
        sm = StateMachine(root)
        sm.state = StateMachine.fresh(project=a["project"], doc_level=lvl["doc_level"], engines=engines, output_folder=out_folder)
        sm.set_mode(a["mode"])
        sm.save()

    def do_agents():
        # --force sobre un proyecto preparado: primero todo lo que ya estaba queda en esta versión (lo mismo que hace
        # `encorelab update`) y después se instala lo que se eligió ahora
        first = update(root, agents_root) if prepared else {}
        res = install(root, agents_root, engines, buckets=buckets, project=a["project"], output_folder=out_folder,
                      forward_folder=fwd_folder, claude_hook=hook, refresh=prepared)
        if first.get("manifest") is not False:      # sin instalación anterior no hay nada que sumar
            for key in ("updated", "kept", "notes"):
                res[key] = list(dict.fromkeys((first.get(key) or []) + res[key]))
        return res

    def do_context():
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        setup = {
            "schema": "encorelab.setup/1", "version": __version__,
            "created_at": prev.get("created_at") or now, **({"updated_at": now} if prev else {}),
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
        inp = root / out_folder / "inputs"
        inp.mkdir(parents=True, exist_ok=True)
        ctx = inp / "contexto.md"
        if not ctx.exists():
            ctx.write_text(
                f"# Contexto inicial · {a['project']}\n\n"
                f"- **Camino:** {a['route']} · {ROUTES.get(a['route'], '')}\n"
                + (f"- **Idea:** {a['idea']}\n" if a['idea'] else "")
                + (f"- **Área que toca la mejora:** {a['scope']}\n" if a['scope'] else "")
                + f"- **Sistema:** {a['system'] or '(por completar)'}\n"
                f"- **Empresa:** {a['company'] or '(por completar)'} · {a['industry'] or 'rubro por completar'} · {a['country'] or ''}\n"
                f"- **Objetivo del ciclo (borrador):** {a['objective'] or '(lo afina La Brújula en el Acto 0)'}\n\n"
                "Agrega aquí lo que el código no cuenta: capturas de pantalla, dump de la base de datos, manuales,\n"
                "quién conoce las reglas del negocio. La Brújula lo lee antes de preguntar.\n", encoding="utf-8")

    try:
        ui.progress("Conservando el ciclo en curso (.encorelab/)" if kept else "Creando .encorelab/", do_state)
        res = ui.progress(f"Instalando agentes ({', '.join(engines)})", do_agents)
        ui.progress("Guardando contexto del proyecto", do_context)
    except PermissionError as e:       # carpeta de solo lectura o de otro usuario: mensaje, no un volcado de Python
        ui.out()
        print(f"✗ no pude escribir en {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
        return 1
    hook_pending = res["hook"]["state"] == "pendiente"
    for n in res.get("notes", []):
        if not (hook_pending and n == res["hook"]["text"]):         # eso va más abajo, y no en letra chica
            ui.out(ui.c(DIM, f"   • {n}"))

    ui.out()
    ui.out(ui.c(GREEN, "   ✓ Listo. ") + f"{res['agents']} agentes instalados."
           + (f" El ciclo sigue donde estaba (fase {state0.get('phase')})." if kept else ""))
    if res.get("kept"):
        ui.out(f"   {len(res['kept'])} carpeta(s) de agente no se tocaron porque las modificaste: {', '.join(res['kept'][:5])}"
               + (" y otras" if len(res["kept"]) > 5 else ""))
    if new_level and level0:
        ui.out(f"   Nivel: {level0} → {a['level']}. Vale desde ahora; lo que ya está escrito no se rehace.")
    if kept and mode0 != a["mode"]:
        ui.out(f"   Modo: {MODE_SHORT[mode0]} → {MODE_SHORT[a['mode']]}.")
    elif kept and asked_mode and asked_mode != a["mode"]:
        ui.out(ui.c(RED, "   ! ") + f"El modo no cambió: sigue en {MODE_SHORT[a['mode']]}. Si lo pides tú: "
               f"encorelab mode {asked_mode} --by human")
    if pending:                        # el brief ya se adoptó: decirlo, y no dar a entender que el ciclo cambió
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, f"El plan de este ciclo ya está cerrado (fase {state0.get('phase')}): "
                                               "estos cambios no entran en él."))
        for key, (was, now) in pending.items():
            ui.out(f"     {key}: {was or 'sin dato'} → {now or 'sin dato'}")
        ui.out("     Quedan guardados, y La Brújula los aplica al abrir el ciclo siguiente con /encoreloop evolve.")
    if hook_pending:                   # se pidió el bloqueo y no quedó: que no pase por un detalle
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, res["hook"]["text"]))
        ui.out("     Mientras tanto, en Claude Code nada impide escribir fuera de las carpetas de EncoreLab.")
    ui.out()
    start = "/encoreauto" if a["mode"] == "piloto" else ("/encorenew" if a["route"] == "nuevo" else "/encorelab")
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
    if a["mode"] == "piloto":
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
    ui.out(ui.c(DIM, "   Contexto guardado en _encore_sdd/inputs/contexto.md: agrega ahí capturas, dumps o documentos."))
    try:
        from . import global_setup
        if not global_setup.load():
            ui.out(ui.c(DIM, "   ¿Otros proyectos? Con `encorelab setup` (una sola vez) /encorelab queda disponible en todos"))
            ui.out(ui.c(DIM, "   y cada proyecto se prepara solo la primera vez que lo usas."))
    except Exception:
        pass
    ui.out()
    return 0
