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
from .idioma import (BASE, carpeta_agentes, constantes, count, decidir, en_cada_idioma, en_idioma, en_todos,
                     guardar_computador, lectura, lectura_todos, nombre, opciones, publicado, sugerido, texto)

_K = constantes(globals(), "setup_wizard")

AGENTS_ROOT = carpeta_agentes(BASE)      # el catálogo de agentes en español que trae el paquete: locales/es/skills
_PACKAGE_AGENTS = AGENTS_ROOT            # para saber si alguien puso otro catálogo en `AGENTS_ROOT` (una prueba)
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
LEVELS = _K("LEVELS", lambda: {
    "ligero": {"doc_level": "esencial", "sample": 10, "help": texto("setup_wizard.levels.ligero.help")},
    "completo": {"doc_level": "completo", "sample": 20, "help": texto("setup_wizard.levels.completo.help")},
    "detallado": {"doc_level": "detallado", "sample": 40, "help": texto("setup_wizard.levels.detallado.help")},
})
LEVEL_NAME = _K("LEVEL_NAME", lambda: {
    "ligero": texto("setup_wizard.level_name.ligero"),
    "completo": texto("setup_wizard.level_name.completo"),
    "detallado": texto("setup_wizard.level_name.detallado"),
})


def level_name(level):
    """Cómo se muestra un nivel. Lo que se guarda y lo que se escribe en ``--level`` es la clave, igual en todo idioma."""
    return LEVEL_NAME.get(level, level) if isinstance(level, str) else level


def _routes() -> dict:
    """Los cinco caminos del menú con su frase, en el idioma activo."""
    return {
        "nuevo": texto("setup_wizard.routes.nuevo"),
        "mejora": texto("setup_wizard.routes.mejora"),
        "forge": texto("setup_wizard.routes.forge"),
        "evoluciona": texto("setup_wizard.routes.evoluciona"),
        "rebuild": texto("setup_wizard.routes.rebuild"),
    }


def _route_text() -> dict:
    """Los mismos, más `shift`."""
    return {**_routes(), "shift": texto("setup_wizard.route_text.shift")}


ROUTES = _K("ROUTES", _routes)
# `shift` no es una de las cinco opciones: entra con `--route shift`, por el brief o por la recomendación («No sé»,
# cuando la persona dice que la versión nueva debe hacer exactamente lo mismo). Se ofrece en la lista a quien ya va por ahí.
ROUTE_TEXT = _K("ROUTE_TEXT", _route_text)
ASK_ME = "recomienda"                  # la opción «No sé»: tres preguntas cerradas y el kernel propone la ruta
# Va bajo la opción «No sé», en letra tenue: la ruta a la medida no se elige en este menú, se arma en el asistente.
ASSISTED_NOTE = _K("ASSISTED_NOTE")
MODES = _K("MODES", lambda: {
    "paso": texto("setup_wizard.modes.paso"),
    "etapa": texto("setup_wizard.modes.etapa"),
    "piloto": texto("setup_wizard.modes.piloto"),
})
MODES_HELP = _K("MODES_HELP", lambda: ((
    texto("setup_wizard.modes_help.0"),
    texto("setup_wizard.modes_help.1"),
)))
MODE_SHORT = _K("MODE_SHORT", lambda: {"paso": texto("setup_wizard.mode_short.paso"),
    "etapa": texto("setup_wizard.mode_short.etapa"), "piloto": texto("setup_wizard.mode_short.piloto")})
# Lo que fija el brief: si ya se cerró, un cambio en `init --force` no entra en el ciclo en curso.
BRIEF_FIELDS = _K("BRIEF_FIELDS", lambda: {"route": texto("setup_wizard.brief_fields.route"),
    "idea": texto("setup_wizard.brief_fields.idea"), "scope": texto("setup_wizard.brief_fields.scope"),
    "objective": texto("setup_wizard.brief_fields.objective"),
                "models": texto("setup_wizard.brief_fields.models"), "sample": texto("setup_wizard.brief_fields.sample")})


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
            self.out(self.c(RED, texto("setup_wizard.ui.ask.este_dato_es_obligatorio")))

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
            if _option(v, len(options)):
                return options[_option(v, len(options)) - 1][0]
            self.out(self.c(RED, texto("setup_wizard.ui.choose.elige_un_numero_entre_1", n_options=len(options))))

    def yes(self, label: str, default: bool = True) -> bool:
        """Una pregunta de sí o no. Entiende el sí y el no de cualquier idioma (``decisions.yes_no``).

        Enter, o que nadie pueda responder, es lo marcado. Lo que no se entiende se pregunta de nuevo; a la tercera
        queda lo marcado, como en ``ask_language``.
        """
        from .decisions import yes_no
        d = texto("setup_wizard.ui.yes.s_n") if default else texto("setup_wizard.ui.yes.s_n_2")
        for left in (2, 1, 0):
            try:
                v = input(f"   {label} {self.c(DIM, f'[{d}]')} {self.c(AMBER, '›')} ").strip()
            except EOFError:
                v = ""
            said = yes_no(v, lectura_todos("setup_wizard.si"), lectura_todos("setup_wizard.no")) if v else default
            if said is not None:
                return said
            self.out(self.c(RED, texto("setup_wizard.ui.yes.no_te_entendi") if left else
                            texto("setup_wizard.ui.yes.sigo_con_lo_marcado")))
        return default

    def progress(self, label: str, fn):
        bar = 30
        if self.color:
            for i in range(bar + 1):
                sys.stdout.write(f"\r   {label:<42} [{'▓' * i}{'░' * (bar - i)}]"); sys.stdout.flush(); time.sleep(0.008)
        res = fn()
        self.out(("\r   " if self.color else "   ") + f"{label:<42} " + self.c(GREEN, "[ OK ]") + " " * 26)
        return res


