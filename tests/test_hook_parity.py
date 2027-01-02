import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab.agents.installer import install, uninstall
from encorelab.hooks.check_policy import decide
from encorelab.parity.runner import run_parity, subset_diff

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "encorelab" / "locales" / "es" / "skills"
EXAMPLE = ROOT / "examples" / "js-a-python"


def _write(tool, path):
    return {"tool_name": tool, "tool_input": {"file_path": path}}


def _hook_env():
    """El entorno de quien corre la suite, sin las variables que cambian lo que decide el hook.

    No se parte de un entorno vacío: sin ``SYSTEMROOT``, Python 3.9 y 3.10 no arrancan en Windows.
    Se quitan ``CLAUDE_PROJECT_DIR`` y ``ENCORELAB_PLUGIN`` (el hook debe guiarse por el ``cwd`` del mensaje) y
    ``PYTHONPATH`` (el hook se copia suelto a ``.encorelab/hooks/`` y tiene que correr sin el paquete a mano).
    En Windows los nombres de variables no distinguen mayúsculas.
    """
    drop = {"CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN", "PYTHONPATH"}
    return {k: v for k, v in os.environ.items() if k.upper() not in drop}


def _with_this_python(spec):
    """El ejemplo llama a ``python3``, que no existe en todos los equipos (en Windows suele haber solo ``python``).

    En la prueba, el lado Python corre con el mismo intérprete que corre la suite: así se prueba el código del ejemplo
    con cada versión de la matriz y no con el Python que aparezca primero en el PATH.
    """
    for side in spec["sides"].values():
        if side["cmd"][0] in ("python3", "python"):
            side["cmd"] = [sys.executable, *side["cmd"][1:]]
    return spec


