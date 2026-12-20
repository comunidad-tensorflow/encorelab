import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab.agents.installer import install, uninstall
from encorelab.hooks.check_policy import decide
from encorelab.parity.runner import run_parity, subset_diff

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "encorelab" / "skills"
EXAMPLE = ROOT / "examples" / "js-a-python"


def _write(tool, path):
    return {"tool_name": tool, "tool_input": {"file_path": path}}


def test_hook_blocks_legacy_and_allows_encore_folders(legacy):
    (legacy / ".encorelab").mkdir()
    (legacy / ".encorelab/state.json").write_text(json.dumps({"output_folder": "_encore_sdd"}))
    # sin config.json → bloquea
    assert "no existe" in decide(_write("Write", "src/auth/auth.service.js"), legacy)
    # carpetas propias siempre permitidas
    assert decide(_write("Write", "_encore_sdd/claims/x.jsonl"), legacy) is None
    assert decide(_write("Edit", str(legacy / ".encorelab/state.json")), legacy) is None
    # config.json es intocable por el agente
    assert "solo el usuario" in decide(_write("Write", ".encorelab/config.json"), legacy)
    cfg = legacy / ".encorelab/config.json"
    cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": False}))
    assert "no es true" in decide(_write("Edit", "src/x.js"), legacy)
    cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": True, "allowedPaths": ["target/**", "../fuera"]}))
    assert decide(_write("Write", "target/shop/pricing.py"), legacy) is None
    assert "allowedPaths" in decide(_write("Write", "src/orders/orders.controller.js"), legacy)
    cfg.write_text("{ no es json")
    assert "inválido" in decide(_write("Write", "src/x.js"), legacy)
    # herramientas que no escriben y rutas fuera del proyecto quedan fuera de jurisdicción
    assert decide({"tool_name": "Read", "tool_input": {"file_path": "src/x.js"}}, legacy) is None
    assert decide(_write("Write", "/tmp/otro-proyecto/x"), legacy) is None


def test_hook_script_speaks_claude_code_protocol(legacy):
    (legacy / ".encorelab").mkdir()
    hook = ROOT / "encorelab/hooks/check_policy.py"
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "src/server.js"}, "cwd": str(legacy)})
    out = subprocess.run([sys.executable, str(hook)], input=payload, capture_output=True, text=True, env={"PATH": ""})
    assert out.returncode == 0
    decision = json.loads(out.stdout)["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse" and decision["permissionDecision"] == "deny"


def test_install_claude_hook_only_if_settings_absent(legacy):
    res = install(legacy, AGENTS, ["claude-code"], buckets=("core",), claude_hook=True)
    settings = json.loads((legacy / ".claude/settings.json").read_text())
    assert "check_policy.py" in settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert (legacy / ".encorelab/hooks/check_policy.py").exists()
    uninstall(legacy)
    assert not (legacy / ".claude/settings.json").exists()
    # con settings preexistente no se toca: solo se informa el bloque
    (legacy / ".claude").mkdir(exist_ok=True)
    (legacy / ".claude/settings.json").write_text('{"model": "x"}')
    res = install(legacy, AGENTS, ["claude-code"], buckets=("core",), claude_hook=True)
    assert json.loads((legacy / ".claude/settings.json").read_text()) == {"model": "x"}
    assert any("no lo modifica" in n for n in res["notes"])


def test_subset_diff_types():
    assert subset_diff({"a": 1, "b": {"c": True}}, {"a": 1.0, "b": {"c": True, "d": 2}, "e": 0}) == []
    assert subset_diff({"a": True}, {"a": 1})  # bool ≠ número
    assert subset_diff({"a": [1, 2]}, {"a": [1, 2, 3]})
    assert "ausente" in subset_diff({"x": 1}, {})[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node no disponible")
def test_example_parity_js_vs_python(tmp_path):
    work = tmp_path / "w"
    shutil.copytree(EXAMPLE / "legacy", work)
    shutil.copytree(EXAMPLE / "target", work / "_encore_next")
    spec = json.loads((EXAMPLE / "agent-output/_encore_sdd/migration/parity.json").read_text())
    rep = run_parity(spec, work)
    assert rep["sides_run"] == ["legacy", "target"]
    assert rep["ok"] and rep["passed"] == len(spec["scenarios"])
    # una traducción ingenua con round() de Python rompe exactamente los escenarios de redondeo
    p = work / "_encore_next/shop/pricing.py"
    p.write_text(p.read_text().replace("return math.floor(x + 0.5)", "return round(x)"))
    rep = run_parity(spec, work, sides=["target"])
    assert sorted(r["id"] for r in rep["results"] if not r["passed"]) == ["P-009", "P-010"]


def test_parity_skips_missing_executable(tmp_path):
    spec = {"sides": {"x": {"cmd": ["no-existe-este-binario"]}}, "scenarios": [{"id": "P-1", "input": {}, "expect": {}}]}
    rep = run_parity(spec, tmp_path)
    assert rep["sides_run"] == [] and "no disponible" in rep["sides_skipped"]["x"] and not rep["ok"]
