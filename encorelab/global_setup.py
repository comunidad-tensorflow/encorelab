"""Instalación de usuario: ``encorelab setup``.

``pipx install encorelab`` solo deja el comando ``encorelab`` en la terminal. Los asistentes (Claude Code, Codex,
Gemini CLI) buscan sus comandos en carpetas de *skills*, y un paquete de Python no puede escribir ahí al instalarse:
los *wheels* no ejecutan código de instalación. Por eso ``/encorelab`` no aparecía hasta correr ``encorelab init``
dentro de cada proyecto.

``encorelab setup`` se corre **una vez por computador** y copia los comandos de entrada (``/encorelab``, ``/encoreauto``,
``/encoreidea``) a las carpetas de skills del usuario:

- ``~/.claude/skills/``   → Claude Code
- ``~/.agents/skills/``   → Codex, Gemini CLI y Antigravity

Desde ahí están disponibles en cualquier carpeta. La primera vez que se usan en un proyecto, ellos mismos lo preparan
(``encorelab init --yes``: estado, agentes del proyecto y hook). ``encorelab init`` sigue siendo por proyecto porque
ahí viven el estado del ciclo, la política de escritura y el contexto.

Reglas (las mismas del instalador de proyecto):

- Solo biblioteca estándar. Solo se copian los comandos de entrada, no los 96 agentes: una skill de usuario se carga
  en todas las sesiones y no debe llenar el menú.
- Manifiesto con SHA-256 en ``~/.encorelab/global.json``. Nunca se pisa una carpeta que no instaló EncoreLab ni una
  que la persona modificó; ``--uninstall`` borra solo lo intacto y nunca a través de un enlace. ``--force`` es la
  única forma de reemplazar una de esas carpetas, y antes guarda una copia fechada en ``~/.encorelab/respaldos/``.
- Cada carpeta se cambia de una sola vez (copia temporal y cambio de nombre) y con un candado, para que dos comandos
  a la vez o un comando cortado no dejen una puerta a medias.
- Un comando de entrada que cambió de nombre (``registry.RENAMED``: ``/encorenew`` pasó a ser ``/encoreidea``) se
  reemplaza: se instala el actual y se quita el anterior, siempre que siga como EncoreLab lo dejó. Si la persona lo
  modificó, se conserva y se avisa.
- Al subir la versión del kernel, las skills de usuario se renuevan solas (``refresh_if_stale``) en la carpeta donde
  quedaron anotadas, no en la que salga del entorno de ese comando. En Claude Code la skill de usuario gana sobre la
  del proyecto, así que no puede quedarse vieja. Si lo instalado es de un kernel más nuevo, no se toca.

Quién gana cuando la misma puerta está en la carpeta de usuario y en la del proyecto: en Claude Code, la de usuario;
en Gemini CLI, la del proyecto; Codex muestra las dos. ``encorelab doctor`` avisa cuando no son iguales.

El idioma del computador vive en su propio archivo, ``~/.encorelab/lang`` (``idioma.del_computador``), y no en
``global.json``: ese es el registro de lo instalado y se rehace en cada actualización. Ahí solo se anota en qué idioma
se copiaron los comandos (``lang``). La renovación automática usa siempre el idioma guardado en el computador, nunca
el del proyecto ni la variable ``ENCORELAB_LANG``, y renueva si cambió la versión o el idioma.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from . import idioma
from .agents.installer import (USER_LEVEL, _files, _load_manifest, _matches, _put_skill, _same_as_package, _same_path, _sha, _sweep,
                               _write_json, compare_versions, other_languages)
from .agents.registry import DOORS, RENAMED, current_name
from .idioma import constantes, texto

_K = constantes(globals(), "global_setup")

SCHEMA = "encorelab.global/1"
TARGETS = _K("TARGETS", lambda: {
    "claude": {"label": "Claude Code", "rel": (".claude", "skills"), "bins": ("claude",),
               "use": "/encorelab · /encoreauto · /encoreidea"},
    "agents": {"label": texto("global_setup.targets.agents.label"), "rel": (".agents", "skills"), "bins": ("codex", "gemini",
        "agy"),
               "use": texto("global_setup.targets.agents.use")},
})
LOCK, BACKUPS = USER_LEVEL[1], USER_LEVEL[2]     # nombres dentro de ~/.encorelab/, junto a global.json
LOCK_STALE = 120.0                               # segundos: un candado más viejo es de un proceso que ya no existe


class Busy(RuntimeError):
    """Otro comando de encorelab está instalando las puertas en este momento."""


def home() -> Path:
    """Carpeta del usuario. ``ENCORELAB_HOME`` la reemplaza (pruebas, instalaciones portátiles)."""
    return Path(os.environ.get("ENCORELAB_HOME") or Path.home()).expanduser()


def manifest_path() -> Path:
    return home() / ".encorelab" / "global.json"


def skills_dir(target: str) -> Path:
    if target == "claude" and not os.environ.get("ENCORELAB_HOME"):
        cfg = os.environ.get("CLAUDE_CONFIG_DIR")          # quien movió la configuración de Claude Code, movió sus skills
        if cfg and Path(cfg).expanduser().is_dir():
            return Path(cfg).expanduser() / "skills"
    return home().joinpath(*TARGETS[target]["rel"])


def detected(target: str) -> bool:
    return any(shutil.which(b) for b in TARGETS[target]["bins"])


def load() -> dict | None:
    try:
        data = json.loads(manifest_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("targets"), dict) else None


def _sources(agents_root: str | Path) -> dict[str, Path]:
    from .agents.registry import Registry
    by_name = {name: spec.dir for name, spec in Registry(agents_root).agents.items()}
    missing = [n for n in DOORS if n not in by_name]
    if missing:
        raise FileNotFoundError(texto("global_setup.sources.el_paquete_no_trae_los", missing=', '.join(missing)))
    return {n: by_name[n] for n in DOORS}


# ------------------------------------------------------------------ carpetas anotadas
def _stored(p: Path) -> str:
    """Cómo se anota una carpeta: ``~/…`` si está dentro de la de usuario, para que valga aunque esa cambie de ruta."""
    try:
        rel = Path(os.path.abspath(str(p))).relative_to(Path(os.path.abspath(str(home()))))
    except ValueError:
        return str(p)
    return "~/" + rel.as_posix() if rel.parts else "~"


def _located(s: str) -> Path:
    if s == "~" or s.startswith("~/"):
        return home().joinpath(*[x for x in s[2:].split("/") if x])
    return Path(s)


def _places(data: dict | None, known_only: bool = True) -> list[dict]:
    """Cada carpeta con puertas anotadas. Un destino puede tener más de una (por ejemplo, con y sin
    ``CLAUDE_CONFIG_DIR``): la primera es la principal y las demás van en ``also``."""
    out = []
    for t, info in ((data or {}).get("targets") or {}).items():
        if not isinstance(info, dict) or (known_only and t not in TARGETS):
            continue
        for rec in [info] + [x for x in (info.get("also") or []) if isinstance(x, dict)]:
            if rec.get("dir"):
                out.append({"target": t, "dir": _located(str(rec["dir"])), "files": dict(rec.get("files") or {}),
                            "kept": list(rec.get("kept") or [])})
    return out


def _record(place: dict) -> dict:
    files = place["files"]
    return {"dir": _stored(place["dir"]), "skills": sorted({k.split("/", 1)[0] for k in files}),
            "kept": sorted(place.get("kept") or []), "files": files}


# ------------------------------------------------------------------ candado
class _Lock:
    """Candado simple (un archivo creado en exclusiva) para que dos comandos no instalen las puertas a la vez.

    ``wait`` son los segundos que se espera a que lo suelten antes de rendirse con ``Busy``. Un candado más viejo que
    ``LOCK_STALE`` es de un proceso que murió y se quita. Si no se puede crear (carpeta sin permiso) se sigue sin
    él: el error de verdad saldrá al escribir.
    """

    def __init__(self, wait: float):
        self.wait, self.held = wait, False
        self.path = manifest_path().parent / LOCK

    def __enter__(self):
        deadline = time.monotonic() + self.wait
        cleaned = False
        while True:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    stale = time.time() - self.path.stat().st_mtime > LOCK_STALE
                except OSError:
                    stale = False                              # lo acaban de soltar
                if stale and not cleaned:
                    cleaned = True
                    try:
                        self.path.unlink()
                    except OSError:
                        pass
                    continue
                if time.monotonic() >= deadline:
                    raise Busy(texto("global_setup.lock.__enter__.otro_comando_de_encorelab_esta")) from None
                time.sleep(0.05)
            except OSError:
                return self
            else:
                os.write(fd, str(os.getpid()).encode("ascii"))
                os.close(fd)
                self.held = True
                return self

    def __exit__(self, *exc):
        if self.held:
            try:
                self.path.unlink()
            except OSError:
                pass
        return False


# ------------------------------------------------------------------ instalar
def _state(dest: Path, src: Path, recorded: dict[str, str], agents_root: str | Path | None = None) -> str:
    """``absent`` · ``current`` (idéntico al paquete) · ``owned`` (de EncoreLab, intacto) · ``foreign`` (no se toca).

    Es de EncoreLab una carpeta vacía (una copia que se cortó) o una en la que cada archivo coincide con la huella
    anotada o con la del paquete. Con ``agents_root`` (la carpeta de agentes de la que sale ``src``) también lo es
    la que es igual a la del paquete en otro idioma: un cambio de idioma que se cortó a la mitad se puede terminar
    o deshacer. Un enlace simbólico siempre es de la persona.
    """
    if dest.is_symlink():
        return "foreign"
    if not dest.exists():
        return "absent"
    if not dest.is_dir():
        return "foreign"
    have = {f.relative_to(dest).as_posix(): _sha(f) for f in _files(dest)}
    want = {f.relative_to(src).as_posix(): _sha(f) for f in _files(src)}
    if have == want:
        return "current"
    if all(have[rel] == want.get(rel) or _matches(dest / rel, recorded.get(f"{dest.name}/{rel}")) for rel in have):
        return "owned"
    if agents_root is not None and _same_as_package(have, other_languages(agents_root, src)):
        return "owned"
    return "foreign"


def _retirable(dest: Path, mine: dict[str, str]) -> bool:
    """¿Esta carpeta es entera de EncoreLab y nadie la tocó? Cada archivo que tiene está anotado y sigue igual."""
    if dest.is_symlink() or not dest.is_dir():
        return False
    try:
        have = [f.relative_to(dest).as_posix() for f in _files(dest)]
        return all(_matches(dest / rel, mine.get(f"{dest.name}/{rel}")) for rel in have)
    except OSError:
        return False


def retired_notes(row: dict) -> list[str]:
    """Lo que se le cuenta a la persona de las puertas que cambiaron de nombre, en una fila de ``install``."""
    out = []
    for name in row.get("retired") or []:
        now = current_name(name) if name in RENAMED else None
        out.append(texto("global_setup.retired_notes.ahora_se_llama_quite_el", name=name,
            now=now) if now else texto("global_setup.retired_notes.ya_no_viene_en_encorelab",
              name=name))
    for name in row.get("stale") or []:
        now = current_name(name) if name in RENAMED else None
        out.append((texto("global_setup.retired_notes.ahora_se_llama", name=name,
            now=now) if now else texto("global_setup.retired_notes.ya_no_viene_en_encorelab_2",
              name=name))
                   + texto("global_setup.retired_notes.pero_tu_copia_en_tiene", dir=row['dir']))
    return out


def _why_kept(dest: Path, recorded: dict[str, str]) -> str:
    if dest.is_symlink():
        return "enlace"                          # la persona la enlazó a otra carpeta
    if any(k.startswith(dest.name + "/") for k in recorded):
        return "modificada"                      # la instaló EncoreLab y la persona la cambió
    return "ajena"                               # ya existía y no la instaló EncoreLab


def _set_aside(dest: Path, target: str, stamp: str) -> str:
    """``--force``: aparta lo que hay en ``dest`` sin perderlo y devuelve la frase que dice dónde quedó.

    La copia va a ``~/.encorelab/respaldos/``, fuera de la carpeta de skills: ahí dentro el asistente la cargaría
    como una skill más. Si ``dest`` es un enlace se quita solo el enlace: la carpeta a la que apunta no se toca.
    """
    if dest.is_symlink():
        to = os.readlink(str(dest))
        dest.unlink()
        return texto("global_setup.set_aside.era_un_enlace_a_quite", to=to)
    base = manifest_path().parent / BACKUPS / stamp / target
    base.mkdir(parents=True, exist_ok=True)
    to = base / dest.name
    n = 1
    while to.exists():
        n += 1
        to = base / f"{dest.name}-{n}"
    shutil.move(str(dest), str(to))
    return texto("global_setup.set_aside.lo_que_habia_quedo_guardado", to=to)


def _install_place(place: dict, src: dict[str, Path], force: bool, stamp: str, primary: bool,
                   agents_root: str | Path | None = None) -> dict:
    t, base, recorded = place["target"], place["dir"], place["files"]
    row = {"target": t, "label": TARGETS[t]["label"], "dir": str(base), "detected": detected(t), "primary": primary,
           "installed": [], "updated": [], "current": [], "kept": [], "why": {}, "backups": [], "error": None,
           "retired": [], "stale": [], "use": TARGETS[t]["use"]}
    files: dict[str, str] = {}
    try:
        base.mkdir(parents=True, exist_ok=True)
        _sweep(base)
        for name, sdir in src.items():
            dest = base / name
            st = _state(dest, sdir, recorded, agents_root)
            if st == "foreign" and force:
                row["backups"].append(f"{name}: {_set_aside(dest, t, stamp)}")
                st = "absent"
            if st == "foreign":                      # no es nuestro o lo modificaron: no se toca
                row["kept"].append(name)
                row["why"][name] = _why_kept(dest, recorded)
                # lo que sí era nuestro sigue anotado: así `--status` y `--uninstall` lo informan como modificado
                files.update({k: v for k, v in recorded.items() if k.startswith(name + "/")})
                continue
            if st in ("absent", "owned"):
                _put_skill(sdir, dest)
            row["installed" if st == "absent" else "updated" if st == "owned" else "current"].append(name)
            for f in _files(dest):
                files[f"{name}/{f.relative_to(dest).as_posix()}"] = _sha(f)
        # puertas anotadas que el paquete ya no trae (cambiaron de nombre): fuera la que sigue intacta
        for name in sorted({k.split("/", 1)[0] for k in recorded} - set(src)):
            mine = {k: v for k, v in recorded.items() if k.startswith(name + "/")}
            dest = base / name
            if not (dest.exists() or dest.is_symlink()):
                continue                                 # ya no está: deja de constar
            if _retirable(dest, mine):
                shutil.rmtree(dest, ignore_errors=True)
            if dest.exists() or dest.is_symlink():       # la modificaron, es un enlace o no se pudo borrar
                row["stale"].append(name)
                files.update(mine)                       # sigue anotada: `--status` y `--uninstall` la informan
            else:
                row["retired"].append(name)
    except OSError as e:
        row["error"] = e.strerror or str(e)
        done = set(row["installed"] + row["updated"] + row["current"] + row["kept"])
        files.update({k: v for k, v in recorded.items() if k.split("/", 1)[0] not in done})   # lo que no se alcanzó
    place["files"], place["kept"] = files, list(row["kept"])
    return row


def install(agents_root: str | Path, targets: list[str] | None = None, force: bool = False, refresh: bool = False,
            lang: str | None = None, save_lang: bool = False, wait: float | None = None) -> dict:
    """Copia los comandos de entrada a las carpetas de skills del usuario. Idempotente.

    ``agents_root`` es la carpeta de agentes del idioma ``lang`` (sin ``lang``, el del proceso), y queda anotado en
    ``global.json`` que los comandos se copiaron en ese idioma. Con ``save_lang`` ese idioma queda además como el
    del computador (``~/.encorelab/lang``), y se guarda primero: si la copia se corta, repetir el comando la termina.

    Sin ``refresh`` (``encorelab setup``) instala en la carpeta que corresponde al entorno de este comando: esas
    filas van en ``targets``. Lo demás que ya estaba anotado (otro destino, o el mismo en otra carpeta) también se
    mantiene al día, porque la versión anotada vale para todo, y va en ``others``. Con ``refresh`` (la renovación
    automática) solo se renuevan las carpetas ya anotadas, no se crea ninguna nueva, y todas van en ``targets``.
    ``force`` reemplaza lo que no es de EncoreLab o fue modificado, guardando antes una copia fechada.
    ``wait``: segundos que se espera a otro comando que esté instalando (sin pedirlo, 0 con ``refresh`` y 15 sin él).
    Un error de permisos en una carpeta no impide instalar en las demás: queda en ``error`` de su fila.
    """
    bad = [t for t in (targets or []) if t not in TARGETS]
    if bad:
        raise ValueError(texto("global_setup.install.destino_desconocido_validos",
              bad=', '.join(bad), targets=', '.join(TARGETS)))
    src = _sources(agents_root)
    lang = idioma.normalizar(lang) or idioma.activo()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    with _Lock((0.0 if refresh else 15.0) if wait is None else wait):
        if save_lang:
            idioma.guardar_computador(lang)
        old = load() or {}
        recorded = _places(old)
        wanted = [] if refresh else list(dict.fromkeys(targets or list(TARGETS)))
        by_target: dict[str, list[dict]] = {}
        report, others, dropped = [], [], []
        for t in TARGETS:
            mine = [p for p in recorded if p["target"] == t]
            if t in wanted:
                here = skills_dir(t)
                cur = next((p for p in mine if _same_path(p["dir"], here)), None)
                if cur is None:
                    cur = {"target": t, "dir": here, "files": {}, "kept": []}
                rest = [p for p in mine if p is not cur]
                dropped += [str(p["dir"]) for p in rest if not p["dir"].is_dir()]     # esa carpeta ya no existe
                todo = [cur] + [p for p in rest if p["dir"].is_dir()]
            else:
                todo = [p for p in mine if p["dir"].is_dir()]                         # solo donde ya estaban
                by_target[t] = [p for p in mine if not p["dir"].is_dir()]             # las demás siguen anotadas
            for i, place in enumerate(todo):
                asked = t in wanted and i == 0
                row = _install_place(place, src, force, stamp, primary=asked, agents_root=agents_root)
                (report if asked or refresh else others).append(row)
            by_target[t] = todo + by_target.get(t, [])
        failed = any(r["error"] for r in report + others)
        out_targets = {t: info for t, info in (old.get("targets") or {}).items() if t not in TARGETS}
        for t, places in by_target.items():
            if places:
                out_targets[t] = {**_record(places[0]), "also": [_record(p) for p in places[1:]]}
        # si algo falló se conservan la versión y el idioma anteriores: así la renovación automática lo vuelve a intentar
        version = old.get("version") if failed and old.get("version") else __version__
        copied = _copied_in(old) if failed and old.get("version") else lang
        data = {"schema": SCHEMA, "version": version, "lang": copied,
                "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "targets": out_targets}
        mp = manifest_path()
        _write_json(mp, data)
    return {"version": __version__, "lang": lang, "manifest": str(mp), "targets": report, "others": others,
            "dropped": dropped, "ok": not failed and not any(r["kept"] for r in report + others)}


def _copied_in(data: dict | None) -> str:
    """El idioma en que ``global.json`` dice que se copiaron los comandos. Sin el campo (hasta la 1.7.0) o con uno
    que no está publicado, español."""
    return idioma.publicado((data or {}).get("lang")) or idioma.BASE


def status() -> dict:
    data = load()
    if not data:
        return {"installed": False, "manifest": str(manifest_path()),
                "targets": [{"target": t, "label": c["label"], "dir": str(skills_dir(t)), "detected": detected(t),
                             "skills": [], "use": c["use"]} for t, c in TARGETS.items()]}
    rows = []
    for p in _places(data):
        base, files = p["dir"], p["files"]
        intact = modified = missing = 0
        for rel, h in files.items():
            f = base / rel
            if not f.is_file():
                missing += 1
            elif _matches(f, h):
                intact += 1
            else:
                modified += 1
        t = p["target"]
        rows.append({"target": t, "label": TARGETS[t]["label"], "dir": str(base), "detected": detected(t),
                     "skills": sorted({k.split("/", 1)[0] for k in files}), "intact": intact, "modified": modified,
                     "missing": missing, "kept": p["kept"],
                     "not_installed": [d for d in DOORS if not any(k.startswith(d + "/") for k in files)],
                     "writable": os.access(str(base), os.W_OK) if base.is_dir() else None, "use": TARGETS[t]["use"]})
    rel = compare_versions(data.get("version"), __version__)
    return {"installed": True, "version": data.get("version"), "current": data.get("version") == __version__,
            "newer": rel == 1, "lang": _copied_in(data), "manifest": str(manifest_path()), "targets": rows}


def problems(st: dict | None = None) -> tuple[list[str], list[str]]:
    """Lo que ``doctor`` y ``setup --status`` dicen de las puertas: ``(fallas, avisos)``.

    Falla (✗): algo no está como EncoreLab lo dejó y la persona no puede usar las puertas, o no al día. Aviso (!):
    algo que la persona hizo a propósito y conviene que recuerde.
    """
    st = st or status()
    bad: list[str] = []
    warn: list[str] = []
    if not st.get("installed"):
        return bad, warn
    if st.get("newer"):
        bad.append(texto("global_setup.problems.los_comandos_de_usuario_son", version=st['version'], version2=__version__))
    elif not st.get("current"):
        bad.append(texto("global_setup.problems.los_comandos_de_usuario_son_2", version=st['version'], version2=__version__))
    for r in st["targets"]:
        where = f"{r['label']} ({r['dir']})"
        if r["not_installed"] or r["missing"]:
            what = ", ".join(r["not_installed"]) or texto("global_setup.problems.archivo_s", missing=r['missing'])
            bad.append(texto("global_setup.problems.faltan_comandos_corre_encorelab_setup", where=where, what=what)
                       + (texto("global_setup.problems.si_dice_que_no_los") if r["kept"] else ""))
        if r["writable"] is False:
            bad.append(texto("global_setup.problems.no_tengo_permiso_de_escritura", where=where))
        if r["modified"]:
            warn.append(texto("global_setup.problems.archivo_s_modificados_por_ti", where=where, modified=r['modified']))
    return bad, warn


def _inside(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base)
    except (OSError, ValueError):
        return False
    return True


def uninstall() -> dict:
    """Quita solo lo que EncoreLab instaló y sigue intacto. Lo modificado se conserva.

    No borra a través de un enlace: una puerta enlazada a otra carpeta (unos *dotfiles*, una copia del código) es de
    la persona, y todo lo que cuelga de ella se conserva.
    """
    data = load()
    forgot = idioma.borrar_computador()          # el idioma guardado en el computador también se va
    if not data:
        return {"installed": False, "removed": [], "kept": [], "lang_removed": forgot}
    removed, kept = [], []
    for p in _places(data, known_only=False):
        base = p["dir"]
        try:
            real_base = base.resolve()
        except OSError:
            continue
        names = sorted({rel.split("/", 1)[0] for rel in p["files"]})
        linked = {n for n in names if (base / n).is_symlink()}
        for rel, h in p["files"].items():
            f = base / rel
            if not (f.is_file() or f.is_symlink()):
                continue
            if rel.split("/", 1)[0] in linked or f.is_symlink() or not _inside(f, real_base):
                kept.append(str(f))
            elif _matches(f, h):
                f.unlink()
                removed.append(str(f))
            else:
                kept.append(str(f))
        for name in names:                           # carpetas que quedaron vacías
            d = base / name
            if d.is_dir() and not d.is_symlink():
                for sub in sorted((x for x in d.rglob("*") if x.is_dir() and not x.is_symlink()), key=lambda x: -len(x.parts)):
                    try:
                        sub.rmdir()
                    except OSError:
                        pass
                try:
                    d.rmdir()
                except OSError:
                    pass
    try:
        manifest_path().unlink()
    except OSError:
        pass
    return {"installed": True, "removed": removed, "kept": kept, "lang_removed": forgot}


def refresh_if_stale(agents_root: str | Path | None = None) -> dict | None:
    """Si la instalación de usuario es de una versión anterior o está en otro idioma que el del computador, la renueva.
    Nunca interrumpe el comando en curso.

    El idioma es siempre el guardado en el computador (``~/.encorelab/lang``; sin él, español): ni el del proyecto
    ni la variable ``ENCORELAB_LANG``. Los comandos salen de la carpeta de agentes de ese idioma; ``agents_root``
    solo la reemplaza en una prueba. Solo renueva hacia adelante: si lo instalado es de un kernel más nuevo, o la
    versión anotada no se puede leer, no toca nada. Si otro comando ya lo está haciendo (candado tomado), tampoco.
    """
    try:
        data = load()
        if not data:
            return None
        lang = idioma.del_computador() or idioma.BASE
        age = compare_versions(data.get("version"), __version__)
        # Un paquete exportado trae los agentes de un solo idioma. Si no es el del computador, ahí solo se renueva una
        # versión anterior, y se anota el idioma que de verdad se copió: el programa instalado lo devuelve al suyo.
        travels = not idioma.no_viaja(lang)
        if not (age == -1 or (age == 0 and travels and _copied_in(data) != lang)):
            return None
        if not any(t in TARGETS for t in data["targets"]):
            return None
        return install(agents_root or idioma.carpeta_agentes(lang), refresh=True,
                       lang=lang if travels else idioma.del_paquete())
    except Exception:
        return None


def language_hint() -> str | None:
    """Una línea para quien no ha elegido idioma en este computador: sigue en español y así se cambia.

    None si no hay nada que elegir (un solo idioma publicado) o si el computador ya tiene el suyo guardado. La
    muestran ``encorelab upgrade`` y la renovación automática: quien viene de la 1.7.0 no pierde nada ni cambia solo.
    """
    offered = [x for x in idioma.opciones() if not idioma.no_viaja(x)]       # en un paquete exportado, solo el suyo
    if len(offered) < 2 or idioma.del_computador():
        return None
    return texto("global_setup.language_hint.este_computador_sigue_en_espanol",
                 otros="|".join(x for x in offered if x != idioma.BASE))


# Con esto empieza cada aviso de la renovación automática. No se traduce: `encorelab upgrade` corre un comando de la
# versión recién instalada y reconoce sus avisos por este comienzo (también el `upgrade` de 1.7.0, que ya lo buscaba así).
NOTICE = "encorelab:"


def refresh_notice(res: dict | None) -> list[str]:
    """Lo que el comando en curso le cuenta a la persona (por stderr) sobre la renovación automática.

    Cada línea empieza con `NOTICE`, que se escribe aquí y no dentro del texto: lo que se traduce es lo que sigue.
    """
    said: list[str] = []
    rows = (res or {}).get("targets") or []
    if any(r["installed"] or r["updated"] for r in rows):
        said.append(texto("global_setup.refresh_notice.encorelab_comandos_de_usuario", version=__version__))
        hint = language_hint()                   # hay más idiomas y aquí nadie ha elegido: se dice una vez por versión
        if hint:
            said.append(hint)
    said.extend(dict.fromkeys(n for r in rows for n in retired_notes(r)))
    for r in rows:
        if r["error"]:
            said.append(texto("global_setup.refresh_notice.encorelab_no_pude_renovar_los", dir=r['dir'], error=r['error']))
        elif r["kept"]:
            said.append(texto("global_setup.refresh_notice.encorelab_no_renove_en_porque",
                  kept=', '.join(r['kept']), dir=r['dir'], kept_hint=kept_hint(r)))
    return [f"{NOTICE} {line}" for line in said]


def kept_hint(row: dict) -> str:
    """Qué hacer con las puertas que ``setup`` no tocó."""
    why = set((row.get("why") or {}).values())
    if why == {"enlace"}:
        return texto("global_setup.kept_hint.son_enlaces_a_otra_carpeta")
    return texto("global_setup.kept_hint.para_reemplazarlas_por_las_de")


def _how_to_level(mine, theirs) -> str:
    """Qué correr cuando los comandos de usuario (``mine``) y los del proyecto (``theirs``) son de otra versión."""
    if 1 in (compare_versions(mine, __version__), compare_versions(theirs, __version__)):
        return texto("global_setup.how_to_level.actualiza_el_programa")
    if theirs == __version__:
        return texto("global_setup.how_to_level.pon_al_dia_el_computador")
    if mine == __version__:
        return texto("global_setup.how_to_level.pon_al_dia_el_proyecto")
    return texto("global_setup.how_to_level.pon_al_dia_los_dos")


def differs_from_project(project_root: str | Path) -> list[str]:
    """Avisos de precedencia: puertas del proyecto que no son iguales a las de usuario (``doctor``).

    Dice por qué no son iguales y qué hacer: están en otro idioma, son de otra versión, o las dos cosas (dos avisos).
    Si no es ninguna (alguien cambió una copia), solo dice cuál manda.
    """
    root = Path(project_root)
    rules = {"claude": texto("global_setup.differs_from_project.en_claude_code_manda_la"),
             "agents": texto("global_setup.differs_from_project.codex_muestra_las_dos_y")}
    out: list[str] = []
    data = load()
    mine_lang, mine_v = _copied_in(data), (data or {}).get("version")
    manifest = _load_manifest(root) or {}
    their_lang = idioma.publicado(manifest.get("lang")) or idioma.del_proyecto(root) or idioma.BASE
    their_v = manifest.get("version")
    # un idioma sin agentes propios usa los del español: ahí el idioma no es lo que las hace distintas
    other_lang = mine_lang != their_lang and not _same_path(idioma.carpeta_agentes(mine_lang), idioma.carpeta_agentes(their_lang))
    other_version = compare_versions(mine_v, their_v) in (-1, 1)
    for p in _places(data):
        rel = "/".join(TARGETS[p["target"]]["rel"])
        diff = []
        for name in DOORS:
            mine, theirs = p["dir"] / name, root / rel / name
            if mine.is_dir() and theirs.is_dir():
                a = {f.relative_to(mine).as_posix(): _sha(f) for f in _files(mine)}
                b = {f.relative_to(theirs).as_posix(): _sha(f) for f in _files(theirs)}
                if a != b:
                    diff.append(name)
        if diff and other_lang:
            out.append(texto("global_setup.differs_from_project.estan_en_otro_idioma", diff=', '.join(diff), rel=rel,
                             dir=p['dir'], rules=rules[p['target']], mio=idioma.nombre(mine_lang),
                             suyo=idioma.nombre(their_lang), codigo_mio=mine_lang, codigo_suyo=their_lang))
        if diff and other_version:
            out.append(texto("global_setup.differs_from_project.son_de_otra_version", diff=', '.join(diff), rel=rel,
                             dir=p['dir'], rules=rules[p['target']], version_mia=mine_v, version_suya=their_v)
                       + " " + _how_to_level(mine_v, their_v))
        if diff and not other_lang and not other_version:
            out.append(texto("global_setup.differs_from_project.la_copia_de_este_proyecto",
                  diff=', '.join(diff), rel=rel, dir=p['dir'], rules=rules[p['target']]))
    return out
