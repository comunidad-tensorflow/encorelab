"""1.5: instalación en Mac, Windows y Linux. Comandos de usuario (`setup`), puesta al día (`update`) e instaladores."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, global_setup as gs
from encorelab.agents.installer import (BLOCK_BEGIN, BLOCK_END, CLAUDE_SETTINGS, HOOK_COMMAND, MANIFEST, _matches, _sha,
                                        manifest_status, uninstall, update)
from encorelab.cli import AGENTS_ROOT, _evidence_ref
from tests.conftest import run_cli

REPO = Path(__file__).resolve().parent.parent
DOORS = ("encorelab", "encoreauto", "encorenew")


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def _write(p, text):
    with open(p, "w", encoding="utf-8", newline="\n") as fh:     # Path.write_text(newline=) no existe en Python 3.9
        fh.write(text)


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Una carpeta de usuario de mentira: nada de esto toca la instalación real de quien corre las pruebas."""
    h = tmp_path / "casa"
    h.mkdir()
    monkeypatch.setenv("ENCORELAB_HOME", str(h))
    return h


def _cli(*args, cwd=None, env=None, stdin=None):
    """El kernel como lo corre una persona o un hook: un proceso aparte."""
    e = dict(os.environ)
    e.update(env or {})
    e["PYTHONPATH"] = str(REPO) + os.pathsep + e.get("PYTHONPATH", "")
    e["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, "-m", "encorelab", *args], cwd=str(cwd) if cwd else None, env=e,
                          input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- encorelab setup (una vez por equipo)
def test_setup_installs_only_the_doors_for_every_assistant(home):
    res = gs.install(AGENTS_ROOT)
    assert res["version"] == __version__
    for sub in ((".claude", "skills"), (".agents", "skills")):
        base = home.joinpath(*sub)
        assert sorted(p.name for p in base.iterdir()) == sorted(DOORS)      # las puertas, no los 96 agentes
        for d in DOORS:
            assert (base / d / "SKILL.md").is_file()
    assert (home / ".encorelab" / "global.json").is_file()
    st = gs.status()
    assert st["installed"] and st["current"]
    assert all(r["modified"] == 0 and r["missing"] == 0 and r["intact"] > 0 for r in st["targets"])
    again = gs.install(AGENTS_ROOT)                                          # idempotente
    assert all(not r["installed"] and not r["updated"] and not r["kept"] for r in again["targets"])


def test_setup_never_touches_what_it_did_not_install(home):
    mine = home / ".claude" / "skills" / "encorenew"
    mine.mkdir(parents=True)
    _write(mine / "SKILL.md", "---\nname: encorenew\ndescription: la mía\n---\nmi propia skill\n")
    res = gs.install(AGENTS_ROOT, ["claude"])
    row = res["targets"][0]
    assert row["kept"] == ["encorenew"] and sorted(row["installed"]) == ["encoreauto", "encorelab"]
    assert "mi propia skill" in _read(mine / "SKILL.md")
    assert gs.uninstall()["installed"]
    assert "mi propia skill" in _read(mine / "SKILL.md")                     # sigue ahí
    assert not (home / ".claude" / "skills" / "encorelab").exists()


def test_setup_keeps_a_door_the_person_edited_and_reports_it(home):
    gs.install(AGENTS_ROOT, ["claude"])
    door = home / ".claude" / "skills" / "encoreauto" / "SKILL.md"
    _write(door, _read(door) + "\nMi nota personal.\n")
    res = gs.install(AGENTS_ROOT, ["claude"])
    assert res["targets"][0]["kept"] == ["encoreauto"]
    assert "Mi nota personal." in _read(door)
    row = gs.status()["targets"][0]
    assert row["modified"] == 1                                              # se informa, no se pisa
    out = gs.uninstall()
    assert str(door) in out["kept"] and door.exists()
    assert not (home / ".encorelab" / "global.json").exists()


def test_user_commands_refresh_themselves_when_the_package_changes(home):
    gs.install(AGENTS_ROOT)
    mp = home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    door = home / ".claude" / "skills" / "encorelab" / "SKILL.md"
    _write(door, "---\nname: encorelab\ndescription: versión anterior\n---\ncontenido de la versión anterior\n")
    data["version"] = "1.3.0"                                                # como si lo hubiera instalado otra versión
    data["targets"]["claude"]["files"]["encorelab/SKILL.md"] = _sha(door)
    _write(mp, json.dumps(data))
    assert gs.status()["current"] is False
    res = gs.refresh_if_stale(AGENTS_ROOT)
    assert res and "encorelab" in res["targets"][0]["updated"] + res["targets"][1]["updated"]
    assert "versión anterior" not in _read(door)
    assert gs.status()["current"] is True
    assert gs.refresh_if_stale(AGENTS_ROOT) is None                          # ya está al día: no hace nada


def test_setup_cli_install_status_uninstall(home):
    r = _cli("setup", env={"ENCORELAB_HOME": str(home)})
    assert r.returncode == 0, r.stderr
    assert "/encorelab" in r.stdout and "todos tus proyectos" in r.stdout
    assert (home / ".claude" / "skills" / "encorelab" / "SKILL.md").is_file()
    st = json.loads(_cli("setup", "--status", "--json", env={"ENCORELAB_HOME": str(home)}).stdout)
    assert st["installed"] and st["version"] == __version__
    only = _cli("setup", "--engine", "codex", "--json", env={"ENCORELAB_HOME": str(home)})
    assert [t["target"] for t in json.loads(only.stdout)["targets"]] == ["agents"]
    assert _cli("setup", "--uninstall", env={"ENCORELAB_HOME": str(home)}).returncode == 0
    assert not (home / ".claude" / "skills" / "encorelab").exists()
    assert _cli("setup", "--status", env={"ENCORELAB_HOME": str(home)}).returncode == 1


def test_claude_config_dir_moves_the_user_skills(tmp_path, monkeypatch):
    monkeypatch.delenv("ENCORELAB_HOME", raising=False)
    cfg = tmp_path / "config-claude"
    cfg.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    assert gs.skills_dir("claude") == cfg / "skills"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "no-existe"))
    assert gs.skills_dir("claude") == Path.home() / ".claude" / "skills"


