"""``encorelab upgrade``: revisa si hay una versión nueva del programa y la instala.

Actualiza el programa (una vez por computador). Los agentes de cada proyecto los pone al día ``encorelab update``.

El kernel no se reemplaza a sí mismo por su cuenta: le pide el trabajo a quien lo instaló (pipx o uv), y al terminar
le pregunta su versión a un proceso nuevo, porque el que está corriendo sigue siendo el anterior. Si no lo instaló
ninguno de los dos, o en Windows, donde un programa en uso no se puede reemplazar, muestra el comando exacto.

La única salida a internet del kernel es esta: una consulta a PyPI por el nombre del paquete, sin datos del proyecto
ni de la persona, y solo cuando ella corre el comando.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shlex
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from . import __version__
from .agents.installer import compare_versions

PACKAGE = "encorelab"
INDEX_URL = f"https://pypi.org/pypi/{PACKAGE}/json"
RELEASES_URL = "https://github.com/comunidad-tensorflow/encorelab/releases"
TIMEOUT = 15                                       # segundos para la consulta a PyPI
SYSTEM_CA = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")


class UpgradeError(Exception):
    """No se pudo saber si hay una versión nueva. El mensaje ya viene listo para la persona."""


# ------------------------------------------------------------------ qué versión hay
def _context() -> ssl.SSLContext:
    """Contexto TLS que siempre verifica. El Python de python.org en macOS llega sin certificados raíz hasta que se
    corre «Install Certificates.command»: en ese caso se usan los del sistema operativo."""
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats().get("x509_ca"):
        for bundle in SYSTEM_CA:
            if os.path.isfile(bundle):
                try:
                    ctx.load_verify_locations(cafile=bundle)
                    break
                except (OSError, ssl.SSLError):
                    continue
    return ctx


def _fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": PACKAGE, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_context()) as r:      # nosec: URL fija, https
        return r.read()


def _why(e: BaseException) -> str:
    """La causa en una línea. Un proxy que no habla HTTP puede devolver cualquier cosa: va solo su primera línea."""
    text = str(getattr(e, "reason", None) or e).strip().splitlines()
    first = "".join(ch for ch in text[0] if ch.isprintable()).strip()[:120] if text else ""
    return first or type(e).__name__


def latest() -> dict:
    """``{"version", "requires_python"}`` de la última versión publicada (PyPI no cuenta aquí las de prueba)."""
    try:
        info = json.loads(_fetch(INDEX_URL))["info"]
        version = info["version"]
    except urllib.error.HTTPError as e:
        raise UpgradeError(f"PyPI respondió con un error ({e.code}). Prueba de nuevo en unos minutos.") from e
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        # sin red, proxy, certificado, tiempo agotado; y lo que no hereda de OSError: respuesta cortada, proxy mal escrito
        raise UpgradeError(f"no pude consultar PyPI ({_why(e)}). Revisa tu conexión o el proxy de tu red y repite.") from e
    except (ValueError, KeyError, TypeError) as e:
        raise UpgradeError("PyPI respondió algo que no entiendo. Prueba de nuevo en unos minutos.") from e
    if not isinstance(version, str) or compare_versions(version, __version__) is None:
        raise UpgradeError(f"no entiendo la versión que informa PyPI ({version!r}).")
    return {"version": version, "requires_python": info.get("requires_python") or ""}


def python_too_old(requires: str) -> bool:
    """¿Este Python no llega a un mínimo (``>=X.Y``) de ``requires_python``? Lo que no se entiende no se afirma."""
    for part in str(requires or "").split(","):
        m = re.fullmatch(r">=\s*(\d+(?:\.\d+)*)", part.strip())
        if m and tuple(sys.version_info[:3]) < tuple(int(x) for x in m.group(1).split(".")):
            return True
    return False


def _python_note(new: dict) -> list[str]:
    if not python_too_old(new["requires_python"]):
        return []
    return [f"La {new['version']} pide Python {new['requires_python']} y este es el {sys.version_info.major}."
            f"{sys.version_info.minor}. Para usarla, instala EncoreLab con un Python más nuevo."]


# ------------------------------------------------------------------ quién instaló este programa
def installer(prefix: str | os.PathLike | None = None) -> dict:
    """Cómo se instaló el kernel que está corriendo, según las marcas que dejan pipx y uv en su entorno.

    ``name``: ``pipx`` | ``uv`` | ``codigo`` (una copia del repositorio) | ``pip`` (cualquier otro caso).
    ``command``: lo que lo actualiza. ``again``: lo que suelta una versión fijada o una instalación desde otra parte.
    ``auto``: ``encorelab upgrade`` lo puede correr sin permisos de administrador.
    """
    env = Path(prefix or sys.prefix)
    if (env / "pipx_metadata.json").is_file():
        # el nombre del entorno es el del paquete, más el sufijo si se instaló con `--suffix`; sin repetirlo se crearía otro
        suffix = env.name[len(PACKAGE):] if env.name.startswith(PACKAGE) else ""
        target = ["--force", *([f"--suffix={suffix}"] if suffix else []), PACKAGE]
        if env.as_posix().startswith("/opt/pipx/"):       # `pipx install --global`: pide permisos de administrador
            return {"name": "pipx", "auto": False, "command": ["sudo", "pipx", "upgrade", "--global", env.name],
                    "again": ["sudo", "pipx", "install", "--global", *target]}
        return {"name": "pipx", "auto": True, "command": ["pipx", "upgrade", env.name],
                "again": ["pipx", "install", *target]}
    if (env / "uv-receipt.toml").is_file():
        return {"name": "uv", "auto": True, "command": ["uv", "tool", "upgrade", PACKAGE],
                "again": ["uv", "tool", "install", "--upgrade", PACKAGE]}
    source = Path(__file__).resolve().parent.parent
    if (source / "pyproject.toml").is_file():
        return {"name": "codigo", "auto": False, "command": ["git", "-C", str(source), "pull"], "again": None}
    # el Python que corre este kernel, con su ruta: `python3` a secas puede ser otro, y se instalaría una segunda copia
    python = sys.executable or ("py" if os.name == "nt" else "python3")
    return {"name": "pip", "auto": False, "command": [python, "-m", "pip", "install", "--upgrade", PACKAGE], "again": None}


def shown(cmd: list[str] | None) -> str:
    """El comando tal como lo escribiría la persona, listo para copiar. En Windows, para PowerShell: ahí una ruta entre
    comillas al principio de la línea es un texto, y para correrla hay que anteponer ``&``."""
    if os.name != "nt":
        return " ".join(shlex.quote(x) for x in cmd or [])
    line = " ".join(f'"{x}"' if re.search(r"[^\w\\/:.~@=+-]", x) else x for x in cmd or [])
    return f"& {line}" if line.startswith('"') else line


# ------------------------------------------------------------------ actualizar
def _run(cmd: list[str]) -> int:
    """Corre pipx o uv con su salida a la vista. 127 si no está."""
    exe = shutil.which(cmd[0])
    if not exe:
        return 127
    try:
        # con --json la salida estándar es solo el JSON: lo que digan pipx o uv va a la de errores
        return subprocess.run([exe, *cmd[1:]], stdin=subprocess.DEVNULL, stdout=sys.stderr).returncode
    except OSError:
        return 127


def installed_now() -> str | None:
    """La versión que quedó instalada, preguntada a un proceso nuevo (``-I``: sin la carpeta actual en el camino)."""
    try:
        r = subprocess.run([sys.executable, "-I", "-m", PACKAGE, "--version"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    parts = (r.stdout or "").split()
    return parts[-1] if r.returncode == 0 and parts else None


def _refresh_doors() -> list[str]:
    """Con la versión nueva ya instalada, un comando cualquiera renueva los comandos de usuario (``/encorelab``)."""
    try:
        r = subprocess.run([sys.executable, "-I", "-m", PACKAGE, "agents", "list"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    return [line for line in (r.stderr or "").splitlines() if line.startswith("encorelab:")]


def run(check: bool = False, say=print) -> dict:
    """Consulta y, salvo con ``check``, actualiza.

    ``status``: ``al-dia`` | ``hay-nueva`` (con ``check``) | ``actualizado`` | ``manual`` (la persona corre el comando) |
    ``fallo`` (pipx o uv no pudieron, o la versión no cambió). ``notes``: lo que la persona necesita saber además, en
    cualquiera de esos casos. Lanza ``UpgradeError`` si no se pudo consultar.
    """
    new, how = latest(), installer()
    out = {"installed": __version__, "latest": new["version"], "requires_python": new["requires_python"],
           "installer": how["name"], "command": shown(how["command"]), "notes": []}
    if compare_versions(new["version"], __version__) != 1:
        return {**out, "status": "al-dia", "update_available": False}
    out["update_available"] = True
    if check:
        return {**out, "status": "hay-nueva", "notes": _python_note(new)}
    if not how["auto"] or os.name == "nt":
        out["notes"] += _python_note(new)
        if out["command"].startswith("&"):
            out["notes"].append("Ese comando es para PowerShell. En el Símbolo del sistema (cmd), quita el & del principio.")
        return {**out, "status": "manual"}
    say(f"Actualizando de la {__version__} a la {new['version']} con {how['name']}: {out['command']}")
    try:
        return _install(new, how, out)
    except KeyboardInterrupt:                   # pipx o uv recibieron el mismo Ctrl-C: no se sabe hasta dónde llegaron
        print(f"\n{how['name']} estaba trabajando. Para ver qué versión quedó: encorelab --version", file=sys.stderr)
        raise


def _install(new: dict, how: dict, out: dict) -> dict:
    code = _run(how["command"])
    if code == 127:
        out["notes"].append(f"no encontré `{how['command'][0]}` en el PATH de esta terminal. Abre una terminal nueva y repite.")
        return {**out, "status": "fallo"}
    now = installed_now()
    out["installed_after"] = now
    old_python = _python_note(new)              # solo si es la causa: casi siempre el Python sirve
    if now and compare_versions(now, __version__) == 1:
        if compare_versions(new["version"], now) == 1:
            out["notes"] += old_python or [
                f"La última es la {new['version']} y {how['name']} llegó hasta la {now}. Pasa en los minutos que siguen a una "
                f"publicación, o si la instalaste con un límite de versión. Si es lo segundo, usa: {shown(how['again'])}"]
        out["notes"] += _refresh_doors()
        return {**out, "status": "actualizado"}
    if code:
        out["notes"].append(f"{how['name']} terminó con un error (código {code}): lo explica más arriba.")
    elif not old_python:
        # terminó bien y no cambió nada: versión fijada, instalada desde otra parte, o el índice aún no la muestra
        out["notes"].append(f"{how['name']} no cambió la versión. Pasa cuando instalaste una versión fija, o en los minutos "
                            f"que siguen a una publicación. Si es lo primero, usa: {shown(how['again'])}")
    out["notes"] += old_python
    return {**out, "status": "fallo"}
