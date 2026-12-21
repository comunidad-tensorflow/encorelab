"""Ciclo EncoreLab: brief, rutas, Fiscales duales, ODD y encore."""
import json
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR
from encorelab.brief import TEMPLATE, validate_brief
from encorelab.odd import check_features, new_feature, parse_tasks
from encorelab import review
from encorelab.state.machine import GateError, StateMachine
from tests.conftest import run_cli
from tests.test_state_handoff_render import _handoff, _pass_preflight, write_brief


def test_brief_validation():
    b = json.loads(json.dumps(TEMPLATE))
    errs = validate_brief(b)
    assert any("objective" in e for e in errs) and any("success_metrics" in e for e in errs)
    b.update({"objective": "Migrar el módulo de pedidos a Python", "success_metrics": ["paridad"],
              "decision": {"choice": "reengineer", "why": "lógica sólida, sin docs"}})
    assert validate_brief(b) == []
    b["reviewers"] = {"mode": "dual", "critic": "claude", "cross": "claude"}
    assert any("distintos" in e for e in validate_brief(b))
    b["reviewers"]["cross"] = "codex"
    b["ui"] = True
    b["branding"] = "rosado"
    assert any("branding" in e for e in validate_brief(b))


def test_routes_and_plan(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(legacy)
    sm.advance()
    _pass_preflight(legacy, sm, route="forge")
    assert sm.state["route"] == "forge"
    assert sm.plan()[-3:] == ["revision", "ronda", "concluido"]
    sm.state["route"], sm.state["ui"] = "rebuild", False
    assert "diseno" not in sm.plan() and "construccion" in sm.plan()
    sm.state["ui"] = True
    assert sm.plan()[sm.plan().index("arquitectura") + 1] == "datos-objetivo"   # el fixture tiene migraciones SQL
    assert sm.plan()[sm.plan().index("datos-objetivo") + 1] == "diseno"


def test_preflight_gate_rejects_invalid_brief(legacy):
    assert run_cli(legacy, "init", "--bare") == 0
    sm = StateMachine(legacy)
    sm.advance()
    write_brief(legacy, objective="x")
    with pytest.raises(GateError) as ei:
        sm.advance(_handoff(legacy, agent="encore-strategist", phase="preflight", artifacts=["_encore_sdd/brief.md"]), None)
    assert any("objective" in r for r in ei.value.reasons)


def _claims(legacy):
    for i, (stmt, ev, conf) in enumerate([
        ("Contraseña mínima de 8 caracteres", "src/auth/auth.service.js:1-8", "confirmed"),
        ("El login bloquea tras 3 intentos", "src/auth/auth.service.js:1-8", "confirmed"),
        ("Pedidos grandes requieren admin", "src/orders/orders.controller.js:1-12", "confirmed"),
    ]):
        assert run_cli(legacy, "claims", "add", "--agent", "encore-archaeologist", "--unit", "auth" if i < 2 else "orders",
                       "--kind", "business_rule", "--confidence", conf, "--statement", stmt, "--evidence", ev, "--stamp") == 0


def test_fiscales_dual_reconcile(legacy):
    assert run_cli(legacy, "init", "--bare") == 0
    _claims(legacy)
    assert run_cli(legacy, "review", "pack", "--sample", "10") == 0
    pk = json.loads((legacy / ENCORE_DIR / "review/packet.json").read_text(encoding="utf-8"))
    assert len(pk["items"]) == 3 and all(it["evidence"][0]["excerpt"] for it in pk["items"])
    assert "AFIRMACIÓN" in review.build_prompt("critic", pk)
    ids = [it["claim_id"] for it in pk["items"]]
    a = [{"claim_id": i, "verdict": "supported", "reason": "ok"} for i in ids]
    b = [{"claim_id": ids[0], "verdict": "supported"}, {"claim_id": ids[1], "verdict": "unsupported", "reason": "no hay bloqueo"},
         {"claim_id": ids[2], "verdict": "partial"}]
    for name, rows in (("claude", a), ("codex", b)):
        f = legacy / f"{name}.txt"
        f.write_text("Aquí va mi veredicto:\n```json\n" + json.dumps(rows) + "\n```", encoding="utf-8")
        assert run_cli(legacy, "review", "record", "--reviewer", name, "--file", str(f)) == 0
    assert run_cli(legacy, "review", "reconcile", "--apply") == 0
    rec = json.loads((legacy / ENCORE_DIR / "review/reconcile.json").read_text(encoding="utf-8"))
    assert rec["reviewers"] == 2 and rec["outcomes"]["cross_checked"] == 1 and rec["outcomes"]["disputed"] == 2
    lines = [json.loads(l) for l in (legacy / "_encore_sdd/claims/encore-archaeologist.jsonl").read_text(encoding="utf-8").splitlines()]
    downgraded = [c for c in lines if c["confidence"] == "inferred"]
    assert len(downgraded) == 2 and all(c["history"][-1]["by"] == "fiscales" for c in downgraded)
    assert (legacy / "_encore_sdd/fiscales-report.md").exists()
    # propuestas del optimizador
    f = legacy / "opt.txt"
    f.write_text(json.dumps([{"title": "Bloqueo por intentos", "proposal": "añadir rate limit", "wave": 2, "claims": [ids[1]]}]), encoding="utf-8")
    assert run_cli(legacy, "review", "record", "--reviewer", "codex", "--role", "optimizer", "--file", str(f)) == 0
    assert run_cli(legacy, "review", "decide", "P-001", "accept") == 0
    props = json.loads((legacy / ENCORE_DIR / "review/proposals.json").read_text(encoding="utf-8"))
    assert props[0]["status"] == "accepted"


def test_extract_json_array_tolerates_noise():
    assert review.extract_json_array('bla [nota] y luego [{"a": 1}] fin') == [{"a": 1}]
    with pytest.raises(ValueError):
        review.extract_json_array("sin json")


def test_odd_feature_checks(tmp_path: Path):
    d = tmp_path / "tasks"
    p = new_feature(d, "Pedidos en Python", "migrar pedidos")
    rep = check_features(d)
    assert rep["tasks"] == 1 and rep["errors"] == []  # la plantilla es válida
    p.write_text(p.read_text(encoding="utf-8") + "- [x] T-002 Validar RUT · claims: C-customers-001 · acepta: DV K\n"
                 "- [x] T-003 Total con IVA · claims: C-pricing-002 · acepta: 3 escenarios · evidencia: `pytest -q` → 6 passed\n"
                 "- [ ] T-004 Sin criterio · claims: nuevo: idea\n", encoding="utf-8")
    rep = check_features(d, known_claims={"C-pricing-002", "C-xxx-001"})
    errs = " ".join(rep["errors"])
    assert "T-002" in errs and "evidencia" in errs and "C-customers-001" in errs and "T-004" in errs and "acepta" in errs
    assert "T-003" not in errs
    assert rep["done"] == 2 and rep["open_tasks"] == 2
    assert parse_tasks("- [x] T-009 x · claims: C-a-001, C-b-002 · acepta: y")[0]["claims"] == ["C-a-001", "C-b-002"]
    with pytest.raises(FileExistsError):
        new_feature(d, "Pedidos en Python")


def test_loop_new_cycle(legacy):
    assert run_cli(legacy, "init", "--bare") == 0
    sm = StateMachine(legacy)
    with pytest.raises(GateError):
        sm.new_cycle()
    sm.state["phase"] = "concluido"
    sm.save()
    assert run_cli(legacy, "loop", "new", "--reason", "nueva ley tributaria") == 0
    sm = StateMachine(legacy)
    assert sm.phase == "preflight" and sm.state["cycle"] == 2
    assert (legacy / ENCORE_DIR / "cycles/01/state.json").exists()


def test_quality_before_after(tmp_path):
    from encorelab import quality
    old = tmp_path / "old"; new = tmp_path / "new"
    old.mkdir(); new.mkdir()
    (old / "app.js").write_text("function f(a){ if(a){ if(a>1 && a<5){ return 1 } } for(;;){} return 0 }\n", encoding="utf-8")
    (new / "app.py").write_text("def f(a):\n    return 1 if 1 < a < 5 else 0\n", encoding="utf-8")
    q = quality.compare(quality.measure(old), quality.measure(new))
    assert q["before"]["functions"] == 1 and q["after"]["functions"] == 1
    assert q["delta"]["cc_total"]["after"] < q["delta"]["cc_total"]["before"]
    assert "Calidad" in quality.render_md(q)


def test_scope_chain_shows_enclosing_conditions():
    from encorelab.review import scope_chain
    src = ["function f(x) {", "  if (x.kind == 'a') {", "    x.v = 1;", "  } else {", "    if (x.v > 0) {",
           "      x.v = 0;", "    }", "  }", "}"]
    assert scope_chain(src, 6) == [1, 2, 4, 5]   # función, if de apertura, else, if interno
    assert scope_chain(src, 4) == [1, 2]          # el extracto parte en `} else {`


def test_encore_reuses_forge_when_brief_asks(tmp_path):
    root = tmp_path
    sm = StateMachine(root)
    sm.state.update(phase="preflight", cycle=2, route="shift")
    sm.save()
    write_brief(root, route="rebuild", reuse_forge=True)
    assert sm.next_phase("preflight") == "arquitectura"
    write_brief(root, route="rebuild", reuse_forge=False)
    assert sm.next_phase("preflight") == "reconocimiento"


def test_setup_wizard_noninteractive_and_chilean_labels(tmp_path):
    from encorelab.cli import main
    from encorelab.claims.model import LABEL_ES, normalize_confidence
    import json
    assert main(["--root", str(tmp_path), "init", "--yes", "--project", "demo", "--primary", "claude",
                 "--secondary", "codex", "--level", "ligero", "--autopilot", "--company", "Acme"]) == 0
    setup = json.loads((tmp_path / ".encorelab/setup.json").read_text(encoding="utf-8"))
    assert setup["reviewers"]["mode"] == "dual" and setup["reviewers"]["sample"] == 10 and setup["autopilot"]
    state = json.loads((tmp_path / ".encorelab/state.json").read_text(encoding="utf-8"))
    assert state["autopilot"] and state["doc_level"] == "esencial" and set(state["engines"]) == {"claude-code", "codex"}
    assert (tmp_path / ".claude/skills/encoreauto/SKILL.md").exists()
    assert (tmp_path / "_encore_sdd/inputs/contexto.md").exists()
    assert LABEL_ES["confirmed"] == "FIRME" and normalize_confidence("cacho") == "gap" and normalize_confidence("ojimetro") == "inferred"


def test_usage_reports_phase_times_and_engine_tokens(tmp_path):
    from encorelab import telemetry
    from encorelab.cli import main
    assert main(["--root", str(tmp_path), "init", "--bare", "--project", "x"]) == 0
    telemetry.record_engine_call(tmp_path, {"engine": "codex", "stdout": "[]", "stderr": "tokens used\n12,345\n",
                                            "seconds": 31.2, "prompt_chars": 4000}, "critic", "revision")
    from encorelab.state.machine import StateMachine
    s = telemetry.summarize(tmp_path, StateMachine(tmp_path).state)
    rev = next(p for p in s["phases"] if p["phase"] == "revision")
    assert rev["engine_tokens"] == 12345 and rev["engine_calls"] == 1
