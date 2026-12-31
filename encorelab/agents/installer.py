"""Instalación de agentes en un proyecto legado, con manifiesto SHA-256.

Igual que el original: nunca modifica ni borra archivos preexistentes del
proyecto. Crea ``.encorelab/``, copia los SKILL.md a los directorios de skills de
cada engine y escribe el archivo de entrada (CLAUDE.md, AGENTS.md…) solo si no
existe; si existe, añade un bloque delimitado al final (merge) o no lo toca.

``update`` (``encorelab update``) pone al día un proyecto ya instalado cuando cambia la versión del kernel: reemplaza
solo lo que EncoreLab instaló y nadie modificó (según el manifiesto), agrega los agentes nuevos y renueva su propio
bloque delimitado del archivo de entrada. Lo que la persona cambió se conserva y se informa. También quita los agentes
que EncoreLab instaló y el paquete ya no trae (retirados, o con otro nombre: ``registry.RENAMED``), siempre que sigan
intactos, y deja el de nombre nuevo en su lugar.

Reglas que valen para instalar, poner al día y desinstalar:

- No se prepara la carpeta de usuario, una que la contenga, la raíz del disco ni, sin pedirlo, una subcarpeta de un
  proyecto ya preparado (``location_problem``).
- El archivo de entrada se trabaja en bytes: fuera del bloque de EncoreLab no cambia nada, ni el fin de línea. Un
  archivo que no es UTF-8 no se toca y se avisa.
- Una carpeta de agente se reemplaza de una sola vez (copia temporal y cambio de nombre) y nunca a través de un enlace.
- El manifiesto anota cada instalación pedida (``selections``), no solo la última, y el estado real del bloqueo de
  Claude Code (``hook_status``). La versión se anota solo cuando todo lo de EncoreLab quedó en ella, y un proyecto
  de un kernel más nuevo no se baja de versión sin pedirlo.
- Una carpeta de agentes que no existe, está vacía o no trae las tres puertas de entrada es un error
  (``CatalogueError``): no se instala, no se pone al día y no se retira nada desde ahí (``catalogue_problem``).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from .. import DEFAULT_FORWARD, DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR, WRITABLE_FOLDERS, __version__
from ..state.machine import StateMachine
from .registry import BUCKETS, ENGINES, RENAMED, CatalogueError, Registry, current_name

MANIFEST = f"{ENCORE_DIR}/manifest.json"
PACKAGE_SKILLS = Path(__file__).resolve().parent.parent / "skills"       # el catálogo que trae este paquete
HOOK_SRC = Path(__file__).resolve().parent.parent / "hooks" / "check_policy.py"
HOOK_REL = f"{ENCORE_DIR}/hooks/check_policy.py"
CLAUDE_SETTINGS = ".claude/settings.json"


# El hook llama al propio kernel (`encorelab hook policy`): el mismo comando sirve en macOS, Linux y Windows (Git Bash
# o PowerShell), sin depender de que exista `python3` ni de comillas o variables que cada shell expande distinto.
HOOK_MATCHER = "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion"
HOOK_COMMAND = "encorelab hook policy"
HOOK_MARKS = ("check_policy.py", HOOK_COMMAND)   # cómo reconocer un hook de EncoreLab ya registrado (1.4 o 1.5)


def claude_hook_settings() -> dict:
    # `Stop` no lleva matcher: en piloto automático pide seguir, una sola vez, si el turno iba a terminar con el
    # ciclo en curso y sin un aterrizaje anotado (`encorelab hook stop`).
    return {"hooks": {
        "PreToolUse": [{
            "matcher": HOOK_MATCHER,
            "hooks": [{"type": "command", "command": HOOK_COMMAND}],
        }],
        "Stop": [{"hooks": [{"type": "command", "command": "encorelab hook stop"}]}],
    }}
BLOCK_BEGIN = "<!-- encorelab:begin -->"
BLOCK_END = "<!-- encorelab:end -->"


def _sha(p: Path) -> str:
    """Huella del contenido sin contar el fin de línea: el mismo archivo con CRLF (Windows, git autocrlf) es el mismo."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _matches(p: Path, recorded: str | None) -> bool:
    """¿El archivo sigue como EncoreLab lo dejó? Acepta también la huella exacta que anotaban las versiones anteriores."""
    if not recorded:
        return False
    return _sha(p) == recorded or hashlib.sha256(p.read_bytes()).hexdigest() == recorded



IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
AGENTS_IMPORT = "@AGENTS.md"       # primera línea de un CLAUDE.md nuevo cuando el proyecto ya tenía AGENTS.md
# Lo que `encorelab setup` guarda en `~/.encorelab/`: si alguien preparó su carpeta de usuario como proyecto,
# desinstalar ese proyecto no se lo lleva.
USER_LEVEL = ("global.json", ".lock", "respaldos")


def _write_json(path: Path, data) -> None:
    """Escribe el JSON de una vez (archivo temporal y cambio de nombre): un comando cortado no lo deja a medias."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


# ------------------------------------------------------------------ versiones
_VERSION = re.compile(r"\s*v?(\d+(?:\.\d+)*)")


def version_tuple(v) -> tuple[int, ...] | None:
    """``"1.5.0"`` → ``(1, 5, 0)``. Tolera sufijos (``1.5.0rc1``); devuelve None si no empieza con números."""
    m = _VERSION.match(str(v or ""))
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def compare_versions(a, b) -> int | None:
    """-1, 0 o 1 según ``a`` sea más vieja, igual o más nueva que ``b``. None si alguna no se puede leer."""
    ta, tb = version_tuple(a), version_tuple(b)
    if ta is None or tb is None:
        return None
    n = max(len(ta), len(tb))
    ta, tb = ta + (0,) * (n - len(ta)), tb + (0,) * (n - len(tb))
    return (ta > tb) - (ta < tb)


def newer_message(installed) -> str:
    """Lo instalado es de un kernel más nuevo que este: no se baja de versión sin que la persona lo pida."""
    return (f"Este proyecto es de la versión {installed} de EncoreLab y tu kernel es la {__version__}. Actualiza el "
            "kernel con `encorelab upgrade` en vez de bajar el proyecto de versión. "
            f"Si de verdad quieres dejarlo en la {__version__}: `encorelab update --downgrade`.")


# ------------------------------------------------------------------ dónde se puede preparar un proyecto
def _same_path(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def user_homes() -> list[Path]:
    """Las carpetas de usuario que el kernel conoce: la del sistema y ``ENCORELAB_HOME`` si está puesta."""
    cands = [os.environ.get("ENCORELAB_HOME") or ""]
    try:
        cands.append(str(Path.home()))
    except (RuntimeError, OSError):
        pass
    out: list[Path] = []
    for c in cands:
        if not c:
            continue
        try:
            p = Path(c).expanduser().resolve()
        except (RuntimeError, OSError):
            continue
        if not any(_same_path(p, x) for x in out):
            out.append(p)
    return out


def _contains(parent: Path, child: Path) -> bool:
    """¿``child`` está dentro de ``parent`` (sin ser la misma carpeta)?"""
    try:
        return bool(child.relative_to(parent).parts)
    except ValueError:
        return False


def enclosing_project(project_root: str | Path) -> Path | None:
    """La carpeta de más arriba que ya es un proyecto EncoreLab, si la hay.

    La búsqueda se detiene en la carpeta de usuario y en la raíz del disco, y ninguna de las dos cuenta como
    proyecto: un `init` hecho ahí por error no debe dejar sin poder prepararse a todo lo que cuelga de ellas.
    """
    root = Path(project_root).resolve()
    homes = user_homes()
    for p in root.parents:
        if p.parent == p or any(_same_path(p, h) for h in homes):
            return None
        if (p / ENCORE_DIR / "state.json").is_file():
            return p
    return None


def location_problem(project_root: str | Path, nested: bool = False) -> str | None:
    """Por qué esta carpeta no se puede preparar como proyecto, o None si se puede.

    No se prepara la carpeta de usuario, una carpeta que la contiene ni la raíz del disco: el instalador de proyecto
    escribiría encima de la configuración de todos los proyectos (`~/.claude`, `~/.agents`, `~/.encorelab`). Tampoco
    una subcarpeta de un proyecto ya preparado, salvo con ``nested`` (un monorepo, pedido a propósito).
    """
    root = Path(project_root).resolve()
    where = "Abre tu asistente (o la terminal) dentro de la carpeta de tu proyecto y repite ahí."
    if root.parent == root:
        return f"{root} es la raíz del disco, no la carpeta de un proyecto. {where}"
    undo = (" Si la preparaste por error, deshazlo con `encorelab agents uninstall` (no quita los comandos de "
            "`encorelab setup`).") if (root / ENCORE_DIR / "state.json").is_file() else ""
    for h in user_homes():
        if _same_path(root, h):
            return (f"{root} es tu carpeta de usuario, no un proyecto: ahí vive la configuración de todos tus "
                    f"proyectos y EncoreLab no la prepara. {where}{undo}")
        if _contains(root, h):
            return f"{root} contiene tu carpeta de usuario ({h}): no es la carpeta de un proyecto. {where}{undo}"
    if not nested and not (root / ENCORE_DIR / "state.json").is_file():
        outer = enclosing_project(root)
        if outer is not None:
            return (f"Esta carpeta está dentro del proyecto {outer}, que ya tiene EncoreLab: abre tu asistente (o corre "
                    f"el comando) en {outer}. Si de verdad quieres un proyecto aparte aquí dentro (un monorepo): "
                    "`encorelab init --nested`.")
    return None


def _is_user_dir(path: Path, name: str) -> bool:
    """¿``path`` es la carpeta ``name`` (`.claude`, `.encorelab`) de la persona, no la de un proyecto?"""
    cands = [h / name for h in user_homes()]
    if name == ".claude" and os.environ.get("CLAUDE_CONFIG_DIR"):
        cands.append(Path(os.environ["CLAUDE_CONFIG_DIR"]).expanduser())
    return any(c.exists() and _same_path(path, c) for c in cands)


# ------------------------------------------------------------------ copiar una skill sin dejarla a medias
_LEFTOVER = re.compile(r"^\..+\.encorelab-(?:nuevo|viejo)-\d+$")


def _sweep(skills_base: Path, older_than: float = 300.0) -> None:
    """Quita los restos de un reemplazo que se cortó: carpetas temporales con más de cinco minutos."""
    try:
        for d in skills_base.iterdir():
            if _LEFTOVER.match(d.name) and time.time() - d.lstat().st_mtime > older_than:
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def _put_skill(src: Path, dest: Path) -> None:
    """Deja en ``dest`` una copia de ``src``. Si ``dest`` ya existe, se cambia de una sola vez.

    Se copia a una carpeta temporal hermana y se cambia el nombre: si el comando se corta, queda la versión anterior
    o la nueva, nunca una carpeta a medias. Quien llama ya comprobó que ``dest`` es de EncoreLab y no un enlace.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    new = dest.parent / f".{dest.name}.encorelab-nuevo-{os.getpid()}"
    old = dest.parent / f".{dest.name}.encorelab-viejo-{os.getpid()}"
    shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(src, new, ignore=IGNORE)
    try:
        had = dest.is_dir() and not dest.is_symlink()
        if had:
            _rename(dest, old)
        try:
            _rename(new, dest)
        except OSError:
            if had and not dest.exists():
                os.replace(old, dest)              # no se pudo: vuelve lo que había
            raise
    finally:
        shutil.rmtree(new, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)


