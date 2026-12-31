"""1.2: cinco caminos de entrada, El Sereno (seguridad) y memoria compartida para retomar tras /clear."""
import json
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, security
from encorelab.brief import TEMPLATE, validate_brief
from encorelab.state.machine import GateError, StateMachine, route_sequence
from tests.conftest import run_cli
from tests.test_state_handoff_render import _handoff, _pass_preflight


def _brief(**over):
    b = json.loads(json.dumps(TEMPLATE))
    b.update({"objective": "Agregar pagos con QR a la tienda", "success_metrics": ["pago QR funcionando"],
              "decision": {"choice": "reengineer", "why": "la tienda funciona; solo falta el pago"}})
    b.update(over)
    return b


def test_five_routes_have_their_own_sequence():
    assert route_sequence("nuevo")[:4] == ["init", "preflight", "ideacion", "arquitectura"]
    assert "reconocimiento" not in route_sequence("nuevo") and "ronda" not in route_sequence("nuevo")
    assert route_sequence("forge")[-3:] == ["revision", "ronda", "concluido"]
    for r in ("mejora", "evoluciona", "rebuild", "shift"):
        seq = route_sequence(r)
        assert seq.index("revision") < seq.index("ronda") < seq.index("arquitectura")
        assert seq.index("construccion") < seq.index("control") < seq.index("entrega")


def test_brief_rules_for_new_routes():
    assert any("idea" in e for e in validate_brief(_brief(route="nuevo", decision={"choice": "create", "why": "no existe nada aún"})))
    assert validate_brief(_brief(route="nuevo", idea="App para agendar horas en una peluquería",
                                 decision={"choice": "create", "why": "no existe nada aún"})) == []
    errs = validate_brief(_brief(route="mejora", idea="Agregar pago con QR al checkout"))
    assert any("scope" in e for e in errs)
    assert validate_brief(_brief(route="mejora", idea="Agregar pago con QR al checkout", scope=["src/orders"])) == []
    # siempre en copia aparte: nunca el sistema original
    for bad in (".", "./", "../otro", "/tmp/x"):
        errs = validate_brief(_brief(route="mejora", idea="Agregar pago con QR al checkout", scope=["src"], target_path=bad))
        assert any("aparte" in e for e in errs), bad


def test_route_nuevo_skips_forge(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "idea") == 0
    sm = StateMachine(legacy)
    sm.advance()
    _pass_preflight(legacy, sm, route="nuevo", idea="App para agendar horas en una peluquería",
                    decision={"choice": "create", "why": "no existe nada aún"})
    assert sm.phase == "ideacion"
    with pytest.raises(GateError) as ei:
        sm.advance(_handoff(legacy, agent="encore-inventor", phase="ideacion"), {"passed": True})
    assert any("esencia.md" in r for r in ei.value.reasons)


def test_security_scan_finds_and_masks_secrets(tmp_path):
    (tmp_path / "app.py").write_text(
        'API_KEY = "sk-ant-abcdefghijklmnopqrstuvwxyz123456"\n'
        'import os\nos.system("rm -rf " + user_input)\n'
        'q = "SELECT * FROM users WHERE id=" + uid\n'
        'ok = 1  # nada\n', encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("eval(code)\n", encoding="utf-8")
    f = security.scan(tmp_path)
    rules = {x["rule"] for x in f}
    assert {"SEC-SECRET-TOKEN", "SEC-SHELL", "SEC-SQL-CONCAT"} <= rules
    assert all(x["path"] == "app.py" for x in f)                 # node_modules se ignora
    assert all("abcdefghijklmnop" not in x["snippet"] for x in f)  # el secreto no se copia al informe


def test_sereno_gates_legacy_alerts_target_blocks(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    (legacy / "config.js").write_text('const password = "superSecreto123";\n', encoding="utf-8")
    sm = StateMachine(legacy)
    sm.state["phase"], sm.state["route"] = "ronda", "rebuild"
    sm.save()
    assert any("escaneo" in r for r in security.gate_reasons(legacy, "legacy"))
    assert run_cli(legacy, "security") == 0                       # legado: solo alerta
    assert security.gate_reasons(legacy, "legacy") == []
    rep = json.loads((legacy / ENCORE_DIR / "security-legacy.json").read_text(encoding="utf-8"))
    assert rep["counts"]["alta"] >= 1 and (legacy / "_encore_sdd/seguridad/escaneo-legado.md").exists()
    # código nuevo con el mismo problema: la compuerta no deja pasar
    nxt = legacy / "_encore_next"; nxt.mkdir()
    (nxt / "config.py").write_text('password = "superSecreto123"\n', encoding="utf-8")
    assert run_cli(legacy, "security", "--target") == 1
    reasons = security.gate_reasons(legacy, "target")
    assert reasons and "sin corregir" in reasons[0]
    fid = json.loads((legacy / ENCORE_DIR / "security-target.json").read_text(encoding="utf-8"))["findings"][0]["id"]
    assert run_cli(legacy, "security", "accept", fid, "--note", "x") == 2            # sin motivo no se acepta
    assert run_cli(legacy, "security", "accept", fid, "--note", "valor de prueba, no es un secreto real") == 0
    assert security.gate_reasons(legacy, "target") == []
    (nxt / "config.py").write_text('import os\npassword = os.environ["APP_PASSWORD"]\n', encoding="utf-8")
    assert run_cli(legacy, "security", "--target") == 0


def test_memory_bitacora_and_resume(legacy, capsys):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(legacy)
    sm.advance()
    _pass_preflight(legacy, sm, route="forge")
    bit = legacy / "_encore_sdd/memoria/bitacora.md"
    assert bit.exists()
    text = bit.read_text(encoding="utf-8")
    assert "preflight → reconocimiento" in text and "encore-strategist" in text and "/encoreforge" in text
    res = json.loads((legacy / ENCORE_DIR / "resume.json").read_text(encoding="utf-8"))
    assert res["phase"] == "reconocimiento" and res["next_agent"] == "encore-scout"
    sm.state["phase"] = "reconocimiento"; sm.save()
    capsys.readouterr()
    assert run_cli(legacy, "resume") == 0
    out = capsys.readouterr().out
    assert "▶ reconocimiento" in out and "✓ preflight" in out and "ronda" in out and "/encoreforge" in out


def test_decisions_go_to_decisiones_md(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(legacy)
    sm.advance()
    from tests.test_state_handoff_render import write_brief
    write_brief(legacy, route="forge")
    sm.advance(_handoff(legacy, agent="encore-strategist", phase="preflight", artifacts=["_encore_sdd/brief.md"],
                        decisions=["Ruta forge: primero entender, después decidir"],
                        next={"agent": "encore-scout", "reason": "ok"}), None)
    dec = (legacy / "_encore_sdd/memoria/decisiones.md").read_text(encoding="utf-8")
    assert "Ruta forge: primero entender" in dec


def test_package_ships_no_historic_or_deprecated_files():
    root = Path(__file__).resolve().parents[1] / "encorelab"
    bad = [p for p in root.rglob("*") if p.is_file() and any(
        part in ("historico", "deprecated", "__pycache__") for part in p.relative_to(root).parts[:-1])
        and "__pycache__" not in p.parts]
    assert bad == [], bad
    assert not list(root.glob("locales/*/skills/deprecated"))
    assert not any(p.suffix.lower() in (".pdf", ".pptx", ".zip") for p in root.rglob("*"))
