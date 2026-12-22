"""1.5.1: `init --force` compara con lo vigente y propone lo último que se dijo; `encorelab upgrade` explica bien qué pasó."""
import copy
import http.client
import json
import re
import shlex
import sys

import pytest

from encorelab import ENCORE_DIR, __version__, setup_wizard as sw, upgrade as up
from encorelab.brief import TEMPLATE, validate_brief
from encorelab.claims import Claim, ClaimStore, Evidence
from encorelab.memory import render_resume, resume_view
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

FORCE = ("init", "--force", "--yes")
GOAL = "bajar los costos de soporte"


def _json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def _setup(root):
    return _json(root / ENCORE_DIR / "setup.json")


def _edit_setup(root, **changes):
    data = {**_setup(root), **changes}
    (root / ENCORE_DIR / "setup.json").write_text(json.dumps(data), encoding="utf-8")


def _pending(root):
    return _setup(root).get("pending_changes")


def _context(root, folder="_encore_sdd"):
    return root / folder / "inputs" / "contexto.md"


def _state(root, **fields):
    sm = StateMachine(root)
    sm.state.update(fields)
    sm.save()


def _mode(root):
    return StateMachine(root).status()["mode"]


def _resume(root):
    return render_resume(resume_view(StateMachine(root)))


def _adopt(root, phase="excavacion", **fields):
    """La Brújula cerró el brief y el ciclo sigue en ``phase``."""
    brief = {**copy.deepcopy(TEMPLATE), "objective": GOAL, "route": "evoluciona", "success_metrics": ["paridad 100 %"],
             "reviewers": {"mode": "single", "critic": "claude", "cross": "codex", "optimizer": "codex", "sample": 20}, **fields}
    brief["decision"].update(choice="reengineer", why="la lógica de negocio sirve y está probada")
    assert validate_brief(brief) == []
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(brief), encoding="utf-8")
    _state(root, phase=phase, route=brief["route"], completed=["init", "preflight"])


class _Tty:
    def __init__(self, base):
        self._b = base

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._b, name)


@pytest.fixture
def interview(monkeypatch):
    """Corre el asistente como una persona. ``pick`` responde las preguntas con opciones y ``say`` las demás, por un trozo
    de su texto; lo que no está ahí es un Enter. Devuelve el código, lo que se propuso y las opciones que se mostraron."""
    def run(root, *args, pick=None, say=None):
        real, seen, shown, asked = sw.UI.choose, {}, {}, []

        def choose(self, question, options, default=1):
            seen[question], shown[question] = options[default - 1][0], [k for k, _ in options]
            answer = next((v for k, v in (pick or {}).items() if k in question), None)
            return answer or real(self, question, options, default)

        def typed(prompt=""):
            asked.append(prompt)
            assert len(asked) < 60, f"pregunta sin fin: {prompt}"
            seen[prompt.strip().splitlines()[0].strip()] = prompt
            answer = next((v for k, v in (say or {}).items() if k in prompt), "")
            if isinstance(answer, BaseException):
                raise answer
            return answer
        with monkeypatch.context() as m:
            for name in machine.ASSISTANT_ENV:
                m.delenv(name, raising=False)
            m.setattr(sw.UI, "choose", choose)
            m.setattr("builtins.input", typed)
            m.setattr(sys, "stdin", _Tty(sys.stdin))
            return run_cli(root, "init", *args), seen, shown
    return run


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proyecto"
    root.mkdir()

    def make(*args):
        assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "none", *args) == 0
        return root
    return make


# ------------------------------------------------------------------ el camino «shift» (instalacion1)
@pytest.mark.parametrize("phase", ["init", "arquitectura"])
def test_force_keeps_the_same_behavior_route(project, capsys, phase):
    root = project("--route", "shift", "--objective", "mismo comportamiento")
    assert re.search(r"\*\*Camino:\*\* shift · \w+", _context(root).read_text(encoding="utf-8"))      # con su explicación
    _state(root, phase=phase)
    capsys.readouterr()
    assert run_cli(root, *FORCE) == 0
    assert _setup(root)["route"] == "shift" and _pending(root) is None and "camino" not in capsys.readouterr().out