def _rename(src: Path, dst: Path) -> None:
    """``os.replace`` con paciencia en Windows: un antivirus o el indexador sueltan la carpeta en un instante."""
    for attempt in range(4):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if os.name != "nt" or attempt == 3:
                raise
            time.sleep(0.15)


def _files(d: Path) -> list[Path]:
    return sorted(f for f in d.rglob("*") if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts)


def _dir_state(root: Path, dest: Path, src: Path, old_files: dict[str, str]) -> str:
    """``current``: idéntico al del paquete · ``owned``: es de EncoreLab y nadie lo tocó · ``foreign``: no se toca.

    Es de EncoreLab una carpeta vacía (una copia que se cortó) o una en la que cada archivo coincide con la huella
    anotada o con la del paquete. Un solo archivo distinto, o uno que EncoreLab no puso, la hace de la persona.
    """
    if dest.is_symlink() or not dest.is_dir():
        return "foreign"
    have = {f.relative_to(dest).as_posix(): _sha(f) for f in _files(dest)}
    want = {f.relative_to(src).as_posix(): _sha(f) for f in _files(src)}
    if have == want:
        return "current"
    base = dest.relative_to(root).as_posix()
    if all(have[rel] == want.get(rel) or _matches(dest / rel, old_files.get(f"{base}/{rel}")) for rel in have):
        return "owned"
    return "foreign"


# ------------------------------------------------------------------ archivo de entrada (CLAUDE.md, AGENTS.md…)
# Se trabaja en bytes: lo que la persona escribió fuera del bloque no se decodifica ni se reescribe, y el bloque
# usa el fin de línea que ya tiene el archivo. Un archivo que no es UTF-8 no se toca.
def _entry_bytes(ep: Path):
    """``(contenido, fin de línea)`` del archivo de entrada, o ``(None, None)`` si no es texto UTF-8."""
    raw = ep.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw:      # UTF-16 o UTF-32, con o sin marca
        return None, None
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return None, None
    return raw, _newline(raw)


def _newline(raw: bytes) -> bytes:
    """El fin de línea del archivo: CRLF, LF o, si no tiene ningún LF, el CR a secas de los Mac antiguos."""
    if b"\r\n" in raw:
        return b"\r\n"
    return b"\r" if b"\r" in raw and b"\n" not in raw else b"\n"


def _block_bytes(block: str, nl: bytes) -> bytes:
    return block.strip("\n").encode("utf-8").replace(b"\n", nl)


def _append_block(ep: Path, nl: bytes, block: str) -> None:
    """Añade el bloque al final. Solo agrega bytes: lo que había queda igual."""
    with ep.open("ab") as fh:
        fh.write(nl + nl + _block_bytes(block, nl) + nl)


BOM = b"\xef\xbb\xbf"


def _marker_lines(raw: bytes, marker: str) -> list[tuple[int, int]]:
    """Dónde está una marca del bloque cuando ocupa una línea entera (con o sin espacios alrededor).

    Una mención dentro de una frase de la persona («el bloque empieza en `<!-- encorelab:begin -->`») no cuenta: si
    contara, renovar el bloque se llevaría el texto que hay entre esa frase y el cierre.
    """
    mark, out, pos = marker.encode(), [], 0
    for line in raw.splitlines(keepends=True):
        body = line.rstrip(b"\r\n")
        skip = len(BOM) if pos == 0 and body.startswith(BOM) else 0     # un editor guardó el archivo «UTF-8 con BOM»
        inner = body[skip:]
        if inner.strip(b" \t") == mark:
            lead = skip + len(inner) - len(inner.lstrip(b" \t"))
            out.append((pos + lead, pos + lead + len(mark)))
        pos += len(line)
    return out


def _has_block_begin(raw: bytes) -> bool:
    return bool(_marker_lines(raw, BLOCK_BEGIN))


def _block_span(raw: bytes):
    """Dónde empieza y dónde termina el bloque de EncoreLab, o None si no está completo.

    El bloque es el primer cierre que tiene un inicio antes, con el inicio más cercano a él: una marca de inicio
    suelta más arriba (un bloque que quedó a medias) no arrastra el texto de la persona que hay entre las dos.
    """
    begins = _marker_lines(raw, BLOCK_BEGIN)
    for end in _marker_lines(raw, BLOCK_END):
        before = [b for b in begins if b[1] <= end[0]]
        if before:
            return (before[-1][0], end[1])
    return None


def _replace_block(ep: Path, raw: bytes, nl: bytes, block: str) -> bool:
    """Renueva el bloque delimitado de EncoreLab. Devuelve True si cambió algo; fuera del bloque no cambia ni un byte."""
    span = _block_span(raw)
    if span is None:
        return False
    new = raw[:span[0]] + _block_bytes(block, nl) + raw[span[1]:]
    if new == raw:
        return False
    ep.write_bytes(new)
    return True


def _strip_block(raw: bytes) -> bytes | None:
    """El archivo sin el bloque de EncoreLab ni los saltos de línea que EncoreLab puso a su alrededor."""
    span = _block_span(raw)
    if span is None:
        return None
    before, after = raw[:span[0]], raw[span[1]:]
    nl = _newline(raw)
    ends = (nl, b"\r\n", b"\n")                    # el del archivo y, por si vienen mezclados, los otros dos
    for _ in range(2):                              # los dos saltos que se añadieron antes del bloque
        cut = next((e for e in ends if before.endswith(e)), b"")
        before = before[:len(before) - len(cut)]
    cut = next((e for e in ends if after.startswith(e)), b"")      # y el que cerraba el bloque
    after = after[len(cut):]
    if before in (b"", BOM):                        # antes del bloque no había texto de la persona
        return before + after.lstrip(b"\r\n")
    if after and not after.startswith((b"\r", b"\n")) and not before.endswith((b"\r", b"\n")):
        # la persona escribió antes y después: sus líneas no se pegan en una sola
        before += nl
    return before + after


def _persons_agents_md(root: Path, old_files: dict[str, str], manifest: dict[str, str]) -> bool:
    """¿Hay un AGENTS.md que escribió la persona (no uno que creó EncoreLab y sigue intacto)?"""
    p = root / "AGENTS.md"
    if not p.is_file() or "AGENTS.md" in manifest:
        return False
    return not _matches(p, old_files.get("AGENTS.md"))


# ------------------------------------------------------------------ hooks de Claude Code en .claude/settings.json
HOOK_COMMAND_14 = 'python3 "${CLAUDE_PROJECT_DIR}/.encorelab/hooks/check_policy.py"'
_HOOK_CALL = re.compile(r"(?:^|[\s\\/\"'])encorelab(?:\.exe)?[\"']?\s+hook\s+([A-Za-z0-9_-]+)")


