"""1.5: piloto automático que no pregunta. El agente decide, el kernel lo deja escrito y la persona revisa."""
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, db, decisions as dc, hypothesis as hy, security
from encorelab.brief import TEMPLATE
from encorelab.claims.model import Claim
from encorelab.claims.store import ClaimStore
from encorelab.claims.verify import verify_claims
from encorelab.hooks.check_policy import decide
from encorelab.memory import render_resume, resume_view
from encorelab.state import machine
from encorelab.state.machine import GateError, StateMachine
from tests.conftest import run_cli

REPO = Path(__file__).resolve().parent.parent


def _project(root, autopilot=True, phase="datos"):
    sm = StateMachine(root)
    sm.state = StateMachine.fresh(project="demo")
    sm.state["autopilot"] = autopilot
    sm.state["phase"] = phase
    sm.save()
    return sm


def _read(p):
    return p.read_text(encoding="utf-8")


def test_add_validates_and_numbers(tmp_path):
    with pytest.raises(ValueError):                         # sin proyecto no hay dónde dejarla
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva")
    _project(tmp_path)
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿?", "algo", "porque sí, es lo mejor para el objetivo")
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "", "no deja corta la base nueva")
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "sí")
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva", impact="enorme")
    d = dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva",
               options=["menos de 1 millón", "más de 10 millones"], impact="alto")
    assert d["id"] == "D-001" and d["status"] == "pendiente" and d["mode"] == "piloto"
    assert d["agent"] == "encore-dba" and d["phase"] == "datos"          # el agente de la fase, si no se indica
    assert d["options"] == ["menos de 1 millón", "más de 10 millones"]
    assert dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")["id"] == "D-002"
    md = _read(tmp_path / "_encore_sdd" / "memoria" / "decisiones-piloto.md")
    assert "D-001" in md and "Por revisar: 2" in md and "menos de 1 millón" in md
    assert "decisión D-001" in _read(tmp_path / "_encore_sdd" / "memoria" / "bitacora.md")
    # una opción de una sola letra vale: basta con que no esté vacía
    assert dc.add(tmp_path, "¿Variante A o variante B del flujo?", "A", "es la que cumple el objetivo con menos pasos")["chosen"] == "A"


def test_gap_claim_becomes_assumption_never_confirmed(tmp_path):
    _project(tmp_path)
    store = ClaimStore(tmp_path / "_encore_sdd")
    store.append("encore-dba", Claim(id="C-db-001", unit="db", kind="data", statement="Volumen de la tabla pedidos",
                                     confidence="gap", source_agent="encore-dba", blocking=True,
                                     question="¿Cuánto pesa la tabla pedidos?"))
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva", claim="C-no-999")
    assert dc.load(tmp_path) == []                                         # una claim inexistente no deja la decisión a medias
    dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva", claim="C-db-001")
    c = store.load("encore-dba")[0]
    assert c.confidence == "inferred" and c.history[-1]["by"] == "piloto"
    assert verify_claims(tmp_path, [c])["passed"]                          # el supuesto no rompe la verificación
    c.confidence = "confirmed"                                             # y no sirve como evidencia para subir a firme
    assert verify_claims(tmp_path, [c])["suggestions"]
    v = resume_view(StateMachine(tmp_path))
    assert v["questions"]["blocking"] == 0 and v["questions"]["answered"][0]["assumed"]
    assert "resuelto por supuesto" in render_resume(v)


def test_review_is_human_only_and_feeds_answers(tmp_path):
    _project(tmp_path)
    store = ClaimStore(tmp_path / "_encore_sdd")
    store.append("encore-dba", Claim(id="C-db-001", unit="db", kind="data", statement="Volumen de la tabla pedidos",
                                     confidence="gap", source_agent="encore-dba", question="¿Cuánto pesa?"))
    dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva", claim="C-db-001")
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    with pytest.raises(ValueError):
        dc.review(tmp_path, "D-001", "ok", by="encore-dba")                # un agente no revisa sus propias decisiones
    with pytest.raises(ValueError):
        dc.review(tmp_path, "D-001", "change")                             # cambiar exige decir a qué
    with pytest.raises(ValueError):
        dc.review(tmp_path, "D-009", "ok")
    assert dc.review(tmp_path, "D-002", "ok")["status"] == "confirmada"
    d = dc.review(tmp_path, "D-001", "change", "pesa 200 mil filas y no crece", "dato del DBA")
    assert d["status"] == "cambiada" and d["review"]["value"].startswith("pesa 200 mil")
    c = store.load("encore-dba")[0]
    assert c.status == "validated" and c.history[-1]["by"] == "human"
    assert "pesa 200 mil" in _read(tmp_path / "_encore_sdd" / "memoria" / "respuestas.md")
    s = dc.summary(tmp_path)
    assert s["pending"] == [] and s["confirmed"] == 1 and s["to_apply"] == ["D-001"]


def test_resume_reminds_the_rule_only_in_autopilot(tmp_path, capsys):
    _project(tmp_path, autopilot=True)
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert "PILOTO AUTOMÁTICO: no preguntes" in out and "1 por revisar" in out
    # 1.5: con el ciclo en curso, salir del piloto es solo de la persona (antes bastaba `mode paso`)
    assert run_cli(tmp_path, "mode", "paso") == 2 and "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "mode", "paso", "--by", "piloto") == 2
    assert StateMachine(tmp_path).state["autopilot"] is True
    assert run_cli(tmp_path, "mode", "paso", "--by", "human") == 0
    assert StateMachine(tmp_path).state["autopilot"] is False
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert "PILOTO AUTOMÁTICO" not in out and "paso a paso" in out


