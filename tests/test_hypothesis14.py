"""1.4: hipótesis verificables (Método Encore, tiempo 2)."""
import json

import pytest

from encorelab import ENCORE_DIR, hypothesis as hy
from encorelab.odd import check_features
from tests.conftest import run_cli


def _quality(root, before, after):
    p = root / ENCORE_DIR / "quality.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"before": {"cc_per_function": before}, "after": {"cc_per_function": after}}), encoding="utf-8")


def test_add_validates(tmp_path):
    with pytest.raises(ValueError):
        hy.add(tmp_path, "x", "y", "quality.cc_per_function", "<=", "-30%")            # textos muy cortos
    with pytest.raises(ValueError):
        hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.inventada", "<=", "1")
    with pytest.raises(ValueError):
        hy.add(tmp_path, "separar reglas", "baja la complejidad", "parity.ratio", ">=", "10%")  # % solo en quality
    with pytest.raises(ValueError):
        hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.loc", "<=", None)
    h = hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.cc_per_function", "<=", "-30%")
    assert h["id"] == "H-001" and h["status"] == "abierta"
    assert hy.add(tmp_path, "medir el uso", "la gente lo usa más", "manual")["id"] == "H-002"


def test_relative_target_confirmed_and_refuted(tmp_path):
    hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.cc_per_function", "<=", "-30%")
    _quality(tmp_path, 4.0, 2.0)
    rep = hy.check(tmp_path)
    assert rep["hypotheses"][0]["status"] == "confirmada" and "-50.0%" in rep["hypotheses"][0]["note"]
    _quality(tmp_path, 4.0, 3.5)
    assert hy.check(tmp_path)["hypotheses"][0]["status"] == "refutada"
    assert (tmp_path / "_encore_sdd" / "hipotesis.md").exists()


def test_missing_data_is_inconclusive(tmp_path):
    hy.add(tmp_path, "derivar escenarios", "todo pasa", "parity.ratio", ">=", "1")
    rep = hy.check(tmp_path)
    assert rep["open"] == ["H-001"] and "encorelab parity" in rep["hypotheses"][0]["note"]


def test_manual_close_needs_a_person_and_a_reason(tmp_path):
    hy.add(tmp_path, "medir el uso", "la gente lo usa más", "manual")
    with pytest.raises(ValueError):
        hy.close(tmp_path, "H-001", "confirmada", "ok")
    with pytest.raises(ValueError):
        hy.close(tmp_path, "H-001", "confirmada", "la encuesta dio 80 % de uso", by="encore-developer")
    assert hy.close(tmp_path, "H-001", "confirmada", "la encuesta dio 80 % de uso")["status"] == "confirmada"


def test_gates(tmp_path):
    assert hy.gate_reasons(tmp_path, "arquitectura", "rebuild")
    assert not hy.gate_reasons(tmp_path, "arquitectura", "forge")
    assert not hy.gate_reasons(tmp_path, "entrega", "rebuild")           # sin hipótesis no se bloquea la entrega
    hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.cc_per_function", "<=", "-30%")
    assert not hy.gate_reasons(tmp_path, "arquitectura", "rebuild")
    assert hy.gate_reasons(tmp_path, "entrega", "rebuild")               # abierta: no entrega
    _quality(tmp_path, 4.0, 3.9)
    hy.check(tmp_path)                                                   # refutada: sí entrega (es aprendizaje)
    assert not hy.gate_reasons(tmp_path, "entrega", "rebuild")


def test_odd_checks_cited_hypotheses(tmp_path):
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "f.md").write_text("- [ ] T-001 Separar reglas · claims: nuevo: refactor · acepta: tests verdes · hipotesis: H-007\n", encoding="utf-8")
    rep = check_features(tasks, known_hypotheses={"H-001"})
    assert any("H-007" in e for e in rep["errors"])
    assert check_features(tasks, known_hypotheses={"H-007"})["passed"]


def test_cli_and_carry_over(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    assert run_cli(legacy, "hypothesis", "add", "--si", "separar reglas", "--entonces", "baja la complejidad",
                   "--metric", "quality.cc_per_function", "--op", "<=", "--target", "-30%") == 0
    assert run_cli(legacy, "hypothesis", "check") == 1                   # falta quality: inconclusa
    hy.carry_over(legacy, 1)
    assert hy.load(legacy) == []
    learned = (legacy / "_encore_sdd" / "memoria" / "aprendizajes.md").read_text(encoding="utf-8")
    assert "Ciclo 1" in learned and "H-001" in learned


def test_gate_remeasures_and_hook_protects_file(tmp_path):
    from encorelab.hooks.check_policy import decide
    hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.cc_per_function", "<=", "-30%")
    p = tmp_path / ENCORE_DIR / "hypotheses.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["hypotheses"][0]["status"] = "confirmada"                        # un agente lo edita a mano
    p.write_text(json.dumps(data), encoding="utf-8")
    assert hy.gate_reasons(tmp_path, "entrega", "rebuild")                # sin quality.json sigue sin resolver
    why = decide({"tool_name": "Write", "tool_input": {"file_path": str(p)}}, tmp_path)
    assert why and "encorelab hypothesis" in why