def known_hook_settings() -> list[dict]:
    """Todo `.claude/settings.json` que EncoreLab ha escrito alguna vez. Un archivo cuyo JSON es exactamente uno de
    estos lo creó EncoreLab y nadie lo cambió, aunque el manifiesto no lo tenga anotado.

    La plantilla vigente sale de ``claude_hook_settings()``, el único lugar donde se define; las anteriores son
    historia y quedan escritas tal como se publicaron.
    """
    current = claude_hook_settings()
    policy_only = {"hooks": {"PreToolUse": (current.get("hooks") or {}).get("PreToolUse", [])}}
    first_15 = {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion",
                                          "hooks": [{"type": "command", "command": "encorelab hook policy"}]}]}}
    v14 = {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit",
                                     "hooks": [{"type": "command", "command": HOOK_COMMAND_14}]}]}}
    out: list[dict] = []
    for t in (current, policy_only, first_15, v14):
        if t not in out:
            out.append(t)
    return out


def _hook_name(command) -> str | None:
    """Qué hook de EncoreLab llama un comando de settings.json (``policy``, ``stop``…), o None si no es de EncoreLab."""
    c = str(command or "")
    m = _HOOK_CALL.search(c)
    if m:
        return m.group(1)
    return "policy" if "check_policy.py" in c else None        # la forma de la 1.4


def _read_settings(sp: Path):
    """``(json, bytes)`` de un settings.json. El JSON es None si no se puede leer como un objeto."""
    try:
        raw = sp.read_bytes()
    except OSError:
        return None, b""
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        return None, raw
    return (doc if isinstance(doc, dict) else None), raw


def _registered(doc) -> dict[str, list[dict]]:
    """Las entradas de EncoreLab que hay en un settings.json: ``{evento: [{"name", "matcher", "command"}]}``."""
    out: dict[str, list[dict]] = {}
    hooks = doc.get("hooks") if isinstance(doc, dict) else None
    for event, groups in (hooks.items() if isinstance(hooks, dict) else []):
        for g in groups if isinstance(groups, list) else []:
            for h in (g.get("hooks") if isinstance(g, dict) else None) or []:
                name = _hook_name(h.get("command")) if isinstance(h, dict) else None
                if name:
                    out.setdefault(event, []).append({"name": name, "matcher": str(g.get("matcher") or ""),
                                                      "command": str(h.get("command"))})
    return out


def _covers(matcher: str, tools: list[str]) -> bool:
    m = matcher.strip()
    return m in ("", "*", ".*") or set(tools) <= set(m.split("|"))


def _hook_state(root: Path, wanted: bool, uses_claude: bool, recorded: str | None = None) -> dict:
    sp = root / CLAUDE_SETTINGS
    exists = sp.is_file()
    doc, _raw = _read_settings(sp) if exists else (None, b"")
    have = _registered(doc)
    missing: dict[str, list] = {}
    outdated = False
    for event, groups in (claude_hook_settings().get("hooks") or {}).items():
        for g in groups:
            names = {_hook_name(h.get("command")) for h in g.get("hooks") or []} - {None}
            found = [x for x in have.get(event, []) if x["name"] in names]
            tools = [t for t in str(g.get("matcher") or "").split("|") if t]
            short = bool(found) and not any(_covers(x["matcher"], tools) for x in found)
            outdated = outdated or short            # registrado, pero no cubre lo que cubre el de esta versión
            if not found or short:
                missing.setdefault(event, []).append(g)
    out = {"state": "activo", "file": CLAUDE_SETTINGS, "missing": sorted(missing), "outdated": outdated, "entry": None,
           "text": "El bloqueo de Claude Code está activo (.claude/settings.json)."}
    if not missing:
        return out
    if not uses_claude:
        return {**out, "state": "no_aplica", "missing": [], "outdated": False,
                "text": "Este proyecto no usa Claude Code: su bloqueo no aplica."}
    if not wanted and not have:
        return {**out, "state": "no_aplica", "missing": [], "outdated": False,
                "text": "Este proyecto se preparó sin el bloqueo de Claude Code."}
    paste = json.dumps(missing, ensure_ascii=False)
    mine = exists and (_matches(sp, recorded) or (doc is not None and doc in known_hook_settings()))
    locked = any(x["name"] == "policy" for x in have.get("PreToolUse", []))
    head = ("Al bloqueo de Claude Code le falta una parte (" + ", ".join(sorted(missing)) + ")" if locked
            else "El bloqueo de Claude Code NO está activo")
    opt_out = " Si no quieres el bloqueo en este proyecto: `encorelab update --no-claude-hook`."
    if not exists:
        text = f"{head}: falta `.claude/settings.json`. Para crearlo: `encorelab update --claude-hook`.{opt_out}"
    elif mine:
        text = f"{head}: `.claude/settings.json` es de una versión anterior de EncoreLab. Corre `encorelab update`."
    elif doc is None:
        text = (f"{head}: `.claude/settings.json` no se puede leer como JSON y EncoreLab no lo modifica. Corrígelo y "
                f"agrega esto dentro de \"hooks\": {paste}")
    elif have:
        text = (f"{head}: `.claude/settings.json` tiene el bloqueo de una versión anterior y cambios tuyos, así que "
                f"EncoreLab no lo modifica. Deja estas entradas así dentro de \"hooks\": {paste}")
    else:
        text = (f"{head}: `.claude/settings.json` ya existía y EncoreLab no lo modifica. Para activarlo, agrega esto "
                f"dentro de \"hooks\" en ese archivo: {paste}{opt_out}")
    return {**out, "state": "pendiente", "entry": {"hooks": missing}, "text": text}


def hook_status(project_root: str | Path) -> dict:
    """Estado real del bloqueo de Claude Code en este proyecto, leído del disco.

    ``state``: ``activo`` (todo lo que EncoreLab registra está en `.claude/settings.json`), ``pendiente`` (se pidió
    y falta todo o una parte: ni el bloqueo de escritura ni el de preguntas en piloto automático están garantizados)
    o ``no_aplica`` (el proyecto no usa Claude Code, o se preparó sin bloqueo). ``entry`` es lo que hay que pegar
    dentro de ``"hooks"`` y ``text`` la frase lista para mostrarle a la persona.
    """
    root = Path(project_root).resolve()
    m = _load_manifest(root) or {}
    engines = set(m.get("engines") or []) | set(_state_json(root).get("engines") or [])
    for s in m.get("selections") or []:
        engines |= set(s.get("engines") or []) if isinstance(s, dict) else set()
    wanted = m.get("claude_hook")
    if wanted is None:           # los manifiestos de la 1.4 no lo anotaban: si hay settings.json, se asume que se pidió
        wanted = (root / CLAUDE_SETTINGS).is_file()
    return _hook_state(root, bool(wanted), "claude-code" in engines, (m.get("files") or {}).get(CLAUDE_SETTINGS))


def _strip_hooks(sp: Path) -> tuple[str, list[str]]:
    """Quita de un settings.json que se conserva solo las entradas de EncoreLab; lo demás queda como estaba.

    Devuelve ``(resultado, comandos)``: ``limpio`` (se quitaron), ``borrado`` (no quedaba nada más y se eliminó el
    archivo), ``nada`` (no había entradas de EncoreLab) o ``ilegible`` (no es JSON: hay que hacerlo a mano).
    """
    doc, raw = _read_settings(sp)
    if doc is None:
        return ("ilegible" if any(m.encode() in raw for m in HOOK_MARKS) else "nada"), []
    commands = sorted({x["command"] for group in _registered(doc).values() for x in group})
    if not commands:
        return "nada", []
    hooks = doc["hooks"]
    for event in list(hooks):
        groups = hooks[event]
        if not isinstance(groups, list):
            continue
        rest_groups = []
        for g in groups:
            if isinstance(g, dict) and isinstance(g.get("hooks"), list):
                rest = [h for h in g["hooks"] if not (isinstance(h, dict) and _hook_name(h.get("command")))]
                if len(rest) != len(g["hooks"]):
                    if not rest:
                        continue                    # el grupo entero era de EncoreLab
                    g = {**g, "hooks": rest}
            rest_groups.append(g)
        if rest_groups:
            hooks[event] = rest_groups
        else:
            del hooks[event]
    if not hooks:
        del doc["hooks"]
    if not doc:
        sp.unlink()
        return "borrado", commands
    text = raw.decode("utf-8-sig")
    m = re.search(r"^([ \t]+)\"", text, re.M)       # la sangría que ya usaba el archivo
    out = json.dumps(doc, indent=m.group(1) if m else None, ensure_ascii=False)
    if text.endswith("\n"):
        out += "\n"
    data = out.encode("utf-8")
    if b"\r\n" in raw:
        data = data.replace(b"\n", b"\r\n")
    if raw.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    sp.write_bytes(data)
    return "limpio", commands