def test_mode_command_updates_state_and_setup(tmp_path, capsys):
    assert run_cli(tmp_path, "mode") == 1                                  # sin proyecto
    _project(tmp_path, autopilot=False)
    (tmp_path / ENCORE_DIR / "setup.json").write_text(json.dumps({"autopilot": False}), encoding="utf-8")
    assert run_cli(tmp_path, "mode", "piloto") == 0
    assert StateMachine(tmp_path).state["autopilot"] is True
    assert json.loads(_read(tmp_path / ENCORE_DIR / "setup.json"))["autopilot"] is True
    assert StateMachine(tmp_path).status()["autopilot"] is True
    capsys.readouterr()
    assert run_cli(tmp_path, "mode", "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"autopilot": True, "mode": "piloto"}


def test_cli_decide_add_list_review(tmp_path, capsys):
    _project(tmp_path)
    assert run_cli(tmp_path, "decide", "add", "--question", "¿Qué motor conviene?", "--chosen", "PostgreSQL") == 2
    assert run_cli(tmp_path, "decide", "add", "--question", "¿Qué motor conviene?", "--option", "MySQL", "--chosen", "PostgreSQL",
                   "--why", "integridad y costo, según el objetivo", "--impact", "alto") == 0
    assert "sigue sin esperar respuesta" in capsys.readouterr().out
    assert run_cli(tmp_path, "decide") == 0
    assert "D-001" in capsys.readouterr().out
    assert run_cli(tmp_path, "decide", "list", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["pending"] == ["D-001"] and data["decisions"][0]["options"] == ["MySQL", "PostgreSQL"]
    assert run_cli(tmp_path, "decide", "review", "D-001") == 2             # falta --ok o --change
    assert run_cli(tmp_path, "decide", "review", "D-001", "--ok", "--by", "encore-dba") == 2
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "review", "D-001", "--ok") == 2     # en piloto y sin terminal, nadie firma por la persona
    assert "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "decide", "review", "D-001", "--ok", "--by", "human") == 0
    assert run_cli(tmp_path, "decide", "list", "--pending") == 0
    assert "Sin decisiones por revisar" in capsys.readouterr().out


def test_hook_blocks_questions_only_while_autopilot_cycle_runs(tmp_path):
    ask = {"tool_name": "AskUserQuestion", "tool_input": {"questions": [{"question": "¿Cuál base?"}]}}
    assert decide(ask, tmp_path) is None                                   # proyecto sin EncoreLab
    _project(tmp_path, autopilot=False)
    assert decide(ask, tmp_path) is None                                   # paso a paso: se puede preguntar
    _project(tmp_path, autopilot=True)
    reason = decide(ask, tmp_path)
    # 1.5: el motivo lo lee el modelo, así que ya no dice cómo quitar el bloqueo ni invita a preguntar por escrito
    assert reason and "encorelab decide add" in reason and "no lo cambies tú" in reason
    assert "encorelab mode" not in reason and "escríbela en tu respuesta" not in reason
    for tool in ("ask_user", "request_user_input"):                        # las de Gemini CLI y Codex
        assert decide({"tool_name": tool, "tool_input": {}}, tmp_path) == reason
    _project(tmp_path, autopilot=True, phase="concluido")
    assert decide(ask, tmp_path) is None                                   # ciclo cerrado: ya no bloquea
    (tmp_path / ENCORE_DIR / "state.json").write_text("{ roto", encoding="utf-8")
    assert decide(ask, tmp_path) is None                                   # ante la duda, no bloquea preguntas
    # el archivo de decisiones solo lo escribe el kernel
    (tmp_path / ENCORE_DIR / "state.json").unlink()
    _project(tmp_path, autopilot=True)
    w = {"tool_name": "Write", "tool_input": {"file_path": ".encorelab/decisions.json"}}
    assert "encorelab decide add" in decide(w, tmp_path)


def test_changed_decisions_carry_to_next_cycle(tmp_path):
    sm = _project(tmp_path, phase="concluido")
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    dc.add(tmp_path, "¿Se conserva el borrado lógico?", "sí", "evita perder historia, según el objetivo")
    dc.add(tmp_path, "¿Stack del frontend?", "React", "es lo que el equipo ya conoce, según el brief")
    dc.review(tmp_path, "D-001", "ok")
    dc.review(tmp_path, "D-002", "change", "no, borrado físico con auditoría")
    sm = StateMachine(tmp_path)
    assert sm.new_cycle("probar") == 2
    sm.save()
    kept = {d["id"]: d for d in dc.load(tmp_path)}
    assert set(kept) == {"D-002", "D-003"}                                 # la confirmada queda en el archivo del ciclo
    assert kept["D-002"]["applied_cycle"] == 2 and kept["D-003"]["status"] == "pendiente"
    arch = json.loads(_read(tmp_path / ENCORE_DIR / "cycles" / "01" / "decisions.json"))
    assert len(arch["decisions"]) == 3
    assert "borrado físico con auditoría" in _read(tmp_path / "_encore_sdd" / "memoria" / "aprendizajes.md")
    # 1.5: lo que la persona cambió sigue «por aplicar» durante todo el ciclo que lo aplica (antes quedaba vacío aquí)
    assert dc.summary(tmp_path)["to_apply"] == ["D-002"]
    assert dc.add(tmp_path, "¿Otra duda del ciclo 2?", "la opción A", "rinde más para el objetivo del ciclo")["id"] == "D-004"


def test_changed_decision_is_shown_during_the_cycle_that_applies_it(tmp_path, capsys):
    _project(tmp_path, phase="concluido")
    dc.add(tmp_path, "¿Se conserva el borrado lógico?", "sí", "evita perder historia, según el objetivo")
    dc.review(tmp_path, "D-001", "change", "no, borrado físico con auditoría")
    sm = StateMachine(tmp_path)
    sm.new_cycle("aplicar lo que cambió la persona")
    sm.state["phase"] = "arquitectura"
    sm.save()
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "list") == 0
    assert "la persona indicó (por aplicar): no, borrado físico con auditoría" in capsys.readouterr().out
    assert run_cli(tmp_path, "decide", "list", "--to-apply") == 0
    assert "D-001" in capsys.readouterr().out
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert "1 cambiada(s) por aplicar" in out and "Aplica en este ciclo lo que la persona cambió: D-001" in out
    assert "por aplicar en el ciclo 2" in _read(tmp_path / "_encore_sdd" / "memoria" / "decisiones-piloto.md")
    # cuando el agente deja constancia ya no está por aplicar, y el encore siguiente la deja en el archivo
    assert run_cli(tmp_path, "decide", "applied", "D-001", "--note", "borrado físico y tabla de auditoría") == 0
    sm = StateMachine(tmp_path)
    sm.state["phase"] = "concluido"
    sm.save()
    assert dc.summary(tmp_path)["to_apply"] == []
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "list") == 0
    out = capsys.readouterr().out
    assert "la persona indicó: no, borrado físico" in out and "(por aplicar)" not in out
    sm = StateMachine(tmp_path)
    sm.new_cycle("otra ronda")
    sm.save()
    assert dc.load(tmp_path) == []
    assert json.loads(_read(tmp_path / ENCORE_DIR / "cycles" / "02" / "decisions.json"))["decisions"][0]["id"] == "D-001"


def test_ids_are_never_reused_and_past_cycles_stay_in_the_report(tmp_path):
    _project(tmp_path, phase="concluido")
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    dc.add(tmp_path, "¿Stack del frontend?", "React", "es lo que el equipo ya conoce, según el brief")
    assert [d["status"] for d in dc.confirm(tmp_path, ["D-001", "D-002"])] == ["confirmada", "confirmada"]
    sm = StateMachine(tmp_path)
    sm.new_cycle("todo confirmado")
    sm.save()
    assert dc.load(tmp_path) == []                                         # el ciclo nuevo parte sin decisiones vivas
    d = dc.add(tmp_path, "¿Otra duda del ciclo 2?", "la opción A", "rinde más para el objetivo del ciclo")
    assert d["id"] == "D-003"                                              # D-001 ya nombra otra decisión en el archivo
    md = _read(tmp_path / "_encore_sdd" / "memoria" / "decisiones-piloto.md")
    assert "## Ciclos anteriores" in md and "| D-001 | 01 |" in md and "PostgreSQL" in md
    with pytest.raises(ValueError):
        dc.add(tmp_path, "¿Una con id repetido a mano?", "la opción B", "no debería poder pisar la archivada", did="D-001")
    # ni borrando el registro vivo y su respaldo se vuelve a D-001
    (tmp_path / dc.FILE).unlink()
    (tmp_path / dc.BACKUP).unlink()
    assert dc.add(tmp_path, "¿Y después de borrarlo todo?", "seguir numerando", "los ids viejos ya están en la bitácora")["id"] == "D-004"


