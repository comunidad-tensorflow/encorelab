"""1.6: un solo comando por etapa, la versión nueva fuera de los hechos del sistema, la segunda vuelta de una idea
y las rutas recomendadas."""
from __future__ import annotations

import json
import sys

import pytest

from encorelab import ENCORE_DIR, routes
from encorelab import setup_wizard as sw
from encorelab.brief import TEMPLATE, target_conflict, validate_brief
from encorelab.facts.scanner import build_facts, only_code_is_in
from encorelab.memory import render_resume, resume_view
from encorelab.state import machine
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


# ---------------------------------------------------------------- C3: `encorelab rutas`
def test_rutas_shows_the_six_scenarios_from_any_folder(tmp_path, capsys):
    assert run_cli(tmp_path, "rutas") == 0
    out = capsys.readouterr().out
    for route in routes.ORDER:
        assert f"  {route:<12}{routes.SCENARIOS[route]['title']}" in out
    assert "Preflight → Forja → Encore" in out                                   # forge no construye
    assert "Preflight → Idea → Giro → Oficio* → Obra → Encore" in out            # nuevo no forja
    assert "/encoreloop evolve" in out and "/encoreauto <pedido>" in out and "Después del ciclo" in out
    assert not (tmp_path / ENCORE_DIR).exists()                                  # mirar las rutas no prepara nada


def test_every_route_is_the_sequence_the_kernel_walks():
    from encorelab.hooks.check_policy import STAGES
    from encorelab.state.machine import route_sequence
    assert set(routes.ORDER) == set(routes.SCENARIOS)
    for route in routes.ORDER:
        rows = routes.stages(route, ui=True, database=True)
        walked = [p for p in route_sequence(route) if p not in ("init", "concluido")]
        assert [p for r in rows for p in r["phases"]] == walked, route
        assert rows[-1]["stage"] == "Encore" and rows[-1]["command"] == "/encoreloop"
        for r in rows[:-1]:
            assert r["command"] in (STAGES[r["stage"]][0], "/encoreidea") and r["who"], (route, r)
    assert [r["stage"] for r in routes.stages("forge")] == ["Preflight", "Forja", "Encore"]
    assert "Forja" not in routes.path_line("nuevo") and routes.stages("nuevo")[0]["command"] == "/encoreidea"
    # sin interfaz y sin base, se va lo mismo que omite el kernel
    lean = routes.stages("rebuild", ui=False, database=False)
    assert "Oficio" not in [r["stage"] for r in lean]
    assert not {"datos", "datos-objetivo", "diseno"} & {p for r in lean for p in r["phases"]}
    # mientras el brief no lo diga, se muestran marcadas como condicionales
    assert routes.path_line("rebuild") == "Preflight → Forja → Giro → Oficio* → Obra → Encore"
    assert "datos*" in routes.stages("rebuild")[1]["phases"]


def test_rutas_explains_one_route_and_what_comes_after(tmp_path, capsys):
    assert run_cli(tmp_path, "rutas", "forge") == 0
    out = capsys.readouterr().out
    assert "Ruta forge · Entender y documentar un sistema" in out and "/encoreforge" in out
    assert "/encorebuild" not in out and "esta ruta no construye" in out
    assert "`/encoreloop evolve`" in out and "El Sapo" in out and "Los Fiscales" in out
    assert run_cli(tmp_path, "routes", "REBUILD") == 0                             # el alias en inglés y sin distinguir mayúsculas
    out = capsys.readouterr().out
    assert "`/encoreforge` no hace falta otra vez" in out and "`/encoreauto hasta arquitectura`" in out
    assert "reuse_forge: true" in out and "/encore-migrate" in out
    assert run_cli(tmp_path, "rutas", "viaje") == 2
    assert "no existe la ruta 'viaje'" in capsys.readouterr().err


def test_rutas_marks_the_route_of_the_project(tmp_path, capsys):
    sm = project(tmp_path, "etapa", "arquitectura", route="evoluciona")
    sm.state.update(ui=False, database=False)
    sm.save()
    capsys.readouterr()
    assert run_cli(tmp_path, "rutas") == 0
    out = capsys.readouterr().out
    assert "▶ evoluciona  " in out and "(este proyecto va por `evoluciona`)" in out
    mine = next(line for line in out.splitlines() if line.startswith("▶"))
    assert mine.endswith("Preflight → Forja → Giro → Obra → Encore")              # sin Oficio: el brief dijo que no hay interfaz
    assert run_cli(tmp_path, "rutas", "evoluciona") == 0
    out = capsys.readouterr().out
    assert "datos" not in out.split("Paridad")[0] and "/encorecraft" not in out    # ni fases de base ni «base de datos»
    assert run_cli(tmp_path, "rutas", "rebuild") == 0                              # otra ruta se muestra completa
    assert "Oficio*" in capsys.readouterr().out