def policy_block(output_folder: str, forward_folder: str, slash: bool) -> str:
    cmd = "/encorelab" if slash else "encorelab"
    folders = ", ".join(f"`{f}/`" for f in (ENCORE_DIR, output_folder, forward_folder, DEFAULT_NEXT, "_encore_docs", "_encore_bugs", "_encore_refactor"))
    p = "/" if slash else ""
    return f"""{BLOCK_BEGIN}
# EncoreLab: re-desarrollar software, otra vez y mejor, con gobierno

Este proyecto tiene instalado **EncoreLab**. Tesis: *el agente declara, el kernel verifica*.
Para empezar o retomar escribe `{cmd}`: lee `{ENCORE_DIR}/state.json` y sigue desde la última
fase cerrada.

**«Continuar» basta.** Si la persona escribe solo «continuar», «sigue», «dale» o algo equivalente, sin comando,
y existe `{ENCORE_DIR}/state.json`: corre `encorelab resume`, lee las últimas entradas de
`{output_folder}/memoria/bitacora.md` y sigue con el comando que indica (`Ahora: …`), desde el avance registrado,
sin repetir lo hecho ni volver a preguntar lo que ya está en `memoria/respuestas.md`. En piloto automático
(`state.autopilot`) sigue sin pausas ni preguntas; por etapas, corre la etapa en curso y se detiene al cerrarla.

Los actos también se pueden llamar directo:

| Comando | Acto | Qué hace |
|---|---|---|
| `{p}encorelab` | 0 · Preflight | Brief: camino de entrada, objetivo, métricas, marca, Fiscales |
| `{p}encoreidea` | Idea | Ruta nuevo: de una idea a esencia y specs (El Inventor) |
| `{p}encoreforge` | I · Forja | Entiende el sistema: esencia y specs con evidencia + Los Fiscales |
| `{p}encoredatos` | Base de datos | El Bodeguero: entiende la base actual y diseña la nueva con su migración |
| `{p}encoresereno` | Seguridad | El Sereno: ronda al legado (alerta) y control al código nuevo (bloquea) |
| `{p}encoreshift` | II · Giro | Arquitectura futura, stack, migración y plan |
| `{p}encorecraft` | III · Oficio | UX/UI de la nueva versión (si hay interfaz) |
| `{p}encorebuild` | IV · Obra | Construcción ODD verificada y entrega |
| `{p}encoreloop` | Encore | Verificar deriva, otra ronda de Fiscales o un nuevo ciclo |
| `{p}encoreauto` | Piloto automático | Todo el ciclo de una vez y sin preguntar: decide, deja cada decisión escrita y sigue |
| `{p}encoreresume` | Retomar | Tras `/clear`: dónde quedó el último agente y qué comando sigue |
| `{p}encorelab medida` | Ruta a la medida | Algo puntual, o no saber por dónde empezar: preguntas simples y una ruta corta, de 1 a 3 etapas |

Cinco caminos (`route` del brief): idea → `nuevo` · idea sobre un sistema → `mejora` (siempre en copia aparte) ·
sistema → `forge` (entender), `evoluciona` (misma tecnología) o `rebuild` (mejor tecnología).

Además de esos caminos hay una ruta fuera del ciclo: la **ruta a la medida**, para algo puntual o para quien no sabe
por dónde empezar. Si `encorelab resume` dice «Ruta: a la medida», el paso que toca lo dice `encorelab medida next`.
Con la ruta aceptada o en curso manda esa ruta, y `encorelab state advance` no se usa hasta que termine o la persona
la deje. Si está a medio armar y la persona quiere el ciclo, en paso a paso pregúntale si la sigue o la deja. En los
modos sin preguntas sigue con el ciclo, que la archiva solo. El detalle está en `references/ruta-a-la-medida.md`,
dentro de la carpeta de la skill `encorelab`.

## Regla no destructiva

Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto. EncoreLab
escribe únicamente en {folders}. Antes de escribir fuera de esas carpetas lee
`{ENCORE_DIR}/config.json` → `allowLegacyEdits` / `allowedPaths`; ausente o inválido
equivale a `false`. Ese archivo lo edita solo la persona.

## Cuándo preguntar y cuándo decidir

`encorelab mode` dice cómo eligió trabajar la persona; volver a un modo que pregunta lo decide solo ella
(`encorelab mode paso --by human`).

- **Paso a paso** (`paso`): por etapas. Los agentes preguntan solo lo decisivo, de a una pregunta: lo que cambia el
  camino, no está escrito ni en la evidencia y obligaría a rehacer trabajo. Lo que puede esperar lo deciden, lo
  registran y siguen.
- **Etapa autónoma** (`etapa`): por etapas y sin preguntas. Cada etapa corre sola y se detiene al cerrar.
- **Piloto automático** (`piloto`): todas las etapas seguidas, sin preguntas.

En los dos últimos (`state.autopilot: true` o `state.answer_mode: file`) **ningún agente le pregunta a la persona, le pide insumos ni espera
una confirmación**, ni con una herramienta de preguntas (`AskUserQuestion`, `ask_user`, `request_user_input`) ni
escribiendo la pregunta al final de su respuesta,
aunque su `SKILL.md` diga lo contrario: elige la opción que mejor sirve al objetivo del brief, la registra con
`encorelab decide add --agent <agente> --question "…" --option "…" --chosen "…" --why "…" --impact alto|medio|bajo`
(`--claim <id>` si resuelve un cacho) y sigue. La persona responde después en
`{output_folder}/memoria/decisiones-piloto.md`, en «Tu respuesta» de cada una, y `encorelab decide review --from-file --by human`
lo aplica (o `encorelab decide review <id> --ok | --change "…" --by human`); esa revisión es solo suya y ese archivo no lo
escribe ningún agente. El agente que corrige lo que ella cambió lo anota con `encorelab decide applied <id> --note "…"`: sin
eso el ciclo no concluye. Lo que nadie decide por ella no se
pregunta ni se ejecuta, queda preparado y anotado: escribir fuera de las carpetas de EncoreLab (salvo en las rutas
que ella liberó en `{ENCORE_DIR}/config.json`, y ahí solo lo que quedó verde en las pruebas), borrar lo que ya
existía, tocar bases o datos reales, enviar material fuera del proyecto, aceptar riesgos, `--force`, cambiar el modo
y todo lo irreversible. El detalle está en `references/piloto-automatico.md`, dentro de la carpeta de
la skill `encorelab` (`encorelab agents show encorelab --path` dice dónde está su `SKILL.md`).

## Contrato de los agentes

0. **Memoria compartida.** Al entrar, todo agente corre `encorelab resume` y lee las últimas entradas de
   `{output_folder}/memoria/bitacora.md`: ahí está qué hizo el agente anterior, sus decisiones y lo que quedó
   abierto. El kernel escribe la bitácora en cada `state advance`; el agente deja sus decisiones en el campo
   `decisions` del handoff. Así se puede hacer `/clear` en cualquier momento sin perder el hilo.
   A mitad de una fase larga, registra el avance con `encorelab state checkpoint <agente> clave=valor` (por ejemplo
   `progress=3/7 ultimo=units/pagos`): queda en la bitácora y `resume` lo muestra al que retome.
1. Los hechos del repositorio están en `{ENCORE_DIR}/facts.json` (generado por `encorelab facts`): úsalos
   en lugar de re-explorar el árbol.
2. Toda afirmación sobre el sistema se registra como **claim** en `{output_folder}/claims/<agente>.jsonl`
   con evidencia `path:línea`. 🟢 solo si el kernel la puede verificar (`encorelab verify`).
3. Ningún agente termina con "listo": entrega un **handoff** JSON en `{output_folder}/handoffs/` y lo
   valida con `encorelab handoff validate`.
4. El orquestador avanza de fase con `encorelab state advance`, que rechaza la transición si faltan
   artefactos, el handoff es inválido, hay claims 🟢 sin evidencia, Los Fiscales no reconciliaron (modo dual)
   o hay tareas ODD marcadas sin evidencia, o El Sereno encontró riesgos críticos o altos abiertos en el código nuevo.
{BLOCK_END}
"""



def _selection(engines, buckets, only) -> dict:
    """Una instalación pedida: para qué asistentes, de qué equipos y, si se limitó, qué agentes.

    Un agente pedido por un nombre anterior (``--only encore-new``, o un manifiesto de antes del renombre) queda
    anotado con el actual."""
    return {"engines": list(dict.fromkeys(e for e in engines or [] if e in ENGINES)),
            "buckets": [b for b in BUCKETS if b in (buckets or ())],
            "only": sorted({current_name(str(x)) for x in only}) if only else None}


def _select(reg: Registry, buckets, only) -> list:
    return [a for a in reg.installable(tuple(buckets)) if not only or a.name in only or a.team in only]


def _merge_selection(recorded: list[dict], new: dict) -> list[dict]:
    """Suma una instalación a las ya anotadas. Misma selección para otro asistente: se une; distinta: se agrega."""
    out = [dict(s) for s in recorded]
    if not new["engines"]:
        return out
    for s in out:
        if s["buckets"] == new["buckets"] and s["only"] == new["only"]:
            s["engines"] = list(dict.fromkeys(s["engines"] + new["engines"]))
            return out
    return out + [new]


def _derive_only(reg: Registry, buckets, names) -> list[str] | None:
    """Qué se pidió con ``--only`` en una instalación que no lo dejó anotado (los manifiestos de la 1.4).

    Se deduce de los agentes que instaló: si están todos, o hay alguno de cada equipo (una versión anterior con menos
    agentes), fue una instalación completa. Si no, los equipos que están enteros y los agentes sueltos de los demás.
    """
    have = {current_name(n) for n in names or []}
    teams: dict[str, list[str]] = {}
    for a in reg.installable(tuple(buckets)):
        teams.setdefault(a.team, []).append(a.name)
    if not have or all(any(n in have for n in members) for members in teams.values()):
        return None
    only: list[str] = []
    for team, members in teams.items():
        only += [team] if all(n in have for n in members) else [n for n in members if n in have]
    return sorted(only) or None