# ------------------------------------------------------------------ el registro no se pierde
def _add_cmd(root, i):
    return [sys.executable, "-m", "encorelab", "--root", str(root), "decide", "add", "--question", f"¿Duda número {i} del ciclo?",
            "--chosen", f"opción {i}", "--why", "es la que mejor sirve al objetivo del brief"]


def test_parallel_adds_from_subprocesses_keep_every_decision(tmp_path):
    _project(tmp_path)
    env = {**os.environ, "PYTHONPATH": str(REPO), "PYTHONIOENCODING": "utf-8"}
    procs = [subprocess.Popen(_add_cmd(tmp_path, i), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
             for i in range(8)]
    for p in procs:
        out, err = p.communicate(timeout=120)
        assert p.returncode == 0, err.decode("utf-8", "replace")
    items = dc.load(tmp_path)
    assert sorted(d["id"] for d in items) == [f"D-{i:03d}" for i in range(1, 9)]       # ni perdidas ni ids repetidos
    assert sorted(d["chosen"] for d in items) == sorted(f"opción {i}" for i in range(8))
    assert dc.problem(tmp_path) is None and not (tmp_path / dc.LOCK).exists()
    assert json.loads(_read(tmp_path / dc.BACKUP)) == json.loads(_read(tmp_path / dc.FILE))
    assert "Por revisar: 8" in _read(tmp_path / "_encore_sdd" / "memoria" / "decisiones-piloto.md")
    assert not list((tmp_path / ENCORE_DIR).glob(".decisions.json.*.tmp"))               # sin temporales olvidados


def test_stale_lock_is_removed_and_a_live_one_is_respected(tmp_path, monkeypatch):
    _project(tmp_path)
    lock = tmp_path / dc.LOCK
    lock.write_text("999999 murió sin soltarlo\n", encoding="utf-8")
    old = lock.stat().st_mtime - dc.LOCK_STALE - 5
    os.utime(lock, (old, old))
    assert dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")["id"] == "D-001"
    assert not lock.exists()
    lock.write_text("1 otro proceso escribiendo\n", encoding="utf-8")        # reciente: se espera el turno y se avisa
    monkeypatch.setattr(dc, "LOCK_WAIT", 0.2)
    with pytest.raises(ValueError, match="otro proceso"):
        dc.add(tmp_path, "¿Stack del frontend?", "React", "es lo que el equipo ya conoce, según el brief")
    assert lock.exists() and len(dc.load(tmp_path)) == 1                    # ni se pisa el candado ajeno ni se escribe


def test_truncated_log_is_never_overwritten(tmp_path, capsys):
    _project(tmp_path)
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    dc.add(tmp_path, "¿Stack del frontend?", "React", "es lo que el equipo ya conoce, según el brief")
    p = tmp_path / dc.FILE
    good = p.read_bytes()
    broken = good[:len(good) // 2]                                         # un corte a mitad de escritura
    p.write_bytes(broken)
    with pytest.raises(dc.DamagedLog, match="dañado"):
        dc.add(tmp_path, "¿Otra duda?", "la opción A", "rinde más para el objetivo del ciclo")
    with pytest.raises(ValueError):
        dc.review(tmp_path, "D-001", "ok")
    with pytest.raises(ValueError):
        dc.carry_over(tmp_path, 1)
    assert p.read_bytes() == broken and (tmp_path / dc.BACKUP).read_bytes() == good    # nadie lo pisó; el respaldo sigue
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "add", "--question", "¿Otra duda del ciclo?", "--chosen", "la opción A",
                   "--why", "rinde más para el objetivo del ciclo") == 2
    assert "decisions.json.bak" in capsys.readouterr().err
    assert run_cli(tmp_path, "decide", "list") == 1                        # no se muestra como «sin decisiones»
    assert "dañado" in capsys.readouterr().err
    assert dc.summary(tmp_path)["damaged"] and "⚠ Decisiones:" in render_resume(resume_view(StateMachine(tmp_path)))
    p.write_bytes((tmp_path / dc.BACKUP).read_bytes())                     # lo que el mensaje dice que hagas
    assert dc.add(tmp_path, "¿Otra duda?", "la opción A", "rinde más para el objetivo del ciclo")["id"] == "D-003"
    # borrado con respaldo: tampoco se empieza de cero en silencio
    p.unlink()
    with pytest.raises(dc.DamagedLog, match="respaldo"):
        dc.add(tmp_path, "¿Y ahora?", "la opción B", "rinde más para el objetivo del ciclo")
    assert not p.exists()


# ------------------------------------------------------------------ lo que solo firma la persona
def _secret_in_new_code(root):
    (root / "_encore_next").mkdir(exist_ok=True)
    (root / "_encore_next" / "config.py").write_text('password = "superSecreto123"\n', encoding="utf-8")


def test_accepting_a_risk_needs_the_person_in_autopilot(tmp_path, capsys):
    _project(tmp_path, phase="control")
    _secret_in_new_code(tmp_path)
    assert run_cli(tmp_path, "security", "--target") == 1
    out = capsys.readouterr().out
    assert "Aceptar un riesgo es solo de la persona" in out and "security accept" not in out
    reason = security.gate_reasons(tmp_path, "target")[0]
    assert "sin corregir" in reason and "security accept" not in reason and "solo de la persona" in reason
    fid = json.loads(_read(tmp_path / ENCORE_DIR / "security-target.json"))["findings"][0]["id"]
    note = "valor de prueba, no es un secreto real"
    assert run_cli(tmp_path, "security", "accept", fid, "--note", note) == 2            # nadie firma por la persona
    assert "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "security", "accept", fid, "--note", note, "--by", "encore-sereno") == 2
    assert "solo de la persona" in capsys.readouterr().err
    assert security.accepted(tmp_path) == {} and security.gate_reasons(tmp_path, "target")
    assert run_cli(tmp_path, "security", "accept", fid, "--note", note, "--by", "human") == 0
    assert security.accepted(tmp_path)[fid]["by"] == "human" and security.gate_reasons(tmp_path, "target") == []
    with pytest.raises(ValueError):
        security.accept(tmp_path, "SEC-otro", note, by="piloto")
    # la base de datos sigue la misma regla
    assert run_cli(tmp_path, "db", "accept", "DB-001", "--note", note) == 2
    assert "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "db", "accept", "DB-001", "--note", note, "--by", "piloto") == 2
    assert db.accepted(tmp_path) == {}
    assert run_cli(tmp_path, "db", "accept", "DB-001", "--note", note, "--by", "human") == 0
    assert db.accepted(tmp_path)["DB-001"]["by"] == "human"


def test_step_by_step_still_suggests_accepting(tmp_path, capsys):
    _project(tmp_path, autopilot=False, phase="control")
    _secret_in_new_code(tmp_path)
    assert run_cli(tmp_path, "security", "--target") == 1
    assert "security accept" in capsys.readouterr().out
    assert "security accept" in security.gate_reasons(tmp_path, "target")[0]
    fid = json.loads(_read(tmp_path / ENCORE_DIR / "security-target.json"))["findings"][0]["id"]
    assert run_cli(tmp_path, "security", "accept", fid, "--note", "valor de prueba, no es un secreto real") == 0
    assert security.accepted(tmp_path)[fid]["by"] == "human"               # queda quién firmó (antes, la constante «persona»)


def test_force_is_refused_in_autopilot(tmp_path, capsys):
    _project(tmp_path, phase="datos")
    assert run_cli(tmp_path, "state", "advance", "--force") == 1
    assert "no se fuerza una compuerta" in capsys.readouterr().out
    assert StateMachine(tmp_path).phase == "datos"
    with pytest.raises(GateError, match="no se fuerza"):
        StateMachine(tmp_path).advance(force=True)
    _project(tmp_path, autopilot=False, phase="datos")                     # paso a paso: forzar sigue siendo de la persona
    assert run_cli(tmp_path, "state", "advance", "--force") == 0
    assert StateMachine(tmp_path).phase != "datos"


def _gap(root, cid="C-db-001"):
    store = ClaimStore(root / "_encore_sdd")
    store.append("encore-dba", Claim(id=cid, unit="db", kind="data", statement="Volumen de la tabla pedidos",
                                     confidence="gap", source_agent="encore-dba", blocking=True,
                                     question="¿Cuánto pesa la tabla pedidos?"))
    return store


def test_pilot_cannot_answer_a_gap_without_leaving_a_decision(tmp_path, capsys):
    _project(tmp_path)
    store = _gap(tmp_path)
    for who in ("piloto", "encore-dba"):
        assert run_cli(tmp_path, "claims", "answer", "C-db-001", "--confidence", "ojimetro", "--note", "más de 10 millones",
                       "--by", who) == 2
        assert "decide add --claim C-db-001" in capsys.readouterr().err
    assert store.load("encore-dba")[0].confidence == "gap" and dc.load(tmp_path) == []
    # el camino del piloto deja la decisión; el de la persona, la respuesta
    assert run_cli(tmp_path, "decide", "add", "--question", "¿Cuánto pesa la tabla pedidos?", "--chosen", "más de 10 millones",
                   "--why", "no deja corta la base nueva", "--claim", "C-db-001") == 0
    c = store.load("encore-dba")[0]
    assert c.confidence == "inferred" and len(dc.load(tmp_path)) == 1
    # reclasificar una claim que ya no es un cacho sigue permitido a un agente (verificación de deriva del encore)
    assert run_cli(tmp_path, "claims", "answer", "C-db-001", "--confidence", "cacho", "--by", "encoreloop") == 0
    assert run_cli(tmp_path, "claims", "answer", "C-db-001", "--confidence", "ojimetro", "--note", "pesa 200 mil filas",
                   "--by", "human") == 0
    assert store.load("encore-dba")[0].status == "validated"


def test_confirming_keeps_a_verified_claim_green(tmp_path):
    _project(tmp_path)
    store = _gap(tmp_path)
    dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva", claim="C-db-001")
    cs = store.load("encore-dba")
    cs[0].reclassify("confirmed", "el volcado de estructura lo confirmó", by="encore-dba")   # se verificó después
    store.save("encore-dba", cs)
    dc.review(tmp_path, "D-001", "ok")
    c = store.load("encore-dba")[0]
    assert c.confidence == "confirmed" and c.status == "validated"         # confirmar no la baja a 🟡
    dc.review(tmp_path, "D-001", "change", "pesa 200 mil filas y no crece")
    assert store.load("encore-dba")[0].confidence == "inferred"            # cambiar el valor sí


class _Tty:
    def isatty(self):
        return True


def test_who_signs_when_a_person_is_at_the_terminal(tmp_path, monkeypatch, capsys):
    """conftest deja toda la suite sin terminal; aquí se simula una, con y sin sesión de asistente."""
    monkeypatch.setattr(machine, "sys", types.SimpleNamespace(stdin=_Tty(), stdout=_Tty()))
    for name in machine.ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    assert machine.person_at_terminal()
    review = ("decide", "review", "D-001", "--ok")
    add = lambda: dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo", did="D-001")
    # piloto encendido, ciclo sin empezar, persona en su terminal: firma sin flag
    _project(tmp_path, phase="init")
    add()
    assert run_cli(tmp_path, *review) == 0
    # la misma terminal dentro de una sesión de asistente: quien teclea es el agente
    for name in machine.ASSISTANT_ENV:
        (tmp_path / dc.FILE).unlink(); (tmp_path / dc.BACKUP).unlink()
        add()
        monkeypatch.setenv(name, "1")
        assert not machine.person_at_terminal()
        assert run_cli(tmp_path, *review) == 2 and "--by human" in capsys.readouterr().err
        monkeypatch.delenv(name)
    # con el ciclo en curso el flag se exige siempre: tener terminal no dice quién teclea
    _project(tmp_path, phase="datos")
    assert run_cli(tmp_path, *review) == 2 and "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "mode", "paso") == 2
    assert run_cli(tmp_path, *review, "--by", "human") == 0
    # fuera del piloto automático nada cambia: firma la persona
    _project(tmp_path, autopilot=False, phase="datos")
    (tmp_path / dc.FILE).unlink(); (tmp_path / dc.BACKUP).unlink()
    add()
    assert run_cli(tmp_path, *review) == 0


@pytest.mark.parametrize("phase", ["init", "concluido", "datos"])
def test_an_agent_cannot_switch_the_pilot_off_to_sign_for_the_person(tmp_path, monkeypatch, capsys, phase):
    """Sin esto bastaba con `mode paso` antes de empezar (o al concluir) para firmar después sin `--by human`."""
    monkeypatch.setattr(machine, "sys", types.SimpleNamespace(stdin=_Tty(), stdout=_Tty()))   # hay terminal...
    monkeypatch.setenv("CLAUDECODE", "1")                                                       # ...pero teclea el asistente
    _project(tmp_path, phase=phase)
    assert run_cli(tmp_path, "mode", "paso") == 2
    err = capsys.readouterr().err
    assert "--by human" in err and "decide add" in err
    assert StateMachine(tmp_path).state["autopilot"] is True
    assert run_cli(tmp_path, "mode", "piloto") == 0                         # quedarse en piloto no pide nada
    assert run_cli(tmp_path, "mode") == 0                                   # mirar el modo, tampoco
    assert run_cli(tmp_path, "mode", "paso", "--by", "human") == 0          # la persona sí puede
    assert StateMachine(tmp_path).state["autopilot"] is False


def test_a_person_at_the_terminal_leaves_the_pilot_before_the_cycle_starts(tmp_path, monkeypatch):
    monkeypatch.setattr(machine, "sys", types.SimpleNamespace(stdin=_Tty(), stdout=_Tty()))
    for name in machine.ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    _project(tmp_path, phase="init")
    assert run_cli(tmp_path, "mode", "paso") == 0                           # ciclo sin empezar y persona delante: sin flag
    assert StateMachine(tmp_path).state["autopilot"] is False


def test_non_boolean_autopilot_is_off_everywhere(tmp_path, capsys):
    sm = _project(tmp_path, autopilot=False)
    for odd in ("false", "true", 1, "sí"):
        state = json.loads(_read(sm.path))
        state["autopilot"] = odd
        sm.path.write_text(json.dumps(state), encoding="utf-8")
        loaded = StateMachine(tmp_path)
        assert loaded.state["autopilot"] is False and loaded.status()["autopilot"] is False
        assert loaded.notes and "true o false" in loaded.notes[0]
        assert decide({"tool_name": "AskUserQuestion", "tool_input": {}}, tmp_path) is None          # el hook
        assert resume_view(loaded)["autopilot"] is False and "PILOTO AUTOMÁTICO" not in render_resume(resume_view(loaded))
        assert db.run(tmp_path)["autopilot"] is False
        assert hy.gate_reasons(tmp_path, "arquitectura", "rebuild") == hy.gate_reasons(tmp_path, "arquitectura", "rebuild", autopilot=False)
        capsys.readouterr()
        assert run_cli(tmp_path, "mode", "--json") == 0
        io = capsys.readouterr()
        assert json.loads(io.out) == {"autopilot": False, "mode": "paso"} and "true o false" in io.err
    assert dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")["mode"] == "paso"
    assert run_cli(tmp_path, "mode", "paso") == 0                          # y queda guardado como booleano
    assert json.loads(_read(sm.path))["autopilot"] is False and StateMachine(tmp_path).notes == []


# ------------------------------------------------------------------ revisar varias a la vez
def test_bulk_review_confirms_several_behind_the_same_guard(tmp_path, capsys):
    _project(tmp_path)
    for i, impact in enumerate(("bajo", "bajo", "medio", "alto"), 1):
        dc.add(tmp_path, f"¿Duda número {i} del ciclo?", f"opción {i}", "es la que mejor sirve al objetivo del brief", impact=impact)
    assert run_cli(tmp_path, "decide", "review", "D-001", "D-002", "--ok") == 2          # nadie firma por la persona
    assert "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "decide", "review", "--ok", "--pending") == 2
    assert run_cli(tmp_path, "decide", "review", "D-001", "D-002", "--change", "otra cosa", "--by", "human") == 2   # --change va sola
    assert run_cli(tmp_path, "decide", "review", "D-001", "D-099", "--ok", "--by", "human") == 2
    assert "no confirmé ninguna" in capsys.readouterr().err and len(dc.summary(tmp_path)["pending"]) == 4
    assert run_cli(tmp_path, "decide", "review", "D-001", "D-002", "--ok", "--by", "human") == 0
    assert dc.summary(tmp_path)["pending"] == ["D-003", "D-004"]
    assert run_cli(tmp_path, "decide", "review", "--ok", "--pending", "--impact", "medio", "--by", "human") == 0
    assert dc.summary(tmp_path)["pending"] == ["D-004"]                    # la de impacto alto sigue esperando
    assert run_cli(tmp_path, "decide", "review", "--ok", "--pending", "--impact", "bajo", "--by", "human") == 0
    assert "Sin decisiones por revisar de impacto bajo" in capsys.readouterr().out
    assert run_cli(tmp_path, "decide", "review", "--ok", "--pending", "--by", "human") == 0
    assert dc.summary(tmp_path)["pending"] == [] and dc.summary(tmp_path)["confirmed"] == 4
    with pytest.raises(ValueError):
        dc.confirm(tmp_path, ["D-001"], by="encore-dba")


# ------------------------------------------------------------------ el objetivo delante de quien decide
def test_resume_and_report_put_the_objective_in_front(tmp_path):
    _project(tmp_path)
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    missing = "Objetivo del brief: aún sin objetivo. Fíjalo en el brief antes de decidir lo demás."
    assert missing in render_resume(resume_view(StateMachine(tmp_path)))
    (tmp_path / ENCORE_DIR / "setup.json").write_text(json.dumps({"objective_hint": "Vender por internet"}), encoding="utf-8")
    assert "Objetivo que dio la persona al empezar (el brief aún no lo fija): Vender por internet" in render_resume(
        resume_view(StateMachine(tmp_path)))
    brief = {"objective": "Migrar la tienda sin perder pedidos", "success_metrics": ["paridad 100 %", "cero críticos abiertos"]}
    (tmp_path / ENCORE_DIR / "brief.json").write_text(json.dumps(brief), encoding="utf-8")
    line = "Objetivo del brief: Migrar la tienda sin perder pedidos · Métricas: paridad 100 %; cero críticos abiertos"
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert line in out and "manda la opción conservadora" in out
    dc.add(tmp_path, "¿Stack del frontend?", "React", "es lo que el equipo ya conoce, según el brief")
    md = _read(tmp_path / "_encore_sdd" / "memoria" / "decisiones-piloto.md")
    assert f"> {line}" in md and "manda la opción conservadora" in md      # la misma línea encabeza el informe
    _project(tmp_path, autopilot=False)
    assert "Objetivo del brief" not in render_resume(resume_view(StateMachine(tmp_path)))


# ------------------------------------------------------------------ el estado solo lo escribe el kernel
def test_state_show_says_when_there_is_no_project(tmp_path, capsys):
    assert run_cli(tmp_path, "state", "show") == 1
    io = capsys.readouterr()
    assert json.loads(io.out) == {"initialized": False} and "encorelab init --yes" in io.err
    assert not (tmp_path / ENCORE_DIR).exists()
    assert run_cli(tmp_path, "mode", "piloto") == 1
    assert "encorelab init --yes --autopilot" in capsys.readouterr().out
    assert run_cli(tmp_path, "resume") == 0 and "encorelab init --yes" in capsys.readouterr().out
    with pytest.raises(ValueError, match="encorelab init --yes"):
        dc.add(tmp_path, "¿Cuánto pesa la tabla pedidos?", "más de 10 millones", "no deja corta la base nueva")
    _project(tmp_path, phase="arquitectura")
    assert run_cli(tmp_path, "state", "show") == 0
    st = json.loads(capsys.readouterr().out)
    assert st["initialized"] is True and st["phase"] == "arquitectura" and st["next_folder"] == "_encore_next"


def test_state_set_next_and_set_replace_hand_edits(tmp_path, capsys):
    assert run_cli(tmp_path, "state", "set-next", "_encore_next") == 1     # sin proyecto no se crea un estado de la nada
    assert run_cli(tmp_path, "state", "set", "user_name=Ana") == 1
    assert not (tmp_path / ENCORE_DIR).exists()
    _project(tmp_path, phase="construccion")
    assert run_cli(tmp_path, "state", "set-next", "apps/nueva") == 2       # otra carpeta la fija el brief, no este comando
    assert "la fija el brief" in capsys.readouterr().err
    for bad in ("../fuera", "/tmp/x", "."):
        assert run_cli(tmp_path, "state", "set-next", bad) == 2
    (tmp_path / ENCORE_DIR / "brief.json").write_text(json.dumps({"target_path": "apps\\nueva"}), encoding="utf-8")
    assert run_cli(tmp_path, "state", "set-next", "apps/nueva") == 0
    assert StateMachine(tmp_path).state["next_folder"] == "apps/nueva"
    assert run_cli(tmp_path, "state", "set-next", "_encore_next") == 0     # la de fábrica vale siempre
    assert StateMachine(tmp_path).state["next_folder"] == "_encore_next"
    assert run_cli(tmp_path, "state", "set", "user_name=Ana Soto", "answer_mode=file", "project=Tienda nueva") == 0
    st = StateMachine(tmp_path).state
    assert st["user_name"] == "Ana Soto" and st["answer_mode"] == "file" and st["project"] == "Tienda nueva"
    assert st["phase"] == "construccion" and st["events"][-1] == {**st["events"][-1], "type": "set",
                                                                 "fields": ["answer_mode", "project", "user_name"]}
    for bad in ("autopilot=false", "phase=concluido", "next_folder=src", "answer_mode=otro", "user_name=", "sin-igual"):
        assert run_cli(tmp_path, "state", "set", bad) == 2, bad
    st = StateMachine(tmp_path).state
    assert st["autopilot"] is True and st["phase"] == "construccion" and st["next_folder"] == "_encore_next"


# ------------------------------------------------------------------ hipótesis: ni compuertas vacías ni callejones
def _quality(root, before, after=None):
    data = {"before": before, **({"after": after} if after is not None else {})}
    (root / ENCORE_DIR / "quality.json").write_text(json.dumps(data), encoding="utf-8")


def test_autopilot_gates_need_a_hypothesis_the_kernel_measures(tmp_path, capsys):
    _project(tmp_path, phase="arquitectura")
    assert run_cli(tmp_path, "hypothesis", "add", "--si", "medimos el uso con una encuesta", "--entonces", "la gente lo usa más") == 0
    h = hy.load(tmp_path)[0]
    assert h["metric"] == "manual" and h["author"] == "piloto"             # sin terminal y en piloto, no firma «human»
    reason = hy.gate_reasons(tmp_path, "arquitectura", "rebuild", autopilot=True)
    assert reason and "métrica que mida el kernel" in reason[0]
    assert hy.gate_reasons(tmp_path, "arquitectura", "rebuild", autopilot=False) == []      # paso a paso: la cierra la persona
    # `check` dice lo mismo que la compuerta de entrega: la manual queda para la persona y no frena
    capsys.readouterr()
    assert run_cli(tmp_path, "hypothesis", "check") == 0
    assert "Quedan para la persona" in capsys.readouterr().out
    rep = hy.check(tmp_path)
    assert rep["open"] == [] and rep["for_person"] == ["H-001"]
    assert hy.gate_reasons(tmp_path, "entrega", "rebuild", autopilot=True) == []
    hy.add(tmp_path, "validamos toda entrada", "no quedan críticos ni altos", "security.open_blocking", "==", "0")
    assert hy.gate_reasons(tmp_path, "arquitectura", "rebuild", autopilot=True) == []
    _project(tmp_path, autopilot=False, phase="arquitectura")
    assert run_cli(tmp_path, "hypothesis", "check") == 1                   # paso a paso: siguen sin resolver
    assert hy.add(tmp_path, "medimos el tiempo de caja", "baja la espera", "manual")["author"] == "human"


def test_relative_target_needs_a_baseline_that_exists(tmp_path):
    args = ("separar reglas", "baja la complejidad", "quality.cc_per_function", "<=", "-30%")
    _project(tmp_path, autopilot=False, phase="arquitectura")
    assert hy.add(tmp_path, *args)["id"] == "H-001"                        # paso a paso, aún sin medir: se acepta
    _quality(tmp_path, {"cc_per_function": 0, "test_ratio": None})
    with pytest.raises(ValueError, match="objetivo absoluto"):
        hy.add(tmp_path, *args)                                            # la línea base es 0: no se podría medir nunca
    with pytest.raises(ValueError, match="objetivo absoluto"):
        hy.add(tmp_path, "agregar pruebas", "sube la razón de pruebas", "quality.test_ratio", ">=", "+20%")
    _quality(tmp_path, {"cc_per_function": 4.0})
    assert hy.add(tmp_path, *args)["id"] == "H-002"
    (tmp_path / ENCORE_DIR / "quality.json").unlink()
    _project(tmp_path, autopilot=True, phase="arquitectura")
    with pytest.raises(ValueError, match="encorelab quality"):
        hy.add(tmp_path, *args)                                            # en piloto, primero la línea base
    sm = _project(tmp_path, autopilot=False, phase="arquitectura")
    sm.state["route"] = "nuevo"
    sm.save()
    with pytest.raises(ValueError, match="no hay legado"):
        hy.add(tmp_path, *args)
    assert hy.add(tmp_path, "separar reglas", "la complejidad queda acotada", "quality.cc_per_function", "<=", "2.5")["id"] == "H-003"


def test_pilot_withdraws_only_what_the_kernel_could_not_measure(tmp_path, capsys):
    _project(tmp_path, autopilot=False, phase="arquitectura")
    hy.add(tmp_path, "agregar pruebas", "sube la razón de pruebas", "quality.test_ratio", ">=", "+20%")     # H-001
    hy.add(tmp_path, "medimos el uso con una encuesta", "la gente lo usa más", "manual")                     # H-002
    hy.add(tmp_path, "validamos toda entrada", "no quedan críticos ni altos", "security.open_blocking", "==", "0")  # H-003
    close = lambda hid, result="descartada", by="piloto": run_cli(
        tmp_path, "hypothesis", "close", hid, "--result", result, "--by", by, "--note", "el legado no tiene pruebas: no hay línea base")
    assert close("H-001") == 2                                             # paso a paso: solo la persona
    _project(tmp_path, autopilot=True, phase="entrega")
    capsys.readouterr()
    assert close("H-001") == 2 and "encorelab quality" in capsys.readouterr().err      # aún no se intentó medir
    _quality(tmp_path, {"test_ratio": None}, {"test_ratio": 0.4})
    reason = hy.gate_reasons(tmp_path, "entrega", "rebuild", autopilot=True)[0]
    assert "H-001" in reason and "H-003" in reason and "--by piloto" in reason and "solo de la persona" in reason
    assert close("H-001", result="confirmada") == 2                        # nunca confirmar ni refutar
    assert close("H-002") == 2 and "la cierra la persona" in capsys.readouterr().err   # una manual no se retira
    assert close("H-003") == 2 and "todavía no se intentó medir" in capsys.readouterr().err
    assert close("H-001") == 0
    assert "queda la decisión D-001" in capsys.readouterr().out
    h = hy.load(tmp_path)[0]
    assert h["status"] == "descartada" and h["closed_by"] == "piloto" and h["decision"] == "D-001"
    d = dc.load(tmp_path)[0]
    assert d["status"] == "pendiente" and "H-001" in d["question"]         # queda para que la persona la revise
    # retirar no basta para entregar: tiene que quedar algo medido
    (tmp_path / ENCORE_DIR / "security-target.json").write_text(json.dumps({"open_blocking": 0, "total": 0}), encoding="utf-8")
    assert hy.gate_reasons(tmp_path, "entrega", "rebuild", autopilot=True) == []
    data = json.loads(_read(tmp_path / hy.FILE))
    data["hypotheses"] = [x for x in data["hypotheses"] if x["id"] != "H-003"]
    (tmp_path / hy.FILE).write_text(json.dumps(data), encoding="utf-8")
    assert "no quedó ninguna hipótesis medida" in hy.gate_reasons(tmp_path, "entrega", "rebuild", autopilot=True)[0]


# ------------------------------------------------------------------ la base de datos: comandos que nadie ejecuta solo
def _engines(root, deps, autopilot, output=None):
    root.mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text(json.dumps({"dependencies": deps}), encoding="utf-8")
    (root / ENCORE_DIR).mkdir(exist_ok=True)
    state = {"autopilot": autopilot, **({"output_folder": output} if output else {})}
    (root / ENCORE_DIR / "state.json").write_text(json.dumps(state), encoding="utf-8")
    return db.run(root)


def test_db_requests_always_say_who_they_are_for(tmp_path, capsys):
    deps = {"mongoose": "^8", "ioredis": "^5"}
    piloto = _engines(tmp_path / "piloto", deps, True)
    assert set(piloto["engines"]) >= {"mongodb", "redis"}
    assert piloto["requests"][0].startswith("Opcional, para la persona después. No lo pidas ni lo ejecutes")
    assert "nunca te conectes a una base real" in piloto["requests"][0] and "encorelab decide add" in piloto["requests"][0]
    paso = _engines(tmp_path / "paso", deps, False)
    assert paso["requests"][0] == "Pídele esto a la persona (no lo ejecutes tú):"
    assert paso["requests"][1:] == piloto["requests"][1:]
    # Redis: dos comandos sueltos que corren igual en PowerShell, cmd y bash, sin tuberías ni redirecciones
    redis = [r.split(":", 1)[1].strip() for r in piloto["requests"] if r.startswith("redis:")]
    assert redis[:2] == ["redis-cli INFO keyspace", "redis-cli --scan --count 1000"]
    assert all(ch not in cmd for cmd in redis[:2] for ch in "|><;&") and "_encore_sdd/inputs/db/redis.txt" in redis[2]
    assert "sin valores" in redis[2] and "<id>" in redis[2]                 # sigue pidiendo nombres, no datos de personas
    assert any("_encore_sdd/inputs/db/mongo.json" in r for r in piloto["requests"])
    capsys.readouterr()
    assert run_cli(tmp_path / "piloto", "db") == 0
    out = capsys.readouterr().out
    assert "Opcional, para la persona después. No lo pidas ni lo ejecutes" in out and "· redis: redis-cli INFO keyspace" in out
    md = _read(tmp_path / "piloto" / "_encore_sdd" / "datos" / "esquema-detectado.md")
    assert "No lo pidas ni lo ejecutes" in md and "- redis: redis-cli --scan --count 1000" in md


def test_dump_commands_use_the_real_output_folder_quoted_when_needed(tmp_path):
    rep = _engines(tmp_path / "a", {"pg": "^8", "mysql2": "^3", "better-sqlite3": "^9", "ioredis": "^5"}, False, output="mis docs")
    cmds = {}
    for r in rep["requests"][1:]:
        cmds.setdefault(r.split(":", 1)[0], []).append(r.split(":", 1)[1].strip())
    assert cmds["postgresql"] == ['pg_dump --schema-only --no-owner --no-privileges -d <base> -f "mis docs/inputs/db/schema.sql"']
    assert cmds["mysql"] == ['mysqldump --no-data --routines --triggers --events "--result-file=mis docs/inputs/db/schema.sql" <base>']
    assert cmds["sqlite"] == ["""sqlite3 <archivo.db> ".output 'mis docs/inputs/db/schema.sql'" ".schema\""""]
    assert "mis docs/inputs/db/redis.txt" in cmds["redis"][2]
    assert (tmp_path / "a" / "mis docs" / "inputs" / "db").is_dir() and not (tmp_path / "a" / "_encore_sdd").exists()
    md = _read(tmp_path / "a" / "mis docs" / "datos" / "esquema-detectado.md")
    assert "Déjalo en `mis docs/inputs/db/`" in md and "_encore_sdd" not in md
    # sin espacios no hay comillas de más, y la carpeta sigue siendo la del proyecto
    rep = _engines(tmp_path / "b", {"pg": "^8"}, False, output="documentacion")
    assert rep["requests"][1] == "postgresql: pg_dump --schema-only --no-owner --no-privileges -d <base> -f documentacion/inputs/db/schema.sql"
    # un nombre que ninguna consola escribe igual: el volcado sale al lado y se mueve
    lines = db.request_lines("sqlite", "doc's/inputs/db")
    assert lines[0] == 'sqlite: sqlite3 <archivo.db> ".output schema.sql" ".schema"' and "doc's/inputs/db/" in lines[1]


# ------------------------------------------------------------------ de punta a punta, solo con lo que el piloto puede correr
def _pilot(root, *args):
    """Un comando como lo corre el piloto: nunca firma por la persona, ni fuerza una compuerta, ni acepta un riesgo."""
    assert "--force" not in args and "accept" not in args and "human" not in args, args
    return run_cli(root, *args)


def test_pilot_reaches_the_end_of_the_cycle_with_its_own_commands(tmp_path, capsys):
    root = tmp_path / "idea"
    root.mkdir()
    out = root / "_encore_sdd"
    count = [0]

    def doc(rel, text="# documento\n"):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return f"_encore_sdd/{rel}"

    def handoff(agent, phase, artifacts, nxt):
        count[0] += 1
        h = {"schema": "encorelab.handoff/1", "agent": agent, "phase": phase, "status": "completed",
             "summary": f"Fase {phase} cerrada por {agent} con sus artefactos verificados.", "artifacts": artifacts,
             "verification": {"command": "encorelab verify", "result": "passed", "evidence": "sin violaciones"},
             "open_questions": [], "risks": [], "unresolved": [], "next": {"agent": nxt, "reason": "fase cerrada"}}
        p = out / "handoffs" / f"{count[0]:03d}-{agent}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
        return str(p)

    def phase():
        return StateMachine(root).phase

    # la persona prepara el proyecto, deja una apuesta relativa al legado y enciende el piloto
    assert run_cli(root, "init", "--bare", "--project", "idea") == 0
    assert run_cli(root, "hypothesis", "add", "--si", "agregamos pruebas a cada módulo", "--entonces",
                   "sube la razón entre pruebas y código", "--metric", "quality.test_ratio", "--op", ">=", "--target", "+20%") == 0
    assert run_cli(root, "mode", "piloto") == 0
    # desde aquí, solo el piloto
    assert _pilot(root, "state", "advance") == 0
    brief = json.loads(json.dumps(TEMPLATE))
    brief.update({"project": "idea", "objective": "Agendar horas de una peluquería sin llamadas", "route": "nuevo", "wave": 3,
                  "idea": "App para agendar horas en una peluquería", "success_metrics": ["cero críticos de seguridad"],
                  "decision": {"choice": "create", "why": "no existe nada aún"}, "ui": False, "database": False})
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    assert _pilot(root, "brief", "validate") == 0
    assert _pilot(root, "decide", "add", "--question", "¿La app necesita interfaz propia en este ciclo?", "--option", "sí",
                  "--chosen", "no, primero la lógica de la agenda", "--why", "es lo que el objetivo pide medir primero") == 0
    assert _pilot(root, "state", "advance", "--handoff", handoff("encore-strategist", "preflight", [doc("brief.md")], "encore-inventor")) == 0
    assert phase() == "ideacion"
    doc("units/agenda/spec.md")
    assert _pilot(root, "verify") == 0
    assert _pilot(root, "state", "advance", "--handoff", handoff("encore-inventor", "ideacion", [doc("esencia.md")], "encore-architect")) == 0
    # arquitectura: una hipótesis manual (queda para la persona) y una que mide el kernel
    assert _pilot(root, "hypothesis", "add", "--si", "medimos el uso con una encuesta", "--entonces", "la gente agenda más por la app") == 0
    assert _pilot(root, "hypothesis", "add", "--si", "validamos toda entrada del formulario", "--entonces",
                  "no quedan hallazgos críticos ni altos", "--metric", "security.open_blocking", "--op", "==", "--target", "0") == 0
    arts = [doc("target/architecture.md"), doc("target/plan.md")]
    assert _pilot(root, "state", "advance", "--handoff", handoff("encore-architect", "arquitectura", arts, "encore-developer")) == 0
    assert phase() == "construccion"                                       # sin interfaz ni base: directo a construir
    nxt = root / "_encore_next"
    (nxt / "tests").mkdir(parents=True)
    (nxt / "agenda.py").write_text("def agendar(hora):\n    if hora < 9:\n        return None\n    return hora\n", encoding="utf-8")
    (nxt / "tests" / "test_agenda.py").write_text("from agenda import agendar\n\n\ndef test_agendar():\n    assert agendar(10) == 10\n",
                                                  encoding="utf-8")
    task = doc("build/tasks/agenda.md", "# Agenda\n\n- [x] T-001 Agendar una hora · claims: nuevo: primera versión · "
               "acepta: agenda dentro del horario · evidencia: pytest pasa 1 prueba · hipotesis: H-003\n")
    assert _pilot(root, "verify") == 0
    assert _pilot(root, "state", "advance", "--handoff", handoff("encore-developer", "construccion", [task], "encore-sereno")) == 0
    assert _pilot(root, "security", "--target") == 0
    assert _pilot(root, "state", "advance", "--handoff", handoff("encore-sereno", "control", [doc("seguridad/entrega.md")], "encore-reviewer")) == 0
    assert phase() == "entrega"
    # entrega: la apuesta relativa no se puede medir (el legado no tenía pruebas); la manual no frena
    assert _pilot(root, "quality") == 0
    assert _pilot(root, "hypothesis", "check") == 1
    last = handoff("encore-reviewer", "entrega", [doc("build/delivery-report.md")], "none")
    capsys.readouterr()
    assert _pilot(root, "state", "advance", "--handoff", last) == 1
    rejected = capsys.readouterr().out
    assert "H-001" in rejected and "H-002" not in rejected and "--by piloto" in rejected
    assert _pilot(root, "hypothesis", "close", "H-001", "--result", "descartada", "--by", "piloto",
                  "--note", "el legado no tiene pruebas: no hay línea base") == 0
    assert _pilot(root, "hypothesis", "check") == 0
    assert _pilot(root, "state", "advance", "--handoff", last) == 0
    assert phase() == "concluido"
    # lo que el piloto decidió y lo que dejó para la persona queda a la vista
    st = StateMachine(root).state
    assert not [e for e in st["events"] if e.get("forced") or e["type"] == "gate_overridden"]
    assert security.accepted(root) == {} and db.accepted(root) == {}
    assert dc.summary(root)["pending"] == ["D-001", "D-002"]
    assert {h["id"]: h["status"] for h in hy.load(root)} == {"H-001": "descartada", "H-002": "abierta", "H-003": "confirmada"}
    capsys.readouterr()
    assert _pilot(root, "resume") == 0
    text = capsys.readouterr().out
    assert "Ciclo concluido" in text and "2 por revisar" in text and "H-002" in text


# ------------------------------------------------------------------ ajustes finales de la 1.5
@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="necesita una carpeta sin permiso de escritura")
def test_decisions_in_a_read_only_folder_fail_at_once_with_the_cause(tmp_path, monkeypatch):
    _project(tmp_path)
    monkeypatch.setattr(dc, "LOCK_WAIT", 60.0)                              # si esperara el turno, la prueba tardaría un minuto
    folder = tmp_path / ENCORE_DIR
    folder.chmod(0o555)
    try:
        with pytest.raises(ValueError) as e:
            dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
        assert "sin permiso" in str(e.value) and "otro proceso" not in str(e.value)
    finally:
        folder.chmod(0o755)