def test_the_interview_offers_the_same_behavior_route_only_when_it_is_yours(project, interview):
    root = project("--route", "shift")
    rc, seen, _ = interview(root, "--force")
    assert rc == 0 and seen["Elige el camino"] == "shift" and _setup(root)["route"] == "shift"
    assert interview(root, "--force", pick={"Elige": "forge"})[0] == 0 and _setup(root)["route"] == "forge"
    # 1.6: la lista termina con «No sé: recomiéndame una ruta», que es la otra forma de llegar a shift
    assert interview(root, "--force")[2]["Elige el camino"] == ["nuevo", "mejora", "forge", "evoluciona", "rebuild", "recomienda"]


# ------------------------------------------------------------------ lo anotado para el ciclo siguiente (instalacion2)
def test_what_was_noted_survives_the_next_force_and_the_new_cycle(project, capsys):
    root = project("--route", "rebuild", "--objective", "bajar costos")
    _state(root, phase="arquitectura")
    assert run_cli(root, *FORCE, "--objective", "vender mas") == 0
    noted = {"objetivo": ["bajar costos", "vender mas"]}
    assert _pending(root) == noted and "ya está cerrado (fase arquitectura)" in capsys.readouterr().out
    _state(root, phase="concluido")
    assert run_cli(root, *FORCE) == 0
    out = capsys.readouterr().out
    assert _pending(root) == noted and "ya concluyó" in out and "ya está cerrado" not in out
    assert run_cli(root, "loop", "new") == 0
    assert "objetivo: bajar costos → vender mas" in _resume(root)
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--level", "detallado") == 0
    out = capsys.readouterr().out
    assert _pending(root) == {**noted, "muestra de Los Fiscales": [20, 40]}
    assert "el brief que se está preparando" in out and "ya está cerrado" not in out
    assert "objetivo: bajar costos → vender mas" in _resume(root)
    assert run_cli(root, *FORCE, "--objective", "bajar costos", "--level", "completo") == 0          # como estaba: ya no cuenta
    assert _pending(root) is None and "La persona cambió esto" not in _resume(root)


def test_changes_made_with_the_cycle_concluded_are_noted(project, capsys):
    root = project("--route", "rebuild", "--objective", "bajar costos")
    _state(root, phase="concluido")
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--objective", "vender mas", "--route", "evoluciona") == 0
    assert "/encoreloop evolve" in capsys.readouterr().out
    assert run_cli(root, "loop", "new") == 0
    assert "camino: rebuild → evoluciona · objetivo: bajar costos → vender mas" in _resume(root)


def test_a_half_written_brief_of_the_new_cycle_is_not_what_was_in_force(project):
    root = project()
    _adopt(root, "concluido")
    assert run_cli(root, "loop", "new") == 0
    p = root / ENCORE_DIR / "brief.json"
    p.write_text(json.dumps({**_json(p), "objective": "un borrador de La Brújula para este ciclo"}), encoding="utf-8")
    assert run_cli(root, *FORCE, "--objective", "vender mas") == 0
    assert _pending(root) == {"objetivo": [GOAL, "vender mas"]}


# ------------------------------------------------------------------ el nivel (instalacion3)
def test_the_level_is_compared_with_the_cycle_and_not_with_setup(project, capsys):
    root = project("--level", "completo")
    _state(root, phase="excavacion")
    _edit_setup(root, level="detallado")                                       # así lo dejaba la 1.5.0
    capsys.readouterr()
    assert run_cli(root, *FORCE) == 0
    out = capsys.readouterr().out
    assert "nivel detallado" in out and "--level detallado" in out and "sigue en completo" in out
    assert (_setup(root)["level"], StateMachine(root).state["doc_level"]) == ("completo", "completo")
    _edit_setup(root, level="detallado")
    assert run_cli(root, *FORCE, "--level", "detallado") == 0
    assert "Nivel: completo → detallado" in capsys.readouterr().out
    assert (_setup(root)["level"], StateMachine(root).state["doc_level"]) == ("detallado", "detallado")


def test_the_interview_proposes_the_level_of_the_cycle(project, interview, capsys):
    root = project("--level", "completo", "--route", "forge")
    _state(root, phase="excavacion")
    _edit_setup(root, level="detallado")
    rc, seen, _ = interview(root, "--force")
    assert rc == 0 and seen["¿Qué tan profundo?"] == "completo" and "nivel detallado" in capsys.readouterr().out
    assert StateMachine(root).state["doc_level"] == "completo"                 # un Enter no cambia la profundidad


