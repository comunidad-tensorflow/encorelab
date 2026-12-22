"""1.6: un solo comando por etapa, la versión nueva fuera de los hechos del sistema, la segunda vuelta de una idea
y las rutas recomendadas."""
from __future__ import annotations

import json

import pytest

from encorelab import ENCORE_DIR
from encorelab.brief import TEMPLATE, target_conflict, validate_brief
from encorelab.facts.scanner import build_facts, only_code_is_in
from encorelab.memory import render_resume, resume_view
from encorelab.state.machine import PHASES, StateMachine
from tests.conftest import run_cli


def project(root, mode="etapa", phase="excavacion", completed=(), route="rebuild", cycle=1):
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=list(completed), route=route, cycle=cycle)
    sm.save()
    return sm


def resume(root):
    return render_resume(resume_view(StateMachine(root)))


def code(root, rel, text="def f():\n    return 1\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def brief(root, **fields):
    b = json.loads(json.dumps(TEMPLATE))
    b.update({"project": "demo", "objective": "Agendar horas de una peluquería sin llamadas", "wave": 3,
              "idea": "App para agendar horas en una peluquería", "success_metrics": ["cero críticos de seguridad"],
              "decision": {"choice": "create", "why": "no existe nada aún"}, "ui": False, "database": False, **fields})
    (root / ENCORE_DIR).mkdir(parents=True, exist_ok=True)
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
    return b


# ------------------------------------------------------------------ un solo comando por etapa
@pytest.mark.parametrize("phase, stage_command, own", [
    ("datos", "/encoreforge", "/encoredatos"), ("ronda", "/encoreforge", "/encoresereno"),
    ("datos-objetivo", "/encoreshift", "/encoredatos"), ("control", "/encorebuild", "/encoresereno"),
    ("excavacion", "/encoreforge", "/encoreforge"), ("entrega", "/encorebuild", "/encorebuild"),
])
def test_resume_names_the_command_of_the_stage(tmp_path, phase, stage_command, own):
    project(tmp_path, "paso", phase, ["preflight"])
    view = resume_view(StateMachine(tmp_path))
    assert view["command"] == stage_command and view["phase_command"] == own == PHASES[phase]["command"]
    text = render_resume(view)
    assert f"con {stage_command} (fase «{phase}»)" in text
    row = next(line for line in text.splitlines() if line.strip().startswith(f"▶ {phase}"))
    assert row.rstrip().endswith(stage_command)
    # en el mapa no aparece un segundo comando para la misma etapa
    table = [line for line in text.splitlines() if line[:3].strip() in ("✓", "▶", "○")]
    assert not [line for line in table if "/encoredatos" in line or "/encoresereno" in line]


def test_the_log_points_to_the_command_of_the_stage(tmp_path, monkeypatch):
    project(tmp_path, "piloto", "revision", ["reconocimiento"])
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    assert run_cli(tmp_path, "state", "advance") == 0
    log = (tmp_path / "_encore_sdd" / "memoria" / "bitacora.md").read_text(encoding="utf-8")
    assert "**Sigue:** El Sereno (`encore-sereno`) con `/encoreforge`" in log
    assert json.loads((tmp_path / ENCORE_DIR / "resume.json").read_text(encoding="utf-8"))["next_command"] == "/encoreforge"


def test_the_last_phase_still_points_to_the_loop(tmp_path):
    project(tmp_path, "paso", "concluido", ["entrega"])
    assert resume_view(StateMachine(tmp_path))["command"] == "/encoreloop"


# ------------------------------------------------------------------ la versión nueva no es el sistema
def test_facts_leave_the_new_version_out_of_the_system(legacy, capsys):
    before = build_facts(legacy)
    assert before["new_version"] is None
    code(legacy, "_encore_next/app/pedidos.py")
    code(legacy, "_encore_next/app/clientes.py")
    facts = build_facts(legacy)
    assert facts["new_version"] == {"folder": "_encore_next", "scanned": False}
    assert not [f for f in facts["files"] if f["path"].startswith("_encore_next/")]
    assert not [m for m in facts["modules"] if "_encore_next" in m["path"]]
    assert facts["totals"]["code_files"] == before["totals"]["code_files"]          # la cobertura no se diluye
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    capsys.readouterr()
    assert run_cli(legacy, "facts") == 0
    assert "_encore_next/ quedó fuera: es la versión nueva" in capsys.readouterr().out


def test_facts_follow_the_folder_the_brief_chose(legacy):
    sm = StateMachine(legacy)
    sm.state = StateMachine.fresh(project="shop")
    sm.state["next_folder"] = "apps/nueva"
    sm.save()
    code(legacy, "apps/nueva/pedidos.py")
    code(legacy, "apps/vieja/pedidos.py")
    paths = [f["path"] for f in build_facts(legacy)["files"]]
    assert "apps/vieja/pedidos.py" in paths and "apps/nueva/pedidos.py" not in paths


def test_a_product_born_from_an_idea_is_the_system(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare", "--project", "idea") == 0
    code(tmp_path, "_encore_next/agenda.py")
    code(tmp_path, "_encore_next/tests/test_agenda.py", "def test_x():\n    assert True\n")
    (tmp_path / "notas.md").write_text("# notas\n", encoding="utf-8")                # un documento no es un sistema aparte
    facts = build_facts(tmp_path)
    assert facts["new_version"] == {"folder": "_encore_next", "scanned": True}
    assert "_encore_next/agenda.py" in [f["path"] for f in facts["files"]] and facts["totals"]["code_files"] == 1
    assert only_code_is_in(tmp_path, "_encore_next") and not only_code_is_in(tmp_path, "otra")
    capsys.readouterr()
    assert run_cli(tmp_path, "facts") == 0
    assert "_encore_next/ es el sistema: no hay código fuera de esa carpeta" in capsys.readouterr().out
    code(tmp_path, "legado/app.py")                                                 # aparece un sistema aparte
    assert not only_code_is_in(tmp_path, "_encore_next")
    assert build_facts(tmp_path)["new_version"]["scanned"] is False


# ------------------------------------------------------------------ la segunda vuelta de una idea
def test_the_first_lap_has_no_extra_gate(tmp_path):
    sm = project(tmp_path, "piloto", "ideacion", ["preflight"], route="nuevo")
    assert sm.idea_lap() == 0 and not [r for r in sm._phase_checks(PHASES["ideacion"]) if "vuelta" in r]
    assert "Vuelta" not in resume(tmp_path)


def test_the_second_lap_works_on_what_is_built_and_says_what_changes(tmp_path, capsys):
    sm = project(tmp_path, "piloto", "ideacion", ["preflight"], route="nuevo", cycle=2)
    assert sm.idea_lap() == 2 and sm.lap_file() == "ideacion/vuelta-02.md"
    assert "Vuelta 2 de la idea: se trabaja sobre lo ya construido en _encore_next/, no desde cero y sin Forja antes" in resume(tmp_path)
    assert "_encore_sdd/ideacion/vuelta-02.md" in resume(tmp_path)
    # la fase no cierra con lo que dejó la primera vuelta: tiene que decir qué cambia
    out = tmp_path / "_encore_sdd"
    (out / "units" / "agenda").mkdir(parents=True)
    (out / "esencia.md").write_text("# esencia de la primera vuelta\n", encoding="utf-8")
    h = {"agent": "encore-inventor", "phase": "ideacion", "status": "completed", "artifacts": ["_encore_sdd/esencia.md"],
         "summary": "Segunda vuelta de la idea: recordatorios por WhatsApp.", "verification": {"result": "passed"},
         "next": {"agent": "encore-architect"}}
    (out / "h.json").write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
    assert run_cli(tmp_path, "verify") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "state", "advance", "--handoff", str(out / "h.json")) == 1
    said = capsys.readouterr().out
    assert "vuelta 2 de la idea: falta _encore_sdd/ideacion/vuelta-02.md" in said and "qué cambia" in said
    (out / "ideacion").mkdir()
    (out / "ideacion" / "vuelta-02.md").write_text("# Vuelta 2\n\n## Qué cambia\n- recordatorios\n", encoding="utf-8")
    assert run_cli(tmp_path, "state", "advance", "--handoff", str(out / "h.json")) == 0
    assert StateMachine(tmp_path).phase == "arquitectura"


def test_other_routes_have_no_lap(tmp_path):
    for route in ("forge", "rebuild", "shift", "evoluciona", "mejora"):
        assert project(tmp_path, "piloto", "arquitectura", route=route, cycle=3).idea_lap() == 0


def test_the_encore_of_an_idea_is_told_before_the_brief(tmp_path):
    project(tmp_path, "paso", "preflight", route="nuevo", cycle=2)
    text = resume(tmp_path)
    assert "Este proyecto nació de una idea y ya tiene un producto en _encore_next/" in text
    assert "`route: nuevo`" in text and "`route: forge`" in text and "piden otra carpeta en `target_path`" in text


def test_a_route_that_starts_from_a_system_cannot_build_over_the_product(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare", "--project", "idea") == 0
    code(tmp_path, "_encore_next/agenda.py")
    for route in ("evoluciona", "rebuild", "shift", "mejora"):
        b = brief(tmp_path, route=route, scope=["agenda"], decision={"choice": "reengineer", "why": "mejorar lo construido"})
        assert validate_brief(b) == []                                              # el brief en sí está bien escrito
        clash = target_conflict(tmp_path, b)
        assert clash and f"ruta {route}" in clash and "_encore_next/" in clash and "`route: nuevo`" in clash
    capsys.readouterr()
    assert run_cli(tmp_path, "brief", "validate") == 1 and "otra vuelta de la idea" in capsys.readouterr().out
    # la compuerta de preflight dice lo mismo
    sm = StateMachine(tmp_path)
    sm.state["phase"] = "preflight"
    assert [r for r in sm._phase_checks(PHASES["preflight"]) if "el único código de este proyecto está en _encore_next/" in r]
    # otra vuelta de la idea, documentar lo construido o rehacerlo en otra carpeta sí valen
    assert target_conflict(tmp_path, brief(tmp_path, route="nuevo")) is None
    assert target_conflict(tmp_path, brief(tmp_path, route="forge", decision={"choice": "keep", "why": "solo documentar"})) is None
    assert target_conflict(tmp_path, brief(tmp_path, route="rebuild", target_path="v2")) is None
    assert run_cli(tmp_path, "brief", "validate") == 0


def test_a_legacy_system_keeps_building_in_its_own_folder(legacy):
    code(legacy, "_encore_next/app/pedidos.py")
    b = brief(legacy, route="rebuild", decision={"choice": "rebuild", "why": "la tecnología actual ya no tiene soporte"})
    assert target_conflict(legacy, b) is None
