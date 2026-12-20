"""Instalación de agentes en un proyecto legado, con manifiesto SHA-256.

Igual que el original: nunca modifica ni borra archivos preexistentes del
proyecto. Crea ``.encorelab/``, copia los SKILL.md a los directorios de skills de
cada engine y escribe el archivo de entrada (CLAUDE.md, AGENTS.md…) solo si no
existe; si existe, añade un bloque delimitado al final (merge) o no lo toca.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .. import DEFAULT_FORWARD, DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR, WRITABLE_FOLDERS, __version__
from ..state.machine import StateMachine
from .registry import ENGINES, Registry

MANIFEST = f"{ENCORE_DIR}/manifest.json"
HOOK_SRC = Path(__file__).resolve().parent.parent / "hooks" / "check_policy.py"
HOOK_REL = f"{ENCORE_DIR}/hooks/check_policy.py"
CLAUDE_SETTINGS = ".claude/settings.json"


def claude_hook_settings() -> dict:
    return {"hooks": {"PreToolUse": [{
        "matcher": "Write|Edit|MultiEdit|NotebookEdit",
        "hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PROJECT_DIR}/.encorelab/hooks/check_policy.py"'}],
    }]}}
BLOCK_BEGIN = "<!-- encorelab:begin -->"
BLOCK_END = "<!-- encorelab:end -->"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def policy_block(output_folder: str, forward_folder: str, slash: bool) -> str:
    cmd = "/encorelab" if slash else "encorelab"
    folders = ", ".join(f"`{f}/`" for f in (ENCORE_DIR, output_folder, forward_folder, DEFAULT_NEXT, "_encore_docs", "_encore_bugs", "_encore_refactor"))
    p = "/" if slash else ""
    return f"""{BLOCK_BEGIN}
# EncoreLab — re-desarrollar software, otra vez y mejor, con gobierno

Este proyecto tiene instalado **EncoreLab**. Tesis: *el agente declara, el kernel verifica*.
Para empezar o retomar escriba `{cmd}`: lee `{ENCORE_DIR}/state.json` y sigue desde la última
fase cerrada.

**«Continuar» basta.** Si la persona escribe solo «continuar», «sigue», «dale» o algo equivalente, sin comando,
y existe `{ENCORE_DIR}/state.json`: corra `encorelab resume`, lea las últimas entradas de
`{output_folder}/memoria/bitacora.md` y siga con el comando que indica (`Ahora: …`), desde el avance registrado,
sin repetir lo hecho ni volver a preguntar lo que ya está en `memoria/respuestas.md`. En piloto automático
(`state.autopilot`) siga sin pausas; paso a paso, al cerrar la fase pida confirmación.

Los actos también se pueden llamar directo:

| Comando | Acto | Qué hace |
|---|---|---|
| `{p}encorelab` | 0 · Preflight | Brief: camino de entrada, objetivo, métricas, marca, Fiscales |
| `{p}encorenew` | Idea | Ruta nuevo: de una idea a esencia y specs (El Inventor) |
| `{p}encoreforge` | I · Forja | Entiende el sistema: esencia y specs con evidencia + Los Fiscales |
| `{p}encoredatos` | Base de datos | El Bodeguero: entiende la base actual y diseña la nueva con su migración |
| `{p}encoresereno` | Seguridad | El Sereno: ronda al legado (alerta) y control al código nuevo (bloquea) |
| `{p}encoreshift` | II · Giro | Arquitectura futura, stack, migración y plan |
| `{p}encorecraft` | III · Oficio | UX/UI de la nueva versión (si hay interfaz) |
| `{p}encorebuild` | IV · Obra | Construcción ODD verificada y entrega |
| `{p}encoreloop` | Encore | Verificar deriva, otra ronda de Fiscales o un nuevo ciclo |
| `{p}encoreauto` | Piloto automático | Todo el ciclo de una vez; se detiene solo si algo bloquea |
| `{p}encoreresume` | Retomar | Tras `/clear`: dónde quedó el último agente y qué comando sigue |

Cinco caminos (`route` del brief): idea → `nuevo` · idea sobre un sistema → `mejora` (siempre en copia aparte) ·
sistema → `forge` (entender), `evoluciona` (misma tecnología) o `rebuild` (mejor tecnología).

## Regla no destructiva

