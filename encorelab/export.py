"""Empaquetado de EncoreLab para los productos de Anthropic.

- ``plugin``    → plugin de **Claude Code** (``.claude-plugin/plugin.json`` + ``skills/`` planos +
  ``bin/encorelab`` en el PATH + hook de política que solo actúa donde existe ``.encorelab/``).
  Prueba local: ``claude --plugin-dir dist/encorelab-plugin``; comandos ``/encorelab:encoreforge`` etc.
  Los lanzadores se escriben byte a byte: ``bin/encorelab`` y ``scripts/policy-hook.sh`` con fin de línea LF (``sh``
  en macOS, Linux y Git Bash) y ``bin/encorelab.cmd`` con CRLF (cmd y PowerShell de Windows).
- ``claude-ai`` → **skill** para claude.ai (Customize › Skills › Upload) y para la API de Claude
  (``POST /v1/skills``): un zip con la carpeta ``encorelab/`` (``SKILL.md`` + kernel en ``scripts/`` +
  instrucciones de cada agente en ``references/``). El kernel es solo biblioteca estándar, así que
  corre en el sandbox de ejecución de código sin red.

Los dos llevan **un solo idioma** (``--lang``; sin la opción, el del proceso): sus skills, sus textos y el programa
que viaja. Ese programa lleva los mensajes, las plantillas y las tablas de lectura de todos los idiomas, que pesan
poco y hacen falta para leer lo escrito en otro idioma, pero las skills solo del que se exporta. El idioma queda
anotado en los lanzadores (``run.py`` y ``scripts/policy-hook.sh``): lo dejan en ``ENCORELAB_LANG`` si nadie la puso
antes, y así el programa que viaja habla igual que sus skills. El idioma del proyecto sigue mandando.

Antes de escribir nada se revisa el catálogo de agentes de ese idioma (``catalogo_revisado``): uno vacío, sin las
puertas de entrada o al que le faltan agentes que el español sí trae es un error, y no se exporta.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import zipfile
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

from . import __version__, idioma
from .agents.registry import CatalogueError, Registry
from .idioma import carpeta_skills, constantes, plantilla, texto

_K = constantes(globals(), "export")

PKG = Path(__file__).resolve().parent
_BASURA = ("__pycache__", "*.pyc", ".DS_Store")
IGNORE = shutil.ignore_patterns(*_BASURA)
LANG_VAR = "ENCORELAB_LANG"           # la variable donde los lanzadores dejan anotado el idioma de lo exportado

DESCRIPTION = _K("DESCRIPTION")

# ---------------------------------------------------------------- lanzadores del plugin
# Comprobación que corre cada candidato a intérprete: sale 0 solo si es Python 3.9 o superior. No usa < > | & % ! ^
# para que el mismo texto valga entre comillas en sh y en cmd.
PY_PROBE = "import sys; sys.exit(0 if sys.version_info[0] == 3 and sys.version_info[1] not in range(9) else 1)"

# En Windows `python3` suele ser el acceso directo de la Tienda, que no ejecuta nada, y el Python de python.org se
# llama `python` o `py`. Por eso ahí se prueba cada candidato antes de usarlo. En macOS y Linux basta `python3`.
_SH_PICK_PYTHON = """case "${OS:-}" in
  Windows_NT) WINDOWS=1 ;;
  *) case "$(uname -s 2>/dev/null)" in MINGW*|MSYS*|CYGWIN*) WINDOWS=1 ;; *) WINDOWS=0 ;; esac ;;
esac
PROBE='__PROBE__'
PY=""
if [ "$WINDOWS" = 0 ] && command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  for CAND in python "py -3" python3; do
    if $CAND -c "$PROBE" >/dev/null 2>&1 </dev/null; then PY=$CAND; break; fi
  done