# ---------------------------------------------------------------- el proyecto se prepara solo y se pone al día
def test_init_without_a_terminal_installs_everything(tmp_path, home):
    """Un agente, CI o Git Bash no tienen terminal interactiva: `init` igual deja el proyecto completo."""
    root = tmp_path / "proyecto"
    root.mkdir()
    r = _cli("--root", str(root), "init", "--primary", "claude", env={"ENCORELAB_HOME": str(home)}, stdin="")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (root / ENCORE_DIR / "state.json").is_file()
    assert (root / ".claude" / "skills" / "encorelab" / "SKILL.md").is_file()
    assert (root / "CLAUDE.md").is_file()
    hook = json.loads(_read(root / CLAUDE_SETTINGS))["hooks"]["PreToolUse"][0]
    assert hook["hooks"][0]["command"] == HOOK_COMMAND and "AskUserQuestion" in hook["matcher"]
    bare = tmp_path / "minimo"
    bare.mkdir()
    r = _cli("--root", str(bare), "init", "--bare", env={"ENCORELAB_HOME": str(home)}, stdin="")
    assert r.returncode == 0 and not (bare / ".claude").exists()             # el mínimo sigue existiendo, pedido


def test_init_autopilot_with_secondary_auto(tmp_path, home, monkeypatch):
    root = tmp_path / "proyecto"
    root.mkdir()
    import encorelab.setup_wizard as sw
    monkeypatch.setattr(sw, "detect_models", lambda: {"claude": True, "codex": True, "gemini": False})
    assert run_cli(root, "init", "--yes", "--autopilot", "--primary", "claude", "--secondary", "auto", "--idea", "una tienda") == 0
    setup = json.loads(_read(root / ENCORE_DIR / "setup.json"))
    assert setup["autopilot"] is True and setup["models"] == {"primary": "claude", "secondary": "codex"}
    assert json.loads(_read(root / ENCORE_DIR / "state.json"))["autopilot"] is True
    assert (root / ".agents" / "skills" / "encorelab" / "SKILL.md").is_file()        # Codex también quedó instalado
    solo = tmp_path / "solo"
    solo.mkdir()
    monkeypatch.setattr(sw, "detect_models", lambda: {"claude": True, "codex": False, "gemini": False})
    assert run_cli(solo, "init", "--yes", "--primary", "claude", "--secondary", "auto") == 0
    assert json.loads(_read(solo / ENCORE_DIR / "setup.json"))["models"]["secondary"] is None