Nunca borre, modifique ni sobrescriba archivos preexistentes del proyecto. EncoreLab
escribe únicamente en {folders}. Antes de escribir fuera de esas carpetas lea
`{ENCORE_DIR}/config.json` → `allowLegacyEdits` / `allowedPaths`; ausente o inválido
equivale a `false`. Ese archivo lo edita solo el usuario.

## Contrato de los agentes

0. **Memoria compartida.** Al entrar, todo agente corre `encorelab resume` y lee las últimas entradas de
   `{output_folder}/memoria/bitacora.md`: ahí está qué hizo el agente anterior, sus decisiones y lo que quedó
   abierto. El kernel escribe la bitácora en cada `state advance`; el agente deja sus decisiones en el campo
   `decisions` del handoff. Así se puede hacer `/clear` en cualquier momento sin perder el hilo.
   A mitad de una fase larga, registre el avance con `encorelab state checkpoint <agente> clave=valor` (por ejemplo
   `progress=3/7 ultimo=units/pagos`): queda en la bitácora y `resume` lo muestra al que retome.
1. Los hechos del repositorio están en `{ENCORE_DIR}/facts.json` (generado por `encorelab facts`): úselos
   en lugar de re-explorar el árbol.
2. Toda afirmación sobre el sistema se registra como **claim** en `{output_folder}/claims/<agente>.jsonl`
   con evidencia `path:línea`. 🟢 solo si el kernel la puede verificar (`encorelab verify`).
3. Ningún agente termina con "listo": entrega un **handoff** JSON en `{output_folder}/handoffs/` y lo
   valida con `encorelab handoff validate`.
