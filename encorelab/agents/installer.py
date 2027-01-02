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
- Una carpeta de agentes que no existe, está vacía, no trae las tres puertas de entrada o es la de un idioma al que le
  faltan agentes del español es un error (``CatalogueError``): no se instala, no se pone al día y no se retira nada
  desde ahí (``catalogue_problem``). Un agente cuenta como retirado solo si tampoco está en el catálogo en español.
- El proyecto tiene un idioma (``lang`` en ``state.json``; sin el campo, español). Quien llama pasa la carpeta de
  agentes de ese idioma (``idioma.carpeta_agentes``). Las reglas del asistente se escriben en él, empiezan con la
  regla del idioma en que se le responde a la persona (``language_rule``, que sale de ``chat_language``) y se rehacen
  si ese campo cambia (``refresh_rules``). El manifiesto anota el idioma: si ``state.json`` se daña, sale de ahí.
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
from .. import idioma
from ..idioma import BASE, carpeta_agentes, plantilla, texto

MANIFEST = f"{ENCORE_DIR}/manifest.json"
PACKAGE_SKILLS = carpeta_agentes(BASE)      # el catálogo que trae este paquete: locales/es/skills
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
# desinstalar ese proyecto no se lo lleva. `lang` es el idioma del computador (`idioma.ARCHIVO`).
USER_LEVEL = ("global.json", ".lock", "respaldos", idioma.ARCHIVO)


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
    return (texto("agents_installer.newer_message.este_proyecto_es_de_la", installed=installed, version=__version__))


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
    where = texto("agents_installer.location_problem.abre_tu_asistente_o_la")
    if root.parent == root:
        return texto("agents_installer.location_problem.es_la_raiz_del_disco", root=root, where=where)
    undo = (texto("agents_installer.location_problem.si_la_preparaste_por_error")) if (root / ENCORE_DIR / "state.json").is_file() else ""
    for h in user_homes():
        if _same_path(root, h):
            return (texto("agents_installer.location_problem.es_tu_carpeta_de_usuario", root=root, where=where, undo=undo))
        if _contains(root, h):
            return texto("agents_installer.location_problem.contiene_tu_carpeta_de_usuario",
                  root=root, h=h, where=where, undo=undo)
    if not nested and not (root / ENCORE_DIR / "state.json").is_file():
        outer = enclosing_project(root)
        if outer is not None:
            return (texto("agents_installer.location_problem.esta_carpeta_esta_dentro_del", outer=outer))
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


def other_languages(agents_root: str | Path, src: Path) -> list[Path]:
    """La misma carpeta de agente en los demás idiomas del paquete: misma ruta dentro de ``skills/``.

    ``agents_root`` es la carpeta de agentes de la que sale ``src``. Vacío si ``src`` no está dentro de ella o si
    ningún otro idioma trae ese agente.
    """
    try:
        rel = Path(src).resolve().relative_to(Path(agents_root).resolve())
    except (OSError, ValueError):
        return []
    out: list[Path] = []
    for code in idioma.existentes():
        base = idioma.carpeta_skills(code)          # un idioma sin agentes propios usa los del español
        if (base / rel).is_dir() and not _same_path(base, Path(agents_root)) and base / rel not in out:
            out.append(base / rel)
    return out


def _same_as_package(have: dict[str, str], copies) -> bool:
    """¿Lo que hay en una carpeta es, archivo por archivo, una de esas copias del paquete?"""
    return any(have == {f.relative_to(c).as_posix(): _sha(f) for f in _files(c)} for c in copies)


