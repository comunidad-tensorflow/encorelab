"""Instalación de agentes en un proyecto legado, con manifiesto SHA-256.

Igual que el original: nunca modifica ni borra archivos preexistentes del
proyecto. Crea ``.encorelab/``, copia los SKILL.md a los directorios de skills de
cada engine y escribe el archivo de entrada (CLAUDE.md, AGENTS.md…) solo si no
existe; si existe, añade un bloque delimitado al final (merge) o no lo toca.

``update`` (``encorelab update``) pone al día un proyecto ya instalado cuando cambia la versión del kernel: reemplaza
solo lo que EncoreLab instaló y nadie modificó (según el manifiesto), agrega los agentes nuevos y renueva su propio
bloque delimitado del archivo de entrada. Lo que la persona cambió se conserva y se informa.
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


# El hook llama al propio kernel (`encorelab hook policy`): el mismo comando sirve en macOS, Linux y Windows (Git Bash
# o PowerShell), sin depender de que exista `python3` ni de comillas o variables que cada shell expande distinto.
HOOK_MATCHER = "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion"
HOOK_COMMAND = "encorelab hook policy"
HOOK_MARKS = ("check_policy.py", HOOK_COMMAND)   # cómo reconocer un hook de EncoreLab ya registrado (1.4 o 1.5)


def claude_hook_settings() -> dict:
    return {"hooks": {"PreToolUse": [{
        "matcher": HOOK_MATCHER,
        "hooks": [{"type": "command", "command": HOOK_COMMAND}],
    }]}}
BLOCK_BEGIN = "<!-- encorelab:begin -->"
BLOCK_END = "<!-- encorelab:end -->"


def _sha(p: Path) -> str:
    """Huella del contenido sin contar el fin de línea: el mismo archivo con CRLF (Windows, git autocrlf) es el mismo."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _matches(p: Path, recorded: str | None) -> bool:
    """¿El archivo sigue como EncoreLab lo dejó? Acepta también la huella exacta que anotaban las versiones anteriores."""
    if not recorded:
        return False
    return _sha(p) == recorded or hashlib.sha256(p.read_bytes()).hexdigest() == recorded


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
(`state.autopilot`) siga sin pausas ni preguntas; paso a paso, al cerrar la fase pida confirmación.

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
| `{p}encoreauto` | Piloto automático | Todo el ciclo de una vez y sin preguntar: decide, deja cada decisión escrita y sigue |
| `{p}encoreresume` | Retomar | Tras `/clear`: dónde quedó el último agente y qué comando sigue |

Cinco caminos (`route` del brief): idea → `nuevo` · idea sobre un sistema → `mejora` (siempre en copia aparte) ·
sistema → `forge` (entender), `evoluciona` (misma tecnología) o `rebuild` (mejor tecnología).

## Regla no destructiva

Nunca borre, modifique ni sobrescriba archivos preexistentes del proyecto. EncoreLab
escribe únicamente en {folders}. Antes de escribir fuera de esas carpetas lea
`{ENCORE_DIR}/config.json` → `allowLegacyEdits` / `allowedPaths`; ausente o inválido
equivale a `false`. Ese archivo lo edita solo el usuario.

## Piloto automático: decidir sin preguntar

