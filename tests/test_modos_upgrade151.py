"""1.5.1: tres formas de trabajar, dudas respondidas en el archivo, `encorelab upgrade` e `init --force`."""
import json
import re
import sys
import urllib.error
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, decisions as dc, upgrade as up
from encorelab.agents.installer import policy_block
from encorelab.agents.registry import Registry
from encorelab.cli import AGENTS_ROOT
from encorelab.hooks import check_policy as cp
from encorelab.memory import render_resume, resume_view
from encorelab.render.markdown import render_questions
from encorelab.state import machine
from encorelab.state.machine import GateError, StateMachine
from tests.conftest import fingir_sistema, run_cli

ASK = {"tool_name": "AskUserQuestion", "tool_input": {}}
REPORT = Path("_encore_sdd") / "memoria" / "decisiones-piloto.md"


def _json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _setup(root):
    return _json(root / ENCORE_DIR / "setup.json")


@pytest.fixture(autouse=True)
def home(tmp_path_factory, monkeypatch):
    h = tmp_path_factory.mktemp("casa")
    monkeypatch.setenv("ENCORELAB_HOME", str(h))
    return h


@pytest.fixture
def person(monkeypatch):
    """Una persona tecleando en su terminal."""
    monkeypatch.setattr(machine, "person_at_terminal", lambda: True)


def _project(root, mode="paso", phase="preflight", completed=("init",)):
    sm = StateMachine(root)
    sm.state = StateMachine.fresh(project="demo")
    sm.state.update(phase=phase, completed=list(completed))
    sm.set_mode(mode)
    sm.save()
    return sm


def _add(root, question="¿Qué motor conviene?", chosen="PostgreSQL", **kw):
    return dc.add(root, question, chosen, "es la que mejor sirve al objetivo del ciclo", **kw)


def _answer(root, did, text):
    """La persona escribe en «Tu respuesta» de esa decisión y guarda."""
    p = root / REPORT
    head, _, tail = p.read_text(encoding="utf-8").partition(f"### {did} ")
    assert tail, did
    tail = re.sub(r"(- \*\*Tu respuesta:\*\*)[^\n]*", lambda m: f"{m.group(1)} {text}", tail, count=1)
    p.write_text(f"{head}### {did} {tail}", encoding="utf-8")


def _resume(root):
    return render_resume(resume_view(StateMachine(root)))


# ------------------------------------------------------------------ una sola definición del modo
@pytest.mark.parametrize("state, mode", [
    ({}, "paso"), (None, "paso"), ({"answer_mode": "chat"}, "paso"), ({"answer_mode": "file"}, "etapa"),
    ({"autopilot": True}, "piloto"), ({"autopilot": True, "answer_mode": "file"}, "piloto"), ({"autopilot": "sí"}, "paso")])
def test_work_mode(state, mode):
    assert cp.work_mode(state) == mode and cp.decides_alone(state) is (mode != "paso")


def test_every_phase_belongs_to_one_stage():
    phases = [p for _, ps in cp.STAGES.values() for p in ps]
    assert len(phases) == len(set(phases)) and set(phases) == set(machine.ORDER) - {"concluido"}
    assert cp.stage_of("concluido") is None and cp.stage_of("datos") == "Forja"