def test_a_bare_project_keeps_its_level_until_another_one_is_asked(tmp_path):
    assert run_cli(tmp_path, "init", "--bare") == 0 and run_cli(tmp_path, *FORCE, "--primary", "claude") == 0
    assert (_setup(tmp_path)["level"], StateMachine(tmp_path).state["doc_level"]) == ("ligero", "esencial")
    assert run_cli(tmp_path, *FORCE, "--level", "completo") == 0
    assert (_setup(tmp_path)["level"], StateMachine(tmp_path).state["doc_level"]) == ("completo", "completo")


# ------------------------------------------------------------------ lo vigente es el brief (instalacion4)
def test_the_interview_proposes_the_brief_and_repeating_it_changes_nothing(project, interview, capsys):
    root = project("--route", "rebuild")
    _adopt(root, reviewers={"mode": "dual", "critic": "claude", "cross": "codex", "optimizer": "codex", "sample": 20})
    capsys.readouterr()
    rc, seen, _ = interview(root, "--force")
    out = capsys.readouterr().out
    assert rc == 0 and seen["Elige el camino"] == "evoluciona" and seen["¿Quieres un segundo modelo como fiscal?"] == "codex"
    assert any(f"[{GOAL}]" in str(v) for k, v in seen.items() if k.startswith("¿Qué quieres lograr"))
    assert _pending(root) is None and "estos cambios" not in out
    assert (_setup(root)["route"], _setup(root)["objective_hint"]) == ("evoluciona", GOAL)
    assert interview(root, "--force", say={"lograr": GOAL})[0] == 0 and _pending(root) is None       # y escribirlo, tampoco
    assert interview(root, "--force", pick={"segundo modelo": "none"})[0] == 0
    assert _pending(root) == {"modelos": ["claude + codex", "claude"]}
    assert run_cli(root, *FORCE) == 0 and _pending(root) == {"modelos": ["claude + codex", "claude"]}
    assert run_cli(root, *FORCE, "--secondary", "codex") == 0 and _pending(root) is None


def test_a_real_change_is_noted_even_if_setup_already_said_so(project, capsys):
    root = project("--route", "rebuild")                                       # de fábrica; el brief eligió «evoluciona»
    _adopt(root)
    assert run_cli(root, *FORCE) == 0
    assert _pending(root) is None and _setup(root)["route"] == "evoluciona"
    _edit_setup(root, route="rebuild")
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--route", "rebuild") == 0
    assert _pending(root) == {"camino": ["evoluciona", "rebuild"]} and "camino: evoluciona → rebuild" in capsys.readouterr().out


def test_two_forces_in_a_row_keep_the_first_change(project, interview):
    root = project()
    _adopt(root)
    assert run_cli(root, *FORCE, "--objective", "vender mas") == 0
    assert run_cli(root, *FORCE, "--route", "rebuild") == 0
    noted = {"camino": ["evoluciona", "rebuild"], "objetivo": [GOAL, "vender mas"]}
    assert _pending(root) == noted
    rc, seen, _ = interview(root, "--force")                                   # y la entrevista propone lo último que se dijo
    assert rc == 0 and seen["Elige el camino"] == "rebuild" and _pending(root) == noted
    assert any("[vender mas]" in str(v) for v in seen.values())
    assert run_cli(root, *FORCE, "--objective", GOAL, "--route", "evoluciona") == 0
    assert _pending(root) is None


