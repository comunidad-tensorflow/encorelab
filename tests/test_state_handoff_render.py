import json
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR
from encorelab.claims.model import Claim, Evidence
from encorelab.claims.store import ClaimStore
from encorelab.render.markdown import BEGIN, END, render_all, splice_block
from encorelab.state.handoff import validate_handoff
from encorelab.state.machine import GateError, StateMachine
from tests.conftest import run_cli


def _handoff(root: Path, agent="encore-scout", phase="reconocimiento", status="completed", **over):
    h = {"schema": "encorelab.handoff/1", "agent": agent, "phase": phase, "status": status,
         "summary": "Inventario interpretado: 3 módulos, Express + PostgreSQL, sin CI.",
         "artifacts": ["_encore_sdd/inventory.md"],
         "verification": {"command": "encorelab facts", "result": "passed", "evidence": "facts.json generado"},
         "open_questions": [], "risks": [], "unresolved": [],
         "next": {"agent": "encore-archaeologist", "reason": "módulos identificados"}}
    h.update(over)
    return h


def write_brief(root: Path, **over):
    from encorelab.brief import TEMPLATE
    b = json.loads(json.dumps(TEMPLATE))
    b.update({"objective": "Entender y modernizar la tienda legada sin romper pedidos",
              "success_metrics": ["paridad 100% en escenarios de pedidos"],
              "decision": {"choice": "reengineer", "why": "la lógica de negocio funciona y está probada"}})
    b.update(over)
    (root / ENCORE_DIR).mkdir(exist_ok=True)
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(b), encoding="utf-8")
    (root / "_encore_sdd").mkdir(exist_ok=True)
    (root / "_encore_sdd/brief.md").write_text("# Brief\n", encoding="utf-8")
    return b


def _pass_preflight(root: Path, sm, **over):
    write_brief(root, **over)
    sm.advance(_handoff(root, agent="encore-strategist", phase="preflight", artifacts=["_encore_sdd/brief.md"],
                        verification={"command": "encorelab brief validate", "result": "passed", "evidence": "ok"},
                        next={"agent": "encore-scout", "reason": "brief aprobado"}), None)


def test_handoff_rejects_done(legacy):
    (legacy / "_encore_sdd").mkdir()
    (legacy / "_encore_sdd/inventory.md").write_text("# inv\n", encoding="utf-8")
    assert validate_handoff(legacy, _handoff(legacy)) == []
    errs = validate_handoff(legacy, _handoff(legacy, summary="done"))
    assert any("summary" in e for e in errs)
    errs = validate_handoff(legacy, _handoff(legacy, artifacts=["_encore_sdd/no-existe.md"]))
    assert any("no existe" in e for e in errs)
    errs = validate_handoff(legacy, _handoff(legacy, verification={"result": "failed"}))
    assert any("passed" in e for e in errs)
    errs = validate_handoff(legacy, _handoff(legacy, status="completed", unresolved=["falta X"]))
    assert any("unresolved" in e for e in errs)
    errs = validate_handoff(legacy, _handoff(legacy, status="blocked"))
    assert any("blocked" in e for e in errs)


def test_state_machine_gates(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(legacy)
    assert sm.phase == "init"
    sm.advance()  # init → preflight no exige handoff
    assert sm.phase == "preflight"
    _pass_preflight(legacy, sm)
    sm.save()
    assert sm.phase == "reconocimiento"
    # sin facts ni inventory ni handoff → rechazada
    with pytest.raises(GateError) as ei:
        sm.advance(None, None)
    assert any("handoff" in r for r in ei.value.reasons)
    assert run_cli(legacy, "facts") == 0
    h = _handoff(legacy)
    sm.advance(h, None)
    assert sm.phase == "excavacion" and sm.state["completed"] == ["preflight", "reconocimiento"]
    # excavación exige claims verificadas y code-analysis.md
    with pytest.raises(GateError) as ei:
        sm.advance(_handoff(legacy, agent="encore-archaeologist", phase="excavacion"), None)
    reasons = " ".join(ei.value.reasons)
    assert "code-analysis.md" in reasons and "verificación" in reasons
    # force deja rastro en el log de eventos
    sm.advance(_handoff(legacy, agent="encore-archaeologist", phase="excavacion"), None, force=True)
    assert sm.state["events"][-1]["type"] == "gate_overridden"


def test_cli_end_to_end_claims_verify_render(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    assert run_cli(legacy, "facts") == 0
    assert run_cli(legacy, "claims", "add", "--agent", "encore-archaeologist", "--unit", "auth", "--kind", "business_rule",
                   "--confidence", "confirmed", "--statement", "Contraseña mínima de 8 caracteres",
                   "--evidence", "src/auth/auth.service.js:1-8", "--stamp") == 0
    assert run_cli(legacy, "claims", "add", "--agent", "encore-detective", "--unit", "auth", "--kind", "business_rule",
                   "--confidence", "gap", "--statement", "Bloqueo tras intentos fallidos",
                   "--question", "¿Dónde vive el bloqueo?", "--blocking") == 0
    assert run_cli(legacy, "verify") == 0
    assert run_cli(legacy, "metrics") == 0
    assert run_cli(legacy, "render") == 0
    out = legacy / "_encore_sdd"
    req = (out / "units/auth/requirements.md").read_text(encoding="utf-8")
    assert BEGIN in req and "C-auth-001" in req and "⛔" in req
    assert (out / "questions.md").exists() and "C-auth-002" in (out / "questions.md").read_text(encoding="utf-8")
    assert (out / "traceability/code-spec-matrix.md").exists()
    assert (out / "confidence-report.md").exists()
    m = json.loads((legacy / ENCORE_DIR / "metrics.json").read_text(encoding="utf-8"))
    assert m["claims_total"] == 2 and m["blocking_gaps"] == 1
    # responder la laguna la reclasifica y la saca de questions.md
    assert run_cli(legacy, "claims", "answer", "C-auth-002", "--confidence", "inferred", "--note", "vive en el API gateway") == 0
    assert run_cli(legacy, "render") == 0
    assert "C-auth-002" not in (out / "questions.md").read_text(encoding="utf-8")
    # la prosa del Writer fuera del bloque se conserva al re-renderizar
    p = out / "units/auth/requirements.md"
    p.write_text("# Prosa del writer\n\nTexto narrativo.\n\n" + p.read_text(encoding="utf-8")[p.read_text(encoding="utf-8").index(BEGIN):], encoding="utf-8")
    assert run_cli(legacy, "render") == 0
    txt = p.read_text(encoding="utf-8")
    assert txt.startswith("# Prosa del writer") and txt.count(BEGIN) == 1 and txt.count(END) == 1


def test_splice_block_replaces_only_generated_part():
    block = f"{BEGIN}\nnuevo\n{END}"
    old = f"intro\n{BEGIN}\nviejo\n{END}\ncola"
    assert splice_block(old, block, "h") == f"intro\n{BEGIN}\nnuevo\n{END}\ncola"
    assert splice_block(None, block, "# h").startswith("# h")
