"""1.6: lo que se ve en pantalla al cerrar una fase, una etapa y el ciclo, y el siguiente paso según la ruta."""
from __future__ import annotations

import json

import pytest

from encorelab import ENCORE_DIR, cards, decisions as dc
from encorelab.brief import TEMPLATE
from encorelab.claims.model import Claim
from encorelab.claims.store import ClaimStore
from encorelab.memory import render_resume, resume_view
from encorelab.state.handoff import validate_handoff
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

WHY = "es lo que mejor sirve al objetivo del brief"
ROWS = ["Etapa", "Qué hizo", "Archivos", "Claims", "Decisiones", "Pendiente", "Duración", "Sigue"]


def project(root, mode="etapa", phase="excavacion", completed=(), route="rebuild"):
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=list(completed), route=route)
    sm.save()
    return sm


def handoff(root, agent, phase, **extra):
    doc = root / "_encore_sdd" / f"{phase}.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text("# documento\n", encoding="utf-8")
    h = {"schema": "encorelab.handoff/1", "agent": agent, "phase": phase, "status": "completed",
         "summary": f"Cerré {phase}: revisé los tres módulos del sistema y dejé escrito lo que encontré en cada uno.",
         "artifacts": [f"_encore_sdd/{phase}.md"], "verification": {"result": "passed"},
         "open_questions": [], "risks": [], "unresolved": [], "next": {"agent": "none", "reason": "fase cerrada"}, **extra}
    p = root / "_encore_sdd" / "handoffs" / f"{phase}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
    return str(p)


def advance(root, monkeypatch, capsys, *args):
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    capsys.readouterr()
    assert run_cli(root, "state", "advance", *args) == 0
    return capsys.readouterr().out


def labels(card):
    """Las etiquetas de las filas de una tarjeta, en orden (sin las líneas de continuación ni los bordes)."""
    return [line[:cards.LABEL].strip() for line in card.splitlines() if line[:1].strip() and line[0] not in "━═─"]


def report(root):
    return (root / "_encore_sdd" / "memoria" / cards.REPORT).read_text(encoding="utf-8")


# ------------------------------------------------------------------ la tarjeta de fase
def test_a_phase_closes_with_a_card_of_fixed_rows(tmp_path, monkeypatch, capsys):
    project(tmp_path, "paso", "excavacion", ["reconocimiento"])
    ClaimStore(tmp_path / "_encore_sdd").save("encore-archaeologist", [
        Claim(id="C-pagos-001", unit="pagos", kind="business_rule", statement="El pago se calza por monto", confidence="inferred",
              source_agent="encore-archaeologist"),
        Claim(id="C-pagos-002", unit="pagos", kind="business_rule", statement="No se sabe si el calce admite tolerancia",
              confidence="gap", source_agent="encore-archaeologist", question="¿El calce admite tolerancia?", blocking=True)])
    dc.add(tmp_path, "¿Qué motor de base conviene?", "PostgreSQL", WHY, impact="alto")
    dc.add(tmp_path, "¿Se documentan los scripts sueltos?", "sí, en un anexo", WHY, impact="bajo")
    h = handoff(tmp_path, "encore-archaeologist", "excavacion", claims_added=2, risks=["El módulo de pagos no tiene pruebas"],
                open_questions=["¿Quién mantiene el cron de cierre?"], usage={"tokens_in": 30000, "tokens_out": 8000})
    out = advance(tmp_path, monkeypatch, capsys, "--handoff", h)
    card = out[out.index("━━ Fase cerrada"):out.index("Muestra la tarjeta")].rstrip()
    assert labels(card) == ROWS                                                     # siempre las mismas filas, en el mismo orden
    assert 9 <= len(card.splitlines()) - 2 <= 11
    assert "excavacion · El Viejo (encore-archaeologist)" in card
    assert "Forja · fase 2 de 7 · ciclo 1 · ruta rebuild · paso a paso" in card
    assert "revisé los tres módulos" in card and "1 · _encore_sdd/excavacion.md" in card
    assert "🟢 0 firme · 🟡 1 al ojímetro · 🔴 1 cacho (1 bloqueante) · +2 en esta fase" in card
    assert "2 sin preguntar en esta fase (impacto alto: D-001) · 2 por revisar en total" in card
    assert "1 pregunta abierta · 1 riesgo · «¿Quién mantiene el cron de cierre?»" in card
    assert "38 mil tokens declarados" in card
    assert "interpretacion · El Sabueso (encore-detective) · misma etapa, sin pausa" in card
    assert "Etapa cerrada" not in out and "Detente" not in out                       # a mitad de etapa nadie se detiene
    # queda guardada: para la máquina y para la persona
    saved = cards.load(tmp_path)
    assert [c["phase"] for c in saved] == ["excavacion"] and saved[0]["decisions"]["ids"] == ["D-001", "D-002"]
    assert card in report(tmp_path) and "fase excavacion" in report(tmp_path)
    capsys.readouterr()
    assert run_cli(tmp_path, "recap") == 0 and capsys.readouterr().out.rstrip() == card      # se puede volver a mostrar


