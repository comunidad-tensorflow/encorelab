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
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import zipfile
from pathlib import Path

from . import __version__
from .agents.registry import Registry

PKG = Path(__file__).resolve().parent
SKILLS = PKG / "skills"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")

DESCRIPTION = ("EncoreLab: re-desarrolla software (legado o hecho por IA) una y otra vez, con gobierno. "
               "El agente declara, el kernel verifica: hechos deterministas, claims con evidencia path:línea, "
               "Fiscales duales, diseño UI/UX y construcción ODD.")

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

SHIM_SH = """#!/bin/sh
# EncoreLab kernel (plugin de Claude Code) para macOS, Linux y Git Bash de Windows.
# En cmd y PowerShell corre encorelab.cmd, que hace lo mismo.
""" + _SH_HERE + _SH_PICK_PYTHON + """if [ -z "$PY" ]; then
  echo "EncoreLab: no encuentro Python 3.9 o superior. Instala Python, abre una terminal nueva y vuelve a correr el comando." >&2
  exit 127
fi
exec $PY "$D/../lib/run.py" "$@"
"""

# Hook de política. Lo llama hooks/hooks.json con `sh`. Sin Python no hay quien revise: en un proyecto con EncoreLab
# la escritura se detiene (código 2, el motivo va por stderr) y las preguntas pasan; fuera de EncoreLab no hace nada.
# El mismo script atiende el hook Stop (`policy-hook.sh stop`): sin Python deja terminar el turno, nunca lo retiene.
HOOK_SH = """#!/bin/sh
# EncoreLab: hooks del plugin de Claude Code. Le pasa el evento a check_policy.py.
# Sin argumento revisa una escritura o una pregunta (PreToolUse); con "stop" atiende el fin del turno (Stop).
""" + _SH_HERE + _SH_PICK_PYTHON + """if [ -n "$PY" ]; then
  exec $PY "$D/../lib/encorelab/hooks/check_policy.py" --plugin "$@"
fi
if [ "${1:-}" = "stop" ]; then
  exit 0
fi
[ -d "${CLAUDE_PROJECT_DIR:-.}/.encorelab" ] || exit 0
case "$(cat)" in
  *'"tool_name":"AskUserQuestion"'*|*'"tool_name": "AskUserQuestion"'*) exit 0 ;;
esac
echo "EncoreLab: no encuentro Python 3.9 o superior y sin Python no puedo revisar esta escritura, por eso la detengo. Instala Python, abre una terminal nueva y revisa que python --version responda." >&2
exit 2
"""

# Solo ASCII: cmd lee los .cmd con la página de códigos de la consola. Sin bloques entre paréntesis, que se rompen
# cuando una ruta o un argumento trae un paréntesis.
SHIM_CMD = """@echo off
rem EncoreLab kernel (plugin de Claude Code) para cmd y PowerShell de Windows.
rem En Git Bash corre el archivo "encorelab" de esta misma carpeta, que hace lo mismo.
setlocal
set "ENCORELAB_RUN=%~dp0..\\lib\\run.py"
set "ENCORELAB_PROBE=__PROBE__"
python -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_python
py -3 -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_py
python3 -c "%ENCORELAB_PROBE%" >nul 2>nul <nul
if %ERRORLEVEL% EQU 0 goto with_python3
echo EncoreLab: no encuentro Python 3.9 o superior. Instala Python, abre una terminal nueva y vuelve a correr el comando. 1>&2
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
""".replace("__PROBE__", PY_PROBE)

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


def _copy_kernel(dest: Path, with_skills: bool = True) -> None:
    ign = IGNORE if with_skills else shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "skills")
    shutil.copytree(PKG, dest, ignore=ign)