fi
""".replace("__PROBE__", PY_PROBE)

# Carpeta del script sin llamar a `dirname`: corta en la última `/` o `\\`, que es como llega la ruta en Windows.
_SH_HERE = """D="${0%[/\\\\]*}"
[ "$D" = "$0" ] && D=.
"""

# El idioma de lo exportado, anotado en el lanzador: queda en la variable si nadie la puso antes (vacía cuenta como
# que no está). `policy-hook.sh` la necesita porque llama a check_policy.py sin pasar por run.py.
_SH_LANG = 'export __VAR__="${__VAR__:-__IDIOMA__}"\n'.replace("__VAR__", LANG_VAR)


def _comentario(marca: str, lineas: str) -> str:
    """Las líneas de comentario con que empieza un lanzador, cada una con su marca."""
    return "".join(f"{marca} {linea}\n" for linea in lineas.splitlines())


SHIM_SH = _K("SHIM_SH", lambda: "#!/bin/sh\n" + _comentario("#", texto("export.shim_sh.comentario"))
             + _SH_HERE + _SH_PICK_PYTHON + """if [ -z "$PY" ]; then
  echo "__SIN_PYTHON__" >&2
  exit 127
fi
exec $PY "$D/../lib/run.py" "$@"
""".replace("__SIN_PYTHON__", texto("export.shim_sh.sin_python")))

# Hook de política. Lo llama hooks/hooks.json con `sh`. Sin Python no hay quien revise: en un proyecto con EncoreLab
# la escritura se detiene (código 2, el motivo va por stderr) y las preguntas pasan; fuera de EncoreLab no hace nada.
# El mismo script atiende el hook Stop (`policy-hook.sh stop`): sin Python deja terminar el turno, nunca lo retiene.
HOOK_SH = _K("HOOK_SH", lambda: "#!/bin/sh\n" + _comentario("#", texto("export.hook_sh.comentario"))
             + _SH_LANG.replace("__IDIOMA__", idioma.activo()) + _SH_HERE + _SH_PICK_PYTHON + """if [ -n "$PY" ]; then
  exec $PY "$D/../lib/encorelab/hooks/check_policy.py" --plugin "$@"
fi
if [ "${1:-}" = "stop" ]; then
  exit 0
fi
[ -d "${CLAUDE_PROJECT_DIR:-.}/.encorelab" ] || exit 0
case "$(cat)" in
  *'"tool_name":"AskUserQuestion"'*|*'"tool_name": "AskUserQuestion"'*) exit 0 ;;