def test_a_phase_without_handoff_still_gets_its_card(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    out = advance(tmp_path, monkeypatch, capsys)
    assert "avanzó sin handoff" in out and "ninguno declarado" in out and "todavía no hay claims" in out
    assert "ninguna en esta fase" in out and "nada quedó abierto" in out


def test_the_first_advance_has_nothing_to_show(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare", "--project", "demo") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "state", "advance") == 0
    assert "cerrada" not in capsys.readouterr().out and cards.load(tmp_path) == []
    assert run_cli(tmp_path, "recap") == 0
    assert "Todavía no se cierra ninguna fase" in capsys.readouterr().out


def test_claims_that_cannot_be_read_do_not_stop_the_card(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    bad = tmp_path / "_encore_sdd" / "claims" / "encore-archaeologist.jsonl"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text("{esto no es json\n", encoding="utf-8")
    assert "no pude leer las claims" in advance(tmp_path, monkeypatch, capsys)


def test_a_card_that_fails_does_not_undo_the_advance(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    monkeypatch.setattr(cards, "on_advance", lambda *a, **k: 1 / 0)
    assert run_cli(tmp_path, "state", "advance") == 0
    io = capsys.readouterr()
    assert "✓ fase → interpretacion" in io.out and "no pude armar su tarjeta" in io.err
    assert StateMachine(tmp_path).phase == "interpretacion"


# ------------------------------------------------------------------ la tarjeta de etapa
def test_closing_a_stage_shows_its_card_instead_of_the_last_phase(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "revision", ["reconocimiento", "excavacion", "interpretacion", "generacion"])
    dc.add(tmp_path, "¿Se revisa el módulo de reportes aunque no tenga pruebas?", "sí, con una muestra mayor", WHY, impact="alto")
    advance(tmp_path, monkeypatch, capsys, "--handoff", handoff(tmp_path, "encore-reviewer", "revision"))
    (tmp_path / ENCORE_DIR / "security-legacy.json").write_text(json.dumps(
        {"counts": {"critica": 1, "alta": 2, "media": 0, "baja": 4}, "total": 7, "findings": []}), encoding="utf-8")
    (tmp_path / ENCORE_DIR / "review").mkdir()
    (tmp_path / ENCORE_DIR / "review" / "reconcile.json").write_text(json.dumps(
        {"reviewers": 2, "sampled": 40, "agreement_rate": 0.9, "hallucination_rate": 0.025}), encoding="utf-8")
    out = advance(tmp_path, monkeypatch, capsys, "--handoff",
                  handoff(tmp_path, "encore-sereno", "ronda", risks=["Hay una llave de AWS en config.py"]))
    assert "Fase cerrada" not in out                                                # la tarjeta de etapa ya la incluye
    card = out[out.index("══ Etapa cerrada"):out.index("Muestra la tarjeta")]
    assert "Etapa cerrada · Forja (/encoreforge) · ciclo 1 · ruta rebuild" in card
    assert "2: revision, ronda" in card and "Cerré ronda" in card and "2 entregados en la etapa" in card
    assert "2 fiscales · muestra de 40 claims · acuerdo 90 % · alucinación 2 %" in card
    assert "sistema original: 7 hallazgos (1 críticos, 2 altos)" in card and "requisitos" in card
    assert "1 riesgo · «Hay una llave de AWS en config.py»" in card
    assert "1 sin preguntar en la etapa · 1 por revisar → _encore_sdd/memoria/decisiones-piloto.md" in " ".join(card.split())
    assert "D-001 · ¿Se revisa el módulo de reportes aunque no tenga pruebas? → sí, con una muestra mayor" in " ".join(card.split())
    assert "Giro con /encoreshift: arquitectura, datos-objetivo" in card
    # en etapa autónoma el kernel además pide detenerse, y la tarjeta es el resumen
    assert "Etapa Forja cerrada. Detente aquí, muestra la tarjeta de la etapa" in out
    assert "etapa Forja cerrada (última fase: ronda)" in report(tmp_path)
    capsys.readouterr()
    assert run_cli(tmp_path, "recap", "--stage", "forja") == 0 and "Etapa cerrada · Forja" in capsys.readouterr().out
    assert run_cli(tmp_path, "recap", "--stage", "limbo") == 2 and "no existe la etapa" in capsys.readouterr().err


def test_the_pilot_makes_the_change_of_stage_visible_and_keeps_flying(tmp_path, monkeypatch, capsys):
    project(tmp_path, "piloto", "ronda", ["revision"])
    out = advance(tmp_path, monkeypatch, capsys)
    assert "══ Etapa cerrada · Forja (/encoreforge)" in out and "Giro con /encoreshift" in out
    assert "Piloto automático: muestra la tarjeta y sigue con Giro (/encoreshift) sin detenerte" in out
    assert "Detente" not in out
    project(tmp_path, "piloto", "excavacion", ["reconocimiento"])                   # a mitad de etapa: tarjeta de fase y nada más
    out = advance(tmp_path, monkeypatch, capsys)
    assert "Fase cerrada · excavacion" in out and "Piloto automático" not in out and "piloto automático" in out


def test_an_open_stage_can_be_shown_while_it_runs(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    advance(tmp_path, monkeypatch, capsys)
    assert run_cli(tmp_path, "recap", "--stage") == 0
    out = capsys.readouterr().out
    assert "Etapa en curso · Forja" in out and "la etapa sigue abierta: falta interpretacion" in out


# ------------------------------------------------------------------ el ciclo completo y lo que sigue
def _fly(root, capsys):
    """Un ciclo de la ruta `nuevo` sin interfaz ni base, de punta a punta, con los comandos del piloto."""
    out = root / "_encore_sdd"

    def doc(rel, text="# documento\n"):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return f"_encore_sdd/{rel}"

    def close(agent, phase, artifacts, **extra):
        h = {"schema": "encorelab.handoff/1", "agent": agent, "phase": phase, "status": "completed",
             "summary": f"Fase {phase} cerrada por {agent} con sus artefactos verificados.", "artifacts": artifacts,
             "verification": {"command": "encorelab verify", "result": "passed", "evidence": "sin violaciones"},
             "open_questions": [], "risks": [], "unresolved": [], "next": {"agent": "none", "reason": "fase cerrada"}, **extra}
        p = out / "handoffs" / f"{phase}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
        capsys.readouterr()
        assert run_cli(root, "state", "advance", "--handoff", str(p)) == 0
        return capsys.readouterr().out

    assert run_cli(root, "init", "--bare", "--project", "idea") == 0
    assert run_cli(root, "mode", "piloto") == 0
    assert run_cli(root, "state", "advance") == 0
    brief = json.loads(json.dumps(TEMPLATE))
    brief.update({"project": "idea", "objective": "Agendar horas de una peluquería sin llamadas", "route": "nuevo", "wave": 3,
                  "idea": "App para agendar horas en una peluquería", "success_metrics": ["cero críticos de seguridad"],
                  "decision": {"choice": "create", "why": "no existe nada aún"}, "ui": False, "database": False})
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
    assert run_cli(root, "decide", "add", "--question", "¿La app necesita interfaz propia en este ciclo?", "--chosen",
                   "no, primero la lógica de la agenda", "--why", WHY, "--impact", "alto") == 0
    shown = {"preflight": close("encore-strategist", "preflight", [doc("brief.md")])}
    doc("units/agenda/spec.md")
    assert run_cli(root, "verify") == 0
    shown["ideacion"] = close("encore-inventor", "ideacion", [doc("esencia.md")])
    assert run_cli(root, "hypothesis", "add", "--si", "validamos toda entrada del formulario", "--entonces",
                   "no quedan hallazgos críticos ni altos", "--metric", "security.open_blocking", "--op", "==", "--target", "0") == 0
    shown["arquitectura"] = close("encore-architect", "arquitectura", [doc("target/architecture.md"), doc("target/plan.md")])
    nxt = root / "_encore_next"
    (nxt / "tests").mkdir(parents=True)
    (nxt / "agenda.py").write_text("def agendar(hora):\n    if hora < 9:\n        return None\n    return hora\n", encoding="utf-8")
    (nxt / "tests" / "test_agenda.py").write_text("from agenda import agendar\n\n\ndef test_agendar():\n    assert agendar(10) == 10\n",
                                                  encoding="utf-8")
    (nxt / "README.md").write_text("# Agenda\n", encoding="utf-8")
    task = doc("build/tasks/agenda.md", "# Agenda\n\n- [x] T-001 Agendar una hora · claims: nuevo: primera versión · "
               "acepta: agenda dentro del horario · evidencia: pytest pasa 1 prueba · hipotesis: H-001\n")
    assert run_cli(root, "verify") == 0
    shown["construccion"] = close("encore-developer", "construccion", [task])
    assert run_cli(root, "security", "--target") == 0
    shown["control"] = close("encore-sereno", "control", [doc("seguridad/entrega.md")])
    assert run_cli(root, "quality") == 0 and run_cli(root, "hypothesis", "check") == 0
    shown["entrega"] = close("encore-reviewer", "entrega", [doc("build/delivery-report.md")],
                             run=["cd _encore_next", "python -m pytest"])
    return shown


def test_the_flight_shows_every_stage_and_ends_with_the_cycle_on_one_screen(tmp_path, capsys):
    root = tmp_path / "idea"
    root.mkdir()
    shown = _fly(root, capsys)
    assert StateMachine(root).phase == "concluido"
    # cada paso de etapa se vio en pantalla, con la etapa que sigue
    for phase, stage, then in (("preflight", "Preflight (/encorelab)", "Idea con /encoreidea"),
                               ("ideacion", "Idea (/encoreidea)", "Giro con /encoreshift"),
                               ("arquitectura", "Giro (/encoreshift)", "Obra con /encorebuild")):
        assert f"Etapa cerrada · {stage}" in shown[phase] and then in shown[phase] and "sin detenerte" in shown[phase]
    assert "Objetivo    Agendar horas de una peluquería sin llamadas" in shown["preflight"]
    assert "1 apuesta declarada: H-001" in shown["arquitectura"]
    for phase in ("construccion", "control"):                                       # dentro de la Obra, tarjeta de fase
        assert f"Fase cerrada · {phase}" in shown[phase] and "Etapa cerrada" not in shown[phase]
    # al llegar: la Obra y el ciclo completo
    end = shown["entrega"]
    cycle = end[end.index("══ Ciclo 1 concluido"):]
    assert "Etapa cerrada · Obra (/encorebuild)" in end and "ruta nuevo: de una idea a algo nuevo" in cycle
    rows = [line.split()[0] for line in cycle.splitlines()[2:7]]
    assert rows == ["Preflight", "Idea", "Giro", "Obra", "Total"]                   # una fila por etapa recorrida
    assert "Total       6" in cycle
    assert "versión nueva: 0 críticos o altos abiertos" in cycle and "1 confirmada" in cycle
    flat = " ".join(cycle.split())
    assert "_encore_next/ · cómo ejecutarlo: cd _encore_next ; python -m pytest · guía: _encore_next/README.md" in flat
    assert "1 sin preguntar (1 de impacto alto) · 1 por revisar → _encore_sdd/memoria/decisiones-piloto.md" in flat
    assert "Siguiente /encoreloop evolve · abre la siguiente vuelta de la idea sobre lo ya construido en _encore_next/" in flat
    assert "no hay un sistema anterior que forjar" in flat and "Antes prueba el producto en _encore_next/" in flat
    assert "/encoreforge" not in cycle                                              # en esta ruta la Forja no es el paso que sigue
    assert len(cycle.splitlines()) <= 26                                            # cabe en una pantalla
    # todo quedó en el archivo, en el orden en que se mostró
    text = report(root)
    order = [text.index(x) for x in ("etapa Preflight cerrada", "etapa Idea cerrada", "etapa Giro cerrada", "fase construccion",
                                     "fase control", "etapa Obra cerrada", "ciclo concluido")]
    assert order == sorted(order) and cycle.strip().splitlines()[0] in text
    # y se puede pedir de nuevo
    capsys.readouterr()
    assert run_cli(root, "recap", "--cycle") == 0
    assert capsys.readouterr().out.strip() == cycle[:cycle.index("Muestra las tarjetas")].strip()
    assert run_cli(root, "recap", "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert [c["phase"] for c in data["cards"]] == ["preflight", "ideacion", "arquitectura", "construccion", "control", "entrega"]
    assert data["next_step"]["command"] == "/encoreloop evolve" and data["cards"][-1]["run"] == ["cd _encore_next", "python -m pytest"]
    # `resume` dice lo mismo que la tarjeta
    text = render_resume(resume_view(StateMachine(root)))
    assert "Ciclo concluido. Siguiente: /encoreloop evolve, que abre la siguiente vuelta de la idea" in text
    assert "encorelab recap --cycle" in text


def test_the_cycle_can_be_shown_before_it_ends(tmp_path, monkeypatch, capsys):
    project(tmp_path, "piloto", "revision", ["reconocimiento"])
    advance(tmp_path, monkeypatch, capsys)
    advance(tmp_path, monkeypatch, capsys)
    assert run_cli(tmp_path, "recap", "--cycle") == 0
    out = capsys.readouterr().out
    assert "Ciclo 1 en curso" in out and "Forja       2" in out and "Giro con /encoreshift (fase arquitectura)" in out
    assert "Siguiente" not in out


@pytest.mark.parametrize("route, says, never", [
    ("forge", ["/encoreloop evolve", "no construye nada", "reutilizar la Forja", "/encoreloop check"], ["_encore_next"]),
    ("nuevo", ["/encoreloop evolve", "otra vuelta a la idea", "prueba el producto en _encore_next/"], ["/encoreforge"]),
    ("shift", ["/encoreloop evolve", "`/encoreforge` no hace falta otra vez", "revisa la versión nueva en _encore_next/"], []),
    ("mejora", ["/encoreloop evolve", "`/encoreforge` no hace falta otra vez"], []),
])
def test_what_comes_after_the_cycle_depends_on_the_route(tmp_path, route, says, never):
    sm = project(tmp_path, "piloto", "concluido", ["preflight"], route=route)
    line = cards.next_step_line(sm.state)
    text = render_resume(resume_view(StateMachine(tmp_path)))
    assert line in text
    for x in says:
        assert x in line, x
    for x in never:
        assert x not in line, x


def test_the_product_folder_of_the_brief_is_the_one_named(tmp_path):
    sm = project(tmp_path, "piloto", "concluido", route="nuevo")
    sm.state["next_folder"] = "apps/agenda"
    assert "apps/agenda/" in cards.next_step_line(sm.state)


def test_a_delivery_that_does_not_say_how_to_run_it_is_told(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "entrega", ["construccion", "control"], route="nuevo")
    (tmp_path / "_encore_next").mkdir()
    out = advance(tmp_path, monkeypatch, capsys, "--handoff", handoff(tmp_path, "encore-reviewer", "entrega"))
    assert "_encore_next/ · la entrega no declaró cómo ejecutarlo (pídeselo a /encorebuild)" in " ".join(out.split())
    assert "Etapa Obra cerrada y ciclo concluido. Detente: muestra las tarjetas" in out


def test_the_forge_route_ends_pointing_at_the_documents(tmp_path, monkeypatch, capsys):
    project(tmp_path, "etapa", "ronda", ["revision"], route="forge")
    out = advance(tmp_path, monkeypatch, capsys, "--handoff", handoff(tmp_path, "encore-sereno", "ronda"))
    flat = " ".join(out.split())
    assert "Ciclo 1 concluido · ruta forge: entender y documentar un sistema" in out
    assert "la documentación del sistema en _encore_sdd/" in flat and "cómo ejecutarlo" not in flat
    assert "abre el ciclo que construye a partir de esta documentación" in flat


# ------------------------------------------------------------------ el handoff dice cómo se ejecuta
def test_run_in_the_handoff_is_text_or_a_list_of_texts(tmp_path):
    base = {"agent": "encore-reviewer", "phase": "entrega", "status": "partial", "artifacts": [],
            "summary": "Entrega revisada con la paridad en verde y el informe escrito.", "next": {"agent": "none"}}
    assert validate_handoff(tmp_path, {**base, "run": "npm start"}) == []
    assert validate_handoff(tmp_path, {**base, "run": ["npm install", "npm start"]}) == []
    assert any("run debe ser" in e for e in validate_handoff(tmp_path, {**base, "run": {"cmd": "npm start"}}))
    assert any("run debe ser" in e for e in validate_handoff(tmp_path, {**base, "run": ["npm start", 3]}))