def test_rutas_follows_the_brief_while_it_is_being_written(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--yes", "--project", "demo", "--primary", "claude", "--route", "forge") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "rutas") == 0                                         # sin brief: lo que se eligió en init
    assert "▶ forge " in capsys.readouterr().out
    assert run_cli(tmp_path, "state", "advance") == 0                              # init → preflight
    brief(tmp_path, route="nuevo")                                                 # La Brújula ya escribió: sin interfaz ni base
    capsys.readouterr()
    assert run_cli(tmp_path, "rutas", "nuevo") == 0
    out = capsys.readouterr().out
    assert "Camino      Preflight → Idea → Giro → Obra → Encore" in out and "datos-objetivo" not in out


def test_rutas_json(tmp_path, capsys):
    assert run_cli(tmp_path, "rutas", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert [r["route"] for r in data["routes"]] == list(routes.ORDER) and data["current"] is None
    assert all(r["after"]["command"] == "/encoreloop evolve" and r["stages"] for r in data["routes"])
    assert run_cli(tmp_path, "rutas", "nuevo", "--json") == 0
    one = json.loads(capsys.readouterr().out)
    assert one["start"] == {"by_stage": "/encoreidea", "pilot": "/encoreauto"} and one["path"].startswith("Preflight → Idea")


def test_the_routes_only_name_agents_that_exist():
    import re
    from encorelab.agents.registry import Registry
    from encorelab.cli import AGENTS_ROOT
    skills = set(Registry(AGENTS_ROOT).agents)
    text = " ".join([t for sc in routes.SCENARIOS.values() for t in sc["tips"]] + [what for _, what in routes.AFTER])
    named = set(re.findall(r"`/(encore[\w-]*)", text))
    assert {"encoreloop", "encore-forward", "encore-migrate", "encore-brainstorm", "encoreauto"} <= named
    assert named <= skills, named - skills


@pytest.mark.parametrize("answers, route", [
    ((False, None, False), "nuevo"),
    ((True, "nuevo", False), "nuevo"),
    ((True, "entender", False), "forge"),
    ((True, "parte", False), "mejora"),
    ((True, "mismo", False), "evoluciona"),
    ((True, "otro", False), "rebuild"),
    ((True, "otro", True), "shift"),
])
def test_three_closed_answers_recommend_a_route(answers, route):
    picked, why = routes.recommend(*answers)
    assert picked == route and why
    assert {k for k, _ in routes.WANTS} == {"entender", "parte", "mismo", "otro", "nuevo"}


# ---------------------------------------------------------------- C4 y C5: la entrevista muestra y recomienda la ruta
class _Tty:
    def __init__(self, base):
        self._b = base

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._b, name)


@pytest.fixture
def interview(monkeypatch):
    """Corre ``encorelab init`` como una persona en la terminal. ``pick``: respuestas a las preguntas con opciones, por
    un trozo de su texto (una lista se va gastando, una respuesta por vez); ``say``: lo mismo para lo que se escribe.
    Lo que no está ahí es un Enter."""
    def run(root, *args, pick=None, say=None):
        real, shown, asked = sw.UI.choose, {}, []
        pick, say = dict(pick or {}), dict(say or {})

        def take(table, text):
            key = next((k for k in table if k in text), None)
            if key is None:
                return None
            if isinstance(table[key], list):
                return table[key].pop(0) if table[key] else None
            return table[key]

        def choose(self, question, options, default=1):
            shown.setdefault(question, []).append([k for k, _ in options])
            answer = take(pick, question)
            if answer is None:
                return real(self, question, options, default)
            assert answer in [k for k, _ in options], (question, answer)
            print(f"   {question} -> {answer}")
            return answer

        def typed(prompt=""):
            asked.append(prompt)
            assert len(asked) < 80, f"pregunta sin fin: {prompt}"
            return take(say, prompt) or ""
        with monkeypatch.context() as m:
            for name in machine.ASSISTANT_ENV:
                m.delenv(name, raising=False)
            m.setattr(sw.UI, "choose", choose)
            m.setattr("builtins.input", typed)
            m.setattr(sys, "stdin", _Tty(sys.stdin))
            return run_cli(root, "init", *args), shown, asked
    return run


def _setup(root):
    return json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))