def export_plugin(dest_root: Path) -> Path:
    out = dest_root / "encorelab-plugin"
    if out.exists():
        shutil.rmtree(out)
    (out / ".claude-plugin").mkdir(parents=True)
    (out / ".claude-plugin" / "plugin.json").write_text(json.dumps({
        "name": "encorelab", "version": __version__, "description": DESCRIPTION,
        "author": {"name": "André Santiago"}, "license": "MIT",
        "keywords": ["reverse-engineering", "legacy", "modernization", "specs", "agents"],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    reg = Registry(SKILLS)
    for a in reg.installable(("core", "extended", "vendored")):
        shutil.copytree(a.dir, out / "skills" / a.name, ignore=IGNORE)
    _copy_kernel(out / "lib" / "encorelab")
    (out / "lib" / "run.py").write_text(RUNNER, encoding="utf-8")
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
        "metadata": {"description": "Marketplace local de EncoreLab", "version": __version__},
        "plugins": [{"name": "encorelab", "source": "./encorelab-plugin", "description": DESCRIPTION,
                     "version": __version__}],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "README.md").write_text(PLUGIN_README, encoding="utf-8")
    return out


PLUGIN_README = (
    "# EncoreLab: plugin de Claude Code\n\n"
    "Instalar: `/plugin marketplace add <carpeta dist>` y luego `/plugin install encorelab@encorelab`.\n\n"
    "Prueba local: `claude --plugin-dir ./encorelab-plugin`. Instalación desde un marketplace: "
    "`/plugin marketplace add <repo>` y `/plugin install encorelab@<marketplace>`.\n\n"
    "Comandos: `/encorelab:encorelab` (entrada) · `/encorelab:encoreforge` · `/encorelab:encoreshift` · "
    "`/encorelab:encorecraft` · `/encorelab:encorebuild` · `/encorelab:encoreloop`.\n\n"
    "Ruta a la medida: `/encorelab:encorelab medida`, para algo puntual o si no sabes qué ruta tomar. Te hace unas "
    "preguntas simples y te propone una ruta corta, de 1 a 3 etapas.\n\n"
    "El ejecutable `encorelab` queda en el PATH del shell de Claude Code (`bin/`): `encorelab` para macOS, Linux y "
    "Git Bash, `encorelab.cmd` para PowerShell y cmd. El bloqueo de política solo actúa en proyectos con "
    "`.encorelab/`.\n\n"
    "## Qué necesitas\n\n"
    "- Python 3.9 o superior. En macOS y Linux se usa `python3`. En Windows se prueba `python`, luego `py -3` y "
    "luego `python3`, y se usa el primero que responda.\n"
    "- En Windows, Git para Windows (Git Bash). El bloqueo del plugin es un script de `sh` y Claude Code lo corre "
    "con Git Bash.\n\n"
    "## Windows sin Git Bash\n\n"
    "Sin Git Bash, Claude Code corre los hooks en PowerShell, ahí no existe `sh` y el bloqueo no puede arrancar. "
    "Cuando eso pasa, Claude Code puede frenar las escrituras y las preguntas en todos tus proyectos mientras el "
    "plugin esté activo. Tienes dos salidas:\n\n"
    "1. Instala Git para Windows y abre una sesión nueva de Claude Code.\n"
    "2. Desactiva el plugin y usa el bloqueo por proyecto: instala el kernel (`pipx install encorelab` o `uv tool install encorelab`) y luego corre `encorelab init` "
    "(o `encorelab update`) en tu proyecto. Ese bloqueo llama a `encorelab hook policy` y funciona también en "
    "PowerShell.\n\n"
    "Si publicas esta carpeta en un repositorio, conserva `.gitattributes`: evita que git cambie el fin de línea "
    "de los lanzadores.\n")


SKILL_AI = """---
name: encorelab
description: "EncoreLab: entender, especificar, migrar o re-desarrollar un sistema subido en zip, con evidencia verificable. Úsala con encorelab, encoreforge, encoreshift, encorebuild o encoreloop."
license: MIT
---

# EncoreLab en claude.ai / API

Eres el orquestador de **EncoreLab** trabajando en el sandbox de ejecución de código. Tesis: **el agente declara,
el kernel verifica**. Nada se da por confirmado si el kernel no abre el archivo, cuenta las líneas y comprueba
que el código citado sigue ahí.

## Preparación (una vez por conversación)

1. Ubica el sistema que subió el usuario (zip o archivos). Descomprímelo en `/tmp/work/<proyecto>` (crea la carpeta).
   Si no subió nada, pídele el código en un zip.
2. Define el kernel: `K="python3 -I {{skill_dir}}/scripts/run.py"` donde `{{skill_dir}}` es la carpeta de esta skill
   (la que contiene este SKILL.md). Comprueba con `$K --version`.
3. Trabaja siempre con `--root /tmp/work/<proyecto>`: `$K --root /tmp/work/<proyecto> init --project <nombre>`.

## Ciclo

Sigue `references/agents/encorelab.md` (el orquestador completo) con estos ajustes de entorno:

- Donde las instrucciones dicen `encorelab <cmd>`, ejecuta `$K --root <proyecto> <cmd>`.
- Cada agente de fase está en `references/agents/<nombre>.md`: léelo completo antes de ejecutarlo.
- **Fiscales duales**: aquí no hay Codex. Usa `reviewers.mode: single` en el brief, o si el usuario quiere dos
  fiscales: el primero eres tú (`review record --reviewer claude`) y el segundo es el usuario o un segundo pase tuyo
  *sin* leer tus veredictos (`--reviewer claude-b`), declarado así en el informe. No lo presentes como dos proveedores.
- No hay hook de política: la regla no destructiva la cumples tú. Escribe solo en `.encorelab/`, `_encore_*`.
- La ruta a la medida (`encorelab medida`) no viene en este paquete, porque aquí no está el catálogo de agentes:
  usa una de las seis rutas (`$K --root <proyecto> rutas`).
- Al cerrar cada fase entrega al usuario los artefactos: comprime `_encore_sdd/` en `/tmp/outputs/encorelab-<fase>.zip`
  (o la carpeta de salidas del entorno) y dile qué revisar.

Comandos disponibles: `/encorelab` · `/encoreforge` · `/encoreshift` · `/encorecraft` · `/encorebuild` · `/encoreloop`
(léelos en `references/agents/`).
"""

RUNNER = '''"""Lanzador del kernel EncoreLab sin instalar nada (sandbox de claude.ai o plugin de Claude Code)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from encorelab.cli import main
sys.exit(main())
'''


def export_claude_ai(dest_root: Path, agents: tuple[str, ...] | None = None) -> Path:
    stage = dest_root / "claude-ai" / "encorelab"
    if stage.parent.exists():
        shutil.rmtree(stage.parent)
    stage.mkdir(parents=True)
    desc = DESCRIPTION
    (stage / "SKILL.md").write_text(SKILL_AI.format(desc=desc), encoding="utf-8")
    _copy_kernel(stage / "scripts" / "encorelab", with_skills=False)
    (stage / "scripts" / "run.py").write_text(RUNNER, encoding="utf-8")
    refs = stage / "references" / "agents"
    refs.mkdir(parents=True)
    reg = Registry(SKILLS)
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
