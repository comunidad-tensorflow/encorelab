"""Instalador de EncoreLab en modo texto, a la antigua: ``encorelab init``.

Pantalla de terminal con banner, pasos numerados y opciones con número. Solo biblioteca estándar.
Pregunta lo que el Acto 0 necesita para no partir de cero (proyecto, empresa, objetivo, modelos,
nivel y modo), instala los agentes en el proyecto y deja todo en ``.encorelab/setup.json`` y en
``_encore_sdd/inputs/contexto.md`` para que La Brújula lo lea.

Sin terminal interactiva (CI, tests) o con ``--yes`` usa los valores de los argumentos.

Sobre un proyecto ya preparado no hace nada y apunta a ``encorelab update``. Con ``--force`` vuelve a instalar los
agentes y el contexto, pero el ciclo (fase, eventos, modo) sigue donde estaba: ``--force`` nunca lo reinicia.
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
    "paso": "paso a paso: un comando por acto y tú revisas entre actos",
    "piloto": "piloto automático: /encoreauto corre todo el ciclo, decide sin preguntarte y deja cada decisión escrita",
}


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
    ui.out("  " + ui.c(AMBER, "encorelab state show") + "  ver en qué acto va el ciclo")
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


def run_wizard(root: Path, args) -> int:
    from .agents.installer import compare_versions, install, location_problem, manifest_status, newer_message, update
    from .agents.registry import ENGINES
    from .state.machine import StateMachine, in_assistant_session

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
        "mode": "piloto" if getattr(args, "autopilot", False) else "paso",
        "hook": not getattr(args, "no_hook", False),
        "extended": bool(getattr(args, "extended", False)),
        "route": getattr(args, "route", None) or (prev.get("route") if prev.get("route") in ROUTES else None)
                 or ("nuevo" if not _has_code(root) else "rebuild"),
        "idea": getattr(args, "idea", "") or prev.get("idea") or "",
        "scope": ", ".join(str(x) for x in scope0),
    }
    if kept:                           # el modo de un ciclo en curso lo cambia la persona con `encorelab mode`
        a["mode"] = "piloto" if state0.get("autopilot") is True else "paso"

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
        a["secondary"] = ui.choose("¿Quieres un segundo modelo como fiscal?", sec, default=default_sec)

        ui.step(6, total, "Nivel de trabajo")
        a["level"] = ui.choose("¿Qué tan profundo?", [(k, f"{k:<10} {v['help']}") for k, v in LEVELS.items()], default=2)

        ui.step(7, total, "Modo")
        if kept:
            ui.out(ui.c(DIM, f"   El ciclo ya empezó y sigue en modo {'piloto automático' if a['mode'] == 'piloto' else 'paso a paso'}. "
                             "Se cambia con: encorelab mode piloto, o encorelab mode paso --by human"))
        else:
            a["mode"] = ui.choose("¿Cómo quieres avanzar?", [(k, v) for k, v in MODES.items()], default=1)
        a["hook"] = ui.yes("¿Bloquear en Claude Code cualquier escritura fuera de las carpetas de EncoreLab?", True)
        a["extended"] = ui.yes("¿Instalar también los 63 agentes extendidos (migración, docs, n8n, etc.)?", False)

        ui.out()
        ui.out(ui.c(AMBER, " ┌─ RESUMEN " + "─" * 64 + "┐"))
        for k, v in (("Proyecto", a["project"]), ("Camino", ROUTES.get(a["route"], a["route"])), ("Empresa", " · ".join(x for x in (a["company"], a["industry"], a["country"]) if x) or "sin datos"),
                     ("Primario", MODELS[a["primary"]]["label"]),
                     ("Secundario", MODELS[a["secondary"]]["label"] if a["secondary"] != "none" else "ninguno"),
                     ("Nivel", a["level"]), ("Modo", "piloto automático" if a["mode"] == "piloto" else "paso a paso")):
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

    def do_state():
        if kept:                       # --force no reinicia el ciclo: fase, eventos y modo quedan como estaban
            return
        if prepared:                   # un state.json ilegible no se borra: se aparta con fecha en el nombre
            keep_or_backup_state(root, lambda t: ui.out("\n" + ui.c(RED, f"   ! {t}")))
        sm = StateMachine(root)
        sm.state = StateMachine.fresh(project=a["project"], doc_level=lvl["doc_level"], engines=engines, output_folder=out_folder)
        sm.state["autopilot"] = a["mode"] == "piloto"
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
            "level": a["level"], "doc_level": (state0.get("doc_level") if kept else None) or lvl["doc_level"],
            "autopilot": a["mode"] == "piloto",
            "route": a["route"], "idea": a["idea"],
            "scope": [s.strip() for s in a["scope"].split(",") if s.strip()],
        }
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
    pending = res["hook"]["state"] == "pendiente"
    for n in res.get("notes", []):
        if not (pending and n == res["hook"]["text"]):         # eso va más abajo, y no en letra chica
            ui.out(ui.c(DIM, f"   • {n}"))

    ui.out()
    ui.out(ui.c(GREEN, "   ✓ Listo. ") + f"{res['agents']} agentes instalados."
           + (f" El ciclo sigue donde estaba (fase {state0.get('phase')})." if kept else ""))
    if res.get("kept"):
        ui.out(f"   {len(res['kept'])} carpeta(s) de agente no se tocaron porque las modificaste: {', '.join(res['kept'][:5])}"
               + (" y otras" if len(res["kept"]) > 5 else ""))
    if pending:                        # se pidió el bloqueo y no quedó: que no pase por un detalle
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
        if pending and "claude-code" in engines:    # sin el bloqueo, en Claude Code la regla de no preguntar es solo una instrucción
            ui.out("   Piloto automático: los agentes tienen la instrucción de no preguntarte, pero sin el bloqueo Claude Code")
            ui.out("   no se lo impide. Lo que decidan queda en _encore_sdd/memoria/decisiones-piloto.md")
        else:
            ui.out(ui.c(DIM, "   Piloto automático: no te va a preguntar. Lo que decida queda en _encore_sdd/memoria/decisiones-piloto.md"))
        ui.out(ui.c(DIM, "   para que lo revises (encorelab decide list). Para volver a paso a paso: encorelab mode paso --by human"))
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
