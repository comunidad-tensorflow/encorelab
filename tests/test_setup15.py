"""1.5: instalación en Mac, Windows y Linux. Comandos de usuario (`setup`), puesta al día (`update`) e instaladores."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, global_setup as gs
from encorelab.agents.installer import (AGENTS_IMPORT, BLOCK_BEGIN, BLOCK_END, CLAUDE_SETTINGS, HOOK_COMMAND, HOOK_COMMAND_14,
                                        MANIFEST, _matches, _sha, claude_hook_settings, compare_versions, enclosing_project,
                                        hook_status, install, known_hook_settings, location_problem, manifest_status,
                                        policy_block, uninstall, update)
from encorelab.agents.registry import Registry
from encorelab.cli import AGENTS_ROOT, _evidence_ref
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

REPO = Path(__file__).resolve().parent.parent
DOORS = ("encorelab", "encoreauto", "encoreidea")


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


# ---------------------------------------------------------------- encorelab setup (una vez por computador)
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
    mine = home / ".claude" / "skills" / "encoreidea"
    mine.mkdir(parents=True)
    _write(mine / "SKILL.md", "---\nname: encoreidea\ndescription: la mía\n---\nmi propia skill\n")
    res = gs.install(AGENTS_ROOT, ["claude"])
    row = res["targets"][0]
    assert row["kept"] == ["encoreidea"] and sorted(row["installed"]) == ["encoreauto", "encorelab"]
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
    assert "Computador:" in text and "Python" in text and "encorelab setup" in text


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
    # sin una persona en la terminal, apagar el piloto para firmar por ella tampoco pasa: lo pide ella con --by human
    assert run_cli(tmp_path, "mode", "paso") == 2 and "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "mode", "paso", "--by", "human") == 0           # en paso a paso sigue como antes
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


# ================================================================ 1.5.0: lo que la revisión encontró en la instalación
V14_SETTINGS = {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit",
                                          "hooks": [{"type": "command", "command": HOOK_COMMAND_14}]}]}}
OLD_SKILL = "---\nname: vieja\ndescription: vieja\n---\ntexto de la versión anterior\n"


def _manifest(root):
    return json.loads(_read(root / MANIFEST))


def _age(root, version="1.4.0"):
    """Deja el proyecto anotado como de otra versión del kernel."""
    m = _manifest(root)
    m["version"] = version
    _write(root / MANIFEST, json.dumps(m, indent=2))
    _write(root / ENCORE_DIR / "version", version + "\n")


def _make_old(root, rel):
    """Un archivo que instaló una versión anterior y nadie tocó: contenido viejo con su huella anotada."""
    f = root / rel
    _write(f, OLD_SKILL)
    m = _manifest(root)
    m["files"][rel] = _sha(f)
    _write(root / MANIFEST, json.dumps(m, indent=2))
    return f


def _as_1_4(root, engines):
    """Deja el manifiesto y el bloqueo como los escribía la 1.4: solo la última llamada, sin `only` ni `claude_hook`."""
    m = _manifest(root)
    sp = root / CLAUDE_SETTINGS
    if sp.is_file():
        _write(sp, json.dumps(V14_SETTINGS, indent=2) + "\n")
        m["files"][CLAUDE_SETTINGS] = _sha(sp)
    old = {"schema": m["schema"], "version": "1.4.0", "installed_at": m["installed_at"], "engines": engines,
           "agents": m["agents"], "buckets": m["buckets"], "files": m["files"]}
    _write(root / MANIFEST, json.dumps(old, indent=2))
    _write(root / ENCORE_DIR / "version", "1.4.0\n")


def _skill_names(base):
    return sorted(p.name for p in base.iterdir() if not p.name.startswith("."))


def _link(target, link):
    try:
        os.symlink(str(target), str(link), target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("este sistema no deja crear enlaces simbólicos")


# ---------------------------------------------------------------- dónde se puede preparar un proyecto (setup0)
def test_init_refuses_the_user_folder_what_contains_it_and_the_disk_root(tmp_path, home, capsys):
    for args in (("init", "--yes", "--primary", "claude"), ("init", "--bare"), ("init", "--yes", "--force"),
                 ("agents", "install", "--engine", "claude-code", "--claude-hook")):
        assert run_cli(home, *args) == 2, args
        assert "carpeta de usuario" in capsys.readouterr().err
    assert list(home.iterdir()) == []                                        # ni .encorelab, ni .claude, ni CLAUDE.md
    assert run_cli(tmp_path, "init", "--yes", "--primary", "claude") == 2    # tmp_path contiene la carpeta de usuario
    assert "contiene tu carpeta de usuario" in capsys.readouterr().err
    assert sorted(p.name for p in tmp_path.iterdir()) == ["casa"]
    assert "raíz del disco" in location_problem(Path(home.anchor))
    assert location_problem(tmp_path / "proyecto") is None
    assert run_cli(home, "update") == 2                                      # y tampoco se «pone al día»


def test_init_refuses_the_home_folder_of_the_system(_user_home, capsys):
    """Sin ENCORELAB_HOME la carpeta de usuario es la del sistema (HOME o USERPROFILE): la misma regla."""
    assert run_cli(_user_home, "init", "--yes", "--primary", "claude") == 2
    assert "carpeta de usuario" in capsys.readouterr().err
    assert list(_user_home.iterdir()) == []


def test_a_subfolder_of_a_prepared_project_is_not_prepared_again(tmp_path, home, capsys):
    root = _installed(tmp_path)
    sub = root / "apps" / "web"
    sub.mkdir(parents=True)
    capsys.readouterr()
    assert run_cli(sub, "init", "--yes", "--primary", "claude") == 2
    err = capsys.readouterr().err
    assert str(root) in err and "--nested" in err                            # nombra el proyecto que ya existe
    assert run_cli(sub, "init", "--bare") == 2
    assert list(sub.iterdir()) == []                                         # no creó nada
    assert enclosing_project(sub).samefile(root) and enclosing_project(root) is None
    capsys.readouterr()
    assert run_cli(sub, "update") == 1
    assert str(root) in capsys.readouterr().out
    assert run_cli(sub, "doctor") == 0
    assert f"dentro de {root}" in capsys.readouterr().out
    assert run_cli(sub, "init", "--yes", "--primary", "claude", "--nested") == 0     # un monorepo, pedido a propósito
    assert (sub / ENCORE_DIR / "state.json").is_file()


def test_uninstalling_a_home_prepared_by_mistake_keeps_the_user_commands(home):
    """Quien preparó su carpeta de usuario con una versión anterior la puede limpiar sin perder `encorelab setup`."""
    gs.install(AGENTS_ROOT)
    res = install(home, AGENTS_ROOT, ["claude-code"], buckets=("core",), claude_hook=True)   # lo que hacía `init` ahí
    assert not (home / CLAUDE_SETTINGS).exists()                             # ~/.claude/settings.json vale para todo: no se crea
    assert any("configuración de usuario" in n for n in res["notes"])
    assert (home / ".claude" / "skills" / "encore-dba").is_dir()
    assert "encorelab agents uninstall" in location_problem(home)            # el mensaje dice cómo deshacerlo
    uninstall(home)
    assert not (home / ".claude" / "skills" / "encore-dba").exists() and not (home / ENCORE_DIR / "state.json").exists()
    st = gs.status()                                                         # las puertas de usuario y su registro siguen
    assert st["installed"] and all(r["missing"] == 0 and r["modified"] == 0 for r in st["targets"])
    assert _skill_names(home / ".claude" / "skills") == sorted(DOORS)


# ---------------------------------------------------------------- init sobre un proyecto ya preparado (setup12)
def test_init_on_a_prepared_project_points_to_update_and_force_keeps_the_cycle(tmp_path, home, capsys):
    root = _installed(tmp_path)
    sm = StateMachine(root)
    sm.state.update({"phase": "excavacion", "completed": ["init", "reconocimiento"], "autopilot": True})
    sm.state.setdefault("checkpoints", {})["encore-detective"] = {"progress": "3/7"}
    sm.event("prueba", nota="a mitad de ciclo")
    sm.save()
    state = root / ENCORE_DIR / "state.json"
    before = _read(state)
    capsys.readouterr()
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 1
    out = capsys.readouterr().out
    assert "encorelab update" in out and "ya está preparado" in out
    assert _read(state) == before

    shutil.rmtree(root / ".claude" / "skills" / "encore-dba")
    assert run_cli(root, "agents", "install", "--engine", "codex", "--buckets", "extended", "--only", "encore-n8n") == 0
    _age(root)                                                               # y además viene de una versión anterior
    old = _make_old(root, ".agents/skills/encore-n8n/SKILL.md")
    state_text = _read(state)                                                # (sumar Codex anotó el asistente en el estado)
    assert json.loads(state_text)["phase"] == "excavacion" and json.loads(state_text)["events"] == json.loads(before)["events"]
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--force") == 0
    assert _read(state) == state_text                                        # fase, eventos, avance y modo: intactos
    assert "El ciclo sigue donde estaba (fase excavacion)" in capsys.readouterr().out
    assert (root / ".claude" / "skills" / "encore-dba" / "SKILL.md").is_file()   # los agentes sí se reinstalan
    assert json.loads(_read(root / ENCORE_DIR / "setup.json"))["autopilot"] is True
    assert _read(old) != OLD_SKILL and _manifest(root)["version"] == __version__    # todo lo anterior quedó al día
    before = state_text

    assert run_cli(root, "init", "--bare") == 1
    assert run_cli(root, "init", "--bare", "--force") == 0
    assert _read(state) == before

    _write(state, "{roto")                                                   # ilegible: no se borra, se aparta
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--force") == 0
    backups = list((root / ENCORE_DIR).glob("state.json.respaldo-*"))
    assert len(backups) == 1 and _read(backups[0]) == "{roto"
    assert json.loads(_read(state))["phase"] == "init"


# ---------------------------------------------------------------- update: qué se pone al día (setup5, setup6)
def test_engines_installed_in_two_steps_are_both_updated(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "agents", "install", "--engine", "claude-code", "--buckets", "core", "--claude-hook") == 0
    _age(root)
    old_claude = _make_old(root, ".claude/skills/encore-dba/SKILL.md")
    capsys.readouterr()
    assert run_cli(root, "agents", "install", "--engine", "codex", "--buckets", "core") == 0
    assert "sigue en la versión 1.4.0" in capsys.readouterr().out
    m = _manifest(root)                                                      # sumar un asistente no pone al día lo demás
    assert m["version"] == "1.4.0" and _read(root / ENCORE_DIR / "version").strip() == "1.4.0"
    assert m["engines"] == ["claude-code", "codex"] and len(m["selections"]) == 1
    assert _read(old_claude) == OLD_SKILL
    old_agents = _make_old(root, ".agents/skills/encore-dba/SKILL.md")
    for entry in ("CLAUDE.md", "AGENTS.md"):
        _write(root / entry, _read(root / entry).replace("Regla no destructiva", "Regla de la versión anterior"))

    res = update(root, AGENTS_ROOT)
    assert res["from"] == "1.4.0" and res["version"] == __version__ and res["complete"]
    assert _read(old_claude) != OLD_SKILL and _read(old_agents) != OLD_SKILL          # las dos carpetas de skills
    for entry in ("CLAUDE.md", "AGENTS.md"):                                           # y los dos archivos de entrada
        assert "Regla no destructiva" in _read(root / entry) and "versión anterior" not in _read(root / entry)
    m = _manifest(root)
    assert m["version"] == __version__ and _read(root / ENCORE_DIR / "version").strip() == __version__
    assert sorted(m["engines"]) == ["claude-code", "codex"]
    assert not (root / ".claude" / "skills" / "encore-n8n").exists()         # nada que no se hubiera pedido (extended)


def test_refreshing_one_selection_does_not_mark_the_whole_project_as_current(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    install(root, AGENTS_ROOT, ["claude-code"], buckets=("core",))
    install(root, AGENTS_ROOT, ["codex"], buckets=("extended",), only=["encore-n8n"])
    assert len(_manifest(root)["selections"]) == 2                           # cada instalación pedida queda anotada
    _age(root)
    old = _make_old(root, ".agents/skills/encore-n8n/SKILL.md")
    res = install(root, AGENTS_ROOT, ["claude-code"], buckets=("core",), refresh=True)    # solo una de las dos
    assert res["version"] == "1.4.0" and _manifest(root)["version"] == "1.4.0" and _read(old) == OLD_SKILL
    assert update(root, AGENTS_ROOT)["version"] == __version__ and _read(old) != OLD_SKILL
    assert _skill_names(root / ".agents" / "skills").count("encore-n8n") == 1
    assert not (root / ".claude" / "skills" / "encore-n8n").exists()         # extended solo donde se pidió


@pytest.mark.parametrize("legacy_manifest", [False, True], ids=["1.5", "1.4"])
def test_update_respects_only_even_when_the_manifest_did_not_record_it(tmp_path, home, legacy_manifest):
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "agents", "install", "--engine", "codex", "--buckets", "core", "--only", "discovery") == 0
    seven = sorted(a.name for a in Registry(AGENTS_ROOT).installable(("core",)) if a.team == "discovery")
    assert _skill_names(root / ".agents" / "skills") == seven and len(seven) == 7
    if legacy_manifest:
        _as_1_4(root, ["codex"])
    else:
        _age(root)
    old = _make_old(root, ".agents/skills/encore-detective/SKILL.md")
    res = update(root, AGENTS_ROOT)
    assert res["version"] == __version__ and _read(old) != OLD_SKILL
    assert _skill_names(root / ".agents" / "skills") == seven                # siguen siendo 7, no los 96
    assert _manifest(root)["only"] == ["discovery"]
    assert not (root / ".claude").exists() and not (root / "CLAUDE.md").exists()


def test_update_of_a_real_1_4_manifest(tmp_path, home, monkeypatch):
    import encorelab.setup_wizard as sw
    monkeypatch.setattr(sw, "detect_models", lambda: {"claude": True, "codex": True, "gemini": False})
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "codex") == 0
    _as_1_4(root, ["codex"])                                                 # la 1.4 anotaba solo la última instalación
    old = _make_old(root, ".claude/skills/encore-dba/SKILL.md")
    assert hook_status(root)["state"] == "pendiente"                         # el bloqueo de la 1.4 no cubre lo de la 1.5
    res = update(root, AGENTS_ROOT)
    assert res["from"] == "1.4.0" and res["version"] == __version__
    assert _read(old) != OLD_SKILL                                           # Claude Code también, aunque no constaba
    assert json.loads(_read(root / CLAUDE_SETTINGS)) == claude_hook_settings()
    assert hook_status(root)["state"] == "activo"
    m = _manifest(root)
    assert sorted(m["engines"]) == ["claude-code", "codex"] and m["claude_hook"] is True and m["hook"]["state"] == "activo"
    assert m["only"] is None and m["buckets"] == ["core"]
    assert not (root / ".claude" / "skills" / "encore-n8n").exists()


def test_update_does_not_bring_back_a_settings_file_the_person_deleted(tmp_path, home):
    root = _installed(tmp_path)
    (root / CLAUDE_SETTINGS).unlink()
    _age(root)
    res = update(root, AGENTS_ROOT)
    assert not (root / CLAUDE_SETTINGS).exists()
    assert res["hook"]["state"] == "pendiente"                               # se dice, no se calla, y con las dos salidas
    assert "`encorelab update --claude-hook`" in res["hook"]["text"] and "`encorelab update --no-claude-hook`" in res["hook"]["text"]
    names = _skill_names(root / ".claude" / "skills")
    assert run_cli(root, "update", "--no-claude-hook") == 0                  # «no lo quiero»: queda anotado y deja de avisar
    assert hook_status(root)["state"] == "no_aplica" and _manifest(root)["claude_hook"] is False
    assert not (root / CLAUDE_SETTINGS).exists() and run_cli(root, "doctor") == 0
    assert run_cli(root, "update", "--claude-hook") == 0                     # «sí lo quiero»: vuelve, sin instalar nada más
    assert json.loads(_read(root / CLAUDE_SETTINGS)) == claude_hook_settings()
    assert hook_status(root)["state"] == "activo" and _manifest(root)["claude_hook"] is True
    assert _skill_names(root / ".claude" / "skills") == names
    res = update(root, AGENTS_ROOT, claude_hook=False)                       # con el bloqueo puesto, «no lo quiero» no borra
    assert (root / CLAUDE_SETTINGS).is_file() and any("siguen en `.claude/settings.json`" in n for n in res["notes"])
    codex = tmp_path / "solo-codex"
    codex.mkdir()
    assert run_cli(codex, "init", "--yes", "--primary", "codex") == 0
    res = update(codex, AGENTS_ROOT, claude_hook=True)                       # sin Claude Code no hay bloqueo que crear
    assert not (codex / ".claude").exists() and any("no usa Claude Code" in n for n in res["notes"])


def test_agents_install_without_the_hook_does_not_report_it_as_pending(tmp_path, home):
    """Quien instala a mano sin `--claude-hook` no pidió el bloqueo: que su settings.json propio no dé una falsa alarma."""
    root = tmp_path / "proyecto"
    (root / ".claude").mkdir(parents=True)
    _write(root / CLAUDE_SETTINGS, json.dumps(PERSONS_SETTINGS))
    assert run_cli(root, "agents", "install", "--engine", "claude-code", "--buckets", "core") == 0
    assert _manifest(root)["claude_hook"] is False and hook_status(root)["state"] == "no_aplica"
    assert run_cli(root, "agents", "install", "--engine", "codex", "--buckets", "core") == 0     # y sumar otro no lo cambia
    assert _manifest(root)["claude_hook"] is False and run_cli(root, "doctor") == 0


def test_update_without_a_manifest_installs_nothing(tmp_path, home, capsys):
    root = tmp_path / "minimo"
    root.mkdir()
    assert run_cli(root, "init", "--bare") == 0
    before = sorted(p.name for p in root.iterdir())
    capsys.readouterr()
    assert run_cli(root, "update") == 0
    assert "no hay nada que poner al día" in capsys.readouterr().out
    assert sorted(p.name for p in root.iterdir()) == before                  # ni .claude, ni .agents, ni CLAUDE.md
    assert not (root / MANIFEST).exists()


def test_versions_are_compared_as_numbers():
    assert compare_versions("1.10.0", "1.9.9") == 1 and compare_versions("1.4.9", "1.5.0") == -1
    assert compare_versions("1.5", "1.5.0") == 0 and compare_versions("v1.5.0", "1.5.0") == 0
    assert compare_versions("1.5.1rc1", "1.5.0") == 1
    assert compare_versions(None, "1.5.0") is None and compare_versions("desconocida", "1.5.0") is None


def test_a_project_from_a_newer_kernel_is_not_downgraded(tmp_path, home, capsys):
    root = _installed(tmp_path)
    _age(root, "9.9.9")
    newer = _make_old(root, ".claude/skills/encore-dba/SKILL.md")           # lo que dejó el kernel más nuevo
    capsys.readouterr()
    assert run_cli(root, "update") == 1
    out = capsys.readouterr().out
    assert "9.9.9" in out and "encorelab upgrade" in out and "--downgrade" in out
    assert _read(newer) == OLD_SKILL and _manifest(root)["version"] == "9.9.9"
    assert run_cli(root, "agents", "install", "--engine", "codex") == 1      # ni se mezclan agentes de un kernel viejo
    assert not (root / ".agents" / "skills" / "encore-n8n").exists()
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--force") == 1
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    assert "actualiza el kernel" in capsys.readouterr().out
    assert run_cli(root, "update", "--downgrade") == 0                       # solo si la persona lo pide
    assert _read(newer) != OLD_SKILL and _manifest(root)["version"] == __version__


def test_user_commands_from_a_newer_kernel_are_left_alone(home):
    gs.install(AGENTS_ROOT)
    mp = home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    door = home / ".claude" / "skills" / "encorelab" / "SKILL.md"
    _write(door, OLD_SKILL)
    data["version"] = "9.9.9"
    data["targets"]["claude"]["files"]["encorelab/SKILL.md"] = _sha(door)
    _write(mp, json.dumps(data))
    assert gs.refresh_if_stale(AGENTS_ROOT) is None
    assert _read(door) == OLD_SKILL and json.loads(_read(mp))["version"] == "9.9.9"
    st = gs.status()
    assert st["newer"] is True and st["current"] is False
    bad, _warn = gs.problems(st)
    assert any("actualiza el kernel" in b for b in bad)
    data["version"] = "no-es-una-versión"                                    # ilegible: tampoco se toca
    _write(mp, json.dumps(data))
    assert gs.refresh_if_stale(AGENTS_ROOT) is None and _read(door) == OLD_SKILL


# ---------------------------------------------------------------- el archivo de entrada, byte a byte (setup1, setup2)
@pytest.mark.parametrize("nl", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_update_and_uninstall_change_only_the_block_byte_by_byte(tmp_path, home, nl):
    root = tmp_path / "proyecto"
    root.mkdir()
    mine = "# Mi proyecto\n\nReglas de antes: año, ñandú, «comillas».\n".encode("utf-8").replace(b"\n", nl)
    entry = root / "CLAUDE.md"
    entry.write_bytes(mine)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    raw = entry.read_bytes()
    assert raw.startswith(mine + nl + nl + BLOCK_BEGIN.encode()) and raw.endswith(BLOCK_END.encode() + nl)
    assert raw.count(b"\n") == raw.count(nl)                                 # el bloque usa el fin de línea del archivo
    assert (b"\r" in raw) == (nl == b"\r\n")

    later = "\n## Notas posteriores\n\nEsto lo escribí después.\n".encode("utf-8").replace(b"\n", nl)
    aged = raw.replace("Regla no destructiva".encode("utf-8"), "Regla de la versión anterior".encode("utf-8"))
    assert aged != raw
    entry.write_bytes(aged + later)
    _age(root)
    res = update(root, AGENTS_ROOT)
    assert any(u.startswith("CLAUDE.md") for u in res["updated"])
    assert entry.read_bytes() == raw + later                                 # bloque renovado; el resto, byte a byte
    assert "CLAUDE.md" not in _manifest(root)["files"]                       # tiene texto de la persona: no es de EncoreLab
    uninstall(root)
    assert entry.read_bytes() == mine + later                                # sin el bloque, y nada más cambió


def test_update_does_not_take_over_an_entry_file_the_person_edited(tmp_path, home):
    root = _installed(tmp_path)                                              # aquí CLAUDE.md lo creó EncoreLab
    entry = root / "CLAUDE.md"
    assert "CLAUDE.md" in manifest_status(root)["intact"]
    _write(entry, _read(entry).replace("Regla no destructiva", "Regla de la versión anterior")
           + "\n## Mis reglas\n\nNo tocar producción.\n")
    _age(root)
    update(root, AGENTS_ROOT)
    assert "Regla no destructiva" in _read(entry) and "No tocar producción." in _read(entry)
    st = manifest_status(root)
    assert "CLAUDE.md" not in st["intact"] + st["modified"]                  # dejó de contar como archivo de EncoreLab
    res = uninstall(root)
    assert entry.is_file() and "CLAUDE.md" not in res["removed"]             # antes se borraba entero
    assert _read(entry).rstrip().endswith("No tocar producción.") and BLOCK_BEGIN not in _read(entry)


@pytest.mark.parametrize("raw", ["# Mi proyecto\r\n\r\nA\u00f1o fiscal y contrase\u00f1as.\r\n".encode("cp1252"),
                                 "# Mi proyecto\n\nAño fiscal.\n".encode("utf-16")], ids=["cp1252", "utf16"])
def test_an_entry_file_that_is_not_utf8_is_not_touched_and_it_is_said(tmp_path, home, capsys, raw):
    root = tmp_path / "proyecto"
    root.mkdir()
    entry = root / "CLAUDE.md"
    entry.write_bytes(raw)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    assert entry.read_bytes() == raw
    assert "no está guardado en UTF-8" in capsys.readouterr().out
    _age(root)
    assert run_cli(root, "update") == 0
    out = capsys.readouterr().out
    assert "incompleta" in out and "no está guardado en UTF-8" in out
    assert entry.read_bytes() == raw
    assert _manifest(root)["version"] == "1.4.0"                             # la versión no se anota si algo quedó atrás
    assert _read(root / ENCORE_DIR / "version").strip() == "1.4.0"
    _write(entry, "# Mi proyecto\n\nAño fiscal.\n")                          # la persona lo guarda en UTF-8
    assert run_cli(root, "update") == 0
    assert _manifest(root)["version"] == __version__ and BLOCK_BEGIN in _read(entry)
    damaged = entry.read_bytes() + b"a\xf1o\r\n"                             # y un día vuelve a quedar en otra codificación
    entry.write_bytes(damaged)
    res = uninstall(root)
    assert entry.read_bytes() == damaged and any("UTF-8" in n and BLOCK_BEGIN in n for n in res["notes"])


def test_a_new_claude_md_imports_the_agents_md_the_project_already_had(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    root.mkdir()
    rules = "# Reglas del equipo\n\nUsa pnpm, no npm.\n"
    _write(root / "AGENTS.md", rules)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    assert "@AGENTS.md" in capsys.readouterr().out                           # y se le cuenta a la persona
    text = _read(root / "CLAUDE.md")
    assert text.startswith(AGENTS_IMPORT + "\n\n" + BLOCK_BEGIN)             # Claude Code sigue leyendo AGENTS.md
    assert _read(root / "AGENTS.md") == rules                                # solo Claude Code: AGENTS.md no se toca
    uninstall(root)
    assert not (root / "CLAUDE.md").exists() and _read(root / "AGENTS.md") == rules

    plain = tmp_path / "sin-agents"
    plain.mkdir()
    assert run_cli(plain, "init", "--yes", "--primary", "claude") == 0
    assert _read(plain / "CLAUDE.md").startswith(BLOCK_BEGIN)

    own = tmp_path / "agents-de-encorelab"                                   # un AGENTS.md que creó EncoreLab no se importa
    own.mkdir()
    install(own, AGENTS_ROOT, ["codex"], buckets=("core",))
    install(own, AGENTS_ROOT, ["claude-code"], buckets=("core",))
    assert _read(own / "CLAUDE.md").startswith(BLOCK_BEGIN)


def test_update_adds_the_import_to_a_claude_md_that_encorelab_created(tmp_path, home):
    """Un proyecto preparado antes de este arreglo: CLAUDE.md solo con el bloque, y un AGENTS.md de la persona."""
    root = _installed(tmp_path)
    _write(root / "AGENTS.md", "# Reglas del equipo\n")
    _age(root)
    res = update(root, AGENTS_ROOT)
    assert _read(root / "CLAUDE.md").startswith(AGENTS_IMPORT + "\n\n" + BLOCK_BEGIN)
    assert any("@AGENTS.md" in n for n in res["notes"])
    assert "CLAUDE.md" in manifest_status(root)["intact"]
    uninstall(root)
    assert not (root / "CLAUDE.md").exists() and _read(root / "AGENTS.md") == "# Reglas del equipo\n"


def test_assistants_that_share_agents_md_get_one_block(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    install(root, AGENTS_ROOT, ["codex", "antigravity", "opencode"], buckets=("core",))
    assert _read(root / "AGENTS.md").count(BLOCK_BEGIN) == 1
    install(root, AGENTS_ROOT, ["hermes"], buckets=("core",))
    assert _read(root / "AGENTS.md").count(BLOCK_BEGIN) == 1


# ---------------------------------------------------------------- el bloqueo de Claude Code (setup3, setup4, missed-nucleo0)
PERSONS_SETTINGS = {"permissions": {"allow": ["Bash(npm test)"]},
                    "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mi-linter --rapido"}]}]}}


def test_every_settings_template_encorelab_ever_wrote_is_recognised():
    known = known_hook_settings()
    assert known[0] == claude_hook_settings()                                # la vigente sale de un solo lugar
    assert V14_SETTINGS in known
    assert {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion",
                                      "hooks": [{"type": "command", "command": "encorelab hook policy"}]}]}} in known


def test_a_pending_hook_is_recorded_shown_and_can_be_pasted(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    (root / ".claude").mkdir(parents=True)
    sp = root / CLAUDE_SETTINGS
    _write(sp, json.dumps(PERSONS_SETTINGS, indent=2) + "\n")
    theirs = sp.read_bytes()
    r = _cli("--root", str(root), "init", "--yes", "--primary", "claude", "--autopilot", env={"ENCORELAB_HOME": str(home)}, stdin="")
    assert r.returncode == 0, r.stderr
    assert "El bloqueo de Claude Code NO está activo" in r.stdout and "no lo modifica" in r.stdout
    assert sp.read_bytes() == theirs                                         # el archivo de la persona no se toca
    m = _manifest(root)
    assert m["claude_hook"] is True and m["hook"] == {"state": "pendiente", "missing": ["PreToolUse", "Stop"]}
    hs = hook_status(root)
    assert hs["state"] == "pendiente" and json.dumps(hs["entry"]["hooks"], ensure_ascii=False) in hs["text"]
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    out = capsys.readouterr().out
    assert "✗ El bloqueo de Claude Code NO está activo" in out and "proyecto: ✗ 1" in out
    assert json.loads(_cli("--root", str(root), "doctor", "--json", env={"ENCORELAB_HOME": str(home)}).stdout)["project"]["hook"]["state"] == "pendiente"

    doc = json.loads(_read(sp))                                              # la persona pega lo que el mensaje le da
    for event, groups in hs["entry"]["hooks"].items():
        doc["hooks"].setdefault(event, []).extend(groups)
    _write(sp, json.dumps(doc, indent=2) + "\n")
    assert hook_status(root)["state"] == "activo"
    capsys.readouterr()
    assert run_cli(root, "doctor") == 0
    out = capsys.readouterr().out
    assert "proyecto: ✓" in out and "PATH con el que se abre Claude Code" in out    # activo, pero depende del PATH: se avisa
    update(root, AGENTS_ROOT)
    assert _manifest(root)["hook"]["state"] == "activo" and json.loads(_read(sp)) == doc
    uninstall(root)                                                          # y al desinstalar se va solo lo de EncoreLab
    assert json.loads(_read(sp)) == PERSONS_SETTINGS


def test_hook_state_when_it_was_not_asked_for_or_does_not_apply(tmp_path, home, capsys):
    no_hook = tmp_path / "sin-bloqueo"
    no_hook.mkdir()
    assert run_cli(no_hook, "init", "--yes", "--primary", "claude", "--no-hook") == 0
    assert hook_status(no_hook)["state"] == "no_aplica" and not (no_hook / CLAUDE_SETTINGS).exists()
    assert _manifest(no_hook)["claude_hook"] is False
    codex = tmp_path / "solo-codex"
    codex.mkdir()
    assert run_cli(codex, "init", "--yes", "--primary", "codex") == 0
    assert hook_status(codex)["state"] == "no_aplica" and _manifest(codex)["claude_hook"] is None
    capsys.readouterr()
    assert run_cli(no_hook, "doctor") == 0 and run_cli(codex, "doctor") == 0
    assert "NO está activo" not in capsys.readouterr().out
    ok = _installed(tmp_path)
    assert hook_status(ok)["state"] == "activo" and _manifest(ok)["hook"] == {"state": "activo", "missing": []}


def test_a_hook_from_an_older_version_counts_as_pending_until_update(tmp_path, home):
    root = _installed(tmp_path)
    sp = root / CLAUDE_SETTINGS
    first_15 = known_hook_settings()[1]                                      # solo PreToolUse, sin el fin de turno
    _write(sp, json.dumps(first_15, indent=2) + "\n")
    hs = hook_status(root)
    assert hs["state"] == "pendiente" and hs["missing"] == ["Stop"] and "encorelab update" in hs["text"]
    update(root, AGENTS_ROOT)                                                # es de EncoreLab aunque no coincida la huella
    assert json.loads(_read(sp)) == claude_hook_settings() and hook_status(root)["state"] == "activo"


def test_uninstall_removes_only_the_hook_entries_of_encorelab(tmp_path, home):
    root = _installed(tmp_path)
    sp = root / CLAUDE_SETTINGS
    doc = json.loads(_read(sp))                                              # lo creó EncoreLab y la persona lo amplió
    doc["permissions"] = PERSONS_SETTINGS["permissions"]
    doc["hooks"]["PreToolUse"].insert(0, PERSONS_SETTINGS["hooks"]["PreToolUse"][0])
    doc["hooks"]["PreToolUse"][1]["hooks"].append({"type": "command", "command": "otro-control"})
    sp.write_bytes((json.dumps(doc, indent=4) + "\n").replace("\n", "\r\n").encode("utf-8"))
    res = uninstall(root)
    raw = sp.read_bytes()
    left = json.loads(raw)
    assert left == {"permissions": PERSONS_SETTINGS["permissions"],
                    "hooks": {"PreToolUse": [PERSONS_SETTINGS["hooks"]["PreToolUse"][0],
                                             {"matcher": doc["hooks"]["PreToolUse"][1]["matcher"],
                                              "hooks": [{"type": "command", "command": "otro-control"}]}]}}
    assert b"encorelab hook" not in raw                                      # sin `.encorelab/` ese resto lo bloqueaba todo
    assert raw.count(b"\n") == raw.count(b"\r\n") and b'\r\n    "permissions"' in raw     # su formato se respeta
    assert any("solo las entradas de EncoreLab" in n and "`encorelab hook policy`" in n for n in res["notes"])
    assert CLAUDE_SETTINGS in res["kept"]


def test_uninstall_of_a_settings_file_that_only_had_encorelab_entries_or_cannot_be_read(tmp_path, home):
    root = _installed(tmp_path)
    sp = root / CLAUDE_SETTINGS
    _write(sp, json.dumps(json.loads(_read(sp))))                            # mismo contenido, otro formato: «modificado»
    res = uninstall(root)
    assert not sp.exists() and CLAUDE_SETTINGS in res["removed"] and CLAUDE_SETTINGS not in res["kept"]

    other = tmp_path / "otro"
    other.mkdir()
    assert run_cli(other, "init", "--yes", "--primary", "claude") == 0
    broken = _read(other / CLAUDE_SETTINGS).rstrip()[:-1] + ",\n}  // comentario\n"
    _write(other / CLAUDE_SETTINGS, broken)
    res = uninstall(other)
    assert _read(other / CLAUDE_SETTINGS) == broken                          # no es JSON: no se toca, se dice qué borrar
    assert any("borra a mano" in n and "encorelab hook" in n for n in res["notes"])


# ---------------------------------------------------------------- enlaces simbólicos (setup9)
def test_a_linked_door_is_never_written_through_nor_deleted(tmp_path, home):
    gs.install(AGENTS_ROOT, ["claude"])
    door = home / ".claude" / "skills" / "encorelab"
    dotfiles = tmp_path / "dotfiles" / "encorelab"
    dotfiles.parent.mkdir()
    shutil.move(str(door), str(dotfiles))
    _link(dotfiles, door)
    mine = sorted(p.relative_to(dotfiles).as_posix() for p in dotfiles.rglob("*") if p.is_file())
    assert mine

    res = gs.install(AGENTS_ROOT, ["claude"])
    row = res["targets"][0]
    assert row["kept"] == ["encorelab"] and row["why"] == {"encorelab": "enlace"} and res["ok"] is False
    r = _cli("setup", "--engine", "claude", env={"ENCORELAB_HOME": str(home)})
    assert r.returncode == 1 and "es un enlace a otra carpeta" in r.stdout
    out = gs.uninstall()
    assert sorted(p.relative_to(dotfiles).as_posix() for p in dotfiles.rglob("*") if p.is_file()) == mine   # antes los borraba
    assert door.is_symlink() and any(str(door) in k for k in out["kept"])
    assert not (home / ".claude" / "skills" / "encoreauto").exists()         # lo que sí era de EncoreLab se fue

    forced = gs.install(AGENTS_ROOT, ["claude"], force=True)                 # --force quita el enlace, no la carpeta
    assert forced["ok"] and not door.is_symlink() and (door / "SKILL.md").is_file()
    assert "era un enlace" in forced["targets"][0]["backups"][0]
    assert sorted(p.relative_to(dotfiles).as_posix() for p in dotfiles.rglob("*") if p.is_file()) == mine


def test_project_uninstall_does_not_delete_through_a_link(tmp_path, home):
    root = _installed(tmp_path)
    agent = root / ".claude" / "skills" / "encore-dba"
    outside = tmp_path / "mis-skills" / "encore-dba"
    outside.parent.mkdir()
    shutil.move(str(agent), str(outside))
    _link(outside, agent)
    res = uninstall(root)
    assert (outside / "SKILL.md").is_file() and agent.is_symlink()
    assert ".claude/skills/encore-dba/SKILL.md" in res["kept"] and any("enlace" in n for n in res["notes"])
    assert not (root / ".claude" / "skills" / "encorelab").exists()

    other = tmp_path / "otro"
    other.mkdir()
    assert run_cli(other, "init", "--yes", "--primary", "claude") == 0
    _age(other)
    linked = other / ".claude" / "skills" / "encore-sereno"
    target = tmp_path / "mis-skills" / "encore-sereno"
    shutil.move(str(linked), str(target))
    _write(target / "SKILL.md", OLD_SKILL)
    _link(target, linked)
    res = update(other, AGENTS_ROOT)                                         # tampoco se escribe a través del enlace
    assert _read(target / "SKILL.md") == OLD_SKILL and ".claude/skills/encore-sereno" in res["kept"]


# ---------------------------------------------------------------- reemplazo de una sola vez, reparación y --force (setup8)
def test_a_door_left_half_copied_is_repaired(home):
    gs.install(AGENTS_ROOT, ["claude"])
    base = home / ".claude" / "skills"
    shutil.rmtree(base / "encorelab")
    (base / "encorelab").mkdir()                                             # la copia se cortó: carpeta vacía
    extra = [p for p in (base / "encoreauto").rglob("*") if p.is_file() and p.name != "SKILL.md"]
    for p in (base / "encoreidea").rglob("*"):                                # o quedó solo una parte
        if p.is_file() and p.name != "SKILL.md":
            p.unlink()
    mp = home / ".encorelab" / "global.json"
    mp.unlink()                                                              # y el registro no se alcanzó a escribir
    res = gs.install(AGENTS_ROOT, ["claude"])
    row = res["targets"][0]
    assert res["ok"] and not row["kept"] and "encorelab" in row["updated"]
    assert (base / "encorelab" / "SKILL.md").is_file()
    st = gs.status()["targets"][0]
    assert st["missing"] == 0 and st["modified"] == 0 and st["not_installed"] == []
    assert not [p.name for p in base.iterdir() if p.name.startswith(".")]    # sin carpetas temporales olvidadas
    assert extra is not None


def test_a_door_that_is_not_ours_is_reported_and_force_replaces_it_keeping_a_copy(home):
    base = home / ".claude" / "skills"
    for name in DOORS:                                                       # copiadas a mano desde otra versión
        (base / name).mkdir(parents=True)
        _write(base / name / "SKILL.md", OLD_SKILL)
    r = _cli("setup", "--engine", "claude", env={"ENCORELAB_HOME": str(home)})
    assert r.returncode == 1, r.stdout                                       # antes: «ya estaban al día», código 0
    assert "NO instalados" in r.stdout and "ya existía y no la instaló EncoreLab" in r.stdout
    assert "encorelab setup --force" in r.stdout and "Listo." not in r.stdout
    assert _read(base / "encorelab" / "SKILL.md") == OLD_SKILL
    st = _cli("setup", "--status", env={"ENCORELAB_HOME": str(home)})
    assert st.returncode == 1 and "ninguno" in st.stdout and "faltan comandos" in st.stdout and "—" not in st.stdout

    r = _cli("setup", "--engine", "claude", "--force", env={"ENCORELAB_HOME": str(home)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Listo." in r.stdout and "lo que había quedó guardado" in r.stdout
    assert _read(base / "encorelab" / "SKILL.md") != OLD_SKILL
    assert _skill_names(base) == sorted(DOORS)                               # la copia no queda como una skill más
    kept = list((home / ".encorelab" / "respaldos").glob("*/claude/encorelab/SKILL.md"))
    assert len(kept) == 1 and _read(kept[0]) == OLD_SKILL
    assert _cli("setup", "--status", env={"ENCORELAB_HOME": str(home)}).returncode == 0


def test_only_one_command_installs_the_doors_at_a_time(home):
    gs.install(AGENTS_ROOT)
    lock = home / ".encorelab" / ".lock"
    assert not lock.exists()                                                 # se suelta al terminar
    mp = home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    data["version"] = "1.4.9"
    _write(mp, json.dumps(data))
    _write(lock, "123")                                                      # otro comando lo está haciendo ahora mismo
    with pytest.raises(gs.Busy):
        with gs._Lock(0.0):
            pass
    assert gs.refresh_if_stale(AGENTS_ROOT) is None                          # la renovación automática no espera ni falla
    assert json.loads(_read(mp))["version"] == "1.4.9" and lock.exists()
    old = lock.stat().st_mtime - gs.LOCK_STALE - 60
    os.utime(lock, (old, old))                                               # candado de un proceso que murió: se limpia
    assert gs.refresh_if_stale(AGENTS_ROOT) is not None
    assert json.loads(_read(mp))["version"] == __version__ and not lock.exists()


# ---------------------------------------------------------------- la renovación automática, por el CLI (setup13, setup14)
def _aged_doors(home, version="1.4.9", edited=False):
    """Puertas de usuario de una versión anterior. Con ``edited``, además cambiadas por la persona."""
    gs.install(AGENTS_ROOT)
    mp = home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    data["version"] = version
    doors = []
    for t, sub in (("claude", ".claude"), ("agents", ".agents")):
        for name in DOORS:
            door = home / sub / "skills" / name / "SKILL.md"
            _write(door, OLD_SKILL)
            if not edited:
                data["targets"][t]["files"][f"{name}/SKILL.md"] = _sha(door)
            doors.append(door)
    _write(mp, json.dumps(data))
    return doors


def test_refresh_runs_inside_any_command_with_clean_stdout(tmp_path, home):
    doors = _aged_doors(home)
    env = {"ENCORELAB_HOME": str(home)}
    root = tmp_path / "proyecto"
    root.mkdir()
    r = _cli("--root", str(root), "doctor", "--json", env=env)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["environment"]["setup"]["current"] is True   # stdout sigue siendo JSON limpio
    assert f"encorelab: comandos de usuario actualizados a la versión {__version__}" in r.stderr
    assert all(_read(d) != OLD_SKILL for d in doors)
    again = _cli("--root", str(root), "doctor", "--json", env=env)
    assert "comandos de usuario" not in again.stderr                         # una sola vez


def test_refresh_does_not_run_inside_hook_nor_setup_status(tmp_path, home):
    doors = _aged_doors(home)
    env = {"ENCORELAB_HOME": str(home)}
    event = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(tmp_path),
             "tool_input": {"file_path": str(tmp_path / "a.txt"), "content": "x"}}
    r = _cli("hook", "policy", cwd=tmp_path, env=env, stdin=json.dumps(event))
    assert r.returncode == 0 and "comandos de usuario" not in r.stderr
    st = _cli("setup", "--status", env=env)
    assert st.returncode == 1 and "1.4.9" in st.stdout and "corre `encorelab setup`" in st.stdout
    assert "comandos de usuario actualizados" not in st.stderr
    assert json.loads(_cli("setup", "--status", "--json", env=env).stdout)["version"] == "1.4.9"
    assert all(_read(d) == OLD_SKILL for d in doors)                         # nadie las tocó


def test_refresh_does_not_claim_to_have_updated_what_the_person_edited(tmp_path, home):
    doors = _aged_doors(home, edited=True)
    env = {"ENCORELAB_HOME": str(home)}
    r = _cli("--root", str(tmp_path / "x"), "agents", "list", env=env)
    assert r.returncode == 0
    assert "comandos de usuario actualizados" not in r.stderr                # antes lo decía igual
    assert "no renové encorelab, encoreauto, encoreidea" in r.stderr and "encorelab setup --force" in r.stderr
    assert all(_read(d) == OLD_SKILL for d in doors)
    st = _cli("setup", "--status", env=env)
    assert "3 modificado(s)" in st.stdout and "modificados por ti" in st.stdout
    assert "no renové" not in _cli("--root", str(tmp_path / "x"), "agents", "list", env=env).stderr   # no en cada comando


# ---------------------------------------------------------------- la carpeta anotada manda (setup7)
def test_doors_are_refreshed_where_they_were_installed_not_where_the_environment_says(tmp_path, monkeypatch, _user_home):
    cfg = tmp_path / "claude-trabajo"
    cfg.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    gs.install(AGENTS_ROOT, ["claude"])
    door = cfg / "skills" / "encorelab" / "SKILL.md"
    assert door.is_file()
    mp = _user_home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    _write(door, OLD_SKILL)
    data["version"] = "1.4.9"
    data["targets"]["claude"]["files"]["encorelab/SKILL.md"] = _sha(door)
    _write(mp, json.dumps(data))

    monkeypatch.delenv("CLAUDE_CONFIG_DIR")                                  # el siguiente comando sale de otra terminal
    res = gs.refresh_if_stale(AGENTS_ROOT)
    assert res and res["targets"][0]["dir"] == str(cfg / "skills") and _read(door) != OLD_SKILL
    assert not (_user_home / ".claude").exists()                             # no aparecen puertas donde nadie las pidió
    assert [r["dir"] for r in gs.status()["targets"]] == [str(cfg / "skills")]

    res = gs.install(AGENTS_ROOT, ["claude"])                                # `setup` explícito sin la variable: las dos
    assert [r["dir"] for r in res["targets"]] == [str(_user_home / ".claude" / "skills")]
    assert [r["dir"] for r in res["others"]] == [str(cfg / "skills")]
    raw = json.loads(_read(mp))["targets"]["claude"]
    assert raw["dir"] == "~/.claude/skills" and [x["dir"] for x in raw["also"]] == [str(cfg / "skills")]
    assert len(gs.status()["targets"]) == 2
    gs.uninstall()
    assert not door.exists() and not (_user_home / ".claude" / "skills" / "encorelab").exists()


def test_a_recorded_folder_that_no_longer_exists_is_dropped_not_recreated(tmp_path, monkeypatch, _user_home):
    cfg = tmp_path / "claude-trabajo"
    cfg.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cfg))
    gs.install(AGENTS_ROOT, ["claude"])
    monkeypatch.delenv("CLAUDE_CONFIG_DIR")
    shutil.rmtree(cfg)
    res = gs.install(AGENTS_ROOT, ["claude"])
    assert res["dropped"] == [str(cfg / "skills")] and res["others"] == [] and not cfg.exists()
    assert [r["dir"] for r in gs.status()["targets"]] == [str(_user_home / ".claude" / "skills")]


# ---------------------------------------------------------------- mensajes y códigos de salida (setup13, setup15, setup17, setup18)
def test_doctor_says_when_the_doors_are_missing(tmp_path, home, capsys):
    gs.install(AGENTS_ROOT)
    env = {"ENCORELAB_HOME": str(home)}
    healthy = _cli("--root", str(tmp_path / "x"), "doctor", env=env)
    assert healthy.returncode == 0 and "Comandos de usuario (encorelab setup): ✓" in healthy.stdout
    shutil.rmtree(home / ".claude" / "skills")                               # la persona limpió su carpeta
    r = _cli("--root", str(tmp_path / "x"), "doctor", env=env)
    assert r.returncode == 1                                                 # antes: ✓ y código 0
    assert "Comandos de usuario (encorelab setup): ✗" in r.stdout and "faltan comandos" in r.stdout
    assert "Corre `encorelab setup`" in r.stdout
    j = _cli("--root", str(tmp_path / "x"), "doctor", "--json", env=env)
    assert j.returncode == 1 and json.loads(j.stdout)["doors"]["problems"]
    st = _cli("setup", "--status", env=env)
    assert st.returncode == 1 and "faltante(s)" in st.stdout
    assert _cli("setup", env=env).returncode == 0                            # y `setup` lo arregla
    assert _cli("--root", str(tmp_path / "x"), "doctor", env=env).returncode == 0


def test_doctor_checks_the_project_files_and_version(tmp_path, home, capsys):
    root = _installed(tmp_path)
    assert run_cli(root, "doctor") == 0
    shutil.rmtree(root / ".claude" / "skills" / "encore-dba")
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    assert "que EncoreLab instaló" in capsys.readouterr().out
    assert run_cli(root, "update") == 0                                      # `update` repone lo que falta
    assert (root / ".claude" / "skills" / "encore-dba" / "SKILL.md").is_file() and run_cli(root, "doctor") == 0
    _age(root)
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    assert "corre `encorelab update`" in capsys.readouterr().out


def test_doctor_warns_when_the_project_door_is_not_the_user_door(tmp_path, home, capsys):
    gs.install(AGENTS_ROOT)
    root = _installed(tmp_path)
    assert gs.differs_from_project(root) == []
    door = root / ".claude" / "skills" / "encorelab" / "SKILL.md"
    _write(door, _read(door) + "\nAjuste de mi equipo.\n")
    capsys.readouterr()
    assert run_cli(root, "doctor") == 0                                      # es un aviso, no una falla
    out = capsys.readouterr().out
    assert "! encorelab: la copia de este proyecto (.claude/skills/)" in out and "manda la de usuario" in out


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="necesita una carpeta sin permiso de escritura")
def test_a_folder_without_permission_gives_a_message_and_the_rest_is_installed(home):
    locked = home / ".claude"
    locked.mkdir()
    locked.chmod(0o555)
    try:
        r = _cli("setup", env={"ENCORELAB_HOME": str(home)})
        assert r.returncode == 1
        assert "Traceback" not in r.stderr and "Traceback" not in r.stdout
        assert "no pude escribir en" in r.stdout and "Revisa de quién es esa carpeta" in r.stdout
        assert (home / ".agents" / "skills" / "encorelab" / "SKILL.md").is_file()    # lo demás sí quedó
        st = gs.status()
        assert [t["target"] for t in st["targets"] if t["skills"]] == ["agents"]
    finally:
        locked.chmod(0o755)
    assert _cli("setup", env={"ENCORELAB_HOME": str(home)}).returncode == 0

    skills = home / ".claude" / "skills"
    skills.chmod(0o555)
    try:
        bad, _warn = gs.problems()
        assert any("no tengo permiso de escritura" in b for b in bad)
    finally:
        skills.chmod(0o755)


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="necesita una carpeta sin permiso de escritura")
def test_init_in_a_read_only_folder_gives_a_message_not_a_traceback(tmp_path, home):
    root = tmp_path / "solo-lectura"
    root.mkdir()
    root.chmod(0o555)
    try:
        for args in (("init", "--yes", "--primary", "claude"), ("init", "--bare"), ("agents", "install", "--engine", "codex")):
            r = _cli("--root", str(root), *args, env={"ENCORELAB_HOME": str(home)}, stdin="")
            assert r.returncode == 1 and "Traceback" not in r.stderr, args
            assert "sin permiso" in r.stderr
    finally:
        root.chmod(0o755)


def test_doctor_shows_the_macos_version_not_the_kernel(tmp_path, home, monkeypatch, capsys):
    import platform
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    monkeypatch.setattr(platform, "release", lambda: "25.6.0")
    monkeypatch.setattr(platform, "mac_ver", lambda: ("26.6.2", ("", "", ""), "arm64"))
    assert run_cli(tmp_path / "x", "doctor") == 0
    assert "Computador: macOS 26.6.2 " in capsys.readouterr().out
    assert run_cli(tmp_path / "x", "doctor", "--json") == 0
    env = json.loads(capsys.readouterr().out)["environment"]
    assert env["os_version"] == "26.6.2" and env["release"] == "25.6.0"      # el kernel queda aparte


def test_messages_speak_in_tu_and_without_dashes(tmp_path, home, capsys):
    for slash in (True, False):
        block = policy_block("_encore_sdd", "_encore_fwd", slash)
        assert "—" not in block and "–" not in block
        assert not any(w in block for w in (" escriba ", "corra ", " lea ", " siga ", " pida ", "Nunca borre,", "úselos",
                                            "registre el avance"))             # de usted a tú
        assert "encorelab/references/piloto-automatico.md" not in block      # esa ruta no existe en un proyecto
        assert "`references/piloto-automatico.md`, dentro de la carpeta de" in block
    capsys.readouterr()
    assert run_cli(tmp_path, "agents", "show") == 2
    err = capsys.readouterr().err
    assert "falta el nombre del agente" in err and "None" not in err
    root = _installed(tmp_path)
    edited = root / ".claude" / "skills" / "encore-dba" / "SKILL.md"
    _write(edited, _read(edited) + "\nmía\n")
    capsys.readouterr()
    assert run_cli(root, "agents", "uninstall") == 0
    out = capsys.readouterr().out
    assert "conservados (los modificaste tú) 1" in out and "usted" not in out
    assert "= .claude/skills/encore-dba/SKILL.md" in out                     # y dice cuáles
    assert run_cli(root, "agents", "uninstall") == 0
    assert "no hay nada que quitar" in capsys.readouterr().out


@pytest.mark.parametrize("command, text", [("setup", "Una vez por computador"), ("update", "Pone al día este proyecto"),
                                           ("doctor", "Diagnóstico"), ("init", "Prepara la carpeta actual")])
def test_help_of_each_command_says_what_it_does(command, text, capsys):
    from encorelab.cli import build_parser
    with pytest.raises(SystemExit):
        build_parser().parse_args([command, "--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert text in out and "—" not in out


def test_new_options_are_offered(capsys):
    from encorelab.cli import build_parser
    for command, flag in (("setup", "--force"), ("update", "--downgrade"), ("update", "--no-claude-hook"), ("init", "--nested")):
        with pytest.raises(SystemExit):
            build_parser().parse_args([command, "--help"])
        assert flag in capsys.readouterr().out


# ---------------------------------------------------------------- las marcas del bloque valen solo en su propia línea
def _aged_block(raw):
    """El mismo archivo con el bloque de una versión anterior (una regla con otro texto)."""
    aged = raw.replace("Regla no destructiva".encode("utf-8"), "Regla de la versión anterior".encode("utf-8"))
    assert aged != raw
    return aged


@pytest.mark.parametrize("nl", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_a_marker_inside_a_sentence_is_not_the_block(tmp_path, home, nl):
    root = tmp_path / "proyecto"
    root.mkdir()
    # la persona documenta el bloque en su propio texto: esa mención no es el inicio del bloque
    mine = (f"# Mi proyecto\n\nEl bloque de EncoreLab empieza en `{BLOCK_BEGIN}` y termina en `{BLOCK_END}`.\n"
            "No tocar producción.\n").encode("utf-8").replace(b"\n", nl)
    entry = root / "CLAUDE.md"
    entry.write_bytes(mine)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    raw = entry.read_bytes()
    assert raw.startswith(mine + nl + nl + BLOCK_BEGIN.encode())             # el bloque se añadió: la mención no contaba
    entry.write_bytes(_aged_block(raw))
    _age(root)
    update(root, AGENTS_ROOT)
    assert entry.read_bytes() == raw                                         # solo cambió el bloque de verdad
    uninstall(root)
    assert entry.read_bytes() == mine                                        # y al quitarlo, el texto queda byte a byte


def test_a_stray_begin_line_does_not_drag_the_persons_text(tmp_path, home):
    root = _installed(tmp_path)
    entry = root / "CLAUDE.md"
    block = entry.read_bytes()
    stray = (BLOCK_BEGIN + "\n## Mis reglas\n\nEsto es mío y está entre dos marcas de inicio.\n\n").encode("utf-8")
    entry.write_bytes(stray + _aged_block(block))                            # un bloque a medias quedó más arriba
    _age(root)
    update(root, AGENTS_ROOT)
    assert entry.read_bytes() == stray + block                               # se renueva el bloque completo, no lo de arriba
    update(root, AGENTS_ROOT)
    assert entry.read_bytes() == stray + block                               # y repetirlo no cambia nada


def test_a_begin_without_its_end_is_left_alone_and_reported(tmp_path, home, capsys):
    root = _installed(tmp_path)
    entry = root / "CLAUDE.md"
    broken = (BLOCK_BEGIN + "\n## Reglas a medias\n\nAlguien borró la línea de cierre.\n").encode("utf-8")
    entry.write_bytes(broken)
    _age(root)
    res = update(root, AGENTS_ROOT)
    assert entry.read_bytes() == broken                                      # no se adivina dónde termina
    assert any(BLOCK_END in n and "encorelab update" in n for n in res["notes"])
    assert res["complete"] is False and _manifest(root)["version"] == "1.4.0"   # no se anota como puesto al día
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    assert "no tiene completo el bloque de reglas" in capsys.readouterr().out


def test_removing_the_block_keeps_the_persons_lines_apart():
    from encorelab.agents.installer import _strip_block
    block = (BLOCK_BEGIN + "\nreglas\n" + BLOCK_END).encode("utf-8")
    assert _strip_block(b"antes" + b"\n\n" + block + b"\n" + b"despues\n") == b"antes\ndespues\n"
    assert _strip_block(b"antes\n" + b"\n\n" + block + b"\n" + b"despues\n") == b"antes\ndespues\n"
    assert _strip_block(b"antes\r\n\r\n" + block.replace(b"\n", b"\r\n") + b"\r\ndespues\r\n") == b"antes\r\ndespues\r\n"
    assert _strip_block(block + b"\n") == b"" and _strip_block(b"sin bloque\n") is None
    assert _strip_block(("ver `" + BLOCK_BEGIN + "` y `" + BLOCK_END + "`\n").encode("utf-8")) is None    # solo menciones


def test_doctor_flags_an_entry_file_without_the_rules(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    root.mkdir()
    (root / "CLAUDE.md").write_bytes("# Reglas en Windows-1252: año, ñandú\n".encode("cp1252"))
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0        # se prepara, pero ese archivo no se toca
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1
    out = capsys.readouterr().out
    assert "CLAUDE.md no está guardado en UTF-8" in out and "encorelab update" in out
    _write(root / "CLAUDE.md", "# Reglas, ahora en UTF-8: año, ñandú\n")     # la persona lo guarda en UTF-8
    update(root, AGENTS_ROOT)
    assert BLOCK_BEGIN in _read(root / "CLAUDE.md")
    assert run_cli(root, "doctor") == 0
    (root / "CLAUDE.md").unlink()                                            # y si lo borra, también se dice
    capsys.readouterr()
    assert run_cli(root, "doctor") == 1 and "falta CLAUDE.md" in capsys.readouterr().out


# ---------------------------------------------------------------- setup a mano tampoco baja de versión
def test_explicit_setup_does_not_downgrade_newer_user_commands(home, capsys):
    doors = _aged_doors(home, version="9.9.9")                               # las dejó un kernel más nuevo
    assert run_cli(home, "setup") == 1
    err = capsys.readouterr().err
    assert "9.9.9" in err and "actualiza el kernel" in err and "encorelab setup --force" in err
    assert all(_read(d) == OLD_SKILL for d in doors)
    assert json.loads(_read(home / ".encorelab" / "global.json"))["version"] == "9.9.9"
    assert run_cli(home, "setup", "--json") == 1
    assert json.loads(capsys.readouterr().out)["newer"] is True
    assert run_cli(home, "setup", "--status") == 1                           # mirar el estado sigue funcionando
    capsys.readouterr()
    assert run_cli(home, "setup", "--force") == 0                            # la persona lo pide: se reemplazan
    assert all(_read(d) != OLD_SKILL for d in doors)
    assert json.loads(_read(home / ".encorelab" / "global.json"))["version"] == __version__


def test_uninstalling_a_mistaken_home_project_keeps_the_user_commands(home):
    gs.install(AGENTS_ROOT)
    door = home / ".claude" / "skills" / "encorelab" / "SKILL.md"
    other = home / ".claude" / "skills" / "encore-dba" / "SKILL.md"          # un agente que sí instaló ese `init` de la 1.4
    other.parent.mkdir(parents=True)
    _write(other, OLD_SKILL)
    # un `encorelab init` de la 1.4 en la carpeta de usuario anotó las puertas como archivos del proyecto
    _write(home / MANIFEST, json.dumps({"version": "1.4.0", "engines": ["claude-code"], "files": {
        ".claude/skills/encorelab/SKILL.md": _sha(door), ".claude/skills/encore-dba/SKILL.md": _sha(other)}}))
    res = uninstall(home)
    assert door.is_file() and not other.exists()                             # la puerta de usuario se queda
    assert ".claude/skills/encorelab/SKILL.md" in res["kept"]
    assert any("encorelab setup --uninstall" in n for n in res["notes"])
    assert gs.status()["installed"] is True


def test_handoff_that_cannot_be_read_is_one_line_not_a_traceback(tmp_path, home, capsys):
    root = _installed(tmp_path)
    bad = root / "roto.json"
    _write(bad, "{ esto no es json")
    capsys.readouterr()
    assert run_cli(root, "handoff", "validate", str(bad)) == 2
    assert "no es JSON válido" in capsys.readouterr().err
    assert run_cli(root, "handoff", "validate", str(root / "no-existe.json")) == 2
    assert "no encuentro el handoff" in capsys.readouterr().err
    _write(bad, "[1, 2]")
    assert run_cli(root, "state", "advance", "--handoff", str(bad)) == 2
    assert "debe ser un objeto JSON" in capsys.readouterr().err
    bom = root / "con-marca.json"                                            # un editor de Windows lo guardó con marca
    bom.write_bytes(b"\xef\xbb\xbf" + json.dumps({"agent": "x"}).encode("utf-8"))
    assert run_cli(root, "handoff", "validate", str(bom)) == 1               # se lee; lo que falla es su contenido


# ---------------------------------------------------------------- lo que encontró la última revisión
def test_a_bom_before_the_block_does_not_hide_it(tmp_path, home):
    """Un editor (PowerShell 5.1, Visual Studio) guarda CLAUDE.md como «UTF-8 con BOM»: el bloque sigue siendo el mismo."""
    from encorelab.agents.installer import BOM
    root = _installed(tmp_path)
    entry = root / "CLAUDE.md"
    block = entry.read_bytes()
    assert block.startswith(BLOCK_BEGIN.encode())                            # el bloque empieza en el primer byte
    entry.write_bytes(BOM + _aged_block(block))
    _age(root)
    res = update(root, AGENTS_ROOT)
    assert entry.read_bytes() == BOM + block                                 # renovado en su lugar: ni un segundo bloque
    assert entry.read_bytes().count(BLOCK_BEGIN.encode()) == 1 and any(u.startswith("CLAUDE.md") for u in res["updated"])
    update(root, AGENTS_ROOT)
    assert entry.read_bytes() == BOM + block
    assert run_cli(root, "doctor") == 0
    mine = b"Mis reglas, escritas despues del bloque.\n"
    entry.write_bytes(BOM + block + mine)                                    # la persona sigue escribiendo debajo
    update(root, AGENTS_ROOT)
    assert entry.read_bytes() == BOM + block + mine
    uninstall(root)
    assert entry.read_bytes() == BOM + mine                                  # sale solo el bloque: queda la marca y su texto


def test_an_entry_file_with_old_mac_line_ends_keeps_them(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    mine = b"# Mis reglas\r\rUna linea.\r"                                   # solo CR, como los Mac antiguos
    entry = root / "CLAUDE.md"
    entry.write_bytes(mine)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    raw = entry.read_bytes()
    assert raw.startswith(mine + b"\r\r" + BLOCK_BEGIN.encode()) and b"\n" not in raw
    res = update(root, AGENTS_ROOT)                                          # nada cambió: no se reescribe con otro fin de línea
    assert entry.read_bytes() == raw and not any(u.startswith("CLAUDE.md") for u in res["updated"])
    uninstall(root)
    assert entry.read_bytes() == mine


@pytest.mark.skipif(os.name == "nt", reason="crear enlaces en Windows pide permisos especiales")
def test_claude_md_linked_to_agents_md_is_written_once(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    _write(root / "AGENTS.md", "# Reglas del equipo\n")
    os.symlink("AGENTS.md", root / "CLAUDE.md")                              # una forma común de compartir las reglas
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "codex") == 0
    first = (root / "AGENTS.md").read_bytes()
    assert first.count(BLOCK_BEGIN.encode()) == 1 and (root / "CLAUDE.md").is_symlink()
    for _ in range(2):
        res = update(root, AGENTS_ROOT)
        assert (root / "AGENTS.md").read_bytes() == first                    # repetir no reescribe nada
        assert not any("bloque EncoreLab" in u for u in res["updated"])


def test_an_entry_path_that_is_a_folder_gives_a_note_and_does_not_hold_the_version(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    root.mkdir()
    (root / "CLAUDE.md").mkdir()                                             # una carpeta con el nombre del archivo de reglas
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0        # se prepara igual y lo dice
    assert "CLAUDE.md es una carpeta y no un archivo" in capsys.readouterr().out
    assert run_cli(root, "doctor") == 0
    assert "CLAUDE.md es una carpeta" in capsys.readouterr().out
    _age(root)                                                               # la carpeta no deja el proyecto en la versión vieja
    res = update(root, AGENTS_ROOT)
    assert res["complete"] and json.loads(_read(root / ENCORE_DIR / "manifest.json"))["version"] == __version__
    assert run_cli(root, "doctor") == 0


@pytest.mark.skipif(os.name == "nt", reason="crear enlaces en Windows pide permisos especiales")
@pytest.mark.parametrize("primary, secondary", [("claude", "codex"), ("codex", "claude")])
def test_a_broken_link_does_not_take_the_file_of_another_assistant(tmp_path, home, capsys, primary, secondary):
    root = tmp_path / "proyecto"
    root.mkdir()
    os.symlink("AGENTS.md", root / "CLAUDE.md")                              # el enlace llegó antes que el archivo
    assert run_cli(root, "init", "--yes", "--primary", primary, "--secondary", secondary) == 0
    assert (root / "AGENTS.md").is_file() and (root / "CLAUDE.md").is_symlink()       # en cualquier orden, Codex tiene sus reglas
    update(root, AGENTS_ROOT)
    raw = (root / "AGENTS.md").read_bytes()
    assert raw.count(BLOCK_BEGIN.encode()) == 1
    res = update(root, AGENTS_ROOT)                                          # y repetir ya no cambia nada
    assert (root / "AGENTS.md").read_bytes() == raw and not any("bloque EncoreLab" in u for u in res["updated"])
    capsys.readouterr()
    assert run_cli(root, "doctor") == 0


@pytest.mark.skipif(os.name == "nt", reason="los enlaces duros y los permisos de Windows son otros")
def test_the_same_file_under_another_name_is_written_once(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    _write(root / "AGENTS.md", "# Reglas del equipo\n")
    os.link(root / "AGENTS.md", root / "CLAUDE.md")                          # enlace duro: dos nombres, un archivo
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "codex") == 0
    first = (root / "AGENTS.md").read_bytes()
    assert first.count(BLOCK_BEGIN.encode()) == 1 and (root / "CLAUDE.md").read_bytes() == first
    res = update(root, AGENTS_ROOT)
    assert (root / "AGENTS.md").read_bytes() == first and not any("bloque EncoreLab" in u for u in res["updated"])


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="necesita un archivo sin permiso de lectura")
def test_an_entry_file_that_cannot_be_read_is_said_everywhere(tmp_path, home, capsys):
    root = tmp_path / "proyecto"
    root.mkdir()
    _write(root / "CLAUDE.md", "# mio\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    os.chmod(root / "CLAUDE.md", 0)
    try:
        res = update(root, AGENTS_ROOT)
        assert any("CLAUDE.md no se puede leer como archivo" in n for n in res["notes"])
        capsys.readouterr()
        assert run_cli(root, "doctor") == 1                                  # doctor ya no dice que está todo bien
        assert "CLAUDE.md no se puede leer" in capsys.readouterr().out
        out = uninstall(root)                                                # y desinstalar termina, con una nota
        assert any("CLAUDE.md no se puede leer" in n for n in out["notes"])
        assert not (root / ENCORE_DIR / "manifest.json").exists()
    finally:
        os.chmod(root / "CLAUDE.md", 0o644)
    assert BLOCK_BEGIN.encode() in (root / "CLAUDE.md").read_bytes()         # no se tocó


@pytest.mark.parametrize("mine", [b"uno\ndos\rtres\r", b"uno\ndos\r", b"uno\r\ndos\r"])
def test_a_file_that_ends_in_a_lone_cr_comes_back_byte_by_byte(tmp_path, home, mine):
    root = tmp_path / "proyecto"
    root.mkdir()
    entry = root / "CLAUDE.md"
    entry.write_bytes(mine)
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    raw = entry.read_bytes()
    res = update(root, AGENTS_ROOT)                                          # nada cambió: no se reescribe
    assert entry.read_bytes() == raw and not any(u.startswith("CLAUDE.md") for u in res["updated"])
    uninstall(root)
    assert entry.read_bytes() == mine


def test_handoff_fields_of_the_wrong_type_are_errors_not_tracebacks(tmp_path, home, capsys):
    root = _installed(tmp_path)
    base = {"agent": "encore-strategist", "phase": "preflight", "status": "completed",
            "summary": "Se completó el brief con todos sus campos.",
            "artifacts": [1, {"x": 1}], "claims_file": 7, "verification": "passed", "next": {"agent": "human"}}
    bad = root / "tipos.json"
    _write(bad, json.dumps(base))
    capsys.readouterr()
    rc = run_cli(root, "handoff", "validate", str(bad))
    out = capsys.readouterr().out
    assert rc == 1 and "artifacts debe ser una lista de rutas (texto)" in out
    assert "claims_file debe ser una ruta" in out and "verification debe ser un objeto" in out
    _write(bad, json.dumps(dict(base, status=["completed"], artifacts=[])))
    assert run_cli(root, "handoff", "validate", str(bad)) == 1 and "status inválido" in capsys.readouterr().out
    # una frase en lugar de una ruta, más larga que un nombre de archivo: en Python 3.9 era un volcado
    _write(bad, json.dumps(dict(base, artifacts=["x" * 400], claims_file="y" * 400, verification={"result": "passed"})))
    assert run_cli(root, "handoff", "validate", str(bad)) == 1
    out = capsys.readouterr().out
    assert "artefacto declarado no existe" in out and "claims_file no existe" in out


def test_commands_inside_a_subfolder_point_to_the_project(tmp_path, home, capsys):
    root = _installed(tmp_path)
    sub = root / "src" / "modulo"
    sub.mkdir(parents=True)
    capsys.readouterr()
    assert run_cli(sub, "mode") == 1
    out = capsys.readouterr().out
    assert "está dentro del proyecto" in out and "init --yes" not in out
    assert run_cli(sub, "resume", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert data["initialized"] is False and os.path.samefile(data["inside"], root)
    lone = tmp_path / "suelta"
    lone.mkdir()
    assert run_cli(lone, "resume", "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"initialized": False, "inside": None}
    for folder, inside in ((sub, True), (lone, False)):                      # `mode --json` responde igual, con código 1
        assert run_cli(folder, "mode", "--json") == 1
        data = json.loads(capsys.readouterr().out)
        assert data["initialized"] is False and bool(data["inside"]) is inside


def test_init_names_the_primary_assistant_first(tmp_path, home, capsys):
    for primary, opens, typed in (("gemini", "Abre Gemini CLI aquí y escribe", "gemini"),
                                  ("codex", "Abre Codex aquí y escribe", "codex"),
                                  ("claude", "Abre Claude Code aquí y escribe", "claude")):
        root = tmp_path / primary
        root.mkdir()
        capsys.readouterr()
        assert run_cli(root, "init", "--yes", "--primary", primary, "--secondary", "none", "--autopilot") == 0
        out = capsys.readouterr().out
        assert opens in out and f"$ {typed}" in out
        assert "encorelab mode paso --by human" in out                       # cómo se sale del piloto, tal como lo pide el kernel
    for primary, secondary, opens, other in (("claude", "codex", "Abre Claude Code aquí y escribe", "En Codex: $encoreauto"),
                                             ("codex", "claude", "Abre Codex aquí y escribe", "En Claude Code: /encoreauto")):
        root = tmp_path / f"{primary}-{secondary}"
        root.mkdir()
        capsys.readouterr()
        assert run_cli(root, "init", "--yes", "--primary", primary, "--secondary", secondary, "--autopilot") == 0
        out = capsys.readouterr().out
        assert opens in out and other in out and out.index(opens) < out.index(other)
    block = policy_block("_encore_sdd", "_encore_next", True)
    assert "encorelab mode paso --by human" in block and "mode paso|piloto" not in block


def test_text_after_the_block_that_ends_in_a_lone_cr_does_not_rewrite_the_block(tmp_path, home):
    root = tmp_path / "proyecto"
    root.mkdir()
    entry = root / "CLAUDE.md"
    entry.write_bytes(b"uno\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    with open(entry, "ab") as f:                                             # la persona sigue escribiendo debajo del bloque
        f.write(b"despues\r")
    raw = entry.read_bytes()
    assert b"\r\n" not in raw
    res = update(root, AGENTS_ROOT)                                          # el bloque sigue en LF: no hay nada que renovar
    assert entry.read_bytes() == raw and not any(u.startswith("CLAUDE.md") for u in res["updated"])
    uninstall(root)
    assert entry.read_bytes() == b"uno\ndespues\r"


def test_an_empty_file_has_no_identity_to_compare(tmp_path):
    from encorelab.agents.installer import _identity
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_bytes(b"")
    b.write_bytes(b"")
    assert _identity(a) is None and _identity(b) is None                     # en FAT los vacíos comparten número
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    assert _identity(a) and _identity(b) and _identity(a) != _identity(b)
    assert _identity(tmp_path / "no-existe.md") is None