def _option(typed: str, total: int) -> int | None:
    """El número de una opción, de 1 a ``total``; None si lo escrito no es uno. Uno larguísimo no se convierte: con más
    de 4.300 cifras, ``int`` termina en un error."""
    digits = typed.lstrip("0")
    return int(digits) if digits.isdecimal() and len(digits) <= 3 and 1 <= int(digits) <= total else None


def ask_language(ui: "UI | None" = None) -> str:
    """La primera pregunta de una instalación: en qué idioma. Devuelve el código elegido.

    Sale en todos los idiomas que se ofrecen a la vez, porque todavía no se sabe cuál lee la persona::

        Language / Idioma / Idioma:
          [1] English   [2] Español   [3] Português
          > [2]

    La opción marcada es la que va entre corchetes después de «>»: la del sistema operativo si se ofrece y, si no,
    Español. Enter la acepta. Vale el número, el código o el nombre del idioma. Con otra cosa se pregunta de nuevo,
    hasta tres veces; después, o si nadie puede responder (la entrada está cerrada), queda la marcada. Es la misma
    pregunta de `install.sh` e `install.ps1`. Si corresponde preguntar lo decide quien llama
    (``cli._may_ask_language``).
    """
    ui = ui or UI(use_color())
    codes = list(opciones())
    default = sugerido()
    words = " / ".join(en_idioma(code, lambda: texto("setup_wizard.ask_language.idioma")) for code in codes)
    shown = "   ".join(f"[{i}] {nombre(code)}" for i, code in enumerate(codes, 1))
    for _ in range(3):
        ui.out(f"{words}:")
        ui.out(f"  {shown}")
        try:
            v = input(f"  > [{codes.index(default) + 1}] ").strip()
        except EOFError:
            ui.out()                       # con Ctrl-D nadie bajó de línea: lo que sigue no queda pegado a la pregunta
            break
        if not v:
            break
        if _option(v, len(codes)):
            return codes[_option(v, len(codes)) - 1]
        if publicado(v):
            return publicado(v)
    return default


def project_language(root: Path, args) -> tuple[str, str]:
    """El idioma con que ``init`` prepara este proyecto y de dónde salió (``idioma.decidir``, orden del proyecto).

    ``cli.main`` ya lo decidió, y preguntó si correspondía: viene en ``args.language``. Quien llame sin pasar por
    ahí lo recibe decidido aquí, sin pregunta.
    """
    decided = getattr(args, "language", None)
    return tuple(decided) if decided else decidir("proyecto", root, getattr(args, "lang", None))


def language_kept(args, lang: str, origin: str) -> str | None:
    """``init --lang`` sobre un proyecto que ya está en otro idioma no lo cambia. La frase que lo dice, o None."""
    asked = publicado(getattr(args, "lang", None))
    if origin != "proyecto" or not asked or asked == lang:
        return None
    return texto("setup_wizard.language_kept.este_proyecto_ya_esta_en", actual=nombre(lang), pedido=asked)


def catalogue(lang: str) -> Path:
    """La carpeta de agentes de ese idioma. Si alguien cambió ``AGENTS_ROOT`` (una prueba), vale la que puso."""
    return carpeta_agentes(lang) if AGENTS_ROOT is _PACKAGE_AGENTS else AGENTS_ROOT


def detect_models() -> dict[str, bool]:
    return {k: shutil.which(v["bin"]) is not None for k, v in MODELS.items()}


def banner(ui: UI) -> None:
    ui.out(ui.c(AMBER, BANNER))
    ui.out(ui.c(DIM, f"  v{__version__}") + "   " + ui.c(BOLD,
        texto("setup_wizard.banner.re_desarrollar_software")) + ui.c(AMBER,
        texto("setup_wizard.banner.otra_vez_y_mejor")) + ui.c(BOLD, texto("setup_wizard.banner.con_gobierno")))
    ui.out(ui.c(DIM, texto("setup_wizard.banner.el_agente_declara_el_kernel")))


