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
from .global_setup import NOTICE, language_hint
from .idioma import texto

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
        raise UpgradeError(texto("upgrade.latest.pypi_respondio_con_un_error", code=e.code)) from e
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        # sin red, proxy, certificado, tiempo agotado; y lo que no hereda de OSError: respuesta cortada, proxy mal escrito
        raise UpgradeError(texto("upgrade.latest.no_pude_consultar_pypi_revisa", why=_why(e))) from e
    except (ValueError, KeyError, TypeError) as e:
        raise UpgradeError(texto("upgrade.latest.pypi_respondio_algo_que_no")) from e
    if not isinstance(version, str) or compare_versions(version, __version__) is None:
        raise UpgradeError(texto("upgrade.latest.no_entiendo_la_version_que", version=repr(version)))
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
    return [texto("upgrade.python_note.la_pide_python_y_este",
          version=new['version'], requires_python=new['requires_python'], major=sys.version_info.major,
          minor=sys.version_info.minor)]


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
    return [line for line in (r.stderr or "").splitlines() if line.startswith(NOTICE)]


def run(check: bool = False, say=print) -> dict:
    """Consulta y, salvo con ``check``, actualiza.

    ``status``: ``al-dia`` | ``hay-nueva`` (con ``check``) | ``actualizado`` | ``manual`` (la persona corre el comando) |
    ``fallo`` (pipx o uv no pudieron, o la versión no cambió). ``notes``: lo que la persona necesita saber además, en
    cualquiera de esos casos. Lanza ``UpgradeError`` si no se pudo consultar.

    El idioma no cambia con una actualización: un computador sin idioma guardado sigue en español. Si hay más de un
    idioma publicado, una nota lo dice, con el comando para cambiarlo (``global_setup.language_hint``): cuando ya se
    tiene la última versión y cuando se acaba de instalar una. En ese segundo caso la da la versión nueva al renovar
    los comandos de usuario (``_refresh_doors``); si no la dio, la da esta.
    """
    new, how = latest(), installer()
    out = {"installed": __version__, "latest": new["version"], "requires_python": new["requires_python"],
           "installer": how["name"], "command": shown(how["command"]), "notes": []}
    if compare_versions(new["version"], __version__) != 1:
        return {**out, "status": "al-dia", "update_available": False, "notes": _language_note([])}
    out["update_available"] = True
    if check:
        return {**out, "status": "hay-nueva", "notes": _python_note(new)}
    if not how["auto"] or os.name == "nt":
        out["notes"] += _python_note(new)
        if out["command"].startswith("&"):
            out["notes"].append(texto("upgrade.run.ese_comando_es_para_powershell"))
        return {**out, "status": "manual"}
    say(texto("upgrade.run.actualizando_de_la_a_la",
          version=__version__, version2=new['version'], name=how['name'], command=out['command']))
    try:
        return _install(new, how, out)
    except KeyboardInterrupt:                   # pipx o uv recibieron el mismo Ctrl-C: no se sabe hasta dónde llegaron
        print(texto("upgrade.run.estaba_trabajando_para_ver_que", name=how['name']), file=sys.stderr)
        raise


def _language_note(said: list[str]) -> list[str]:
    """La nota del idioma (``global_setup.language_hint``), si corresponde y no está ya entre lo dicho."""
    hint = language_hint()
    return [hint] if hint and not any(hint in line for line in said) else []


def _install(new: dict, how: dict, out: dict) -> dict:
    code = _run(how["command"])
    if code == 127:
        out["notes"].append(texto("upgrade.install.no_encontre_en_el_path", command=how['command'][0]))
        return {**out, "status": "fallo"}
    now = installed_now()
    out["installed_after"] = now
    old_python = _python_note(new)              # solo si es la causa: casi siempre el Python sirve
    if now and compare_versions(now, __version__) == 1:
        if compare_versions(new["version"], now) == 1:
            out["notes"] += old_python or [
                texto("upgrade.install.la_ultima_es_la_y",
                      version=new['version'], name=how['name'], now=now, shown=shown(how['again']))]
        doors = _refresh_doors()
        out["notes"] += doors + _language_note(doors)
        return {**out, "status": "actualizado"}
    if code:
        out["notes"].append(texto("upgrade.install.termino_con_un_error_codigo", name=how['name'], code=code))
    elif not old_python:
        # terminó bien y no cambió nada: versión fijada, instalada desde otra parte, o el índice aún no la muestra
        out["notes"].append(texto("upgrade.install.no_cambio_la_version_pasa", name=how['name'], shown=shown(how['again'])))
    out["notes"] += old_python
    return {**out, "status": "fallo"}