def _dir_state(root: Path, dest: Path, src: Path, old_files: dict[str, str], agents_root: str | Path | None = None) -> str:
    """``current``: idéntico al del paquete · ``owned``: es de EncoreLab y nadie lo tocó · ``foreign``: no se toca.

    Es de EncoreLab una carpeta vacía (una copia que se cortó) o una en la que cada archivo coincide con la huella
    anotada o con la del paquete. Un solo archivo distinto, o uno que EncoreLab no puso, la hace de la persona.
    Con ``agents_root`` (la carpeta de agentes de la que sale ``src``) también es de EncoreLab la que es igual a la
    del paquete en otro idioma: un cambio de idioma que se cortó a la mitad se puede terminar o deshacer.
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
    if agents_root is not None and _same_as_package(have, other_languages(agents_root, src)):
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
           "text": texto("agents_installer.hook_state.el_bloqueo_de_claude_code")}
    if not missing:
        return out
    if not uses_claude:
        return {**out, "state": "no_aplica", "missing": [], "outdated": False,
                "text": texto("agents_installer.hook_state.este_proyecto_no_usa_claude")}
    if not wanted and not have:
        return {**out, "state": "no_aplica", "missing": [], "outdated": False,
                "text": texto("agents_installer.hook_state.este_proyecto_se_preparo_sin")}
    paste = json.dumps(missing, ensure_ascii=False)
    mine = exists and (_matches(sp, recorded) or (doc is not None and doc in known_hook_settings()))
    locked = any(x["name"] == "policy" for x in have.get("PreToolUse", []))
    head = (texto("agents_installer.hook_state.al_bloqueo_de_claude_code", missing=", ".join(sorted(missing))) if locked
            else texto("agents_installer.hook_state.el_bloqueo_de_claude_code_2"))
    opt_out = texto("agents_installer.hook_state.si_no_quieres_el_bloqueo")
    if not exists:
        text = texto("agents_installer.hook_state.falta_claude_settings_json_para", head=head, opt_out=opt_out)
    elif mine:
        text = texto("agents_installer.hook_state.claude_settings_json_es_de", head=head)
    elif doc is None:
        text = (texto("agents_installer.hook_state.claude_settings_json_no_se", head=head, paste=paste))
    elif have:
        text = (texto("agents_installer.hook_state.claude_settings_json_tiene_el", head=head, paste=paste))
    else:
        text = (texto("agents_installer.hook_state.claude_settings_json_ya_existia", head=head, paste=paste,
            opt_out=opt_out))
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


def chat_language_name(chat_language) -> str:
    """Cómo se nombra, dentro de una frase del idioma activo, el idioma en que el asistente le responde a la persona.

    ``chat_language`` es el campo del estado: un código (`es`, `en`, `pt`) o lo que la persona haya escrito. Español,
    inglés y portugués tienen su nombre en cada idioma; cualquier otro se muestra tal cual. Vacío cuenta como español.
    """
    code = idioma.conocido(chat_language) or (BASE if not str(chat_language or "").strip() else None)
    if code == "es":
        return texto("agents_installer.chat_language_name.es")
    if code == "en":
        return texto("agents_installer.chat_language_name.en")
    if code == "pt":
        return texto("agents_installer.chat_language_name.pt")
    return " ".join(str(chat_language).split())


def language_rule(chat_language) -> str:
    """La regla del idioma en que se le responde a la persona, en una línea. Sale de ``chat_language``.

    Con ella empiezan las reglas del asistente (``policy_block``) y es la misma que muestra ``encorelab resume``.
    """
    return texto("agents_installer.language_rule.regla", idioma=chat_language_name(chat_language))


def policy_block(output_folder: str, forward_folder: str, slash: bool, chat_language=None) -> str:
    cmd = "/encorelab" if slash else "encorelab"
    folders = ", ".join(f"`{f}/`" for f in (ENCORE_DIR, output_folder, forward_folder, DEFAULT_NEXT, "_encore_docs", "_encore_bugs", "_encore_refactor"))
    p = "/" if slash else ""
    return plantilla("reglas.md",
          block_begin=BLOCK_BEGIN, regla_idioma=language_rule(chat_language), cmd=cmd, encore_dir=ENCORE_DIR,
          output_folder=output_folder, p=p, folders=folders, block_end=BLOCK_END)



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
        notes.append((texto("agents_installer.retired_notes.ahora_se_llama_quite_el",
              slash=slash, name=r['name'], now=r['now']) if r["now"] else
                      texto("agents_installer.retired_notes.ya_no_viene_en_encorelab", name=r['name'])) + f" ({where})")
    for r in kept:
        notes.append((texto("agents_installer.retired_notes.ahora_se_llama", slash=slash, name=r['name'],
            now=r['now']) if r["now"] else
                      texto("agents_installer.retired_notes.ya_no_viene_en_encorelab_2",
                          name=r['name'])) + texto("agents_installer.retired_notes.pero_tiene_cambios_tuyos_o",
                            dir=r['dir']))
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
    skill = Path(__file__).resolve().parents[3]     # <skill>/scripts/encorelab/agents/installer.py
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
        return (texto("agents_installer.catalogue_problem.este_proyecto_tiene_agentes_instalados"))
    return problem


def _language_problem(root: Path, reg: Registry, old: dict | None) -> str | None:
    """Por qué estos agentes dejarían el proyecto en otro idioma. None: no lo harían.

    Un paquete exportado trae los agentes de un solo idioma. Sobre un proyecto que está en otro, ponerlos al día los
    cambiaría de idioma sin que nadie lo pidiera, y en uno que todavía no tiene agentes (``init --bare``) quedarían en
    otro que el suyo: cambiarlo lo hace ``encorelab lang``. El paquete para claude.ai no trae agentes que copiar, y una
    carpeta pasada con ``--agents-root`` la eligió la persona: ninguno de los dos se mira.
    """
    lang = idioma.del_proyecto(root)
    if not lang or not idioma.no_viaja(lang) or reg.problem():
        return None
    if not _same_path(reg.root, carpeta_agentes(lang)):
        return None
    package = idioma.del_paquete()
    data = {"suyo": idioma.nombre(lang), "paquete": idioma.nombre(package), "codigo": package}
    if _installed_agents((old or {}).get("files")):
        return texto("agents_installer.language_problem.el_idioma_no_viaja", **data)
    return texto("agents_installer.language_problem.quedarian_en_otro_idioma", **data)


def catalogue_problem(project_root: str | Path, agents_root: str | Path) -> str | None:
    """Lo mismo que frenaría a ``install`` y a ``update``, para preguntarlo antes de empezar (``encorelab init``)."""
    root, reg = Path(project_root).resolve(), Registry(agents_root)
    old = _load_manifest(root)
    return _catalogue_problem(reg, old) or _language_problem(root, reg, old)


def update_problem(project_root: str | Path, agents_root: str | Path) -> str | None:
    """Por qué este programa no puede poner al día el proyecto desde esa carpeta de agentes. None: puede.

    El proyecto es de una versión más nueva, o la carpeta no sirve (``catalogue_problem``). No toca nada: lo pregunta
    ``encorelab lang`` antes de guardar el idioma nuevo.
    """
    root = Path(project_root).resolve()
    old = _load_manifest(root)
    before = (old or {}).get("version")
    if not before:                                  # sin agentes instalados (`init --bare`) lo dice el estado
        before = _state_json(root).get("version")
    if compare_versions(before, __version__) == 1:
        return newer_message(before)
    return _catalogue_problem(Registry(agents_root), old)


def install(project_root: str | Path, agents_root: str | Path, engines: list[str], buckets: tuple[str, ...] = ("core", "extended", "vendored"),
            project: str = "", user: str = "", chat_language: str | None = None, doc_language: str | None = None,
            output_folder: str = DEFAULT_OUTPUT, forward_folder: str = DEFAULT_FORWARD, merge_entry: bool = True,
            only: list[str] | None = None, claude_hook: bool | None = None, refresh: bool = False,
            selections: list[dict] | None = None, also: dict | None = None, lang: str | None = None) -> dict:
    """Instala los agentes en el proyecto y deja anotado qué instaló.

    ``refresh``: además de instalar lo que falta, reemplaza lo que EncoreLab instaló antes y sigue intacto.
    ``claude_hook``: True pide el bloqueo de Claude Code, False lo descarta y None deja lo que estaba anotado.
    ``selections`` y ``also`` los pasa ``update``: todo lo instalado en llamadas anteriores, no solo en la última.
    Con una carpeta de agentes vacía o sin las puertas de entrada lanza ``CatalogueError`` antes de tocar nada.

    El idioma: un proyecto ya preparado conserva el suyo y aquí no se cambia. ``lang``, ``chat_language`` y
    ``doc_language`` valen solo para el proyecto que todavía no tiene ``state.json``: sin ``lang``, el idioma del
    proceso; los otros dos parten iguales a él. ``agents_root`` es la carpeta de agentes de ese idioma: la elige
    quien llama. Las reglas del asistente se escriben en el idioma del proyecto y el manifiesto lo anota.
    """
    root = Path(project_root).resolve()
    reg = Registry(agents_root)
    old = _load_manifest(root)
    problem = _catalogue_problem(reg, old) or _language_problem(root, reg, old)
    if problem:
        raise CatalogueError(problem)
    lang = idioma.del_proyecto(root) or idioma.normalizar(lang) or idioma.activo()
    # el idioma en que se le responde a la persona: el que ya dice el estado; en un proyecto nuevo, el pedido
    chat = (_state_json(root).get("chat_language") if (root / ENCORE_DIR / "state.json").exists() else chat_language) or lang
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
            state = _dir_state(root, dest, a.dir, old_files, reg.root)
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
        # un agente está retirado si tampoco lo trae el catálogo en español, que es el que dice cuáles existen
        retired, stuck = _retire(root, old_files, {a.name for r in (reg, reg.original()) for a in r.installable()})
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
        block = idioma.en_idioma(lang, lambda: policy_block(output_folder, forward_folder, cfg["slash"], chat))
        if not (ep.exists() or ep.is_symlink()):
            ep.parent.mkdir(parents=True, exist_ok=True)
            imports = entry == "CLAUDE.md" and _persons_agents_md(root, old_files, manifest)
            ep.write_text((AGENTS_IMPORT + "\n\n" if imports else "") + block, encoding="utf-8")
            manifest[entry] = _sha(ep)
            created.append(entry)
            if imports:
                notes.append(texto("agents_installer.install.claude_md_empieza_con_agents"))
            continue
        try:
            raw, nl = _entry_bytes(ep)
        except OSError as e:                        # una carpeta con ese nombre, un enlace roto, sin permiso de lectura
            done_entries.discard(_real(ep))         # lo que no se pudo leer no le quita su archivo a otro asistente
            skipped.append(entry)
            if ep.is_dir():                         # una carpeta de reglas de la persona: no hay nada que resolver
                notes.append(texto("agents_installer.install.es_una_carpeta_y_no", entry=entry))
            else:
                stale = True
                notes.append(texto("agents_installer.install.no_se_puede_leer_como", entry=entry, dato=e.strerror or e))
            continue
        if raw is None:
            stale = True
            skipped.append(entry)
            notes.append(texto("agents_installer.install.no_esta_guardado_en_utf", entry=entry))
            continue
        if not _has_block_begin(raw):
            if merge_entry:
                if raw.endswith(b"\r") and b"\n" in raw:
                    # el CR suelto del final se une al salto que se agrega antes del bloque: el bloque va desde ya
                    # en CRLF. Solo al agregarlo: un archivo que ya tiene su bloque en LF no se reescribe por esto.
                    nl = b"\r\n"
                _append_block(ep, nl, block)
                skipped.append(texto("agents_installer.install.bloque_anadido_al_final_archivo", entry=entry))
            else:
                skipped.append(entry)
            continue
        if _block_span(raw) is None:                # la marca de inicio está, la de cierre no: no se adivina dónde acaba
            stale = True
            skipped.append(entry)
            notes.append(texto("agents_installer.install.tiene_la_linea_pero_no",
                  entry=entry, block_begin=BLOCK_BEGIN, block_end=BLOCK_END))
            continue
        if not refresh:
            skipped.append(entry)
            continue
        was_mine = _matches(ep, old_files.get(entry))          # el archivo entero lo creó EncoreLab y nadie lo tocó
        if was_mine and entry == "CLAUDE.md" and AGENTS_IMPORT.encode() not in raw and _persons_agents_md(root, old_files, manifest):
            ep.write_bytes(AGENTS_IMPORT.encode() + nl + nl + _block_bytes(block, nl) + nl)
            manifest[entry] = _sha(ep)
            updated.append(texto("agents_installer.install.ahora_importa_agents_md", entry=entry))
            notes.append(texto("agents_installer.install.claude_md_ahora_empieza_con"))
        elif _replace_block(ep, raw, nl, block):
            updated.append(texto("agents_installer.install.bloque_encorelab", entry=entry))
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
                                      forward_folder=forward_folder, engines=engines, lang=lang)
        sm.save()
        created.append(f"{ENCORE_DIR}/state.json")
    else:
        try:
            sm = StateMachine(root)
        except ValueError:
            notes.append(texto("agents_installer.install.state_json_no_se_puede", encore_dir=ENCORE_DIR))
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
            notes.append(texto("agents_installer.install.claude_de_esta_carpeta_es"))
        elif not (sp.exists() or sp.is_symlink()):
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(text, encoding="utf-8")
            manifest[CLAUDE_SETTINGS] = _sha(sp)
            created.append(CLAUDE_SETTINGS)
            notes.append(texto("agents_installer.install.bloqueo_de_claude_code_activado"))
        else:
            doc, _raw = _read_settings(sp)
            # es de EncoreLab si coincide con la huella anotada o si su contenido es una plantilla que EncoreLab escribió
            mine = _matches(sp, old_files.get(CLAUDE_SETTINGS)) or (doc is not None and doc in known_hook_settings())
            if doc == template:
                if mine:
                    manifest[CLAUDE_SETTINGS] = _sha(sp)
                notes.append(texto("agents_installer.install.el_bloqueo_de_claude_code"))
            elif refresh and mine:
                sp.write_text(text, encoding="utf-8")
                manifest[CLAUDE_SETTINGS] = _sha(sp)
                updated.append(CLAUDE_SETTINGS)
                notes.append(texto("agents_installer.install.bloqueo_de_claude_code_actualizado"))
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
        "lang": lang,                               # el idioma en que se copiaron los agentes y las reglas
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
                "notes": [texto("agents_installer.update.este_proyecto_no_tiene_agentes", manifest=MANIFEST)]}
    before = old.get("version")
    if compare_versions(before, __version__) == 1 and not downgrade:
        return {"installed": True, "newer": True, "from": before, "to": __version__, **empty,
                "notes": [newer_message(before)]}
    reg = Registry(agents_root)
    problem = _catalogue_problem(reg, old) or _language_problem(root, reg, old)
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
        extra.append(texto("agents_installer.update.este_proyecto_no_usa_claude"))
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
        extra.append(texto("agents_installer.update.quedo_anotado_que_no_quieres"))
    res["notes"] = res.get("notes", []) + extra
    return {"installed": True, "from": before, "to": __version__, **res}


def refresh_rules(project_root: str | Path) -> list[str]:
    """Rehace el bloque de EncoreLab en los archivos de reglas del proyecto (``CLAUDE.md``, ``AGENTS.md``…).

    Para cuando cambia ``chat_language``: las reglas empiezan con la regla de ese idioma y no pueden decir otra cosa
    que el estado. Solo toca el bloque de EncoreLab de los archivos que ya lo tienen, byte a byte como ``install``;
    no crea archivos, no copia agentes y no cambia la versión anotada. Devuelve los archivos que cambió. Sin agentes
    instalados no hay reglas que rehacer.
    """
    root = Path(project_root).resolve()
    old = _load_manifest(root)
    if not old:
        return []
    state = _state_json(root)
    lang = idioma.del_proyecto(root) or BASE
    files = dict(old.get("files") or {})
    engines = [e for e in dict.fromkeys([*(old.get("engines") or []), *(state.get("engines") or [])]) if e in ENGINES]
    changed: list[str] = []
    done: set = set()
    for eng in engines:
        cfg = ENGINES[eng]
        entry = cfg["entry"]
        if not entry:
            continue
        ep = root / entry
        same = {entry, _real(ep), _identity(ep)} - {None}       # el mismo archivo por otro nombre: manda el primero
        if same & done:
            continue
        done |= same
        try:
            raw, nl = _entry_bytes(ep) if ep.is_file() else (None, None)
        except OSError:
            continue
        if raw is None:                                         # no está o no es UTF-8
            continue
        block = idioma.en_idioma(lang, lambda: policy_block(state.get("output_folder") or DEFAULT_OUTPUT,
            state.get("forward_folder") or DEFAULT_FORWARD, cfg["slash"], state.get("chat_language") or lang))
        was_mine = _matches(ep, files.get(entry))               # el archivo entero es de EncoreLab y nadie lo tocó
        if _replace_block(ep, raw, nl, block):                  # sin el bloque completo no cambia nada
            changed.append(entry)
            if was_mine:
                files[entry] = _sha(ep)
    if changed and files != old.get("files"):
        _write_json(root / MANIFEST, {**old, "files": files})
    return changed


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
    # `lang`: en qué idioma se copiaron los agentes y las reglas. Sin anotar (hasta la 1.7.0), español
    return {"installed": True, "version": m.get("version"), "lang": idioma.normalizar(m.get("lang")) or BASE,
            "engines": m.get("engines"), "agents": m.get("agents"), "kept": m.get("kept") or [], **status}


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
            bad.append(texto("agents_installer.project_checkup.los_agentes_de_este_proyecto", v=v, version=__version__))
        elif v != __version__:
            bad.append(texto("agents_installer.project_checkup.los_agentes_de_este_proyecto_2", v=v, version=__version__))
        lang, says = idioma.anotado_en(root)
        copied = m["lang"]
        if says == "estado" and copied != lang:     # `encorelab lang` guarda el idioma antes de copiar, y se cortó ahí
            bad.append(texto("agents_installer.project_checkup.cambio_de_idioma_a_medias",
                             nombre=idioma.nombre(lang), antes=idioma.nombre(copied), codigo=lang))
        if m["missing"]:
            bad.append(texto("agents_installer.project_checkup.faltan_archivo_s_que_encorelab",
                  n_missing=len(m['missing']), missing=m['missing'][0]))
        if m["kept"]:
            warn.append(texto("agents_installer.project_checkup.carpeta_s_de_agente_que", n_kept=len(m['kept']))
                        + ", ".join(m["kept"][:5]) + (texto("agents_installer.project_checkup.y_otras") if len(m["kept"]) > 5 else ""))
        # el archivo de reglas de cada asistente tiene que traer el bloque de EncoreLab: sin él, el asistente no las lee
        for entry in dict.fromkeys(ENGINES[e]["entry"] for e in (m.get("engines") or []) if e in ENGINES and ENGINES[e]["entry"]):
            ep = root / entry
            try:
                raw, _nl = _entry_bytes(ep) if ep.is_file() else (b"", b"\n")
            except OSError as e:
                bad.append(texto("agents_installer.project_checkup.no_se_puede_leer_asi", entry=entry, dato=e.strerror or e))
                continue
            if ep.is_dir():                         # por ejemplo `.clinerules/` usada como carpeta de reglas
                warn.append(texto("agents_installer.project_checkup.es_una_carpeta_y_no", entry=entry))
            elif not ep.is_file():
                bad.append(texto("agents_installer.project_checkup.falta_el_archivo_donde_tu", entry=entry))
            elif raw is None:
                bad.append(texto("agents_installer.project_checkup.no_esta_guardado_en_utf", entry=entry))
            elif _block_span(raw) is None:
                bad.append(texto("agents_installer.project_checkup.no_tiene_completo_el_bloque",
                      entry=entry, block_begin=BLOCK_BEGIN, block_end=BLOCK_END))
    hook = hook_status(root)
    if hook["state"] == "pendiente":
        bad.append(hook["text"])
    elif hook["state"] == "activo":                 # registrado no es lo mismo que funcionando: depende del PATH
        warn.append(texto("agents_installer.project_checkup.el_bloqueo_de_claude_code")
                    + (texto("agents_installer.project_checkup.compruebalo_pidiendole_a_claude_code") if on_path else
                       texto("agents_installer.project_checkup.en_el_path_de_esta")))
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
        notes.append(texto("agents_installer.uninstall.no_borre_los_comandos_de"))
    if linked:
        notes.append(texto("agents_installer.uninstall.no_borre_lo_que_esta"))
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
        by_hand = (texto("agents_installer.uninstall.borra_a_mano_dentro_de"))
        if not _removable(root, CLAUDE_SETTINGS):
            if _registered(_read_settings(sp)[0]):
                notes.append(texto("agents_installer.uninstall.es_un_enlace_o_esta",
                      claude_settings=CLAUDE_SETTINGS, by_hand=by_hand))
        else:
            result, commands = _strip_hooks(sp)
            if result == "limpio":
                removed.append(texto("agents_installer.uninstall.solo_las_entradas_de_encorelab",
                      claude_settings=CLAUDE_SETTINGS))
                notes.append(texto("agents_installer.uninstall.de_quite_solo_las_entradas", claude_settings=CLAUDE_SETTINGS)
                             + ", ".join(f"`{c}`" for c in commands) + texto("agents_installer.uninstall.el_resto_del_archivo_es"))
            elif result == "borrado":
                removed.append(CLAUDE_SETTINGS)
                kept = [k for k in kept if k != CLAUDE_SETTINGS]
            elif result == "ilegible":
                notes.append(texto("agents_installer.uninstall.no_se_puede_leer_como",
                      claude_settings=CLAUDE_SETTINGS, by_hand=by_hand))
    # archivo de entrada que se conserva: se quita solo el bloque
    for entry in dict.fromkeys(e["entry"] for e in ENGINES.values() if e["entry"]):
        ep = root / entry
        if entry in removed or not ep.is_file():
            continue
        try:
            raw, _nl = _entry_bytes(ep)
        except OSError as e:
            notes.append(texto("agents_installer.uninstall.no_se_puede_leer_asi",
                  entry=entry, dato=e.strerror or e, block_begin=BLOCK_BEGIN, block_end=BLOCK_END))
            continue
        if raw is None:
            if BLOCK_BEGIN.encode() in ep.read_bytes():
                notes.append(texto("agents_installer.uninstall.no_esta_guardado_en_utf",
                      entry=entry, block_begin=BLOCK_BEGIN, block_end=BLOCK_END))
            continue
        rest = _strip_block(raw)
        if rest is not None:                        # lo que la persona escribió antes y después queda igual
            ep.write_bytes(rest)
            removed.append(texto("agents_installer.uninstall.solo_el_bloque_encorelab", entry=entry))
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
            "note": texto("agents_installer.uninstall.las_carpetas_de_salida_encore") if keep_output else ""}