def test_hook_blocks_legacy_and_allows_encore_folders(legacy):
    (legacy / ".encorelab").mkdir()
    (legacy / ".encorelab/state.json").write_text(json.dumps({"output_folder": "_encore_sdd"}), encoding="utf-8")
    # sin config.json → bloquea
    assert "no existe" in decide(_write("Write", "src/auth/auth.service.js"), legacy)
    # carpetas propias siempre permitidas
    assert decide(_write("Write", "_encore_sdd/claims/x.jsonl"), legacy) is None
    assert decide(_write("Edit", str(legacy / ".encorelab/brief.json")), legacy) is None
    # 1.5: state.json ya no se edita a mano (ahí vive el modo); el motivo nombra los comandos que lo escriben
    why = decide(_write("Edit", str(legacy / ".encorelab/state.json")), legacy)
    assert "encorelab state advance" in why and "encorelab state set-next" in why and "lo cambia la persona" in why
    # config.json es intocable por el agente
    assert "solo el usuario" in decide(_write("Write", ".encorelab/config.json"), legacy)
    cfg = legacy / ".encorelab/config.json"
    cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": False}), encoding="utf-8")
    assert "no es true" in decide(_write("Edit", "src/x.js"), legacy)
    cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": True, "allowedPaths": ["target/**", "../fuera"]}), encoding="utf-8")
    assert decide(_write("Write", "target/shop/pricing.py"), legacy) is None
    assert "allowedPaths" in decide(_write("Write", "src/orders/orders.controller.js"), legacy)
    cfg.write_text("{ no es json", encoding="utf-8")
    assert "inválido" in decide(_write("Write", "src/x.js"), legacy)
    # herramientas que no escriben y rutas fuera del proyecto quedan fuera de jurisdicción
    assert decide({"tool_name": "Read", "tool_input": {"file_path": "src/x.js"}}, legacy) is None
    assert decide(_write("Write", str(legacy.parent / "otro-proyecto" / "x")), legacy) is None


def test_hook_script_speaks_claude_code_protocol(legacy):
    (legacy / ".encorelab").mkdir()
    hook = ROOT / "encorelab/hooks/check_policy.py"
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "src/server.js"}, "cwd": str(legacy)})
    # Claude Code le habla al hook en UTF-8, sea cual sea la página de códigos del equipo
    out = subprocess.run([sys.executable, str(hook)], input=payload, capture_output=True, text=True, encoding="utf-8",
                         env=_hook_env())
    assert out.returncode == 0, out.stderr
    decision = json.loads(out.stdout)["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse" and decision["permissionDecision"] == "deny"


def test_suite_runs_in_its_own_user_home(_user_home, tmp_path):
    """La suite no lee ni toca la carpeta real de quien la corre: ver ``_user_home`` en conftest.py."""
    from encorelab import global_setup as gs
    assert Path.home() == _user_home and Path(os.path.expanduser("~")) == _user_home
    assert _user_home.parent == tmp_path.parent and not any(_user_home.iterdir())   # temporal, vacía y fuera del proyecto
    assert gs.manifest_path() == _user_home / ".encorelab" / "global.json"
    assert not [v for v in ("ENCORELAB_HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN") if v in os.environ]
    # los procesos que lanza una prueba ven la misma carpeta (HOME en macOS y Linux, USERPROFILE en Windows)
    code = "import sys; from pathlib import Path; sys.stdout.buffer.write(str(Path.home()).encode('utf-8'))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True)
    assert out.returncode == 0, out.stderr
    assert Path(out.stdout.decode("utf-8")) == _user_home


def test_install_claude_hook_only_if_settings_absent(legacy):
    res = install(legacy, AGENTS, ["claude-code"], buckets=("core",), claude_hook=True)
    settings = json.loads((legacy / ".claude/settings.json").read_text(encoding="utf-8"))
    entry = settings["hooks"]["PreToolUse"][0]
    assert entry["hooks"][0]["command"] == "encorelab hook policy"      # mismo comando en macOS, Linux y Windows
    assert "AskUserQuestion" in entry["matcher"] and "Write" in entry["matcher"]
    (stop,) = settings["hooks"]["Stop"]                                 # 1.5: el piloto no termina el turno esperando
    assert "matcher" not in stop and stop["hooks"] == [{"type": "command", "command": "encorelab hook stop"}]
    assert (legacy / ".encorelab/hooks/check_policy.py").exists()
    uninstall(legacy)
    assert not (legacy / ".claude/settings.json").exists()
    # con settings preexistente no se toca: solo se informa el bloque
    (legacy / ".claude").mkdir(exist_ok=True)
    (legacy / ".claude/settings.json").write_text('{"model": "x"}', encoding="utf-8")
    res = install(legacy, AGENTS, ["claude-code"], buckets=("core",), claude_hook=True)
    assert json.loads((legacy / ".claude/settings.json").read_text(encoding="utf-8")) == {"model": "x"}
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
    spec = _with_this_python(json.loads((EXAMPLE / "agent-output/_encore_sdd/migration/parity.json").read_text(encoding="utf-8")))
    assert spec["sides"]["target"]["cmd"] == [sys.executable, "-m", "shop"]
    rep = run_parity(spec, work)
    assert rep["sides_run"] == ["legacy", "target"]
    assert rep["ok"] and rep["passed"] == len(spec["scenarios"])
    # una traducción ingenua con round() de Python rompe exactamente los escenarios de redondeo
    p = work / "_encore_next/shop/pricing.py"
    p.write_text(p.read_text(encoding="utf-8").replace("return math.floor(x + 0.5)", "return round(x)"), encoding="utf-8")
    rep = run_parity(spec, work, sides=["target"])
    assert sorted(r["id"] for r in rep["results"] if not r["passed"]) == ["P-009", "P-010"]


def test_parity_skips_missing_executable(tmp_path):
    spec = {"sides": {"x": {"cmd": ["no-existe-este-binario"]}}, "scenarios": [{"id": "P-1", "input": {}, "expect": {}}]}
    rep = run_parity(spec, tmp_path)
    assert rep["sides_run"] == [] and "no disponible" in rep["sides_skipped"]["x"] and not rep["ok"]