def menu(ui: UI) -> None:
    banner(ui)
    ui.out()
    ui.out("  " + ui.c(AMBER, "encorelab setup") + texto("setup_wizard.menu.una_vez_por_computador_encorelab"))
    ui.out("  " + ui.c(AMBER, "encorelab init") + texto("setup_wizard.menu.preparar_este_proyecto_con_el"))
    ui.out("  " + ui.c(AMBER, "encorelab doctor") + texto("setup_wizard.menu.revisar_la_instalacion_sistema_python"))
    ui.out("  " + ui.c(AMBER, "encorelab resume") + texto("setup_wizard.menu.ver_en_que_va_el"))
    ui.out("  " + ui.c(AMBER, "encorelab upgrade") + texto("setup_wizard.menu.buscar_e_instalar_una_version"))
    ui.out("  " + ui.c(AMBER, "encorelab usage") + texto("setup_wizard.menu.costo_tiempo_y_tokens_por"))
    ui.out("  " + ui.c(AMBER, "encorelab --help") + texto("setup_wizard.menu.todos_los_comandos"))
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
    say(texto("setup_wizard.keep_or_backup_state.state_json_no_se_podia", encore_dir=ENCORE_DIR, name=backup.name))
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

    Solo los que traen valor. Sin pedirlo, en un proyecto nuevo parten iguales al idioma del proyecto y uno ya
    preparado sigue con el que tenía, también si se cambió con ``encorelab state set``.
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


def _field_labels() -> dict:
    """El rótulo de cada campo del brief en todos los idiomas. Solo para leer lo que guardó una versión anterior."""
    return {"route": en_todos("setup_wizard.brief_fields.route"), "idea": en_todos("setup_wizard.brief_fields.idea"),
            "scope": en_todos("setup_wizard.brief_fields.scope"),
            "objective": en_todos("setup_wizard.brief_fields.objective"),
            "models": en_todos("setup_wizard.brief_fields.models"), "sample": en_todos("setup_wizard.brief_fields.sample")}


def noted_changes(setup: dict) -> dict:
    """Lo que un ``init --force`` anterior dejó para el brief siguiente: ``{campo: [antes, ahora]}``.

    En ``setup.json`` cada cambio va con la clave de su campo (``route``, ``objective``…), que no depende del idioma.
    Hasta la 1.7.0 iba con el rótulo en español («camino», «objetivo»…): eso se sigue leyendo, y queda con la clave."""
    noted = _dict(setup.get("pending_changes"))
    out = {}
    for key, labels in _field_labels().items():
        value = next((noted[name] for name in (key, *labels) if name in noted), None)
        if isinstance(value, list) and len(value) == 2:
            out[key] = value
    return out


def _brief_now(a: dict) -> dict:
    """Las respuestas de ahora, en la forma en que se comparan."""
    return {"route": a["route"], "idea": _line(a["idea"]), "scope": _scope_text(a["scope"].split(",")),
            "objective": _line(a["objective"]), "models": _models_text(a["primary"], a["secondary"]),
            "sample": LEVELS[a["level"]]["sample"] if a["level"] in LEVELS else None}


def _brief_changes(brief: dict, setup: dict, noted: dict, now: dict, asked: set) -> dict:
    """Qué cambia de lo que fija el brief: ``{campo: [antes, ahora]}``. ``asked``: lo que se pidió esta vez.

    Lo que nadie pidió no es un cambio aunque ``setup.json`` diga otra cosa. Lo que volvió a como estaba deja de contar.
    """
    out = {}
    for k in BRIEF_FIELDS:
        if k in asked or k in noted:
            was = brief.get(k) or (noted[k][0] if k in noted else setup.get(k)) or ""
            if was != (now[k] or ""):
                out[k] = [was, now[k] or ""]
    return out


def _context_head(setup: dict, scope_sep: str = ", ", routes: dict | None = None) -> str:
    """La parte de ``inputs/contexto.md`` que escribe EncoreLab. Sale solo de ``setup.json``: así se reconoce después."""
    routes = ROUTE_TEXT if routes is None else routes
    company = _dict(setup.get("company"))
    scope = setup.get("scope") if isinstance(setup.get("scope"), list) else []
    scope = scope_sep.join(str(x) for x in scope)
    return (texto("setup_wizard.context_head.contexto_inicial_camino",
          project=setup.get('project'), route=setup.get('route'),
          routes=routes.get(_one_of(setup.get('route'), routes), ''))
            + (texto("setup_wizard.context_head.idea", idea=setup['idea']) if setup.get("idea") else "")
            + (texto("setup_wizard.context_head.area_que_toca_la_mejora", scope=scope) if scope else "")
            + texto("setup_wizard.context_head.sistema_empresa_objetivo_del_ciclo",
                  dato=setup.get('system') or texto("setup_wizard.context_head.por_completar"),
                  dato2=company.get('name') or texto("setup_wizard.context_head.por_completar"),
                  dato3=company.get('industry') or texto("setup_wizard.context_head.rubro_por_completar"),
                  dato4=company.get('country') or '',
                  dato5=setup.get('objective_hint') or texto("setup_wizard.context_head.lo_afina_la_brujula_en")))


CONTEXT_TAIL = _K("CONTEXT_TAIL")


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
    # la 1.5.0 dejaba el área como se tecleó y `shift` sin explicación. La cabecera pudo escribirse en otro idioma:
    # se reconoce en cualquiera de los que existen
    known = [old for sep in (", ", ",") for routes in (_route_text, _routes)
             for old in en_cada_idioma(lambda: _context_head(prev, sep, routes()))] if prev else []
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


