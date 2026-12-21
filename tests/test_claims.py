from pathlib import Path

from encorelab.claims.metrics import compute_metrics
from encorelab.claims.model import Claim, Evidence, new_claim_id
from encorelab.claims.store import ClaimStore
from encorelab.claims.verify import apply_suggestions, stamp_evidence, verify_claims
from encorelab.facts.scanner import build_facts


def _claims():
    return [
        Claim(id="C-auth-001", unit="auth", kind="business_rule", confidence="confirmed", source_agent="encore-archaeologist",
              statement="La contraseña debe tener al menos 8 caracteres",
              evidence=[Evidence(path="src/auth/auth.service.js", line_start=1, line_end=8)]),
        Claim(id="C-auth-002", unit="auth", kind="requirement", confidence="inferred", source_agent="encore-detective",
              statement="Existen tres roles: admin, clerk y customer",
              evidence=[Evidence(path="src/auth/auth.service.js", line_start=2, line_end=2)]),
        Claim(id="C-auth-003", unit="auth", kind="business_rule", confidence="gap", source_agent="encore-detective",
              statement="Bloqueo de cuenta tras intentos fallidos", question="¿Está implementado el bloqueo en otro componente?",
              blocking=True, evidence=[Evidence(path="src/auth/auth.service.js", line_start=14, line_end=14)]),
        Claim(id="C-orders-001", unit="orders", kind="business_rule", confidence="confirmed", source_agent="encore-archaeologist",
              statement="Pedidos sobre 10000 requieren aprobación de admin",
              evidence=[Evidence(path="src/orders/orders.controller.js", line_start=9, line_end=9)]),
    ]


def test_claim_validation_rules():
    bad = Claim(id="x", unit="u", kind="nope", confidence="confirmed", source_agent="a", statement="corto")
    errs = bad.validate()
    assert any("id inválido" in e for e in errs)
    assert any("kind" in e for e in errs)
    assert any("FIRME sin evidencia" in e for e in errs)
    gap = Claim(id="C-u-001", unit="u", kind="other", confidence="gap", source_agent="a", statement="algo que no sabemos")
    assert any("question" in e for e in gap.validate())
    assert new_claim_id("src/auth", 7) == "C-src-auth-007"


def test_store_roundtrip_and_seq(tmp_path: Path):
    store = ClaimStore(tmp_path)
    cs = _claims()
    store.save("encore-archaeologist", [c for c in cs if c.source_agent == "encore-archaeologist"])
    store.save("encore-detective", [c for c in cs if c.source_agent == "encore-detective"])
    assert len(store.load_all()) == 4
    assert store.next_seq("auth") == 4
    assert store.by_unit()["orders"][0].id == "C-orders-001"
    assert store.duplicate_ids() == []


def test_verify_stamps_detects_drift_and_missing(legacy):
    cs = _claims()
    n = stamp_evidence(legacy, cs)
    assert n == 4
    rep = verify_claims(legacy, cs)
    assert rep["passed"], rep["violations"]
    assert rep["evidence"]["ok"] == 4
    # el código cambia → la evidencia se desplaza
    f = legacy / "src/auth/auth.service.js"
    f.write_text(f.read_text(encoding="utf-8").replace("MIN_PASSWORD = 8", "MIN_PASSWORD = 12"), encoding="utf-8")
    rep = verify_claims(legacy, cs)
    assert not rep["passed"]
    assert any(v["type"] == "evidence_drifted" and v["claim"] == "C-auth-001" for v in rep["violations"])
    assert any(s["claim"] == "C-auth-001" and s["to"] == "inferred" for s in rep["suggestions"])
    # evidencia inexistente
    cs[3].evidence[0].path = "src/orders/nope.js"
    rep = verify_claims(legacy, cs)
    assert any(v["type"] == "evidence_missing" for v in rep["violations"])
    # aplicar las bajadas sugeridas deja el conjunto verificable
    apply_suggestions(cs, rep)
    assert cs[0].confidence == "inferred" and cs[0].history[0]["from"] == "confirmed"


def test_confirmed_without_evidence_is_violation(legacy):
    c = Claim(id="C-auth-009", unit="auth", kind="business_rule", confidence="confirmed", source_agent="x",
              statement="Afirmación sin ninguna evidencia verificable")
    rep = verify_claims(legacy, [c])
    assert not rep["passed"]


def test_metrics_from_paper_protocol(legacy):
    cs = _claims()
    facts = build_facts(legacy)
    m = compute_metrics(cs, facts, verify_claims(legacy, cs))
    assert m["claims_total"] == 4
    assert m["confidence_distribution"] == {"confirmed": 2, "inferred": 1, "gap": 1}
    assert m["confidence_index"] == 62.5  # (2 + 0.5) / 4
    assert m["blocking_gaps"] == 1
    assert m["traceability_density"] == 1.0
    assert m["file_coverage"]["covered"] == 2 and m["file_coverage"]["total"] == 6
    assert m["unit_coverage"]["covered"] == 2 and "src/payments" in m["unit_coverage"]["uncovered"]
    assert m["expert_precision"] is None
    cs[0].status = "validated"; cs[1].status = "rejected"
    assert compute_metrics(cs, facts)["expert_precision"] == 50.0


def test_gap_with_partial_evidence_is_not_reclassified(legacy):
    c = Claim(id="C-auth-010", unit="auth", kind="business_rule", confidence="gap", source_agent="x",
              statement="Bloqueo tras intentos fallidos (TODO)", question="¿Existe en otro componente?",
              evidence=[Evidence(path="src/auth/auth.service.js", line_start=14, line_end=14)])
    rep = verify_claims(legacy, [c])
    assert rep["passed"] and rep["suggestions"] == []