4. El orquestador avanza de fase con `encorelab state advance`, que rechaza la transición si faltan
   artefactos, el handoff es inválido, hay claims 🟢 sin evidencia, Los Fiscales no reconciliaron (modo dual)
   o hay tareas ODD marcadas sin evidencia, o El Sereno encontró riesgos críticos o altos abiertos en el código nuevo.
{BLOCK_END}
"""


def install(project_root: str | Path, agents_root: str | Path, engines: list[str], buckets: tuple[str, ...] = ("core", "extended", "vendored"),
            project: str = "", user: str = "", chat_language: str = "es", doc_language: str = "es",
            output_folder: str = DEFAULT_OUTPUT, forward_folder: str = DEFAULT_FORWARD, merge_entry: bool = True,
            only: list[str] | None = None, claude_hook: bool = False) -> dict:
    root = Path(project_root).resolve()
    reg = Registry(agents_root)
    specs = [a for a in reg.installable(buckets) if not only or a.name in only or a.team in only]
    manifest: dict[str, str] = {}
    created: list[str] = []
    skipped: list[str] = []

    done_dirs: set[str] = set()
    for eng in engines:
        cfg = ENGINES[eng]
        for skills_dir in cfg["skills"]:
            if skills_dir in done_dirs:  # varios engines comparten .agents/skills
                continue
            done_dirs.add(skills_dir)
            for a in specs:
                dest = root / skills_dir / a.name
                if dest.exists():
                    skipped.append(str(dest.relative_to(root)))
                    continue
                shutil.copytree(a.dir, dest)
                for f in dest.rglob("*"):
                    if f.is_file():
                        rel = f.relative_to(root).as_posix()
                        manifest[rel] = _sha(f)
                        created.append(rel)
        entry = cfg["entry"]
        if entry:
            ep = root / entry
            block = policy_block(output_folder, forward_folder, cfg["slash"])
            if not ep.exists():
                ep.parent.mkdir(parents=True, exist_ok=True)
                ep.write_text(block, encoding="utf-8")
                manifest[entry] = _sha(ep)
                created.append(entry)
            elif merge_entry and BLOCK_BEGIN not in ep.read_text(encoding="utf-8", errors="replace"):
                with ep.open("a", encoding="utf-8") as fh:
                    fh.write("\n\n" + block)
                skipped.append(f"{entry} (bloque añadido al final, archivo preexistente)")
            else:
                skipped.append(entry)

    # .encorelab/
    rdir = root / ENCORE_DIR
    rdir.mkdir(exist_ok=True)
    sm = StateMachine(root)
    if not (root / f"{ENCORE_DIR}/state.json").exists():
        sm.state = StateMachine.fresh(project=project or root.name, user=user, chat_language=chat_language,
                                      doc_language=doc_language, output_folder=output_folder,
                                      forward_folder=forward_folder, engines=engines)
        sm.save()
        created.append(f"{ENCORE_DIR}/state.json")
    else:
        sm.state["engines"] = sorted(set(sm.state.get("engines", [])) | set(engines))
        sm.save()
    cfg_path = rdir / "config.json"
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps({"version": 1, "allowLegacyEdits": False, "allowedPaths": []}, indent=2) + "\n", encoding="utf-8")
        created.append(f"{ENCORE_DIR}/config.json")
    (rdir / "version").write_text(__version__ + "\n", encoding="utf-8")
    # hook de política (siempre se copia; se activa en Claude Code con --claude-hook)
    hook_dst = root / HOOK_REL
    hook_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HOOK_SRC, hook_dst)
    manifest[HOOK_REL] = _sha(hook_dst)
    notes: list[str] = []
    if claude_hook:
        sp = root / CLAUDE_SETTINGS
        if not sp.exists():
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(json.dumps(claude_hook_settings(), indent=2) + "\n", encoding="utf-8")
            manifest[CLAUDE_SETTINGS] = _sha(sp)
            created.append(CLAUDE_SETTINGS)
            notes.append("hook PreToolUse activado en .claude/settings.json")
        elif "check_policy.py" in sp.read_text(encoding="utf-8", errors="replace"):
            notes.append("hook PreToolUse ya estaba registrado en .claude/settings.json")
        else:
            notes.append(".claude/settings.json ya existe y EncoreLab no lo modifica; añada a mano este bloque bajo \"hooks\": "
                         + json.dumps(claude_hook_settings()["hooks"]))
    inst = {
        "schema": "encorelab.install/1",
        "version": __version__,
        "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "engines": engines,
        "agents": sorted(a.name for a in specs),
        "buckets": list(buckets),
        "files": manifest,
    }
    old = _load_manifest(root)
    old_files = old.get("files", {}) if old else {}
    inst["files"] = {**old_files, **manifest}
    (root / MANIFEST).write_text(json.dumps(inst, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"created": created, "skipped": skipped, "agents": len(specs), "engines": engines, "notes": notes}


def _load_manifest(root: Path) -> dict | None:
    p = root / MANIFEST
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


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
        elif _sha(p) == h:
            status["intact"].append(rel)
        else:
            status["modified"].append(rel)
    return {"installed": True, "version": m.get("version"), "engines": m.get("engines"), "agents": m.get("agents"), **status}


def uninstall(project_root: str | Path, keep_output: bool = True) -> dict:
    """Elimina solo lo registrado en el manifiesto y no modificado por el usuario."""
    root = Path(project_root).resolve()
    st = manifest_status(root)
    if not st.get("installed"):
        return {"removed": [], "kept": [], "installed": False}
    removed, kept = [], []
    for rel in st["intact"]:
        p = root / rel
        if p.exists():
            p.unlink()
            removed.append(rel)
    kept += st["modified"]
    # directorios de skills vacíos
    for d in sorted({Path(r).parent for r in removed}, key=lambda x: -len(x.parts)):
        dp = root / d
        try:
            while dp != root and dp.exists() and not any(dp.iterdir()):
                dp.rmdir()
                dp = dp.parent
        except OSError:
            pass
    # archivo de entrada con bloque merged: quitar solo el bloque
    for eng in ENGINES.values():
        if not eng["entry"]:
            continue
        ep = root / eng["entry"]
        if ep.exists():
            txt = ep.read_text(encoding="utf-8", errors="replace")
            if BLOCK_BEGIN in txt and BLOCK_END in txt and (eng["entry"] not in removed):
                i, j = txt.index(BLOCK_BEGIN), txt.index(BLOCK_END) + len(BLOCK_END)
                ep.write_text(txt[:i].rstrip() + "\n", encoding="utf-8")
                removed.append(f"{eng['entry']} (solo el bloque EncoreLab)")
    shutil.rmtree(root / ENCORE_DIR, ignore_errors=True)
    removed.append(ENCORE_DIR + "/")
    return {"removed": removed, "kept": kept, "installed": True,
            "note": "Las carpetas de salida (_encore_*) se conservan" if keep_output else ""}