def test_resume_says_what_to_update_and_when_the_block_is_pending(tmp_path, monkeypatch):
    from encorelab import __version__
    from encorelab.agents.installer import CLAUDE_SETTINGS
    monkeypatch.setenv("ENCORELAB_HOME", str(tmp_path / "casa"))
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    out = render_resume(resume_view(StateMachine(root)))
    assert "encorelab update" not in out and "Bloqueo de Claude Code pendiente" not in out
    version = root / ENCORE_DIR / "version"
    version.write_text("1.4.0\n", encoding="utf-8")                         # agentes de una versión anterior
    out = render_resume(resume_view(StateMachine(root)))
    assert "corre `encorelab update`" in out and "actualiza el kernel" not in out
    version.write_text("99.0.0\n", encoding="utf-8")                        # proyecto de un kernel más nuevo
    v = resume_view(StateMachine(root))
    out = render_resume(v)
    assert v["kernel_older"] is True and "actualiza el kernel" in out and "encorelab upgrade" in out
    assert "No corras `encorelab update`" in out and "para ponerlos al día" not in out
    version.write_text(__version__ + "\n", encoding="utf-8")
    sp = root / CLAUDE_SETTINGS                                              # la persona tocó settings.json y falta el fin de turno
    doc = json.loads(_read(sp))
    del doc["hooks"]["Stop"]
    doc["permissions"] = {"allow": ["Bash(ls:*)"]}
    sp.write_text(json.dumps(doc), encoding="utf-8")
    v = resume_view(StateMachine(root))
    assert v["hook_pending"] and "Bloqueo de Claude Code pendiente" in render_resume(v)