`encorelab mode` dice en qué modo está el proyecto y `encorelab mode paso|piloto` lo cambia. Con piloto automático
(`state.autopilot: true`) **ningún agente le pregunta a la persona, le pide insumos ni espera una confirmación**,
aunque su `SKILL.md` diga lo contrario: elige la opción que mejor sirve al objetivo del brief, la registra con
`encorelab decide add --agent <agente> --question "…" --option "…" --chosen "…" --why "…" --impact alto|medio|bajo`
(`--claim <id>` si resuelve un cacho) y sigue. La persona revisa después en
`{output_folder}/memoria/decisiones-piloto.md` y confirma o cambia cada una con
`encorelab decide review <id> --ok | --change "…"`; esa revisión es solo suya. Lo que nadie decide por ella no se
pregunta ni se ejecuta, queda preparado y anotado: escribir fuera de las carpetas de EncoreLab (salvo en las rutas
que ella liberó en `{ENCORE_DIR}/config.json`, y ahí solo lo que quedó verde en las pruebas), borrar lo que ya
existía, tocar bases o datos reales, enviar material fuera del proyecto, aceptar riesgos, `--force` y todo lo
irreversible. El detalle está en `encorelab/references/piloto-automatico.md`.
Paso a paso (`autopilot: false`): los agentes preguntan lo que necesitan, una pregunta a la vez.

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
            only: list[str] | None = None, claude_hook: bool = False, refresh: bool = False) -> dict:
    """``refresh``: además de instalar lo que falta, reemplaza lo que EncoreLab instaló antes y sigue intacto."""
    root = Path(project_root).resolve()
    reg = Registry(agents_root)
    specs = [a for a in reg.installable(buckets) if not only or a.name in only or a.team in only]
    manifest: dict[str, str] = {}
    created: list[str] = []
    skipped: list[str] = []
    updated: list[str] = []
    kept: list[str] = []
    old = _load_manifest(root)
    old_files: dict[str, str] = dict(old.get("files", {})) if old else {}

    done_dirs: set[str] = set()
    for eng in engines:
        cfg = ENGINES[eng]
        for skills_dir in cfg["skills"]:
            if skills_dir in done_dirs:  # varios engines comparten .agents/skills
                continue
            done_dirs.add(skills_dir)
            for a in specs:
                dest = root / skills_dir / a.name
                rel_dir = dest.relative_to(root).as_posix()
                if dest.exists():
                    if not refresh:
                        skipped.append(rel_dir)
                        continue
                    state = _dir_state(root, dest, a.dir, old_files)
                    if state == "current":
                        for f in _files(dest):          # ya está al día: solo se asegura el registro
                            manifest[f.relative_to(root).as_posix()] = _sha(f)
                        continue
                    if state != "owned":                # la persona lo cambió o no es de EncoreLab: no se toca
                        kept.append(rel_dir)
                        continue
                    for rel in [r for r in old_files if r.startswith(rel_dir + "/")]:
                        old_files.pop(rel, None)
                    shutil.rmtree(dest)
                    _copy_skill(a.dir, dest)
                    updated.append(rel_dir)
                    for f in _files(dest):
                        manifest[f.relative_to(root).as_posix()] = _sha(f)
                    continue
                _copy_skill(a.dir, dest)
                for f in _files(dest):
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
            elif refresh and _replace_block(ep, block):
                updated.append(f"{entry} (bloque EncoreLab)")
                if entry in old_files:                  # el archivo entero era de EncoreLab: sigue siéndolo
                    manifest[entry] = _sha(ep)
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
        wanted = json.dumps(claude_hook_settings(), indent=2) + "\n"
        if not sp.exists():
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(wanted, encoding="utf-8")
            manifest[CLAUDE_SETTINGS] = _sha(sp)
            created.append(CLAUDE_SETTINGS)
            notes.append("hook PreToolUse activado en .claude/settings.json")
        else:
            txt = sp.read_text(encoding="utf-8", errors="replace")
            mine = _matches(sp, old_files.get(CLAUDE_SETTINGS))    # lo creó EncoreLab y nadie lo tocó
            if txt == wanted:
                notes.append("hook PreToolUse ya estaba registrado en .claude/settings.json")
            elif refresh and mine:
                sp.write_text(wanted, encoding="utf-8")
                manifest[CLAUDE_SETTINGS] = _sha(sp)
                updated.append(CLAUDE_SETTINGS)
                notes.append("hook PreToolUse actualizado en .claude/settings.json (ahora también evita preguntas en piloto automático)")
            elif any(m in txt for m in HOOK_MARKS):
                if "AskUserQuestion" in txt and HOOK_COMMAND in txt:
                    notes.append("hook PreToolUse ya estaba registrado en .claude/settings.json")
                else:
                    notes.append(".claude/settings.json tiene el hook de una versión anterior y cambios suyos, así que EncoreLab "
                                 "no lo modifica; para que el hook también evite preguntas en piloto automático, deje su "
                                 "entrada así: " + json.dumps(claude_hook_settings()["hooks"]["PreToolUse"][0]))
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
        "only": list(only) if only else None,
        "claude_hook": bool(claude_hook) or bool(old and old.get("claude_hook")),
        "files": manifest,
    }
    inst["files"] = {**old_files, **manifest}
    (root / MANIFEST).write_text(json.dumps(inst, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"created": created, "skipped": skipped, "updated": updated, "kept": kept, "agents": len(specs),
            "engines": engines, "notes": notes}


IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def _copy_skill(src: Path, dest: Path) -> None:
    shutil.copytree(src, dest, ignore=IGNORE)


def _files(d: Path) -> list[Path]:
    return sorted(f for f in d.rglob("*") if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts)


def _dir_state(root: Path, dest: Path, src: Path, old_files: dict[str, str]) -> str:
    """``current``: idéntico al del paquete · ``owned``: lo instaló EncoreLab y nadie lo tocó · ``foreign``: no se toca."""
    if dest.is_symlink() or not dest.is_dir():
        return "foreign"
    have = {f.relative_to(dest).as_posix(): _sha(f) for f in _files(dest)}
    want = {f.relative_to(src).as_posix(): _sha(f) for f in _files(src)}
    if have == want:
        return "current"
    base = dest.relative_to(root).as_posix()
    if have and all(_matches(dest / rel, old_files.get(f"{base}/{rel}")) for rel in have):
        return "owned"
    return "foreign"


def _replace_block(ep: Path, block: str) -> bool:
    """Renueva el bloque delimitado de EncoreLab dentro del archivo de entrada. Devuelve True si cambió algo."""
    txt = ep.read_text(encoding="utf-8", errors="replace")
    if BLOCK_BEGIN not in txt or BLOCK_END not in txt:
        return False
    i, j = txt.index(BLOCK_BEGIN), txt.index(BLOCK_END) + len(BLOCK_END)
    new = txt[:i] + block.strip("\n") + txt[j:]
    if new == txt:
        return False
    ep.write_text(new, encoding="utf-8")
    return True


def update(project_root: str | Path, agents_root: str | Path) -> dict:
    """Pone al día un proyecto ya instalado: mismos engines, mismos equipos de agentes, sin tocar el estado del ciclo."""
    root = Path(project_root).resolve()
    old = _load_manifest(root)
    if not (root / f"{ENCORE_DIR}/state.json").exists():
        return {"installed": False}
    sm = StateMachine(root)
    engines = [e for e in ((old or {}).get("engines") or sm.state.get("engines") or ["claude-code"]) if e in ENGINES] or ["claude-code"]
    buckets = tuple((old or {}).get("buckets") or ("core",))
    hook = (root / CLAUDE_SETTINGS).exists() and any(
        m in (root / CLAUDE_SETTINGS).read_text(encoding="utf-8", errors="replace") for m in HOOK_MARKS)
    hook = hook or bool((old or {}).get("claude_hook"))
    before = (old or {}).get("version")
    res = install(root, agents_root, engines, buckets=buckets, project=sm.state.get("project", ""),
                  output_folder=sm.state.get("output_folder", DEFAULT_OUTPUT),
                  forward_folder=sm.state.get("forward_folder", DEFAULT_FORWARD),
                  only=(old or {}).get("only") or None, claude_hook=hook and "claude-code" in engines, refresh=True)
    return {"installed": True, "from": before, "to": __version__, **res}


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
        elif _matches(p, h):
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
                rest = txt[j:].lstrip("\n")            # lo que la persona escribió después del bloque se conserva
                ep.write_text((txt[:i].rstrip() + "\n" + ("\n" + rest if rest.strip() else "")).lstrip("\n"), encoding="utf-8")
                removed.append(f"{eng['entry']} (solo el bloque EncoreLab)")
    shutil.rmtree(root / ENCORE_DIR, ignore_errors=True)
    removed.append(ENCORE_DIR + "/")
    return {"removed": removed, "kept": kept, "installed": True,
            "note": "Las carpetas de salida (_encore_*) se conservan" if keep_output else ""}