def translate_context(root: Path, output: Path, phase: str) -> str | None:
    """``encorelab lang``: vuelve a escribir ``inputs/contexto.md`` en el idioma activo, solo si la persona no lo editó.

    No lo editó si el archivo entero es el que escribe EncoreLab, en cualquier idioma, con o sin el bloque de la ruta a
    la medida al final (ese bloque no se toca). Devuelve ``guardado``, ``igual``, ``citado`` (ver ``_context_quoted``),
    ``editado``, o None si el proyecto no tiene ese archivo o no se sabe con qué se escribió.
    """
    from .assisted import CONTEXT_BEGIN, CONTEXT_END
    path = output / "inputs" / "contexto.md"
    setup = _read_json(root / ENCORE_DIR / "setup.json")
    if not path.is_file() or not setup:
        return None
    data = path.read_bytes()
    whole = lambda sep=", ", routes=None: _context_head(setup, sep, routes) + texto("setup_wizard.context_tail")  # noqa: E731
    known = [old for sep in (", ", ",") for routes in (_route_text, _routes) for old in en_cada_idioma(lambda: whole(sep, routes()))]
    for eol in (b"\n", b"\r\n"):
        new = whole().encode("utf-8").replace(b"\n", eol)
        for old in [new, *(x.encode("utf-8").replace(b"\n", eol) for x in known)]:
            rest = data[len(old):].strip()
            if data.startswith(old) and (not rest or (rest.startswith(CONTEXT_BEGIN.encode()) and rest.endswith(CONTEXT_END.encode()))):
                if old == new:
                    return "igual"
                if _context_quoted(output, phase):
                    return "citado"
                path.write_bytes(new + data[len(old):])
                return "guardado"
    return "editado"


def summary_box(ui: "UI", rows) -> list[str]:
    """El recuadro del resumen, antes de instalar: ``rows`` son pares (rótulo, valor).

    Mide 77 caracteres de ancho, como siempre. La columna de los rótulos es de 11, o más ancha si un rótulo de este
    idioma no cabe: lo que gana ella lo pierde la de los valores, y el borde derecho no se mueve."""
    rows = [(str(k), str(v)) for k, v in rows]
    title = texto("setup_wizard.run_wizard.resumen")
    wide = route_plan.fit(11, [k for k, _ in rows], 1)
    room = 72 - wide
    out = [ui.c(AMBER, title + "─" * max(1, 76 - len(title)) + "┐")]
    for k, v in rows:
        out.append(ui.c(AMBER, " │ ") + f"{k:<{wide}} {v[:room - 1]:<{room}}" + ui.c(AMBER, "│"))
    out.append(ui.c(AMBER, " └" + "─" * 74 + "┘"))
    return out


def run_wizard(root: Path, args) -> int:
    writing: list[bool] = []                   # deja de estar vacía cuando se empieza a escribir en la carpeta
    try:
        return _run_wizard(root, args, writing)
    except KeyboardInterrupt:                  # Ctrl-C: una línea que diga cómo quedó, no un volcado de Python
        print(texto("setup_wizard.run_wizard.quedo_a_medias_para_completarlo") if writing else
              texto("setup_wizard.run_wizard.cancelado_no_se_escribio_nada"), file=sys.stderr)
        return 130


def _known(brief: dict) -> tuple:
    """Lo que el brief ya dice de la interfaz y de la base de datos (``None``: todavía no se sabe)."""
    return tuple(brief.get(k) if isinstance(brief.get(k), bool) else None for k in ("ui", "database"))


def _choose_route(ui: "UI", root: Path, routes: dict, current: str) -> str:
    """El paso 2 de la entrevista: elegir la ruta, o pedir una recomendación con tres preguntas cerradas."""
    while True:
        keys = list(routes)
        options = [(k, f"{k:<11} {v}") for k, v in routes.items()] + [
            (ASK_ME, texto("setup_wizard.choose_route.no_se_recomiendame_una_ruta") + ui.c(DIM, "      " + ASSISTED_NOTE))]
        picked = ui.choose(texto("setup_wizard.choose_route.elige_el_camino"), options,
            default=keys.index(current) + 1 if current in keys else 1)
        if picked != ASK_ME:
            return picked
        ui.out()
        has_system = ui.yes(texto("setup_wizard.choose_route.ya_existe_un_sistema_con"), _has_code(root))
        want, same = None, False
        if has_system:
            want = ui.choose(texto("setup_wizard.choose_route.que_quieres_tener_al_final"), list(route_plan.WANTS),
                default=4)
            if want == "otro":
                same = ui.yes(texto("setup_wizard.choose_route.la_version_nueva_tiene_que"), False)
        route, why = route_plan.recommend(has_system, want, same)
        ui.out()
        ui.out(texto("setup_wizard.choose_route.te_recomiendo") + ui.c(AMBER,
            route) + f": {route_plan.SCENARIOS[route]['title']}.")
        ui.out(ui.c(DIM, texto("setup_wizard.choose_route.por_que", why=why)))
        ui.out(ui.c(DIM, texto("setup_wizard.choose_route.modo_que_conviene", mode=route_plan.SCENARIOS[route]['mode'])))
        if ui.yes(texto("setup_wizard.choose_route.vamos_por_esta_ruta"), True):
            return route
        routes, current = ({**routes, route: ROUTE_TEXT[route]} if route not in routes else routes), route
        ui.out()


