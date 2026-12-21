"""Instalación de usuario: ``encorelab setup``.

``pipx install encorelab`` solo deja el comando ``encorelab`` en la terminal. Los asistentes (Claude Code, Codex,
Gemini CLI) buscan sus comandos en carpetas de *skills*, y un paquete de Python no puede escribir ahí al instalarse:
los *wheels* no ejecutan código de instalación. Por eso ``/encorelab`` no aparecía hasta correr ``encorelab init``
dentro de cada proyecto.

``encorelab setup`` se corre **una vez por equipo** y copia los comandos de entrada (``/encorelab``, ``/encoreauto``,
``/encorenew``) a las carpetas de skills del usuario:

- ``~/.claude/skills/``   → Claude Code
- ``~/.agents/skills/``   → Codex, Gemini CLI y Antigravity

Desde ahí están disponibles en cualquier carpeta. La primera vez que se usan en un proyecto, ellos mismos lo preparan
(``encorelab init --yes``: estado, agentes del proyecto y hook). ``encorelab init`` sigue siendo por proyecto porque
ahí viven el estado del ciclo, la política de escritura y el contexto.

Reglas (las mismas del instalador de proyecto):

- Solo biblioteca estándar. Solo se copian los comandos de entrada, no los 96 agentes: una skill de usuario se carga
  en todas las sesiones y no debe llenar el menú.
- Manifiesto con SHA-256 en ``~/.encorelab/global.json``. Nunca se pisa una carpeta que no instaló EncoreLab ni una
  que la persona modificó; ``--uninstall`` borra solo lo intacto.
- Al cambiar la versión del kernel, las skills de usuario se renuevan solas (``refresh_if_stale``): en Claude Code la
  skill de usuario gana sobre la del proyecto, así que no puede quedarse vieja.
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .agents.installer import _matches, _sha

SCHEMA = "encorelab.global/1"
DOORS = ("encorelab", "encoreauto", "encorenew")
TARGETS = {
    "claude": {"label": "Claude Code", "rel": (".claude", "skills"), "bins": ("claude",),
               "use": "/encorelab · /encoreauto · /encorenew"},
    "agents": {"label": "Codex, Gemini CLI y Antigravity", "rel": (".agents", "skills"), "bins": ("codex", "gemini", "agy"),
               "use": "$encorelab en Codex · /encorelab en Gemini CLI y Antigravity"},
}
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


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


def _files(d: Path) -> list[Path]:
    return sorted(f for f in d.rglob("*") if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts)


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
        raise FileNotFoundError(f"el paquete no trae los comandos de entrada: {', '.join(missing)}")
    return {n: by_name[n] for n in DOORS}


def _state(dest: Path, src: Path, recorded: dict[str, str]) -> str:
    """``absent`` · ``current`` (idéntico al paquete) · ``owned`` (instalado por EncoreLab, intacto) · ``foreign``."""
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
    if have and all(_matches(dest / rel, recorded.get(f"{dest.name}/{rel}")) for rel in have):
        return "owned"
    return "foreign"


def install(agents_root: str | Path, targets: list[str] | None = None) -> dict:
    """Copia los comandos de entrada a las carpetas de skills del usuario. Idempotente."""
    bad = [t for t in (targets or []) if t not in TARGETS]
    if bad:
        raise ValueError(f"destino desconocido: {', '.join(bad)}. Válidos: {', '.join(TARGETS)}")
    old = load() or {}
    wanted = list(dict.fromkeys(targets or list(TARGETS)))
    src = _sources(agents_root)
    out_targets: dict[str, dict] = dict(old.get("targets") or {})
    report = []
    for t in wanted:
        base = skills_dir(t)
        prev = out_targets.get(t) or {}
        recorded: dict[str, str] = dict(prev.get("files") or {}) if prev.get("dir") == str(base) else {}
        files: dict[str, str] = {}
        row = {"target": t, "label": TARGETS[t]["label"], "dir": str(base), "detected": detected(t),
               "installed": [], "updated": [], "kept": [], "use": TARGETS[t]["use"]}
        base.mkdir(parents=True, exist_ok=True)
        for name, sdir in src.items():
            dest = base / name
            st = _state(dest, sdir, recorded)
            if st == "foreign":                      # no es nuestro o lo modificaron: no se toca
                row["kept"].append(name)
                # lo que sí era nuestro sigue anotado: así `--status` y `--uninstall` lo informan como modificado
                files.update({k: v for k, v in recorded.items() if k.startswith(name + "/")})
                continue
            if st == "owned":
                shutil.rmtree(dest)
            if st in ("absent", "owned"):
                shutil.copytree(sdir, dest, ignore=IGNORE)
                row["installed" if st == "absent" else "updated"].append(name)
            for f in _files(dest):
                files[f"{name}/{f.relative_to(dest).as_posix()}"] = _sha(f)
        out_targets[t] = {"dir": str(base), "skills": sorted({k.split("/", 1)[0] for k in files}), "files": files}
        report.append(row)
    data = {"schema": SCHEMA, "version": __version__,
            "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "targets": out_targets}
    mp = manifest_path()
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"version": __version__, "manifest": str(mp), "targets": report}


def status() -> dict:
    data = load()
    if not data:
        return {"installed": False, "manifest": str(manifest_path()),
                "targets": [{"target": t, "label": c["label"], "dir": str(skills_dir(t)), "detected": detected(t),
                             "skills": [], "use": c["use"]} for t, c in TARGETS.items()]}
    rows = []
    for t, info in data["targets"].items():
        if t not in TARGETS:
            continue
        base = Path(info.get("dir") or skills_dir(t))
        intact = modified = missing = 0
        for rel, h in (info.get("files") or {}).items():
            f = base / rel
            if not f.is_file():
                missing += 1
            elif _matches(f, h):
                intact += 1
            else:
                modified += 1
        rows.append({"target": t, "label": TARGETS[t]["label"], "dir": str(base), "detected": detected(t),
                     "skills": info.get("skills") or [], "intact": intact, "modified": modified, "missing": missing,
                     "use": TARGETS[t]["use"]})
    return {"installed": True, "version": data.get("version"), "current": data.get("version") == __version__,
            "manifest": str(manifest_path()), "targets": rows}


def uninstall() -> dict:
    """Quita solo lo que EncoreLab instaló y sigue intacto. Lo modificado se conserva."""
    data = load()
    if not data:
        return {"installed": False, "removed": [], "kept": []}
    removed, kept = [], []
    for t, info in data["targets"].items():
        base = Path(info.get("dir") or "")
        if not info.get("dir"):
            continue
        for rel, h in (info.get("files") or {}).items():
            f = base / rel
            if f.is_file() and not f.is_symlink():
                if _matches(f, h):
                    f.unlink()
                    removed.append(str(f))
                else:
                    kept.append(str(f))
        for name in info.get("skills") or []:        # carpetas que quedaron vacías
            d = base / name
            if d.is_dir() and not d.is_symlink():
                for sub in sorted((x for x in d.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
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
    return {"installed": True, "removed": removed, "kept": kept}


def refresh_if_stale(agents_root: str | Path) -> dict | None:
    """Si hay instalación de usuario de otra versión, la renueva. Nunca interrumpe el comando que se está corriendo."""
    try:
        data = load()
        if not data or data.get("version") == __version__:
            return None
        targets = [t for t in data["targets"] if t in TARGETS]
        return install(agents_root, targets) if targets else None
    except Exception:
        return None