def test_the_init_wizard_does_not_ask_inside_an_assistant_session(tmp_path, monkeypatch):
    import encorelab.setup_wizard as sw
    monkeypatch.setenv("ENCORELAB_HOME", str(tmp_path / "casa"))
    monkeypatch.setattr(sw.sys, "stdin", _Tty())                            # una terminal de verdad...
    monkeypatch.setattr("builtins.input", lambda *a, **k: pytest.fail("el asistente de init preguntó"))
    monkeypatch.setenv("CLAUDECODE", "1")                                   # ...dentro de una sesión de Claude Code
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "init", "--primary", "claude") == 0                # sin --yes: igual no pregunta
    assert (root / ENCORE_DIR / "state.json").is_file()


def test_a_decision_changed_in_this_cycle_waits_for_the_next_encore(tmp_path):
    _project(tmp_path, phase="arquitectura")
    dc.add(tmp_path, "¿Se conserva el borrado lógico?", "sí", "evita perder historia, según el objetivo")
    dc.review(tmp_path, "D-001", "change", "no, borrado físico con auditoría")
    s = dc.summary(tmp_path)
    assert s["to_apply"] == ["D-001"] and s["to_apply_now"] == []            # todavía no se abre el encore que la aplica
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert "Lo que la persona cambió en D-001 se aplica en el siguiente encore (/encoreloop evolve)" in out
    assert "Aplica en este ciclo" not in out                                 # lo mismo que dice `decide review`
    sm = StateMachine(tmp_path)
    sm.state["phase"] = "concluido"
    sm.save()
    sm = StateMachine(tmp_path)
    sm.new_cycle("aplicar lo que cambió la persona")
    sm.save()
    assert dc.summary(tmp_path)["to_apply_now"] == ["D-001"]
    assert "Aplica en este ciclo lo que la persona cambió: D-001" in render_resume(resume_view(StateMachine(tmp_path)))
