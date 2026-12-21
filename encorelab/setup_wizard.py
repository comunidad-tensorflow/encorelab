"""Instalador de EncoreLab en modo texto, a la antigua: ``encorelab init``.

Pantalla de terminal con banner, pasos numerados y opciones con número. Solo biblioteca estándar.
Pregunta lo que el Acto 0 necesita para no partir de cero (proyecto, empresa, objetivo, modelos,
nivel y modo), instala los agentes en el proyecto y deja todo en ``.encorelab/setup.json`` y en
``_encore_sdd/inputs/contexto.md`` para que La Brújula lo lea.

Sin terminal interactiva (CI, tests) o con ``--yes`` usa los valores de los argumentos.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR, __version__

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
    ui.out("  " + ui.c(AMBER, "encorelab setup") + "       una vez por equipo: /encorelab disponible en todos tus proyectos")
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


def run_wizard(root: Path, args) -> int:
    from .agents.installer import install
    from .agents.registry import ENGINES
    from .state.machine import StateMachine

    interactive = sys.stdin.isatty() and not getattr(args, "yes", False)
    color = use_color()
    ui = UI(color)
    det = detect_models()
    total = 7

    a = {
        "project": args.project or root.name,
        "system": getattr(args, "system", "") or "",
        "company": getattr(args, "company", "") or "",
        "industry": getattr(args, "industry", "") or "",
        "country": getattr(args, "country", "") or "",
        "objective": getattr(args, "objective", "") or "",
        "primary": getattr(args, "primary", None) or next((k for k in MODELS if det[k]), "claude"),
        "secondary": getattr(args, "secondary", None) or "none",
        "level": getattr(args, "level", None) or "completo",
        "mode": "piloto" if getattr(args, "autopilot", False) else "paso",
        "hook": not getattr(args, "no_hook", False),
        "extended": bool(getattr(args, "extended", False)),
        "route": getattr(args, "route", None) or ("nuevo" if not _has_code(root) else "rebuild"),
        "idea": getattr(args, "idea", "") or "",
        "scope": "",
    }

    if (root / ENCORE_DIR / "state.json").exists() and not args.force:
        ui.out(f"{ENCORE_DIR}/ ya existe en {root}. Usa --force para reinstalar (no borra tu trabajo).")
        return 1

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
        a["mode"] = ui.choose("¿Cómo quieres avanzar?", [(k, v) for k, v in MODES.items()], default=1)
        a["hook"] = ui.yes("¿Bloquear en Claude Code cualquier escritura fuera de las carpetas de EncoreLab?", True)
        a["extended"] = ui.yes("¿Instalar también los 63 agentes extendidos (migración, docs, n8n, etc.)?", False)

        ui.out()
        ui.out(ui.c(AMBER, " ┌─ RESUMEN " + "─" * 64 + "┐"))
        for k, v in (("Proyecto", a["project"]), ("Camino", ROUTES.get(a["route"], a["route"])), ("Empresa", " · ".join(x for x in (a["company"], a["industry"], a["country"]) if x) or "—"),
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
        print(f"modelo desconocido; use {', '.join(MODELS)} o none", file=sys.stderr)
        return 2
    if a["secondary"] == a["primary"]:
        a["secondary"] = "none"
    if a["level"] not in LEVELS:
        print(f"nivel desconocido; use {', '.join(LEVELS)}", file=sys.stderr)
        return 2

    engines = [MODELS[a["primary"]]["engine"]] + ([MODELS[a["secondary"]]["engine"]] if a["secondary"] != "none" else [])
    engines = [e for e in dict.fromkeys(engines) if e in ENGINES]
    lvl = LEVELS[a["level"]]
    agents_root = Path(__file__).resolve().parent / "skills"
    buckets = ("core", "extended", "vendored") if a["extended"] else ("core",)

    def do_state():
        sm = StateMachine(root)
        sm.state = StateMachine.fresh(project=a["project"], doc_level=lvl["doc_level"], engines=engines,
                                      output_folder=getattr(args, "output", DEFAULT_OUTPUT) or DEFAULT_OUTPUT)
        sm.state["autopilot"] = a["mode"] == "piloto"
        sm.save()

    def do_agents():
        return install(root, agents_root, engines, buckets=buckets, project=a["project"],
                       claude_hook=a["hook"] and "claude-code" in engines)

    def do_context():
        setup = {
            "schema": "encorelab.setup/1", "version": __version__,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "project": a["project"], "system": a["system"],
            "company": {"name": a["company"], "industry": a["industry"], "country": a["country"]},
            "objective_hint": a["objective"],
            "models": {"primary": a["primary"], "secondary": None if a["secondary"] == "none" else a["secondary"]},
            "reviewers": {"mode": "dual" if a["secondary"] != "none" else "single", "critic": a["primary"],
                          "cross": None if a["secondary"] == "none" else a["secondary"],
                          "optimizer": a["secondary"] if a["secondary"] != "none" else a["primary"], "sample": lvl["sample"]},
            "level": a["level"], "doc_level": lvl["doc_level"], "autopilot": a["mode"] == "piloto",
            "route": a["route"], "idea": a["idea"],
            "scope": [s.strip() for s in a["scope"].split(",") if s.strip()],
        }
        (root / ENCORE_DIR / "setup.json").write_text(json.dumps(setup, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        inp = root / (getattr(args, "output", DEFAULT_OUTPUT) or DEFAULT_OUTPUT) / "inputs"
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

    ui.progress("Creando .encorelab/", do_state)
    res = ui.progress(f"Instalando agentes ({', '.join(engines)})", do_agents)
    ui.progress("Guardando contexto del proyecto", do_context)
    for n in res.get("notes", []):
        ui.out(ui.c(DIM, f"   • {n}"))

    ui.out()
    ui.out(ui.c(GREEN, "   ✓ Listo. ") + f"{res['agents']} agentes instalados.")
    ui.out()
    start = "/encoreauto" if a["mode"] == "piloto" else ("/encorenew" if a["route"] == "nuevo" else "/encorelab")
    if "claude-code" in engines:
        ui.out("   Abre Claude Code aquí y escribe " + ui.c(AMBER, start) + ":")
        ui.out(ui.c(DIM, "     $ ") + "claude")
    if "codex" in engines:
        ui.out("   En Codex: " + ui.c(AMBER, "$" + start.lstrip("/")))
    if a["secondary"] != "none" and not det.get(a["secondary"]):
        ui.out(ui.c(RED, f"   ! {MODELS[a['secondary']]['label']} no está instalado: el segundo fiscal no podrá correr hasta que lo instales."))
    if a["mode"] == "piloto":
        ui.out(ui.c(DIM, "   Piloto automático: no te va a preguntar. Lo que decida queda en _encore_sdd/memoria/decisiones-piloto.md"))
        ui.out(ui.c(DIM, "   para que lo revises (encorelab decide list). Para volver a paso a paso: encorelab mode paso."))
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