def _installed(tmp_path):
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    return root


def test_update_refreshes_owned_files_and_keeps_the_persons_edits(tmp_path, home):
    root = _installed(tmp_path)
    mf = root / MANIFEST
    m = json.loads(_read(mf))
    old = root / ".claude" / "skills" / "encore-dba" / "SKILL.md"            # lo instaló una versión anterior, intacto
    _write(old, "---\nname: encore-dba\ndescription: vieja\n---\ntexto de la versión anterior\n")
    m["files"][".claude/skills/encore-dba/SKILL.md"] = _sha(old)
    m["version"] = "1.3.0"
    _write(mf, json.dumps(m))
    edited = root / ".claude" / "skills" / "encore-strategist" / "SKILL.md"  # lo editó la persona
    _write(edited, _read(edited) + "\nRegla de mi equipo.\n")
    state_before = _read(root / ENCORE_DIR / "state.json")

    res = update(root, AGENTS_ROOT)
    assert res["installed"] and res["from"] == "1.3.0" and res["to"] == __version__
    assert "versión anterior" not in _read(old)                              # renovado
    assert "Regla de mi equipo." in _read(edited)                            # respetado
    assert any("encore-strategist" in k for k in res["kept"])
    assert _read(root / ENCORE_DIR / "state.json") == state_before           # el ciclo no se toca
    assert json.loads(_read(mf))["version"] == __version__
    assert run_cli(tmp_path / "vacio", "update") == 1                        # sin proyecto, lo dice


def test_update_renews_the_hook_of_a_1_4_project_but_not_a_customised_one(tmp_path, home):
    root = _installed(tmp_path)
    sp = root / CLAUDE_SETTINGS
    old_cmd = 'python3 "${CLAUDE_PROJECT_DIR}/.encorelab/hooks/check_policy.py"'
    _write(sp, json.dumps({"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit",
                                                    "hooks": [{"type": "command", "command": old_cmd}]}]}}, indent=2) + "\n")
    mf = root / MANIFEST
    m = json.loads(_read(mf))
    m["files"][CLAUDE_SETTINGS] = _sha(sp)
    _write(mf, json.dumps(m))
    update(root, AGENTS_ROOT)
    entry = json.loads(_read(sp))["hooks"]["PreToolUse"][0]
    assert entry["hooks"][0]["command"] == HOOK_COMMAND and "AskUserQuestion" in entry["matcher"]

    custom = json.loads(_read(sp))
    custom["permissions"] = {"allow": ["Bash(npm test)"]}                    # ahora es de la persona
    custom["hooks"]["PreToolUse"][0]["matcher"] = "Write"
    _write(sp, json.dumps(custom, indent=2) + "\n")
    res = update(root, AGENTS_ROOT)
    after = json.loads(_read(sp))
    assert after["permissions"] == {"allow": ["Bash(npm test)"]} and after["hooks"]["PreToolUse"][0]["matcher"] == "Write"
    assert any("settings.json" in n for n in res.get("notes", []))           # y se le avisa qué cambiar a mano


def test_line_endings_do_not_make_a_file_look_modified(tmp_path, home):
    root = _installed(tmp_path)
    f = root / ".claude" / "skills" / "encorelab" / "SKILL.md"
    recorded = json.loads(_read(root / MANIFEST))["files"][".claude/skills/encorelab/SKILL.md"]
    f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))   # git autocrlf en Windows
    assert _matches(f, recorded)
    assert ".claude/skills/encorelab/SKILL.md" in manifest_status(root)["intact"]
    f.write_bytes(f.read_bytes() + b"cambio real\r\n")
    assert ".claude/skills/encorelab/SKILL.md" in manifest_status(root)["modified"]