esac
echo "__SIN_PYTHON__" >&2
exit 2
""".replace("__SIN_PYTHON__", texto("export.hook_sh.sin_python")))

# Solo ASCII: cmd lee los .cmd con la página de códigos de la consola. Sin bloques entre paréntesis, que se rompen
# cuando una ruta o un argumento trae un paréntesis. Sus dos textos (comentario y aviso) también van en ASCII.
SHIM_CMD = _K("SHIM_CMD", lambda: """@echo off
__COMENTARIO__setlocal
set "ENCORELAB_RUN=%~dp0..\\lib\\run.py"
set "ENCORELAB_PROBE=__PROBE__"
python -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_python
py -3 -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_py
python3 -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_python3
echo __SIN_PYTHON__ 1>&2
exit /b 9009
:with_python
python "%ENCORELAB_RUN%" %*
exit /b %ERRORLEVEL%
:with_py
py -3 "%ENCORELAB_RUN%" %*
exit /b %ERRORLEVEL%
:with_python3
python3 "%ENCORELAB_RUN%" %*
exit /b %ERRORLEVEL%
""".replace("__PROBE__", PY_PROBE).replace("__COMENTARIO__", _comentario("rem", texto("export.shim_cmd.comentario")))
    .replace("__SIN_PYTHON__", texto("export.shim_cmd.sin_python")))

# Git no debe tocar el fin de línea de los lanzadores cuando el plugin se publica en un repositorio.
PLUGIN_GITATTRIBUTES = "bin/encorelab text eol=lf\nscripts/*.sh text eol=lf\n*.cmd text eol=crlf\n"

# El hook corre con `sh` (forma shell): `sh` existe en macOS, Linux y Git Bash, y el script elige el intérprete.
# `--plugin` va como argumento porque el prefijo `VARIABLE=valor comando` solo lo entienden los shells POSIX.
PLUGIN_HOOK_MATCHER = "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion"
PLUGIN_HOOK_COMMAND = 'sh "${CLAUDE_PLUGIN_ROOT}/scripts/policy-hook.sh"'
# El evento Stop no lleva `matcher`. En piloto automático pide seguir, una sola vez, si el turno iba a terminar con el
# ciclo en curso y sin un aterrizaje anotado.
PLUGIN_STOP_COMMAND = PLUGIN_HOOK_COMMAND + " stop"


def plugin_hooks() -> dict:
    return {"hooks": {
        "PreToolUse": [{
            "matcher": PLUGIN_HOOK_MATCHER,
            "hooks": [{"type": "command", "command": PLUGIN_HOOK_COMMAND}],
        }],
        "Stop": [{"hooks": [{"type": "command", "command": PLUGIN_STOP_COMMAND}]}],
    }}


def _write_script(path: Path, text: str, eol: str = "\n", executable: bool = True) -> None:
    """Escribe un lanzador byte a byte: el modo texto de Windows cambiaría LF por CRLF y rompería el `#!/bin/sh`."""
    path.write_bytes(text.replace("\r\n", "\n").replace("\n", eol).encode("utf-8"))
    if executable:
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class IdiomaNoDisponible(ValueError):
    """Se pidió exportar en un idioma que no se ofrece. El mensaje ya dice cuáles hay."""


def _no_disponible(pedido) -> IdiomaNoDisponible:
    hay = ", ".join(f"{codigo} ({idioma.NOMBRES.get(codigo, codigo)})" for codigo in idioma.disponibles())
    return IdiomaNoDisponible(texto("export.idioma_no_disponible", pedido=pedido, hay=hay))


def idioma_pedido(valor) -> str:
    """El código del idioma que se pidió con ``--lang``. Sin valor (``None``), el idioma del proceso.

    Vale cualquier forma que entienda ``idioma.normalizar`` (``pt-BR``, ``Português``), pero solo de los idiomas
    publicados (``idioma.disponibles()``). Otro lanza ``IdiomaNoDisponible``, con un mensaje que muestra los que hay.
    """
    if valor is None:
        return idioma.activo()
    codigo = idioma.normalizar(valor)
    if codigo not in idioma.disponibles():
        raise _no_disponible(valor)
    return codigo


def _codigo(lang) -> str:
    """El código del idioma en que se arma lo exportado: el de ``lang`` o, sin ``lang``, el del proceso.

    Vale cualquier idioma que exista en la carpeta, publicado o no; uno que no existe lanza ``IdiomaNoDisponible``.
    """
    if lang is None:
        return idioma.activo()
    codigo = idioma.normalizar(lang)
    if codigo is None:
        raise _no_disponible(lang)
    return codigo


@contextmanager
def exportando_en(lang: str | None = None):
    """Mientras dura el bloque, los textos se arman en ese idioma. Al salir, el proceso vuelve al que tenía.

    También vuelve si el bloque falla a la mitad. ``idioma.usar()`` rearma las constantes registradas (lanzadores,
    README, instrucciones) al entrar y al salir. Sin ``lang`` no cambia nada. Vale cualquier idioma que exista en la
    carpeta, publicado o no; uno que no existe lanza ``IdiomaNoDisponible`` antes de tocar nada.
    """
    antes = idioma.activo()
    codigo = _codigo(lang)
    try:
        yield idioma.usar(codigo)
    finally:
        idioma.usar(antes)


MUCHOS = 5                            # hasta cuántos agentes que faltan se nombran uno por uno


def catalogo_revisado(lang: str | None = None) -> Registry:
    """El catálogo de agentes de ese idioma (sin ``lang``, del activo), si sirve para exportar. Si no, ``CatalogueError``.

    Un catálogo vacío o al que le faltan agentes es un error (regla 8 de la sección 3 de ``i18n/PLAN.md``). El
    programa que viaja lleva solo ese catálogo y con él decide qué agentes copiar y cuáles retirar de un proyecto: si
    viajara cortado, los que faltan se verían como retirados. No sirve si la carpeta no existe, no trae agentes o le
    falta una puerta de entrada (``Registry.flaw``), ni si le falta algún agente que el catálogo en español sí trae.
    Un idioma sin skills propias usa las del español y no hay nada que comparar; tampoco si el español no está a
    mano (dentro de algo ya exportado en otro idioma). No escribe nada: se llama antes de empezar.
    """
    carpeta = carpeta_skills(lang)
    reg = Registry(carpeta)
    falla = reg.flaw()
    if falla:
        raise CatalogueError(falla + " " + texto("export.catalogo.no_exporte_nada"))
    original = carpeta_skills(idioma.BASE)
    if original != carpeta and original.is_dir():
        faltan = sorted(set(Registry(original).agents) - set(reg.agents))
        codigo = carpeta.parent.name
        if len(faltan) == 1:
            raise CatalogueError(texto("export.catalogo.falta_un_agente", idioma=codigo, falta=faltan[0], carpeta=carpeta))
        if len(faltan) > MUCHOS:
            raise CatalogueError(texto("export.catalogo.faltan_muchos", idioma=codigo, n=len(faltan),
                                       faltan=", ".join(faltan[:MUCHOS]), carpeta=carpeta))
        if faltan:
            raise CatalogueError(texto("export.catalogo.faltan_agentes", idioma=codigo, n=len(faltan),
                                       faltan=", ".join(faltan), carpeta=carpeta))
    return reg


def _en_un_idioma(armar):
    """Para las dos funciones que exportan: reciben ``lang=`` y arman todo dentro de ``exportando_en(lang)``.

    Antes de entrar, y por lo tanto antes de escribir o borrar nada, se comprueba que el idioma existe y que su
    catálogo de agentes sirve. El motivo de un rechazo sale en el idioma del proceso, no en el que se iba a exportar.
    """
    @wraps(armar)
    def exportar(dest_root: Path, *args, lang: str | None = None, **kwargs) -> Path:
        codigo = _codigo(lang)
        catalogo_revisado(codigo)
        with exportando_en(codigo):
            return armar(dest_root, *args, **kwargs)
    return exportar


def _copy_kernel(dest: Path, with_skills: bool = True) -> None:
    """El programa que viaja: el paquete entero, con las skills de un solo idioma (el activo) o sin ninguna.

    Los mensajes, las plantillas y las tablas de lectura viajan de todos los idiomas: pesan poco, los del español son
    el respaldo del motor cuando falta un texto y los demás hacen falta para leer lo que se escribió en otro idioma.
    Las skills son lo que pesa. Viaja solo el catálogo del idioma que se exporta, en la carpeta del idioma al que
    pertenece: la suya o, si ese idioma no trae skills propias, la del español (``carpeta_skills()``).
    """
    shutil.copytree(PKG, dest, ignore=shutil.ignore_patterns(*_BASURA, "locales"))
    shutil.copytree(idioma.RAIZ, dest / "locales", ignore=shutil.ignore_patterns(*_BASURA, "skills"))
    skills = carpeta_skills()
    if with_skills and skills.is_dir():
        shutil.copytree(skills, dest / "locales" / skills.parent.name / "skills", ignore=IGNORE)


@_en_un_idioma
def export_plugin(dest_root: Path) -> Path:
    """Arma el plugin de Claude Code en ``dest_root`` y devuelve su carpeta.

    Lleva un solo idioma: el de ``lang=`` o, si no se pide, el del proceso.
    """
    out = dest_root / "encorelab-plugin"
    if out.exists():
        shutil.rmtree(out)
    (out / ".claude-plugin").mkdir(parents=True)
    (out / ".claude-plugin" / "plugin.json").write_text(json.dumps({
        "name": "encorelab", "version": __version__, "description": DESCRIPTION,
        "author": {"name": "André Santiago"}, "license": "MIT",
        "keywords": ["reverse-engineering", "legacy", "modernization", "specs", "agents"],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    reg = Registry(carpeta_skills())
    for a in reg.installable(("core", "extended", "vendored")):
        shutil.copytree(a.dir, out / "skills" / a.name, ignore=IGNORE)
    _copy_kernel(out / "lib" / "encorelab")
    (out / "lib" / "run.py").write_text(runner(), encoding="utf-8")
    (out / "bin").mkdir()
    _write_script(out / "bin" / "encorelab", SHIM_SH)
    _write_script(out / "bin" / "encorelab.cmd", SHIM_CMD, eol="\r\n", executable=False)
    (out / "scripts").mkdir()
    _write_script(out / "scripts" / "policy-hook.sh", HOOK_SH)
    (out / ".gitattributes").write_bytes(PLUGIN_GITATTRIBUTES.encode("utf-8"))
    (out / "hooks").mkdir()
    (out / "hooks" / "hooks.json").write_text(json.dumps(plugin_hooks(), indent=2) + "\n", encoding="utf-8")
    mk = dest_root / ".claude-plugin"
    mk.mkdir(parents=True, exist_ok=True)
    (mk / "marketplace.json").write_text(json.dumps({
        "name": "encorelab", "owner": {"name": "André Santiago"},
        "metadata": {"description": texto("export.export_plugin.marketplace_local_de_encorelab"), "version": __version__},
        "plugins": [{"name": "encorelab", "source": "./encorelab-plugin", "description": DESCRIPTION,
                     "version": __version__}],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "README.md").write_text(PLUGIN_README, encoding="utf-8")
    return out


PLUGIN_README = _K("PLUGIN_README", lambda: plantilla("plugin_readme.md"))


SKILL_AI = _K("SKILL_AI", lambda: plantilla("skill_claude_ai.md"))

# La tercera línea anota el idioma de lo exportado: lo deja en la variable si nadie eligió otro (vacía cuenta como que
# no está). Va sin comentario adentro: lo exportado en otro idioma no gana texto en español.
RUNNER = '''"""Lanzador del kernel EncoreLab sin instalar nada (sandbox de claude.ai o plugin de Claude Code)."""
import os, sys
os.environ["__VAR__"] = os.environ.get("__VAR__") or "__IDIOMA__"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from encorelab.cli import main
sys.exit(main())
'''.replace("__VAR__", LANG_VAR)


def runner() -> str:
    """El código de ``run.py`` con el idioma que se exporta (el activo) anotado: lo deja en la variable si nadie la puso."""
    return RUNNER.replace("__IDIOMA__", idioma.activo())


@_en_un_idioma
def export_claude_ai(dest_root: Path, agents: tuple[str, ...] | None = None) -> Path:
    """Arma el paquete para claude.ai en ``dest_root`` y devuelve su zip.

    Lleva un solo idioma: el de ``lang=`` o, si no se pide, el del proceso.
    """
    stage = dest_root / "claude-ai" / "encorelab"
    if stage.parent.exists():
        shutil.rmtree(stage.parent)
    stage.mkdir(parents=True)
    desc = DESCRIPTION
    (stage / "SKILL.md").write_text(SKILL_AI.format(desc=desc), encoding="utf-8")
    _copy_kernel(stage / "scripts" / "encorelab", with_skills=False)
    (stage / "scripts" / "run.py").write_text(runner(), encoding="utf-8")
    refs = stage / "references" / "agents"
    refs.mkdir(parents=True)
    reg = Registry(carpeta_skills())
    keep = agents or tuple(a.name for a in reg.installable(("core",))) + ("frontend-design",)
    for a in reg.installable(("core", "extended", "vendored")):
        if a.name in keep:
            (refs / f"{a.name}.md").write_text((a.dir / "SKILL.md").read_text(encoding="utf-8"), encoding="utf-8")
            r = a.dir / "references"
            if r.is_dir():
                shutil.copytree(r, refs / f"{a.name}-references", ignore=IGNORE)
            for extra in ("LICENSE.txt", "ENCORELAB-NOTICE.md"):
                if (a.dir / extra).exists():
                    shutil.copy2(a.dir / extra, refs / f"{a.name}-{extra}")
    zpath = dest_root / "claude-ai" / "encorelab.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(stage.parent).as_posix())
    return zpath
