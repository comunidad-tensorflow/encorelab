"""``encorelab upgrade``: revisa si hay una versión nueva del programa y la instala.

Actualiza el programa (una vez por computador). Los agentes de cada proyecto los pone al día ``encorelab update``.

El kernel no se reemplaza a sí mismo por su cuenta: le pide el trabajo a quien lo instaló (pipx o uv), y al terminar
le pregunta su versión a un proceso nuevo, porque el que está corriendo sigue siendo el anterior. Si no lo instaló
ninguno de los dos, o en Windows, donde un programa en uso no se puede reemplazar, muestra el comando exacto.

La única salida a internet del kernel es esta: una consulta a PyPI por el nombre del paquete, sin datos del proyecto
ni de la persona, y solo cuando ella corre el comando.
"""
from __future__ import annotations

import json
import os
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


def latest() -> dict:
    """``{"version", "requires_python"}`` de la última versión publicada (PyPI no cuenta aquí las de prueba)."""
    try:
        info = json.loads(_fetch(INDEX_URL))["info"]
        version = info["version"]
    except urllib.error.HTTPError as e:
        raise UpgradeError(f"PyPI respondió con un error ({e.code}). Prueba de nuevo en unos minutos.") from e
    except (urllib.error.URLError, OSError) as e:       # sin red, proxy, certificado, tiempo agotado
        why = getattr(e, "reason", None) or e
        raise UpgradeError(f"no pude consultar PyPI ({why}). Revisa tu conexión o el proxy de tu red y repite.") from e
    except (ValueError, KeyError, TypeError) as e:
        raise UpgradeError("PyPI respondió algo que no entiendo. Prueba de nuevo en unos minutos.") from e
    if not isinstance(version, str) or compare_versions(version, __version__) is None:
        raise UpgradeError(f"no entiendo la versión que informa PyPI ({version!r}).")
    return {"version": version, "requires_python": info.get("requires_python") or ""}


# ------------------------------------------------------------------ quién instaló este programa
def installer(prefix: str | os.PathLike | None = None) -> dict:
    """Cómo se instaló el kernel que está corriendo, según las marcas que dejan pipx y uv en su entorno.

    ``name``: ``pipx`` | ``uv`` | ``codigo`` (una copia del repositorio) | ``pip`` (cualquier otro caso).
    ``command``: lo que lo actualiza. ``again``: lo que suelta una versión fijada o una instalación desde otra parte.
    ``auto``: ``encorelab upgrade`` lo puede correr sin permisos de administrador.
    """
    env = Path(prefix or sys.prefix)
    if (env / "pipx_metadata.json").is_file():
        if env.as_posix().startswith("/opt/pipx/"):       # `pipx install --global`: pide permisos de administrador
            return {"name": "pipx", "auto": False, "command": ["sudo", "pipx", "upgrade", "--global", env.name],
                    "again": ["sudo", "pipx", "install", "--global", "--force", PACKAGE]}
        # el nombre del entorno es el del paquete, más el sufijo si se instaló con `--suffix`
        return {"name": "pipx", "auto": True, "command": ["pipx", "upgrade", env.name],
                "again": ["pipx", "install", "--force", PACKAGE]}
    if (env / "uv-receipt.toml").is_file():
        return {"name": "uv", "auto": True, "command": ["uv", "tool", "upgrade", PACKAGE],
                "again": ["uv", "tool", "install", "--upgrade", PACKAGE]}
    source = Path(__file__).resolve().parent.parent
    if (source / "pyproject.toml").is_file():
        return {"name": "codigo", "auto": False, "command": ["git", "-C", str(source), "pull"], "again": None}
    python = "py" if os.name == "nt" else "python3"
    return {"name": "pip", "auto": False, "command": [python, "-m", "pip", "install", "--upgrade", PACKAGE], "again": None}


def shown(cmd: list[str] | None) -> str:
    """El comando tal como lo escribiría la persona."""
    return " ".join(f'"{x}"' if " " in x else x for x in cmd or [])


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
    ``fallo`` (pipx o uv no pudieron, o la versión no cambió). Lanza ``UpgradeError`` si no se pudo consultar.
    """
    new, how = latest(), installer()
    out = {"installed": __version__, "latest": new["version"], "requires_python": new["requires_python"],
           "installer": how["name"], "command": shown(how["command"]), "notes": []}
    if compare_versions(new["version"], __version__) != 1:
        return {**out, "status": "al-dia", "update_available": False}
    out["update_available"] = True
    if check:
        return {**out, "status": "hay-nueva"}
    if not how["auto"] or os.name == "nt":
        return {**out, "status": "manual"}
    say(f"Actualizando de la {__version__} a la {new['version']} con {how['name']}: {out['command']}")
    code = _run(how["command"])
    if code == 127:
        out["notes"].append(f"no encontré `{how['command'][0]}` en el PATH de esta terminal. Abre una terminal nueva y repite.")
        return {**out, "status": "fallo"}
    now = installed_now()
    out["installed_after"] = now
    if now and compare_versions(now, __version__) == 1:
        out["notes"] += _refresh_doors()
        return {**out, "status": "actualizado"}
    if code:
        out["notes"].append(f"{how['name']} terminó con un error (código {code}): lo explica más arriba.")
    else:
        # terminó bien y no cambió nada: versión fijada, instalada desde otra parte, o el índice aún no la muestra
        out["notes"].append(f"{how['name']} no cambió la versión. Pasa cuando instalaste una versión fija, o en los minutos "
                            f"que siguen a una publicación. Si es lo primero, usa: {shown(how['again'])}")
    if new["requires_python"]:
        out["notes"].append(f"La {new['version']} pide Python {new['requires_python']} y este es el "
                            f"{sys.version_info.major}.{sys.version_info.minor}.")
    return {**out, "status": "fallo"}
