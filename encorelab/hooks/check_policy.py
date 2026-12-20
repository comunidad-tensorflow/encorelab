#!/usr/bin/env python3
"""Hook PreToolUse de Claude Code: hace cumplir la regla no destructiva de EncoreLab.

Bloquea Write/Edit/MultiEdit/NotebookEdit fuera de las carpetas de EncoreLab salvo que
``.encorelab/config.json`` lo permita. Falla cerrado: config ausente, JSON inválido o
tipo incorrecto equivalen a ``allowLegacyEdits: false``.

Registro en ``.claude/settings.json`` (lo crea ``encorelab agents install --claude-hook``):

    {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit",
      "hooks": [{"type": "command",
                 "command": "python3 \\"${CLAUDE_PROJECT_DIR}/.encorelab/hooks/check_policy.py\\""}]}]}}

Limitación conocida: no inspecciona comandos de shell (``sed -i``, ``>``). Para eso,
revise ``git status`` después de cada fase o use el modo de permisos de Claude Code
que pide confirmación antes de ejecutar comandos.

Solo usa la biblioteca estándar; se copia tal cual a ``.encorelab/hooks/``.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

CONFIG_REL = ".encorelab/config.json"
HYPOTHESES_REL = ".encorelab/hypotheses.json"
FIXED = (".encorelab", "_encore_next", "_encore_docs", "_encore_bugs", "_encore_refactor")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def deny(reason: str) -> None:
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def encore_folders(root: Path) -> list[str]:
    out, fwd, nxt = "_encore_sdd", "_encore_forward", "_encore_next"
    try:
        st = json.loads((root / ".encorelab" / "state.json").read_text(encoding="utf-8"))
        out = st.get("output_folder") or out
        fwd = st.get("forward_folder") or fwd
        cand = st.get("next_folder") or nxt
        # la carpeta de la nueva versión debe ser relativa y sin '..' (la fija el brief del usuario)
        if valid_pattern(cand) and "*" not in cand:
            nxt = cand.rstrip("/")
    except (OSError, ValueError):
        pass
    return [*FIXED, out, fwd, nxt]


def glob_to_regex(pattern: str) -> re.Pattern:
    s = re.escape(pattern).replace(r"\*\*", "\0").replace(r"\*", "[^/]*").replace(r"\?", "[^/]").replace("\0", ".*")
    return re.compile(f"^{s}$")


def valid_pattern(p) -> bool:
    return isinstance(p, str) and p and not p.startswith("/") and not re.match(r"^[A-Za-z]:", p) and ".." not in p.split("/")


def decide(payload: dict, root: Path) -> str | None:
    """Devuelve el motivo de bloqueo o None si la escritura está permitida."""
    if payload.get("tool_name") not in WRITE_TOOLS:
        return None
    ti = payload.get("tool_input") or {}
    target = ti.get("file_path") or ti.get("notebook_path")
    if not isinstance(target, str) or not target:
        return None
    abs_t = Path(target) if os.path.isabs(target) else root / target
    try:
        rel = abs_t.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None  # fuera del proyecto: fuera de la jurisdicción de esta política
    if rel == CONFIG_REL:
        return f"La política de EncoreLab prohíbe al agente crear o editar `{CONFIG_REL}`: solo el usuario lo modifica."
    if rel == HYPOTHESES_REL:
        return (f"`{HYPOTHESES_REL}` solo se escribe con `encorelab hypothesis add|check|close`: "
                "el agente declara la hipótesis, el kernel mide el resultado.")
    for f in encore_folders(root):
        if rel == f or rel.startswith(f + "/"):
            return None
    how = f'Para permitirlo, el usuario edita `{CONFIG_REL}`: {{"version": 1, "allowLegacyEdits": true, "allowedPaths": ["<globs>"]}}.'
    cfg_path = root / CONFIG_REL
    if not cfg_path.exists():
        return f"EncoreLab bloquea escribir `{rel}`: `{CONFIG_REL}` no existe (equivale a allowLegacyEdits=false). {how}"
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return f"EncoreLab bloquea escribir `{rel}`: `{CONFIG_REL}` es inválido ({e}); falla cerrada."
    if not isinstance(cfg, dict) or cfg.get("allowLegacyEdits") is not True:
        return f"EncoreLab bloquea escribir `{rel}`: allowLegacyEdits no es true. {how}"
    raw = cfg.get("allowedPaths") or []
    if not isinstance(raw, list) or not raw:
        return None  # liberación total, decidida por el usuario
    pats = [p for p in raw if valid_pattern(p)]
    if not pats:
        return f"EncoreLab bloquea escribir `{rel}`: todos los patrones de allowedPaths son inválidos (absolutos o con ..)."
    if any(glob_to_regex(p).match(rel) for p in pats):
        return None
    return f"EncoreLab bloquea escribir `{rel}`: no coincide con allowedPaths={pats}. Añada el glob en `{CONFIG_REL}` si corresponde."


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        sys.exit(0)
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())
    # Instalado como plugin de Claude Code (activo en todos los proyectos): solo vigila los
    # proyectos donde EncoreLab está inicializado.
    if os.environ.get("ENCORELAB_PLUGIN") and not (root / ".encorelab").is_dir():
        sys.exit(0)
    reason = decide(payload, root)
    if reason:
        deny(reason)
    sys.exit(0)


if __name__ == "__main__":
    main()