def test_without_setup_nothing_is_announced_as_a_change(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare") == 0
    _state(tmp_path, phase="arquitectura", route="evoluciona")
    capsys.readouterr()
    assert run_cli(tmp_path, *FORCE) == 0
    assert _pending(tmp_path) is None and "estos cambios" not in capsys.readouterr().out
    assert _setup(tmp_path)["route"] == "evoluciona"


def test_the_level_brings_its_sample_and_the_brief_keeps_its_own(project):
    root = project()
    _adopt(root, reviewers={"mode": "single", "critic": "claude", "sample": 30})
    for level in ((), ("--level", "completo")):                                # la muestra que se ajustó en el brief no es un cambio
        assert run_cli(root, *FORCE, *level) == 0 and _pending(root) is None
    assert run_cli(root, *FORCE, "--level", "detallado") == 0
    assert _pending(root) == {"muestra de Los Fiscales": [30, 40]}


def test_the_brief_does_not_bring_an_assistant_nobody_installed(tmp_path):
    """La plantilla del brief trae a Claude como fiscal: un proyecto de Codex no se llena de archivos de Claude Code."""
    assert run_cli(tmp_path, "init", "--yes", "--primary", "codex", "--secondary", "none") == 0
    _adopt(tmp_path)
    assert run_cli(tmp_path, *FORCE) == 0
    assert not (tmp_path / ".claude").exists() and _setup(tmp_path)["models"] == {"primary": "codex", "secondary": None}
    assert _pending(tmp_path) is None
    _adopt(tmp_path, reviewers={"mode": "dual", "critic": "claude", "cross": "codex", "sample": 20})
    assert run_cli(tmp_path, *FORCE) == 0
    assert not (tmp_path / ".claude").exists() and _setup(tmp_path)["models"] == {"primary": "codex", "secondary": "claude"}
    assert run_cli(tmp_path, *FORCE, "--secondary", "claude") == 0             # pedido a propósito, sí
    assert (tmp_path / ".claude" / "skills").is_dir()


# ------------------------------------------------------------------ el modo (instalacion6, instalacion9 y docs5)
@pytest.mark.parametrize("saved, mode", [({"mode": "etapa"}, "etapa"), ({"mode": "piloto"}, "piloto"),
                                         ({"mode": None, "autopilot": True}, "piloto")])       # la última es de la 1.5.0
def test_a_damaged_state_does_not_lose_the_mode(project, capsys, saved, mode):
    root = project("--mode", "etapa", "--level", "detallado")
    _edit_setup(root, **saved)
    (root / ENCORE_DIR / "state.json").write_text('{"phase": "excav', encoding="utf-8")
    capsys.readouterr()
    assert run_cli(root, *FORCE) == 0
    assert _mode(root) == mode and _setup(root)["mode"] == mode and "Modo:" not in capsys.readouterr().out
    (root / ENCORE_DIR / "state.json").write_text("{", encoding="utf-8")
    assert run_cli(root, *FORCE, "--mode", "paso") == 0                        # y volver a preguntar lo decide la persona
    assert _mode(root) == mode and "El modo no cambió" in capsys.readouterr().out


@pytest.mark.parametrize("phase", ["init", "concluido"])
@pytest.mark.parametrize("now, want", [("piloto", "etapa"), ("piloto", "paso"), ("etapa", "paso")])
def test_only_a_person_goes_back_to_a_mode_that_stops(project, monkeypatch, capsys, phase, now, want):
    root = project("--mode", now)
    _state(root, phase=phase)
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--mode", want) == 0
    out = capsys.readouterr().out
    assert _mode(root) == now and "El modo no cambió" in out and f"encorelab mode {want} --by human" in out
    monkeypatch.setattr(machine, "person_at_terminal", lambda: True)           # con --yes, pero tecleado por ella
    assert run_cli(root, *FORCE, "--mode", want) == 0
    out = capsys.readouterr().out
    assert _mode(root) == want and "Modo:" in out and "El modo no cambió" not in out


def test_a_running_pilot_is_left_with_its_own_command(project, interview, monkeypatch, capsys):
    root = project("--mode", "piloto", "--route", "forge")
    _state(root, phase="excavacion")
    monkeypatch.setattr(machine, "person_at_terminal", lambda: True)
    assert run_cli(root, *FORCE, "--mode", "etapa") == 0 and _mode(root) == "piloto"
    capsys.readouterr()
    rc, seen, _ = interview(root, "--force")
    out = capsys.readouterr().out
    assert rc == 0 and not any("dudas" in q for q in seen) and _mode(root) == "piloto"
    assert "encorelab mode paso --by human" in out and "encorelab mode etapa --by human" in out


# ------------------------------------------------------------------ el bloqueo de Claude Code (instalacion7)
def test_force_respects_who_said_no_to_the_block(project, interview, capsys):
    root = project("--no-hook", "--route", "forge")
    sp = root / ".claude" / "settings.json"
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--level", "ligero") == 0
    out = capsys.readouterr().out
    assert not sp.exists() and "encorelab update --claude-hook" in out and "bloqueo de Claude Code activado" not in out
    rc, seen, _ = interview(root, "--force")
    assert rc == 0 and not sp.exists() and any("[s/N]" in str(v) for k, v in seen.items() if k.startswith("¿Bloquear"))
    assert interview(root, "--force", say={"Bloquear": "s"})[0] == 0 and sp.is_file()
    assert run_cli(root, *FORCE) == 0 and sp.is_file()


def test_the_block_is_offered_when_claude_code_arrives_later(tmp_path):
    assert run_cli(tmp_path, "init", "--yes", "--primary", "codex", "--secondary", "none") == 0
    assert run_cli(tmp_path, *FORCE, "--secondary", "claude") == 0
    assert (tmp_path / ".claude" / "settings.json").is_file()


# ------------------------------------------------------------------ contexto.md (instalacion10)
FIRST = ("--route", "nuevo", "--idea", "una agenda", "--objective", "bajar costos")
SECOND = ("--route", "forge", "--objective", "documentar el sistema", "--company", "Otra")


def test_the_context_follows_the_new_answers_and_keeps_what_you_added(project, capsys):
    root = project(*FIRST)
    ctx = _context(root)
    before = ctx.read_bytes().replace(b"\r\n", b"\n")
    assert "Contexto guardado en _encore_sdd/inputs/contexto.md" in capsys.readouterr().out
    ctx.write_bytes(before.replace(b"\n", b"\r\n") + "\r\nLas reglas las conoce Rosa.\r\n".encode("utf-8"))
    assert run_cli(root, *FORCE, *SECOND) == 0
    text = ctx.read_bytes().decode("utf-8")
    assert "**Camino:** forge" in text and "documentar el sistema" in text and "**Empresa:** Otra" in text
    assert "bajar costos" not in text and "**Camino:** nuevo" not in text
    assert text.endswith("\r\nLas reglas las conoce Rosa.\r\n") and "\n" not in text.replace("\r\n", "")      # sus fines de línea
    capsys.readouterr()
    assert run_cli(root, *FORCE) == 0
    assert ctx.read_bytes().decode("utf-8") == text and "Contexto guardado" not in capsys.readouterr().out


def test_a_context_you_edited_is_not_touched(project, capsys):
    root = project(*FIRST)
    ctx = _context(root)
    mine = ctx.read_text(encoding="utf-8").replace("bajar costos", "bajar costos sin tocar la caja")
    ctx.write_text(mine, encoding="utf-8")
    capsys.readouterr()
    assert run_cli(root, *FORCE, *SECOND) == 0
    out = capsys.readouterr().out
    assert ctx.read_text(encoding="utf-8") == mine
    assert "no lo cambié" in out and "vale lo último que respondiste" in out and "Contexto guardado" not in out


def test_a_context_the_claims_quote_by_line_stays(project, capsys):
    root = project(*FIRST)
    _state(root, phase="arquitectura")
    ev = Evidence(path="_encore_sdd/inputs/contexto.md", line_start=4, line_end=4, kind="user")
    ClaimStore(root / "_encore_sdd").save("encore-inventor", [
        Claim(id="C-inventor-001", unit="agenda", kind="rule", statement="Es una agenda", confidence="confirmed",
              source_agent="encore-inventor", evidence=[ev])])
    before = _context(root).read_bytes()
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--idea", "una agenda para clínicas") == 0
    assert _context(root).read_bytes() == before and "lo citan por línea" in capsys.readouterr().out


def test_the_context_message_uses_the_folder_of_the_project(project, capsys):
    root = project("--output", "_encore_mio")
    assert "_encore_mio/inputs/contexto.md" in capsys.readouterr().out and _context(root, "_encore_mio").is_file()
    assert run_cli(root, *FORCE, "--company", "Otra") == 0
    out = capsys.readouterr().out
    assert "_encore_mio/inputs/contexto.md" in out and "_encore_sdd/inputs" not in out
    assert "**Empresa:** Otra" in _context(root, "_encore_mio").read_text(encoding="utf-8")


# ------------------------------------------------------------------ Ctrl-C (instalacion12)
def test_ctrl_c_in_the_interview_writes_nothing(tmp_path, interview, capsys):
    rc, _, _ = interview(tmp_path, say={"idea": "una agenda", "Empresa": KeyboardInterrupt()})
    assert rc == 130 and "Cancelado. No se escribió nada." in capsys.readouterr().err and list(tmp_path.iterdir()) == []


def test_ctrl_c_while_installing_says_how_to_finish(tmp_path, monkeypatch, capsys):
    from encorelab.agents import installer
    real = installer.install

    def cut(*a, **kw):
        raise KeyboardInterrupt
    monkeypatch.setattr(installer, "install", cut)
    assert run_cli(tmp_path, "init", "--yes", "--primary", "claude") == 130
    err = capsys.readouterr().err
    assert "a medias" in err and "encorelab init --force" in err and "No se escribió nada" not in err
    monkeypatch.setattr(installer, "install", real)
    assert run_cli(tmp_path, *FORCE) == 0 and (tmp_path / ".claude" / "skills").is_dir()


# ------------------------------------------------------------------ encorelab upgrade
@pytest.fixture
def pypi(monkeypatch):
    """PyPI de mentira. Ninguna prueba sale a internet ni corre pipx o uv de verdad."""
    box = {"version": "99.0.0", "requires_python": ">=3.9", "after": "99.0.0", "code": 0, "name": "pipx"}
    monkeypatch.setattr(up, "_fetch", lambda url: json.dumps({"info": box}).encode("utf-8"))
    monkeypatch.setattr(up, "_run", lambda cmd: box["code"])
    monkeypatch.setattr(up, "installed_now", lambda: box["after"])
    monkeypatch.setattr(up, "_refresh_doors", lambda: [])
    monkeypatch.setattr(up, "installer", lambda: {"name": box["name"], "auto": box["name"] == "pipx", "again": ["pipx", "install", "--force", "encorelab"],
                                                  "command": [box["name"], "upgrade", "encorelab"]})
    monkeypatch.setattr(up.os, "name", "posix")
    return box


@pytest.mark.parametrize("error, text", [
    (http.client.IncompleteRead(b"12", 40), "IncompleteRead"),
    (http.client.BadStatusLine("\x1b[31mSSH-2.0-OpenSSH\r\nbasura del servidor"), "SSH-2.0-OpenSSH"),
    (http.client.BadStatusLine("\r\n \r\n"), "BadStatusLine"),
    (http.client.InvalidURL("nonnumeric port: 'puerto'"), "nonnumeric port: 'puerto'")])
def test_a_cut_answer_or_a_strange_proxy_is_explained(tmp_path, monkeypatch, capsys, error, text):
    def boom(url):
        raise error
    monkeypatch.setattr(up, "_fetch", boom)
    assert run_cli(tmp_path, "upgrade", "--check") == 1
    err = capsys.readouterr().err
    assert "no pude consultar PyPI" in err and text in err and "basura" not in err and "\x1b" not in err
    assert run_cli(tmp_path, "upgrade", "--json") == 1
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "sin-consulta" and text in data["error"]


def test_python_is_named_only_when_it_is_the_problem(pypi):
    pypi["after"] = __version__
    for code in (0, 1):                                                        # versión fijada, o pipx que falla
        pypi["code"] = code
        res = up.run(say=lambda m: None)
        assert res["status"] == "fallo" and res["notes"] and not any("pide Python" in n for n in res["notes"])
    pypi["requires_python"] = ">=99.1"
    here = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert any("pide Python >=99.1" in n and here in n for n in up.run(say=lambda m: None)["notes"])
    assert "pide Python >=99.1" in up.run(check=True)["notes"][0]              # se sabe antes de intentarlo
    pypi["name"] = "pip"
    assert "pide Python >=99.1" in up.run()["notes"][0]


@pytest.mark.parametrize("requires, old", [
    ("", False), (">=3.9", False), (">=3", False), (">= 99", True), (">=3.9,<4", False), (">=99.0,<100", True), ("<3.0", False),
    ("~=99.0", False), (">=99.*", False), ("cualquier cosa", False)])
def test_which_requirements_this_python_does_not_meet(requires, old):
    assert up.python_too_old(requires) is old


def test_an_intermediate_version_says_which_one_is_missing(pypi):
    pypi["after"] = "98.0.0"
    res = up.run(say=lambda m: None)
    assert res["status"] == "actualizado" and any("La última es la 99.0.0" in n for n in res["notes"])
    assert not any("pide Python" in n for n in res["notes"])
    pypi["requires_python"] = ">=99.1"
    assert any("La 99.0.0 pide Python >=99.1" in n for n in up.run(say=lambda m: None)["notes"])
    pypi.update(after="99.0.0", requires_python=">=3.9")
    assert up.run(say=lambda m: None)["notes"] == []


def test_the_command_updates_the_copy_that_is_running(tmp_path):
    env = tmp_path / "venvs" / "encorelab@beta"
    env.mkdir(parents=True)
    (env / "pipx_metadata.json").write_text("{}", encoding="utf-8")
    how = up.installer(env)
    assert how["command"] == ["pipx", "upgrade", "encorelab@beta"]
    assert up.shown(how["again"]) == "pipx install --force --suffix=@beta encorelab"
    plain = tmp_path / "venvs" / "encorelab"
    plain.mkdir()
    (plain / "pipx_metadata.json").write_text("{}", encoding="utf-8")
    assert up.shown(up.installer(plain)["again"]) == "pipx install --force encorelab"


def test_with_pip_the_command_names_this_python(tmp_path, monkeypatch):
    fake = tmp_path / "sitio" / "encorelab" / "upgrade.py"                     # instalado con pip: sin pyproject.toml al lado
    monkeypatch.setattr(up, "__file__", str(fake))
    how = up.installer(tmp_path)
    assert how["name"] == "pip" and how["command"] == [sys.executable, "-m", "pip", "install", "--upgrade", "encorelab"]


def test_the_command_can_be_pasted_in_each_system(monkeypatch):
    tail = ["-m", "pip", "install", "--upgrade", "encorelab"]
    monkeypatch.setattr(up.os, "name", "posix")
    for path in ("/opt/venv/bin/python", "/Users/ana/Mis proyectos/v (1)/bin/python"):
        assert shlex.split(up.shown([path, *tail])) == [path, *tail]
    assert up.shown(["/opt/venv/bin/python", *tail]) == "/opt/venv/bin/python -m pip install --upgrade encorelab"
    monkeypatch.setattr(up.os, "name", "nt")
    assert up.shown([r"C:\venv\Scripts\python.exe", *tail]) == r"C:\venv\Scripts\python.exe -m pip install --upgrade encorelab"
    assert up.shown([r"C:\Mis cosas\python.exe", *tail]) == r'& "C:\Mis cosas\python.exe" -m pip install --upgrade encorelab'
    assert up.shown(["git", "-C", r"C:\Mis cosas\repo", "pull"]) == r'git -C "C:\Mis cosas\repo" pull'


def test_powershell_is_named_when_the_command_is_only_for_it(pypi, monkeypatch):
    monkeypatch.setattr(up.os, "name", "nt")
    monkeypatch.setattr(up, "installer", lambda: {"name": "pip", "auto": False, "again": None,
                                                  "command": [r"C:\Mis cosas\python.exe", "-m", "pip", "install", "--upgrade", "encorelab"]})
    res = up.run()
    monkeypatch.setattr(up.os, "name", "posix")
    assert res["status"] == "manual" and res["command"].startswith("& ") and any("PowerShell" in n for n in res["notes"])


def test_ctrl_c_while_pipx_works_says_how_to_check(tmp_path, pypi, monkeypatch, capsys):
    def cut(cmd):
        raise KeyboardInterrupt
    monkeypatch.setattr(up, "_run", cut)
    with pytest.raises(KeyboardInterrupt):
        up.run(say=lambda m: None)
    assert "encorelab --version" in capsys.readouterr().err


# ------------------------------------------------------------------ segunda revisión
def _only(monkeypatch, *models):
    """Solo esos asistentes están instalados en el equipo."""
    monkeypatch.setattr(sw, "detect_models", lambda: {m: m in models for m in sw.MODELS})


@pytest.mark.parametrize("damaged", [False, True])
def test_a_codex_project_without_setup_stays_in_codex(tmp_path, monkeypatch, damaged):
    _only(monkeypatch, "codex")
    if damaged:
        assert run_cli(tmp_path, "init", "--yes", "--primary", "codex", "--secondary", "none") == 0
        (tmp_path / ENCORE_DIR / "setup.json").write_text('{"models": {', encoding="utf-8")
    else:
        assert run_cli(tmp_path, "init", "--bare") == 0
        assert run_cli(tmp_path, "agents", "install", "--engine", "codex") == 0
    _adopt(tmp_path)
    assert run_cli(tmp_path, *FORCE) == 0
    assert _setup(tmp_path)["models"]["primary"] == "codex"
    assert not (tmp_path / ".claude").exists() and not (tmp_path / "CLAUDE.md").exists()


@pytest.mark.parametrize("reviewers", [{"mode": "single", "critic": "claude", "cross": "codex"},
                                       {"mode": "dual", "critic": "claude", "cross": "human"},
                                       {"mode": "single", "critic": "codex", "cross": "claude"}])
def test_the_second_model_survives_a_cycle_with_one_reviewer(project, interview, reviewers):
    root = project("--secondary", "codex")
    _adopt(root, reviewers={**reviewers, "optimizer": "codex", "sample": 20})
    assert run_cli(root, *FORCE) == 0
    assert _setup(root)["models"] == {"primary": "claude", "secondary": "codex"} and _pending(root) is None
    assert interview(root, "--force")[0] == 0 and _setup(root)["models"]["secondary"] == "codex"
    assert run_cli(root, *FORCE, "--secondary", "none") == 0 and _setup(root)["models"]["secondary"] is None


def test_not_asking_for_the_block_is_not_refusing_it(tmp_path):
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "agents", "install", "--engine", "claude-code") == 0
    assert not (tmp_path / ".claude" / "settings.json").exists()
    assert run_cli(tmp_path, *FORCE, "--primary", "claude") == 0
    assert (tmp_path / ".claude" / "settings.json").is_file()