def _recorded_selections(old: dict | None, reg: Registry) -> list[dict]:
    """Las instalaciones que el manifiesto tiene anotadas. Los de antes de la 1.5 traen solo la última."""
    if not old:
        return []
    out: list[dict] = []
    for s in old.get("selections") or []:
        if isinstance(s, dict):
            out = _merge_selection(out, _selection(s.get("engines"), s.get("buckets") or ("core",), s.get("only")))
    if out:
        return out
    buckets = old.get("buckets") or ["core"]
    only = old.get("only") if "only" in old else _derive_only(reg, buckets, old.get("agents"))
    one = _selection(old.get("engines"), buckets, only)
    return [one] if one["engines"] else []


def _plan(reg: Registry, selections: list[dict], also: dict | None = None):
    """Qué agente va en qué carpeta de skills, y para qué asistentes se escribe el archivo de entrada."""
    plan: dict[str, dict] = {}
    engines: list[str] = []
    for s in selections:
        specs = _select(reg, s["buckets"], s["only"])
        for eng in s["engines"]:
            if eng not in engines:
                engines.append(eng)
            for skills_dir in ENGINES[eng]["skills"]:          # varios asistentes comparten .agents/skills
                slot = plan.setdefault(skills_dir, {})
                for a in specs:
                    slot.setdefault(a.name, a)
    installable = {a.name: a for a in reg.installable()}
    for skills_dir, names in (also or {}).items():             # lo que el manifiesto dice que ya se instaló ahí
        slot = plan.setdefault(skills_dir, {})
        for n in sorted(names):
            if n in installable:
                slot.setdefault(n, installable[n])
    return plan, engines


def _installed_agents(files) -> dict[tuple[str, str], list[str]]:
    """Las carpetas de agente que el manifiesto tiene anotadas: ``(carpeta de skills, agente) → sus archivos``."""
    skills_dirs = sorted({x for cfg in ENGINES.values() for x in cfg["skills"]}, key=len, reverse=True)
    out: dict[tuple[str, str], list[str]] = {}
    for rel in files or {}:
        for d in skills_dirs:
            if rel.startswith(d + "/") and "/" in rel[len(d) + 1:]:
                out.setdefault((d, rel[len(d) + 1:].split("/", 1)[0]), []).append(rel)
                break
    return out


def _retire(root: Path, old_files: dict[str, str], installable: set[str]) -> tuple[list[dict], list[dict]]:
    """Quita los agentes que EncoreLab instaló y que el paquete ya no trae (retirados, o con otro nombre).

    Solo se borra una carpeta si cada archivo que tiene es uno que EncoreLab anotó y sigue igual: con un archivo
    cambiado o uno agregado, es de la persona y se conserva. Nunca a través de un enlace ni fuera del proyecto, y
    tampoco los comandos de usuario que dejó ``encorelab setup`` (si alguien preparó ahí un proyecto por error).
    Devuelve ``(retirados, conservados)``: cada uno ``{"dir", "name", "now"}``, con ``now`` = el nombre actual o None.
    """
    retired: list[dict] = []
    kept: list[dict] = []
    if not installable:         # un catálogo sin agentes no dice qué sobra: no se retira nada (ver `catalogue_problem`)
        return retired, kept
    doors = None
    for (d, name), rels in sorted(_installed_agents(old_files).items()):
        if name in installable:
            continue
        dest = root / d / name
        row = {"dir": f"{d}/{name}", "name": name, "now": RENAMED.get(name) and current_name(name)}
        if not (dest.exists() or dest.is_symlink()):        # ya no está en el disco: deja de constar
            for rel in rels:
                old_files.pop(rel, None)
            continue
        if doors is None:
            doors = _user_command_files()
        have = [f.relative_to(root).as_posix() for f in _files(dest)] if dest.is_dir() and not dest.is_symlink() else None
        intact = (have is not None
                  and all(_removable(root, rel) and _matches(root / rel, old_files.get(rel)) for rel in have)
                  and not any(_real(root / rel) in doors for rel in have))
        if not intact:
            kept.append(row)
            continue
        shutil.rmtree(dest, ignore_errors=True)
        if dest.exists():                                   # no se pudo borrar (permisos, un archivo en uso)
            kept.append(row)
            continue
        for rel in rels:
            old_files.pop(rel, None)
        retired.append(row)
    return retired, kept


def _retired_notes(retired: list[dict], kept: list[dict], slash: str = "/") -> list[str]:
    """Lo que `update` le cuenta a la persona sobre los agentes que cambiaron de nombre o dejaron de venir."""
    notes: list[str] = []
    seen: set[str] = set()
    for r in retired:
        if r["name"] in seen:
            continue
        seen.add(r["name"])
        where = ", ".join(sorted({x["dir"].rsplit("/", 1)[0] for x in retired if x["name"] == r["name"]}))
        notes.append((f"`{slash}{r['name']}` ahora se llama `{slash}{r['now']}`: quité el anterior" if r["now"] else
                      f"`{r['name']}` ya no viene en EncoreLab: lo quité") + f" ({where})")
    for r in kept:
        notes.append((f"`{slash}{r['name']}` ahora se llama `{slash}{r['now']}`" if r["now"] else
                      f"`{r['name']}` ya no viene en EncoreLab") + f", pero `{r['dir']}` tiene cambios tuyos (o no se "
                     "pudo borrar) y la conservé. Si no la necesitas, bórrala a mano")
    return notes


def _state_json(root: Path) -> dict:
    """state.json leído sin crear ni corregir nada. Vacío si no existe o no se puede leer."""
    try:
        st = json.loads((root / ENCORE_DIR / "state.json").read_bytes())
    except (OSError, UnicodeDecodeError, ValueError):
        return {}
    return st if isinstance(st, dict) else {}


def _kernel_only() -> bool:
    """¿Este kernel va dentro del paquete para claude.ai (``encorelab export claude-ai``)?

    Ese paquete no trae catálogo: los agentes van como referencias (``references/agents/``) que el asistente lee, y
    no hay nada que copiar a un proyecto.
    """
    skill = PACKAGE_SKILLS.parent.parent.parent     # <skill>/scripts/encorelab/skills
    return not PACKAGE_SKILLS.exists() and (skill / "references" / "agents").is_dir()


def _catalogue_problem(reg: Registry, old: dict | None) -> str | None:
    """Por qué no se puede instalar ni poner al día desde este catálogo (``Registry.problem``). None: se puede.

    Una sola salvedad: el paquete para claude.ai no trae catálogo y prepara el proyecto sin agentes. Vale solo con su
    propia carpeta y solo si el proyecto no tiene agentes anotados: así no hay nada que copiar ni que retirar. Si los
    tiene, el motivo dice que ese paquete no sirve para ponerlos al día.
    """
    problem = reg.problem()
    if problem and _kernel_only() and _same_path(reg.root, PACKAGE_SKILLS):
        if not _installed_agents((old or {}).get("files")):
            return None
        return ("Este proyecto tiene agentes instalados y el paquete de EncoreLab para claude.ai no los trae. No cambié "
                "nada. Ponlo al día desde un computador con EncoreLab instalado: encorelab update")
    return problem


def catalogue_problem(project_root: str | Path, agents_root: str | Path) -> str | None:
    """Lo mismo que frenaría a ``install`` y a ``update``, para preguntarlo antes de empezar (``encorelab init``)."""
    return _catalogue_problem(Registry(agents_root), _load_manifest(Path(project_root).resolve()))


