"""1.5: piloto automático que no pregunta. El agente decide, el kernel lo deja escrito y la persona revisa."""
import json

import pytest

from encorelab import ENCORE_DIR, decisions as dc
from encorelab.claims.model import Claim
from encorelab.claims.store import ClaimStore
from encorelab.claims.verify import verify_claims
from encorelab.hooks.check_policy import decide
from encorelab.memory import render_resume, resume_view
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli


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


def test_resume_reminds_the_rule_only_in_autopilot(tmp_path):
    _project(tmp_path, autopilot=True)
    dc.add(tmp_path, "¿Qué motor conviene?", "PostgreSQL", "integridad y costo, según el objetivo")
    out = render_resume(resume_view(StateMachine(tmp_path)))
    assert "PILOTO AUTOMÁTICO: no preguntes" in out and "1 por revisar" in out
    assert run_cli(tmp_path, "mode", "paso") == 0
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
    assert "sigue sin preguntar" in capsys.readouterr().out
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
    assert reason and "encorelab decide add" in reason and "encorelab mode paso" in reason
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
    assert dc.summary(tmp_path)["to_apply"] == []
    assert dc.add(tmp_path, "¿Otra duda del ciclo 2?", "la opción A", "rinde más para el objetivo del ciclo")["id"] == "D-004"