def test_a_refused_block_that_is_still_registered_is_said(project, capsys):
    root = project()
    for args in ((*FORCE, "--no-hook"), FORCE):
        capsys.readouterr()
        assert run_cli(root, *args) == 0
        out = capsys.readouterr().out
        assert "sus entradas siguen en" in " ".join(out.split()) and "sigue desactivado" not in out
    (root / ".claude" / "settings.json").unlink()
    capsys.readouterr()
    assert run_cli(root, *FORCE) == 0 and "sigue desactivado" in capsys.readouterr().out
    assert not (root / ".claude" / "settings.json").exists()


@pytest.mark.parametrize("name, change", [
    ("brief.json", {"reviewers": {"mode": "single", "critic": ["claude"]}}), ("brief.json", {"reviewers": {"mode": "single", "critic": 5}}),
    ("brief.json", {"reviewers": {"mode": "dual", "critic": {"a": 1}, "cross": ["codex"]}}), ("state.json", {"route": ["forge"]}),
    ("manifest.json", {"engines": 5}), ("manifest.json", {"engines": [["claude-code"]]}),
    ("setup.json", {"scope": 5, "level": ["completo"], "mode": ["etapa"], "route": {}, "models": {"primary": ["claude"]}})])
def test_an_unexpected_type_is_not_a_traceback(project, name, change):
    root = project()
    _adopt(root)
    p = root / ENCORE_DIR / name
    p.write_text(json.dumps({**_json(p), **change}), encoding="utf-8")
    assert run_cli(root, *FORCE, "--company", "ACME") == 0 and _setup(root)["company"]["name"] == "ACME"