def _run_wizard(root: Path, args, writing: list) -> int:
    from .agents.installer import (MANIFEST, catalogue_problem, compare_versions, install, location_problem,
                                   manifest_status, newer_message, update)
    from .agents.registry import ENGINES
    from .state.machine import StateMachine, cycle_running, in_assistant_session, person_at_terminal, work_mode

    # dentro de una sesión de asistente quien corre el comando es el agente, aunque haya una terminal: no se le pregunta
    # `sys.stdin` es None si quien lanzó el comando cerró la entrada (`<&-`)
    interactive = bool(sys.stdin and sys.stdin.isatty()) and not getattr(args, "yes", False) and not in_assistant_session()
    color = use_color()
    ui = UI(color)
    det = detect_models()
    total = 7

    problem = location_problem(root, nested=getattr(args, "nested", False))
    if problem:                        # carpeta de usuario, raíz del disco o subcarpeta de un proyecto ya preparado
        print(f"✗ {problem}", file=sys.stderr)
        return 2
    prepared = (root / ENCORE_DIR / "state.json").exists()
    # el idioma: el del proyecto si ya está preparado; si no, el que se decidió (y se preguntó, si correspondía)
    lang, lang_from = project_language(root, args)
    lang_kept = language_kept(args, lang, lang_from)       # se pidió otro con --lang: no cambia, y se dice
    if prepared and not args.force:
        ui.out(texto("setup_wizard.run_wizard.este_proyecto_ya_esta_preparado", encore_dir=ENCORE_DIR, root=root))
        ui.out(texto("setup_wizard.run_wizard.para_volver_a_instalar_los"))
        if lang_kept:
            ui.out(lang_kept)
        return 1
    if prepared:
        before = manifest_status(root).get("version")
        if compare_versions(before, __version__) == 1:         # un proyecto más nuevo no se reinstala con un kernel viejo
            print(f"✗ {newer_message(before)}", file=sys.stderr)
            return 1
    agents_root = catalogue(lang)      # los agentes se copian de la carpeta del idioma del proyecto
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
    # dañado es un dato de `resume_info`, no la palabra con que se muestra
    damaged0 = list(assisted0["lines"]) if assisted0 and assisted0.get("damaged") else []
    assisted0 = assisted0 if assisted0 and assisted0.get("open") else None
    blocking0 = bool(assisted0) and assisted0.get("status") in ROUTE_BLOCKING
    noted, saved = noted_changes(prev), _setup_answers(prev)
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
        field = key if key in BRIEF_FIELDS else "models"               # `primary` y `secondary` son los modelos
        first, second = (saved, brief0) if field in noted else (brief0, saved)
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
    said_other = (texto("setup_wizard.run_wizard.setup_json_decia_nivel_pero",
          encore_dir=ENCORE_DIR, said_level=level_name(said_level), level0=level_name(level0))
                  if kept and said_level and said_level != level0 and not asked_level(args) else "")

    if interactive:
        if color:
            sys.stdout.write("\033[2J\033[H")
        banner(ui)
        ui.out()
        ui.type(texto("setup_wizard.run_wizard.instalando_en", c=ui.c(BOLD, str(root))))
        ui.type(texto("setup_wizard.run_wizard.nada_de_tu_codigo_se"))

        ui.step(1, total, texto("setup_wizard.run_wizard.el_proyecto"))
        a["project"] = ui.ask(texto("setup_wizard.run_wizard.nombre_del_proyecto"), a["project"], required=True)
        a["system"] = ui.ask(texto("setup_wizard.run_wizard.que_hace_el_sistema_en"), a["system"])

        ui.step(2, total, texto("setup_wizard.run_wizard.desde_donde_partes"))
        routes = ROUTE_TEXT if "shift" in (a["route"], brief0.get("route")) else ROUTES
        a["route"] = _choose_route(ui, root, routes, a["route"])
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.etapas") + route_plan.path_line(a["route"], *_known(brief0))
                    + texto("setup_wizard.run_wizard.detalle_encorelab_rutas", route=a['route'])))
        if a["route"] in ("nuevo", "mejora"):
            a["idea"] = ui.ask(texto("setup_wizard.run_wizard.describe_la_idea_en_una"), a["idea"], required=True)
        if a["route"] == "mejora":
            a["scope"] = ui.ask(texto("setup_wizard.run_wizard.que_parte_del_sistema_toca"), a["scope"])
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.la_mejora_se_construye_siempre")))

        ui.step(3, total, texto("setup_wizard.run_wizard.la_empresa_contexto_para_la"))
        a["company"] = ui.ask(texto("setup_wizard.run_wizard.empresa_u_organizacion"), a["company"])
        a["industry"] = ui.ask(texto("setup_wizard.run_wizard.rubro"), a["industry"])
        a["country"] = ui.ask(texto("setup_wizard.run_wizard.pais"), a["country"] or lectura("setup_wizard.pais_propuesto") or "")
        a["objective"] = ui.ask(texto("setup_wizard.run_wizard.que_quieres_lograr_en_este"), a["objective"])

        ui.step(4, total, texto("setup_wizard.run_wizard.modelo_primario"))
        opts = [(k, f"{v['label']:<24} " + (ui.c(GREEN, texto("setup_wizard.run_wizard.instalado")) if det[k] else ui.c(DIM,
            texto("setup_wizard.run_wizard.no_encontrado")))) for k, v in MODELS.items()]
        a["primary"] = ui.choose(texto("setup_wizard.run_wizard.que_modelo_hace_el_trabajo"), opts,
            default=list(MODELS).index(a["primary"]) + 1)

        ui.step(5, total, texto("setup_wizard.run_wizard.modelo_secundario_opcional"))
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.con_dos_modelos_se_complementan")))
        sec = [("none", texto("setup_wizard.run_wizard.ninguno_un_solo_modelo_mas"))] + [
            (k, f"{v['label']:<24} " + (ui.c(GREEN, texto("setup_wizard.run_wizard.instalado")) if det[k] else ui.c(DIM,
                texto("setup_wizard.run_wizard.no_encontrado"))))
            for k, v in MODELS.items() if k != a["primary"]]
        default_sec = next((i + 2 for i, (k, _) in enumerate(sec[1:]) if det.get(k)), 1)
        if offered("primary"):         # lo que ya se respondió es el valor por defecto
            default_sec = next((i for i, (k, _) in enumerate(sec, 1) if k == a["secondary"]), 1)
        a["secondary"] = ui.choose(texto("setup_wizard.run_wizard.quieres_un_segundo_modelo_como"), sec, default=default_sec)

        ui.step(6, total, texto("setup_wizard.run_wizard.nivel_de_trabajo"))
        if said_other:
            ui.out(ui.c(DIM, f"   {said_other}"))
        a["level"] = ui.choose(texto("setup_wizard.run_wizard.que_tan_profundo"), [(k, f"{level_name(k):<10} {v['help']}") for k,
            v in LEVELS.items()],
                               default=list(LEVELS).index(a["level"]) + 1 if a["level"] in LEVELS else 2)

        ui.step(7, total, texto("setup_wizard.run_wizard.como_prefieres_trabajar"))
        if mode_locked:
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.el_ciclo_ya_empezo_y")))
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.encorelab_mode_paso_by_human")))
        else:
            for line in MODES_HELP:
                ui.out(ui.c(DIM, "   " + line))
            a["mode"] = ui.choose(texto("setup_wizard.run_wizard.que_hacemos_con_las_dudas"), list(MODES.items()),
                                  default=list(MODES).index(a["mode"]) + 1)
        a["hook"] = ui.yes(texto("setup_wizard.run_wizard.bloquear_en_claude_code_cualquier"), a["hook"])
        a["extended"] = ui.yes(texto("setup_wizard.run_wizard.instalar_tambien_los_64_agentes"), False)

        ui.out()
        for line in summary_box(ui, (
                (texto("setup_wizard.run_wizard.proyecto"), a["project"]),
                (texto("setup_wizard.run_wizard.camino"), ROUTE_TEXT.get(a["route"], a["route"])),
                (texto("setup_wizard.run_wizard.etapas_2"), route_plan.path_line(a["route"], *_known(brief0))),
                (texto("setup_wizard.run_wizard.empresa"), " · ".join(x for x in (a["company"], a["industry"],
                    a["country"]) if x) or texto("setup_wizard.run_wizard.sin_datos")),
                (texto("setup_wizard.run_wizard.primario"), MODELS[a["primary"]]["label"]),
                (texto("setup_wizard.run_wizard.secundario"),
                    MODELS[a["secondary"]]["label"] if a["secondary"] != "none" else texto("setup_wizard.run_wizard.ninguno")),
                (texto("setup_wizard.run_wizard.nivel"), level_name(a["level"])),
                (texto("setup_wizard.run_wizard.modo"), MODE_SHORT[a["mode"]]))):
            ui.out(line)
        if not ui.yes(texto("setup_wizard.run_wizard.instalar_con_esta_configuracion"), True):
            ui.out(texto("setup_wizard.run_wizard.cancelado_no_se_escribio_nada_2"))
            return 1
        ui.out()

    if a["secondary"] == "auto":       # el segundo modelo que esté instalado, si hay: dos modelos se revisan entre sí
        a["secondary"] = next((k for k in MODELS if k != a["primary"] and det.get(k)), "none")
    if a["primary"] not in MODELS or (a["secondary"] != "none" and a["secondary"] not in MODELS):
        print(texto("setup_wizard.run_wizard.modelo_desconocido_usa_o_none", models=', '.join(MODELS)), file=sys.stderr)
        return 2
    if a["secondary"] == a["primary"]:
        a["secondary"] = "none"
    if a["level"] not in LEVELS:
        print(texto("setup_wizard.run_wizard.nivel_desconocido_usa", levels=', '.join(LEVELS)), file=sys.stderr)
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
        # el idioma del chat y el de los documentos parten iguales al del proyecto, salvo que se pidan otros
        sm.state = StateMachine.fresh(project=a["project"], user=str(getattr(args, "user", "") or "").strip(),
                                      doc_level=lvl["doc_level"], engines=engines, output_folder=out_folder,
                                      chat_language=langs.get("chat_language"),
                                      doc_language=langs.get("doc_language"), lang=lang)
        sm.set_mode(a["mode"])
        sm.save()
        if lang_from == "pregunta":    # la respuesta a la pregunta vale para este proyecto y para los que vengan
            try:
                guardar_computador(lang)
            except (OSError, RuntimeError) as e:       # RuntimeError: este usuario no tiene carpeta
                # el proyecto no depende de esto: se termina de instalar y se dice al final
                unsaved.append(str(getattr(e, "strerror", None) or e))

    unsaved: list[str] = []            # por qué no se pudo guardar el idioma en el computador, si pasó

    def do_agents():
        # --force sobre un proyecto preparado: primero todo lo que ya estaba queda en esta versión (lo mismo que hace
        # `encorelab update`) y después se instala lo que se eligió ahora
        # (si no se quiere el bloqueo, `update` lo anota y avisa cuando sus entradas siguen en settings.json)
        first = update(root, agents_root, claude_hook=False if hook is False else None) if prepared else {}
        res = install(root, agents_root, engines, buckets=buckets, project=a["project"], output_folder=out_folder,
                      forward_folder=fwd_folder, claude_hook=hook, refresh=prepared, lang=lang)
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
        ui.progress(texto("setup_wizard.run_wizard.conservando_el_ciclo_en_curso") if kept else texto("setup_wizard.run_wizard.creando_encorelab"),
            do_state)
        res = ui.progress(texto("setup_wizard.run_wizard.instalando_agentes", engines=', '.join(engines)), do_agents)
        wrote = ui.progress(texto("setup_wizard.run_wizard.guardando_contexto_del_proyecto"), do_context)
    except PermissionError as e:       # carpeta de solo lectura o de otro usuario: mensaje, no un volcado de Python
        ui.out()
        print(texto("setup_wizard.run_wizard.no_pude_escribir_en_sin", dato=e.filename or root), file=sys.stderr)
        return 1
    hook_text = res["hook"]["text"] if res["hook"]["state"] == "pendiente" else None
    hook_pending = bool(hook_text) and hook is not False          # a quien no lo quiere no le falta
    for n in res.get("notes", []):
        if n != hook_text:         # eso va más abajo, y no en letra chica
            ui.out(ui.c(DIM, f"   • {n}"))

    ui.out()
    ui.out(ui.c(GREEN, texto("setup_wizard.run_wizard.listo")) + count(
        res["agents"], texto("setup_wizard.run_wizard.un_agente_instalado"),
        texto("setup_wizard.run_wizard.agentes_instalados", agents=res['agents']))
           + (texto("setup_wizard.run_wizard.el_ciclo_sigue_donde_estaba",
                    phase=route_plan.phase_name(state0.get("phase"))) if kept else ""))
    if res.get("kept"):
        ui.out(texto("setup_wizard.run_wizard.carpeta_s_de_agente_no",
              n_kept=len(res['kept']), kept=', '.join(res['kept'][:5]))
               + (texto("setup_wizard.run_wizard.y_otras") if len(res["kept"]) > 5 else ""))
    if lang_kept:
        ui.out(f"   {lang_kept}")
    if unsaved:
        ui.out(ui.c(RED, "   ! ") + texto("setup_wizard.run_wizard.no_pude_guardar_el_idioma", error=unsaved[0], codigo=lang))
    if kept and level0 and level0 != a["level"]:
        ui.out(texto("setup_wizard.run_wizard.nivel_vale_desde_ahora_lo", level0=level_name(level0), level=level_name(a["level"])))
    elif said_other and not interactive:
        ui.out(texto("setup_wizard.run_wizard.setup_json_decia_nivel_pero_2",
              encore_dir=ENCORE_DIR, said_level=level_name(said_level), level0=level_name(level0)))
        ui.out(texto("setup_wizard.run_wizard.para_cambiarlo_encorelab_init_force", said_level=said_level))
    if mode0 and mode0 != a["mode"]:
        ui.out(texto("setup_wizard.run_wizard.modo_2", mode_short=MODE_SHORT[mode0], mode_short2=MODE_SHORT[a['mode']]))
    elif mode_denied:
        ui.out(ui.c(RED, "   ! ") + texto("setup_wizard.run_wizard.el_modo_no_cambio_sigue",
              mode_short=MODE_SHORT[a['mode']], asked_mode=asked_mode))
    if hook is False and not interactive and not getattr(args, "no_hook", False) and res["hook"]["state"] == "no_aplica":
        ui.out(texto("setup_wizard.run_wizard.el_bloqueo_de_claude_code"))
    if pending:                        # el brief ya se adoptó: decirlo, y no dar a entender que el ciclo cambió
        if phase0 in ("init", "preflight"):
            title = texto("setup_wizard.run_wizard.estos_cambios_entran_en_el")
            after = texto("setup_wizard.run_wizard.quedan_guardados_y_para_la")
        elif phase0 == "concluido":
            title = texto("setup_wizard.run_wizard.el_ciclo_ya_concluyo_estos")
            after = texto("setup_wizard.run_wizard.quedan_guardados_y_la_brujula")
        else:
            title = texto("setup_wizard.run_wizard.el_plan_de_este_ciclo", phase0=route_plan.phase_name(phase0))
            after = texto("setup_wizard.run_wizard.quedan_guardados_y_la_brujula_2")
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, title))
        for key, (was, new) in pending.items():
            ui.out(f"     {BRIEF_FIELDS[key]}: {was or texto('setup_wizard.run_wizard.sin_dato')} → {new or texto('setup_wizard.run_wizard.sin_dato')}")
        ui.out(f"     {after}")
    if hook_pending:                   # se pidió el bloqueo y no quedó: que no pase por un detalle
        ui.out()
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, res["hook"]["text"]))
        ui.out(texto("setup_wizard.run_wizard.mientras_tanto_en_claude_code"))
    ui.out()
    if damaged0:                                # el archivo de ruta está dañado: lo mismo que dice `encorelab resume`
        for line in damaged0:
            ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, line))
        ui.out()
    if assisted0:                               # hay una ruta a la medida abierta: decirlo antes del primer comando
        ui.out(ui.c(RED, "   ! ") + ui.c(BOLD, texto("setup_wizard.run_wizard.este_proyecto_lleva_una_ruta",
              label=assisted0['label'])))
        if blocking0:
            ui.out(texto("setup_wizard.run_wizard.tu_asistente_la_retoma_donde"))
            ui.out(texto("setup_wizard.run_wizard.para_dejarla_y_usar_el"))
        else:
            typed = "$encorelab medida" if engines[:1] == ["codex"] else "/encorelab medida"
            ui.out(texto("setup_wizard.run_wizard.para_seguirla_si_empiezas_el", typed=typed))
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
            ui.out(texto("setup_wizard.run_wizard.abre_aqui_y_escribe", label=label) + ui.c(AMBER, typed) + ":")
            ui.out(ui.c(DIM, "     $ ") + binary)
        else:
            ui.out(texto("setup_wizard.run_wizard.en", label=label) + ui.c(AMBER, typed))
    if a["secondary"] != "none" and not det.get(a["secondary"]):
        ui.out(ui.c(RED, texto("setup_wizard.run_wizard.no_esta_instalado_el_segundo",
            label=MODELS[a['secondary']]['label'])))
    if blocking0:                               # manda la ruta: el modo del proyecto no se cambia ahora
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.mientras_dure_la_ruta_a")))
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.para_cambiarlo_encorelab_medida_mode")))
    elif a["mode"] == "piloto":
        if hook_pending and "claude-code" in engines:    # sin el bloqueo, en Claude Code la regla de no preguntar es solo una instrucción
            ui.out(texto("setup_wizard.run_wizard.piloto_automatico_los_agentes_tienen"))
            ui.out(texto("setup_wizard.run_wizard.no_se_lo_impide_lo") + f"{out_folder}/memoria/decisiones-piloto.md")
        else:
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.piloto_automatico_no_te_va", out_folder=out_folder)))
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.para_que_lo_respondas_ahi")))
    else:
        what = texto("setup_wizard.run_wizard.te_pregunta_solo_lo_decisivo") if a["mode"] == "paso" else texto("setup_wizard.run_wizard.no_te_pregunta")
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.por_etapas_cada_etapa_corre", what=what)))
        ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.memoria_decisiones_piloto_md_respondelas", out_folder=out_folder)))
    where = f"{out_folder}/inputs/contexto.md"
    if wrote in ("citado", "editado"):
        why = texto("setup_wizard.run_wizard.los_agentes_ya_lo_citan") if wrote == "citado" else texto("setup_wizard.run_wizard.no_coincide_con_lo_que") if prev else texto("setup_wizard.run_wizard.ya_existia")
        ui.out(texto("setup_wizard.run_wizard.y_no_lo_cambie_si", where=where, why=why))
    ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.contexto_guardado_en_agrega_ahi",
        where=where) if wrote == "guardado" else
                texto("setup_wizard.run_wizard.en_puedes_agregar_capturas_dumps", where=where)))
    try:
        from . import global_setup
        if not global_setup.load():
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.otros_proyectos_con_encorelab_setup")))
            ui.out(ui.c(DIM, texto("setup_wizard.run_wizard.y_cada_proyecto_se_prepara")))
    except Exception:
        pass
    ui.out()
    return 0