def install(project_root: str | Path, agents_root: str | Path, engines: list[str], buckets: tuple[str, ...] = ("core", "extended", "vendored"),
            project: str = "", user: str = "", chat_language: str = "es", doc_language: str = "es",
            output_folder: str = DEFAULT_OUTPUT, forward_folder: str = DEFAULT_FORWARD, merge_entry: bool = True,
            only: list[str] | None = None, claude_hook: bool | None = None, refresh: bool = False,
            selections: list[dict] | None = None, also: dict | None = None) -> dict:
    """Instala los agentes en el proyecto y deja anotado qué instaló.

    ``refresh``: además de instalar lo que falta, reemplaza lo que EncoreLab instaló antes y sigue intacto.
    ``claude_hook``: True pide el bloqueo de Claude Code, False lo descarta y None deja lo que estaba anotado.
    ``selections`` y ``also`` los pasa ``update``: todo lo instalado en llamadas anteriores, no solo en la última.
    Con una carpeta de agentes vacía o sin las puertas de entrada lanza ``CatalogueError`` antes de tocar nada.
    """
    root = Path(project_root).resolve()
    reg = Registry(agents_root)
    old = _load_manifest(root)
    problem = _catalogue_problem(reg, old)
    if problem:
        raise CatalogueError(problem)
    old_files: dict[str, str] = dict(old.get("files", {})) if old else {}
    this = _selection(engines, buckets, only)
    if selections is None:
        todo = [this]
        recorded = _merge_selection(_recorded_selections(old, reg), this)
    else:
        todo = recorded = [dict(s) for s in selections]
    plan, entry_engines = _plan(reg, todo, also)
    manifest: dict[str, str] = {}
    created: list[str] = []
    skipped: list[str] = []
    updated: list[str] = []
    kept: list[str] = []
    notes: list[str] = []
    stale = False                                   # algo de EncoreLab que no se pudo poner al día

    for skills_dir, agents in plan.items():
        _sweep(root / skills_dir)
        for name, a in agents.items():
            dest = root / skills_dir / name
            rel_dir = f"{skills_dir}/{name}"
            if not (dest.exists() or dest.is_symlink()):
                _put_skill(a.dir, dest)
                for f in _files(dest):
                    rel = f.relative_to(root).as_posix()
                    manifest[rel] = _sha(f)
                    created.append(rel)
                continue
            if not refresh:
                skipped.append(rel_dir)
                continue
            state = _dir_state(root, dest, a.dir, old_files)
            if state == "foreign":                  # la persona lo cambió o no es de EncoreLab: no se toca
                kept.append(rel_dir)
                continue
            for rel in [r for r in old_files if r.startswith(rel_dir + "/")]:
                old_files.pop(rel, None)
            if state == "owned":
                _put_skill(a.dir, dest)
                updated.append(rel_dir)
            for f in _files(dest):                  # si ya estaba al día, solo se asegura el registro
                manifest[f.relative_to(root).as_posix()] = _sha(f)

    retired: list[dict] = []
    if refresh and selections is not None:          # `update`: se recorrió todo lo anotado, así que se sabe qué sobra
        retired, stuck = _retire(root, old_files, {a.name for a in reg.installable()})
        kept += [r["dir"] for r in stuck]
        notes += _retired_notes(retired, stuck)

    done_entries: set = set()
    for eng in entry_engines:
        cfg = ENGINES[eng]
        entry = cfg["entry"]
        if not entry:
            continue
        ep = root / entry
        # AGENTS.md lo comparten varios asistentes, y CLAUDE.md puede ser un enlace a él (o el mismo archivo por otro
        # nombre: enlace duro, otra combinación de mayúsculas en un disco que no las distingue): manda el primero
        same = {entry, _real(ep), _identity(ep)} - {None}
        if same & done_entries:
            continue
        done_entries |= same
        block = policy_block(output_folder, forward_folder, cfg["slash"])
        if not (ep.exists() or ep.is_symlink()):
            ep.parent.mkdir(parents=True, exist_ok=True)
            imports = entry == "CLAUDE.md" and _persons_agents_md(root, old_files, manifest)
            ep.write_text((AGENTS_IMPORT + "\n\n" if imports else "") + block, encoding="utf-8")
            manifest[entry] = _sha(ep)
            created.append(entry)
            if imports:
                notes.append("CLAUDE.md empieza con `@AGENTS.md`: así Claude Code sigue leyendo las reglas que ya "
                             "tenías en AGENTS.md")
            continue
        try:
            raw, nl = _entry_bytes(ep)
        except OSError as e:                        # una carpeta con ese nombre, un enlace roto, sin permiso de lectura
            done_entries.discard(_real(ep))         # lo que no se pudo leer no le quita su archivo a otro asistente
            skipped.append(entry)
            if ep.is_dir():                         # una carpeta de reglas de la persona: no hay nada que resolver
                notes.append(f"{entry} es una carpeta y no un archivo: EncoreLab no puede dejar ahí su bloque de reglas, "
                             "así que ese asistente trabaja sin ellas")
            else:
                stale = True
                notes.append(f"{entry} no se puede leer como archivo ({e.strerror or e}), así que EncoreLab no lo toca "
                             "y ese asistente no tiene las reglas de esta versión. Resuélvelo y corre `encorelab update`")
            continue
        if raw is None:
            stale = True
            skipped.append(entry)
            notes.append(f"{entry} no está guardado en UTF-8 (parece UTF-16 o Windows-1252), así que EncoreLab no lo "
                         "toca y ese archivo no tiene las reglas de esta versión. Guárdalo en UTF-8 y corre "
                         "`encorelab update`")
            continue
        if not _has_block_begin(raw):
            if merge_entry:
                if raw.endswith(b"\r") and b"\n" in raw:
                    # el CR suelto del final se une al salto que se agrega antes del bloque: el bloque va desde ya
                    # en CRLF. Solo al agregarlo: un archivo que ya tiene su bloque en LF no se reescribe por esto.
                    nl = b"\r\n"
                _append_block(ep, nl, block)
                skipped.append(f"{entry} (bloque añadido al final, archivo preexistente)")
            else:
                skipped.append(entry)
            continue
        if _block_span(raw) is None:                # la marca de inicio está, la de cierre no: no se adivina dónde acaba
            stale = True
            skipped.append(entry)
            notes.append(f"{entry} tiene la línea `{BLOCK_BEGIN}` pero no la de cierre (`{BLOCK_END}`), así que EncoreLab "
                         "no sabe dónde termina su bloque y no lo toca. Borra esa línea, o agrega la de cierre donde "
                         "termina el bloque, y corre `encorelab update`")
            continue
        if not refresh:
            skipped.append(entry)
            continue
        was_mine = _matches(ep, old_files.get(entry))          # el archivo entero lo creó EncoreLab y nadie lo tocó
        if was_mine and entry == "CLAUDE.md" and AGENTS_IMPORT.encode() not in raw and _persons_agents_md(root, old_files, manifest):
            ep.write_bytes(AGENTS_IMPORT.encode() + nl + nl + _block_bytes(block, nl) + nl)
            manifest[entry] = _sha(ep)
            updated.append(f"{entry} (ahora importa AGENTS.md)")
            notes.append("CLAUDE.md ahora empieza con `@AGENTS.md`: Claude Code vuelve a leer las reglas de tu AGENTS.md")
        elif _replace_block(ep, raw, nl, block):
            updated.append(f"{entry} (bloque EncoreLab)")
            if was_mine:
                manifest[entry] = _sha(ep)
            else:                                   # tiene texto de la persona: al desinstalar se quita solo el bloque
                old_files.pop(entry, None)
        else:
            skipped.append(entry)

    # .encorelab/
    rdir = root / ENCORE_DIR
    rdir.mkdir(exist_ok=True)
    if not (rdir / "state.json").exists():
        sm = StateMachine(root)
        sm.state = StateMachine.fresh(project=project or root.name, user=user, chat_language=chat_language,
                                      doc_language=doc_language, output_folder=output_folder,
                                      forward_folder=forward_folder, engines=engines)
        sm.save()
        created.append(f"{ENCORE_DIR}/state.json")
    else:
        try:
            sm = StateMachine(root)
        except ValueError:
            notes.append(f"`{ENCORE_DIR}/state.json` no se puede leer como JSON: EncoreLab no lo tocó. Revísalo antes de seguir")
        else:
            merged = sorted(set(sm.state.get("engines", [])) | set(engines))
            if merged != sm.state.get("engines"):   # el estado del ciclo solo se reescribe si cambian los asistentes
                sm.state["engines"] = merged
                sm.save()
    cfg_path = rdir / "config.json"
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps({"version": 1, "allowLegacyEdits": False, "allowedPaths": []}, indent=2) + "\n", encoding="utf-8")
        created.append(f"{ENCORE_DIR}/config.json")
    # hook de política (siempre se copia; se activa en Claude Code con --claude-hook)
    hook_dst = root / HOOK_REL
    hook_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HOOK_SRC, hook_dst)
    manifest[HOOK_REL] = _sha(hook_dst)

    sp = root / CLAUDE_SETTINGS
    if claude_hook:
        template = claude_hook_settings()
        text = json.dumps(template, indent=2) + "\n"
        if _is_user_dir(sp.parent, ".claude"):
            notes.append("`.claude/` de esta carpeta es la configuración de usuario de Claude Code: EncoreLab no "
                         "registra ahí su bloqueo, porque valdría para todos tus proyectos")
        elif not (sp.exists() or sp.is_symlink()):
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(text, encoding="utf-8")
            manifest[CLAUDE_SETTINGS] = _sha(sp)
            created.append(CLAUDE_SETTINGS)
            notes.append("bloqueo de Claude Code activado en .claude/settings.json")
        else:
            doc, _raw = _read_settings(sp)
            # es de EncoreLab si coincide con la huella anotada o si su contenido es una plantilla que EncoreLab escribió
            mine = _matches(sp, old_files.get(CLAUDE_SETTINGS)) or (doc is not None and doc in known_hook_settings())
            if doc == template:
                if mine:
                    manifest[CLAUDE_SETTINGS] = _sha(sp)
                notes.append("el bloqueo de Claude Code ya estaba registrado en .claude/settings.json")
            elif refresh and mine:
                sp.write_text(text, encoding="utf-8")
                manifest[CLAUDE_SETTINGS] = _sha(sp)
                updated.append(CLAUDE_SETTINGS)
                notes.append("bloqueo de Claude Code actualizado en .claude/settings.json")
    previous = old.get("claude_hook") if old else None
    wanted = bool(claude_hook) if claude_hook is not None else previous        # None: no consta (manifiesto de la 1.4)
    all_engines = list(dict.fromkeys(e for s in recorded for e in s["engines"]))
    uses_claude = "claude-code" in set(all_engines) | set(_state_json(root).get("engines") or [])
    hook = _hook_state(root, sp.is_file() if wanted is None else bool(wanted), uses_claude,
                       manifest.get(CLAUDE_SETTINGS) or old_files.get(CLAUDE_SETTINGS))
    if hook["state"] == "pendiente":                # lo que de verdad quedó, no lo que se pidió
        notes.append(hook["text"])

    # La versión se anota al final y solo dice la del kernel cuando de verdad todo quedó en ella: una instalación
    # nueva, o una puesta al día (`update`, que pasa todas las selecciones) que renovó cada cosa de EncoreLab. Sumar
    # un asistente a un proyecto de una versión anterior, o renovar una sola selección, no lo pone al día.
    before = (old or {}).get("version")
    if before is None:
        try:
            before = (rdir / "version").read_text(encoding="utf-8").strip() or None
        except OSError:
            before = None
    whole = selections is not None or not old       # se recorrió todo lo anotado, o no había nada anterior
    version = __version__ if before is None or (refresh and whole and not stale) else before
    if refresh:                                     # lo anotado que ya no está en el disco y no se repuso deja de constar
        old_files = {rel: h for rel, h in old_files.items() if (root / rel).exists() or (root / rel).is_symlink()}
    names = sorted({a.name for s in recorded for a in _select(reg, s["buckets"], s["only"])} |
                   {n for agents in plan.values() for n in agents})
    onlys = [s["only"] for s in recorded]
    inst = {
        "schema": "encorelab.install/1",
        "version": version,
        "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engines": all_engines,
        "agents": names,
        "buckets": [b for b in BUCKETS if any(b in s["buckets"] for s in recorded)],
        "only": None if not onlys or any(o is None for o in onlys) else sorted({x for o in onlys for x in o}),
        "selections": recorded,
        "claude_hook": wanted,
        # ¿lo descartó la persona? En una instalación nueva, `claude_hook: false` solo dice que no se pidió
        "claude_hook_refused": (claude_hook is False and old is not None)
                               or (claude_hook is None and bool((old or {}).get("claude_hook_refused"))),
        "hook": {"state": hook["state"], "missing": hook["missing"]},
        "kept": kept if refresh else list((old or {}).get("kept") or []),
        "files": {**old_files, **manifest},
    }
    _write_json(root / MANIFEST, inst)
    (rdir / "version").write_text(version + "\n", encoding="utf-8")
    return {"created": created, "skipped": skipped, "updated": updated, "kept": kept,
            "retired": [r["dir"] for r in retired],
            "agents": len({n for agents in plan.values() for n in agents}),
            "engines": engines, "notes": notes, "hook": hook, "version": version, "complete": not stale}