def test_a_context_that_differs_is_not_called_yours(project, capsys):
    """Un `init --force` de la 1.5.0 cambiaba setup.json y no contexto.md: nadie lo editó."""
    root = project()
    _edit_setup(root, company={"name": "ACME", "industry": "", "country": ""})
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--company", "ACME2") == 0
    out = capsys.readouterr().out
    assert "no coincide con lo que respondiste antes" in out and "texto tuyo" not in out


def test_a_block_refused_with_update_is_not_brought_back(tmp_path):
    """Sin setup.json el rechazo solo consta en el manifiesto."""
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "agents", "install", "--engine", "claude-code", "--claude-hook") == 0
    sp = tmp_path / ".claude" / "settings.json"
    sp.unlink()
    assert run_cli(tmp_path, "update", "--no-claude-hook") == 0 and run_cli(tmp_path, "update") == 0
    assert run_cli(tmp_path, *FORCE) == 0 and not sp.exists()
    assert run_cli(tmp_path, "update", "--claude-hook") == 0 and run_cli(tmp_path, *FORCE) == 0 and sp.is_file()


def test_refusing_an_old_block_does_not_ask_to_repair_it(project, capsys):
    root = project()
    sp = root / ".claude" / "settings.json"
    sp.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Write|Edit", "hooks": [
        {"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/.encorelab/hooks/check_policy.py"'}]}]}}), encoding="utf-8")
    capsys.readouterr()
    assert run_cli(root, *FORCE, "--no-hook") == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "sus entradas siguen en" in out and "`check_policy.py`" in out
    assert "le falta una parte" not in out and "nada impide escribir" not in out
