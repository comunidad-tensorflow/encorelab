"""Empaquetado de EncoreLab para los productos de Anthropic.

- ``plugin``    → plugin de **Claude Code** (``.claude-plugin/plugin.json`` + ``skills/`` planos +
  ``bin/encorelab`` en el PATH + hook de política que solo actúa donde existe ``.encorelab/``).
  Prueba local: ``claude --plugin-dir dist/encorelab-plugin``; comandos ``/encorelab:encoreforge`` etc.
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
    (out / "bin").mkdir()
    shim = out / "bin" / "encorelab"
    shim.write_text('#!/bin/sh\n# EncoreLab kernel (plugin de Claude Code)\n'
                    'DIR="$(cd "$(dirname "$0")/.." && pwd)"\n'
                    'PYTHONPATH="$DIR/lib${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m encorelab "$@"\n', encoding="utf-8")
    shim.chmod(shim.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    (out / "hooks").mkdir()
    (out / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{
        "matcher": "Write|Edit|MultiEdit|NotebookEdit",
        "hooks": [{"type": "command",
                   "command": 'ENCORELAB_PLUGIN=1 python3 "${CLAUDE_PLUGIN_ROOT}/lib/encorelab/hooks/check_policy.py"'}],
    }]}}, indent=2) + "\n", encoding="utf-8")
    mk = dest_root / ".claude-plugin"
    mk.mkdir(parents=True, exist_ok=True)
    (mk / "marketplace.json").write_text(json.dumps({
        "name": "encorelab", "owner": {"name": "André Santiago"},
        "metadata": {"description": "Marketplace local de EncoreLab", "version": __version__},
        "plugins": [{"name": "encorelab", "source": "./encorelab-plugin", "description": DESCRIPTION,
                     "version": __version__}],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "README.md").write_text(
        "# EncoreLab — plugin de Claude Code\n\n"
        "Instalar: `/plugin marketplace add <carpeta dist>` y luego `/plugin install encorelab@encorelab`.\n\n"
        "Prueba local: `claude --plugin-dir ./encorelab-plugin`. Instalación desde un marketplace: "
        "`/plugin marketplace add <repo>` y `/plugin install encorelab@<marketplace>`.\n\n"
        "Comandos: `/encorelab:encorelab` (entrada) · `/encorelab:encoreforge` · `/encorelab:encoreshift` · "
        "`/encorelab:encorecraft` · `/encorelab:encorebuild` · `/encorelab:encoreloop`.\n\n"
        "El ejecutable `encorelab` queda en el PATH del shell de Claude Code (`bin/`). El hook de política "
        "solo actúa en proyectos con `.encorelab/`.\n", encoding="utf-8")
    return out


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
- Al cerrar cada fase entrega al usuario los artefactos: comprime `_encore_sdd/` en `/tmp/outputs/encorelab-<fase>.zip`
  (o la carpeta de salidas del entorno) y dile qué revisar.

Comandos disponibles: `/encorelab` · `/encoreforge` · `/encoreshift` · `/encorecraft` · `/encorebuild` · `/encoreloop`
(léelos en `references/agents/`).
"""

RUNNER = '''"""Lanzador del kernel EncoreLab dentro del sandbox (sin instalar nada)."""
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