def test_mode_command_sets_the_three_modes_and_remembers_it_was_chosen(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--yes", "--primary", "claude") == 0
    assert _setup(tmp_path)["mode_chosen"] is False and _setup(tmp_path)["mode"] == "paso"
    capsys.readouterr()
    assert run_cli(tmp_path, "mode", "etapa", "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"autopilot": False, "mode": "etapa"}
    assert (_setup(tmp_path)["mode"], _setup(tmp_path)["mode_chosen"]) == ("etapa", True)
    assert StateMachine(tmp_path).state["answer_mode"] == "file"
    assert run_cli(tmp_path, "mode", "piloto") == 0
    assert StateMachine(tmp_path).status()["mode"] == "piloto"
    assert run_cli(tmp_path, "mode", "etapa") == 2                             # del piloto se sale solo si lo pide la persona
    assert run_cli(tmp_path, "mode", "etapa", "--by", "human") == 0


def test_an_agent_cannot_go_back_to_a_mode_that_asks(tmp_path, monkeypatch, capsys):
    _project(tmp_path, "etapa", "excavacion")
    assert run_cli(tmp_path, "mode", "paso") == 2 and "--by human" in capsys.readouterr().err
    assert run_cli(tmp_path, "state", "set", "answer_mode=chat") == 2          # tampoco por la otra puerta
    assert StateMachine(tmp_path).status()["mode"] == "etapa"
    monkeypatch.setattr(machine, "person_at_terminal", lambda: True)
    assert run_cli(tmp_path, "mode", "paso") == 0
    assert StateMachine(tmp_path).status()["mode"] == "paso"


def test_choosing_paso_explicitly_also_counts_as_chosen(tmp_path):
    run_cli(tmp_path, "init", "--yes", "--primary", "claude")
    assert "Falta saber cómo prefiere trabajar" in _resume(tmp_path)
    assert run_cli(tmp_path, "mode", "paso") == 0
    assert "Falta saber cómo prefiere trabajar" not in _resume(tmp_path)


def test_older_projects_are_not_asked_again(tmp_path):
    run_cli(tmp_path, "init", "--yes", "--primary", "claude")
    p = tmp_path / ENCORE_DIR / "setup.json"
    data = _json(p)
    del data["mode_chosen"], data["mode"]
    p.write_text(json.dumps(data), encoding="utf-8")
    assert "Falta saber cómo prefiere trabajar" not in _resume(tmp_path)


# ------------------------------------------------------------------ preguntar o no, y cuándo detenerse
def test_hook_blocks_questions_in_stage_mode_but_not_step_by_step(tmp_path):
    _project(tmp_path, "paso", "excavacion")
    assert cp.decide(ASK, tmp_path) is None
    _project(tmp_path, "etapa", "excavacion")
    assert "etapa autónoma" in cp.decide(ASK, tmp_path)
    _project(tmp_path, "etapa", "concluido")
    assert cp.decide(ASK, tmp_path) is None


@pytest.mark.parametrize("phase, last, stops", [
    ("excavacion", "reconocimiento", False),           # a mitad de la Forja: sigue
    ("ronda", "revision", False),
    ("arquitectura", "ronda", True),                   # la Forja cerró: se detiene
    ("reconocimiento", "preflight", True),
    ("entrega", "control", False), ("concluido", "entrega", True)])
def test_the_turn_ends_when_the_stage_closes(tmp_path, phase, last, stops):
    _project(tmp_path, "etapa", phase, ("init", "preflight", last))
    reason = cp.stop_reason({}, tmp_path)
    assert (reason is None) is stops
    if reason:
        assert "Etapa autónoma" in reason and phase in reason
        assert cp.stop_reason({"stop_hook_active": True}, tmp_path) is None     # una sola vez
    _project(tmp_path, "paso", phase, ("init", "preflight", last))
    assert cp.stop_reason({}, tmp_path) is None


def test_resume_prints_the_rule_of_each_mode(tmp_path):
    for mode, rule in (("paso", "PASO A PASO: corre la etapa Forja completa"), ("etapa", "ETAPA AUTÓNOMA: corre la etapa Forja completa"),
                       ("piloto", "PILOTO AUTOMÁTICO")):
        _project(tmp_path, mode, "excavacion")
        out = _resume(tmp_path)
        assert rule in out and [r for r in ("PASO A PASO:", "ETAPA AUTÓNOMA:", "PILOTO AUTOMÁTICO") if r in out] == \
            [rule[:rule.index(":") + 1] if ":" in rule else rule]


def test_stage_mode_signs_and_forces_like_the_pilot_unless_a_person_types(tmp_path, monkeypatch, capsys):
    sm = _project(tmp_path, "etapa", "excavacion")
    with pytest.raises(GateError) as e:
        sm.advance(force=True)
    assert "etapa autónoma" in str(e.value)
    _add(tmp_path)
    assert run_cli(tmp_path, "decide", "review", "D-001", "--ok") == 2 and "en etapa autónoma" in capsys.readouterr().err
    monkeypatch.setattr(machine, "person_at_terminal", lambda: True)
    assert run_cli(tmp_path, "decide", "review", "D-001", "--ok") == 0          # entre etapas responde ella, sin --by


# ------------------------------------------------------------------ responder en el archivo
def test_answers_in_the_file_survive_and_are_applied_at_once(tmp_path, capsys):
    _project(tmp_path, "etapa", "arquitectura", ("init", "preflight", "ronda"))
    for q, c in (("¿Qué motor conviene?", "PostgreSQL"), ("¿Qué marca usamos?", "la actual"), ("¿Cómo se despliega?", "en contenedores")):
        _add(tmp_path, q, c)
    _answer(tmp_path, "D-001", "ok")
    _answer(tmp_path, "D-002", "la marca nueva\n  con el logo azul")
    _add(tmp_path, "¿Cuántos ambientes?", "dos")                                # el kernel vuelve a escribir el archivo
    assert dc.file_answers(tmp_path) == {"D-001": "ok", "D-002": "la marca nueva con el logo azul"}
    assert "respondió en el archivo 2 decisión(es) (D-001, D-002)" in _resume(tmp_path)
    assert run_cli(tmp_path, "decide", "review", "--from-file") == 2            # un agente dice quién respondió
    capsys.readouterr()
    assert run_cli(tmp_path, "decide", "review", "--from-file", "--by", "human") == 0
    out = capsys.readouterr().out
    assert "D-001 confirmada" in out and "D-002 cambiada: la marca nueva con el logo azul · se aplica en este ciclo" in out
    items = {d["id"]: d for d in dc.load(tmp_path)}
    assert [items[f"D-00{n}"]["status"] for n in (1, 2, 3, 4)] == ["confirmada", "cambiada", "pendiente", "pendiente"]
    assert dc.file_answers(tmp_path) == {} and "Aplica en este ciclo lo que la persona cambió: D-002" in _resume(tmp_path)
    assert run_cli(tmp_path, "decide", "review", "--from-file", "--by", "human") == 0
    assert "No hay respuestas nuevas" in capsys.readouterr().out


@pytest.mark.parametrize("question, chosen, answer, kind", [
    ("¿Qué motor conviene?", "PostgreSQL", "ok", "ok"), ("¿Qué motor conviene?", "PostgreSQL", "Sí.", "ok"),
    ("¿Qué motor conviene?", "PostgreSQL", "sí, de acuerdo", "ok"), ("¿Qué motor conviene?", "PostgreSQL", "postgresql", "ok"),
    ("¿Qué motor conviene?", "PostgreSQL", "MySQL", "change"), ("¿Qué motor conviene?", "PostgreSQL", "no", "unclear"),
    ("¿Qué motor conviene?", "PostgreSQL", "no, MySQL", "change"), ("¿Qué motor conviene?", "PostgreSQL", "ok, pero con réplicas", "change"),
    ("¿Hay base de datos?", "no", "sí", "change"), ("¿Hay base de datos?", "no", "no", "ok"),
    ("¿Hay base de datos?", "sí, una relacional", "no", "change"), ("¿Hay base de datos?", "sí, una relacional", "si", "ok"),
    ("¿Hay base de datos?", "asumir que no existe", "sí", "unclear"), ("¿Hay base de datos?", "asumir que no existe", "ok", "ok"),
    ("¿Qué motor conviene?", "PostgreSQL", "mal", "unclear"), ("¿Qué motor conviene?", "PostgreSQL", "?", "unclear")])
def test_what_an_answer_means(question, chosen, answer, kind):
    assert dc._kind(answer, {"question": question, "chosen": chosen}) == kind


def test_an_unclear_answer_is_not_applied_and_stays_in_the_file(tmp_path, person, capsys):
    _project(tmp_path, "etapa", "arquitectura")
    _add(tmp_path)
    _answer(tmp_path, "D-001", "no")
    assert run_cli(tmp_path, "decide", "review", "--from-file") == 0
    assert "D-001 sin aplicar" in capsys.readouterr().out
    assert dc.load(tmp_path)[0]["status"] == "pendiente" and dc.file_answers(tmp_path) == {"D-001": "no"}


def test_when_a_changed_decision_applies(tmp_path):
    for mode, phase, now in (("paso", "arquitectura", True), ("etapa", "arquitectura", True), ("piloto", "arquitectura", False),
                             ("etapa", "concluido", False)):
        root = tmp_path / f"{mode}-{phase}"
        root.mkdir()
        _project(root, mode, phase)
        _add(root)
        dc.review(root, "D-001", "change", "MySQL")
        s = dc.summary(root)
        assert s["to_apply"] == ["D-001"] and (s["to_apply_now"] == ["D-001"]) is now, (mode, phase)


def test_agents_cannot_write_the_answers_file(tmp_path):
    _project(tmp_path, "etapa", "arquitectura")
    _add(tmp_path)
    for name in (REPORT.as_posix(), str(tmp_path / REPORT), "_encore_sdd/units/../memoria/decisiones-piloto.md"):
        reason = cp.decide({"tool_name": "Edit", "tool_input": {"file_path": name}}, tmp_path)
        assert reason and "las respuestas las escribe la persona" in reason
    assert cp.decide({"tool_name": "Write", "tool_input": {"file_path": "_encore_sdd/memoria/notas.md"}}, tmp_path) is None


def test_answers_of_a_closed_cycle_are_kept_apart(tmp_path):
    _project(tmp_path, "etapa", "arquitectura")
    _add(tmp_path)
    _answer(tmp_path, "D-001", "MySQL")
    p = tmp_path / REPORT
    p.write_text(p.read_text(encoding="utf-8").replace("### D-001 ", "### D-077 "), encoding="utf-8")
    _add(tmp_path, "¿Cuántos ambientes?", "dos")
    text = p.read_text(encoding="utf-8")
    assert "## Respuestas sin aplicar" in text and dc.file_answers(tmp_path)["D-077"] == "MySQL"


def test_questions_file_keeps_what_the_person_wrote(tmp_path):
    from encorelab.claims.model import Claim
    gap = Claim(id="C-sapo-001", unit="ventas", kind="gap", statement="No se sabe el tope", confidence="gap", source_agent="encore-scout",
                question="¿Cuál es el tope?")
    p = render_questions(tmp_path, [gap])
    p.write_text(p.read_text(encoding="utf-8").replace("- **Respuesta:** ", "- **Respuesta:** 30 días\n  desde la compra"), encoding="utf-8")
    for _ in range(2):
        assert "- **Respuesta:** 30 días\n  desde la compra" in render_questions(tmp_path, [gap]).read_text(encoding="utf-8")


# ------------------------------------------------------------------ la entrevista
class _Tty:
    def __init__(self, base):
        self._b = base

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._b, name)


def _wizard(root, monkeypatch, answers, *args):
    """Corre el asistente como una persona: ``answers`` responde por el texto de la pregunta; lo demás, Enter."""
    asked = []

    def fake(prompt=""):
        asked.append(prompt)
        return next((v for k, v in answers.items() if k in prompt), "")
    for name in machine.ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("builtins.input", fake)
    monkeypatch.setattr(sys, "stdin", _Tty(sys.stdin))
    return run_cli(root, "init", *args), asked


@pytest.mark.parametrize("choice, mode", [("1", "paso"), ("2", "etapa"), ("3", "piloto")])
def test_the_interview_asks_how_to_work(tmp_path, monkeypatch, capsys, choice, mode):
    from encorelab import setup_wizard as sw
    real = sw.UI.choose
    monkeypatch.setattr(sw.UI, "choose", lambda self, q, opts, default=1:
                        opts[int(choice) - 1][0] if "dudas" in q else real(self, q, opts, default))
    rc, _ = _wizard(tmp_path, monkeypatch, {"idea": "una agenda", "Nombre": "demo"})
    assert rc == 0
    assert StateMachine(tmp_path).status()["mode"] == mode
    assert (_setup(tmp_path)["mode"], _setup(tmp_path)["mode_chosen"]) == (mode, True)
    assert "Falta saber cómo prefiere trabajar" not in _resume(tmp_path)


def test_init_takes_the_mode_as_an_option(tmp_path):
    for flag, mode in ((["--mode", "etapa"], "etapa"), (["--autopilot"], "piloto"), (["--mode", "piloto"], "piloto")):
        root = tmp_path / "-".join(flag).strip("-")
        root.mkdir()
        assert run_cli(root, "init", "--yes", "--primary", "claude", *flag) == 0
        assert StateMachine(root).status()["mode"] == mode and _setup(root)["mode_chosen"] is True


# ------------------------------------------------------------------ init --force
def _phase(root, phase, completed=("init", "preflight")):
    sm = StateMachine(root)
    sm.state.update(phase=phase, completed=list(completed))
    sm.save()


def test_force_applies_the_new_level(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--yes", "--primary", "claude", "--level", "ligero") == 0
    assert StateMachine(tmp_path).state["doc_level"] == "esencial"
    _phase(tmp_path, "excavacion")
    capsys.readouterr()
    assert run_cli(tmp_path, "init", "--force", "--yes", "--level", "detallado") == 0
    st = StateMachine(tmp_path).state
    assert st["doc_level"] == "detallado" and _setup(tmp_path)["doc_level"] == "detallado" and st["phase"] == "excavacion"
    assert "Nivel: ligero → detallado" in capsys.readouterr().out
    assert run_cli(tmp_path, "init", "--force", "--yes") == 0                  # sin pedir otro, se queda como estaba
    assert StateMachine(tmp_path).state["doc_level"] == "detallado"


def test_force_changes_the_mode_except_leaving_the_pilot(tmp_path, capsys):
    run_cli(tmp_path, "init", "--yes", "--primary", "claude")
    _phase(tmp_path, "excavacion")
    assert run_cli(tmp_path, "init", "--force", "--yes", "--mode", "etapa") == 0
    assert StateMachine(tmp_path).status()["mode"] == "etapa"
    capsys.readouterr()
    assert run_cli(tmp_path, "init", "--force", "--yes", "--mode", "paso") == 0
    assert StateMachine(tmp_path).status()["mode"] == "etapa" and "El modo no cambió" in capsys.readouterr().out
    assert run_cli(tmp_path, "init", "--force", "--yes", "--mode", "piloto") == 0
    assert run_cli(tmp_path, "init", "--force", "--yes", "--mode", "etapa") == 0
    assert StateMachine(tmp_path).status()["mode"] == "piloto"


def test_force_offers_what_was_already_answered(tmp_path, monkeypatch):
    from encorelab import setup_wizard as sw
    run_cli(tmp_path, "init", "--yes", "--primary", "codex", "--secondary", "claude", "--level", "detallado", "--mode", "etapa",
            "--route", "forge")
    defaults = {}
    real = sw.UI.choose
    monkeypatch.setattr(sw.UI, "choose", lambda self, q, opts, default=1:
                        defaults.__setitem__(q, opts[default - 1][0]) or real(self, q, opts, default))
    rc, _ = _wizard(tmp_path, monkeypatch, {}, "--force")
    assert rc == 0 and list(defaults.values()) == ["forge", "codex", "claude", "detallado", "etapa"]


def test_force_says_what_a_closed_brief_leaves_for_the_next_cycle(tmp_path, capsys):
    run_cli(tmp_path, "init", "--yes", "--primary", "claude", "--route", "rebuild", "--objective", "bajar costos")
    assert run_cli(tmp_path, "init", "--force", "--yes", "--objective", "vender más") == 0      # antes del brief entra sin aviso
    assert "pending_changes" not in _setup(tmp_path)
    _phase(tmp_path, "arquitectura")
    capsys.readouterr()
    assert run_cli(tmp_path, "init", "--force", "--yes", "--objective", "atender mejor", "--route", "evoluciona") == 0
    out = capsys.readouterr().out
    assert "ya está cerrado" in out and "/encoreloop evolve" in out
    assert _setup(tmp_path)["pending_changes"] == {"route": ["rebuild", "evoluciona"], "objective": ["vender más", "atender mejor"]}
    assert run_cli(tmp_path, "init", "--force", "--yes", "--route", "rebuild") == 0             # volvió a como estaba: ya no cuenta
    assert _setup(tmp_path)["pending_changes"] == {"objective": ["vender más", "atender mejor"]}
    assert "objetivo: vender más" not in _resume(tmp_path)                     # a mitad del ciclo no distrae al agente
    _phase(tmp_path, "preflight", ("init",))
    assert "objetivo: vender más → atender mejor" in _resume(tmp_path)


# ------------------------------------------------------------------ encorelab upgrade
@pytest.fixture
def pypi(monkeypatch):
    """PyPI de mentira. Ninguna prueba sale a internet ni corre pipx o uv de verdad."""
    box = {"version": "99.0.0", "requires_python": ">=3.9", "calls": [], "after": "99.0.0", "code": 0, "name": "pipx"}
    monkeypatch.setattr(up, "_fetch", lambda url: json.dumps({"info": box}).encode() if url == up.INDEX_URL else pytest.fail(url))
    monkeypatch.setattr(up, "_run", lambda cmd: box["calls"].append(cmd) or box["code"])
    monkeypatch.setattr(up, "installed_now", lambda: box["after"])
    monkeypatch.setattr(up, "_refresh_doors", lambda: [])
    monkeypatch.setattr(up, "installer", lambda: {"name": box["name"], "auto": box["name"] in ("pipx", "uv"),
                                                  "command": [box["name"], "upgrade", "encorelab"], "again": ["pipx", "install", "--force", "encorelab"]})
    fingir_sistema(monkeypatch, "posix")
    return box


def test_upgrade_check_never_installs(tmp_path, pypi, capsys):
    assert run_cli(tmp_path, "upgrade", "--check") == 0
    out = capsys.readouterr().out
    assert "99.0.0" in out and __version__ in out and pypi["calls"] == []
    pypi["version"] = __version__
    assert run_cli(tmp_path, "upgrade") == 0
    assert "Tienes la última versión" in capsys.readouterr().out and pypi["calls"] == []
    pypi["version"] = "0.9.0"                                                  # kernel más nuevo que lo publicado: no se baja
    assert run_cli(tmp_path, "upgrade") == 0 and pypi["calls"] == []


def test_upgrade_installs_and_checks_the_result(tmp_path, pypi, capsys):
    assert run_cli(tmp_path, "upgrade") == 0
    out = capsys.readouterr().out
    assert pypi["calls"] == [["pipx", "upgrade", "encorelab"]] and f"{__version__} → 99.0.0" in out and "encorelab update" in out
    pypi["after"] = __version__                                                # terminó bien y no cambió nada: no se da por hecho
    assert run_cli(tmp_path, "upgrade") == 1
    assert "pipx install --force encorelab" in capsys.readouterr().err
    pypi["code"] = 1
    assert run_cli(tmp_path, "upgrade", "--json") == 1
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == "fallo" and data["installed_after"] == __version__


def test_upgrade_shows_the_command_when_it_cannot_replace_itself(tmp_path, pypi, monkeypatch, capsys):
    pypi["name"] = "pip"
    assert run_cli(tmp_path, "upgrade") == 0
    assert "pip upgrade encorelab" in capsys.readouterr().out and pypi["calls"] == []
    pypi["name"] = "pipx"
    fingir_sistema(monkeypatch, "nt")
    res = up.run()
    fingir_sistema(monkeypatch, "posix")
    assert res["status"] == "manual" and pypi["calls"] == []


def test_upgrade_without_network_explains_it(tmp_path, monkeypatch, capsys):
    def boom(url):
        raise urllib.error.URLError("sin red")
    monkeypatch.setattr(up, "_fetch", boom)
    assert run_cli(tmp_path, "upgrade") == 1
    assert "no pude consultar PyPI (sin red)" in capsys.readouterr().err
    for body in (b"<html>", b"[]", b'{"info": {"version": "raro"}}', b'{"info": {}}'):
        monkeypatch.setattr(up, "_fetch", lambda url, body=body: body)
        assert run_cli(tmp_path, "upgrade", "--check") == 1


def test_upgrade_recognizes_who_installed_it(tmp_path):
    env = tmp_path / "venvs" / "encorelab"
    env.mkdir(parents=True)
    assert up.installer(env)["name"] in ("codigo", "pip") and up.installer(env)["auto"] is False
    (env / "uv-receipt.toml").write_text("", encoding="utf-8")
    assert up.installer(env)["command"] == ["uv", "tool", "upgrade", "encorelab"]
    (env / "pipx_metadata.json").write_text("{}", encoding="utf-8")
    assert up.installer(env)["command"] == ["pipx", "upgrade", "encorelab"]


def test_upgrade_sends_nothing_about_the_project(monkeypatch):
    seen = {}

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"{}"
    monkeypatch.setattr(up.urllib.request, "urlopen", lambda req, **kw: seen.update(req=req, **kw) or R())
    up._fetch(up.INDEX_URL)
    assert seen["req"].full_url == "https://pypi.org/pypi/encorelab/json" and seen["timeout"] and seen["req"].data is None
    assert set(seen["req"].headers) == {"User-agent", "Accept"} and seen["req"].headers["User-agent"] == "encorelab"
    assert seen["context"].verify_mode.name == "CERT_REQUIRED" and seen["context"].check_hostname


# ------------------------------------------------------------------ los textos de los agentes
# Un párrafo o un punto de una lista, también dentro de una cita: ahí es donde se lee la condición.
PASSAGE = re.compile(r"\n\s*(?:>\s*)?\n|\n(?=\s*(?:>\s*)?(?:[-*]|\d+[a-z]?\.)\s)")
AUTOPILOT_IS = re.compile(r"`?autopilot`?\s*(?::|=|es|en)?\s*`?(?:true|false)`?")
KNOWS_STAGE = re.compile(r"answer_mode|etapa autónoma|encorelab mode", re.IGNORECASE)
PILOT_ONLY = {"encorelab", "encoreidea"}      # pasan el mando a `encoreauto`, que sí es solo del piloto automático


def test_every_agent_that_decides_alone_knows_the_stage_mode():
    """En etapa autónoma `autopilot` es `false`: una condición que solo mira ese campo deja la regla de paso a paso."""
    behind, seen = [], 0
    for p in sorted(Path(AGENTS_ROOT).rglob("*.md")):
        for passage in PASSAGE.split(p.read_text(encoding="utf-8")):
            text = " ".join(line.strip().lstrip("> ") for line in passage.splitlines())
            if not AUTOPILOT_IS.search(text):
                continue
            seen += 1
            if not KNOWS_STAGE.search(text) and not (p.parent.name in PILOT_ONLY and "encoreauto/SKILL.md" in text):
                behind.append(f"{p.relative_to(AGENTS_ROOT).as_posix()}: {text[:90]}")
    assert behind == [] and seen > 90        # si `seen` cae, la expresión dejó de encontrar las condiciones


def test_the_project_rules_explain_the_three_modes():
    block = policy_block("_encore_sdd", "_encore_next", True)
    for text in ("**Paso a paso** (`paso`)", "**Etapa autónoma** (`etapa`)", "**Piloto automático** (`piloto`)", "--from-file"):
        assert text in block


# ------------------------------------------------------------------ la documentación pública
def _docs():
    repo = Path(__file__).resolve().parent.parent
    return repo, (repo / "docs" / "AGENTES.md").read_text(encoding="utf-8")


def _slug(heading):
    """El ancla que GitHub le pone a un título."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def test_the_agent_guide_lists_every_agent_once_and_none_else():
    _, text = _docs()
    names = set(Registry(AGENTS_ROOT).agents)
    cards = re.findall(r"^#### ([\w-]+)", text, re.M)
    index = re.findall(r"^\| \[`([\w-]+)`\]\([^)]+\) \| (flujo|apoyo|a pedido) \|", text, re.M)
    assert sorted(cards) == sorted(names) and len(cards) == len(set(cards))
    assert sorted(n for n, _ in index) == sorted(names)
    uses = [u for _, u in index]
    for label, use in (("En el flujo estándar", "flujo"), ("De apoyo", "apoyo"), ("A pedido", "a pedido")):
        assert f"| [{label}](#{_slug(label)}) | {uses.count(use)} |" in text
    assert f"\n# Los {len(names)} agentes de EncoreLab\n" in text[:1500]                 # después de los botones de idioma


def test_every_agent_that_runs_a_phase_is_in_the_standard_flow():
    _, text = _docs()
    flow = set(re.findall(r"^\| \[`([\w-]+)`\]\([^)]+\) \| flujo \|", text, re.M))
    for name, phase in machine.PHASES.items():
        needed = {a for a in [phase["agent"], phase["command"].lstrip("/"), *phase.get("also", [])] if a}
        assert needed <= flow, name


def test_links_between_the_guides_work():
    repo, _ = _docs()
    for name in ("AGENTES.md", "EN-4-PASOS.md", "MANUAL.md", "INSTALACION.md"):
        here = repo / "docs" / name
        for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", here.read_text(encoding="utf-8")):
            path, _, anchor = target.partition("#")
            doc = here if not path else (here.parent / path)
            assert doc.exists(), f"{name} → {target}"
            if anchor:
                body = re.sub(r"^```.*?^```", "", doc.read_text(encoding="utf-8"), flags=re.M | re.S)
                assert anchor in {_slug(h) for h in re.findall(r"^#{1,6} (.+)$", body, re.M)}, f"{name} → {target}"


def test_the_public_manual_only_names_commands_that_exist():
    repo, _ = _docs()
    text = (repo / "docs" / "EN-4-PASOS.md").read_text(encoding="utf-8")
    from encorelab.cli import build_parser
    sub = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    for cmd in set(re.findall(r"`encorelab ([a-z]+)", text)):
        assert cmd in sub.choices, cmd
    skills = set(Registry(AGENTS_ROOT).agents)
    for cmd in set(re.findall(r"`[/$](encore[\w-]*)", text)):
        assert cmd in skills, cmd
