"""Un recorrido por las pantallas de EncoreLab con datos de la persona sin palabras en español.

Lo usa ``test_valores18.py``: si en esas pantallas aparece una palabra en español, la puso el programa. Devuelve pares
``(comando, pantalla)`` y, al final, los archivos ``.md`` que quedaron escritos para la persona.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from encorelab import ENCORE_DIR, assisted
from encorelab.cli import AGENTS_ROOT
from encorelab.state.machine import PHASES, StateMachine
from tests.conftest import FIXTURE, run_cli

WHY = "Qq zz 1 qq zz 2 qq zz 3"           # lo que escribiría la persona: nada que se parezca a una palabra
SQL = ("CREATE TABLE qq_users (id INT, price FLOAT, password TEXT);\n"
       "CREATE TABLE qq_orders (id INT PRIMARY KEY, user_id INT, total FLOAT, notes TEXT);\n")


def _json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return str(path)


def _pantallas(capsys):
    vistas = []

    def ver(root, *args):
        capsys.readouterr()
        try:
            code = run_cli(root, *args)
        except SystemExit as e:
            code = e.code
        got = capsys.readouterr()
        vistas.append((" ".join(str(a) for a in args), got.out + got.err))
        return code
    return vistas, ver


def _textos(vistas, root):
    for f in sorted(Path(root).rglob("*.md")):
        rel = f.relative_to(root).as_posix()
        if not rel.startswith((".claude", ".agents", ".gemini", "src", "AGENTS", "CLAUDE", "GEMINI")) and "/references/" not in rel:
            vistas.append((rel, f.read_text(encoding="utf-8")))


def ciclo(tmp_path, capsys, monkeypatch) -> list[tuple[str, str]]:
    """Todos los comandos del ciclo, con decisiones, hipótesis, base de datos, seguridad y dos ciclos."""
    vistas, ver = _pantallas(capsys)
    root = tmp_path / "qq"
    shutil.copytree(FIXTURE, root)
    (root / "migrations" / "002.sql").write_text(SQL, encoding="utf-8")
    (root / "src" / "k.js").write_text('const password = "qqzzqqzz1";\neval(x);\nconst k = "AKIAABCDEFGHIJKLMNOP";\n', encoding="utf-8")
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    ver(root, "resume"), ver(root, "mode"), ver(root, "doctor")
    ver(root, "init", "--yes", "--project", "Qq", "--route", "rebuild", "--mode", "paso")
    ver(root, "doctor"), ver(root, "resume"), ver(root, "rutas"), ver(root, "brief", "template"), ver(root, "brief", "validate")
    for r in ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift", "medida"):
        ver(root, "rutas", r)
    for m in ("etapa", "piloto", "paso"):
        ver(root, "mode", m, "--by", "human")
    ver(root, "facts"), ver(root, "quality"), ver(root, "security"), ver(root, "db"), ver(root, "odd", "check")
    for c, conf in (("C-qq-001", "inferred"), ("C-qq-002", "confirmed")):
        ver(root, "claims", "add", "--agent", "encore-archaeologist", "--unit", "qq", "--kind", "business_rule",
            "--statement", WHY, "--confidence", conf, "--evidence", "src/server.js:1-2", "--id", c)
    ver(root, "claims", "add", "--agent", "encore-archaeologist", "--unit", "qq", "--kind", "business_rule",
        "--statement", WHY, "--confidence", "gap", "--question", "Qq zz?", "--blocking", "--id", "C-qq-003")
    for sub in (("claims", "list"), ("claims", "lint"), ("verify", "--stamp"), ("metrics",), ("render",),
                ("review", "pack"), ("review", "delivery"), ("parity",), ("state", "checkpoint", "encore-archaeologist", "qq=1")):
        ver(root, *sub)
    st = json.loads((root / ENCORE_DIR / "state.json").read_text(encoding="utf-8"))
    st.update(route="rebuild", ui=True)
    _json(root / ENCORE_DIR / "state.json", st)
    for n in range(40):                                                 # una fase tras otra, hasta cerrar el ciclo
        phase = StateMachine(root).phase
        if phase == "concluido":
            break
        for impact in ("alto", "medio", "bajo") if n in (2, 3, 9) else ():
            ver(root, "decide", "add", "--question", f"Qq zz qq zz qq {n}{impact[0]}?", "--chosen", "Qq", "--option", "Zz", "--why", WHY,
                "--impact", impact)
        if phase == "arquitectura":
            for metric, op, target in (("security.open_blocking", "==", "0"), ("db.open_high", "<=", "0"), ("manual", "", ""),
                                       ("quality.cc_per_function", "<=", "2.5")):
                ver(root, "hypothesis", "add", "--si", "qq 1 zz", "--entonces", "zz 2 qq", "--metric", metric,
                    *(("--op", op, "--target", target) if op else ()))
        if phase == "construccion":
            shutil.copytree(root / "src", root / "_encore_next" / "src")
            shutil.copytree(root / "migrations", root / "_encore_next" / "migrations")
            for sub in (("security", "--target"), ("db", "--target"), ("hypothesis", "check"), ("hypothesis", "list"), ("quality",)):
                ver(root, *sub)
        agent = (PHASES[phase] or {}).get("agent") or "encorelab"
        handoff = _json(root / "_encore_sdd" / "handoffs" / f"{phase}.json", {
            "schema": "encorelab.handoff/1", "agent": agent, "phase": phase, "status": "completed", "summary": WHY,
            "artifacts": [".encorelab/state.json"], "verification": {"result": "passed"}, "open_questions": ["Qq zz?"],
            "risks": ["Qq"], "decisions": ["Qq"], "usage": {"tokens_in": 900_000, "tokens_out": 1_500_000 if n % 2 else 300_000},
            "unresolved": [], "next": {"agent": "none", "reason": WHY}})
        ver(root, "state", "advance", "--handoff", handoff, *(("--force",) if n == 4 else ()))
        ver(root, "resume"), ver(root, "recap"), ver(root, "recap", "--stage"), ver(root, "recap", "--cycle")
        ver(root, "loop", "status"), ver(root, "loop", "new"), ver(root, "medida", "next")
    for args in (("decide", "list"), ("decide", "review", "D-001", "--ok", "--by", "human"),
                 ("decide", "review", "D-002", "--change", "Zz", "--by", "human"),
                 ("decide", "review", "--ok", "--pending", "--impact", "bajo", "--by", "human"),
                 ("decide", "review", "--ok", "--pending", "--impact", "bajo", "--by", "human"), ("decide", "list"),
                 ("hypothesis", "close", "H-003", "--result", "refutada", "--note", WHY, "--by", "human"),
                 ("hypothesis", "close", "H-004", "--result", "descartada", "--note", WHY, "--by", "human"),
                 ("hypothesis", "check"), ("usage",), ("render",), ("metrics",), ("loop", "new"), ("loop", "status"),
                 ("resume",), ("decide", "list"), ("rutas",), ("rutas", "rebuild"), ("doctor",)):
        ver(root, *args)
    _textos(vistas, root)
    return vistas


def medida(tmp_path, capsys, name, need, kind=None, leave=False) -> list[tuple[str, str]]:
    """Una ruta a la medida entera: entrevista, propuesta, rechazo, segunda vuelta, aceptar, etapas y cierre."""
    from tests import test_medida17 as m
    vistas, ver = _pantallas(capsys)
    root = tmp_path / name
    root.mkdir()
    m.project(root, db=True)
    given = {"necesitas": need, "limites": "nada", **({"resultado": kind} if kind else {})}

    def entrevista(change=None):
        for _ in range(40):
            q = (assisted.next_step(root, AGENTS_ROOT) or {}).get("question")
            if not q or q.get("form") == "otra-cosa":
                return
            qid = q["id"]
            options = [o["value"] for o in q["options"] or []]
            value = (given[qid] if given.get(qid) in options else (change or {}).get(qid) or
                     (options[-1 if q["num"] is None else 0] if options else "Qq zz"))
            ver(root, "medida", "answer", qid, value, "--by", "human")
    ver(root, "medida", "next"), ver(root, "medida", "answer", "objetivo", "Qq zz qq")
    entrevista()
    for args in (("medida", "next"), ("rutas",), ("medida", "propose"), ("rutas",), ("medida", "status"), ("medida", "check"),
                 ("medida", "redo", "--reason", "Qq zz", "--by", "human"), ("medida", "next")):
        ver(root, *args)
    entrevista({"quitar": "encore-dba"})
    for args in (("medida", "next"), ("medida", "answer", "mismas", "si", "--by", "human"), ("medida", "propose"),
                 ("medida", "accept", "--by", "human"), ("resume",), ("rutas",), ("mode",), ("medida", "mode", "seguidas", "--by", "human")):
        ver(root, *args)
    for n in (1, 2, 3):
        route = assisted.load(root)
        if route["status"] not in ("aceptada", "en-curso"):
            break
        ver(root, "medida", "start"), ver(root, "medida", "status"), ver(root, "resume"), ver(root, "rutas")
        if leave:
            ver(root, "medida", "leave", "--reason", "Qq zz", "--by", "human")
            break
        ver(root, "medida", "close")
        m.decide_now(root, route["stages"][n - 1]["agent"], "Qq zz qq zz qq zz?")
        ver(root, "medida", "close", "--handoff", str(m.fulfil(root, m.stage_of(root, n))))
    for args in (("medida", "next"), ("medida", "answer", "exito-final", "si", "--by", "human"), ("medida", "status"),
                 ("recap",), ("resume",), ("rutas",)):
        ver(root, *args)
    _textos(vistas, root)
    return vistas