def update(project_root: str | Path, agents_root: str | Path, downgrade: bool = False,
           claude_hook: bool | None = None) -> dict:
    """Pone al día un proyecto ya instalado sin tocar el estado del ciclo.

    Renueva todo lo que EncoreLab instaló (lo dice el manifiesto, llamada por llamada) y agrega los agentes nuevos
    de cada selección. No instala nada donde no había: sin manifiesto no hay qué poner al día. Si el proyecto es de
    un kernel más nuevo que este no lo toca, salvo con ``downgrade``. ``claude_hook`` es lo que la persona pide para
    el bloqueo de Claude Code: True vuelve a crear el `.claude/settings.json` que falta, False deja anotado que este
    proyecto no lo quiere (no borra nada) y None lo deja como estaba. Con una carpeta de agentes vacía o sin las puertas
    de entrada lanza ``CatalogueError`` antes de tocar nada: de un catálogo así no se deduce que un agente fue retirado.
    """
    root = Path(project_root).resolve()
    empty = {"created": [], "skipped": [], "updated": [], "kept": [], "retired": [], "agents": 0, "engines": []}
    if not (root / f"{ENCORE_DIR}/state.json").exists():
        outer = enclosing_project(root)
        return {"installed": False, "inside": str(outer) if outer else None}
    old = _load_manifest(root)
    if old is None:
        return {"installed": True, "manifest": False, "from": None, "to": __version__, **empty,
                "notes": ["Este proyecto no tiene agentes instalados por EncoreLab (se creó con `init --bare`, o le "
                          f"falta `{MANIFEST}`): no hay nada que poner al día. Para instalarlos: "
                          "`encorelab agents install --engine <asistente>`"]}
    before = old.get("version")
    if compare_versions(before, __version__) == 1 and not downgrade:
        return {"installed": True, "newer": True, "from": before, "to": __version__, **empty,
                "notes": [newer_message(before)]}
    reg = Registry(agents_root)
    problem = _catalogue_problem(reg, old)
    if problem:
        raise CatalogueError(problem)
    state = _state_json(root)
    files = old.get("files") or {}
    also: dict[str, set] = {}                       # todo lo anotado, carpeta por carpeta: es lo que se renueva
    skills_dirs = sorted({x for cfg in ENGINES.values() for x in cfg["skills"]})
    for rel in files:
        for d in skills_dirs:
            if rel.startswith(d + "/"):
                # un agente que cambió de nombre se renueva con el actual; el anterior lo quita `_retire`
                also.setdefault(d, set()).add(current_name(rel[len(d) + 1:].split("/", 1)[0]))
    sels = _recorded_selections(old, reg)
    covered = {e for s in sels for e in s["engines"]}
    for eng in state.get("engines") or []:          # la 1.4 anotaba solo la última instalación: el resto sale del estado
        if eng in ENGINES and eng not in covered:
            names = also.get(ENGINES[eng]["skills"][0]) or set()
            buckets = [b for b in BUCKETS if any(n in reg.agents and reg.agents[n].bucket == b for n in names)]
            if buckets:
                sels = _merge_selection(sels, _selection([eng], buckets, _derive_only(reg, buckets, names)))
            elif sels:
                sels = _merge_selection(sels, _selection([eng], sels[0]["buckets"], sels[0]["only"]))
            covered.add(eng)
    engines = list(dict.fromkeys(e for s in sels for e in s["engines"]))
    # el bloqueo se renueva donde está (o donde se pidió y hay archivo); un settings.json que la persona borró no vuelve
    hook = None
    extra: list[str] = []
    sp = root / CLAUDE_SETTINGS
    if claude_hook and "claude-code" not in engines:
        extra.append("Este proyecto no usa Claude Code: no registré su bloqueo")
    elif claude_hook is not None:
        hook = claude_hook
    elif "claude-code" in engines and sp.is_file():
        wanted = old.get("claude_hook")
        if wanted or wanted is None or CLAUDE_SETTINGS in files or _registered(_read_settings(sp)[0]):
            hook = True
    res = install(root, agents_root, engines, project=state.get("project") or "",
                  output_folder=state.get("output_folder") or DEFAULT_OUTPUT,
                  forward_folder=state.get("forward_folder") or DEFAULT_FORWARD,
                  claude_hook=hook, refresh=True, selections=sels, also=also)
    if claude_hook is False and res["hook"]["state"] != "no_aplica":
        extra.append("Quedó anotado que no quieres el bloqueo, pero sus entradas siguen en `.claude/settings.json` y "
                     "EncoreLab no las borra: quita ahí las que dicen `encorelab hook` o `check_policy.py`, o el archivo si no tiene "
                     "nada más")
    res["notes"] = res.get("notes", []) + extra
    return {"installed": True, "from": before, "to": __version__, **res}


def _load_manifest(root: Path) -> dict | None:
    p = root / MANIFEST
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def manifest_status(project_root: str | Path) -> dict:
    root = Path(project_root).resolve()
    m = _load_manifest(root)
    if not m:
        return {"installed": False}
    status = {"intact": [], "modified": [], "missing": []}
    for rel, h in m.get("files", {}).items():
        p = root / rel
        if not p.exists():
            status["missing"].append(rel)
        elif _matches(p, h):
            status["intact"].append(rel)
        else:
            status["modified"].append(rel)
    return {"installed": True, "version": m.get("version"), "engines": m.get("engines"), "agents": m.get("agents"),
            "kept": m.get("kept") or [], **status}