def test_uninstall_keeps_what_the_person_wrote_around_the_block(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    _write(root / "CLAUDE.md", "# Mi proyecto\n\nReglas de antes.\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    entry = root / "CLAUDE.md"
    assert BLOCK_BEGIN in _read(entry) and BLOCK_END in _read(entry)
    _write(entry, _read(entry) + "\n## Notas posteriores\n\nEsto lo escribí después.\n")
    uninstall(root)
    left = _read(entry)
    assert "Reglas de antes." in left and "Esto lo escribí después." in left
    assert BLOCK_BEGIN not in left and BLOCK_END not in left


# ---------------------------------------------------------------- lo que el agente y la persona ven
def test_agents_show_prefers_the_project_copy(tmp_path, home, capsys):
    root = _installed(tmp_path)
    capsys.readouterr()
    assert run_cli(root, "agents", "show", "encore-dba", "--path") == 0
    shown = Path(capsys.readouterr().out.strip())
    assert shown.samefile(root / ".claude" / "skills" / "encore-dba" / "SKILL.md")
    assert run_cli(tmp_path, "agents", "show", "encore-dba") == 0            # sin proyecto: la del paquete
    assert "name: encore-dba" in capsys.readouterr().out
    assert run_cli(root, "agents", "show", "no-existe") != 0


def test_doctor_describes_the_machine(tmp_path, home):
    r = _cli("--root", str(tmp_path), "doctor", "--json", env={"ENCORELAB_HOME": str(home)})
    assert r.returncode == 0, r.stderr
    env = json.loads(r.stdout)["environment"]
    assert env["python_ok"] is True and env["encorelab"] == __version__
    assert env["system"] and set(env["tools"]) >= {"claude", "codex", "gemini", "pipx", "uv"}
    assert env["setup"]["installed"] is False
    text = _cli("--root", str(tmp_path), "doctor", env={"ENCORELAB_HOME": str(home)}).stdout
    assert "Equipo:" in text and "Python" in text and "encorelab setup" in text


def test_hook_command_denies_through_the_kernel(tmp_path, home):
    """`encorelab hook policy` es lo que queda registrado en .claude/settings.json: mismo comando en los tres sistemas."""
    root = _installed(tmp_path)
    (root / "src").mkdir()
    env = {"ENCORELAB_HOME": str(home), "CLAUDE_PROJECT_DIR": str(root)}
    event = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(root),
             "tool_input": {"file_path": str(root / "src" / "legado.js"), "content": "x"}}
    r = _cli("hook", "policy", cwd=root, env=env, stdin=json.dumps(event))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "deny"
    event["tool_input"]["file_path"] = str(root / "_encore_sdd" / "notas.md")
    ok = _cli("hook", "policy", cwd=root, env=env, stdin=json.dumps(event))
    assert ok.returncode == 0 and "deny" not in ok.stdout

    ask = {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion", "cwd": str(root),
           "tool_input": {"questions": [{"question": "¿Cuántos pedidos hay en la base?"}]}}
    assert "deny" not in _cli("hook", "policy", cwd=root, env=env, stdin=json.dumps(ask)).stdout     # paso a paso: sí pregunta
    assert run_cli(root, "mode", "piloto") == 0
    denied = _cli("hook", "policy", cwd=root, env=env, stdin=json.dumps(ask))
    assert json.loads(denied.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"           # piloto: decide y anota


def test_evidence_references_accept_windows_paths(tmp_path):
    (tmp_path / "src").mkdir()
    _write(tmp_path / "src" / "a.js", "x\n")
    assert _evidence_ref(tmp_path, "src/a.js:10-20") == ("src/a.js", 10, 20)
    assert _evidence_ref(tmp_path, "src/a.js:7") == ("src/a.js", 7, 7)
    assert _evidence_ref(tmp_path, "src/a.js") == ("src/a.js", None, None)
    assert _evidence_ref(tmp_path, "src\\a.js:3") == ("src/a.js", 3, 3)                  # separador de Windows
    assert _evidence_ref(tmp_path, "C:\\proy\\src\\a.js:10-20")[1:] == (10, 20)          # la letra de unidad no rompe
    assert _evidence_ref(tmp_path, str(tmp_path / "src" / "a.js") + ":2") == ("src/a.js", 2, 2)   # absoluta → relativa


# ---------------------------------------------------------------- instaladores de una línea
def test_installer_scripts_are_plain_ascii_with_unix_endings():
    for name in ("install.sh", "install.ps1"):
        raw = (REPO / name).read_bytes()
        assert all(b < 128 for b in raw), f"{name}: PowerShell 5.1 y terminales sin UTF-8 rompen las tildes"
        assert b"\r" not in raw, name
    ps = (REPO / "install.ps1").read_text(encoding="ascii")
    assert "sudo" not in (REPO / "install.sh").read_text(encoding="ascii").replace("sin sudo", "").replace("ni con sudo", "").replace("usa sudo", "")
    assert not any(line.strip().startswith("exit") for line in ps.splitlines())          # `irm | iex` no debe cerrar la terminal
    assert ps.rstrip().endswith("Install-EncoreLab")                                     # descarga cortada: no ejecuta nada
    assert (REPO / "install.sh").read_text(encoding="ascii").rstrip().endswith('main "$@" || exit 1')


def _stub(bin_dir, name, body):
    p = bin_dir / name
    _write(p, "#!/bin/sh\n" + body)
    p.chmod(0o755)
    return p


@pytest.mark.skipif(os.name == "nt", reason="install.sh es el instalador de macOS y Linux")
def test_install_sh_with_pipx_then_setup(tmp_path):
    bins = tmp_path / "bin"
    bins.mkdir()
    log = tmp_path / "llamadas.log"
    _stub(bins, "pipx", f'echo "pipx $*" >> "{log}"\n[ "$1" = "list" ] && exit 0\nexit 0\n')
    _stub(bins, "encorelab", f'echo "encorelab $*" >> "{log}"\n[ "$1" = "--version" ] && echo "encorelab 9.9.9"\nexit 0\n')
    env = {"PATH": f"{bins}:/usr/bin:/bin", "HOME": str(tmp_path / "home"), "NO_COLOR": "1"}
    r = subprocess.run(["sh", str(REPO / "install.sh")], env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    calls = _read(log).splitlines()
    assert "pipx install encorelab" in calls and "encorelab setup" in calls
    assert calls.index("pipx install encorelab") < calls.index("encorelab setup")
    assert "Listo." in r.stdout and "/encorelab" in r.stdout

    log.unlink()                                                             # ya instalado con pipx: actualiza
    _stub(bins, "pipx", f'echo "pipx $*" >> "{log}"\n[ "$1" = "list" ] && echo "encorelab 1.4.0"\nexit 0\n')
    r = subprocess.run(["sh", str(REPO / "install.sh")], env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "pipx upgrade encorelab" in _read(log).splitlines()

    log.unlink()                                                             # versión exacta y sin setup
    r = subprocess.run(["sh", str(REPO / "install.sh")], env={**env, "ENCORELAB_VERSION": "1.5.0", "ENCORELAB_NO_SETUP": "1"},
                       capture_output=True, text=True, encoding="utf-8")
    calls = _read(log).splitlines()
    assert r.returncode == 0 and "pipx install --force encorelab==1.5.0" in calls and "encorelab setup" not in calls


@pytest.mark.skipif(os.name == "nt", reason="install.sh es el instalador de macOS y Linux")
def test_install_sh_prefers_uv_when_there_is_no_pipx_and_never_installs_in_dry_run(tmp_path):
    bins = tmp_path / "bin"
    bins.mkdir()
    log = tmp_path / "llamadas.log"
    _stub(bins, "uv", f'echo "uv $*" >> "{log}"\nexit 0\n')
    _stub(bins, "encorelab", f'echo "encorelab $*" >> "{log}"\nexit 0\n')
    env = {"PATH": f"{bins}:/usr/bin:/bin", "HOME": str(tmp_path / "home"), "NO_COLOR": "1"}
    r = subprocess.run(["sh", str(REPO / "install.sh")], env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "uv tool install encorelab" in _read(log).splitlines()

    log.unlink()
    r = subprocess.run(["sh", str(REPO / "install.sh")], env={**env, "ENCORELAB_DRY_RUN": "1"},
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "Simulacion terminada" in r.stdout
    assert not log.exists() or not any(c.startswith(("uv tool install", "encorelab setup")) for c in _read(log).splitlines())

    r = subprocess.run(["sh", str(REPO / "install.sh")], env={**env, "ENCORELAB_INSTALLER": "pipx"},
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "no encuentro pipx" in r.stderr             # pedido explícito que no se puede cumplir


@pytest.mark.skipif(os.name == "nt" or not shutil.which("dash"), reason="comprobación de sintaxis POSIX estricta")
def test_install_sh_is_posix_sh():
    assert subprocess.run(["dash", "-n", str(REPO / "install.sh")]).returncode == 0


# ---------------------------------------------------------------- huecos del kernel que cerró la 1.5
def test_state_specs_sets_the_organization_without_hand_editing(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "state", "specs") == 0
    assert json.loads(capsys.readouterr().out)["granularity"] is None
    assert run_cli(tmp_path, "state", "specs", "--granularity", "custom", "--folder", "ventas", "--folder", "bodega") == 0
    specs = json.loads(_read(tmp_path / ENCORE_DIR / "state.json"))["specs"]
    assert specs["granularity"] == "custom" and specs["custom_folders"] == ["ventas", "bodega"] and specs["decided_at"]
    assert run_cli(tmp_path, "state", "specs", "--granularity", "feature") == 0       # las carpetas propias solo valen con custom
    assert json.loads(_read(tmp_path / ENCORE_DIR / "state.json"))["specs"]["custom_folders"] == []
    with pytest.raises(SystemExit):
        run_cli(tmp_path, "state", "specs", "--granularity", "inventada")


def test_in_autopilot_a_claim_answer_must_say_who_answers(tmp_path, capsys):
    from encorelab.claims.model import Claim
    from encorelab.claims.store import ClaimStore
    assert run_cli(tmp_path, "init", "--bare") == 0
    store = ClaimStore(tmp_path / "_encore_sdd")
    store.save("encore-detective", [Claim(id="pedidos-001", unit="pedidos", kind="rule", statement="El descuento tope es 30 %",
                                           confidence="gap", source_agent="encore-detective", question="¿Cuál es el tope?")])
    assert run_cli(tmp_path, "mode", "piloto") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "claims", "answer", "pedidos-001", "--confidence", "firme", "--note", "30 %") == 2
    assert "--by human" in capsys.readouterr().err                           # un agente no puede pasar por la persona sin decirlo
    assert store.load("encore-detective")[0].confidence == "gap"
    assert run_cli(tmp_path, "claims", "answer", "pedidos-001", "--confidence", "firme", "--note", "30 %", "--by", "human") == 0
    assert store.load("encore-detective")[0].status == "validated"
    assert run_cli(tmp_path, "mode", "paso") == 0                            # en paso a paso sigue como antes
    assert run_cli(tmp_path, "claims", "answer", "pedidos-001", "--confidence", "firme", "--note", "confirmado") == 0


def test_decide_list_can_show_only_what_the_person_changed(tmp_path, capsys):
    from encorelab import decisions as dc
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "mode", "piloto") == 0
    a = dc.add(tmp_path, "¿Qué motor de base conviene?", "PostgreSQL", "cumple el objetivo de consultas analíticas del brief")
    b = dc.add(tmp_path, "¿Se conserva el módulo de reportes?", "sí, completo", "el brief pide paridad funcional total")
    dc.review(tmp_path, b["id"], "change", "solo los reportes de ventas", "", "human")
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "list", "--to-apply", "--json") == 0
    assert [d["id"] for d in json.loads(capsys.readouterr().out)["decisions"]] == [b["id"]]
    assert run_cli(tmp_path, "decide", "list") == 0
    assert "la persona indicó (por aplicar): solo los reportes de ventas" in capsys.readouterr().out
    assert run_cli(tmp_path, "decide", "list", "--pending", "--json") == 0
    assert [d["id"] for d in json.loads(capsys.readouterr().out)["decisions"]] == [a["id"]]


def test_brief_with_bom_and_windows_target_path_is_adopted_portably(tmp_path, capsys):
    """Un brief guardado por el Bloc de notas (BOM) y con «apps\\nueva» no rompe el kernel ni bloquea el hook."""
    from encorelab.state.machine import StateMachine
    assert run_cli(tmp_path, "init", "--bare") == 0
    brief = {"route": "rebuild", "target_path": "apps\\nueva", "ui": False, "database": False}
    (tmp_path / ENCORE_DIR / "brief.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(brief).encode("utf-8"))
    capsys.readouterr()
    assert run_cli(tmp_path, "brief", "show") == 0
    assert json.loads(capsys.readouterr().out)["target_path"] == "apps\\nueva"
    sm = StateMachine(tmp_path)
    sm._adopt_brief()
    assert sm.state["next_folder"] == "apps/nueva" and sm.state["route"] == "rebuild"
    sm.state["next_folder"] = "apps\\vieja"                                  # como lo dejó la 1.4 en Windows
    sm.save()
    assert StateMachine(tmp_path).state["next_folder"] == "apps/vieja"
    (tmp_path / ENCORE_DIR / "brief.json").write_text("{no es json", encoding="utf-8")
    assert run_cli(tmp_path, "brief", "validate") == 1
    assert "no es JSON válido" in capsys.readouterr().err