def test_init_shows_the_whole_route_before_the_first_command(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--yes", "--project", "demo", "--primary", "claude", "--route", "forge") == 0
    out = capsys.readouterr().out
    assert "Tu ruta: forge · Entender y documentar un sistema" in out
    plan = out[out.index("Tu ruta:"):out.index("Abre Claude Code")]
    assert "1. Preflight  /encorelab" in plan and "2. Forja      /encoreforge" in plan and "3. Encore     /encoreloop" in plan
    assert "/encorebuild" not in plan and "encorelab rutas forge" in plan
    assert "Cada etapa se detiene al cerrar y muestra su tarjeta" in plan


def test_init_in_pilot_says_one_command_walks_the_route(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--yes", "--project", "demo", "--primary", "claude", "--route", "nuevo",
                   "--idea", "Agenda para una peluquería", "--autopilot") == 0
    out = capsys.readouterr().out
    plan = out[out.index("Tu ruta:"):out.index("Abre Claude Code")]
    assert "Tu ruta: nuevo · De una idea a un prototipo" in plan and "1. Preflight  /encoreidea" in plan
    assert "`/encoreauto` recorre todas las etapas" in plan and "Forja" not in plan
    assert "escribe /encoreauto" in out


def test_the_interview_offers_to_recommend_a_route(legacy, interview, capsys):
    code, shown, _ = interview(legacy, pick={"Elige el camino": "recomienda", "¿Qué quieres tener al final?": "otro"},
                               say={"exactamente lo mismo": "s"})
    out = capsys.readouterr().out
    assert code == 0
    assert shown["Elige el camino"][0] == ["nuevo", "mejora", "forge", "evoluciona", "rebuild", "recomienda"]
    assert shown["¿Qué quieres tener al final?"] == [["entender", "parte", "mismo", "otro", "nuevo"]]
    assert "Te recomiendo shift: Migrar conservando el comportamiento exacto." in out
    assert "la paridad con el original es obligatoria" in out
    assert _setup(legacy)["route"] == "shift"
    assert "Etapas: Preflight → Forja → Giro → Oficio* → Obra → Encore" in out     # la ruta elegida, antes de seguir
    assert "Etapas      Preflight → Forja → Giro → Oficio* → Obra → Encore" in out  # y en el resumen que se confirma
    assert "Tu ruta: shift" in out


def test_without_a_system_the_recommendation_is_an_idea(tmp_path, interview, capsys):
    root = tmp_path / "vacio"
    root.mkdir()
    code, shown, asked = interview(root, pick={"Elige el camino": "recomienda"},
                                   say={"Nombre del proyecto": "agenda", "Describe la idea": "Agenda para una peluquería"})
    out = capsys.readouterr().out
    assert code == 0 and "Te recomiendo nuevo: De una idea a un prototipo." in out
    assert "¿Qué quieres tener al final?" not in shown                             # sin sistema no hay nada más que preguntar
    assert any("¿Ya existe un sistema" in q and "s/N" in q for q in asked)         # carpeta sin código: propone que no
    assert _setup(root)["route"] == "nuevo" and _setup(root)["idea"] == "Agenda para una peluquería"
    assert "escribe /encoreidea" in out


def test_a_recommendation_can_be_turned_down(legacy, interview, capsys):
    code, shown, _ = interview(legacy, pick={"Elige el camino": ["recomienda", "forge"], "¿Qué quieres tener al final?": "otro"},
                               say={"exactamente lo mismo": "s", "¿Vamos por esta ruta?": "n"})
    out = capsys.readouterr().out
    assert code == 0 and "Te recomiendo shift" in out
    assert shown["Elige el camino"][1] == ["nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift", "recomienda"]
    assert _setup(legacy)["route"] == "forge"


# ---------------------------------------------------------------- D3: una sola esencia, en un solo archivo
def test_an_express_draft_of_the_essence_does_not_close_the_phase(tmp_path):
    sm = project(tmp_path, "etapa", "generacion", route="forge")
    out = tmp_path / "_encore_sdd"
    out.mkdir(parents=True, exist_ok=True)
    (out / "esencia.md").write_text(f"{machine.ESSENCE_DRAFT}\n# Esencia del sistema (borrador exprés)\n", encoding="utf-8")
    reasons = sm._phase_checks(PHASES["generacion"])
    assert [r for r in reasons if "sigue siendo el borrador exprés de /encore-extract-soul" in r and "_encore_sdd/esencia.md" in r]
    (out / "esencia.md").write_text("# Esencia del sistema\n\nPropósito: vender repuestos (C-ventas-001).\n", encoding="utf-8")
    assert not [r for r in sm._phase_checks(PHASES["generacion"]) if "borrador" in r]
    # la ruta nuevo escribe la misma esencia, con la misma regla
    idea = project(tmp_path, "etapa", "ideacion", route="nuevo")
    (out / "esencia.md").write_text(f"{machine.ESSENCE_DRAFT}\n", encoding="utf-8")
    assert [r for r in idea._phase_checks(PHASES["ideacion"]) if "borrador exprés" in r]
    assert not [r for r in project(tmp_path, "etapa", "excavacion")._phase_checks(PHASES["excavacion"]) if "borrador" in r]


def test_every_agent_reads_the_essence_from_the_same_file():
    """Hasta la 1.5.1 el extractor escribía soul.md y otros lo buscaban en .encorelab/: ahora todos nombran esencia.md."""
    from encorelab.cli import AGENTS_ROOT
    extractor = (AGENTS_ROOT / "core/shared/encore-extract-soul/SKILL.md").read_text(encoding="utf-8")
    writer = (AGENTS_ROOT / "core/discovery/encore-writer/SKILL.md").read_text(encoding="utf-8")
    assert "Único archivo: `<output_folder>/esencia.md`" in extractor
    assert machine.ESSENCE_DRAFT in extractor and machine.ESSENCE_DRAFT in writer
    for path in sorted(AGENTS_ROOT.rglob("*")):
        if not path.is_file() or path.suffix not in (".md", ".json", ".yaml", ".yml"):
            continue
        text = path.read_text(encoding="utf-8")
        if "soul.md" in text:                      # se nombra solo como el archivo de antes, al lado del vigente
            assert text.count("esencia.md") >= text.count("soul.md"), path.relative_to(AGENTS_ROOT)


# ---------------------------------------------------------------- C1, D1 y D5: lo escrito nombra lo que existe
def _named(text):
    import re
    from encorelab.agents.registry import Registry
    from encorelab.cli import AGENTS_ROOT, build_parser
    skills = set(Registry(AGENTS_ROOT).agents)
    sub = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    slash = set(re.findall(r"`/([\w-]+)", text)) - {"clear"}
    return slash, slash - skills, set(re.findall(r"`encorelab ([a-z]+)", text)) - set(sub.choices)


def test_the_routes_page_names_the_six_routes_and_only_what_exists():
    import re
    from pathlib import Path
    docs = Path(__file__).resolve().parent.parent / "docs"
    text = (docs / "RUTAS.md").read_text(encoding="utf-8")
    slash, missing, no_cli = _named(text)
    assert not missing and not no_cli, (missing, no_cli)
    assert {"encorelab", "encoreidea", "encoreforge", "encoreshift", "encorecraft", "encorebuild", "encoreloop",
            "encoreauto", "encore-brainstorm", "encore-migrate", "encore-forward"} <= slash
    for route in routes.ORDER:
        assert f"`{route}`" in text and routes.SCENARIOS[route]["title"] in text, route
        assert f"| {routes.path_line(route)} |" in text, route                     # el camino de la página es el del kernel
    for need, _ in routes.AFTER:
        assert need in text or need.replace("Un error", "Corregir un error") in text, need
    for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", text):                  # los enlaces a las otras guías
        path, _, anchor = target.partition("#")
        doc = docs / path if path else docs / "RUTAS.md"
        assert doc.exists(), target
        if anchor:
            slugs = {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
                     for h in re.findall(r"^#{1,6} (.+)$", doc.read_text(encoding="utf-8"), re.M)}
            assert anchor in slugs, target
    for name in ("README.es.md", "docs/MANUAL.md"):
        assert "RUTAS.md" in (docs.parent / name).read_text(encoding="utf-8"), name


def test_the_agents_guide_starts_from_the_cycle_and_the_routes():
    from encorelab.cli import AGENTS_ROOT
    text = (AGENTS_ROOT / "core/shared/encore-agents-help/SKILL.md").read_text(encoding="utf-8")
    body = text[text.index("# Agentes de EncoreLab"):]
    slash, missing, no_cli = _named(body)
    assert not missing and not no_cli, (missing, no_cli)
    assert {"encorelab", "encoreidea", "encoreforge", "encoreshift", "encorecraft", "encorebuild", "encoreloop",
            "encoreauto", "encoreresume"} <= slash
    for route in routes.ORDER:
        assert f"| `{route}` |" in body, route
    assert "`encorelab rutas`" in body and "`encorelab recap`" in body
    assert "Pipeline legado manual" not in body and "Data Master" not in body       # la secuencia heredada de Reversa


def test_a_brainstorm_ends_at_the_idea_route():
    from encorelab.cli import AGENTS_ROOT
    for name in ("encore-brainstorm", "encore-pre-spec"):
        text = (AGENTS_ROOT / f"extended/ideation/{name}/SKILL.md").read_text(encoding="utf-8")
        assert "**greenfield:** `/encoreidea`" in text, name
    inventor = (AGENTS_ROOT / "core/ideation/encore-inventor/SKILL.md").read_text(encoding="utf-8")
    assert "_encore_sdd/brainstorms/" in inventor and "`pre-spec.md`" in inventor