def project_checkup(project_root: str | Path, on_path: bool = True) -> dict:
    """Lo que ``encorelab doctor`` dice de la instalación de este proyecto.

    ``problems`` (✗): algo no está como EncoreLab lo dejó o no está al día. ``warnings`` (!): cosas que conviene
    saber y no son una falla. ``hook`` es ``hook_status``. ``on_path``: si el comando ``encorelab`` se encuentra
    en el PATH de quien pregunta. No modifica nada.
    """
    root = Path(project_root).resolve()
    bad: list[str] = []
    warn: list[str] = []
    where = location_problem(root, nested=True)
    if where:                                       # la carpeta de usuario o la raíz del disco preparadas por error
        bad.append(where)
    m = manifest_status(root)
    if m.get("installed"):
        v = m.get("version")
        if compare_versions(v, __version__) == 1:
            bad.append(f"los agentes de este proyecto son de la versión {v} y tu kernel es la {__version__}: actualiza "
                       "el kernel con `encorelab upgrade`")
        elif v != __version__:
            bad.append(f"los agentes de este proyecto son de la versión {v} y el kernel es la {__version__}: corre "
                       "`encorelab update`")
        if m["missing"]:
            bad.append(f"faltan {len(m['missing'])} archivo(s) que EncoreLab instaló (por ejemplo {m['missing'][0]}): "
                       "corre `encorelab update`")
        if m["kept"]:
            warn.append(f"{len(m['kept'])} carpeta(s) de agente que modificaste no se renuevan con `encorelab update`: "
                        + ", ".join(m["kept"][:5]) + (" y otras" if len(m["kept"]) > 5 else ""))
        # el archivo de reglas de cada asistente tiene que traer el bloque de EncoreLab: sin él, el asistente no las lee
        for entry in dict.fromkeys(ENGINES[e]["entry"] for e in (m.get("engines") or []) if e in ENGINES and ENGINES[e]["entry"]):
            ep = root / entry
            try:
                raw, _nl = _entry_bytes(ep) if ep.is_file() else (b"", b"\n")
            except OSError as e:
                bad.append(f"{entry} no se puede leer ({e.strerror or e}), así que no sé si tiene las reglas de EncoreLab: "
                           "revisa sus permisos y corre `encorelab update`")
                continue
            if ep.is_dir():                         # por ejemplo `.clinerules/` usada como carpeta de reglas
                warn.append(f"{entry} es una carpeta y no un archivo: EncoreLab no puede dejar ahí su bloque de reglas, "
                            "así que ese asistente trabaja sin ellas")
            elif not ep.is_file():
                bad.append(f"falta {entry}, el archivo donde tu asistente lee las reglas de EncoreLab: corre `encorelab update`")
            elif raw is None:
                bad.append(f"{entry} no está guardado en UTF-8, así que no tiene las reglas de EncoreLab: guárdalo en "
                           "UTF-8 y corre `encorelab update`")
            elif _block_span(raw) is None:
                bad.append(f"{entry} no tiene completo el bloque de reglas de EncoreLab (entre `{BLOCK_BEGIN}` y "
                           f"`{BLOCK_END}`): corre `encorelab update`")
    hook = hook_status(root)
    if hook["state"] == "pendiente":
        bad.append(hook["text"])
    elif hook["state"] == "activo":                 # registrado no es lo mismo que funcionando: depende del PATH
        warn.append("el bloqueo de Claude Code llama al comando `encorelab`: funciona solo si ese comando está en el "
                    "PATH con el que se abre Claude Code. Si Claude Code no lo encuentra, no bloquea nada y no avisa. "
                    + ("Compruébalo pidiéndole a Claude Code que corra `encorelab --version`" if on_path else
                       "En el PATH de esta terminal no está: abre Claude Code desde una terminal donde "
                       "`encorelab --version` responda"))
    return {"problems": bad, "warnings": warn, "hook": {k: hook[k] for k in ("state", "missing", "entry", "text")},
            "version": m.get("version"), "installed": bool(m.get("installed"))}


def _removable(root: Path, rel: str) -> bool:
    """¿Se puede borrar este archivo anotado sin salir del proyecto ni pasar por una carpeta que la persona enlazó?"""
    p = root / rel
    if p.is_symlink():
        return False
    parts = Path(rel).parts
    for i in range(3, len(parts)):                  # la carpeta del agente (.claude/skills/<agente>) o una de más abajo
        if root.joinpath(*parts[:i]).is_symlink():
            return False
    try:
        p.resolve().relative_to(root)               # .claude o .claude/skills enlazadas hacia fuera del proyecto
    except (OSError, ValueError):
        return False
    return True


def _identity(p: Path):
    """El archivo físico detrás de una ruta, para no escribirlo dos veces; ``None`` si no existe o el disco no lo dice."""
    try:
        st = os.stat(p)
    except (OSError, ValueError):
        return None
    # de un archivo vacío no se fía: hay discos (FAT) que les dan a todos los vacíos el mismo número
    return ("archivo", st.st_dev, st.st_ino) if st.st_ino and st.st_size else None


def _real(p: Path) -> str:
    try:
        return os.path.normcase(os.path.realpath(str(p)))
    except OSError:
        return os.path.normcase(os.path.abspath(str(p)))


def _user_command_files() -> set[str]:
    """Los archivos que `encorelab setup` tiene anotados a nivel de usuario (vacío si no hay o no se pueden leer)."""
    try:
        from .. import global_setup as gs
        data = gs.load()
        if not data:
            return set()
        return {_real(Path(place["dir"]) / rel) for place in gs._places(data) for rel in place["files"]}
    except Exception:
        return set()


def uninstall(project_root: str | Path, keep_output: bool = True) -> dict:
    """Elimina solo lo registrado en el manifiesto y no modificado por la persona.

    No borra a través de enlaces, de un `.claude/settings.json` que se conserva quita solo las entradas de EncoreLab,
    y del archivo de entrada quita solo su bloque, byte a byte.
    """
    root = Path(project_root).resolve()
    st = manifest_status(root)
    if not st.get("installed"):
        return {"removed": [], "kept": [], "installed": False, "notes": []}
    removed, kept, notes = [], [], []
    linked = False
    doors = _user_command_files()                   # lo que dejó `encorelab setup`: no es de este proyecto
    shared = False
    for rel in st["intact"]:
        p = root / rel
        if doors and _real(p) in doors:             # la carpeta de usuario preparada por error: sus puertas se quedan
            kept.append(rel)
            shared = True
            continue
        if not _removable(root, rel):
            kept.append(rel)
            linked = True
            continue
        try:
            p.unlink()
            removed.append(rel)
        except OSError:
            kept.append(rel)
    kept += st["modified"]
    if shared:
        notes.append("No borré los comandos de usuario (/encorelab, /encoreauto, /encoreidea): los instaló "
                     "`encorelab setup` y sirven para todos tus proyectos. Para quitarlos: `encorelab setup --uninstall`")
    if linked:
        notes.append("No borré lo que está detrás de un enlace simbólico: esa carpeta es tuya")
    # directorios de skills vacíos
    for d in sorted({Path(r).parent for r in removed}, key=lambda x: -len(x.parts)):
        dp = root / d
        try:
            while dp != root and dp.exists() and not dp.is_symlink() and not any(dp.iterdir()):
                dp.rmdir()
                dp = dp.parent
        except OSError:
            pass
    # .claude/settings.json que se conserva (lo editó la persona o ya existía): fuera solo las entradas de EncoreLab
    sp = root / CLAUDE_SETTINGS
    if sp.is_file():
        by_hand = ("borra a mano, dentro de \"hooks\", las entradas cuyo comando empieza con `encorelab hook` "
                   "(o apunta a `check_policy.py`)")
        if not _removable(root, CLAUDE_SETTINGS):
            if _registered(_read_settings(sp)[0]):
                notes.append(f"`{CLAUDE_SETTINGS}` es un enlace o está fuera del proyecto, así que no lo toqué: {by_hand}")
        else:
            result, commands = _strip_hooks(sp)
            if result == "limpio":
                removed.append(f"{CLAUDE_SETTINGS} (solo las entradas de EncoreLab)")
                notes.append(f"De `{CLAUDE_SETTINGS}` quité solo las entradas de EncoreLab ("
                             + ", ".join(f"`{c}`" for c in commands) + "); el resto del archivo es tuyo y sigue ahí")
            elif result == "borrado":
                removed.append(CLAUDE_SETTINGS)
                kept = [k for k in kept if k != CLAUDE_SETTINGS]
            elif result == "ilegible":
                notes.append(f"`{CLAUDE_SETTINGS}` no se puede leer como JSON, así que no lo toqué: {by_hand}")
    # archivo de entrada que se conserva: se quita solo el bloque
    for entry in dict.fromkeys(e["entry"] for e in ENGINES.values() if e["entry"]):
        ep = root / entry
        if entry in removed or not ep.is_file():
            continue
        try:
            raw, _nl = _entry_bytes(ep)
        except OSError as e:
            notes.append(f"{entry} no se puede leer ({e.strerror or e}), así que no lo toqué: si tiene el bloque de "
                         f"EncoreLab, borra a mano lo que hay entre `{BLOCK_BEGIN}` y `{BLOCK_END}`")
            continue
        if raw is None:
            if BLOCK_BEGIN.encode() in ep.read_bytes():
                notes.append(f"{entry} no está guardado en UTF-8, así que no lo toqué: borra a mano lo que hay entre "
                             f"`{BLOCK_BEGIN}` y `{BLOCK_END}`")
            continue
        rest = _strip_block(raw)
        if rest is not None:                        # lo que la persona escribió antes y después queda igual
            ep.write_bytes(rest)
            removed.append(f"{entry} (solo el bloque EncoreLab)")
    edir = root / ENCORE_DIR
    if _is_user_dir(edir, ENCORE_DIR):              # carpeta de usuario preparada por error: lo de `setup` se queda
        for child in edir.iterdir():
            if child.name in USER_LEVEL:
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, ignore_errors=True)
            else:
                try:
                    child.unlink()
                except OSError:
                    pass
    else:
        shutil.rmtree(edir, ignore_errors=True)
    removed.append(ENCORE_DIR + "/")
    return {"removed": removed, "kept": kept, "installed": True, "notes": notes,
            "note": "Las carpetas de salida (_encore_*) se conservan" if keep_output else ""}
