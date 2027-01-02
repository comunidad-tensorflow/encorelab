"""1.7: la ruta a la medida (`encorelab medida`), la séptima ruta.

El archivo va por paquetes, en el orden en que se programaron. Arriba están los ayudantes que comparten todos.
Paquete A (este bloque): lo que el hook y la máquina de estados saben de `.encorelab/assisted-route.json`. Sus
pruebas escriben el archivo de ruta a mano con ``write_route``, sin depender de `assisted.py`.
"""
from __future__ import annotations

import calendar
import itertools
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, assisted, routes
from encorelab.cli import AGENTS_ROOT
from encorelab.hooks import check_policy as cp
from encorelab.hooks.check_policy import decide
from encorelab.state import machine
from encorelab.state.machine import GateError, StateMachine
from tests.conftest import codigo_y_textos, run_cli

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "encorelab" / "hooks" / "check_policy.py"
ASK = {"tool_name": "AskUserQuestion", "tool_input": {}}


# ------------------------------------------------------------------ ayudantes compartidos
def ago(seconds=0):
    """La hora de hace ``seconds`` segundos, escrita como la guarda el kernel (ISO con zona, al segundo)."""
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat(timespec="seconds")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def project(root, mode="paso", phase="init", completed=(), code=True, db=False):
    """Proyecto preparado y sin ruta. ``code``: con archivos de programa. ``db``: además, con una base de datos."""
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=list(completed))
    sm.save()
    write_json(root / ENCORE_DIR / "setup.json", {"objective_hint": "", "mode_chosen": False, "route": "rebuild"})
    write_json(root / ENCORE_DIR / "config.json", {"version": 1, "allowLegacyEdits": False})
    files = {}
    if code:
        files["src/ventas.py"] = "def total(precios):\n    return sum(precios)\n"
        files["src/cobros/pagos.py"] = "def cobrar(monto):\n    return round(monto, 2)\n"
    if db:
        files["src/datos.py"] = "import sqlite3\n\n\ndef abrir(ruta):\n    return sqlite3.connect(ruta)\n"
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return sm


def route_file(root):
    return root / cp.ASSISTED_REL


def write_route(root, status, mode="por-etapas", stages=(), **extra):
    """Escribe a mano un archivo de ruta mínimo y válido, con todos los campos de una ruta nueva. Devuelve la ruta.

    ``stages`` es una lista de ``(agente, estado)`` o de dicts con los campos de la etapa que se quieran fijar. Una
    etapa en curso o hecha empezó hace diez minutos, salvo que el dict diga otra cosa. ``extra`` reemplaza campos de
    la raíz (por ejemplo ``outcome`` o ``success``).
    """
    rows = []
    for i, item in enumerate(stages, 1):
        given = dict(item) if isinstance(item, dict) else {"agent": item[0], "status": item[1]}
        state = given.get("status", "pendiente")
        row = {"n": i, "agent": None, "alias": "", "why": "", "receives": [], "delivers": [], "receives_text": "",
               "delivers_text": "", "kind": "informe", "prep": [], "brief": "", "status": state,
               "started_at": ago(600) if state in ("en-curso", "hecha") else None,
               "finished_at": ago(300) if state == "hecha" else None, "resumed_at": None, "prep_done": [],
               "scans": {}, "before": {"forward": False, "files": {}}, "units": [], "handoff": None, "summary": None,
               "stopped": None, "result": None, "card": None}
        row.update(given)
        rows.append(row)
    now = ago()
    route = {"schema": cp.ROUTE_SCHEMA, "type": "medida", "n": 1, "status": status,
             "outcome": "ruta" if status in cp.ROUTE_BLOCKING else None, "created_at": now, "updated_at": now,
             "catalog": {"kernel": __version__, "agents": 96},
             "detected": {"at": now, "code_files": 2, "database": False, "engines": [], "tables": 0, "schema_files": 0},
             "round": 1, "interview": {"answers": [], "skipped": [], "followups": [], "base": None}, "versions": [],
             "accepted": None, "mode": mode, "stages": rows,
             "success": {"criterion": None, "met": None, "confirmed_by": None, "confirmed_via": None, "at": None},
             "recommendation": None, "no_route": None, "facts_at": None, "finished_at": None,
             "events": [{"at": now, "type": "created"}]}
    route.update(extra)
    write_json(route_file(root), route)
    return route


def write_to(root, rel):
    """Lo que manda el asistente cuando un agente quiere escribir ``rel`` con la herramienta Write."""
    return {"tool_name": "Write", "tool_input": {"file_path": str(root / rel)}}


def hook_env():
    """El entorno de la suite sin lo que cambia lo que decide el hook ni le deja el paquete a mano."""
    drop = {"PYTHONPATH", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN"}
    return {k: v for k, v in os.environ.items() if k.upper() not in drop}


def run_hook(root, payload, name="policy"):
    """Corre el hook suelto, como lo corre un proyecto que lo tiene copiado. ``name`` es ``policy`` o ``stop``."""
    return subprocess.run([sys.executable, str(HOOK), name], input=json.dumps(dict(payload, cwd=str(root))),
                          capture_output=True, text=True, encoding="utf-8", env=hook_env())


def old(path, seconds=3600):
    """Deja el archivo con una fecha anterior: ``seconds`` segundos antes de la que tiene."""
    before = path.stat().st_mtime - seconds
    os.utime(path, (before, before))
    return path


def write_handoff(root, name, **fields):
    """Un handoff mínimo en la carpeta de entregas, para las pruebas que solo miran su estado, su fase y su fecha."""
    data = {"agent": "encore-scout", "phase": "assisted", "status": "blocked", **fields}
    return write_json(root / "_encore_sdd" / "handoffs" / name, data)


_CATALOGUE = {}     # los nombres del catálogo real, leídos una sola vez para todo el archivo


@pytest.fixture(autouse=True)
def _catalogue_read_once(monkeypatch):
    """El catálogo real son 96 SKILL.md y casi toda acción de la ruta lo consulta: aquí se lee una vez y se reparte.

    Un catálogo de prueba (otra carpeta) se sigue leyendo cada vez, porque las pruebas lo cambian.
    """
    real = assisted.registry_names

    def names(agents_root):
        if Path(agents_root) != Path(AGENTS_ROOT):
            return real(agents_root)
        if "real" not in _CATALOGUE:
            _CATALOGUE["real"] = frozenset(real(agents_root))
        return set(_CATALOGUE["real"])

    monkeypatch.setattr(assisted, "registry_names", names)


# ------------------------------------------------------------------ paquete A: hook y máquina de estados
TWO_STAGES = [("encore-scout", "en-curso"), ("encore-extract-soul", "pendiente")]      # etapa 1 de 2 en curso
WAITING = [("encore-scout", "pendiente"), ("encore-extract-soul", "pendiente")]        # aceptada, falta empezar


def test_cycle_started_only_after_the_first_closed_phase():
    rows = [                                        # fase, cerradas, ciclo en curso, ciclo empezado
        ("init", [], False, False),
        ("init", ["preflight"], False, False),
        ("preflight", [], True, False),             # lo que dejan el primer `state advance` y `loop new`
        ("preflight", ["entrega"], True, True),
        ("reconocimiento", [], True, True),
        ("reconocimiento", ["preflight"], True, True),
        ("entrega", ["preflight", "reconocimiento"], True, True),
        ("concluido", [], False, False),
        ("concluido", ["preflight", "entrega"], False, False),
    ]
    for phase, completed, running, started in rows:
        state = {"phase": phase, "completed": completed}
        assert cp.cycle_running(state) is running, state
        assert cp.cycle_started(state) is started, state
    assert cp.cycle_running({"phase": "preflight"}) is True          # sin la lista de fases cerradas vale igual
    assert cp.cycle_started({"phase": "preflight"}) is False
    for junk in (None, "preflight", {"phase": ""}, {"phase": 7}, [], {}):
        assert cp.cycle_started(junk) is False and cp.cycle_running(junk) is False
    # el resto del kernel toma estas piezas de la máquina de estados, que las reexporta del hook
    for name in ("cycle_started", "route_state", "route_governs", "effective_mode", "ROUTE_BLOCKING"):
        assert getattr(machine, name) is getattr(cp, name)


def test_route_state_reads_the_minimum_and_never_raises(tmp_path):
    root = tmp_path
    project(root)
    assert cp.route_state(root) is None                              # sin archivo
    started, resumed = ago(900), ago(120)
    write_route(root, "en-curso", "seguidas", [
        ("encore-scout", "hecha"), {"agent": "encore-archaeologist", "status": "en-curso", "started_at": started},
        ("encore-detective", "pendiente")])
    r = cp.route_state(root)
    assert set(r) == {"status", "mode", "total", "done", "current", "running", "since", "stopped", "confirm"}
    assert r == {"status": "en-curso", "mode": "seguidas", "total": 3, "done": 1, "current": 2, "running": True,
                 "since": started, "stopped": False, "confirm": False}
    assert type(r["total"]) is int and type(r["done"]) is int and type(r["current"]) is int
    assert all(type(r[k]) is bool for k in ("running", "stopped", "confirm")) and type(r["since"]) is str
    # etapa detenida y después retomada: `since` pasa a ser la hora en que se retomó
    stop = {"at": ago(300), "status": "blocked", "handoff": "_encore_sdd/handoffs/002.json", "why": "falta un dato"}
    write_route(root, "en-curso", "seguidas", [
        ("encore-scout", "hecha"),
        {"agent": "encore-archaeologist", "status": "en-curso", "started_at": started, "stopped": stop},
        ("encore-detective", "pendiente")])
    r = cp.route_state(root)
    assert r["stopped"] is True and r["since"] == started and r["current"] == 2
    write_route(root, "en-curso", "seguidas", [
        ("encore-scout", "hecha"),
        {"agent": "encore-archaeologist", "status": "en-curso", "started_at": started, "resumed_at": resumed},
        ("encore-detective", "pendiente")])
    r = cp.route_state(root)
    assert r["stopped"] is False and r["since"] == resumed
    # sin etapa en curso manda la primera pendiente: no hay hora de inicio, y su marca de detenida también cuenta
    not_started = {"at": ago(60), "status": "no-empezo", "handoff": None, "why": "falló la preparación"}
    write_route(root, "en-curso", "por-etapas", [
        ("encore-scout", "hecha"), {"agent": "encore-archaeologist", "status": "pendiente", "stopped": not_started},
        ("encore-detective", "pendiente")])
    r = cp.route_state(root)
    assert (r["current"], r["running"], r["since"], r["stopped"], r["mode"]) == (2, False, None, True, "por-etapas")
    write_route(root, "aceptada", "seguidas", [("encore-sereno", "pendiente")])
    r = cp.route_state(root)
    assert (r["current"], r["running"], r["since"], r["stopped"], r["done"]) == (1, False, None, False, 0)
    # borrador: sin etapas todavía, y un modo que no existe se lee como por etapas
    write_route(root, "entrevista", mode="rapido")
    assert cp.route_state(root) == {"status": "entrevista", "mode": "por-etapas", "total": 0, "done": 0,
                                    "current": None, "running": False, "since": None, "stopped": False,
                                    "confirm": False}
    # terminada: falta la confirmación solo si hubo ruta y la persona todavía no dice si quedó bien
    done = [("encore-sereno", "hecha")]
    write_route(root, "terminada", stages=done, outcome="ruta")
    r = cp.route_state(root)
    assert r["confirm"] is True and r["current"] is None and r["done"] == 1
    write_route(root, "terminada", stages=done, outcome="ruta-con-aviso")
    assert cp.route_state(root)["confirm"] is True
    write_route(root, "terminada", stages=done, outcome="ruta", success={"criterion": None, "met": "en-parte"})
    assert cp.route_state(root)["confirm"] is False
    write_route(root, "terminada", outcome="recomendacion")
    assert cp.route_state(root)["confirm"] is False
    # datos con un tipo inesperado valen como ausentes
    odd = write_route(root, "en-curso", stages=[{"agent": "encore-sereno", "status": "en-curso", "n": "uno",
                                                 "started_at": 7}], success=[])
    odd["stages"].insert(0, "esto no es una etapa")
    write_json(route_file(root), odd)
    r = cp.route_state(root)
    assert (r["total"], r["current"], r["running"], r["since"]) == (1, None, True, None)
    write_json(route_file(root), dict(odd, stages="ninguna", status="terminada", outcome="ruta"))
    r = cp.route_state(root)
    assert (r["total"], r["done"], r["current"], r["confirm"]) == (0, 0, None, True)
    # lo que no es una ruta vale como «no hay ruta», sin excepción
    path = route_file(root)
    for junk in ("", "{ roto", "[1, 2]", '"texto"', "null",
                 json.dumps({"schema": cp.ROUTE_SCHEMA, "status": "volando"}),
                 json.dumps({"schema": cp.ROUTE_SCHEMA, "status": ["en-curso"]}),
                 json.dumps({"schema": cp.ROUTE_SCHEMA}),
                 json.dumps({"schema": "encorelab.assisted-route/2", "status": "en-curso"}),
                 json.dumps({"status": "en-curso"})):
        path.write_text(junk, encoding="utf-8")
        assert cp.route_state(root) is None, junk
        assert cp.route_governs(root, {"phase": "init"}) is None
    path.write_bytes(b"\x80\x81 esto no es texto")                   # bytes que no se pueden leer como texto
    assert cp.route_state(root) is None
    path.unlink()
    path.mkdir()                                                     # una carpeta con ese nombre
    assert cp.route_state(root) is None
    assert cp.route_state(tmp_path / "no-existe") is None


def test_route_file_is_protected_and_the_reason_names_the_commands(tmp_path):
    root = tmp_path
    project(root)
    rel = ".encorelab/assisted-route.json"
    assert cp.ASSISTED_REL == rel and cp.PROTECTED[-1] == rel

    def check():
        for payload in (write_to(root, rel), dict(write_to(root, rel), tool_name="Edit"),
                        {"tool_name": "MultiEdit", "tool_input": {"file_path": rel}}):
            reason = decide(payload, root)
            assert reason and f"`{rel}`" in reason, reason
            for text in ("encorelab medida answer", "encorelab medida close --handoff", "leave", "accept", "redo",
                         "solo de la persona"):
                assert text in reason, reason
            assert "\u2014" not in reason and "\u2013" not in reason

    check()                                                          # todavía no existe: se protege por nombre
    write_route(root, "entrevista")
    check()
    # lo archivado y la copia para leer no se protegen: son historia y lectura
    assert decide(write_to(root, ".encorelab/assisted/01.json"), root) is None
    assert decide(write_to(root, "_encore_sdd/ruta-a-la-medida.md"), root) is None
    assert decide(write_to(root, "src/ventas.py"), root)             # el código sigue cerrado, como siempre


@pytest.mark.parametrize("status", ["entrevista", "propuesta"])
@pytest.mark.parametrize("phase", ["init", "preflight"])
def test_interview_may_ask_in_pilot_before_the_cycle_starts(tmp_path, status, phase):
    root = tmp_path
    project(root, "piloto", phase)
    write_route(root, status)
    assert decide(ASK, root) is None
    assert cp.stop_reason({}, root) is None
    write_route(root, status, "seguidas")                            # un borrador no manda con su modo, sea cual sea
    assert decide(ASK, root) is None and cp.stop_reason({}, root) is None
    # sin archivo de ruta todo sigue como hoy: el piloto no pregunta y, con el ciclo en curso, el Stop empuja
    route_file(root).unlink()
    assert decide(ASK, root) == cp.ASK_DENIED
    stop = cp.stop_reason({}, root)
    if phase == "preflight":
        assert stop == cp.STOP_REASON.format(phase="preflight") and stop.startswith("Piloto automático")
    else:
        assert stop is None


def test_draft_does_not_open_questions_once_the_cycle_started(tmp_path):
    root = tmp_path
    sm = project(root, "piloto", "reconocimiento", ["preflight"])
    write_route(root, "entrevista")
    assert cp.route_state(root)["status"] == "entrevista"            # el borrador sigue ahí, pero ya no manda
    assert cp.route_governs(root, sm.state) is None
    assert decide(ASK, root) == cp.ASK_DENIED
    stop = cp.stop_reason({}, root)
    assert stop == cp.STOP_REASON.format(phase="reconocimiento") and stop.startswith("Piloto automático")


@pytest.mark.parametrize("project_mode", ["paso", "piloto"])
@pytest.mark.parametrize("route_mode, rules", [("por-etapas", "paso"), ("seguidas", "etapa")])
def test_effective_mode_four_combinations(tmp_path, project_mode, route_mode, rules):
    root = tmp_path
    project(root, project_mode)
    state_file = root / ENCORE_DIR / "state.json"
    before = state_file.read_bytes()

    def state():
        return json.loads(state_file.read_bytes())

    assert cp.effective_mode(root, state()) == project_mode          # sin ruta rige el modo del proyecto
    for status, stages in (("en-curso", TWO_STAGES), ("aceptada", WAITING)):   # aceptada rige igual que en curso
        write_route(root, status, route_mode, stages)
        assert cp.effective_mode(root, state()) == rules
        assert cp.route_governs(root, state())["mode"] == route_mode
        expected = cp.ASK_DENIED_ROUTE if route_mode == "seguidas" else None
        assert decide(ASK, root) == expected
    assert "\u2014" not in cp.ASK_DENIED_ROUTE and "\u2013" not in cp.ASK_DENIED_ROUTE
    # un borrador todavía no tiene modo que mande
    for status in ("entrevista", "propuesta"):
        write_route(root, status, route_mode)
        assert cp.effective_mode(root, state()) == project_mode
    # al terminar o dejar la ruta vuelve el modo del proyecto
    met = {"criterion": None, "met": "si", "confirmed_by": "human", "confirmed_via": "asistente", "at": ago()}
    write_route(root, "terminada", route_mode, [("encore-scout", "hecha")], outcome="ruta", success=met)
    assert cp.effective_mode(root, state()) == project_mode
    write_route(root, "abandonada", route_mode, TWO_STAGES)
    assert cp.effective_mode(root, state()) == project_mode
    assert decide(ASK, root) == (cp.ASK_DENIED if project_mode == "piloto" else None)
    assert state_file.read_bytes() == before                         # el modo de la ruta nunca se escribe en state.json


def test_stop_pushes_once_per_turn_in_seguidas_while_stages_remain(tmp_path):
    root = tmp_path
    project(root)                                                    # paso a paso y fase init: igual empuja
    started = ago(1200)

    def first(**more):
        return [dict(agent="encore-scout", status="en-curso", started_at=started, **more), TWO_STAGES[1]]

    write_route(root, "en-curso", "seguidas", first())
    reason = cp.stop_reason({}, root)
    assert reason == cp.STOP_ROUTE.format(n=1, total=2)
    assert "falta la etapa 1 de 2" in reason
    assert "encorelab medida next dice que la ruta está detenida" in reason
    assert "\u2014" not in reason and "\u2013" not in reason
    assert cp.stop_reason({"stop_hook_active": True}, root) is None  # ya siguió una vez en este turno
    assert cp.stop_reason({"stop_hook_active": False}, root) == reason
    # etapa detenida: el turno puede terminar
    stop = {"at": ago(60), "status": "blocked", "handoff": "_encore_sdd/handoffs/001.json", "why": "falta un dato"}
    write_route(root, "en-curso", "seguidas", first(stopped=stop))
    assert cp.stop_reason({}, root) is None
    # sin la marca, un handoff bloqueado de la ruta posterior al inicio de la etapa también cuenta
    write_route(root, "en-curso", "seguidas", first())
    other = write_handoff(root, "000-del-ciclo.json", phase="ronda")
    assert cp.stop_reason({}, root) == reason                        # el de otra fase no es de esta ruta
    other.unlink()
    done = write_handoff(root, "000-cerrado.json", status="completed")
    assert cp.stop_reason({}, root) == reason                        # una entrega cerrada no detiene nada
    done.unlink()
    handoff = write_handoff(root, "001-encore-scout.json")
    assert cp.stop_reason({}, root) is None
    write_handoff(root, "001-encore-scout.json", status="partial")
    assert cp.stop_reason({}, root) is None
    old(handoff)                                                     # anterior al inicio de la etapa: no cuenta
    assert cp.stop_reason({}, root) == reason
    # etapa retomada: el handoff que la detuvo sigue en disco, pero es anterior a la hora en que se retomó
    old(write_handoff(root, "001-encore-scout.json"), 600)
    assert cp.stop_reason({}, root) is None
    write_route(root, "en-curso", "seguidas", first(resumed_at=ago(60)))
    assert cp.stop_reason({}, root) == reason
    handoff.unlink()
    # aceptada, y la etapa 1 no pudo empezar: no empuja y deja preguntar
    not_started = {"at": ago(30), "status": "no-empezo", "handoff": None, "why": "falló la preparación"}
    write_route(root, "aceptada", "seguidas", [dict(agent="encore-scout", status="pendiente", stopped=not_started),
                                               TWO_STAGES[1]])
    assert cp.stop_reason({}, root) is None
    assert decide(ASK, root) is None
    write_route(root, "aceptada", "seguidas", WAITING)               # la misma ruta sin esa marca
    assert cp.stop_reason({}, root) == cp.STOP_ROUTE.format(n=1, total=2)
    assert decide(ASK, root) == cp.ASK_DENIED_ROUTE
    # entre etapas falta la siguiente
    write_route(root, "en-curso", "seguidas", [("encore-scout", "hecha"), TWO_STAGES[1]])
    assert cp.stop_reason({}, root) == cp.STOP_ROUTE.format(n=2, total=2)
    stale = old(write_handoff(root, "001-encore-scout.json"))        # el que detuvo una etapa ya cerrada no frena la que sigue
    assert cp.stop_reason({}, root) == cp.STOP_ROUTE.format(n=2, total=2)
    stale.unlink()
    write_route(root, "en-curso", "seguidas", [("encore-scout", "hecha"), ("encore-extract-soul", "hecha")])
    assert cp.stop_reason({}, root) is None                          # sin etapas por hacer no hay a qué empujar
    # por etapas nunca empuja
    for status, stages in (("en-curso", first()), ("aceptada", WAITING)):
        write_route(root, status, "por-etapas", stages)
        assert cp.stop_reason({}, root) is None


def test_final_confirmation_can_be_asked_in_pilot(tmp_path):
    root = tmp_path
    project(root, "piloto")
    done = [("encore-sereno", "hecha")]
    write_route(root, "terminada", stages=done, outcome="ruta")      # falta que la persona diga si quedó bien
    assert cp.route_state(root)["confirm"] is True
    assert decide(ASK, root) is None
    met = {"criterion": None, "met": "si", "confirmed_by": "human", "confirmed_via": "asistente", "at": ago()}
    write_route(root, "terminada", stages=done, outcome="ruta", success=met)
    assert decide(ASK, root) == cp.ASK_DENIED


def test_stop_does_not_push_while_the_final_confirmation_is_pending(tmp_path):
    root = tmp_path
    project(root, "piloto", "preflight")                             # el ciclo recién abierto, sin fases cerradas
    done = [("encore-sereno", "hecha")]
    pushes = cp.STOP_REASON.format(phase="preflight")
    assert cp.stop_reason({}, root) == pushes                        # sin ruta, el Stop del ciclo empuja
    write_route(root, "terminada", stages=done, outcome="ruta")      # falta que la persona diga si quedó bien
    assert cp.route_state(root)["confirm"] is True
    assert decide(ASK, root) is None and cp.stop_reason({}, root) is None      # se pregunta y no se empuja
    out = run_hook(root, {}, "stop")
    assert out.returncode == 0 and out.stdout == "", out.stderr
    met = {"criterion": None, "met": "si", "confirmed_by": "human", "confirmed_via": "asistente", "at": ago()}
    write_route(root, "terminada", stages=done, outcome="ruta", success=met)
    assert cp.stop_reason({}, root) == pushes                        # ya respondió: el ciclo sigue como siempre
    write_route(root, "terminada", outcome="recomendacion")          # un desenlace sin etapas no espera nada
    assert cp.stop_reason({}, root) == pushes
    # con el ciclo ya empezado, la confirmación pendiente no detiene el Stop del ciclo
    project(root, "piloto", "reconocimiento", ["preflight"])
    write_route(root, "terminada", stages=done, outcome="ruta")
    assert decide(ASK, root) == cp.ASK_DENIED
    assert cp.stop_reason({}, root) == cp.STOP_REASON.format(phase="reconocimiento")


def test_hook_runs_loose_with_a_route_file(tmp_path):
    root = tmp_path
    project(root)
    write_route(root, "en-curso", "seguidas", TWO_STAGES)
    out = run_hook(root, ASK)
    assert out.returncode == 0, out.stderr
    assert out.stdout.isascii()                                      # ASCII puro aunque el texto tenga tildes
    decision = json.loads(out.stdout)["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse" and decision["permissionDecision"] == "deny"
    assert decision["permissionDecisionReason"] == cp.ASK_DENIED_ROUTE and "medida" in out.stdout
    out = run_hook(root, {}, "stop")
    assert out.returncode == 0, out.stderr
    assert out.stdout.isascii()
    answer = json.loads(out.stdout)
    assert set(answer) == {"decision", "reason"} and answer["decision"] == "block"
    assert "etapa 1 de 2" in answer["reason"] and answer["reason"] == cp.STOP_ROUTE.format(n=1, total=2)


def test_broken_route_file_never_breaks_the_hook(tmp_path):
    root = tmp_path
    project(root)
    route_file(root).write_text("{ esto no es una ruta", encoding="utf-8")

    def denied(payload):
        out = run_hook(root, payload)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if out.stdout else None

    assert "allowLegacyEdits no es true" in denied(write_to(root, "src/x.py"))        # como hoy
    assert denied(write_to(root, "_encore_sdd/x.md")) is None
    assert "encorelab medida" in denied(write_to(root, cp.ASSISTED_REL))             # se protege por nombre
    assert denied(ASK) is None
    out = run_hook(root, {}, "stop")
    assert out.returncode == 0 and out.stdout == "", out.stderr
    # vale como «sin ruta»: el piloto sigue sin preguntar y el Stop del ciclo sigue empujando
    project(root, "piloto", "preflight")
    assert decide(ASK, root) == cp.ASK_DENIED
    assert cp.stop_reason({}, root) == cp.STOP_REASON.format(phase="preflight")
    assert cp.effective_mode(root, StateMachine(root).state) == "piloto"


@pytest.mark.parametrize("status", ["aceptada", "en-curso"])
def test_accepted_route_blocks_advance_and_new_cycle(tmp_path, capsys, status):
    root = tmp_path
    project(root)
    write_route(root, status, stages=TWO_STAGES if status == "en-curso" else WAITING)
    for extra in ((), ("--force",)):                                 # tampoco forzando
        capsys.readouterr()
        assert run_cli(root, "state", "advance", *extra) == 1
        out = capsys.readouterr().out
        assert "✗ transición rechazada:" in out and machine.ROUTE_BLOCK in out
        assert "medida close --handoff" in out and "medida leave" in out
        assert StateMachine(root).phase == "init"
    assert "\u2014" not in machine.ROUTE_BLOCK and "\u2013" not in machine.ROUTE_BLOCK
    # con el ciclo concluido tampoco se abre un encore
    project(root, phase="concluido", completed=["preflight", "entrega"])
    with pytest.raises(GateError) as error:
        StateMachine(root).new_cycle()
    assert error.value.reasons == [machine.ROUTE_BLOCK]
    capsys.readouterr()
    assert run_cli(root, "loop", "new") == 1
    assert machine.ROUTE_BLOCK in capsys.readouterr().out
    after = StateMachine(root)
    assert after.state["cycle"] == 1 and after.phase == "concluido"
    assert not (root / ENCORE_DIR / "cycles").exists()
    # un borrador no bloquea nada
    project(root)
    write_route(root, "entrevista")
    assert run_cli(root, "state", "advance") == 0
    assert StateMachine(root).phase == "preflight"


def test_state_show_reports_the_mode_that_rules(tmp_path, capsys):
    root = tmp_path
    project(root)                                                    # proyecto en paso a paso
    status = StateMachine(root).status()
    assert (status["mode"], status["answer_mode"], status["autopilot"]) == ("paso", "chat", False)
    write_route(root, "en-curso", "seguidas", TWO_STAGES)
    status = StateMachine(root).status()
    assert (status["mode"], status["answer_mode"], status["autopilot"]) == ("etapa", "file", False)
    assert "assisted" not in status
    capsys.readouterr()
    assert run_cli(root, "state", "show") == 0
    shown = json.loads(capsys.readouterr().out)
    assert (shown["mode"], shown["answer_mode"], shown["autopilot"]) == ("etapa", "file", False)
    assert StateMachine(root).state["answer_mode"] == "chat"         # state.json sigue con el modo del proyecto
    # la ruta nunca se lee como piloto, y por etapas se pregunta aunque el proyecto esté en piloto
    project(root, "piloto")
    write_route(root, "en-curso", "por-etapas", TWO_STAGES)
    status = StateMachine(root).status()
    assert (status["mode"], status["answer_mode"], status["autopilot"]) == ("paso", "chat", False)
    # sin ruta rige el modo del proyecto
    route_file(root).unlink()
    for mode, answers in (("piloto", "chat"), ("etapa", "file"), ("paso", "chat")):
        project(root, mode)
        status = StateMachine(root).status()
        assert (status["mode"], status["answer_mode"], status["autopilot"]) == (mode, answers, mode == "piloto")


# ------------------------------------------------------------------ paquete B: ayudantes de `assisted.py`
TEXTS = {"alcance-parte": "los cobros", "no-tocar-cuales": "los cobros", "exito-texto": "que no falle al cobrar",
         "algo-mas": "nada"}
NEUTRAL = "necesito ayuda con mi sistema"          # un objetivo del que el kernel no deduce ninguna necesidad
# textos de la vuelta 6 que varias pruebas comparan enteros (con el asistente del proyecto sin anotar: las dos formas)
NEXT_YOU = ("PARA TI: muéstrale esto a la persona como un aviso y no esperes su respuesta. Primero escribe el bloque en "
            "el chat; después corre encorelab medida start.")
LAST_LINE = ("Si quieres otra ruta a tu medida (por ejemplo, para trabajar lo que apareció aquí): /encorelab medida (en "
             "Codex, $encorelab medida). Para rehacer o renovar el sistema completo: /encorelab (en Codex, $encorelab).")
ASK_ME = "Si alguna no te calza, dímelo."
LEFT = ("✓ ruta a la medida dejada. El proyecto queda libre: /encorelab (en Codex, $encorelab) abre el ciclo normal.")
DETAIL = "El detalle de la ruta está en _encore_sdd/ruta-a-la-medida.md."       # penúltima línea del resumen final
LONG_DASHES = (chr(0x2014), chr(0x2013))


def answer_pending(root, asked=None, **respuestas):
    """Responde lo que `next` va pidiendo hasta que no quede pregunta. Devuelve la ruta como quedó en disco.

    Usa ``respuestas[id]`` si viene (el guion del id se escribe como guion bajo). Si no: la primera opción visible en
    la entrevista, la última (la neutra) en la segunda vuelta, y un texto fijo en las preguntas abiertas. Una
    ``necesitas`` en forma ``confirmar`` se responde con el valor deducido. Se detiene en la forma «otra cosa».
    """
    given = {key.replace("_", "-"): value for key, value in respuestas.items()}
    step = assisted.next_step(root, AGENTS_ROOT)
    for _ in range(40):
        q = step.get("question")
        if step["step"] != "pregunta" or q is None or q.get("form") == "otra-cosa":
            break
        qid = q["id"]
        if qid in given:
            value = given[qid]
        elif q.get("form") == "confirmar":
            value = assisted.value_of(assisted.load(root), "necesitas")
        elif q["options"]:
            value = q["options"][-1 if q["num"] is None else 0]["value"]
        else:
            value = TEXTS[qid]
        signed = {"by": "human", "via": "asistente"} if qid in ("modo", "exito-final") else {}
        if asked is not None:
            asked.append(qid)
        step = assisted.do_answer(root, AGENTS_ROOT, qid, value, **signed)["next"]
    return assisted.load(root)


def interview(root, objetivo, asked=None, **respuestas):
    """Abre una ruta con ese objetivo y responde la entrevista entera (ver ``answer_pending``). Devuelve la ruta."""
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", objetivo)
    return answer_pending(root, asked, **respuestas)


def redo(root, reason="no me convence"):
    return assisted.do_redo(root, AGENTS_ROOT, reason, "human", "asistente")


def fake_catalogue(folder, names):
    """Un catálogo de prueba con solo esos agentes: sirve para simular un agente retirado sin copiar las 96 carpetas."""
    for name in names:
        skill = folder / "core" / "prueba" / name / "SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text(f"---\nname: {name}\ndescription: agente de prueba\n---\n\n# {name}\n", encoding="utf-8")
    return folder


def sub(tmp_path, name, **kw):
    """Un proyecto preparado en una subcarpeta, para las pruebas que necesitan más de uno."""
    root = tmp_path / name
    root.mkdir()
    project(root, **kw)
    return root


def engine(**over):
    """Los datos de entrada de `build_route`, con un sistema en la carpeta y nada más respondido."""
    base = {"has_system": True, "tienes": "sistema-aqui", "copy": None, "need": None, "kind": None, "scope": None,
            "part": None, "limits": [], "extras": [], "exclude": [], "database": False, "renew_final": None,
            "renew_same": False, "edits_allowed": False}
    base.update(over)
    return base


def stages_now(root):
    return assisted.preview(assisted.load(root))["stages"]


def rejected(code, *words):
    """Contexto que exige un `Rejected` con ese código y esas palabras en su mensaje."""
    class _Check:
        def __enter__(self):
            self.ctx = pytest.raises(assisted.Rejected)
            self.info = self.ctx.__enter__()
            return self.info

        def __exit__(self, *exc):
            done = self.ctx.__exit__(*exc)
            if not done:                            # se levantó otra cosa: que se vea tal cual
                return False
            assert self.info.value.code == code, self.info.value.message
            for word in words:
                assert word in self.info.value.message, self.info.value.message
            return done
    return _Check()


# ------------------------------------------------------------------ paquete B: clasificación y motor
def test_all_96_agents_are_classified_with_a_reason():
    names = assisted.registry_names(AGENTS_ROOT)
    assert len(names) == 96 and assisted.unclassified(AGENTS_ROOT) == []
    groups = [set(assisted.FICHAS), set(assisted.RESERVE), set(assisted.NOT_ELIGIBLE)]
    assert [len(g) for g in groups] == [18, 13, 65]
    assert set().union(*groups) == names and sum(len(g) for g in groups) == 96      # nadie está en dos grupos
    for name in names:
        group, why = assisted.classify(name)
        assert group in ("con-ruta", "reserva", "no-elegible") and isinstance(why, str) and why.strip()
    fields = {"needs", "starts_from", "delivers_kind", "prep", "requires", "includes", "also_install", "brief", "seed",
              "closes_with", "weight"}
    for name, ficha in assisted.FICHAS.items():
        assert set(ficha) == fields, name
        named = set(ficha["includes"]) | set(ficha["also_install"]) | {a for group in ficha["requires"] for a in group}
        assert named <= names, name
        assert ficha["weight"] == 1 + len(ficha["includes"])
        assert set(ficha["needs"]) <= set(assisted.NEEDS) and set(ficha["prep"]) <= set(assisted.PREP_FILES)
        assert set(assisted.FICHA_TEXT[name]) == {"alias", "short", "why", "receives", "delivers"}
    assert set(assisted.ORDER18) == set(assisted.FICHAS) and len(assisted.ORDER18) == 18
    assert set(assisted.CHOICE_FROM) <= names and set(assisted.VERB_AGENT.values()) == set(assisted.CHOICE_FROM)
    assert assisted.classify("encore-optimize") == assisted.classify("encore-performance")     # el nombre antiguo
    assert assisted.classify("no-existe")[0] == "desconocido"


def test_engine_sweep_always_ends_in_one_of_four_outputs():
    visible = [v for v, _ in (*assisted._NEED_WITH, *assisted._NEED_WITHOUT[:-1])]
    assert len(visible) == 14
    needs = [*visible, "ninguna", None]
    eighteen = set(assisted.FICHAS) | {assisted.POR_DEFINIR}
    sweep = itertools.product(
        needs, (None, "informe", "plan", "cambios", "recomienda"), (None, "completo", "parte"),
        ([], ["corta"], ["no-tocar", "tecnologia"]), ([], ["base-de-datos"], ["una-parte-a-fondo"], ["no-existe"]),
        (True, False), (True, False), (True, False), ([], ["encore-scout"]), (None, "mismo", "otro"))
    count = 0
    for need, kind, scope, limits, extras, edits, database, system, exclude, renew in sweep:
        inputs = engine(need=need, kind=kind, scope=scope, limits=limits, extras=extras, edits_allowed=edits,
                        database=database, has_system=system, tienes="sistema-aqui" if system else "idea",
                        exclude=exclude, renew_final=renew)
        res = assisted.build_route(inputs)
        count += 1
        where = (need, kind, scope, limits, extras, edits, database, system, exclude, renew)
        assert res == assisted.build_route(dict(inputs)), where
        undecided = need in (None, "otra-cosa") or (need == "renovar" and renew is None)
        assert (res["outcome"] is None) == undecided, where
        assert res["outcome"] in (None, "ruta", "ruta-con-aviso", "recomendacion", "sin-ruta"), where
        stages = res["stages"]
        assert set(stages) <= eighteen and len(stages) <= 3 and assisted.weight_of(stages) <= 8, where
        for i, name in enumerate(stages):
            for group in assisted._ficha(name)["requires"]:
                assert any(g in stages[:i] for g in group), where
        if res["outcome"] in ("ruta", "ruta-con-aviso"):
            assert stages and bool(res["notices"]) == (res["outcome"] == "ruta-con-aviso"), where
            warned = [n for n in res["notices"] if n in (assisted.N_CAMBIOS, assisted.N_APLICA)]
            if res["kind"] == "cambios":
                assert warned == [assisted.N_APLICA if edits else assisted.N_CAMBIOS], where
            else:
                assert warned == [], where
            if "encore-performance" in stages:
                assert assisted.N_MEDIR in res["notices"], where
        else:
            assert stages == [], where
        if res["outcome"] == "recomendacion":
            assert res["recommend"] in routes.ORDER and res["why"], where
        if res["outcome"] == "sin-ruta":
            assert res["why"] in ("faltan-archivos", "sin-ficha", "sin-base", "sin-etapas"), where
        if "encore-dba" in stages:                  # solo si la persona lo pidió y hay una base que revisar
            assert database and (need == "base-de-datos" or "base-de-datos" in extras), where
    assert count == 16 * 5 * 3 * 3 * 4 * 2 * 2 * 2 * 2 * 3
    for need in needs:                              # segundo recorrido: la persona prefiere copiar antes los archivos
        res = assisted.build_route(engine(need=need, copy="esperar"))
        assert (res["outcome"], res["why"], res["stages"]) == ("sin-ruta", "faltan-archivos", [])
    # sin base detectada no hay etapa de base de datos, se pida como necesidad o como algo que se suma
    res = assisted.build_route(engine(need="base-de-datos", database=False))
    assert (res["outcome"], res["why"], res["rule"], res["stages"]) == ("sin-ruta", "sin-base", "P5", [])
    res = assisted.build_route(engine(need="seguridad", extras=["base-de-datos"], database=False))
    assert (res["outcome"], res["stages"], res["notices"]) == ("ruta-con-aviso", ["encore-sereno"], [assisted.N_SINBASE])
    # «recomiéndame» no es pedir un tipo que el trabajo no entrega: no lleva aviso
    res = assisted.build_route(engine(need="seguridad", kind="recomienda"))
    assert (res["outcome"], res["kind"], res["notices"]) == ("ruta", "informe", [])
    # quien no tiene los archivos aquí, o no sabe dónde están, trabaja con la idea y se le avisa
    for tienes in ("sistema-fuera", "no-se"):
        res = assisted.build_route(engine(need="ordenar-idea", has_system=False, tienes=tienes))
        assert (res["stages"], res["notices"]) == (["encore-brainstorm"], [assisted.N_IDEA]), tienes
    assert assisted.build_route(engine(need="ordenar-idea", has_system=False, tienes="idea"))["notices"] == []


@pytest.mark.parametrize("db", [True, False])
def test_security_only_is_a_single_stage_with_and_without_database(tmp_path, db):
    for i, objetivo in enumerate(("tengo código fuente y solo quiero revisar la seguridad",
                                  "saber si mi sistema de ventas es seguro")):
        root = sub(tmp_path, f"claro-{i}", db=db)
        asked = []
        route = interview(root, objetivo, asked)
        assert asked == ["tienes-aqui", "alcance", "exito", "explicacion"]
        assert route["detected"]["database"] is db and route["detected"]["code_files"] > 0
        need = assisted.answer_of(route, "necesitas")
        assert (need["value"], need["source"], need["from"], need["by"]) == ("seguridad", "deducida", "objetivo", "kernel")
        assert assisted.answer_of(route, "extras") is None
        skipped = {s["id"] for s in route["interview"]["skipped"]}
        assert {"resultado", "modo"} <= skipped
        # una ruta nueva trae todos los campos de 2.1
        assert set(route) == set(write_route(tmp_path / "molde", "entrevista"))
        assert (route["n"], route["round"], route["interview"]["base"], route["type"]) == (1, 1, None, "medida")
        assert not (root / "_encore_sdd" / "ruta-a-la-medida.md").exists()       # en la entrevista todavía no hay copia
        res = assisted.do_propose(root, AGENTS_ROOT)
        assert (res["stages"], res["outcome"], res["notices"]) == (["encore-sereno"], "ruta", [])
        assert (res["status"], res["step"], res["version"]) == ("propuesta", "propuesta", 1)
        version = assisted.load(root)["versions"][0]
        assert (version["rule"], version["origin"], version["inputs"]["mode"]) == ("R1", "motor", None)
        assert "| 1 | El Sereno |" in res["text"] and "accept --by human" in res["text"]
        view = assisted.status_view(root, AGENTS_ROOT)
        assert "Propuestas: 1, rechazadas: 0" in view["text"] and "Propuesta 1: El Sereno" in view["text"]
        assert "### Versión 1 · propuesta" in (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8")
        with rejected(1, "ya hay una propuesta esperando respuesta"):                  # T10
            assisted.do_propose(root, AGENTS_ROOT)
        with rejected(1, "la propuesta ya está armada"):                               # T2
            assisted.do_answer(root, AGENTS_ROOT, "explicacion", "detalle")
    # nombrar la base de datos no es pedir que se revise: el kernel no deduce nada y pregunta
    for i, objetivo in enumerate(("revisar la seguridad, pero sin tocar la base de datos",
                                  "solo la seguridad del código, la base de datos ya la revisó otro equipo",
                                  "quiero saber si es seguro; el sistema usa una base de datos MySQL")):
        root = sub(tmp_path, f"nombra-{i}", db=db)
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", objetivo)
        step = assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]
        route = assisted.load(root)
        assert assisted.answer_of(route, "necesitas") is None and assisted.answer_of(route, "extras") is None
        assert step["question"]["id"] == "necesitas"
        assert ("base-de-datos" in [o["value"] for o in step["question"]["options"]]) is db
        route = answer_pending(root, necesitas="seguridad")
        assert assisted.answer_of(route, "extras") is None
        assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-sereno"]


def test_dba_enters_only_if_the_person_asks_and_a_database_exists(tmp_path):
    root = sub(tmp_path, "con-base", db=True)
    route = interview(root, "revisar la seguridad y la base de datos", necesitas="seguridad")
    assert assisted.answer_of(route, "necesitas")["source"] == "persona"       # el kernel no la dedujo: dos familias
    assert assisted.answer_of(route, "extras") is None and stages_now(root) == ["encore-sereno"]
    res = assisted.do_answer(root, AGENTS_ROOT, "extras", "base-de-datos", deduced=True)
    assert res["value"] == ["base-de-datos"]
    route = assisted.load(root)
    built = assisted.preview(route)
    assert (built["stages"], built["rule"]) == (["encore-dba", "encore-sereno"], "R1+")
    understood = assisted.understood_text(route)
    assert "y además la base de datos" in understood
    assert "lo deduje de lo que dijiste: además se revisa la base de datos.\n" in understood
    assert assisted.do_answer(root, AGENTS_ROOT, "extras", "nada")["value"] == []
    assert stages_now(root) == ["encore-sereno"]
    with rejected(2, "no es una respuesta de «extras»"):                            # T28
        assisted.do_answer(root, AGENTS_ROOT, "extras", "una-parte-a-fondo")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "falta la base de datos")
    q = assisted.pending_question(assisted.load(root))
    assert q["id"] == "agregar" and [o["value"] for o in q["options"]] == ["base-de-datos", "nada"]
    answer_pending(root, agregar="base-de-datos")
    res = assisted.do_propose(root, AGENTS_ROOT)
    assert (res["version"], res["stages"]) == (2, ["encore-dba", "encore-sereno"])
    # sin base detectada no se puede sumar, ni a mano ni en la segunda vuelta
    bare = sub(tmp_path, "sin-base")
    interview(bare, "revisar la seguridad y la base de datos", necesitas="seguridad")
    with rejected(2, "no es una respuesta de «extras»"):
        assisted.do_answer(bare, AGENTS_ROOT, "extras", "base-de-datos", deduced=True)
    assisted.do_propose(bare, AGENTS_ROOT)
    redo(bare, "falta la base de datos")
    assert assisted.pending_question(assisted.load(bare))["id"] == "objetivo-mal"


def test_questions_are_skipped_by_their_rule(tmp_path):
    def skipped(route):
        return {s["id"]: s["why"] for s in route["interview"]["skipped"]}

    # sin sistema no se pregunta el alcance
    root, asked = sub(tmp_path, "idea", code=False), []
    route = interview(root, "tengo una idea para un negocio", asked, tienes="idea")
    assert asked == ["tienes", "exito", "explicacion"] and skipped(route)["alcance"] == "todavía no hay sistema"
    # con «arreglar» tampoco: la parte ya es la falla
    root, asked = sub(tmp_path, "arreglar"), []
    route = interview(root, NEUTRAL, asked, necesitas="arreglar")
    assert "alcance" not in asked and "resultado" in asked
    assert skipped(route)["alcance"] == "la parte ya es la falla que hay que arreglar"
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo", deduced=True)
    assert "alcance" not in skipped(assisted.load(root))           # una pregunta con respuesta nunca se anota
    # seguridad entrega una sola cosa, tiene una etapa y ninguna opción de límites la cambia
    root, asked = sub(tmp_path, "seguridad"), []
    route = interview(root, NEUTRAL, asked, necesitas="seguridad")
    assert not {"resultado", "limites", "modo", "algo-mas"} & set(asked)
    assert skipped(route) == {"resultado": "ese trabajo entrega una sola cosa: un informe",
                              "limites": "ninguna opción cambia esta ruta",
                              "algo-mas": "la ruta tiene una o dos etapas", "modo": "la ruta tiene una sola etapa"}
    assert "base-de-datos" not in [v for v, _ in assisted.options_for(route, "necesitas")]
    with_db = sub(tmp_path, "con-base", db=True)
    assisted.do_answer(with_db, AGENTS_ROOT, "objetivo", NEUTRAL)
    step = assisted.do_answer(with_db, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    assert "base-de-datos" in [o["value"] for o in step["question"]["options"]]
    assert "muéstralas como lista numerada" in step["text"] and "\n11. Otra cosa\n" in step["text"]
    # «ordenar» puede entregar tres cosas: se pregunta, y con cambios aparecen los límites que los cuidan
    step = assisted.do_answer(with_db, AGENTS_ROOT, "necesitas", "ordenar")["next"]
    assert step["question"]["id"] == "resultado"
    assert [o["value"] for o in step["question"]["options"]] == ["informe", "plan", "cambios", "recomienda"]
    assisted.do_answer(with_db, AGENTS_ROOT, "resultado", "cambios")
    step = assisted.do_answer(with_db, AGENTS_ROOT, "alcance", "completo")["next"]
    assert step["question"]["id"] == "limites"
    assert [o["value"] for o in step["question"]["options"]] == ["no-tocar", "tecnologia", "nada"]
    asked = []
    route = answer_pending(with_db, asked, limites="no-tocar, tecnologia")
    assert asked == ["limites", "no-tocar-cuales", "exito", "explicacion", "modo"]     # dos etapas: modo sí, algo-mas no
    assert assisted.value_of(route, "limites") == ["no-tocar", "tecnologia"]
    assert skipped(route) == {"algo-mas": "la ruta tiene una o dos etapas"}
    # «entender» completo ofrece la versión corta; una parte son tres etapas y ahí sí va «algo más»
    root, asked = sub(tmp_path, "entender"), []
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "entender")
    step = assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo")["next"]
    assert step["question"]["id"] == "limites" and [o["value"] for o in step["question"]["options"]] == ["corta", "nada"]
    route = answer_pending(root, asked, limites="nada")
    assert "modo" in asked and "algo-mas" not in asked
    root, asked = sub(tmp_path, "parte"), []
    route = interview(root, NEUTRAL, asked, necesitas="entender", alcance="parte")
    assert asked[-2:] == ["algo-mas", "modo"] and "limites" not in asked
    assert skipped(route) == {"resultado": "ese trabajo entrega una sola cosa: un informe",
                              "limites": "ninguna opción cambia esta ruta"}


DEDUCED = [(True, "seguridad", "saber si mi sistema es seguro"),
           (True, "base-de-datos", "revisar las tablas de la base"),
           (True, "entender", "quiero entender qué hace mi sistema"),
           (True, "documentar", "dejar todo documentado"),
           (True, "arreglar", "hay un error al cobrar"),
           (True, "ordenar", "ordenar el código por dentro"),
           (True, "rapido", "que funcione más rápido"),
           (True, "probado", "saber qué tan probado está"),
           (True, "agregar", "agregar un módulo de reportes"),
           (True, "renovar", "migrar a otra tecnología"),
           (False, "ordenar-idea", "tengo una idea para un negocio"),
           (False, "especificar", "dejar escrito qué debe hacer"),
           (False, "construir", "quiero construir una tienda")]


@pytest.mark.parametrize("system,need,phrase", DEDUCED)
def test_kernel_deduces_the_need_only_when_it_is_clear(tmp_path, system, need, phrase):
    assert {n for _, n, _ in DEDUCED} == set(assisted.need_words(True)) | set(assisted.need_words(False))
    assert assisted.deduce_need(phrase, system, True) == need
    assert assisted.deduce_need(phrase.upper(), system, True) == need              # ni mayúsculas ni tildes cambian nada
    assert assisted.deduce_need(assisted.normalize(phrase), system, True) == need
    other = next(p for s, n, p in DEDUCED if s == system and n != need)
    assert assisted.deduce_need(f"{phrase} y {other}", system, True) is None       # dos familias: no queda claro
    assert assisted.deduce_need("comprar pan", system, True) is None
    assert assisted.deduce_need("Revisar la base de datos", True, False) is None
    assert assisted.deduce_need("Revisar la base de datos", True, True) == "base-de-datos"
    assert assisted.deduce_need("revisar la seguridad y la base de datos", True, True) is None
    # por la entrevista: con dos familias la pregunta 3 se hace
    project(tmp_path)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "ordenar el código y arreglar un error")
    step = assisted.do_answer(tmp_path, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    assert step["question"]["id"] == "necesitas" and step["question"]["form"] is None
    assert assisted.answer_of(assisted.load(tmp_path), "necesitas") is None


# Palabras del negocio que se parecen a una necesidad: ante la duda no se deduce y se hace la pregunta 3.
NOT_DEDUCED = ["mi sistema de seguros está desactualizado", "tengo una tienda de lentes de sol",
               "sistema de pruebas de laboratorio", "sistema de gestión de riesgos financieros",
               "hackathon de la empresa", "esquema de precios", "no sé qué hace falta",
               "trabajo en una corredora de seguros", "quiero estar seguro de que calcula bien los sueldos",
               # palabras comunes de un negocio que antes decidían solas (segunda revisión)
               "tengo un sistema de documentos tributarios y quiero mejorarlo",
               "necesito ayuda con el sistema de mi local de comida rápida",
               "trabajo en una empresa de seguridad y este es el sistema de turnos de los guardias",
               "sistema para medir el rendimiento de los vendedores",
               "sistema de registro de fallas de las máquinas de la planta",
               "sistema para ordenar los pedidos de la bodega",
               "sistema de control de demoras de los camiones",
               "quiero revisar el sistema de la tienda de ropa, la parte de los probadores",
               # la palabra calza entera, o como comienzo si lleva *: nunca dentro de otra palabra
               "hay inseguridad en el barrio y quiero cámaras", "quiero reordenar la bodega",
               "necesito seguridades para mi equipo", "sistema de gestión de talentos de la empresa",
               "sistema para saber si un crédito fue aprobado", "sistema para una tienda de disfraces de terror"]
NOT_DEDUCED_IDEA = ["busco el local ideal para mi negocio", "quiero recrear la receta de mi abuela"]     # sin sistema
STILL_DEDUCED = [(True, "seguridad", "tengo código fuente y solo quiero revisar la seguridad"),
                 (True, "seguridad", "saber si mi sistema de ventas es seguro"),
                 (True, "seguridad", "quiero saber si es segura mi aplicación"),
                 (True, "seguridad", "revisar vulnerabilidades"),
                 (True, "seguridad", "me hackearon la página"),
                 (True, "rapido", "el sistema está muy lento"),
                 (True, "rapido", "que funcione más rápido"),
                 (True, "arreglar", "arreglar un error al pagar"),
                 (True, "arreglar", "se cae al guardar"),
                 (True, "entender", "quiero entender qué hace este sistema"),
                 (True, "base-de-datos", "revisar la base de datos"),
                 (True, "probado", "saber qué tan probado está"),
                 (True, "ordenar", "ordenar el código"),
                 (False, "ordenar-idea", "tengo una idea y quiero aclararla")]


@pytest.mark.parametrize("phrase", NOT_DEDUCED)
def test_business_words_do_not_decide_the_need(tmp_path, phrase):
    for text in (phrase, phrase.upper(), assisted.normalize(phrase)):
        for database in (True, False):
            assert assisted.deduce_need(text, True, database) is None
    # por la entrevista: la pregunta 3 se hace, y nada queda anotado como deducido
    project(tmp_path, db=True)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", phrase)
    step = assisted.do_answer(tmp_path, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    assert step["question"]["id"] == "necesitas" and step["question"]["form"] is None
    assert assisted.answer_of(assisted.load(tmp_path), "necesitas") is None


@pytest.mark.parametrize("phrase", NOT_DEDUCED_IDEA)
def test_words_inside_other_words_do_not_decide_the_need_without_a_system(phrase):
    for text in (phrase, phrase.upper(), assisted.normalize(phrase)):
        for database in (True, False):
            assert assisted.deduce_need(text, False, database) is None


@pytest.mark.parametrize("system, need, phrase", STILL_DEDUCED)
def test_clear_words_still_decide_the_need(system, need, phrase):
    for text in (phrase, phrase.upper(), assisted.normalize(phrase)):
        assert assisted.deduce_need(text, system, True) == need


def test_short_version_drops_the_optional_stage(tmp_path):
    root = sub(tmp_path, "completo")
    route = interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assert assisted.preview(route)["stages"] == ["encore-scout", "encore-extract-soul"]
    assert assisted.preview(route)["optional"] == ["encore-scout"]
    assisted.do_answer(root, AGENTS_ROOT, "limites", "corta")
    assert stages_now(root) == ["encore-extract-soul"]
    assert "Va la versión corta." in assisted.understood_text(answer_pending(root))
    part = sub(tmp_path, "parte")
    route = interview(part, "quiero entender qué hace mi sistema", alcance="parte")
    built = assisted.preview(route)
    assert built["stages"] == ["encore-scout", "encore-archaeologist", "encore-detective"] and built["optional"] == []
    assert [v for v, _ in assisted.options_for(route, "limites")] == ["nada"]
    # segunda vuelta: «es más de lo que necesito» pide la versión corta; en la vuelta siguiente, «es menos» la quita
    root = sub(tmp_path, "vueltas")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    step = redo(root, "es mucho")["next"]
    assert [v for v, _ in assisted.options_for(assisted.load(root), "tamano")] == ["mas", "bien"]
    # la pregunta ofrece solo lo que se puede responder: aquí la ruta no puede crecer, y no se pregunta por «menos»
    assert (step["question"]["id"], step["question"]["text"]) == ("tamano", "¿Es más de lo que necesitas?")
    assert "\n<<<\n¿Es más de lo que necesitas?\n 1. Es más de lo que necesito\n 2. El tamaño está bien\n>>>\n" in step["text"]
    with rejected(2, "'menos' no es una respuesta de «tamano». Vale: mas, bien"):
        assisted.do_answer(root, AGENTS_ROOT, "tamano", "menos")
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "mas")
    assert assisted.value_of(assisted.load(root), "limites") == ["corta"]
    assert assisted.load(root)["interview"]["followups"][0]["question"] == "¿Es más de lo que necesitas?"
    answer_pending(root)
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-extract-soul"]
    step = redo(root, "ahora es poco")["next"]
    assert [v for v, _ in assisted.options_for(assisted.load(root), "tamano")] == ["menos", "bien"]
    assert (step["question"]["id"], step["question"]["text"]) == ("tamano", "¿Le falta algo?")
    whole = assisted.FOLLOWUPS["tamano"]["text"]                     # con las dos a la vista, la pregunta completa
    assert assisted.followup_text("tamano", ["mas", "menos", "bien"]) == whole == "¿Es más de lo que necesitas, o menos?"
    assert assisted.followup_text("tamano", ["bien"]) == whole
    assert assisted.followup_text("quitar", ["mas", "nada"]) == assisted.FOLLOWUPS["quitar"]["text"]
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "menos")
    assert assisted.value_of(assisted.load(root), "limites") == ["nada"]
    assert stages_now(root) == ["encore-scout", "encore-extract-soul"]


def test_cap_of_three_stages_and_eight_agents(monkeypatch):
    monkeypatch.setitem(assisted.ADDABLE, "entender", (("seguridad", "La seguridad", "encore-sereno"),))
    res = assisted.build_route(engine(need="entender", scope="parte", part="los cobros", extras=["seguridad"]))
    assert res["stages"] == ["encore-scout", "encore-archaeologist", "encore-detective"]
    assert res["outcome"] == "ruta-con-aviso" and res["rule"] == "R6"
    assert res["notices"] == ["no cabe El Sereno: una ruta lleva hasta 3 etapas y 8 agentes"]
    fits = assisted.build_route(engine(need="entender", scope="completo", extras=["seguridad"]))
    assert fits["stages"] == ["encore-scout", "encore-extract-soul", "encore-sereno"] and fits["rule"] == "R5+"
    _, reasons = assisted.check_stages(["encore-brainstorm", "encore-greenfield"], AGENTS_ROOT, has_system=False)
    assert reasons == ["son 11 agentes en total y el tope es 8"]
    _, reasons = assisted.check_stages(["encore-scout", "encore-extract-soul", "encore-sereno", "encore-refactor"],
                                       AGENTS_ROOT)
    assert reasons == ["son 4 etapas y una ruta lleva hasta 3"]
    assert assisted.weight_of(["encore-brainstorm"]) == 6 and assisted.weight_of(["encore-greenfield"]) == 5
    assert assisted.weight_of(["encore-refactor", assisted.POR_DEFINIR]) == 2
    just = ["encore-scout", "encore-extract-soul", "encore-brainstorm"]          # pesa justo el tope: cabe
    assert assisted.weight_of(just) == assisted.MAX_WEIGHT == 8
    assert assisted.check_stages(just, AGENTS_ROOT) == (just, [])


def test_removing_a_stage_removes_what_depends_on_it(tmp_path):
    part = {"need": "entender", "scope": "parte", "part": "los cobros"}
    res = assisted.build_route(engine(exclude=["encore-detective"], **part))
    assert (res["stages"], res["notices"]) == (["encore-scout", "encore-archaeologist"], [])
    res = assisted.build_route(engine(exclude=["encore-archaeologist"], **part))
    assert res["stages"] == ["encore-scout"] and res["outcome"] == "ruta-con-aviso"
    assert res["notices"] == ["también salió El Sabueso: necesita el trabajo de la etapa que quitaste"]
    res = assisted.build_route(engine(exclude=["encore-scout"], **part))
    assert (res["outcome"], res["why"], res["stages"]) == ("sin-ruta", "sin-etapas", [])
    res = assisted.build_route(engine(need="ordenar", kind="cambios", exclude=["encore-refactor"]))
    assert (res["why"], res["stages"]) == ("sin-etapas", [])
    assert "también salió El especialista que indique el inventario: necesita el trabajo" in " ".join(res["notices"])
    # por la entrevista: quitar El Sapo deja la ruta sin etapas, y `next` dice qué se puede cambiar
    project(tmp_path)
    interview(tmp_path, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(tmp_path, AGENTS_ROOT)
    redo(tmp_path, "no quiero el reconocimiento")
    assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "encore-scout")
    route = answer_pending(tmp_path)
    assert route["status"] == "entrevista" and assisted.value_of(route, "excluir") == ["encore-scout"]
    step = assisted.next_step(tmp_path, AGENTS_ROOT)
    assert (step["step"], step["form"], step["version"]) == ("sin-cambio", "sin-etapas", None)
    assert "Con lo que quitaste no me queda ninguna etapa." in step["text"]
    topics = {t["topic"]: t["values"] for t in step["topics"]}
    assert topics["quitar"] == ["encore-archaeologist", "encore-detective", "nada"]
    assert topics["alcance"] == ["completo"] and "objetivo" in topics
    with rejected(1, "con esas respuestas no queda ninguna etapa"):               # T33
        assisted.do_propose(tmp_path, AGENTS_ROOT)
    step = assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "nada")["next"]
    assert step["question"]["id"] == "modo"         # sin etapas el modo se había borrado: se pregunta de nuevo
    answer_pending(tmp_path)
    assert assisted.next_step(tmp_path, AGENTS_ROOT)["step"] == "sin-cambio"      # ahora sale igual a la rechazada
    assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "encore-detective")
    answer_pending(tmp_path)
    assert assisted.next_step(tmp_path, AGENTS_ROOT)["step"] == "entendido"
    assert assisted.do_propose(tmp_path, AGENTS_ROOT)["stages"] == ["encore-scout", "encore-archaeologist"]


# ------------------------------------------------------------------ paquete B: entrevista
def test_what_you_have_is_proposed_from_facts(tmp_path):
    root = sub(tmp_path, "con-codigo")
    step = assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")["next"]
    assert (step["step"], step["question"]["id"], step["question"]["num"]) == ("pregunta", "tienes-aqui", 2)
    res = assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)
    saved = assisted.answer_of(assisted.load(root), "tienes")
    assert (saved["source"], saved["from"], saved["by"]) == ("deducida", "objetivo", "agente")
    assert res["next"]["question"]["id"] == "alcance"                # `tienes-aqui` ya no se hace
    route = answer_pending(root)
    assert assisted.answer_of(route, "tienes-aqui") is None
    assert ("lo deduje de lo que dijiste: tienes un sistema en esta carpeta; necesitas revisar si es seguro.\n"
            in assisted.understood_text(route))
    with rejected(2, "de «tienes» solo se deduce sistema-aqui"):                    # T31
        assisted.do_answer(root, AGENTS_ROOT, "tienes", "idea", deduced=True)
    # una carpeta que solo tiene documentos: no hay sistema que proponer
    bare = sub(tmp_path, "sin-codigo", code=False)
    (bare / "docs").mkdir()
    (bare / "docs" / "nota.txt").write_text("apuntes de la reunión\n", encoding="utf-8")
    step = assisted.do_answer(bare, AGENTS_ROOT, "objetivo", "saber si es seguro")["next"]
    assert step["question"]["id"] == "tienes"
    assert [o["value"] for o in step["question"]["options"]] == ["sistema-aqui", "sistema-fuera", "idea", "documentos",
                                                                 "no-se"]
    assert "Puedes responder con el número o con tus palabras." in step["text"]
    for deduced in (False, True):
        with rejected(1, "no encontré archivos de programa en esta carpeta"):       # T32
            assisted.do_answer(bare, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=deduced)
    with rejected(2, "de «tienes» solo se deduce sistema-aqui"):
        assisted.do_answer(bare, AGENTS_ROOT, "tienes", "idea", deduced=True)
    assert assisted.answer_of(assisted.load(bare), "tienes") is None
    assert assisted.do_answer(bare, AGENTS_ROOT, "tienes", "5")["value"] == "no-se"     # vale el número de la opción


def test_deduced_answers_are_marked_and_shown(tmp_path):
    project(tmp_path)
    with rejected(2, "«objetivo» no se deduce: la responde la persona"):            # T31, antes de abrir nada
        assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro", deduced=True)
    assert not route_file(tmp_path).exists()
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro")
    with rejected(1, "la pregunta «explicacion» no toca ahora. La que toca es «tienes-aqui»"):      # T29
        assisted.do_answer(tmp_path, AGENTS_ROOT, "explicacion", "simple", deduced=True)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "tienes-aqui", "si")
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "explicacion", "En simple", deduced=True)
    assert res["value"] == "simple" and res["text"].startswith("✓ explicacion: En simple\n\nRUTA A LA MEDIDA · ")
    saved = assisted.answer_of(assisted.load(tmp_path), "explicacion")
    assert (saved["source"], saved["from"], saved["by"], saved["signed"]) == ("deducida", "objetivo", "agente", None)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "exito-texto", "que no me roben", deduced=True)
    route = answer_pending(tmp_path)
    assert assisted.value_of(route, "exito") == "otro"
    lines = assisted.understood_text(route).splitlines()
    assert lines[0] == "Esto entendí:" and [line[:2] for line in lines[1:4]] == ["1.", "2.", "3."]
    assert lines[1] == "1. Pediste: «saber si es seguro»."
    assert lines[2] == "2. Tienes un sistema en esta carpeta y necesitas revisar si es seguro. Recibes un informe."
    assert lines[3] == "3. Cómo vas a saber que quedó bien: «que no me roben»."
    assert lines[4] == ("No te pregunté esto, lo deduje de lo que dijiste: necesitas revisar si es seguro; vas a saber "
                        "que quedó bien así: «que no me roben»; te lo explico en simple.")
    assert lines[5] == "¿Está bien así, o cambio algo?"
    step = assisted.next_step(tmp_path, AGENTS_ROOT)
    assert step["step"] == "entendido" and assisted.understood_text(route) in step["text"]
    assert step["preview"]["stages"] == ["encore-sereno"] and step["inputs"]["need"] == "seguridad"
    for qid, value in (("modo", "seguidas"), ("objetivo", "otra cosa"), ("exito", "si"), ("algo-mas", "nada")):
        with rejected(2, f"«{qid}» no se deduce"):
            assisted.do_answer(tmp_path, AGENTS_ROOT, qid, value, deduced=True)
    with rejected(2, "no existe la pregunta 'color'"):                              # T27
        assisted.do_answer(tmp_path, AGENTS_ROOT, "color", "azul")
    with rejected(2, "falta la respuesta: encorelab medida answer alcance <valor>"):  # T30
        assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance", "  ")
    with rejected(2, "'mitad' no es una respuesta de «alcance». Vale: completo, parte"):     # T28
        assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance", "mitad")


def test_reanswering_clears_what_depends_on_it(tmp_path):
    project(tmp_path)
    route = interview(tmp_path, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    before = {a["id"] for a in route["interview"]["answers"]}
    assert {"resultado", "alcance", "limites", "exito", "explicacion", "modo"} <= before
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "necesitas", "entender")
    assert res["cleared"] == ["resultado", "alcance", "limites", "exito"]
    # se nombra todo lo que se borró: «entender» entrega una sola cosa y `resultado` no se pregunta de nuevo, pero su
    # respuesta también dejó de valer
    assert ("  Dejaron de valer estas respuestas, porque dependían de esta: resultado, alcance, limites, exito."
            in res["text"].splitlines())
    route = assisted.load(tmp_path)
    after = {a["id"] for a in route["interview"]["answers"]}
    assert after == {"objetivo", "tienes-aqui", "tienes", "necesitas", "explicacion", "modo"}
    assert assisted.value_of(route, "objetivo") == NEUTRAL and res["next"]["question"]["id"] == "alcance"
    # corregir el objetivo solo borra lo que se había deducido
    assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance", "completo", deduced=True)
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "quiero entenderlo de punta a cabo")
    assert res["cleared"] == ["alcance"] and assisted.value_of(assisted.load(tmp_path), "necesitas") == "entender"


@pytest.mark.parametrize("need,more,expected", [
    ("documentar", {}, "forge"), ("agregar", {}, "mejora"), ("construir", {}, "nuevo"),
    ("renovar", {"renovar_final": "mismo"}, "evoluciona"),
    ("renovar", {"renovar_final": "otro", "renovar_igual": "no"}, "rebuild"),
    ("renovar", {"renovar_final": "otro", "renovar_igual": "si"}, "shift")])
def test_recommendations_go_to_one_of_the_six(tmp_path, need, more, expected):
    code = need != "construir"                      # «construirlo» solo se ofrece cuando todavía no hay sistema
    project(tmp_path, code=code)
    asked = []
    route = interview(tmp_path, "necesito ayuda con esto", asked, necesitas=need, **({} if code else {"tienes": "idea"}), **more)
    assert asked == [("tienes-aqui" if code else "tienes"), "necesitas", *(k.replace("_", "-") for k in more)]
    assert (route["status"], route["outcome"], route["finished_at"] is not None) == ("terminada", "recomendacion", True)
    assert route["recommendation"] == {"route": expected, "why": route["recommendation"]["why"],
                                       "command": routes.start_command(expected)}
    assert route["events"][-1] == {"at": route["events"][-1]["at"], "type": "recommended", "route": expected}
    step = assisted.next_step(tmp_path, AGENTS_ROOT)            # `next` lo repite mientras esa ruta sea la última
    assert (step["status"], step["step"]) == ("terminada", "recomendacion")
    assert step["text"].startswith("RUTA A LA MEDIDA · te conviene una de las seis rutas\n")
    assert f"Te recomiendo la ruta «{expected}»: {routes.SCENARIOS[expected]['title']}. " in step["text"]
    # quinta corrección: el comando del detalle lo corre el agente; a la persona se le dice que puede pedirlo
    assert f"Si pide el detalle de esa ruta, se lo muestras con: encorelab rutas {expected}\n" in step["text"]
    assert pasted(step["text"])[0].endswith(". Si quieres ver el detalle de esa ruta, pídemelo.")
    why = assisted.PLAIN_WHY[expected]                          # el motivo va en simple, no con las palabras del oficio
    block = plain(pasted(step["text"]))
    assert f"«{expected}»: {routes.SCENARIOS[expected]['title']}. {why[:1].upper()}{why[1:]}.\nSe empieza con " in block
    assert set(assisted.PLAIN_WHY) == set(routes.ORDER) and plain(list(assisted.PLAIN_WHY.values()))
    info = assisted.resume_info(tmp_path, StateMachine(tmp_path).state)          # quien retoma también lo lee
    assert info == {"open": False, "status": "terminada", "label": "terminada", "lines": [
        f"La ruta a tu medida terminó con una recomendación: la ruta «{expected}» ({why}). Si estás de acuerdo, el "
        "ciclo se empieza con esa ruta."]}
    plain(info["lines"])
    assert "Terminó con una recomendación: la ruta «" + expected in assisted.status_view(tmp_path, AGENTS_ROOT)["text"]
    with rejected(1, "esa ruta ya terminó. Para armar otra: encorelab medida answer objetivo"):     # T4
        assisted.do_answer(tmp_path, AGENTS_ROOT, "necesitas", "seguridad")
    with rejected(1, "no hay una entrevista abierta"):                                              # T5
        assisted.do_propose(tmp_path, AGENTS_ROOT)
    assert StateMachine(tmp_path).advance() == "preflight"      # una ruta terminada así no bloquea el ciclo
    # otra ruta empieza con el objetivo: la anterior se archiva entera
    StateMachine(tmp_path).set_mode("paso")
    project(tmp_path, code=code)
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro")
    archived = json.loads((tmp_path / ENCORE_DIR / "assisted" / "01.json").read_text(encoding="utf-8"))
    assert (archived["status"], archived["recommendation"]["route"]) == ("terminada", expected)
    assert (assisted.load(tmp_path)["n"], res["status"]) == (2, "entrevista")
    assert sorted(p.name for p in (tmp_path / ENCORE_DIR).iterdir() if p.is_file()) == [
        "assisted-route.json", "config.json", "setup.json", "state.json"]          # ni temporales ni candado


def test_deduced_need_is_confirmed_before_closing(tmp_path):
    root = sub(tmp_path, "kernel")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero dejar documentado mi sistema")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    route = assisted.load(root)
    need = assisted.answer_of(route, "necesitas")
    assert (need["value"], need["source"], need["by"]) == ("documentar", "deducida", "kernel")
    assert (route["status"], route["recommendation"], route["outcome"]) == ("entrevista", None, None)
    q = step["question"]
    assert (q["id"], q["form"], q["num"]) == ("necesitas", "confirmar", 3)
    assert q["text"] == "Por lo que me cuentas, quieres: «Dejarlo documentado». ¿Es eso?"
    assert "\n<<<\nPor lo que me cuentas, quieres: «Dejarlo documentado». ¿Es eso?\n>>>\n" in step["text"]
    assert "si dice que sí: encorelab medida answer necesitas documentar. Si dice que no" in step["text"]
    with rejected(2, "«necesitas» no se deduce"):                                   # T31: que nada sirve lo dice ella
        assisted.do_answer(root, AGENTS_ROOT, "necesitas", "ninguna", deduced=True)
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "documentar")
    route = assisted.load(root)
    assert (res["final"], route["status"], route["recommendation"]["route"]) == ("recomendacion", "terminada", "forge")
    assert assisted.answer_of(route, "necesitas")["source"] == "persona"
    assert res["text"].startswith("✓ necesitas: Dejarlo documentado\n\nRUTA A LA MEDIDA · te conviene una de las seis")
    # lo mismo si la dedujo el agente; y si la persona elige otra, la entrevista sigue
    root = sub(tmp_path, "agente")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    step = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "documentar", deduced=True)["next"]
    assert assisted.load(root)["status"] == "entrevista" and step["question"]["form"] == "confirmar"
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "seguridad")
    assert (res["final"], res["status"], res["next"]["question"]["id"]) == (None, "entrevista", "alcance")
    # una necesidad deducida que sí arma ruta no pide confirmación aparte: se muestra en «Esto entendí»
    root = sub(tmp_path, "arma-ruta")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    assert (step["question"]["id"], step["question"]["form"]) == ("alcance", None)
    # «renovarlo» deducido: se confirma y después van sus dos preguntas, sin cerrar antes de la segunda
    root = sub(tmp_path, "renovar")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero modernizar mi sistema")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]
    assert step["question"]["form"] == "confirmar"
    step = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "renovar")["next"]
    assert step["question"]["id"] == "renovar-final"
    assert [o["label"] for o in step["question"]["options"]] == [dict(routes.WANTS)["mismo"], dict(routes.WANTS)["otro"]]
    res = assisted.do_answer(root, AGENTS_ROOT, "renovar-final", "otro")
    assert (res["final"], res["next"]["question"]["id"]) == (None, "renovar-igual")
    assert assisted.do_answer(root, AGENTS_ROOT, "renovar-igual", "si")["final"] == "recomendacion"


def test_other_thing_ends_without_route_when_nothing_fits(tmp_path):
    project(tmp_path)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(tmp_path, AGENTS_ROOT, "tienes-aqui", "si")
    with rejected(2, "'ninguna' no es una respuesta de «necesitas»"):               # solo vale después de «otra cosa»
        assisted.do_answer(tmp_path, AGENTS_ROOT, "necesitas", "ninguna")
    step = assisted.do_answer(tmp_path, AGENTS_ROOT, "necesitas", "Otra cosa")["next"]
    q = step["question"]
    assert (step["step"], q["id"], q["form"], q["num"]) == ("pregunta", "necesitas", "otra-cosa", 3)
    assert "la persona eligió «Otra cosa». Lee su objetivo («que mi equipo aprenda a usar el sistema»)" in step["text"]
    assert "OPCIONES: entender = Entender qué hace · " in step["text"] and "otra-cosa = " not in step["text"]
    assert "Si ninguna le sirve: encorelab medida answer necesitas ninguna" in step["text"]
    assert assisted.load(tmp_path)["status"] == "entrevista"
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "necesitas", "ninguna")
    route = assisted.load(tmp_path)
    assert (res["final"], route["status"], route["outcome"], route["no_route"]["why"]) == (
        "sin-ruta", "terminada", "sin-ruta", "sin-ficha")
    assert route["no_route"]["text"].startswith("Para esto todavía no tengo una ruta.")
    assert "RUTA A LA MEDIDA · todavía no tengo una ruta" in res["text"] and route["no_route"]["text"] in res["text"]
    step = assisted.next_step(tmp_path, AGENTS_ROOT)
    assert (step["step"], step["no_route"]) == ("sin-ruta", route["no_route"])
    assert "Terminó sin ruta: Para esto todavía no tengo una ruta." in assisted.status_view(tmp_path, AGENTS_ROOT)["text"]
    # si una de la lista sí le sirve, la entrevista sigue
    other = sub(tmp_path, "le-sirve")
    assisted.do_answer(other, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(other, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(other, AGENTS_ROOT, "necesitas", "otra-cosa")
    res = assisted.do_answer(other, AGENTS_ROOT, "necesitas", "entender")
    assert (res["final"], res["next"]["question"]["id"]) == (None, "alcance")


def test_system_not_in_folder_offers_the_idea_or_waits(tmp_path):
    root = sub(tmp_path, "idea", code=False)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "mejorar el sistema de la bodega")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")["next"]
    assert (step["question"]["id"], step["question"]["num"]) == ("copiar", 2)
    assisted.do_answer(root, AGENTS_ROOT, "copiar", "ordenar-idea")
    route = answer_pending(root)
    need = assisted.answer_of(route, "necesitas")
    assert (need["value"], need["source"], need["from"], need["by"]) == ("ordenar-idea", "deducida", "regla", "kernel")
    res = assisted.do_propose(root, AGENTS_ROOT)
    assert (res["stages"], res["outcome"]) == (["encore-brainstorm"], "ruta-con-aviso")
    assert res["notices"] == ["trabajo con tu idea, no con el sistema: sus archivos no están en esta carpeta"]
    assert "Aviso: trabajo con tu idea, no con el sistema" in assisted.render_proposal(assisted.load(root))
    # si prefiere copiar antes los archivos, la ruta termina ahí y dice qué hacer
    root = sub(tmp_path, "esperar", code=False)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "mejorar el sistema de la bodega")
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "no-se")
    res = assisted.do_answer(root, AGENTS_ROOT, "copiar", "esperar")
    route = assisted.load(root)
    assert (res["final"], route["status"], route["no_route"]["why"]) == ("sin-ruta", "terminada", "faltan-archivos")
    assert "necesito los archivos de tu sistema en esta carpeta" in res["text"]
    # tener documentos se trata como tener una idea
    stages = {}
    for tienes in ("idea", "documentos"):
        root = sub(tmp_path, tienes + "-sola", code=False)
        route = interview(root, "tengo una idea para una tienda", tienes=tienes)
        assert [v for v, _ in assisted.options_for(route, "necesitas")] == ["ordenar-idea", "especificar", "construir",
                                                                            "otra-cosa"]
        res = assisted.do_propose(root, AGENTS_ROOT)
        stages[tienes] = (res["stages"], res["outcome"], res["notices"])
    assert stages["idea"] == stages["documentos"] == (["encore-brainstorm"], "ruta", [])


# ------------------------------------------------------------------ paquete B: rehacer, huella y secuencia a mano
def test_redo_without_changes_never_ends_in_a_dead_end(tmp_path):
    root = sub(tmp_path, "seguridad")
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    with rejected(2, "falta el motivo"):                                            # T24
        assisted.do_redo(root, AGENTS_ROOT, "  ", "human", "asistente")
    with rejected(2, "pedir otra propuesta es solo de la persona (--by human)"):
        assisted.do_redo(root, AGENTS_ROOT, "no me convence", "encore-scout", "asistente")
    res = redo(root)
    route = assisted.load(root)
    assert (res["status"], res["round"], res["version"], route["round"]) == ("entrevista", 2, 1, 2)
    assert res["text"].startswith("✓ versión 1 rechazada: «no me convence»\n\nRUTA A LA MEDIDA · segunda vuelta, pregunta 1 de 1")
    version = route["versions"][0]
    assert (version["status"], version["reason"], version["rejected_by"], version["rejected_via"]) == (
        "rechazada", "no me convence", "human", "asistente")
    assert route["interview"]["base"]["round"] == 2 and set(route["interview"]["base"]["answers"]) == set(assisted.FOLLOWUP_KEYS)
    q = assisted.pending_question(route)            # de la segunda vuelta solo queda la que se hace siempre
    assert (q["id"], q["num"], q["i"], q["k"]) == ("objetivo-mal", None, 1, 1)
    with rejected(1, "todavía no hay una propuesta"):                               # T12: ya volvió a `entrevista`
        redo(root)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "no")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["form"], step["version"]) == ("sin-cambio", "igual", 1)
    assert "Con lo que me dices, la ruta me sale igual a la que no te sirvió." in step["text"]
    assert [t["topic"] for t in step["topics"]] == ["mismas", "alcance", "objetivo"]
    assert pasted(step["text"])[0].splitlines()[1:] == [
        "¿Qué hacemos? Estas son las salidas:",
        "1. La dejo con las mismas etapas, y los agentes trabajan tomando en cuenta lo que pediste: «no me convence».",
        "2. Cambiamos algo. Puedo: ver solo una parte, partir de nuevo desde lo que quieres lograr o armarla con otro "
        "equipo.",
        "3. La dejamos."]
    for command in ("  encorelab medida answer mismas si\n",
                    "  encorelab medida answer alcance parte\n", "encorelab medida propose --stages <agente,agente>",
                    "  encorelab medida answer objetivo \"<lo que quiere lograr, dicho de nuevo>\"",
                    "  Agentes que pueden ser etapa: " + ", ".join(assisted.ORDER18),
                    "  Para dejarla: encorelab medida leave --by human"):
        assert command in step["text"]
    assert "<parte>" not in step["text"]            # un valor solo va tal cual: los corchetes son para elegir entre varios
    with rejected(1, "esta propuesta es igual a la versión 1, que la persona rechazó"):       # T7
        assisted.do_propose(root, AGENTS_ROOT)
    assert len(assisted.load(root)["versions"]) == 1
    # un cambio de los que ofrece el paso: ahora sí hay algo nuevo que proponer
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "entendido"
    res = assisted.do_propose(root, AGENTS_ROOT)
    fp = assisted.load(root)["versions"][1]["inputs"]
    assert (res["version"], res["stages"], fp["scope"], fp["part"]) == (2, ["encore-sereno"], "parte", "los cobros")
    # «entender» completo: solo se ofrece lo que cambia algo
    root = sub(tmp_path, "entender")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    route = assisted.load(root)
    assert [v for v, _ in assisted.options_for(route, "tamano")] == ["mas", "bien"]
    assert assisted.options_for(route, "quitar") == [("encore-scout", "La etapa 1: el reconocimiento general"),
                                                     ("encore-extract-soul", "La etapa 2: la esencia del sistema"),
                                                     ("nada", "No, nada")]
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "mas")
    route = assisted.load(root)
    assert [v for v, _ in assisted.options_for(route, "quitar")] == ["encore-extract-soul", "nada"]
    q = assisted.pending_question(route)
    assert (q["id"], q["i"], q["k"]) == ("quitar", 2, 3)


def test_second_round_answers_are_replayed_not_piled_up(tmp_path):
    project(tmp_path)
    interview(tmp_path, NEUTRAL, necesitas="entender", alcance="parte")
    three = ["encore-scout", "encore-archaeologist", "encore-detective"]
    with rejected(1, "la pregunta «quitar» no toca ahora"):                         # T29: en la primera vuelta no existe
        assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "nada")
    assert assisted.do_propose(tmp_path, AGENTS_ROOT)["stages"] == three
    redo(tmp_path)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "encore-detective")
    route = assisted.load(tmp_path)
    assert assisted.value_of(route, "excluir") == ["encore-detective"] and stages_now(tmp_path) == three[:2]
    assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "nada")
    route = assisted.load(tmp_path)
    assert assisted.answer_of(route, "excluir") is None and stages_now(tmp_path) == three
    mine = [f for f in route["interview"]["followups"] if f["topic"] == "quitar"]
    assert len(mine) == 1 and (mine[0]["round"], mine[0]["value"], mine[0]["source"]) == (2, "nada", "persona")
    # lo que la persona responde directamente en la vuelta manda sobre la copia y sobrevive a otro recálculo
    assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance-parte", "la facturación")
    assert assisted.load(tmp_path)["interview"]["base"]["answers"]["alcance-parte"]["value"] == "la facturación"
    assisted.do_answer(tmp_path, AGENTS_ROOT, "quitar", "encore-archaeologist", deduced=True)
    route = assisted.load(tmp_path)
    assert assisted.value_of(route, "alcance-parte") == "la facturación" and stages_now(tmp_path) == ["encore-scout"]
    assert [f["source"] for f in route["interview"]["followups"]] == ["deducida"]
    # «entendiste mal»: se parte de nuevo desde el objetivo y la vuelta queda cerrada
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo-mal", "si")
    route = assisted.load(tmp_path)
    assert route["interview"]["base"] is None and (route["round"], route["status"]) == (2, "entrevista")
    assert {a["id"] for a in route["interview"]["answers"]} == {"tienes-aqui", "tienes", "explicacion"}
    assert (res["next"]["question"]["id"], res["next"]["question"]["num"]) == ("objetivo", 1)
    assert "--by human" not in res["next"]["text"]                 # corregir el objetivo nunca exige firma
    for topic, value in (("quitar", "nada"), ("tamano", "bien"), ("objetivo-mal", "no")):
        with rejected(1, f"la pregunta «{topic}» no toca ahora. La que toca es «objetivo»"):
            assisted.do_answer(tmp_path, AGENTS_ROOT, topic, value)


def test_manual_sequence_is_checked_in_simple_words(tmp_path):
    project(tmp_path)
    interview(tmp_path, "saber si es seguro")
    with rejected(1, "--stages solo vale después de que la persona rechazó una propuesta"):       # T8
        assisted.do_propose(tmp_path, AGENTS_ROOT, ["encore-scout"])
    assisted.do_propose(tmp_path, AGENTS_ROOT)
    redo(tmp_path)
    with rejected(1, "falta responder la pregunta «objetivo-mal»"):                 # T6: la entrevista está incompleta
        assisted.do_propose(tmp_path, AGENTS_ROOT, ["encore-scout"])
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo-mal", "no")
    before = route_file(tmp_path).read_bytes()
    wrong = [(["no-existe"], "no existe el agente no-existe"),
             (["encore-writer"], "encore-writer todavía no tiene ruta en esta versión: es de la ruta forge"),
             (["encore-framer"], "encore-framer no puede ser una etapa por sí solo: lo conduce encore-brainstorm"),
             (["encore-refactor", "por-definir"], "por-definir no se pide a mano"),
             (["encore-archaeologist"], "encore-archaeologist necesita que antes vaya encore-scout"),
             (["encore-scout", "encore-archaeologist"], "encore-archaeologist trabaja sobre una parte"),
             (["encore-scout", "encore-scout"], "encore-scout aparece dos veces"),
             (["encore-brainstorm", "encore-framer"], "encore-framer ya va dentro de la etapa de encore-brainstorm"),
             (["encore-greenfield"], "encore-greenfield parte de una idea, no de un sistema que ya existe"),
             (["encore-dba"], "encore-dba necesita una base de datos y no encontré ninguna"),
             ([], "falta la secuencia: --stages <agente,agente>")]
    for names, reason in wrong:
        with rejected(2, "esa secuencia no sirve:\n  - ", reason) as info:           # T9
            assisted.do_propose(tmp_path, AGENTS_ROOT, names)
        assert any(reason in r for r in info.value.data["reasons"])
        assert info.value.message.splitlines()[-1] == assisted.STAGE_AGENTS         # y dice cuáles sí pueden serlo
        with rejected(2, reason):                   # `check --stages` dice lo mismo y tampoco guarda
            assisted.do_check(tmp_path, AGENTS_ROOT, names)
    assert route_file(tmp_path).read_bytes() == before
    assert assisted.STAGE_AGENTS == "Agentes que pueden ser etapa: " + ", ".join(assisted.ORDER18)
    assert set(assisted.ORDER18) == set(assisted.FICHAS) and len(assisted.ORDER18) == 18
    # el orden cuenta: quien necesita el trabajo de otro va después de él
    needs_before = "encore-debugger-fix necesita que antes vaya encore-debugger o encore-depth-inspection"
    assert assisted.check_stages(["encore-debugger-fix", "encore-debugger"], AGENTS_ROOT)[1] == [needs_before]
    assert assisted.check_stages(["encore-debugger", "encore-debugger-fix"], AGENTS_ROOT)[1] == []
    with rejected(2, needs_before):
        assisted.do_propose(tmp_path, AGENTS_ROOT, ["encore-debugger-fix", "encore-debugger"])
    # y un agente que parte de un sistema no sirve en una carpeta que no lo tiene
    assert assisted.check_stages(["encore-sereno"], AGENTS_ROOT, has_system=False)[1] == [
        "encore-sereno necesita un sistema en esta carpeta"]
    ok = assisted.do_check(tmp_path, AGENTS_ROOT, ["encore-refactor", "encore-optimize"])       # el nombre antiguo vale
    assert (ok["ok"], ok["stages"], ok["weight"], ok["reasons"]) == (True, ["encore-refactor", "encore-performance"], 2, [])
    assert ok["text"] == "✓ la ruta calza con el catálogo de hoy: 2 etapas, 2 agentes" and "code" not in ok
    assert route_file(tmp_path).read_bytes() == before
    res = assisted.do_propose(tmp_path, AGENTS_ROOT, ["encore-scout"])
    version = assisted.load(tmp_path)["versions"][1]
    assert (res["version"], res["stages"], res["outcome"]) == (2, ["encore-scout"], "ruta")
    assert (version["origin"], version["rule"], version["inputs"]["kind"]) == ("agente", "manual", "informe")
    assert assisted.do_check(tmp_path, AGENTS_ROOT)["stages"] == ["encore-scout"]   # sin --stages: la versión propuesta
    redo(tmp_path, "tampoco")
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo-mal", "no")
    with rejected(1, "esa secuencia es igual a la versión 2, que la persona rechazó"):            # T7, a mano
        assisted.do_propose(tmp_path, AGENTS_ROOT, ["encore-scout"])
    assert len(assisted.load(tmp_path)["versions"]) == 2


def test_empty_catalogue_answers_not_available(tmp_path):
    empty = tmp_path / "vacio"
    empty.mkdir()
    for code, route in ((True, "rebuild"), (False, "nuevo")):
        root = sub(tmp_path, f"proyecto-{route}", code=code)
        setup = root / ENCORE_DIR / "setup.json"
        write_json(setup, {"objective_hint": "", "mode_chosen": False})          # el proyecto todavía no lleva ruta
        for action in ("next", "answer", "propose", "check", "accept", "redo", "start", "close", "mode", "leave"):
            with rejected(1, "La ruta a la medida no está disponible aquí", f"te recomiendo «{route}»",
                          f"Detalle: encorelab rutas {route}"):
                assisted.guard(root, empty, action)
        # si el proyecto ya lleva una ruta, se recomienda esa, que es la que marca `encorelab rutas`: la que se eligió
        # al prepararlo, la del brief si ya hay uno, y la del estado si el ciclo ya la adoptó
        carried = "te recomiendo «{0}»: es la ruta que este proyecto ya lleva. Detalle: encorelab rutas {0}"
        write_json(setup, {"objective_hint": "", "mode_chosen": False, "route": "forge"})
        with rejected(1, carried.format("forge")):
            assisted.guard(root, empty, "next")
        brief = write_json(root / ENCORE_DIR / "brief.json", {"route": "shift"})
        with rejected(1, carried.format("shift")):
            assisted.guard(root, empty, "next")
        sm = StateMachine(root)
        sm.state["route"] = "mejora"
        sm.save()
        with rejected(1, carried.format("mejora")):
            assisted.guard(root, empty, "next")
        sm.state["route"] = None
        sm.save()
        brief.write_text("{ roto", encoding="utf-8")                              # un brief ilegible no cuenta
        with rejected(1, carried.format("forge")):
            assisted.guard(root, empty, "next")
        brief.unlink()
        assisted.guard(root, empty, "status")
        view = assisted.status_view(root, empty)
        assert view["available"] is False and view["exists"] is False
        assert view["text"].splitlines() == [          # sin catálogo no se dice cómo armar una: aquí no se puede
            "Ruta a la medida: este proyecto no lleva ninguna.",
            "La ruta a la medida no está disponible aquí: este paquete no trae el catálogo de agentes."]
        assert "Para armar una, escribe /encorelab medida" in assisted.status_view(root, AGENTS_ROOT)["text"]
        assert not route_file(root).exists()
        assisted.guard(root, AGENTS_ROOT, "next")                   # con el catálogo de verdad, pasa
    # un catálogo que solo trae algunos agentes: los demás «ya no vienen»
    some = fake_catalogue(tmp_path / "catalogo", ["encore-scout"])
    assert assisted.registry_names(some) == {"encore-scout"}
    assisted.guard(root, some, "next")
    assert assisted.check_stages(["encore-scout"], some) == (["encore-scout"], [])
    assert assisted.check_stages(["encore-sereno"], some)[1] == ["encore-sereno ya no viene en este catálogo de EncoreLab"]
    # una carpeta sin preparar: se dice cómo prepararla y no se crea nada
    loose = tmp_path / "suelta"
    loose.mkdir()
    with rejected(1, "Este proyecto aún no tiene EncoreLab") as info:
        assisted.guard(loose, AGENTS_ROOT, "next")
    assert info.value.data == {"initialized": False} and list(loose.iterdir()) == []
    with rejected(1, "Este proyecto aún no tiene EncoreLab"):
        assisted.do_answer(loose, AGENTS_ROOT, "objetivo", "saber si es seguro")
    assert list(loose.iterdir()) == []
    # un archivo de ruta dañado: solo `status` y `leave` pasan la puerta, y al archivarlo queda aparte
    route_file(root).write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)
    for action in ("next", "answer", "propose", "check"):
        with rejected(1, "el archivo de la ruta a la medida está dañado"):
            assisted.guard(root, AGENTS_ROOT, action)
    assisted.guard(root, AGENTS_ROOT, "leave")
    with rejected(1, "está dañado y no se puede leer"):
        assisted.next_step(root, AGENTS_ROOT)
    view = assisted.status_view(root, AGENTS_ROOT)
    assert (view["damaged"], view["exists"], view["route"], view["status"]) == (True, True, None, None)
    assert view["text"].startswith("Ruta a la medida: el archivo de la ruta a la medida está dañado")
    assert assisted.archive(root).name == "01.roto.json" and not route_file(root).exists()
    assert assisted.archive(root) is None


def test_wanted_result_that_the_work_does_not_deliver_gives_a_notice(tmp_path):
    project(tmp_path)
    interview(tmp_path, "quiero que me arregles la seguridad", necesitas="seguridad")
    assert "resultado" in {s["id"] for s in assisted.load(tmp_path)["interview"]["skipped"]}
    with rejected(1, "la pregunta «resultado» no toca ahora"):      # ese trabajo entrega una sola cosa: no se pregunta
        assisted.do_answer(tmp_path, AGENTS_ROOT, "resultado", "cambios")
    res = assisted.do_answer(tmp_path, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    route = assisted.load(tmp_path)
    saved = assisted.answer_of(route, "resultado")
    assert (saved["value"], saved["source"], saved["by"]) == ("cambios", "deducida", "agente")
    assert "resultado" not in {s["id"] for s in route["interview"]["skipped"]}
    assert res["next"]["step"] == "entendido" and "Recibes un informe." in res["next"]["text"]
    with rejected(2, "'cambios' no es una respuesta de «resultado». Vale: informe, recomienda"):      # T28
        assisted.do_answer(tmp_path, AGENTS_ROOT, "resultado", "cambios")
    res = assisted.do_propose(tmp_path, AGENTS_ROOT)
    notice = "te entrego un informe, no cambios: en esta versión ese trabajo no entrega cambios"
    assert (res["stages"], res["outcome"], res["notices"]) == (["encore-sereno"], "ruta-con-aviso", [notice])
    shown = assisted.render_proposal(assisted.load(tmp_path))
    assert f"Aviso: {notice}.\n\n| Etapa |" in shown and shown in res["text"]         # todo aviso termina en punto


def test_objective_from_setup_is_offered_to_confirm(tmp_path):
    project(tmp_path)
    step = assisted.next_step(tmp_path, AGENTS_ROOT)
    assert (step["status"], step["step"], step["signature"]) == (None, "pregunta", False)
    assert step["question"]["text"] == assisted.QUESTIONS["objetivo"]["text"]
    assert step["text"].startswith("RUTA A LA MEDIDA · pregunta 1 de 10\nPARA TI: hazle esta pregunta a la persona. ")
    assert "\n<<<\n¿Qué quieres lograr? Cuéntalo con tus palabras." in step["text"]
    assert "DESPUÉS: encorelab medida answer objetivo \"<lo que quiere lograr, con sus palabras>\"\n" in step["text"]
    assert step["text"].endswith("REGLA: " + assisted.FIRST_RULE)
    for key in ("objective_hint", "idea"):
        write_json(tmp_path / ENCORE_DIR / "setup.json", {key: "saber si es seguro", "route": "rebuild"})
        step = assisted.next_step(tmp_path, AGENTS_ROOT)
        said = "Al preparar el proyecto dijiste: «saber si es seguro». ¿Es eso lo que quieres lograr, o lo cambio?"
        assert step["question"]["id"] == "objetivo" and step["question"]["text"] == said
        assert f"\n<<<\n{said}\n>>>\n" in step["text"]
        assert f"PARA TI: hazle esta pregunta a la persona. {assisted._FIRST_SAID}\n" in step["text"]
    assert not route_file(tmp_path).exists()                        # `next` nunca crea nada
    # en un modo en que el agente decide solo, abrir la ruta lo firma la persona
    project(tmp_path, "piloto")
    step = assisted.next_step(tmp_path, AGENTS_ROOT)
    assert step["signature"] is True
    assert ("DESPUÉS: encorelab medida answer objetivo \"<lo que quiere lograr, con sus palabras>\" --by human\n"
            in step["text"])
    assert "por eso el comando lleva --by human." in step["text"]
    for by in (None, "encore-scout"):
        with rejected(2, "abrir una ruta a la medida es solo de la persona (--by human)"):
            assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro", by=by)
    assert not route_file(tmp_path).exists()
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro", by="human", via="asistente")
    created = assisted.load(tmp_path)["events"][0]
    assert (created["type"], created["by"], created["via"]) == ("created", "human", "asistente")
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si mi tienda es segura")      # corregirlo no la exige
    project(tmp_path)                               # en paso a paso no se firma y el evento va sin firma
    route_file(tmp_path).unlink()
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro")
    assert set(assisted.load(tmp_path)["events"][0]) == {"at", "type"}


# ------------------------------------------------------------------ paquete B: candado y textos
def test_writing_actions_take_turns(tmp_path, monkeypatch):
    project(tmp_path)
    assisted.do_answer(tmp_path, AGENTS_ROOT, "objetivo", "saber si es seguro")
    assisted.do_answer(tmp_path, AGENTS_ROOT, "tienes-aqui", "si")
    lock = tmp_path / assisted.LOCK_REL
    assert not lock.exists()
    before = route_file(tmp_path).read_bytes()
    step, view = assisted.next_step(tmp_path, AGENTS_ROOT), assisted.status_view(tmp_path, AGENTS_ROOT)
    lock.write_text("otro comando\n", encoding="utf-8")
    monkeypatch.setattr(assisted, "LOCK_WAIT", 0.2)
    for action in (lambda: assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance", "completo"),
                   lambda: assisted.do_propose(tmp_path, AGENTS_ROOT),
                   lambda: redo(tmp_path)):
        with rejected(1, "otro comando de la ruta a la medida está escribiendo y no ha terminado"):       # T36
            action()
    assert route_file(tmp_path).read_bytes() == before and lock.exists()
    assert assisted.next_step(tmp_path, AGENTS_ROOT) == step       # los que solo leen no esperan turno
    assert assisted.status_view(tmp_path, AGENTS_ROOT) == view
    assert assisted.do_check(tmp_path, AGENTS_ROOT, ["encore-scout"])["ok"] is True
    # un candado más viejo que LOCK_STALE quedó de un proceso que murió: se retira y la acción sigue
    old(lock, assisted.LOCK_STALE + 60)
    assert assisted.do_answer(tmp_path, AGENTS_ROOT, "alcance", "completo")["value"] == "completo"
    assert not lock.exists() and route_file(tmp_path).read_bytes() != before
    # salga bien o se rechace, la acción no deja el candado puesto
    before = route_file(tmp_path).read_bytes()
    with rejected(2, "no existe la pregunta"):
        assisted.do_answer(tmp_path, AGENTS_ROOT, "color", "azul")
    with rejected(1, "falta responder la pregunta «exito»"):
        assisted.do_propose(tmp_path, AGENTS_ROOT)
    with rejected(1, "todavía no hay una propuesta"):
        redo(tmp_path)
    assert not lock.exists() and route_file(tmp_path).read_bytes() == before
    assert sorted(p.name for p in (tmp_path / ENCORE_DIR).iterdir()) == ["assisted-route.json", "config.json",
                                                                         "setup.json", "state.json"]


def test_new_texts_have_no_long_dashes():
    source = codigo_y_textos("assisted")          # los textos ya no van en el código: están en locales/es/mensajes
    shown = [source, cp.ASK_DENIED_ROUTE, cp.STOP_ROUTE, machine.ROUTE_BLOCK, routes.MEDIDA_LINE,
             assisted.render_about(), json.dumps(assisted.about_data(AGENTS_ROOT), ensure_ascii=False),
             *(text for _, text in assisted.T.values())]
    for text in shown:
        for dash in LONG_DASHES:
            assert dash not in text
    about = assisted.render_about().splitlines()
    assert about[0] == "Ruta a la medida: el camino se arma para lo que necesitas, con los agentes justos."
    assert "    Revisar si es seguro                            El Sereno" in about
    assert "    Saber qué tan probado está (solo diagnóstico)   El Sapo, y una inspección a fondo si es una parte" in about
    data = assisted.about_data(AGENTS_ROOT)
    assert (data["route"], data["command"], data["available"], len(data["agents"])) == (
        "medida", "encorelab medida", True, 18)
    assert {n["value"]: n["outcome"] for n in data["needs"]}["documentar"] == "recomendacion"


# ------------------------------------------------------------------ paquete B2: aceptar, empezar, cerrar y terminar
SEGURIDAD = "_encore_sdd/seguridad/legado.md"
INVENTARIO = "_encore_sdd/inventory.md"
ESENCIA = "_encore_sdd/esencia.md"
CLAIM = ("--unit", "src", "--kind", "business_rule", "--confidence", "confirmed", "--statement",
         "El total de una venta es la suma de sus precios", "--evidence", "src/ventas.py:1-2", "--stamp")
PLACEHOLDERS = ("{unidades}", "{contexto}", "{oportunidad}", "{permiso}", "{parte}", "{objetivo}", "{out}", "{bug}")


def accepted(root, objetivo, **respuestas):
    """Entrevista entera, propuesta y aceptación firmada por la persona. Devuelve la ruta como quedó en disco."""
    interview(root, objetivo, **respuestas)
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    return assisted.load(root)


def deliver(root, agente, files, status="completed", phase="assisted", claims=False, **extra):
    """Deja la entrega de una etapa y su handoff en `<salida>/handoffs/`. Devuelve la ruta del handoff.

    ``files`` es una lista de rutas relativas al proyecto (el archivo que ya existe no se toca) o un dict de ruta a
    contenido. ``claims`` agrega una claim válida de ese agente. ``extra`` reemplaza campos del handoff.
    """
    for rel in files:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(files, dict):
            path.write_text(files[rel], encoding="utf-8")
        elif not path.exists():
            path.write_text(f"# Entrega de {agente}\n", encoding="utf-8")
    if claims:
        assert run_cli(root, "claims", "add", "--agent", agente, *CLAIM) == 0
    folder = assisted.output_dir(root) / "handoffs"
    number = len(list(folder.glob("*.json"))) + 1
    data = {"agent": agente, "phase": phase, "status": status,
            "summary": f"Trabajo de {agente} hecho y entregado en esta etapa.", "artifacts": list(files),
            "verification": {"result": "passed"}, "next": {"agent": "encorelab"}}
    data.update(extra)
    return write_json(folder / f"{number:03d}-{agente}.json", data)


def start(root, catalogue=AGENTS_ROOT, **kw):
    return assisted.do_start(root, catalogue, **kw)


def close(root, handoff):
    return assisted.do_close(root, AGENTS_ROOT, str(handoff))


def stage_of(root, n=1):
    return assisted.load(root)["stages"][n - 1]


def events_of(root, kind):
    return [e for e in assisted.load(root)["events"] if e["type"] == kind]


def allow_edits(root, allowed):
    """Deja en `config.json` si un agente puede o no tocar el código del proyecto."""
    write_json(root / ENCORE_DIR / "config.json", {"version": 1, "allowLegacyEdits": allowed})


def read_inventory(root):
    """Lo que hace El Sapo con el inventario: le agrega su lectura al final, sin borrar lo que ya trae."""
    path = root / INVENTARIO
    path.write_text(path.read_text(encoding="utf-8") + "\n## Lectura del Scout\n\nEl sistema vende y cobra.\n",
                    encoding="utf-8")
    return path


def close_scout(root):
    """Empieza y cierra la etapa de encore-scout con su entrega completa. Devuelve lo que respondió el cierre."""
    start(root)
    read_inventory(root)
    return close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))


def opportunities(root, order=("OPP-001",), verbs=("restructure",), context="ventas"):
    """Lo que deja encore-refactor: una oportunidad por archivo, el orden en `state.json` y su handoff."""
    files = {f"_encore_refactor/{context}/inventory.md": "# Inventario de oportunidades\n"}
    for oid, verb in zip(order, verbs):
        files[f"_encore_refactor/{context}/opportunities/{oid}-algo.md"] = (
            f"---\nid: {oid}\nverb: {verb}\n---\n\n# {oid}\n")
    assert run_cli(root, "state", "checkpoint", "encore-refactor", f"context={context}",
                   "order=" + ",".join(order)) == 0
    return deliver(root, "encore-refactor", files)


def bug_file(root, head="status: open", name="BUG-001"):
    """El `bug.md` que registra encore-debugger, con esa cabecera. Devuelve su ruta relativa al proyecto."""
    rel = f"_encore_bugs/ventas/bugs/{name}/bug.md"
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nid: {name}\n{head}\n---\n\n# El cobro falla con montos grandes\n", encoding="utf-8")
    return rel


def test_redo_loop_three_rejections_then_accept(tmp_path):
    root = tmp_path
    project(root)
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assert assisted.load(root)["round"] == 1
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-scout", "encore-extract-soul"]
    redo(root, "es más de lo que necesito")
    answer_pending(root, tamano="mas")                               # un cambio de la segunda vuelta
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-extract-soul"]
    redo(root, "mejor solo los cobros")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")        # un cambio de alcance
    answer_pending(root)
    third = assisted.do_propose(root, AGENTS_ROOT)
    assert (third["version"], third["stages"]) == (3, ["encore-scout", "encore-archaeologist", "encore-detective"])
    redo(root, "tampoco me sirve")
    answer_pending(root)                                             # la tercera vuelta, sin cambiar nada
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    with rejected(1, "esta propuesta es igual a la versión 3, que la persona rechazó"):       # T7
        assisted.do_propose(root, AGENTS_ROOT)
    with rejected(1, "esa secuencia es igual a la versión 3, que la persona rechazó"):        # T7, a mano
        assisted.do_propose(root, AGENTS_ROOT, third["stages"])
    route = assisted.load(root)
    assert len(route["versions"]) == 3 and (route["round"], route["status"]) == (4, "entrevista")
    fourth = assisted.do_propose(root, AGENTS_ROOT, ["encore-scout"])                  # otra secuencia, pedida a mano
    assert (fourth["version"], fourth["stages"]) == (4, ["encore-scout"])
    res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert (res["ok"], res["status"], res["version"], res["mode"], res["step"]) == (
        True, "aceptada", 4, "por-etapas", "empezar")
    route = assisted.load(root)
    assert [v["status"] for v in route["versions"]] == ["rechazada", "rechazada", "rechazada", "aceptada"]
    assert [v.get("reason") for v in route["versions"]] == [
        "es más de lo que necesito", "mejor solo los cobros", "tampoco me sirve", None]
    assert (route["round"], route["accepted"], route["status"], route["outcome"]) == (4, 4, "aceptada", "ruta")
    last = route["versions"][-1]
    assert (last["accepted_by"], last["accepted_via"], last["origin"]) == ("human", "asistente", "agente")
    prints = [json.dumps(v["inputs"], sort_keys=True, ensure_ascii=False) for v in route["versions"]]
    assert len(set(prints)) == 4                                     # ninguna repite la huella de una rechazada
    assert [s["agent"] for s in route["stages"]] == ["encore-scout"]
    assert [e["type"] for e in route["events"]].count("accepted") == 1


def test_same_agents_with_another_scope_is_a_new_proposal(tmp_path):
    root = sub(tmp_path, "seguridad")
    interview(root, "saber si es seguro")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-sereno"]
    redo(root, "solo los cobros")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte", deduced=True)          # lo dijo al rechazar
    assisted.do_answer(root, AGENTS_ROOT, "alcance-parte", "los cobros", deduced=True)
    answer_pending(root)                                             # lo que la entrevista vuelve a preguntar
    res = assisted.do_propose(root, AGENTS_ROOT)
    first, second = assisted.load(root)["versions"]
    assert (res["version"], res["stages"], second["stages"], second["rule"]) == (
        2, ["encore-sereno"], first["stages"], first["rule"])
    assert (first["inputs"]["scope"], first["inputs"]["part"]) == ("completo", None)
    assert (second["inputs"]["scope"], second["inputs"]["part"]) == ("parte", "los cobros")
    assert first["inputs"] != second["inputs"] and (first["status"], second["status"]) == ("rechazada", "propuesta")
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    brief = start(root)["brief"]
    assert "- Alcance: solo «los cobros»" in brief.splitlines() and "- Alcance: completo" not in brief
    # el mismo agente y otro tipo de resultado que no cambia la etapa (informe o plan) no es otra propuesta
    root = sub(tmp_path, "ordenar")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor"]
    redo(root, "prefiero un plan")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "no")
    with rejected(2, "'plan' no es una respuesta de «otro-resultado». Vale: cambios, no"):
        assisted.do_answer(root, AGENTS_ROOT, "otro-resultado", "plan")
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    assert [v["inputs"]["kind"] for v in assisted.load(root)["versions"]] == ["informe"]


def test_manual_sequence_asks_the_mode_and_warns_about_changes(tmp_path):
    names = ["encore-sereno", "encore-refactor", "encore-performance"]
    root = sub(tmp_path, "sin-permiso")
    route = interview(root, "saber si es seguro")
    assert assisted.answer_of(route, "modo") is None                 # una etapa: `modo` no se preguntó
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)                                             # la segunda vuelta, sin cambiar nada
    res = assisted.do_propose(root, AGENTS_ROOT, names)
    assert (res["stages"], res["outcome"], res["status"]) == (names, "ruta-con-aviso", "propuesta")
    assert sorted(res["notices"]) == sorted([assisted.N_CAMBIOS, assisted.N_MEDIR])
    assert assisted.load(root)["versions"][-1]["inputs"]["mode"] is None
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["question"]["id"], step["version"]) == ("pregunta", "modo", 2)
    assert "Tu ruta va a tener 3 etapas (te la muestro enseguida). ¿Cómo las recorremos?" in step["text"]
    assert res["step"] == "pregunta"
    with rejected(1, "falta que la persona elija cómo recorrer las etapas: encorelab medida answer modo"):     # T37
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert assisted.load(root)["status"] == "propuesta"
    with rejected(1, "la propuesta ya está armada"):                                 # T2
        assisted.do_answer(root, AGENTS_ROOT, "explicacion", "simple")
    with rejected(2, "elegir cómo se recorre la ruta es solo de la persona (--by human)"):
        assisted.do_answer(root, AGENTS_ROOT, "modo", "por-etapas")
    assisted.do_answer(root, AGENTS_ROOT, "modo", "por-etapas", by="human", via="asistente")
    route = assisted.load(root)
    assert assisted.value_of(route, "modo") == "por-etapas" and route["status"] == "propuesta"
    assert route["versions"][-1]["inputs"]["mode"] == "por-etapas"
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "propuesta"
    text = step["text"]
    assert text.index(f"Aviso: {assisted.N_CAMBIOS}\n") < text.index("| Etapa | Quién la hace |")
    assert assisted.N_CAMBIOS.startswith("tu código no se toca. Los cambios quedan preparados en archivos aparte")
    assert lines_of(text, "PARA TI")[0].endswith(assisted.PERMISSION_YOU[assisted.N_CAMBIOS])    # el permiso: al asistente
    assert f"\n{assisted.MODE_SAYS['por-etapas']}\n¿La aceptas, quieres que la cambie, o la dejamos?" in text
    res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert (route["status"], route["mode"], route["outcome"], res["mode"]) == (
        "aceptada", "por-etapas", "ruta-con-aviso", "por-etapas")
    assert [s["agent"] for s in route["stages"]] == names
    # con permiso para tocar el código, el aviso es el otro
    root = sub(tmp_path, "con-permiso")
    allow_edits(root, True)
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    res = assisted.do_propose(root, AGENTS_ROOT, names)
    assert sorted(res["notices"]) == sorted([assisted.N_APLICA, assisted.N_MEDIR])


def test_manual_specialist_takes_its_own_opportunity(tmp_path):
    def inventory_done(name, verbs):
        """Ruta a mano de inventario y simplificación, con la etapa 1 ya cerrada."""
        root = sub(tmp_path, name)
        interview(root, NEUTRAL, necesitas="ordenar", resultado="informe")
        assisted.do_propose(root, AGENTS_ROOT)
        redo(root)
        answer_pending(root)
        assisted.do_propose(root, AGENTS_ROOT, ["encore-refactor", "encore-simplify"])
        assisted.do_answer(root, AGENTS_ROOT, "modo", "por-etapas", by="human", via="asistente")
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
        assert start(root)["agent"] == "encore-refactor"
        res = close(root, opportunities(root, ("OPP-001", "OPP-002"), verbs))
        assert (res["closed"], res["finished"], res["step"]) == (True, False, "resumen")
        assert events_of(root, "choice") == []                       # no hay etapa por definir: nadie elige
        return root

    root = inventory_done("con-oportunidad", ("restructure", "simplify"))
    res = start(root)
    stage = stage_of(root, 2)
    assert (res["ok"], res["agent"], res["stage"], stage["status"]) == (True, "encore-simplify", 2, "en-curso")
    assert "Trabaja solo la oportunidad OPP-002 del contexto «ventas»" in res["brief"]
    assert "_encore_refactor/ventas/transformations/OPP-002/" in res["brief"]
    assert not [mark for mark in PLACEHOLDERS if mark in res["brief"]]
    # ninguna oportunidad es de su tipo: la etapa no puede empezar, y no es un rechazo
    root = inventory_done("sin-oportunidad", ("restructure", "decouple"))
    res = start(root)
    route = assisted.load(root)
    stage = route["stages"][1]
    assert (res["ok"], res["code"], res["stopped"], res["brief"]) == (False, 1, True, None)
    assert res["text"].startswith("RUTA DETENIDA antes de empezar la etapa 2 de 2 (")
    assert (stage["status"], stage["started_at"], stage["stopped"]["status"]) == ("pendiente", None, "no-empezo")
    assert stage["stopped"]["why"] == f"el inventario no trae ninguna oportunidad para {stage['alias']}"
    assert route["status"] == "en-curso" and res["step"] == "detenida"


def test_renamed_agent_corrects_itself_and_retired_agent_stops_the_route(tmp_path):
    assert assisted.check_stages(["encore-refactor", "encore-optimize"], AGENTS_ROOT) == (
        ["encore-refactor", "encore-performance"], [])
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si es seguro")
    some = fake_catalogue(tmp_path / "catalogo", ["encore-scout"])
    gone = "necesita a encore-sereno, que ya no viene en este catálogo de EncoreLab"
    res = start(root, some)                                          # no lanza: la ruta queda detenida
    assert (res["ok"], res["code"], res["stopped"], res["why"], res["brief"]) == (False, 1, True, gone, None)
    assert res["text"].startswith(f"RUTA DETENIDA antes de empezar la etapa 1 de 1 (El Sereno): {gone}\n")
    assert "encorelab medida start (lo intenta de nuevo)" in res["text"] and "leave --by human" in res["text"]
    route = assisted.load(root)
    stage = route["stages"][0]
    assert (stage["status"], stage["started_at"], route["status"]) == ("pendiente", None, "aceptada")
    assert stage["stopped"] == {"at": stage["stopped"]["at"], "status": "no-empezo", "handoff": None, "why": gone,
                                "cause": {"code": "agente-retirado", "agent": "encore-sereno"}}     # 1.8: además, su código
    last = route["events"][-1]
    assert (last["type"], last["n"], last["status"], last["handoff"]) == ("stage-stopped", 1, "no-empezo", None)
    assert cp.route_state(root)["stopped"] is True
    before = route_file(root).read_bytes()
    step = assisted.next_step(root, some)
    assert (step["step"], step["stage"], step["why"]) == ("detenida", 1, gone)
    assert "ruta detenida antes de la etapa 1 de 1" in step["text"] and f"no pudo empezar: {gone}." in step["text"]
    assert f"no pudo empezar: {gone}" in assisted.status_view(root, some)["text"]
    assert route_file(root).read_bytes() == before
    res = start(root)                                                # con el catálogo de verdad, empieza
    stage = stage_of(root)
    assert (res["ok"], res["repeated"], res["stopped"]) == (True, False, False) and "code" not in res
    assert (stage["status"], stage["stopped"], stage["resumed_at"]) == ("en-curso", None, None)
    assert stage["started_at"] and cp.route_state(root)["stopped"] is False
    # antes de aceptar, lo mismo se dice al revisar y al proponer
    assert assisted.check_stages(["encore-sereno"], some)[1] == [
        "encore-sereno ya no viene en este catálogo de EncoreLab"]
    other = sub(tmp_path, "otro")
    interview(other, "saber si es seguro")
    with rejected(1, "la ruta que saldría no calza con el catálogo de hoy", "ya no viene en este catálogo"):   # T35
        assisted.do_propose(other, some)
    assert assisted.load(other)["versions"] == []


def test_failed_preparation_stops_the_route_before_the_stage(tmp_path, monkeypatch):
    from encorelab import security
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")

    def broken(*args, **kw):
        raise OSError("disco lleno")

    why = "la preparación «security» falló: disco lleno"
    with monkeypatch.context() as patch:
        patch.setattr(security, "run", broken)
        res = start(root)                                            # no lanza
    assert (res["ok"], res["code"], res["stopped"], res["why"], res["brief"]) == (False, 1, True, why, None)
    assert res["text"].startswith(f"RUTA DETENIDA antes de empezar la etapa 1 de 1 (El Sereno): {why}\n")
    route = assisted.load(root)
    stage = route["stages"][0]
    assert (stage["status"], stage["started_at"], route["status"]) == ("pendiente", None, "aceptada")
    assert (stage["stopped"]["status"], stage["stopped"]["why"]) == ("no-empezo", why)
    assert not (root / ENCORE_DIR / "security-legacy.json").exists()
    readable = (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8")
    assert readable.splitlines()[-1].endswith(" · la etapa 1 no pudo empezar") and "quedó detenida" not in readable
    res = start(root)                                                # sin el parche, el reintento empieza la etapa
    stage = stage_of(root)
    assert res["ok"] and "code" not in res and res["brief"]
    assert (stage["status"], stage["stopped"]) == ("en-curso", None) and stage["started_at"]
    assert stage["prep_done"] == ["facts", "security"] and (root / ENCORE_DIR / "security-legacy.json").is_file()


SAYS = {     # mensaje de la tabla 2.6 -> palabras con que se reconoce (todos con código 1)
    1: "todavía no hay una ruta a la medida. Se empieza con el objetivo",
    2: "la propuesta ya está armada",
    3: "la ruta ya está aceptada y sus respuestas no se cambian",
    4: "Para armar otra: encorelab medida answer objetivo",
    5: "no hay una entrevista abierta",
    6: "falta responder la pregunta «objetivo»",
    10: "ya hay una propuesta esperando respuesta",
    11: "esa ruta ya ",
    12: "todavía no hay una propuesta",
    13: "la ruta ya está aceptada. Sigue con: encorelab medida next",
    14: "la ruta ya está aceptada y no se rehace",
    15: "no hay una ruta aceptada",
    16: "falta que la persona acepte la propuesta: encorelab medida accept --by human",
    17: "la ruta ya terminó: no quedan etapas",
    18: "no hay una etapa en curso. Empieza la que toca con: encorelab medida start",
    19: "todavía no hay una ruta aceptada",
    20: "la ruta tiene una sola etapa: no hay otra forma de recorrerla",
    21: "no hay una ruta a la medida que dejar",
    22: "esa ruta ya terminó: no hay nada que dejar",
    23: "esa ruta ya se había dejado",
    29: "la pregunta «explicacion» no toca ahora. La que toca es «objetivo»",
}
ENDED = {"terminada": "esa ruta ya terminó", "abandonada": "esa ruta ya se dejó"}
CELLS = [    # cada celda con rechazo de la tabla 2.5: (acción, estado de la ruta, mensaje)
    ("answer", "sin-ruta", 1), ("answer", "propuesta", 2), ("answer", "aceptada", 3), ("answer", "en-curso", 3),
    ("answer", "terminada", 4), ("answer", "abandonada", 4), ("answer", "entrevista", 29),
    ("propose", "sin-ruta", 5), ("propose", "propuesta", 10), ("propose", "aceptada", 3), ("propose", "en-curso", 3),
    ("propose", "terminada", 5), ("propose", "abandonada", 5), ("propose", "entrevista", 6),
    ("check", "sin-ruta", 5), ("check", "terminada", 11), ("check", "abandonada", 11),
    ("accept", "sin-ruta", 12), ("accept", "entrevista", 12), ("accept", "aceptada", 13), ("accept", "en-curso", 13),
    ("accept", "terminada", 11), ("accept", "abandonada", 11),
    ("redo", "sin-ruta", 12), ("redo", "entrevista", 12), ("redo", "aceptada", 14), ("redo", "en-curso", 14),
    ("redo", "terminada", 11), ("redo", "abandonada", 11),
    ("start", "sin-ruta", 15), ("start", "entrevista", 15), ("start", "propuesta", 16), ("start", "terminada", 17),
    ("start", "abandonada", 11),
    ("close", "sin-ruta", 18), ("close", "entrevista", 18), ("close", "propuesta", 18), ("close", "aceptada", 18),
    ("close", "entre-etapas", 18), ("close", "terminada", 17), ("close", "abandonada", 11),
    ("mode", "sin-ruta", 19), ("mode", "entrevista", 19), ("mode", "propuesta", 19), ("mode", "una-etapa", 20),
    ("mode", "terminada", 11), ("mode", "abandonada", 11),
    ("leave", "sin-ruta", 21), ("leave", "terminada", 22), ("leave", "abandonada", 23),
]
ACTIONS = {
    "answer": lambda root: assisted.do_answer(root, AGENTS_ROOT, "explicacion", "simple"),
    "propose": lambda root: assisted.do_propose(root, AGENTS_ROOT),
    "check": lambda root: assisted.do_check(root, AGENTS_ROOT),
    "accept": lambda root: assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente"),
    "redo": lambda root: redo(root),
    "start": lambda root: assisted.do_start(root, AGENTS_ROOT),
    "close": lambda root: assisted.do_close(root, AGENTS_ROOT, "handoff.json"),
    "mode": lambda root: assisted.do_mode(root, AGENTS_ROOT, "seguidas", by="human", via="asistente"),
    "leave": lambda root: assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente"),
}


def put_state(root, state):
    """Deja un proyecto preparado con la ruta en ese estado, escrita a mano."""
    project(root)
    done = {"criterion": None, "met": "si", "confirmed_by": "human", "confirmed_via": "asistente", "at": ago()}
    if state == "entrevista":
        write_route(root, state)
    elif state == "propuesta":                                       # con la versión que espera la respuesta
        inputs = {"stages": ["encore-sereno"], "kind": "informe", "objective": "", "scope": None, "part": None,
                  "limits": [], "untouched": None, "mode": None}
        write_route(root, state, versions=[{
            "n": 1, "status": "propuesta", "origin": "motor", "outcome": "ruta", "rule": "R3",
            "stages": ["encore-sereno"], "inputs": inputs, "notices": [], "summary": "", "proposed_at": ago(),
            "reason": None, "decided_at": None, "accepted_by": None, "accepted_via": None, "rejected_by": None,
            "rejected_via": None}])
    elif state == "aceptada":
        write_route(root, "aceptada", stages=WAITING)
    elif state == "una-etapa":
        write_route(root, "aceptada", stages=[("encore-sereno", "pendiente")])
    elif state == "en-curso":
        write_route(root, "en-curso", stages=TWO_STAGES)
    elif state == "entre-etapas":                                    # en curso, pero sin ninguna etapa empezada
        write_route(root, "en-curso", stages=[("encore-scout", "hecha"), ("encore-extract-soul", "pendiente")])
    elif state == "terminada":
        write_route(root, "terminada", stages=[("encore-sereno", "hecha")], outcome="ruta", success=done)
    elif state == "abandonada":
        write_route(root, "abandonada", stages=TWO_STAGES)


@pytest.mark.parametrize("action, state, message", CELLS, ids=[f"{a}-{s}" for a, s, _ in CELLS])
def test_actions_are_rejected_by_state(tmp_path, action, state, message):
    root = tmp_path
    put_state(root, state)
    path = route_file(root)
    before = path.read_bytes() if path.exists() else None
    with rejected(1, SAYS[message]) as info:
        ACTIONS[action](root)
    if message in (4, 11):                                           # dicen cómo acabó esa ruta
        assert ENDED[state] in info.value.message
    if action == "check":                                            # con --stages revisa la secuencia y no guarda
        ok = assisted.do_check(root, AGENTS_ROOT, ["encore-sereno"])
        assert (ok["ok"], ok["stages"], ok["reasons"]) == (True, ["encore-sereno"], [])
        with rejected(2, "esa secuencia no sirve:", "encore-archaeologist necesita que antes vaya encore-scout"):
            assisted.do_check(root, AGENTS_ROOT, ["encore-archaeologist"])
    assert (path.read_bytes() if path.exists() else None) == before
    assert not (root / assisted.LOCK_REL).exists()


def test_guard_refuses_once_the_cycle_started(tmp_path):
    drafting = ("next", "answer", "propose", "accept", "redo")
    root = sub(tmp_path, "empezado", phase="reconocimiento", completed=["preflight"])
    for action in drafting:
        with rejected(1, "el ciclo de este proyecto ya empezó (fase «reconocimiento»)",
                      "Para seguir con el ciclo: encorelab resume") as info:
            assisted.guard(root, AGENTS_ROOT, action)
        assert "a medio armar" not in info.value.message
    assisted.guard(root, AGENTS_ROOT, "status")
    assert assisted.resume_info(root, StateMachine(root).state) is None
    # un borrador que quedó de antes: se dice cómo quitarlo, y quitarlo sí se puede
    write_route(root, "entrevista")
    for action in drafting:
        with rejected(1, "el ciclo de este proyecto ya empezó (fase «reconocimiento»)",
                      "Quedó una ruta a medio armar que ya no aplica: quítala con encorelab medida leave --by human"):
            assisted.guard(root, AGENTS_ROOT, action)
    assisted.guard(root, AGENTS_ROOT, "status")
    assisted.guard(root, AGENTS_ROOT, "leave")
    info = assisted.resume_info(root, StateMachine(root).state)
    assert (info["open"], info["status"], info["label"]) == (False, "entrevista", "a medio armar")
    assert info["lines"] == ["Quedó una ruta a la medida a medio armar que ya no aplica. Para quitarla: `encorelab "
                             "medida leave --by human`."]
    # terminada y con la confirmación pendiente: decir si quedó bien se puede aunque el ciclo ya haya empezado
    write_route(root, "terminada", stages=[("encore-sereno", "hecha")], outcome="ruta")
    assisted.guard(root, AGENTS_ROOT, "next")
    assisted.guard(root, AGENTS_ROOT, "answer", "exito-final")
    with rejected(1, "el ciclo de este proyecto ya empezó (fase «reconocimiento»)") as info:
        assisted.guard(root, AGENTS_ROOT, "answer", "objetivo")
    assert "a medio armar" not in info.value.message
    info = assisted.resume_info(root, StateMachine(root).state)
    assert (info["open"], info["status"], info["label"]) == (False, "terminada", "terminada")
    assert info["lines"] == ["La ruta a tu medida terminó y quedó pendiente decir si quedó bien. Cuando quieras: "
                             "`encorelab medida answer exito-final <si, en-parte o no> --by human`."]
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "confirmar"
    # con el ciclo sin empezar o ya concluido, la puerta deja pasar
    for i, (phase, completed) in enumerate((("preflight", []), ("concluido", ["preflight", "entrega"]))):
        free = sub(tmp_path, f"libre-{i}", phase=phase, completed=completed)
        for action in (*drafting, "check", "start", "close", "mode", "leave", "status"):
            assisted.guard(free, AGENTS_ROOT, action)
        write_route(free, "terminada", stages=[("encore-sereno", "hecha")], outcome="ruta")
        info = assisted.resume_info(free, StateMachine(free).state)
        assert info["open"] is False and info["lines"] == [          # un archivo escrito a mano: sin fecha ni objetivo
            "Ruta a la medida: terminó. Falta decir si quedó bien. El detalle: _encore_sdd/ruta-a-la-medida.md.",
            FINISHED_YOU,
            "La ruta a tu medida terminó. Falta que digas si quedó bien: `encorelab medida next`."]


def test_route_file_is_written_whole_and_the_previous_one_is_archived(tmp_path):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
    route = assisted.load(root)
    assert set(route) == {"schema", "type", "n", "status", "outcome", "created_at", "updated_at", "catalog",
                          "detected", "round", "interview", "versions", "accepted", "mode", "stages", "success",
                          "recommendation", "no_route", "facts_at", "finished_at", "events"}
    assert (route["schema"], route["type"], route["n"], route["round"], route["status"]) == (
        "encorelab.assisted-route/1", "medida", 1, 1, "entrevista")
    assert set(route["interview"]) == {"answers", "skipped", "followups", "base"} and route["interview"]["base"] is None
    assert set(route["success"]) == {"criterion", "met", "confirmed_by", "confirmed_via", "at"}
    assert route["catalog"] == {"kernel": __version__, "agents": 96}
    assert (route["versions"], route["stages"], route["accepted"], route["outcome"]) == ([], [], None, None)
    res = assisted.do_leave(root, AGENTS_ROOT, "  cambié   de idea ", by="human", via="asistente")
    assert (res["ok"], res["status"], res["from"], res["done"]) == (True, "abandonada", "entrevista", [])
    assert res["text"] == LEFT
    archive = root / ENCORE_DIR / "assisted"
    assert not archive.exists()                                      # se archiva recién al abrir la ruta siguiente
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "entender qué hace mi sistema")
    assert [p.name for p in archive.iterdir()] == ["01.json"]
    previous = json.loads((archive / "01.json").read_text(encoding="utf-8"))
    assert (previous["status"], previous["n"], previous["finished_at"] is not None) == ("abandonada", 1, True)
    left = previous["events"][-1]
    assert (left["type"], left["by"], left["via"], left["reason"], left["from"]) == (
        "left", "human", "asistente", "cambié de idea", "entrevista")
    new = assisted.load(root)
    assert (new["n"], new["status"], new["round"], new["versions"]) == (2, "entrevista", 1, [])
    assert assisted.value_of(new, "objetivo") == "entender qué hace mi sistema"
    names = [p.name for p in (root / ENCORE_DIR).rglob("*")]
    assert not [n for n in names if n.endswith(".tmp") or n.endswith(".lock")], names
    # un archivo dañado no se pierde: queda guardado aparte y el proyecto queda libre
    broken = sub(tmp_path, "roto")
    route_file(broken).write_text("{ esto no es una ruta", encoding="utf-8")
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(broken)
    with rejected(2, "dejar la ruta es solo de la persona (--by human)"):
        assisted.do_leave(broken, AGENTS_ROOT, None, by="encore-scout", via="asistente")
    assert route_file(broken).exists()
    res = assisted.do_leave(broken, AGENTS_ROOT, None, by="human", via="asistente")
    assert (res["ok"], res["status"], res["from"], res["done"]) == (True, None, None, [])
    kept = broken / ENCORE_DIR / "assisted" / "01.roto.json"
    assert kept.read_text(encoding="utf-8") == "{ esto no es una ruta" and not route_file(broken).exists()
    assert assisted.load(broken) is None and assisted.next_step(broken, AGENTS_ROOT)["step"] == "pregunta"


def test_accept_writes_the_context_block_and_the_objective(tmp_path):
    root = tmp_path
    project(root)
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    own = "# Contexto del proyecto\n- **Camino:** la ruta rebuild, completa\n"
    context.parent.mkdir(parents=True)
    context.write_text(own, encoding="utf-8")
    route = accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    text = context.read_text(encoding="utf-8")
    assert text.startswith(own + "\n" + assisted.CONTEXT_BEGIN + "\n## Ruta a la medida\n")
    assert text.endswith("\n" + assisted.CONTEXT_END + "\n")
    lines = text.splitlines()
    for line in (f"- **Objetivo:** {NEUTRAL}", "- **Alcance:** solo «los cobros»",
                 "- **Lo que no se toca:** nada especial",
                 "- **Cómo sabremos que quedó bien:** poder explicar con mis palabras cómo funciona esta parte: los "
                 "cobros",
                 "- **Etapas:** " + " · ".join(f"{s['n']}. {s['alias']} ({s['agent']})" for s in route["stages"]),
                 "- **Aviso:** mientras dure esta ruta, la línea «Camino» de arriba no aplica. El trabajo lo guía "
                 "`encorelab medida next`."):
        assert line in lines, line
    assert [s["agent"] for s in route["stages"]] == ["encore-scout", "encore-archaeologist", "encore-detective"]
    assert route["success"]["criterion"] == "poder explicar con mis palabras cómo funciona esta parte: los cobros"
    assisted.write_context_block(root, route)                        # otra vez: lo reemplaza, no lo duplica
    assert context.read_text(encoding="utf-8") == text
    assert (text.count(assisted.CONTEXT_BEGIN), text.count(assisted.CONTEXT_END)) == (1, 1)
    setup = json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))
    assert setup == {"objective_hint": NEUTRAL, "mode_chosen": False, "route": "rebuild"}
    assert (root / "_encore_sdd" / "ruta-a-la-medida.md").is_file()
    assert not (root / ENCORE_DIR / "brief.json").exists()
    # dejar la ruta con una etapa ya hecha: se va el bloque, y las entregas y las líneas de la persona quedan
    close_scout(root)
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert context.read_text(encoding="utf-8") == own
    assert (res["status"], res["from"], res["done"], res["step"]) == ("abandonada", "en-curso", [1], "pregunta")
    first = route["stages"][0]["alias"]
    assert res["text"] == f"{LEFT}\n  Lo que ya se hizo sigue en {INVENTARIO} (etapas hechas: 1. {first})"
    assert (root / INVENTARIO).is_file() and cp.route_governs(root, StateMachine(root).state) is None
    assert assisted.resume_info(root, StateMachine(root).state) is None
    left = assisted.load(root)
    assert (left["status"], left["stages"][0]["status"], left["stages"][1]["status"]) == ("abandonada", "hecha", "pendiente")
    assert assisted.status_view(root, AGENTS_ROOT)["text"].splitlines()[0] == "Ruta a la medida · dejada · ruta 1"
    step = assisted.next_step(root, AGENTS_ROOT)                     # lo que sigue es una ruta nueva
    assert (step["step"], step["question"]["id"]) == ("pregunta", "objetivo") and step["text"] == res["next"]["text"]
    assert f"PARA TI: la ruta anterior se dejó el {assisted.when(left['finished_at'])[:10]}. Esta pregunta empieza una ruta nueva; la " \
           "anterior se archiva." in step["text"]
    # al dejarla, `setup.json` vuelve a decir lo que decía antes de la ruta; lo que se dijo en ella queda en su archivo
    setup = json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))
    assert setup == {"objective_hint": "", "mode_chosen": False, "route": "rebuild"}
    assert f"La vez anterior dijiste: «{NEUTRAL}»." in step["text"]


def test_accept_installs_the_missing_teams(tmp_path):
    from encorelab.agents.installer import manifest_status
    quality = {"encore-refactor", "encore-restructure", "encore-simplify", "encore-modularize", "encore-decouple",
               "encore-standardize", "encore-performance"}

    def prepared(name):
        root = tmp_path / name
        (root / "src").mkdir(parents=True)
        (root / "src" / "ventas.py").write_text("def total(precios):\n    return sum(precios)\n", encoding="utf-8")
        assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
        return root

    root = prepared("ordenar")
    assert not quality & set(manifest_status(root)["agents"])
    interview(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    assisted.do_propose(root, AGENTS_ROOT)
    res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert res["installed"] == ["quality"]
    assert res["text"].splitlines()[:2] == ["✓ ruta aceptada (versión 1): una etapa",
                                            "  Agentes instalados: equipo quality"]
    assert quality <= set(manifest_status(root)["agents"])
    assert [e["teams"] for e in events_of(root, "installed")] == [["quality"]]
    assert start(root)["ok"] and events_of(root, "installed") == [events_of(root, "installed")[0]]
    # la ruta de seguridad usa un agente que ya viene instalado: no suma nada
    root = prepared("seguridad")
    before = set(manifest_status(root)["agents"])
    assert "encore-sereno" in before
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert res["installed"] == [] and "Agentes instalados" not in res["text"]
    assert set(manifest_status(root)["agents"]) == before and events_of(root, "installed") == []


def test_start_prepares_without_ai_and_stamps_the_start_after(tmp_path):
    root = sub(tmp_path, "seguridad")
    accepted(root, "saber si es seguro")
    facts, scan = root / ENCORE_DIR / "facts.json", root / ENCORE_DIR / "security-legacy.json"
    assert not facts.exists() and not scan.exists()
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "empezar" and "ruta aceptada, falta empezar" in step["text"]
    assert "la persona ya aceptó. Empieza la etapa 1 de 1 ahora: encorelab medida start" in step["text"]
    info = assisted.resume_info(root, StateMachine(root).state)
    assert (info["open"], info["label"]) == (True, "aceptada, falta empezar")
    assert "Ya está aceptada y falta empezar la etapa 1 de 1." in info["lines"][0]
    res = start(root)
    route = assisted.load(root)
    stage = route["stages"][0]
    report = json.loads(scan.read_text(encoding="utf-8"))
    assert facts.is_file() and (root / INVENTARIO).is_file()
    assert stage["scans"] == {"security": report["at"]} and stage["prep_done"] == ["facts", "security"]
    assert cp._epoch(stage["started_at"]) >= cp._epoch(report["at"])
    assert (route["status"], stage["status"], stage["stopped"]) == ("en-curso", "en-curso", None)
    assert route["facts_at"] is not None and [e["type"] for e in route["events"]][-2:] == ["facts", "stage-start"]
    assert (res["ok"], res["stage"], res["total"], res["agent"], res["repeated"], res["stopped"], res["step"]) == (
        True, 1, 1, "encore-sereno", False, False, "etapa")
    assert res["prep_done"] == ["facts", "security"] and "code" not in res
    brief = res["brief"]
    assert res["text"] == ("Preparación sin IA: los hechos del sistema (inventario), el escaneo de seguridad\n\n"
                           + brief)
    assert brief.startswith("RUTA A LA MEDIDA · etapa 1 de 1: El Sereno (encore-sereno)\nPARA TI: lee el SKILL.md de "
                            "encore-sereno")
    for text in ("ronda", '"phase": "assisted"',
                 "encorelab medida close --handoff _encore_sdd/handoffs/ruta-01-etapa-1-encore-sereno.json",
                 "No corras encorelab state advance", "- Objetivo de la persona: «saber si es seguro»",
                 "El kernel va a comprobar estas entregas: el escaneo de seguridad al día · "
                 "_encore_sdd/seguridad/legado.md · tus claims en _encore_sdd/claims/encore-sereno.jsonl, verificadas"):
        assert text in brief, text
    assert brief.splitlines()[-1] == "REGLA: " + assisted.MODE_RULE["por-etapas"]
    assert not [mark for mark in PLACEHOLDERS if mark in brief]
    assert stage["delivers"] == [SEGURIDAD]
    assert stage["receives"] == [".encorelab/facts.json", INVENTARIO, ".encorelab/security-legacy.json"]
    assert stage["before"] == {"forward": False, "files": {}, "progress": [     # y el avance que había: ninguno
        {"agent": "encore-sereno", "existed": False, "value": None}]} and stage["units"] == []
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["text"], step["agent"]) == ("etapa", brief, "encore-sereno")
    info = assisted.resume_info(root, StateMachine(root).state)
    assert info["label"] == "en curso" and "Vas en la etapa 1 de 1: El Sereno (encore-sereno)." in info["lines"][0]
    assert info["lines"][1] == assisted.MODE_RULE["por-etapas"]
    # «ordenar»: la medida de antes queda con la forma que usa `encorelab quality`
    root = sub(tmp_path, "ordenar")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    quality = root / ENCORE_DIR / "quality.json"
    assert not quality.exists()
    res = start(root)
    assert res["prep_done"] == ["facts", "quality"] and "before" in json.loads(quality.read_text(encoding="utf-8"))
    # si alguien ya midió antes y después, no se toca
    root = sub(tmp_path, "medido")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    quality = write_json(root / ENCORE_DIR / "quality.json", {"before": {"files": 2}, "after": {"files": 2}})
    measured = quality.read_bytes()
    res = start(root)
    assert quality.read_bytes() == measured and res["prep_done"] == ["facts"] and res["ok"]


def test_start_twice_changes_nothing(tmp_path):
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")
    first = start(root)
    scan = old(root / ENCORE_DIR / "security-legacy.json")           # si se volviera a escribir, cambiaría su fecha
    facts = old(root / ENCORE_DIR / "facts.json")
    stamps = (scan.stat().st_mtime_ns, facts.stat().st_mtime_ns)
    stage = stage_of(root)
    before = route_file(root).read_bytes()
    second = start(root)
    assert (first["repeated"], second["repeated"], second["ok"]) == (False, True, True)
    assert second["brief"] == first["brief"]
    assert second["text"] == "Etapa ya empezada: este es el mismo encargo.\n\n" + first["brief"]
    again = stage_of(root)
    for key in ("started_at", "prep_done", "scans", "resumed_at", "status", "before", "stopped"):
        assert again[key] == stage[key], key
    assert (scan.stat().st_mtime_ns, facts.stat().st_mtime_ns) == stamps
    assert route_file(root).read_bytes() == before                   # sin nada detenido, ni siquiera guarda


def test_inventory_reading_survives_the_second_stage(tmp_path):
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    res = close_scout(root)
    assert (res["closed"], res["step"], res["finished"], res["stage"], res["total"]) == (True, "resumen", False, 1, 2)
    assert assisted.status_view(root, AGENTS_ROOT)["step"] == "resumen" == assisted.do_check(root, AGENTS_ROOT)["step"]
    for text in ("✓ etapa 1 de 2 cerrada:", "etapa 1 de 2 cerrada", "Sigue la etapa 2 de 2:",
                 "Escribe «continuar» cuando quieras seguir.", "Cuando diga «continuar»: encorelab medida start",
                 "PARA TI: Muéstrale esto y termina el turno. Si la etapa se cerró en este mismo turno, no sigas: espera "
                 "su «continuar». Cuando la persona escriba «continuar» después de ver este resumen: encorelab medida "
                 "start.",
                 "REGLA: " + assisted.MODE_RULE["por-etapas"]):
        assert text in res["text"], text
    assert assisted.next_step(root, AGENTS_ROOT)["text"] in res["text"]          # una sesión nueva lee lo mismo
    facts_at = assisted.load(root)["facts_at"]
    inventory = root / INVENTARIO
    kept = inventory.read_bytes()
    assert b"## Lectura del Scout" in kept
    facts = old(root / ENCORE_DIR / "facts.json")
    stamp = facts.stat().st_mtime_ns
    res = start(root)                                                # la etapa 2 también pide los hechos
    assert (res["stage"], res["agent"], res["prep_done"]) == (2, "encore-extract-soul", [])
    assert res["text"].startswith("Preparación sin IA: ninguna\n\n")
    assert inventory.read_bytes() == kept and facts.stat().st_mtime_ns == stamp
    res = close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    route = assisted.load(root)
    assert (res["finished"], route["status"], route["facts_at"]) == (True, "terminada", facts_at)
    assert inventory.read_bytes() == kept and len(events_of(root, "facts")) == 1


def test_seeds_for_archaeologist_and_greenfield(tmp_path):
    def checkpoint(root, agent):
        return StateMachine(root).state["checkpoints"][agent]

    def scout_done(name, part):
        """Ruta «entender una parte» con la etapa 1 cerrada: la que sigue es la de encore-archaeologist."""
        root = sub(tmp_path, name)
        accepted(root, NEUTRAL, necesitas="entender", alcance="parte", alcance_parte=part)
        close_scout(root)
        return root

    root = scout_done("cobros", "los cobros")
    res = start(root)
    assert (res["ok"], res["agent"], res["stage"]) == (True, "encore-archaeologist", 2)
    assert checkpoint(root, "encore-archaeologist")["modules_pending"] == "src/cobros"
    assert checkpoint(root, "encore-archaeologist")["modules_done"] == ""
    assert stage_of(root, 2)["units"] == ["src/cobros"]
    assert "Analiza solo la parte «los cobros»" in res["brief"] and "modules_pending`): src/cobros." in res["brief"]
    assert not [mark for mark in PLACEHOLDERS if mark in res["brief"]]
    # una parte que no calza con ninguna carpeta: se pide --units, y nada queda guardado
    root = scout_done("otra-parte", "la facturación")
    before = route_file(root).read_bytes()
    with rejected(1, "no sé qué carpetas corresponden a «la facturación»",
                  "encorelab medida start --units <carpeta,carpeta>", "src/cobros"):
        start(root)
    with rejected(1, "no conozco la carpeta «no/existe»", "Repite con: encorelab medida start --units"):
        start(root, units=["no/existe"])
    assert route_file(root).read_bytes() == before and stage_of(root, 2)["status"] == "pendiente"
    assert "encore-archaeologist" not in StateMachine(root).state.get("checkpoints", {})
    res = start(root, units=["src/cobros/"])
    assert res["ok"] and checkpoint(root, "encore-archaeologist")["modules_pending"] == "src/cobros"
    # todo el código en la carpeta principal: hay un solo módulo y no hace falta decir cuál
    root = sub(tmp_path, "plano", code=False)
    (root / "app.py").write_text("def cobrar(monto):\n    return round(monto, 2)\n", encoding="utf-8")
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    start(root)
    read_inventory(root)
    assert run_cli(root, "claims", "add", "--agent", "encore-scout", "--unit", "(root)", "--kind", "business_rule",
                   "--confidence", "confirmed", "--statement", "El cobro se redondea a dos decimales", "--evidence",
                   "app.py:1-2", "--stamp") == 0
    close(root, deliver(root, "encore-scout", [INVENTARIO]))
    from encorelab.facts.scanner import load_facts
    assert [m["path"] for m in load_facts(root)["modules"]] == ["(root)"]
    assert assisted.units_for(root, "los cobros", ["."]) == ["(root)"]
    assert assisted.units_for(root, "los cobros", None) == ["(root)"]
    with rejected(1, "no conozco la carpeta «src»", "Las que hay: la carpeta principal (.)"):
        assisted.units_for(root, "los cobros", ["src"])
    res = start(root)
    assert res["ok"] and checkpoint(root, "encore-archaeologist")["modules_pending"] == "(root)"
    assert stage_of(root, 2)["units"] == ["(root)"]
    # encore-greenfield: el modo guiado queda sembrado
    root = sub(tmp_path, "idea", code=False)
    route = accepted(root, "necesito ayuda con mi proyecto", tienes="idea", necesitas="especificar")
    assert [s["agent"] for s in route["stages"]] == ["encore-greenfield"]
    assert "checkpoints" not in StateMachine(root).state or "encore-greenfield" not in StateMachine(root).state["checkpoints"]
    assert start(root)["ok"] and checkpoint(root, "encore-greenfield")["mode"] == "guiado"


def test_close_rejects_a_delivery_from_another_agent(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si es seguro")
    start(root)
    reason = "esta entrega es de encore-dba y la etapa 1 es de encore-sereno"
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True, agent="encore-dba")
    before = route_file(root).read_bytes()
    with rejected(1, "cierre rechazado:\n  - " + reason) as info:
        close(root, handoff)
    assert info.value.data == {"reasons": [reason]}
    check = assisted.do_check(root, AGENTS_ROOT, handoff=str(handoff))           # el ensayo dice lo mismo
    assert (check["ok"], check["code"], check["reasons"]) == (False, 1, [reason])
    assert check["text"] == "✗ el cierre no pasaría:\n  - " + reason
    assert stage_of(root)["status"] == "en-curso" and route_file(root).read_bytes() == before
    assert not (root / assisted.LOCK_REL).exists()
    # proyectos con handoffs guardados antes de la 1.7.0: el nombre antiguo del agente vale como el de hoy
    other = sub(tmp_path, "nombre-antiguo")
    route = write_route(other, "en-curso", stages=[("encore-refactor", "hecha"),
                                                   {"agent": "encore-performance", "status": "en-curso"}])
    stage = route["stages"][1]
    h = {"agent": "encore-optimize", "phase": "assisted", "status": "completed", "artifacts": [],
         "summary": "Medí el costo del cálculo y dejé la mejora preparada.", "next": {"agent": "encorelab"}}
    assert not [r for r in assisted.close_reasons(other, route, stage, h) if "esta entrega es de" in r]
    assert "esta entrega es de encore-simplify y la etapa 2 es de encore-performance" in assisted.close_reasons(
        other, route, stage, dict(h, agent="encore-simplify"))


def test_close_rejects_files_older_than_the_stage(tmp_path):
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")
    start(root)
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True)
    old(root / SEGURIDAD)                                            # existe, pero es de antes de la etapa
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == [
        f"{SEGURIDAD} es anterior al inicio de la etapa: la entrega tiene que ser de esta etapa"]
    assert stage_of(root)["status"] == "en-curso"
    (root / SEGURIDAD).write_text("# Seguridad del sistema\n\nSin riesgos graves.\n", encoding="utf-8")
    res = close(root, handoff)
    assert (res["closed"], res["finished"], res["step"]) == (True, True, "confirmar")


def test_close_rejects_an_untouched_inventory(tmp_path):
    import hashlib
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    inventory = root / INVENTARIO
    stage = stage_of(root)
    assert stage["before"]["files"] == {INVENTARIO: hashlib.sha256(inventory.read_bytes()).hexdigest()}
    handoff = deliver(root, "encore-scout", [INVENTARIO], claims=True)
    os.utime(inventory)                                              # fecha de ahora, mismo contenido
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == [f"{INVENTARIO} no cambió después del inicio de la etapa"]
    assert stage_of(root)["status"] == "en-curso"
    read_inventory(root)
    res = close(root, handoff)
    assert res["closed"] and stage_of(root)["status"] == "hecha" and stage_of(root)["handoff"] == (
        "_encore_sdd/handoffs/001-encore-scout.json")


def test_close_rejects_missing_promised_files_and_wrong_phase(tmp_path, monkeypatch):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si es seguro")
    start(root)
    with rejected(2, "falta el handoff: encorelab medida close --handoff <archivo>"):          # T25
        assisted.do_close(root, AGENTS_ROOT, "")
    handoff = deliver(root, "encore-sereno", ["_encore_sdd/seguridad/notas.md"], claims=True)
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == [f"falta la entrega {SEGURIDAD} en artifacts"]
    stage, h = stage_of(root), {"agent": "encore-sereno", "phase": "assisted", "status": "completed",
                                "artifacts": [SEGURIDAD]}
    assert f"{SEGURIDAD} no existe" in assisted.close_reasons(root, assisted.load(root), stage, h)       # la nombra y no está
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], phase="ronda")
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == ['el handoff tiene que decir "phase": "assisted" (trae "ronda")']
    # un handoff que no se puede leer: es la única razón
    broken = root / "_encore_sdd" / "handoffs" / "roto.json"
    broken.write_text("{ esto no es json", encoding="utf-8")
    for bad in (root / "_encore_sdd" / "handoffs" / "no-existe.json", broken):
        with rejected(1, "cierre rechazado:\n  - no pude leer el handoff: ") as info:
            close(root, bad)
        assert len(info.value.data["reasons"]) == 1
        check = assisted.do_check(root, AGENTS_ROOT, handoff=str(bad))
        assert check["ok"] is False and len(check["reasons"]) == 1
    broken.unlink()
    assert stage_of(root)["status"] == "en-curso"
    # una ruta relativa al proyecto se encuentra aunque la carpeta actual sea otra
    good = deliver(root, "encore-sereno", [SEGURIDAD])
    rel = good.relative_to(root).as_posix()
    elsewhere = tmp_path / "otra-carpeta"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert assisted.do_check(root, AGENTS_ROOT, handoff=rel)["text"] == "✓ el cierre pasaría"
    res = assisted.do_close(root, AGENTS_ROOT, rel)
    assert res["closed"] and stage_of(root)["handoff"] == rel


def test_close_rejects_an_old_scan_and_unverified_claims(tmp_path):
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")
    start(root)
    claims = root / "_encore_sdd" / "claims" / "encore-sereno.jsonl"
    missing = "faltan las claims de esta etapa en _encore_sdd/claims/encore-sereno.jsonl"

    def reasons(handoff):
        with rejected(1, "cierre rechazado:") as info:
            close(root, handoff)
        assert stage_of(root)["status"] == "en-curso"
        return info.value.data["reasons"]

    handoff = deliver(root, "encore-sereno", [SEGURIDAD])            # sin ninguna claim
    assert not claims.exists() and reasons(handoff) == [missing]
    assert run_cli(root, "claims", "add", "--agent", "encore-sereno", *CLAIM) == 0
    old(claims)                                                      # claims de antes de la etapa: no cuentan
    assert reasons(handoff) == [missing]
    os.utime(claims)
    # el escaneo en disco es anterior al que corrió el kernel al empezar la etapa
    scan = root / ENCORE_DIR / "security-legacy.json"
    report = json.loads(scan.read_text(encoding="utf-8"))
    assert report["at"] == stage_of(root)["scans"]["security"]
    stale = ("el escaneo de seguridad en disco falta o es anterior al que corrió el kernel al empezar la etapa: "
             "vuelve a correrlo con encorelab security")
    write_json(scan, dict(report, at=ago(3600)))
    assert reasons(handoff) == [stale]
    scan.unlink()
    assert reasons(handoff) == [stale]
    write_json(scan, report)
    # una claim cuya evidencia ya no existe
    source = root / "src" / "ventas.py"
    text = source.read_text(encoding="utf-8")
    source.unlink()
    found = reasons(handoff)
    assert found == ["las claims de encore-sereno no pasan la verificación: un problema. El detalle: encorelab verify"]
    source.write_text(text, encoding="utf-8")
    assert close(root, handoff)["closed"] is True


@pytest.mark.parametrize("case", ["greenfield", "refactor", "debugger"])
def test_report_stage_rejects_extra_deliveries(tmp_path, case):
    root = tmp_path
    if case == "greenfield":                                         # llegó al código: apareció la carpeta nueva
        project(root, code=False)
        accepted(root, "necesito ayuda con mi proyecto", tienes="idea", necesitas="especificar")
        start(root)
        handoff = deliver(root, "encore-greenfield", ["_encore_sdd/prd.md", "_encore_sdd/sdd/cobros.md"])
        extra = root / "_encore_forward"
        extra.mkdir()
        reason = "apareció la carpeta _encore_forward/: esta etapa no llega al código"
    elif case == "refactor":                                         # transformó, y solo tenía que hacer el inventario
        project(root)
        accepted(root, NEUTRAL, necesitas="ordenar", resultado="informe")
        start(root)
        handoff = opportunities(root)
        extra = root / "_encore_refactor" / "ventas" / "transformations" / "OPP-001" / "transformation.md"
        extra.parent.mkdir(parents=True)
        extra.write_text("---\nstate: proposed\n---\n", encoding="utf-8")
        reason = ("hay un transformation.md nuevo (_encore_refactor/ventas/transformations/OPP-001/transformation.md): "
                  "esta etapa entrega un informe, no cambios")
    else:                                                            # corrigió, y solo tenía que registrar la falla
        project(root)
        accepted(root, NEUTRAL, necesitas="arreglar", resultado="informe")
        start(root)
        rel = bug_file(root, "status: resolved   # open | active | resolved")
        handoff = deliver(root, "encore-debugger", [rel])
        extra = root / rel
        reason = f"hay un bug corregido en esta etapa ({rel}): esta etapa no corrige"
    assert stage_of(root)["kind"] != "cambios"
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == [reason]
    assert stage_of(root)["status"] == "en-curso"
    # sin la entrega de más, la misma etapa cierra
    if case == "greenfield":
        extra.rmdir()
    elif case == "refactor":
        extra.unlink()
    else:
        bug_file(root, "status: open   # open | active | resolved")
    res = close(root, handoff)
    assert res["closed"] and res["result"] is None and stage_of(root)["status"] == "hecha"


@pytest.mark.parametrize("mode", ["por-etapas", "seguidas"])
def test_blocked_delivery_stops_the_route_in_both_modes(tmp_path, mode):
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo=mode)
    start(root)
    first = stage_of(root)
    alias, started = first["alias"], first["started_at"]
    question = "¿Cuál de las dos carpetas de ventas es la que está en uso?"
    # sin `verification` y con una entrega que no existe: detiene igual, no pasa por la validación del handoff
    handoff = write_json(root / "_encore_sdd" / "handoffs" / "001-encore-scout.json", {
        "agent": "encore-scout", "phase": "assisted", "status": "blocked", "summary": "No pude seguir.",
        "artifacts": ["_encore_sdd/no-existe.md"], "open_questions": [question, "¿y la otra?"],
        "risks": ["puede que se analice la carpeta equivocada"], "next": {"agent": "human"}})
    check = assisted.do_check(root, AGENTS_ROOT, handoff=str(handoff))
    assert check["ok"] and check["reasons"] == [] and "la etapa quedaría detenida, no cerrada" in check["text"]
    res = close(root, handoff)
    route = assisted.load(root)
    stage = route["stages"][0]
    assert (res["ok"], res["code"], res["stopped"], res["closed"], res["why"], res["step"]) == (
        False, 1, True, False, question, "detenida")
    # la primera línea y, después, el paso «ruta detenida» entero (quinta corrección): ahí va qué hacer y cómo seguir
    assert res["text"] == (f"RUTA DETENIDA en la etapa 1 de 2 ({alias}): {question}\n\n"
                           + assisted.next_step(root, AGENTS_ROOT)["text"])
    assert "termina el turno" in res["text"]
    assert "Cuando se resuelva: encorelab medida start (retoma la etapa)." in after_line(res["text"])
    assert (route["status"], route["mode"], stage["status"], stage["started_at"]) == ("en-curso", mode, "en-curso", started)
    assert stage["stopped"] == {"at": stage["stopped"]["at"], "status": "blocked",
                                "handoff": "_encore_sdd/handoffs/001-encore-scout.json", "why": question}
    last = route["events"][-1]
    assert (last["type"], last["n"], last["status"]) == ("stage-stopped", 1, "blocked")
    assert cp.route_state(root)["stopped"] is True
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "detenida" and f"La etapa 1 ({alias}) quedó detenida: {question}\n" in step["text"]
    assert "ruta detenida en la etapa 1 de 2" in step["text"]
    info = assisted.resume_info(root, StateMachine(root).state)
    assert f"La etapa está detenida: {question}" in info["lines"][0]
    # detenida se espera a la persona en los dos modos: la regla de «seguidas» (no preguntar y seguir) no se dicta
    rule = [assisted.MODE_RULE[mode]] if mode == "por-etapas" else []
    assert ("REGLA: " + assisted.MODE_RULE["por-etapas"] in step["text"]) == (mode == "por-etapas")
    assert "ETAPAS SEGUIDAS" not in step["text"] and "no le preguntes a la persona" not in step["text"]
    assert info["lines"][1:] == rule and decide(ASK, root) is None and cp.stop_reason({}, root) is None
    assert f"detenida: {question}" in assisted.status_view(root, AGENTS_ROOT)["text"]
    # retomar: el mismo encargo, sin la marca, y la hora de retomada pasa a ser la que mira el Stop
    res = start(root)
    stage = stage_of(root)
    assert (res["ok"], res["repeated"], res["step"]) == (True, True, "etapa")
    assert (stage["stopped"], stage["started_at"], stage["status"]) == (None, started, "en-curso")
    assert stage["resumed_at"] and events_of(root, "stage-resume") == [assisted.load(root)["events"][-1]]
    seen = cp.route_state(root)
    assert (seen["since"], seen["stopped"], seen["running"]) == (stage["resumed_at"], False, True)
    # `partial` detiene igual, con el primer riesgo como motivo
    partial = deliver(root, "encore-scout", [], status="partial", risks=["falta revisar la carpeta de cobros"])
    res = close(root, partial)
    stage = stage_of(root)
    assert (res["code"], res["stopped"], res["closed"]) == (1, True, False)
    assert (stage["status"], stage["stopped"]["status"], stage["stopped"]["why"]) == (
        "en-curso", "partial", "falta revisar la carpeta de cobros")
    assert stage["stopped"]["handoff"] == partial.relative_to(root).as_posix()
    # una pregunta abierta que no es un texto: se muestra tal cual, recortada
    start(root)
    odd = {"q": "x" * 400}
    res = close(root, deliver(root, "encore-scout", [], status="blocked", open_questions=[odd]))
    assert res["why"] == str(odd)[:300] and stage_of(root)["stopped"]["why"] == str(odd)[:300]
    assert len(events_of(root, "stage-stopped")) == 3 and assisted.load(root)["status"] == "en-curso"


def test_code_stage_result_is_read_from_the_files(tmp_path):
    root = tmp_path
    project(root)
    route = write_route(root, "en-curso", stages=[
        ("encore-refactor", "hecha"), {"agent": "encore-restructure", "status": "en-curso", "kind": "cambios"}])
    stage = route["stages"][1]
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    paper = root / folder / "transformation.md"
    paper.parent.mkdir(parents=True)
    h = {"artifacts": [f"{folder}/transformation.md"]}

    def result():
        return assisted.code_result(root, stage, h)

    paper.write_text("---\nstate: applied\ngreen_after: true\n---\n\n# Cambio\n", encoding="utf-8")
    allow_edits(root, True)
    assert result() == ("aplicado", [])
    allow_edits(root, False)                                         # dice que aplicó, y el proyecto no lo permite
    status, reasons = result()
    assert status == "aplicado" and len(reasons) == 1 and "no permite tocar el código" in reasons[0]
    paper.write_text("---\nstate: proposed\ngreen_after: false\n---\n", encoding="utf-8")
    status, reasons = result()
    assert status == "preparado" and reasons == [
        "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)"]
    (root / folder / "CHG-001.diff").write_text("--- a/src/ventas.py\n+++ b/src/ventas.py\n", encoding="utf-8")
    assert result() == ("preparado", [])
    # mayúsculas, un comentario en la misma línea y claves con sangría se leen igual
    allow_edits(root, True)
    paper.write_text("---\n  state: Applied   # proposed | applied\n  green_after: True\n---\n", encoding="utf-8")
    assert assisted.front_matter(paper) == {"state": "Applied", "green_after": "True"}
    assert result() == ("aplicado", [])
    assert assisted.front_matter(root / "no-existe.md") == {} and assisted.front_matter(root / "src" / "ventas.py") == {}
    # una etapa que no cambia código no tiene resultado
    assert assisted.code_result(root, route["stages"][0], h) == (None, [])
    # encore-debugger-fix: se lee del `bug.md`
    fix = write_route(root, "en-curso", stages=[
        ("encore-debugger", "hecha"), {"agent": "encore-debugger-fix", "status": "en-curso", "kind": "cambios"}])["stages"][1]
    rel = bug_file(root, "status: resolved    # open | active | resolved\nresolution_kind: fixed")
    assert assisted.front_matter(root / rel)["status"] == "resolved"
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == ("aplicado", [])
    bug_file(root, "status: active")
    status, reasons = assisted.code_result(root, fix, {"artifacts": [rel]})
    assert status == "preparado" and reasons == [
        "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (fix/CHG-NNN.diff)"]
    patch = root / rel
    (patch.parent / "fix").mkdir()
    (patch.parent / "fix" / "CHG-001.diff").write_text("--- a/src/cobros/pagos.py\n", encoding="utf-8")
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == ("preparado", [])


@pytest.mark.parametrize("verb, agent", [
    ("restructure", "encore-restructure"), ("optimize", "encore-performance"), ("Restructure", "encore-restructure"),
    ("prune", None), ("", None), ("inventar", "rechazo")])
def test_pending_stage_is_fixed_at_the_close_of_the_inventory(tmp_path, verb, agent):
    root = tmp_path
    project(root)
    route = accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    assert [s["agent"] for s in route["stages"]] == ["encore-refactor", None]
    assert route["stages"][1]["choice"] == {"from": list(assisted.CHOICE_FROM), "decided_at_close_of": 1,
                                            "decided": None}
    start(root)
    order, verbs = (("OPP-001", "OPP-002"), (verb, "simplify")) if verb else ((), ())
    handoff = opportunities(root, order, verbs)
    if agent == "rechazo":                                           # un tipo que no existe: el cierre no pasa
        with rejected(1, "cierre rechazado:") as info:
            close(root, handoff)
        assert info.value.data["reasons"] == ["la oportunidad OPP-001 trae un tipo que no conozco: inventar"]
        assert stage_of(root)["status"] == "en-curso" and stage_of(root, 2)["agent"] is None
        return
    res = close(root, handoff)
    route = assisted.load(root)
    card = route["stages"][0]["card"]
    if agent is None:                                                # nada que ordenar, o borrar: la ruta se acorta
        why = "prune" if verb else "sin-oportunidades"
        assert (res["finished"], res["total"], res["step"]) == (True, 1, "confirmar")
        assert (route["status"], len(route["stages"])) == ("terminada", 1)
        assert [e["why"] for e in events_of(root, "shortened")] == [why] and events_of(root, "choice") == []
        assert len(card["notes"]) == 1 and "la ruta termina aquí" in card["notes"][0]
        assert ("_encore_refactor/ventas/" in card["notes"][0]) == (why == "prune")
        assert card["notes"][0] in res["text"] and "✓ etapa 1 de 1 cerrada" in res["text"]
        assert card["notes"][0] in assisted.render_final(root, route)
        return
    second = route["stages"][1]
    low = verb.lower()
    assert (second["agent"], second["status"], second["n"]) == (agent, "pendiente", 2)
    assert (second["choice"]["decided"]["opportunity"], second["choice"]["decided"]["verb"]) == ("OPP-001", low)
    assert second["alias"] == assisted.FICHA_TEXT[agent]["alias"] and second["kind"] == "cambios"
    choice = events_of(root, "choice")
    assert len(choice) == 1 and events_of(root, "shortened") == []
    assert (choice[0]["n"], choice[0]["agent"], choice[0]["opportunity"], choice[0]["verb"]) == (2, agent, "OPP-001", low)
    assert card["notes"][0] == (f"La etapa 2 la hace {second['alias']}: la primera oportunidad del inventario es "
                                f"{assisted.VERB_WORDS[low]} (OPP-001).")
    if agent == "encore-performance":                                # ese límite se dice en cuanto se sabe
        assert card["notes"][1:] == ["La mejora se mide solo si tu proyecto se puede ejecutar aquí; si no, queda "
                                     "declarada, sin medir."]
    else:
        assert card["notes"][1:] == []
    assert (res["finished"], res["total"], route["status"], res["step"]) == (False, 2, "en-curso", "resumen")
    assert all(note in res["text"] for note in card["notes"])
    brief = start(root)["brief"]
    assert f"({agent})" in brief.splitlines()[0] and "oportunidad OPP-001 del contexto «ventas»" in brief
    assert assisted.PERMISO_TEXT[False] in brief and not [mark for mark in PLACEHOLDERS if mark in brief]


def test_last_close_finishes_the_route_and_lists_agent_decisions(tmp_path):
    from encorelab import decisions
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    res = close_scout(root)
    assert (res["step"], res["finished"], res["status"]) == ("empezar", False, "en-curso")     # seguidas: no espera
    assert "sigue la etapa 2 de 2" in res["text"]
    for same in (assisted.status_view(root, AGENTS_ROOT), assisted.do_check(root, AGENTS_ROOT),
                 assisted.do_mode(root, AGENTS_ROOT, None, None, "asistente")):
        assert same["step"] == "empezar", same["action"]             # el mismo paso que dicta `next`
    # quinta corrección: el paso trae la tarjeta de la etapa cerrada, para mostrarla como aviso sin esperar
    assert f"{NEXT_YOU}\n" in res["text"]                           # B14: termina en punto y fija el orden
    start(root)
    assert run_cli(root, "decide", "add", "--question", "¿Qué formato uso para la esencia?", "--chosen",
                   "un solo archivo", "--why", "es lo que pide el encargo de esta etapa", "--agent",
                   "encore-extract-soul") == 0
    made = decisions.load(root)[0]["id"]
    res = close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    route = assisted.load(root)
    assert (res["finished"], res["status"], res["step"], route["status"]) == (True, "terminada", "confirmar", "terminada")
    assert route["finished_at"] and route["events"][-1]["type"] == "finished"
    for text in ("✓ etapa 2 de 2 cerrada:", "ruta terminada, falta la confirmación",
                 "Ruta a la medida terminada · 2 etapas", "Pediste: «quiero entender qué hace mi sistema»",
                 "Se tomó 1 decisión sin preguntarte:",
                 f"  · {SOUL}: ¿Qué formato uso para la esencia? → un solo archivo\n{ASK_ME}\n",
                 "Tus entregas quedaron en _encore_sdd/: inventory.md y esencia.md.\n"
                 "El detalle de la ruta está en _encore_sdd/ruta-a-la-medida.md.\n"
                 f"{LAST_LINE}\n",
                 "Al empezar dijimos cómo ibas a saber que quedó bien: «poder explicar con mis palabras qué hace el "
                 "sistema y cómo está armado». ¿Se cumplió?",
                 "DESPUÉS: encorelab medida answer exito-final <si, en-parte o no> --by human"):
        assert text in res["text"], text
    # la tarjeta de la última etapa ya no va suelta (quinta corrección): su decisión se lee en el resumen final
    assert "Decidió sin preguntarte" not in res["text"] and made not in res["text"]          # B1: sin códigos
    assert "(encore-extract-soul)" not in res["text"]                                          # ni nombres internos
    assert lines_of(res["text"], "PARA TI")[0].endswith(assisted._DECISIONS_YOU)             # cómo se cambia: al asistente
    assert route["stages"][1]["card"]["decisions"] == [made] and route["stages"][0]["card"]["decisions"] == []
    assert route["success"]["met"] is None and cp.route_state(root)["confirm"] is True
    context = (root / "_encore_sdd" / "inputs" / "contexto.md").read_text(encoding="utf-8")
    ended = assisted.when(route["finished_at"])[:10]                 # la fecha local, que es la que se muestra
    assert f"- **Estado:** ruta terminada el {ended}. La línea «Camino» de arriba vuelve a valer." in context
    assert "- **Aviso:**" not in context and context.count(assisted.CONTEXT_BEGIN) == 1
    info = assisted.resume_info(root, StateMachine(root).state)
    assert info["lines"][1:] == [FINISHED_YOU,
                                 "La ruta a tu medida terminó. Falta que digas si quedó bien: `encorelab medida next`."]
    assert info["lines"][0].startswith("Ruta a la medida: terminó el ") and info["confirm"] is True
    assert "». Falta decir si quedó bien. El detalle: _encore_sdd/ruta-a-la-medida.md." in info["lines"][0]
    with rejected(1, "la ruta ya terminó: no quedan etapas"):                        # T17
        start(root)
    with rejected(2, "decir si quedó bien es solo de la persona (--by human)"):
        assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="encore-extract-soul", via="asistente")
    assert assisted.load(root)["success"]["met"] is None
    res = assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    success = assisted.load(root)["success"]
    assert (success["met"], success["confirmed_by"], success["confirmed_via"]) == ("si", "human", "asistente")
    assert success["at"] and cp.route_state(root)["confirm"] is False
    assert res["text"].splitlines()[:4] == ["✓ anotado: Sí", "", "RUTA A LA MEDIDA · ruta cerrada", CLOSED_YOU]
    assert pasted(res["text"]) == ["Anotado: se cumplió. La ruta quedó cerrada.\n"
                                   f"Si quieres otra ruta a tu medida, escribe {assisted.SLASH_BOTH}."]
    assert (res["step"], res["next"], res["status"]) == ("terminada", None, "terminada")     # no hay paso siguiente
    confirmed = events_of(root, "confirmed")
    assert len(confirmed) == 1 and (confirmed[0]["met"], confirmed[0]["by"], confirmed[0]["via"]) == (
        "si", "human", "asistente")
    assert "se cumplió" in assisted.status_view(root, AGENTS_ROOT)["text"]
    info = assisted.resume_info(root, StateMachine(root).state)      # confirmada: `resume` la cuenta, sin pendientes
    assert len(info["lines"]) == 2 and "». Se cumplió. El detalle: " in info["lines"][0] and "confirm" not in info
    step = assisted.next_step(root, AGENTS_ROOT)                     # ya confirmada: lo que sigue es una ruta nueva
    assert (step["step"], step["question"]["id"]) == ("pregunta", "objetivo")
    assert f"PARA TI: la ruta anterior terminó el {ended}. Esta pregunta empieza una ruta nueva" in step["text"]


def test_stage_cards_live_in_the_route_file(tmp_path):
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")
    start(root)
    cards = root / ENCORE_DIR / "cards.json"
    assert not cards.exists()
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True, risks=["la clave está en el código"],
                      open_questions=["¿quién cambia la clave?"])
    before = route_file(root).read_bytes()
    check = assisted.do_check(root, AGENTS_ROOT, handoff=str(handoff))           # el ensayo no cierra ni guarda
    assert (check["ok"], check["text"], check["reasons"]) == (True, "✓ el cierre pasaría", []) and "code" not in check
    assert route_file(root).read_bytes() == before and stage_of(root)["card"] is None
    res = close(root, handoff)
    route = assisted.load(root)
    stage = route["stages"][0]
    card = stage["card"]
    assert set(card) == {"n", "agent", "alias", "closed_at", "summary", "artifacts", "result", "risks",
                         "open_questions", "decisions", "decisions_file", "prepared", "notes"}
    assert card["decisions_file"] is None                            # sin decisiones no hay archivo que nombrar
    assert card["prepared"] == []                                    # ni cambio preparado en una etapa de informe
    assert (card["n"], card["agent"], card["alias"], card["closed_at"], card["summary"]) == (
        1, "encore-sereno", "El Sereno", stage["finished_at"], stage["summary"])
    assert (card["artifacts"], card["result"], card["decisions"], card["notes"]) == ([SEGURIDAD], None, [], [])
    assert (card["risks"], card["open_questions"]) == (["la clave está en el código"], ["¿quién cambia la clave?"])
    assert not cards.exists()                                        # las tarjetas del ciclo no se tocan
    summary = assisted.render_stage_summary(root, route, stage)
    assert stage["summary"] == "Trabajo de encore-sereno hecho y entregado en esta etapa."      # así lo guarda
    shown = "Trabajo de El Sereno hecho y entregado en esta etapa."  # y así se le muestra: sin el nombre interno
    assert summary.splitlines() == ["Etapa 1 de 1 cerrada · El Sereno", f"Hizo: {shown}",
                                    f"Entregó: {SEGURIDAD}", "Riesgos: la clave está en el código.",
                                    "Quedó abierto: ¿quién cambia la clave?"]
    # la última etapa: su tarjeta no va suelta, y los riesgos y lo abierto se leen dentro del resumen final
    assert res["text"].startswith("✓ etapa 1 de 1 cerrada: El Sereno\n\nRUTA A LA MEDIDA · ruta terminada, falta la "
                                  "confirmación\n") and summary not in res["text"] and res["card"] == card
    assert ("  1. El Sereno: " + shown + "\n     Riesgos: la clave está en el código.\n     Quedó abierto: "
            "¿quién cambia la clave?\n") in pasted(res["text"])[0]
    assert assisted.render_cards(root, route) == summary + "\n\nRuta a la medida · etapas hechas: 1 de 1"
    # con un `cards.json` del ciclo ya en disco, queda con los mismos bytes
    other = tmp_path / "con-tarjetas"
    other.mkdir()
    project(other)
    accepted(other, "saber si es seguro")
    cards = other / ENCORE_DIR / "cards.json"
    cards.write_text('{"schema": "encorelab.cards/1", "cards": []}\n', encoding="utf-8")
    kept = cards.read_bytes()
    start(other)
    assert close(other, deliver(other, "encore-sereno", [SEGURIDAD], claims=True))["closed"]
    assert cards.read_bytes() == kept and stage_of(other)["card"]["n"] == 1


def test_readable_copy_and_status_tell_the_same_story(tmp_path):
    root = tmp_path
    project(root)
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "es mucho para mí")
    answer_pending(root, tamano="mas")
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    copy = root / "_encore_sdd" / "ruta-a-la-medida.md"

    def same_story(mark, words):
        """La copia para leer y `status` dicen lo mismo de cada etapa, y mirar no escribe nada."""
        before = (route_file(root).read_bytes(), copy.read_bytes())
        view = assisted.status_view(root, AGENTS_ROOT)
        assisted.next_step(root, AGENTS_ROOT)
        assert (route_file(root).read_bytes(), copy.read_bytes()) == before
        readable = copy.read_text(encoding="utf-8")
        lines = view["text"].splitlines()
        assert view["text"] == assisted.render_status(view) and "Propuestas: 2, rechazadas: 1" in lines
        assert "### Versión 1 · rechazada · motivo: «es mucho para mí»" in readable
        assert "### Versión 2 · aceptada" in readable
        assert readable.count("| Etapa | Quién la hace | Por qué está | Qué recibe | Qué entrega |") == 2
        assert "| Etapa | Quién la hace | Estado | Empezó | Terminó | Qué entregó |" in readable
        stages = view["route"]["stages"]
        assert [s["agent"] for s in stages] == ["encore-extract-soul"]
        for stage in stages:
            who = stage["alias"]                    # como se le dice a la persona: sin el nombre interno
            assert [line for line in lines if line.startswith(f"  {mark} {stage['n']}. {who} · {words}")], lines
            assert stage["agent"] not in "\n".join(lines)
            assert [line for line in readable.splitlines()
                    if line.startswith(f"| {stage['n']} | {stage['alias']} | {words.split(' desde')[0]} |")], readable
        return view

    view = same_story("○", "pendiente")
    assert view["text"].splitlines()[0] == "Ruta a la medida · aceptada, falta empezar · ruta 1"
    assert (view["status"], view["exists"], view["damaged"], view["available"]) == ("aceptada", True, False, True)
    start(root)
    view = same_story("▶", "en curso desde")
    assert "Cómo se recorre: por etapas" in view["text"].splitlines()
    close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    view = same_story("✓", "hecha")
    assert view["text"].splitlines()[0] == "Ruta a la medida · terminada · ruta 1"
    assert "- Estado: terminada" in copy.read_text(encoding="utf-8")
    assert [line for line in view["text"].splitlines() if line.startswith("Criterio: «")
            and line.endswith("» · falta tu respuesta")]


CHANGES = [      # regla, respuestas, agente de la etapa que cambia código
    ("R8", {"necesitas": "ordenar", "resultado": "cambios"}, "encore-restructure"),
    ("R9", {"necesitas": "rapido"}, "encore-performance"),
    ("R11", {"necesitas": "arreglar", "resultado": "cambios"}, "encore-debugger-fix"),
]


@pytest.mark.parametrize("rule, answers, changer", CHANGES, ids=[c[0] for c in CHANGES])
@pytest.mark.parametrize("allowed", [False, True])
def test_changes_route_warns_before_accept(tmp_path, rule, answers, changer, allowed):
    root = tmp_path
    project(root)
    allow_edits(root, allowed)
    interview(root, NEUTRAL, limites="nada", **answers)
    res = assisted.do_propose(root, AGENTS_ROOT)
    version = assisted.load(root)["versions"][0]
    mine, other = (assisted.N_APLICA, assisted.N_CAMBIOS) if allowed else (assisted.N_CAMBIOS, assisted.N_APLICA)
    assert (version["rule"], version["outcome"], res["outcome"]) == (rule, "ruta-con-aviso", "ruta-con-aviso")
    assert mine in version["notices"] and other not in version["notices"]
    assert (assisted.N_MEDIR in version["notices"]) == (rule == "R9")
    shown = assisted.render_proposal(assisted.load(root))
    table = shown.index("| Etapa | Quién la hace |")
    for notice in version["notices"]:
        assert shown.index(f"Aviso: {notice}") < table
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    # la etapa 1 no cambia código: su encargo no habla del permiso
    first = start(root)
    assert "allowLegacyEdits" not in first["brief"] and "no permite que un agente toque el código" not in first["brief"]
    if rule == "R11":
        close(root, deliver(root, "encore-debugger", [bug_file(root)]))
    else:
        close(root, opportunities(root, ("OPP-001",), ("optimize" if rule == "R9" else "restructure",)))
    # el permiso se lee al empezar la etapa que cambia código, no al aceptar
    allow_edits(root, not allowed)
    res = start(root)
    assert (res["agent"], res["stage"]) == (changer, 2)
    assert assisted.PERMISO_TEXT[not allowed] in res["brief"] and assisted.PERMISO_TEXT[allowed] not in res["brief"]
    assert not [mark for mark in PLACEHOLDERS if mark in res["brief"]]
    assert "{permiso}" not in stage_of(root, 2)["brief"]


def test_nothing_runs_before_accept(tmp_path):
    root = tmp_path / "proyecto"
    (root / "src").mkdir(parents=True)
    (root / "src" / "ventas.py").write_text("def total(precios):\n    return sum(precios)\n", encoding="utf-8")
    (root / "src" / "datos.py").write_text("import sqlite3\n\n\ndef abrir(ruta):\n    return sqlite3.connect(ruta)\n",
                                           encoding="utf-8")
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    if not context.exists():
        context.parent.mkdir(parents=True, exist_ok=True)
        context.write_text("# Contexto del proyecto\n", encoding="utf-8")
    watched = [root / ENCORE_DIR / "manifest.json", root / ENCORE_DIR / "state.json", root / ENCORE_DIR / "setup.json",
               context]
    before = [p.read_bytes() for p in watched]
    interview(root, "saber si es seguro")
    assert assisted.load(root)["detected"]["database"] is True
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-sereno"]
    redo(root, "falta la base de datos")
    answer_pending(root, agregar="base-de-datos")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-dba", "encore-sereno"]
    route = assisted.load(root)
    assert (route["status"], len(route["versions"]), route["stages"], route["facts_at"]) == ("propuesta", 2, [], None)
    for name in ("facts.json", "security-legacy.json", "db-legacy.json", "quality.json"):
        assert not (root / ENCORE_DIR / name).exists(), name
    assert not (root / INVENTARIO).exists()
    assert [p.read_bytes() for p in watched] == before
    with rejected(1, "falta que la persona acepte la propuesta: encorelab medida accept --by human"):     # T16
        start(root)
    with rejected(1, "no hay una etapa en curso"):                                   # T18
        close(root, "handoff.json")
    assert [p.read_bytes() for p in watched] == before and assisted.load(root)["status"] == "propuesta"


def test_fixed_briefs_travel_in_seguidas(tmp_path):
    def bullet(brief):
        found = [line for line in brief.splitlines() if line.startswith("- Si el SKILL.md de ")]
        assert len(found) == 1
        return found[0]

    assert assisted.MODE_RULE["seguidas"].startswith("ETAPAS SEGUIDAS: ")
    assert assisted.MODE_RULE["por-etapas"].startswith("POR ETAPAS: ")
    for name, answers, agent, words in (
            ("ordenar", {"necesitas": "ordenar", "resultado": "cambios"}, "encore-refactor", "No enrutes"),
            ("arreglar", {"necesitas": "arreglar", "resultado": "cambios"}, "encore-debugger", "no corrijas")):
        root = sub(tmp_path, name)
        route = accepted(root, NEUTRAL, limites="nada", modo="seguidas", **answers)
        assert (route["mode"], len(route["stages"])) == ("seguidas", 2)
        res = start(root)
        brief = res["brief"]
        assert res["agent"] == agent and words in brief
        assert brief.splitlines()[-1] == "REGLA: " + assisted.MODE_RULE["seguidas"]
        assert bullet(brief).endswith("No le preguntes a la persona.")
        assert assisted.next_step(root, AGENTS_ROOT)["text"] == brief
    # una sola etapa no puede ir en `seguidas`
    root = sub(tmp_path, "idea", code=False)
    route = accepted(root, "necesito ayuda con mi proyecto", tienes="idea", necesitas="especificar")
    assert [s["agent"] for s in route["stages"]] == ["encore-greenfield"]
    assert route["mode"] == "por-etapas" and assisted.answer_of(route, "modo") is None
    with rejected(1, "la ruta tiene una sola etapa: no hay otra forma de recorrerla"):         # T20
        assisted.do_mode(root, AGENTS_ROOT, "seguidas", by="human", via="asistente")
    brief = start(root)["brief"]
    assert "ni llegues al código" in brief and "«necesito ayuda con mi proyecto»" in brief
    assert brief.splitlines()[-1] == "REGLA: " + assisted.MODE_RULE["por-etapas"]
    assert bullet(brief).endswith("A la persona pregúntale solo lo que de verdad decide ella.")
    assert StateMachine(root).state["checkpoints"]["encore-greenfield"]["mode"] == "guiado"


def test_single_mode_need_skips_the_mode_question(tmp_path, monkeypatch):
    answers = {"necesitas": "ordenar", "resultado": "cambios", "limites": "nada"}
    # sin el parche, esa ruta pregunta cómo recorrerla, con sus dos opciones
    free = sub(tmp_path, "dos-modos")
    asked = []
    route = interview(free, NEUTRAL, asked, **answers)
    assert asked[-1] == "modo" and [v for v, _ in assisted.options_for(route, "modo")] == ["por-etapas", "seguidas"]
    assisted.do_propose(free, AGENTS_ROOT)
    assisted.do_accept(free, AGENTS_ROOT, by="human", via="asistente")
    shown = assisted.do_mode(free, AGENTS_ROOT, None, None, None)
    assert (shown["mode"], shown["changed"]) == ("por-etapas", False)
    assert shown["text"] == "Ruta a la medida · cómo se recorre: por etapas"
    with rejected(2, "no existe el modo 'rapido'. Los modos de la ruta son: por-etapas, seguidas"):       # T26
        assisted.do_mode(free, AGENTS_ROOT, "rapido", by="human", via="asistente")
    with rejected(2, "cambiar cómo se recorre la ruta es solo de la persona (--by human)"):
        assisted.do_mode(free, AGENTS_ROOT, "seguidas", by="encore-refactor", via="asistente")
    before = route_file(free).read_bytes()
    same = assisted.do_mode(free, AGENTS_ROOT, "por-etapas", by="human", via="asistente")
    assert same["changed"] is False and route_file(free).read_bytes() == before
    res = assisted.do_mode(free, AGENTS_ROOT, "seguidas", by="human", via="asistente")
    assert (res["mode"], res["changed"], assisted.load(free)["mode"]) == ("seguidas", True, "seguidas")
    assert res["text"] == ("✓ desde ahora la ruta se recorre así: todas las etapas seguidas\n"
                           + assisted.MODE_RULE["seguidas"])
    event = events_of(free, "mode")[0]
    assert (event["from"], event["to"], event["by"], event["via"]) == ("por-etapas", "seguidas", "human", "asistente")
    assert cp.effective_mode(free, StateMachine(free).state) == "etapa"
    # con un solo modo permitido para ese trabajo, la pregunta no se hace
    monkeypatch.setitem(assisted.NEEDS["ordenar"], "modes", ("por-etapas",))
    root = sub(tmp_path, "un-modo")
    asked = []
    route = interview(root, NEUTRAL, asked, **answers)
    assert "modo" not in asked and assisted.answer_of(route, "modo") is None
    skipped = {s["id"]: s["why"] for s in route["interview"]["skipped"]}
    assert skipped["modo"] == "en esta versión ese trabajo se recorre solo por etapas"
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor", "por-definir"]
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "propuesta"          # tampoco se pregunta después
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert (route["mode"], len(route["stages"]), route["status"]) == ("por-etapas", 2, "aceptada")
    with rejected(1, "en esta versión ese trabajo se recorre solo por etapas"):      # T34
        assisted.do_mode(root, AGENTS_ROOT, "seguidas", by="human", via="asistente")
    assert assisted.load(root)["mode"] == "por-etapas" and events_of(root, "mode") == []


# ------------------------------------------------------------------ paquete C: CLI e integración
from encorelab import cli, export                   # noqa: E402  (lo usa solo este bloque)


def medida(root, *args):
    return run_cli(root, "medida", *args)


def said(capsys, root, *args, code=0):
    """Corre `encorelab medida …` y devuelve lo que imprimió, `(stdout, stderr)`. Exige ese código de salida."""
    capsys.readouterr()
    got = medida(root, *args)
    out = capsys.readouterr()
    assert got == code, (got, out.out, out.err)
    return out.out, out.err


def told(capsys, root, *args, code=0):
    """Lo mismo con `--json`: devuelve la respuesta ya leída."""
    return json.loads(said(capsys, root, *args, "--json", code=code)[0])


def after_line(text):
    """La línea `DESPUÉS:` de un paso, que dice el comando que sigue."""
    found = [line for line in text.splitlines() if line.startswith("DESPUÉS: ")]
    assert len(found) == 1, text
    return found[0]


@pytest.mark.parametrize("args", [("next",), ("answer", "objetivo", "x"), ("accept", "--by", "human"), ("status",)],
                         ids=["next", "answer", "accept", "status"])
def test_unprepared_folder_gets_initialized_false_and_nothing_is_created(tmp_path, capsys, args):
    root = tmp_path / "sin-preparar"
    root.mkdir()
    assert told(capsys, root, *args, code=1) == {"initialized": False}
    out, err = said(capsys, root, *args, code=1)
    # `status` lo mira la persona y dice qué escribe en su asistente (quinta corrección); lo demás lo corre un agente
    how = "Escribe /encorelab medida (en Codex, $encorelab medida) en tu asistente" if args == ("status",) else \
        "Prepáralo con: encorelab init --yes --primary"
    assert out.startswith(f"Este proyecto aún no tiene EncoreLab. {how}")
    assert "✗" not in out + err                                      # no es un error: dice cómo empezar
    assert list(root.iterdir()) == []                                # ni `.encorelab/` ni ningún archivo


def test_user_home_is_refused_and_nothing_is_created(_user_home, capsys):
    from encorelab.agents.installer import location_problem
    home = _user_home
    problem = location_problem(home)
    assert problem and "es tu carpeta de usuario, no un proyecto" in problem
    before = sorted(p.name for p in home.iterdir())
    for args in (("next",), ("answer", "objetivo", "saber si es seguro"), ("accept", "--by", "human"), ("status",)):
        out, err = said(capsys, home, *args, code=1)
        assert out == problem + "\n" and "✗" not in out + err
    assert told(capsys, home, "next", code=1) == {"initialized": False}
    assert sorted(p.name for p in home.iterdir()) == before and not (home / ENCORE_DIR).exists()


def test_claude_ai_package_has_no_route(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    empty = tmp_path / "sin-catalogo"                                # el paquete de claude.ai no trae los agentes
    empty.mkdir()
    advised, _ = routes.recommend(True)
    assert advised in routes.ORDER
    for args in (("next",), ("answer", "objetivo", "saber si es seguro"), ("propose",)):
        out, err = said(capsys, root, *args, "--agents-root", str(empty), code=1)
        assert err.startswith("✗ La ruta a la medida no está disponible aquí") and out == ""
        assert "Usa una de las seis rutas" in err and f"te recomiendo «{advised}»" in err
        assert f"Detalle: encorelab rutas {advised}" in err
    assert told(capsys, root, "next", "--agents-root", str(empty), code=1)["ok"] is False
    assert not route_file(root).exists()
    view = told(capsys, root, "status", "--agents-root", str(empty))       # mirar el estado sí se puede
    assert (view["available"], view["exists"], view["status"]) == (False, False, None)
    assert told(capsys, root, "status")["available"] is True
    # el paquete lo dice antes de que alguien lo intente
    assert "La ruta a la medida (`encorelab medida`) no viene en este paquete" in export.SKILL_AI
    assert "usa una de las seis rutas (`$K --root <proyecto> rutas`)" in export.SKILL_AI
    for dash in LONG_DASHES:
        assert dash not in export.SKILL_AI


SIGNED = [      # nombre, acto (clave de `ACTO`) y argumentos del comando; `--by` va siempre al final
    ("accept", "accept", ("accept",)),
    ("redo", "redo", ("redo", "--reason", "x")),
    ("leave", "leave", ("leave",)),
    ("mode-seguidas", "mode", ("mode", "seguidas")),
    ("mode-por-etapas", "mode", ("mode", "por-etapas")),
    ("answer-modo", "modo", ("answer", "modo", "seguidas")),
    ("answer-exito-final", "exito-final", ("answer", "exito-final", "si")),
]


def ready_to_sign(root, name):
    """Deja la ruta en el estado que ese acto necesita."""
    if name in ("accept", "redo", "leave"):                          # una propuesta esperando respuesta
        interview(root, "saber si es seguro")
        assisted.do_propose(root, AGENTS_ROOT)
    elif name == "answer-modo":                                      # entrevista de una ruta de dos etapas
        interview(root, "quiero entender qué hace mi sistema", limites="nada")
    elif name.startswith("mode"):                                    # aceptada, de dos etapas, en el otro modo
        other = "seguidas" if name == "mode-por-etapas" else "por-etapas"
        accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo=other)
    else:                                                            # terminada: falta decir si quedó bien
        accepted(root, "saber si es seguro")
        start(root)
        close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))


def signature_of(root, name):
    """Dónde quedó anotada la firma de ese acto: `(quién, por dónde)`."""
    route = assisted.load(root)
    if name in ("accept", "redo"):
        version, word = route["versions"][-1], "accepted" if name == "accept" else "rejected"
        return version[f"{word}_by"], version[f"{word}_via"]
    if name == "answer-modo":
        signed = assisted.answer_of(route, "modo")["signed"]
        return signed["by"], signed["via"]
    if name == "answer-exito-final":
        return route["success"]["confirmed_by"], route["success"]["confirmed_via"]
    event = events_of(root, "left" if name == "leave" else "mode")[-1]
    return event["by"], event["via"]


@pytest.mark.parametrize("name, act, args", SIGNED, ids=[s[0] for s in SIGNED])
def test_signature_is_required_inside_an_assistant(tmp_path, capsys, monkeypatch, name, act, args):
    root = tmp_path
    project(root)
    ready_to_sign(root, name)
    monkeypatch.setenv("CLAUDECODE", "1")
    before = route_file(root).read_bytes()
    out, err = said(capsys, root, *args, code=2)                     # sin firma
    assert "indica quién firma: `--by human` solo si lo pide o lo hace la persona" in err and out == ""
    assert f"Si decide el agente, {cli.AGENT_WAY[act]}" in err
    assert len(err.splitlines()) == 1                                # el motivo se dice una sola vez
    res = told(capsys, root, *args, code=2)
    assert (res["ok"], res["action"], res["code"]) == (False, args[0], 2)
    assert res["error"] == ("falta la firma: agrega --by human solo si lo pide o lo hace la persona. Si decide el "
                            "agente, " + cli.AGENT_WAY[act])         # quien lee solo el JSON también sabe por qué
    out, err = said(capsys, root, *args, "--by", "encore-sereno", code=2)        # un agente no firma por ella
    assert err == f"✗ {assisted.ACTO[act]} es solo de la persona (--by human)\n" and out == ""
    assert route_file(root).read_bytes() == before
    said(capsys, root, *args, "--by", "human")
    assert signature_of(root, name) == ("human", "asistente")        # firma la persona, la escribe el agente
    assert route_file(root).read_bytes() != before
    assert set(cli.AGENT_WAY) == set(assisted.ACTO)


@pytest.mark.parametrize("mode", ["piloto", "etapa"])
def test_opening_a_route_needs_the_person_when_the_agent_decides_alone(tmp_path, capsys, monkeypatch, mode):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = sub(tmp_path, "decide-solo", mode=mode)
    step = told(capsys, root, "next")
    assert (step["step"], step["signature"], step["question"]["id"]) == ("pregunta", True, "objetivo")
    assert after_line(step["text"]).endswith(" --by human")
    # y se le avisa al agente lo que el hook va a hacer mientras no haya ruta: negar el menú y empujar el ciclo
    assert ("Hazla en el chat, sin menú. Hasta que guardes el objetivo, el kernel puede negarte el menú y pedirte al "
            "terminar el turno que sigas con el ciclo: no sigas, la persona pidió la ruta a la medida y esperas su "
            "respuesta.") in step["text"]
    assert decide(ASK, root) is not None                             # es verdad: sin ruta manda el modo del proyecto
    out, err = said(capsys, root, "answer", "objetivo", "x y z", code=2)
    assert "indica quién firma" in err and cli.AGENT_WAY["objetivo"] in err
    out, err = said(capsys, root, "answer", "objetivo", "x y z", "--by", "encore-sereno", code=2)
    assert err == "✗ abrir una ruta a la medida es solo de la persona (--by human)\n"
    assert not route_file(root).exists()
    said(capsys, root, "answer", "objetivo", "x y z", "--by", "human")
    created = events_of(root, "created")
    assert len(created) == 1 and (created[0]["by"], created[0]["via"]) == ("human", "asistente")
    # corregir el objetivo de una ruta que ya está en entrevista no pide firma
    said(capsys, root, "answer", "objetivo", "saber si es seguro")
    assert assisted.value_of(assisted.load(root), "objetivo") == "saber si es seguro"
    assert len(events_of(root, "created")) == 1
    # en paso a paso el agente ya puede preguntar: abrir la ruta no exige firma y no queda anotada
    free = sub(tmp_path, "paso")
    step = told(capsys, free, "next")
    assert step["signature"] is False and "--by human" not in after_line(step["text"])
    assert "sin menú" not in step["text"] and decide(ASK, free) is None
    said(capsys, free, "answer", "objetivo", "x y z")
    created = events_of(free, "created")[0]
    assert "by" not in created and "via" not in created
    said(capsys, free, "answer", "objetivo", "saber si es seguro")   # y corregirlo tampoco
    assert assisted.value_of(assisted.load(free), "objetivo") == "saber si es seguro"


def test_person_signs_at_a_real_terminal(tmp_path, capsys, monkeypatch):
    root = tmp_path
    project(root)
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    assert medida(root, "accept") == 2                               # sin terminal y sin firma, no
    monkeypatch.setattr("encorelab.state.machine.person_at_terminal", lambda: True)
    out, _ = said(capsys, root, "accept")                            # en su terminal firma ella, sin flag
    assert out.startswith("✓ ruta aceptada (versión 1): una etapa\n")
    version = assisted.load(root)["versions"][-1]
    assert (version["status"], version["accepted_by"], version["accepted_via"]) == ("aceptada", "human", "terminal")


def test_mode_is_never_deduced(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = sub(tmp_path, "dos-etapas")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    before = route_file(root).read_bytes()
    out, err = said(capsys, root, "answer", "modo", "seguidas", "--deduced", "--by", "human", code=2)
    assert err == "✗ «modo» no se deduce: la responde la persona\n" and out == ""          # T31
    assert route_file(root).read_bytes() == before
    assert assisted.value_of(assisted.load(root), "modo") == "por-etapas"
    said(capsys, root, "answer", "modo", "seguidas", "--by", "human")                  # dicho por ella, sí
    assert assisted.value_of(assisted.load(root), "modo") == "seguidas"
    # con una sola etapa el modo ni se pregunta, y la ruta va por etapas
    one = sub(tmp_path, "una-etapa")
    route = accepted(one, "saber si es seguro")
    assert "modo" in {s["id"] for s in route["interview"]["skipped"]} and assisted.answer_of(route, "modo") is None
    assert (route["mode"], len(route["stages"])) == ("por-etapas", 1)


def test_missing_arguments_and_unknown_values_return_2(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")

    def refused(root, words, *args):
        before = route_file(root).read_bytes()
        out, err = said(capsys, root, *args, code=2)
        assert err.startswith("✗ ") and words in err and out == ""
        res = told(capsys, root, *args, code=2)
        assert (res["ok"], res["action"], res["code"]) == (False, args[0], 2) and words in res["error"]
        assert route_file(root).read_bytes() == before and not (root / assisted.LOCK_REL).exists()

    talking = sub(tmp_path, "entrevista")
    interview(talking, "saber si es seguro")
    refused(talking, "no existe la pregunta 'nada'. Las preguntas son: objetivo, ", "answer", "nada", "x")           # T27
    refused(talking, "'raro' no es una respuesta de «explicacion». Vale: ", "answer", "explicacion", "raro")       # T28
    refused(talking, "falta la respuesta: encorelab medida answer explicacion <valor>", "answer", "explicacion")   # T30
    refused(talking, "falta la respuesta: encorelab medida answer <id> <valor>", "answer")
    assisted.do_propose(talking, AGENTS_ROOT)
    refused(talking, 'falta el motivo: encorelab medida redo --reason "<qué no le sirve a la persona>" --by human',
            "redo", "--by", "human")                                                                               # T24
    walking = sub(tmp_path, "en-curso")
    accepted(walking, "quiero entender qué hace mi sistema", limites="nada")
    refused(walking, "no existe el modo 'rapido'. Los modos de la ruta son: por-etapas, seguidas",
            "mode", "rapido", "--by", "human")                                                                     # T26
    start(walking)
    refused(walking, "falta el handoff: encorelab medida close --handoff <archivo>", "close")                      # T25
    with pytest.raises(SystemExit) as stop:                          # una acción que no existe la rechaza el parser
        medida(walking, "volar")
    assert stop.value.code == 2


def test_flags_can_go_before_or_after_the_arguments(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")

    def walk(name, first):
        """La misma ruta con los flags antes de los argumentos (``first``) o después. Devuelve lo que quedó."""
        root = sub(tmp_path, name)
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
        assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
        said(capsys, root, "answer", *(("--deduced", "explicacion", "simple") if first else
                                       ("explicacion", "simple", "--deduced")))
        answer_pending(root, limites="nada")
        view = json.loads(said(capsys, root, *(("--json", "status") if first else ("status", "--json")))[0])
        assisted.do_propose(root, AGENTS_ROOT)
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
        said(capsys, root, "mode", *(("--by", "human", "seguidas") if first else ("seguidas", "--by", "human")))
        route = assisted.load(root)
        explained = assisted.answer_of(route, "explicacion")
        changed = events_of(root, "mode")[-1]
        other = sub(tmp_path, name + "-otra")                        # otra ruta, para rechazar su propuesta
        interview(other, "saber si es seguro")
        assisted.do_propose(other, AGENTS_ROOT)
        said(capsys, other, "redo", *(("--by", "human", "--reason", "no me sirve") if first else
                                      ("--reason", "no me sirve", "--by", "human")))
        rejected_version = assisted.load(other)["versions"][0]
        return {"explicacion": (explained["value"], explained["source"], explained["by"]),
                "status": (view["ok"], view["action"], view["status"], view["step"], view["exists"]),
                "redo": (rejected_version["status"], rejected_version["reason"], rejected_version["rejected_via"]),
                "mode": (route["mode"], changed["from"], changed["to"], changed["by"], changed["via"])}

    before, after = walk("antes", True), walk("despues", False)
    assert before == after == {"explicacion": ("simple", "deducida", "agente"),
                               "status": (True, "status", "entrevista", "entendido", True),
                               "redo": ("rechazada", "no me sirve", "asistente"),
                               "mode": ("seguidas", "por-etapas", "seguidas", "human", "asistente")}
    # cómo queda la línea de comandos antes de leerla
    move = cli._medida_flags_last
    assert move(["--root", "x", "medida", "answer", "--deduced", "explicacion", "simple"]) == [
        "--root", "x", "medida", "answer", "explicacion", "simple", "--deduced"]
    assert move(["medida", "--json", "mode", "--by", "human", "seguidas"]) == [
        "medida", "mode", "seguidas", "--json", "--by", "human"]
    assert move(["--root=x", "medida", "redo", "--by=human", "--reason", "no me sirve"]) == [
        "--root=x", "medida", "redo", "--by=human", "--reason", "no me sirve"]
    assert move(["medida", "close", "--handoff", "a.json", "--json"]) == [
        "medida", "close", "--handoff", "a.json", "--json"]
    # un valor que empieza con guion no es un flag de este comando, y lo que sigue a `--` no se toca
    assert move(["medida", "answer", "--deduced", "algo-mas", "-nada"]) == [
        "medida", "answer", "algo-mas", "-nada", "--deduced"]
    assert move(["medida", "answer", "--json", "objetivo", "--", "--by", "x"]) == [
        "medida", "answer", "objetivo", "--json", "--", "--by", "x"]
    assert move(["medida", "answer", "objetivo", "--by", "--", "texto libre"]) == [       # `--` no es el valor de --by
        "medida", "answer", "objetivo", "--by", "--", "texto libre"]
    # otro subcomando queda igual, aunque la carpeta se llame como este
    for argv in (["rutas", "--json"], ["--root", "medida", "rutas", "--json", "nuevo"], ["mode", "--by", "human", "paso"],
                 ["--root", "x", "decide", "review", "--by", "human", "DEC-001"], ["--version"], []):
        assert move(list(argv)) == argv
    capsys.readouterr()
    assert run_cli(tmp_path / "antes", "rutas", "--json") == 0
    assert [r["route"] for r in json.loads(capsys.readouterr().out)["routes"]] == list(routes.ORDER)


@pytest.mark.parametrize("objetivo", ["tengo código fuente y solo quiero revisar la seguridad",
                                      "saber si mi sistema de ventas es seguro"], ids=["la-frase-del-dueno", "ventas"])
@pytest.mark.parametrize("db", [True, False])
def test_full_route_through_the_cli_security_example(tmp_path, capsys, monkeypatch, db, objetivo):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = tmp_path
    project(root, db=db)

    def run(*args):
        res = told(capsys, root, *args)
        assert {"ok", "action", "status", "step", "text"} <= set(res), res
        assert res["ok"] is True and res["action"] == args[0]
        return res

    step = run("next")
    assert (step["status"], step["step"], step["question"]["id"]) == (None, "pregunta", "objetivo")
    res = run("answer", "objetivo", objetivo)
    answers = {"tienes-aqui": "si", "alcance": "completo", "exito": "si", "explicacion": "simple"}
    asked = []
    while res["step"] == "pregunta":
        qid = res["next"]["question"]["id"]
        asked.append(qid)
        res = run("answer", qid, answers[qid])
        assert res["text"].startswith(f"✓ {qid}: ") and res["text"].endswith(res["next"]["text"])
    assert asked == ["tienes-aqui", "alcance", "exito", "explicacion"] and res["step"] == "entendido"
    assert run("next")["text"] == res["next"]["text"]                # el paso viaja en cada respuesta
    res = run("propose")
    assert (res["status"], res["step"], res["version"], res["stages"], res["outcome"]) == (
        "propuesta", "propuesta", 1, ["encore-sereno"], "ruta")
    res = run("accept", "--by", "human")
    assert (res["status"], res["step"], res["version"], res["mode"]) == ("aceptada", "empezar", 1, "por-etapas")
    res = run("start")
    assert (res["status"], res["step"], res["total"], res["agent"]) == ("en-curso", "etapa", 1, "encore-sereno")
    assert res["text"].startswith("Preparación sin IA: ") and run("next")["brief"] == res["brief"]
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True)
    assert run("check", "--handoff", str(handoff))["text"] == "✓ el cierre pasaría"
    res = run("close", "--handoff", str(handoff))
    assert (res["status"], res["step"], res["closed"], res["finished"]) == ("terminada", "confirmar", True, True)
    assert res["text"].startswith("✓ etapa 1 de 1 cerrada: El Sereno\n")
    res = run("answer", "exito-final", "si", "--by", "human")
    assert (res["text"].splitlines()[0], res["value"], res["status"]) == ("✓ anotado: Sí", "si", "terminada")
    assert (res["step"], res["next"]) == ("terminada", None)
    out, _ = said(capsys, root, "status")
    assert out.splitlines()[0] == "Ruta a la medida · terminada · ruta 1" and "se cumplió" in out
    route = assisted.load(root)
    assert route["detected"]["database"] is db
    assert [(s["agent"], s["status"]) for s in route["stages"]] == [("encore-sereno", "hecha")]
    assert (route["success"]["met"], route["success"]["confirmed_by"], route["success"]["confirmed_via"]) == (
        "si", "human", "asistente")
    assert StateMachine(root).phase == "init"                        # el ciclo nunca se abrió


def test_next_dictates_each_step(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    talk = ("PEGA ESTO:\n<<<\n", "\n>>>\nDESPUÉS: ", "\nREGLA: ")     # las partes de un paso que se le pega a la persona

    def step_of(root, name, title, *parts):
        """`next` dicta ese paso, con ese titular y esas partes, y no toca el archivo de ruta."""
        path = route_file(root)
        before = path.read_bytes() if path.exists() else None
        step = told(capsys, root, "next")
        assert (step["ok"], step["action"], step["step"]) == (True, "next", name), step["text"]
        assert step["text"].startswith(f"RUTA A LA MEDIDA · {title}"), step["text"]
        for part in parts:
            assert part in step["text"], (part, step["text"])
        assert (path.read_bytes() if path.exists() else None) == before
        assert said(capsys, root, "next")[0] == step["text"] + "\n"  # sin --json se imprime ese mismo texto
        return step

    # la entrevista, la propuesta y la segunda vuelta
    draft = sub(tmp_path, "borrador")
    step = step_of(draft, "pregunta", "pregunta 1 de 10\n", *talk)
    assert (step["status"], step["question"]["id"], step["signature"]) == (None, "objetivo", False)
    assert after_line(step["text"]) == 'DESPUÉS: encorelab medida answer objetivo "<lo que quiere lograr, con sus palabras>"'
    said(capsys, draft, "answer", "objetivo", NEUTRAL)
    said(capsys, draft, "answer", "tienes-aqui", "si")
    step = step_of(draft, "pregunta", "pregunta 3 de 10\n", *talk, "\nVALORES: 1 = ")
    q = step["question"]
    assert (q["id"], q["num"], q["form"]) == ("necesitas", 3, None)
    assert [o["n"] for o in q["options"]] == list(range(1, len(q["options"]) + 1))
    assert "Puedes responder con el número o con tus palabras." in step["text"]
    for option in q["options"]:                                      # una lista numerada, y qué valor es cada número
        assert f"\n{option['n']:>2}. {option['label']}\n" in step["text"]
        assert f"{option['n']} = {option['value']}" in step["text"]
    said(capsys, draft, "answer", "necesitas", "entender")
    answer_pending(draft, limites="nada")
    step = step_of(draft, "entendido", "esto entendí\n", *talk, "<<<\nEsto entendí:\n")
    assert after_line(step["text"]).startswith("DESPUÉS: si dice que está bien: encorelab medida propose.")
    said(capsys, draft, "propose")
    step = step_of(draft, "propuesta", "propuesta 1\n", *talk, "| Etapa | Quién la hace | Por qué está |")
    assert step["version"] == 1 and "encorelab medida accept --by human" in after_line(step["text"])
    said(capsys, draft, "redo", "--reason", "no me convence", "--by", "human")
    step = step_of(draft, "pregunta", "segunda vuelta, pregunta 1 de ", *talk)
    assert step["question"]["num"] is None and "REGLA: " + assisted.INTERVIEW_RULE in step["text"]
    answer_pending(draft)                                            # la segunda vuelta, sin cambiar nada
    step = step_of(draft, "sin-cambio", "la ruta sale igual\n", *talk)
    assert (step["form"], step["version"]) == ("igual", 1)

    # la ruta aceptada: empezar, etapa, detenida, resumen y confirmar
    walk = sub(tmp_path, "en-marcha")
    accepted(walk, "quiero entender qué hace mi sistema", limites="nada")
    rule = "\nREGLA: " + assisted.MODE_RULE["por-etapas"]
    step = step_of(walk, "empezar", "ruta aceptada, falta empezar\n",
                   "Empieza la etapa 1 de 2 ahora: encorelab medida start")
    assert "PEGA ESTO:" not in step["text"]
    said(capsys, walk, "start")
    step = step_of(walk, "etapa", "etapa 1 de 2", "\nENCARGO:\n", "\nCIERRE: ", rule)
    assert "PEGA ESTO:" not in step["text"] and (step["agent"], step["total"]) == ("encore-scout", 2)
    blocked = deliver(walk, "encore-scout", [], status="blocked", open_questions=["¿cuál carpeta se usa?"])
    said(capsys, walk, "close", "--handoff", str(blocked), code=1)
    step = step_of(walk, "detenida", "ruta detenida en la etapa 1 de 2\n", *talk[:2], rule,
                   "quedó detenida: ¿cuál carpeta se usa?\n")
    assert "Cuando se resuelva: encorelab medida start (retoma la etapa)." in after_line(step["text"])
    said(capsys, walk, "start")                                      # la retoma
    read_inventory(walk)
    said(capsys, walk, "close", "--handoff", str(deliver(walk, "encore-scout", [INVENTARIO], claims=True)))
    step = step_of(walk, "resumen", "etapa 1 de 2 cerrada\n", *talk, rule, "Sigue la etapa 2 de 2: ",
                   "Escribe «continuar» cuando quieras seguir.")
    assert after_line(step["text"]) == "DESPUÉS: Cuando diga «continuar»: encorelab medida start"
    said(capsys, walk, "mode", "seguidas", "--by", "human")
    step = step_of(walk, "empezar", "sigue la etapa 2 de 2\n", "\nPARA TI: ", "\nPEGA ESTO:\n<<<\n", "\n>>>\nREGLA: ",
                   f"\n{NEXT_YOU}\n", "\nAhora sigue la etapa 2 de 2: ",
                   "\nREGLA: " + assisted.MODE_RULE["seguidas"])
    assert "Etapa 1 de 2 cerrada · El Sapo\nHizo: " in pasted(step["text"])[0] and step["closed"] == 1
    said(capsys, walk, "start")
    said(capsys, walk, "close", "--handoff", str(deliver(walk, "encore-extract-soul", [ESENCIA])))
    step = step_of(walk, "confirmar", "ruta terminada, falta la confirmación\n", *talk[:2], "¿Se cumplió?")
    assert after_line(step["text"]) == "DESPUÉS: encorelab medida answer exito-final <si, en-parte o no> --by human"

    # la etapa que no pudo empezar
    stuck = sub(tmp_path, "sin-empezar")
    not_started = {"at": ago(30), "status": "no-empezo", "handoff": None, "why": "falló la preparación"}
    write_route(stuck, "aceptada", stages=[dict(agent="encore-scout", alias="El Sapo", status="pendiente",
                                                stopped=not_started), TWO_STAGES[1]])
    step = step_of(stuck, "detenida", "ruta detenida antes de la etapa 1 de 2\n", *talk[:2],
                   "La etapa 1 (El Sapo) no pudo empezar: falló la preparación.")
    assert "encorelab medida start (lo intenta de nuevo)" in after_line(step["text"])

    # los dos desenlaces sin propuesta: `next` los repite mientras esa ruta sea la última
    advised = sub(tmp_path, "recomendacion")
    said(capsys, advised, "answer", "objetivo", "quiero dejar documentado mi sistema")
    said(capsys, advised, "answer", "tienes-aqui", "si")
    step = step_of(advised, "pregunta", "pregunta 3 de 10\n", *talk,
                   "Por lo que me cuentas, quieres: «Dejarlo documentado». ¿Es eso?")
    assert step["question"]["form"] == "confirmar"
    out, _ = said(capsys, advised, "answer", "necesitas", "documentar")
    step = step_of(advised, "recomendacion", "te conviene una de las seis rutas\n", *talk[:2],
                   "Te recomiendo la ruta «forge»: ", "Si quieres ver el detalle de esa ruta, pídemelo.\n>>>",
                   "Si pide el detalle de esa ruta, se lo muestras con: encorelab rutas forge\n")
    assert step["status"] == "terminada" and step["recommendation"]["route"] == "forge"
    assert out == "✓ necesitas: Dejarlo documentado\n\n" + step["text"] + "\n"     # el mismo bloque que dio `answer`
    assert 'encorelab medida answer objetivo "<lo que quiere lograr>"' in after_line(step["text"])
    nothing = sub(tmp_path, "sin-ruta")
    said(capsys, nothing, "answer", "objetivo", "que mi equipo aprenda a usar el sistema")
    said(capsys, nothing, "answer", "tienes-aqui", "si")
    said(capsys, nothing, "answer", "necesitas", "otra-cosa")
    # quinta corrección: es la misma pregunta 3, preguntada otra vez, y su paso ya no se llama igual que el anterior
    step = step_of(nothing, "pregunta", "pregunta 3 de 10, segunda parte\n", "la persona eligió «Otra cosa».")
    assert step["question"]["form"] == "otra-cosa"
    said(capsys, nothing, "answer", "necesitas", "ninguna")
    step = step_of(nothing, "sin-ruta", "todavía no tengo una ruta\n", *talk[:2], "Para esto todavía no tengo una ruta.")
    assert step["no_route"]["why"] == "sin-ficha"
    assert 'encorelab medida answer objetivo "<lo que quiere lograr>"' in after_line(step["text"])


# 1.8: desde el paso 1.5, la tercera línea de `resume` es la regla del idioma en que se le responde a la persona
LANGUAGE_RULE = ("EncoreLab siempre le responde a la persona en español, sin importar en qué idioma estén el código o los "
                 "documentos.")


def resume(capsys, root, *args):
    capsys.readouterr()
    assert run_cli(root, "resume", *args) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("status", ["entrevista", "propuesta", "aceptada", "en-curso"])
def test_resume_shows_the_route_instead_of_the_cycle(tmp_path, capsys, status):
    root = sub(tmp_path, "proyecto")                                 # `setup.json` con `mode_chosen: false`
    usual = resume(capsys, root)
    assert "Falta saber cómo prefiere trabajar la persona" in usual and "▶ init" in usual and "Preflight" in usual
    assert json.loads(resume(capsys, root, "--json"))["assisted"] is None
    if status == "entrevista":
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
        assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
        label, words = "a medio armar", "a medio armar (vas en la pregunta 5)"
    elif status == "propuesta":
        interview(root, "saber si es seguro")
        assisted.do_propose(root, AGENTS_ROOT)
        label, words = "propuesta, falta tu respuesta", "propuesta (versión 1) y falta tu respuesta"
    else:
        accepted(root, "saber si es seguro")
        label, words = "aceptada, falta empezar", "Ya está aceptada y falta empezar la etapa 1 de 1."
        if status == "en-curso":
            start(root)
            label, words = "en curso", "Vas en la etapa 1 de 1: El Sereno (encore-sereno)."
    assert assisted.load(root)["status"] == status
    text = resume(capsys, root)
    lines = text.splitlines()
    assert lines[:4] == ["Proyecto: demo · ciclo 1", f"Ruta: a la medida · {label}", LANGUAGE_RULE, ""]
    see = "Para verla" if status == "propuesta" else "Para seguir"
    assert words in lines[4] and f"{see}: `encorelab medida next`." in lines[4]
    assert "Para dejarla: `encorelab medida leave --by human`." in lines[4]
    for gone in ("Preflight", "preflight", "Falta saber cómo prefiere trabajar", "▶", "○", "/encorelab", "PASO A PASO",
                 "Objetivo del brief"):                              # ni el mapa del ciclo ni sus reglas
        assert gone not in text, gone
    if status in ("aceptada", "en-curso"):                           # con la ruta aceptada va su regla de conducta
        assert lines[5] == assisted.MODE_RULE["por-etapas"]
    else:
        assert len(lines) == 5
    view = json.loads(resume(capsys, root, "--json"))
    assert (view["assisted"]["open"], view["assisted"]["status"], view["assisted"]["label"]) == (True, status, label)
    assert (view["ask_mode"], view["mode"], view["autopilot"]) == (False, "paso", False)
    for dash in LONG_DASHES:
        assert dash not in text
    if status == "entrevista":
        # la segunda vuelta dice en qué pregunta va
        again = sub(tmp_path, "segunda-vuelta")
        interview(again, "saber si es seguro")
        assisted.do_propose(again, AGENTS_ROOT)
        redo(again)
        assert "a medio armar (segunda vuelta: vas en la pregunta 1 de " in resume(capsys, again)
    if status == "en-curso":
        # tres etapas con la primera hecha, y todas seguidas: dónde va y la regla de ese modo
        three = sub(tmp_path, "tres-etapas", mode="piloto")
        write_route(three, "en-curso", "seguidas", [
            dict(agent="encore-scout", alias="El Sapo", status="hecha"),
            dict(agent="encore-archaeologist", alias="El Arqueólogo", status="en-curso"),
            dict(agent="encore-detective", alias="El Detective", status="pendiente")])
        text = resume(capsys, three)
        assert "Vas en la etapa 2 de 3: El Arqueólogo (encore-archaeologist)." in text
        assert text.splitlines()[5] == assisted.MODE_RULE["seguidas"] and "PILOTO AUTOMÁTICO" not in text
        view = json.loads(resume(capsys, three, "--json"))
        assert (view["mode"], view["autopilot"], view["assisted"]["mode"]) == ("etapa", False, "seguidas")
    if status in ("entrevista", "propuesta"):
        # un borrador que quedó con el ciclo ya empezado no manda: vuelve el mapa, y se dice cómo quitarlo
        late = sub(tmp_path, "ciclo-empezado")
        if status == "propuesta":                                    # una propuesta de verdad, con su versión
            interview(late, "saber si es seguro")
            assisted.do_propose(late, AGENTS_ROOT)
        else:
            write_route(late, status)
        project(late, phase="reconocimiento", completed=["preflight"])
        assert assisted.load(late)["status"] == status
        text = resume(capsys, late)
        assert "▶ reconocimiento" in text and "Ruta: a la medida" not in text
        assert ("Quedó una ruta a la medida a medio armar que ya no aplica. Para quitarla: `encorelab medida leave "
                "--by human`.") in text.splitlines()
        view = json.loads(resume(capsys, late, "--json"))["assisted"]
        assert (view["open"], view["status"], view["label"]) == (False, status, "a medio armar")
    if status == "propuesta":
        # escrita a mano, sin la versión que dice estar esperando: no tiene la forma de una ruta, y desde la quinta
        # corrección `resume` lo dice igual que `encorelab medida`, mande o no mande
        broken = sub(tmp_path, "sin-forma", phase="reconocimiento", completed=["preflight"])
        write_route(broken, status)
        assert f"Ruta a la medida: {assisted.M_ROTA}" in resume(capsys, broken).splitlines()
        assert json.loads(resume(capsys, broken, "--json"))["assisted"]["label"] == "dañada"


def test_interview_cut_at_question_3_resumes_at_4(tmp_path, capsys):
    root = tmp_path
    project(root)
    said(capsys, root, "answer", "objetivo", "quiero mejorar mi sistema")      # el kernel no deduce qué necesita
    out, _ = said(capsys, root, "answer", "tienes-aqui", "si")
    assert "RUTA A LA MEDIDA · pregunta 3 de 10\n" in out
    said(capsys, root, "answer", "necesitas", "ordenar")
    # aquí se corta la sesión. Otro proceso retoma leyendo solo lo que quedó en disco

    def fresh(*args):
        done = subprocess.run([sys.executable, "-m", "encorelab", "--root", str(root), *args], cwd=str(ROOT),
                              capture_output=True, text=True, encoding="utf-8")
        assert done.returncode == 0, done.stderr
        return done.stdout

    text = fresh("resume")
    assert "Ruta: a la medida · a medio armar" in text and "a medio armar (vas en la pregunta 4)" in text
    step = json.loads(fresh("medida", "next", "--json"))
    assert (step["step"], step["question"]["id"], step["question"]["num"]) == ("pregunta", "resultado", 4)
    assert step["text"].startswith("RUTA A LA MEDIDA · pregunta 4 de 10\n")
    route = assisted.load(root)
    assert [a["id"] for a in route["interview"]["answers"]] == ["objetivo", "tienes-aqui", "tienes", "necesitas"]
    assert (route["status"], StateMachine(root).phase) == ("entrevista", "init")


def test_after_leave_the_normal_cycle_opens(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = tmp_path
    project(root)
    accepted(root, "saber si es seguro")
    start(root)
    assert run_cli(root, "state", "advance") == 1 and StateMachine(root).phase == "init"
    assert "Ruta: a la medida · en curso" in resume(capsys, root)
    out, _ = said(capsys, root, "leave", "--reason", "ya no la necesito", "--by", "human")
    assert out.startswith(LEFT + "\n")
    left = events_of(root, "left")[-1]
    assert (left["by"], left["via"], left["reason"], left["from"]) == ("human", "asistente", "ya no la necesito", "en-curso")
    assert run_cli(root, "state", "advance") == 0 and StateMachine(root).phase == "preflight"
    text = resume(capsys, root)
    assert "▶ preflight" in text and "/encorelab" in text and "Ruta: a la medida" not in text
    assert "Falta saber cómo prefiere trabajar la persona" in text   # vuelve también lo que el ciclo pregunta
    assert json.loads(route_file(root).read_text(encoding="utf-8"))["status"] == "abandonada"
    assert cp.route_governs(root, StateMachine(root).state) is None


def test_state_advance_and_loop_new_do_not_move_with_an_accepted_route(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = tmp_path
    project(root)
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    said(capsys, root, "accept", "--by", "human")
    handoff = write_handoff(root, "000-brujula.json", agent="encore-brujula", phase="preflight", status="completed")
    for extra in ((), ("--handoff", str(handoff))):
        capsys.readouterr()
        assert run_cli(root, "state", "advance", *extra) == 1
        assert machine.ROUTE_BLOCK in capsys.readouterr().out and StateMachine(root).phase == "init"
    # con el ciclo concluido tampoco se abre un encore, y nada de lo que la persona dejó escrito se aplica
    assert run_cli(root, "decide", "add", "--question", "¿Qué formato uso?", "--chosen", "un solo archivo", "--why",
                   "es lo más simple", "--agent", "encore-sereno") == 0
    assert run_cli(root, "claims", "add", "--agent", "encore-sereno", *CLAIM) == 0
    sm = StateMachine(root)
    sm.state.update(phase="concluido", completed=["preflight", "entrega"])
    sm.save()
    written = [root / ENCORE_DIR / "decisions.json", *sorted((root / "_encore_sdd" / "claims").glob("*.jsonl"))]
    assert len(written) == 2 and all(p.is_file() for p in written)
    before = [p.read_bytes() for p in written]
    calls, real = [], cli._apply_written

    def apply_written(folder):
        calls.append(folder)
        return real(folder)

    monkeypatch.setattr(cli, "_apply_written", apply_written)
    capsys.readouterr()
    assert run_cli(root, "loop", "new") == 1
    out = capsys.readouterr().out
    assert out == f"✗ {machine.ROUTE_BLOCK}\n" and calls == []
    after = StateMachine(root)
    assert (after.phase, after.state["cycle"]) == ("concluido", 1) and not (root / ENCORE_DIR / "cycles").exists()
    assert [p.read_bytes() for p in written] == before
    assert run_cli(root, "loop", "status") == 0                      # mirar sí se puede
    # sin la ruta, el encore se abre como siempre y antes aplica lo escrito
    said(capsys, root, "leave", "--by", "human")
    capsys.readouterr()
    assert run_cli(root, "loop", "new") == 0
    assert calls == [root.resolve()] and "ciclo 2 abierto en preflight" in capsys.readouterr().out
    after = StateMachine(root)
    assert (after.phase, after.state["cycle"]) == ("preflight", 2)


def test_mode_command_says_the_route_rules(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    state_file, setup_file = root / ENCORE_DIR / "state.json", root / ENCORE_DIR / "setup.json"
    before = (state_file.read_bytes(), setup_file.read_bytes())

    def mode(*args, code=0):
        capsys.readouterr()
        assert run_cli(root, "mode", *args) == code
        return capsys.readouterr()

    for args in (("piloto",), ("etapa",), ("piloto", "--by", "human")):          # ni firmado: manda la ruta
        out = mode(*args, code=1)
        assert out.err.startswith("✗ mientras dure la ruta a la medida manda la ruta: el modo del proyecto no se cambia")
        assert "encorelab medida mode por-etapas | seguidas --by human" in out.err and out.out == ""
    assert json.loads(mode("--json").out) == {"autopilot": False, "mode": "paso", "route_mode": "por-etapas",
                                              "project_mode": "paso"}
    shown = mode().out.splitlines()
    assert shown[0] == "Modo: manda la ruta a la medida. Cómo se recorre: por etapas"
    assert shown[1].startswith("El modo del proyecto (paso a paso) vuelve cuando la ruta termine o se deje.")
    # cómo se recorre la ruta se cambia en la ruta, y `state.json` ni se entera
    out, _ = said(capsys, root, "mode", "seguidas", "--by", "human")
    assert out.splitlines()[0] == "✓ desde ahora la ruta se recorre así: todas las etapas seguidas"
    assert assisted.load(root)["mode"] == "seguidas"
    assert json.loads(mode("--json").out) == {"autopilot": False, "mode": "etapa", "route_mode": "seguidas",
                                              "project_mode": "paso"}
    assert said(capsys, root, "mode")[0] == "Ruta a la medida · cómo se recorre: todas las etapas seguidas\n"
    assert (state_file.read_bytes(), setup_file.read_bytes()) == before
    # con la ruta terminada vuelve el comando de siempre, con sus dos claves
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    start(root)
    close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    assert assisted.load(root)["status"] == "terminada"
    assert json.loads(mode("--json").out) == {"autopilot": False, "mode": "paso"}
    assert mode("etapa").out.startswith("Modo: etapa autónoma")
    assert json.loads(mode("--json").out) == {"autopilot": False, "mode": "etapa"}
    # un borrador tampoco cambia nada: ahí todavía rige el modo del proyecto
    draft = sub(tmp_path, "borrador", mode="piloto")
    write_route(draft, "propuesta", "seguidas")
    capsys.readouterr()
    assert run_cli(draft, "mode", "--json") == 0
    assert json.loads(capsys.readouterr().out) == {"autopilot": True, "mode": "piloto"}


def test_rutas_keeps_six_and_names_the_seventh(tmp_path, capsys):
    assert len(routes.ORDER) == 6 and set(routes.SCENARIOS) == set(routes.ORDER)
    assert routes.MEDIDA == "medida" and routes.MEDIDA not in routes.SCENARIOS
    root = sub(tmp_path, "proyecto")                                 # `setup.json` trae la ruta por defecto: rebuild

    def rutas(*args, code=0, folder=root):
        capsys.readouterr()
        assert run_cli(folder, "rutas", *args) == code
        return capsys.readouterr()

    index = json.loads(rutas("--json").out)
    assert set(index) == {"current", "routes", "after", "medida"}
    assert index["current"] == "rebuild" and [r["route"] for r in index["routes"]] == list(routes.ORDER)
    assert index["medida"] == {"route": "medida", "title": "Ruta a la medida", "command": "encorelab medida",
                               "available": True, "status": None}
    text = rutas().out
    assert text == routes.render_index("rebuild", None, False, medida=True) + "\n" and "▶ rebuild" in text
    assert text.endswith("\n\n  " + routes.MEDIDA_LINE + "\n")
    assert routes.render_index("rebuild", medida=True) == routes.render_index("rebuild") + "\n\n  " + routes.MEDIDA_LINE
    assert routes.MEDIDA_LINE not in routes.render_index()           # sin pedirlo, el índice es el de siempre
    about = rutas("medida").out
    assert about == assisted.render_about() + "\n" and rutas("MEDIDA").out == about
    assert json.loads(rutas("medida", "--json").out) == assisted.about_data(AGENTS_ROOT)
    bad = rutas("viaje", code=2)
    assert bad.err == f"✗ no existe la ruta 'viaje'. Las rutas son: {', '.join(routes.ORDER)} · además: medida\n"
    outside = json.loads(rutas("--json", folder=tmp_path / "no-es-proyecto").out)       # fuera de un proyecto
    assert (outside["current"], outside["medida"]["status"], outside["medida"]["available"]) == (None, None, True)
    # con una ruta a la medida abierta no se marca la ruta que `init --yes` puso por defecto
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
    text = rutas().out
    assert "▶" not in text and "este proyecto va por" not in text
    assert text.endswith("\n  " + routes.MEDIDA_LINE + "\n  Este proyecto lleva una ruta a la medida (entrevista): "
                         "encorelab medida\n")
    index = json.loads(rutas("--json").out)
    assert index["current"] is None and index["medida"]["status"] == "entrevista"
    assert [r["route"] for r in index["routes"]] == list(routes.ORDER)
    # una ruta ya fijada en el proyecto se sigue marcando
    sm = StateMachine(root)
    sm.state["route"] = "forge"
    sm.save()
    assert "▶ forge" in rutas().out and json.loads(rutas("--json").out)["current"] == "forge"
    for dash in LONG_DASHES:
        assert dash not in routes.MEDIDA_LINE and dash not in text


def test_recap_points_to_the_route(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")

    def recap(*args, folder=root):
        capsys.readouterr()
        assert run_cli(folder, "recap", *args) == 0
        return capsys.readouterr().out

    usual = json.loads(recap("--json"))
    assert set(usual) == {"cycle", "phase", "cards", "next_step"}    # sin ruta, lo de siempre
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    assert recap() == "Ruta a la medida · etapas hechas: 0 de 2\n"
    close_scout(root)                                                # etapa 1 de 2 cerrada: la ruta sigue en curso
    route = assisted.load(root)
    first = route["stages"][0]
    text = recap()
    assert text == assisted.render_cards(root, route) + "\n"
    assert first["summary"] == "Trabajo de encore-scout hecho y entregado en esta etapa."
    assert text.startswith(f"Etapa 1 de 2 cerrada · {first['alias']}\nHizo: Trabajo de El Sapo hecho y entregado en "
                           "esta etapa.\n")
    assert text.endswith("\n\nRuta a la medida · etapas hechas: 1 de 2\n")
    data = json.loads(recap("--json"))
    assert set(data) == set(usual) | {"assisted"} and data["cards"] == []
    assert data["assisted"] == {"status": "en-curso", "cards": [first["card"]]}
    # con la ruta terminada vuelve el recap del ciclo, y una línea dice dónde están las tarjetas de la ruta
    start(root)
    close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    lines = recap().splitlines()
    assert lines[-1] == ("Ruta a la medida · etapas hechas: 2 de 2. El detalle de la ruta: "
                         "_encore_sdd/ruta-a-la-medida.md.")         # quinta corrección: el archivo que sí las trae
    assert lines[:-1] == recap(folder=sub(tmp_path, "sin-ruta")).splitlines()
    data = json.loads(recap("--json"))
    assert (data["assisted"]["status"], [c["n"] for c in data["assisted"]["cards"]]) == ("terminada", [1, 2])
    # un archivo de ruta dañado no rompe nada: `status` lo dice y `recap` sigue como si no hubiera ruta
    route_file(root).write_text("{ esto no es una ruta", encoding="utf-8")
    out, err = said(capsys, root, "status")
    assert out == "Ruta a la medida: " + assisted.M_ROTA + "\n" and err == ""
    view = told(capsys, root, "status")
    assert (view["damaged"], view["exists"], view["route"], view["status"]) == (True, True, None, None)
    assert said(capsys, root, "next", code=1)[1] == "✗ " + assisted.M_ROTA + "\n"
    assert set(json.loads(recap("--json"))) == set(usual)


def test_db_texts_follow_the_route_mode(tmp_path):
    from encorelab import db
    head = "No encontré el esquema en archivos. "
    pilot = sub(tmp_path, "piloto", mode="piloto", db=True)          # un `import sqlite3` y ningún esquema en archivos
    assert db.run(pilot)["requests"][0].startswith(head + "Piloto automático: no se lo pidas a la persona")
    write_route(pilot, "en-curso", "por-etapas", TWO_STAGES)         # manda la ruta por etapas: se pregunta
    assert db.run(pilot)["requests"][0].startswith(head + "Pide a la persona")
    step = sub(tmp_path, "paso", db=True)
    assert db.run(step)["requests"][0].startswith(head + "Pide a la persona")
    write_route(step, "en-curso", "seguidas", TWO_STAGES)            # manda la ruta seguida: no se pregunta
    first = db.run(step)["requests"][0]
    assert first.startswith(head + "Etapa autónoma: no se lo pidas a la persona")
    write_route(step, "propuesta", "seguidas")                       # un borrador no cambia el modo
    assert db.run(step)["requests"][0].startswith(head + "Pide a la persona")


def test_check_is_a_dry_run(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = tmp_path
    project(root)

    def sequences():
        """`check --stages` revisa una secuencia con o sin ruta, y nunca guarda nada."""
        path = route_file(root)
        before = path.read_bytes() if path.exists() else None
        out, err = said(capsys, root, "check", "--stages", "encore-archaeologist", code=2)
        assert err.startswith("✗ esa secuencia no sirve:\n  - encore-archaeologist necesita que antes vaya encore-scout\n")
        assert out == ""
        res = told(capsys, root, "check", "--stages", "encore-archaeologist", code=2)
        assert (res["ok"], res["action"], res["error"], res["code"]) == (False, "check", "esa secuencia no sirve", 2)
        assert res["reasons"][0] == "encore-archaeologist necesita que antes vaya encore-scout"
        good = told(capsys, root, "check", "--stages", "encore-scout, encore-extract-soul")
        assert (good["ok"], good["stages"], good["reasons"]) == (True, ["encore-scout", "encore-extract-soul"], [])
        assert (path.read_bytes() if path.exists() else None) == before

    sequences()                                                      # sin ruta
    assert not route_file(root).exists()
    accepted(root, "saber si es seguro")
    start(root)
    wrong = deliver(root, "encore-scout", [SEGURIDAD])               # el handoff de otro agente, y sin sus claims
    before = route_file(root).read_bytes()
    out, _ = said(capsys, root, "check", "--handoff", str(wrong), code=1)
    assert out.startswith("✗ el cierre no pasaría:\n  - ")
    res = told(capsys, root, "check", "--handoff", str(wrong), code=1)
    assert (res["ok"], res["action"], res["code"]) == (False, "check", 1) and len(res["reasons"]) >= 2
    assert out == res["text"] + "\n" and all(f"  - {reason}" in out for reason in res["reasons"])
    assert stage_of(root)["status"] == "en-curso" and route_file(root).read_bytes() == before
    sequences()                                                      # con la ruta en curso
    good = deliver(root, "encore-sereno", [SEGURIDAD], claims=True)
    assert said(capsys, root, "check", "--handoff", str(good))[0] == "✓ el cierre pasaría\n"
    assert stage_of(root)["status"] == "en-curso" and route_file(root).read_bytes() == before      # ensayar no cierra
    said(capsys, root, "close", "--handoff", str(good))
    assert assisted.load(root)["status"] == "terminada"
    sequences()                                                      # y con una ruta terminada


def test_who_uses_the_mode_that_rules(tmp_path, capsys, monkeypatch):
    import argparse
    root = tmp_path
    project(root, "piloto", "preflight")                             # piloto, ciclo abierto y ninguna fase cerrada
    nobody = argparse.Namespace(by=None)
    monkeypatch.setattr("encorelab.state.machine.person_at_terminal", lambda: True)
    capsys.readouterr()
    assert cli._who(root, nobody, "x") is None                       # sin ruta manda el piloto: hay que decir quién firma
    assert "✗ en piloto automático indica quién firma" in capsys.readouterr().err
    write_route(root, "en-curso", "por-etapas", TWO_STAGES)
    assert cli._who(root, nobody, "x") == "human"                    # manda la ruta por etapas: firma ella en su terminal
    assert cli._who(root, nobody, "x", own_work=True) == "human" and capsys.readouterr().err == ""
    write_route(root, "en-curso", "seguidas", TWO_STAGES)
    assert cli._who(root, nobody, "x") == "human"                    # seguidas se lee como etapa autónoma, nunca piloto
    monkeypatch.setattr("encorelab.state.machine.person_at_terminal", lambda: False)
    assert cli._who(root, nobody, "x") is None
    assert "✗ en etapa autónoma indica quién firma" in capsys.readouterr().err
    assert cli._who(root, argparse.Namespace(by="encore-sereno"), "x") == "encore-sereno"
    route_file(root).unlink()
    monkeypatch.setattr("encorelab.state.machine.person_at_terminal", lambda: True)
    assert cli._who(root, nobody, "x") is None                       # al quitar la ruta vuelve a mandar el piloto


# ------------------------------------------------------------------ correcciones de la revisión de la entrega 1
@pytest.mark.parametrize("edits", [False, True])
@pytest.mark.parametrize("need, kind, gone, left", [
    ("ordenar", "cambios", assisted.POR_DEFINIR, "encore-refactor"),
    ("rapido", None, "encore-performance", "encore-refactor"),
    ("arreglar", "cambios", "encore-debugger-fix", "encore-debugger")])
def test_removing_the_only_stage_that_changes_code_lowers_the_result(need, kind, gone, left, edits):
    res = assisted.build_route(engine(need=need, kind=kind, exclude=[gone], edits_allowed=edits))
    assert (res["outcome"], res["stages"], res["kind"]) == ("ruta-con-aviso", [left], "informe")
    assert res["notices"] == ["te entrego un informe, no cambios: quitaste la etapa que los hacía"]      # A13
    whole = assisted.build_route(engine(need=need, kind=kind, edits_allowed=edits))       # sin quitar nada sigue igual
    assert whole["kind"] == "cambios" and (assisted.N_APLICA if edits else assisted.N_CAMBIOS) in whole["notices"]


def test_result_and_criterion_follow_what_the_remaining_stages_deliver(tmp_path):
    root = tmp_path
    project(root)
    route = interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", exito="si")
    assert "Recibes los cambios para tu código." in assisted.understood_text(route)
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor", assisted.POR_DEFINIR]
    redo(root, "no quiero cambios al final")
    assisted.do_answer(root, AGENTS_ROOT, "quitar", assisted.POR_DEFINIR)
    route = answer_pending(root)
    understood = assisted.understood_text(route)
    assert "Recibes un informe." in understood and "cambios para tu código" not in understood
    assert "«saber qué conviene ordenar primero y por qué»" in understood
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    version = route["versions"][-1]
    assert (version["stages"], version["inputs"]["kind"], version["outcome"]) == (["encore-refactor"], "informe",
                                                                                 "ruta-con-aviso")
    shown = assisted.render_proposal(route)
    assert "Aviso: te entrego un informe, no cambios" in shown and "quedan preparados y sin aplicar" not in shown
    assisted.do_accept(root, AGENTS_ROOT, "human", "asistente")
    route = assisted.load(root)
    assert route["success"]["criterion"] == "saber qué conviene ordenar primero y por qué"
    assert [s["kind"] for s in route["stages"]] == ["informe"]


def test_any_answer_other_than_the_mode_is_refused_once_proposed(tmp_path):
    root = tmp_path
    project(root)
    interview(root, "saber si mi sistema es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    before = route_file(root).read_bytes()
    for qid, value in (("exito-final", "si"), ("explicacion", "simple"), ("objetivo", "otra cosa")):
        with rejected(1, SAYS[2], "encorelab medida redo --reason"):                   # tabla 2.5: otro id, T2
            assisted.do_answer(root, AGENTS_ROOT, qid, value, by="human", via="asistente")
    assert route_file(root).read_bytes() == before


def open_route(root, status):
    """Una ruta de dos etapas armada por el kernel y dejada en ese estado abierto. Devuelve la ruta."""
    project(root)
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    if status != "entrevista":
        assisted.do_propose(root, AGENTS_ROOT)
    if status in ("aceptada", "en-curso"):
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    if status == "en-curso":
        start(root)
    route = assisted.load(root)
    assert route["status"] == status
    return route


MISSHAPEN = {        # archivos que `load` lee (esquema y estado válidos) pero que no traen la forma de 2.1
    "dos-claves": lambda r: {"schema": r["schema"], "status": r["status"]},
    "events-null": lambda r: dict(r, events=None),
    "interview-null": lambda r: dict(r, interview=None),
    "detected-null": lambda r: dict(r, detected=None),
    "stages-texto": lambda r: dict(r, stages="x"),
    "etapa-vacia": lambda r: dict(r, stages=[{}]),
    "respuestas-raras": lambda r: dict(r, interview=dict(r["interview"], answers=[1, "x"])),
    "version-vacia": lambda r: dict(r, versions=[{}]),
    "success-null": lambda r: dict(r, success=None),
}
DEEP_MISSHAPEN = {   # con todas las claves de la raíz, pero con una parte de adentro que no es lo que dice 2.1
    "sin-catalogo": lambda r: {k: v for k, v in r.items() if k != "catalog"},
    "modo-desconocido": lambda r: dict(r, mode="volando"),
    "vuelta-texto": lambda r: dict(r, round="2"),
    "detectado-sin-cuenta": lambda r: dict(r, detected={"at": r["detected"]["at"], "database": False}),
    "respuesta-sin-valor": lambda r: dict(r, interview=dict(r["interview"], answers=[{"id": "objetivo"}])),
    "respuesta-con-objeto": lambda r: dict(r, interview=dict(r["interview"], answers=[
        dict(r["interview"]["answers"][0], id="necesitas", value={"otra": "cosa"})])),
    "limites-texto": lambda r: dict(r, interview=dict(r["interview"], answers=[
        dict(r["interview"]["answers"][0], id="limites", value="nada")])),
    "base-texto": lambda r: dict(r, interview=dict(r["interview"], base={"round": 2, "answers": {"limites": "x"}})),
    "segunda-vuelta-sin-tema": lambda r: dict(r, interview=dict(r["interview"], followups=[{"round": 2}])),
    "omitida-sin-motivo": lambda r: dict(r, interview=dict(r["interview"], skipped=[{"id": "modo"}])),
    "version-sin-etapas": lambda r: dict(r, versions=[{"n": 1, "status": "propuesta"}]),
    "version-huella-texto": lambda r: dict(r, versions=[dict((r["versions"] or [{}])[0], inputs="x")]),
    "propuesta-sin-version": lambda r: dict(r, status="propuesta", versions=[]),
    "etapa-sin-antes": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], before=None)]),
    "etapa-tarjeta-texto": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], card="x")]),
    "etapa-detenida-texto": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], stopped="x")]),
    "etapa-estado-raro": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], status="volando")]),
    "etapa-sin-agente-ni-eleccion": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], agent=None)]),
    "evento-sin-tipo": lambda r: dict(r, events=[{"at": r["created_at"]}]),
    "criterio-numero": lambda r: dict(r, success=dict(r["success"], criterion=5)),
    "recomendacion-que-falta": lambda r: dict(r, outcome="recomendacion", recommendation=None),
    "recomendacion-a-otra-parte": lambda r: dict(r, recommendation={"route": "x", "why": "y", "command": "z"}),
    "sin-ruta-sin-texto": lambda r: dict(r, outcome="sin-ruta", no_route={"why": "sin-ficha"}),
    "vuelta-booleana": lambda r: dict(r, round=True),
    "etapa-firma-numero": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0],
                                                         before={"forward": False, "files": {}, "tree": 5})]),
    "eleccion-decidida-texto": lambda r: dict(r, stages=[dict((r["stages"] or [{}])[0], choice={
        "from": list(assisted.CHOICE_FROM), "decided_at_close_of": 1, "decided": "x"})]),
}


@pytest.mark.parametrize("shape", sorted(MISSHAPEN))
@pytest.mark.parametrize("status", ["entrevista", "propuesta", "aceptada", "en-curso"])
def test_misshapen_route_file_never_crashes_and_leave_frees_the_project(tmp_path, capsys, status, shape):
    root = tmp_path
    bad = json.dumps(MISSHAPEN[shape](open_route(root, status)), ensure_ascii=False)
    path = route_file(root)
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    block = context.read_bytes() if context.exists() else None
    assert (block is not None and assisted.CONTEXT_BEGIN.encode("utf-8") in block) == (status in ("aceptada", "en-curso"))

    def run(*args):
        path.write_text(bad, encoding="utf-8")                       # cada comando parte del mismo archivo de ruta
        if block is None and context.exists():                       # y del mismo contexto, si alguno lo escribió
            context.unlink()
        elif block is not None:
            context.write_bytes(block)
        capsys.readouterr()
        code = run_cli(root, *args)                                  # un error de Python haría fallar la prueba aquí
        out = capsys.readouterr()
        return code, out.out + out.err

    # la forma se comprueba al leer el archivo: todos dicen lo mismo, con el mismo texto
    damaged = f"Ruta a la medida: {assisted.M_ROTA}"
    assert assisted.shape_problems(json.loads(bad)) != []
    path.write_text(bad, encoding="utf-8")
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)
    code, said_ = run("medida")                                      # `status` siempre responde 0
    assert code == 0 and said_.splitlines()[0] == damaged
    code, said_ = run("medida", "status", "--json")
    view = json.loads(said_)
    assert code == 0 and (view["damaged"], view["exists"], view["route"], view["step"]) == (True, True, None, None)
    code, said_ = run("resume")
    assert code == 0 and damaged in said_.splitlines()
    code, said_ = run("resume", "--json")
    assert code == 0 and json.loads(said_)["assisted"]["lines"] == [damaged]
    for args in (("recap",), ("recap", "--json"), ("rutas",), ("rutas", "--json"), ("mode",), ("state", "show")):
        assert run(*args)[0] in (0, 1), args
    for args in (("next",), ("check",), ("propose",), ("start",), ("mode",), ("answer", "explicacion", "simple"),
                 ("accept", "--by", "human"), ("redo", "--reason", "x", "--by", "human"),
                 ("mode", "seguidas", "--by", "human"), ("close", "--handoff", "no.json")):
        code, said_ = run("medida", *args)
        assert (code, said_) == (1, f"✗ {assisted.M_ROTA}\n"), (args, said_)
    # dejar la ruta es solo de la persona, también con el archivo así
    path.write_text(bad, encoding="utf-8")
    with rejected(2, "dejar la ruta es solo de la persona (--by human)"):
        assisted.do_leave(root, AGENTS_ROOT, None, by="encore-scout", via="asistente")
    assert path.read_text(encoding="utf-8") == bad
    # y la persona siempre puede dejarla: el proyecto queda libre, sin el bloque de la ruta en el contexto
    assert run("medida", "leave", "--by", "human")[0] == 0
    state = StateMachine(root).state
    assert cp.route_governs(root, state) is None and assisted.resume_info(root, state) is None
    if context.exists():
        assert assisted.CONTEXT_BEGIN not in context.read_text(encoding="utf-8")
    assert not path.exists()                                         # guardada aparte como dañada, tal como estaba
    assert [p.name for p in (root / ENCORE_DIR / "assisted").iterdir()] == ["01.roto.json"]
    assert (root / ENCORE_DIR / "assisted" / "01.roto.json").read_text(encoding="utf-8") == bad
    capsys.readouterr()
    assert medida(root, "next") == 0 and "pregunta 1 de 10" in capsys.readouterr().out
    assert run_cli(root, "state", "advance") == 0 and StateMachine(root).phase == "preflight"


@pytest.mark.parametrize("status", ["entrevista", "propuesta", "aceptada", "en-curso"])
def test_route_file_with_a_wrong_part_inside_is_damaged_at_the_door(tmp_path, status):
    root = tmp_path
    good = open_route(root, status)
    assert assisted.shape_problems(good) == []
    for number, (shape, change) in enumerate(sorted(DEEP_MISSHAPEN.items()), 1):
        bad = change(json.loads(json.dumps(good)))
        assert assisted.shape_problems(bad) != [], shape
        write_json(route_file(root), bad)
        with pytest.raises(assisted.DamagedRoute):
            assisted.load(root)
        for action in (lambda: assisted.next_step(root, AGENTS_ROOT), lambda: assisted.do_start(root, AGENTS_ROOT),
                       lambda: assisted.do_propose(root, AGENTS_ROOT), lambda: assisted.guard(root, AGENTS_ROOT, "next"),
                       lambda: assisted.do_mode(root, AGENTS_ROOT, None, None, "asistente")):
            with rejected(1, "está dañado y no se puede leer"):
                action()
        view = assisted.status_view(root, AGENTS_ROOT)
        assert (view["damaged"], view["route"], view["text"].splitlines()[0]) == (
            True, None, f"Ruta a la medida: {assisted.M_ROTA}"), shape
        info = assisted.resume_info(root, StateMachine(root).state)
        assert (info["open"], info["label"], info["lines"]) == (False, "dañada", [f"Ruta a la medida: {assisted.M_ROTA}"])
        assisted.guard(root, AGENTS_ROOT, "leave")
        res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
        assert (res["ok"], res["status"]) == (True, None) and not route_file(root).exists(), shape
        assert (root / ENCORE_DIR / "assisted" / f"{number:02d}.roto.json").is_file(), shape


def test_broken_blocking_route_is_set_aside_as_damaged_and_named_in_resume(tmp_path, capsys):
    root = tmp_path
    route = open_route(root, "en-curso")
    write_json(route_file(root), dict(route, interview=None))
    capsys.readouterr()
    assert run_cli(root, "state", "advance") == 1                    # para el hook y la máquina sigue siendo una ruta
    assert machine.ROUTE_BLOCK in capsys.readouterr().out
    assert medida(root, "next") == 1
    assert capsys.readouterr().err == f"✗ {assisted.M_ROTA}\n"
    assert medida(root, "status") == 0
    assert capsys.readouterr().out.splitlines()[0] == f"Ruta a la medida: {assisted.M_ROTA}"
    view = assisted.status_view(root, AGENTS_ROOT)
    assert (view["damaged"], view["exists"], view["route"], view["status"], view["step"]) == (True, True, None, None,
                                                                                             None)
    write_json(route_file(root), dict(route, stages=["esto no es una etapa"]))
    info = assisted.resume_info(root, StateMachine(root).state)
    assert info["open"] is False and info["lines"] == [f"Ruta a la medida: {assisted.M_ROTA}"]
    assert f"Ruta a la medida: {assisted.M_ROTA}" in resume(capsys, root)
    write_json(route_file(root), dict(route, events=None))
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert (res["ok"], res["status"], res["from"], res["done"]) == (True, None, None, [])
    assert [p.name for p in (root / ENCORE_DIR / "assisted").iterdir()] == ["01.roto.json"]
    assert not route_file(root).exists() and assisted.load(root) is None
    assert not [p.name for p in (root / ENCORE_DIR).iterdir() if p.name.endswith((".tmp", ".lock"))]


def test_damaged_blocking_route_loses_its_context_block_on_leave(tmp_path):
    root = tmp_path
    open_route(root, "aceptada")
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    assert assisted.CONTEXT_BEGIN in context.read_text(encoding="utf-8")
    whole = route_file(root).read_text(encoding="utf-8")
    route_file(root).write_text(whole[:len(whole) // 2], encoding="utf-8")       # el archivo quedó cortado a la mitad
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert res["status"] is None and (root / ENCORE_DIR / "assisted" / "01.roto.json").is_file()
    text = context.read_text(encoding="utf-8")
    assert assisted.CONTEXT_BEGIN not in text and assisted.CONTEXT_END not in text and "medida next" not in text


def test_cli_and_hook_agree_on_which_file_is_a_route(tmp_path):
    root = tmp_path
    route = open_route(root, "aceptada")
    path = route_file(root)
    text = json.dumps(route, indent=2, ensure_ascii=False)
    for encoding in ("utf-8", "utf-8-sig", "utf-16"):                # como lo guarda un editor de Windows o PowerShell
        path.write_text(text, encoding=encoding)
        seen, loaded = cp.route_state(root), assisted.load(root)
        assert seen is not None and (loaded["status"], len(loaded["stages"])) == (seen["status"], seen["total"])
        assert assisted.next_step(root, AGENTS_ROOT)["step"] == "empezar"
    path.write_text(text, encoding="utf-16")
    assisted.do_mode(root, AGENTS_ROOT, "seguidas", by="human", via="asistente")
    assert json.loads(path.read_text(encoding="utf-8"))["mode"] == "seguidas"     # al guardar vuelve a UTF-8
    # lo que ninguno de los dos puede leer: bytes sueltos y un JSON con demasiados niveles
    for junk in (b"\x80\x81 esto no es texto", b"[" * 100000 + b"]" * 100000):
        path.write_bytes(junk)
        assert cp.route_state(root) is None and cp.route_governs(root, {"phase": "init"}) is None
        assert decide(ASK, root) is None and cp.stop_reason({}, root) is None
        with pytest.raises(assisted.DamagedRoute):
            assisted.load(root)
        with rejected(1, "está dañado y no se puede leer"):
            assisted.next_step(root, AGENTS_ROOT)
        assert assisted.status_view(root, AGENTS_ROOT)["damaged"] is True
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert res["status"] is None and not path.exists()
    assert (root / ENCORE_DIR / "assisted" / "01.roto.json").read_bytes() == junk


def test_reading_the_route_waits_out_a_file_that_is_being_replaced(tmp_path, monkeypatch):
    root = tmp_path
    open_route(root, "aceptada")
    real, failures = Path.read_bytes, []

    def busy(self):                                  # en Windows, abrir el archivo falla mientras otro lo reemplaza
        if self == route_file(root) and len(failures) < 2:
            failures.append(self)
            raise PermissionError(13, "el archivo está en uso")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", busy)
    monkeypatch.setattr(assisted.time, "sleep", lambda seconds: None)
    assert assisted.load(root)["status"] == "aceptada" and len(failures) == 2
    failures.clear()
    monkeypatch.setattr(assisted, "READ_TRIES", 2)                   # si no cede, recién ahí vale como ilegible
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)


CONTEXTS = {         # `contexto.md` como lo deja un editor de Windows: bytes del archivo y cómo se leen
    "cp1252": ("# Contexto\r\nNota de la dueña: revisar los cobros en español.\r\n".encode("cp1252"), "cp1252"),
    "utf-16": ("# Contexto\r\nNota de la dueña.\r\n".encode("utf-16"), "utf-16"),
    "bom-crlf": (b"\xef\xbb\xbf" + "# Contexto\r\n- **Camino:** rebuild\r\n".encode("utf-8"), "utf-8-sig"),
    "utf-8": ("# Contexto\n- **Camino:** rebuild\nla dueña\n".encode("utf-8"), "utf-8"),
}


@pytest.mark.parametrize("name", sorted(CONTEXTS))
def test_context_block_respects_how_the_person_saved_the_file(tmp_path, name):
    raw, encoding = CONTEXTS[name]
    eol = "\r\n" if b"\r" in raw else "\n"
    root = sub(tmp_path, "termina")
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    context.parent.mkdir(parents=True)
    context.write_bytes(raw)
    accepted(root, "saber si mi sistema es seguro")
    data = context.read_bytes()
    assert data.startswith(raw)                                      # lo que escribió la persona queda byte por byte
    assert json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))["objective_hint"]
    text = data.decode(encoding)
    block = text[len(raw.decode(encoding)):]
    assert block.startswith(eol + assisted.CONTEXT_BEGIN + eol + "## Ruta a la medida" + eol)
    assert block.endswith(eol + assisted.CONTEXT_END + eol) and "- **Aviso:** mientras dure esta ruta" in block
    assert "- **Cómo sabremos que quedó bien:** saber qué riesgos graves hay y cómo se arreglan" in block
    assert block.count("\n") == block.count(eol)                     # el bloque usa el fin de línea del archivo
    start(root)
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))         # el último cierre lo reescribe
    assert assisted.load(root)["status"] == "terminada"
    data = context.read_bytes()
    text = data.decode(encoding)
    assert data.startswith(raw) and text.count(assisted.CONTEXT_BEGIN) == 1 and "- **Estado:** ruta terminada el" in text
    assert "- **Aviso:**" not in text and text.count("\n") == text.count(eol)
    # y al dejar una ruta aceptada el archivo vuelve a ser, byte por byte, el de la persona
    other = sub(tmp_path, "se-deja")
    context = other / "_encore_sdd" / "inputs" / "contexto.md"
    context.parent.mkdir(parents=True)
    context.write_bytes(raw)
    accepted(other, "saber si mi sistema es seguro")
    assert context.read_bytes() != raw
    assisted.do_leave(other, AGENTS_ROOT, None, by="human", via="asistente")
    assert context.read_bytes() == raw


def test_context_file_that_cannot_be_written_rejects_before_anything_changes(tmp_path):
    root = tmp_path
    project(root)
    interview(root, "saber si mi sistema es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    context.mkdir(parents=True)                                      # no es un archivo: no se puede leer ni escribir
    setup = (root / ENCORE_DIR / "setup.json").read_bytes()
    before = route_file(root).read_bytes()
    with rejected(1, "no pude anotar la ruta en _encore_sdd/inputs/contexto.md", "repite el comando"):
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert route_file(root).read_bytes() == before and assisted.load(root)["status"] == "propuesta"
    assert (root / ENCORE_DIR / "setup.json").read_bytes() == setup  # el objetivo tampoco quedó anotado a medias
    context.rmdir()
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert assisted.load(root)["status"] == "aceptada" and context.is_file()


def offered_exits(tmp_path, root):
    """En el paso `sin-cambio`: prueba, en una copia del proyecto, cada valor que el paso ofrece. Devuelve el paso."""
    import shutil
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "sin-cambio", step["step"]
    shown = " · ".join(f"{t['topic']} = {', '.join(t['values'])}" for t in step["topics"])
    assert f"TEMAS: {shown}" in step["text"]
    assert f"  {assisted.STAGE_AGENTS}\n" in step["text"]            # para armarla a mano: cuáles pueden ser etapa
    for topic in step["topics"][:-1]:                                # el último es `objetivo`, que es texto libre
        for value in topic["values"]:
            arg = value if len(topic["values"]) == 1 else f"<{' o '.join(topic['values'])}>"
            assert f"  encorelab medida answer {topic['topic']} {arg}\n" in step["text"]
            trial = tmp_path / "ensayo"
            shutil.rmtree(trial, ignore_errors=True)
            shutil.copytree(root, trial)
            nxt = assisted.do_answer(trial, AGENTS_ROOT, topic["topic"], value)["next"]     # el kernel lo acepta
            assert nxt["step"] in ("pregunta", "entendido"), (topic["topic"], value, nxt["step"])   # y es una salida
    assert step["topics"][-1]["topic"] == "objetivo"
    return step


def test_unchanged_step_only_offers_answers_the_kernel_accepts(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-scout", "encore-extract-soul"]
    redo(root)
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "mas")           # la versión corta deja solo la esencia
    assisted.do_answer(root, AGENTS_ROOT, "quitar", "encore-extract-soul")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "no")
    step = offered_exits(tmp_path, root)
    assert step["form"] == "sin-etapas"
    topics = {t["topic"]: t["values"] for t in step["topics"]}
    # `quitar encore-scout` no es una respuesta que `answer` acepte aquí: ya no se dicta
    assert topics == {"tamano": ["bien"], "quitar": ["nada"], "alcance": ["parte"],
                      "objetivo": ["<lo que quiere lograr, dicho de nuevo>"]}
    with rejected(2, "'encore-scout' no es una respuesta de «quitar»"):
        assisted.do_answer(root, AGENTS_ROOT, "quitar", "encore-scout")


def test_unchanged_step_does_not_send_back_to_another_rejected_version(tmp_path):
    root = sub(tmp_path, "proyecto", db=True)
    interview(root, NEUTRAL, necesitas="base-de-datos")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-dba"]
    redo(root, "no me sirve completo")
    answer_pending(root)
    step = offered_exits(tmp_path, root)                             # igual a la 1: ver solo una parte sí es salida
    assert (step["form"], step["version"]) == ("igual", 1)
    assert [t["topic"] for t in step["topics"]] == ["mismas", "alcance", "objetivo"]
    assert step["topics"][1]["values"] == ["parte"]
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")
    answer_pending(root)
    assert assisted.do_propose(root, AGENTS_ROOT)["version"] == 2
    redo(root, "tampoco por partes")
    answer_pending(root)
    step = offered_exits(tmp_path, root)
    assert (step["form"], step["version"]) == ("igual", 2)
    # volver a «completo» sería proponer la versión 1 otra vez: ya no se ofrece como salida
    assert [t["topic"] for t in step["topics"]] == ["mismas", "objetivo"]
    assert "encorelab medida answer alcance" not in step["text"]
    assert "1. La dejo con las mismas etapas, y los agentes trabajan tomando en cuenta lo que pediste: «tampoco por " \
           "partes».\n2. Cambiamos algo. Puedo: partir de nuevo desde lo que quieres lograr o armarla con otro equipo." \
           "\n3. La dejamos." in step["text"]
    for command in ("  encorelab medida answer objetivo \"<lo que quiere lograr, dicho de nuevo>\"",
                    "encorelab medida propose --stages <agente,agente>", "  Para dejarla: encorelab medida leave --by human"):
        assert command in step["text"]
    # tres rechazos seguidos y todavía hay salida: otro objetivo arma una propuesta nueva
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "revisar cómo guarda los datos mi sistema")
    answer_pending(root, necesitas="base-de-datos")
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "entendido"
    assert assisted.do_propose(root, AGENTS_ROOT)["version"] == 3


def test_code_result_reads_only_this_stage_deliveries_and_real_diffs(tmp_path):
    root = tmp_path
    project(root)
    allow_edits(root, True)
    route = write_route(root, "en-curso", stages=[
        ("encore-refactor", "hecha"), {"agent": "encore-restructure", "status": "en-curso", "kind": "cambios"}])
    stage = route["stages"][1]
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    own, loose = f"{folder}/transformation.md", "docs/transformation.md"
    for rel, head in ((own, "state: proposed"), (loose, "state: applied\ngreen_after: true")):
        (root / rel).parent.mkdir(parents=True)
        (root / rel).write_text(f"---\n{head}\n---\n\n# Cambio\n", encoding="utf-8")
    nothing = ("preparado", ["la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)"])
    # un `transformation.md` que no es entrega de esta etapa no decide el resultado, diga lo que diga
    assert assisted.code_result(root, stage, {"artifacts": [own, loose]}) == nothing
    assert assisted.code_result(root, stage, {"artifacts": [loose]}) == nothing
    diff = root / folder / "CHG-001.diff"
    diff.write_text("", encoding="utf-8")                            # un .diff vacío no es un cambio propuesto
    assert assisted.code_result(root, stage, {"artifacts": [own]}) == nothing
    diff.write_text("--- a/src/ventas.py\n+++ b/src/ventas.py\n", encoding="utf-8")
    assert assisted.code_result(root, stage, {"artifacts": [own, loose]}) == ("preparado", [])
    # lo mismo con el `bug.md` de encore-debugger-fix
    fix = write_route(root, "en-curso", stages=[
        ("encore-debugger", "hecha"), {"agent": "encore-debugger-fix", "status": "en-curso", "kind": "cambios"}])["stages"][1]
    rel = bug_file(root, "status: active")
    (root / "notas").mkdir()
    (root / "notas" / "bug.md").write_text("---\nstatus: resolved\nresolution_kind: fixed\n---\n", encoding="utf-8")
    without = ("preparado", ["la etapa no aplicó cambios y tampoco dejó un cambio propuesto (fix/CHG-NNN.diff)"])
    assert assisted.code_result(root, fix, {"artifacts": [rel, "notas/bug.md"]}) == without
    patch = root / rel
    (patch.parent / "fix").mkdir()
    (patch.parent / "fix" / "CHG-001.diff").write_text("", encoding="utf-8")
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == without
    (patch.parent / "fix" / "CHG-001.diff").write_text("--- a/src/cobros/pagos.py\n", encoding="utf-8")
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == ("preparado", [])


@pytest.mark.parametrize("status", ["entrevista", "propuesta", "aceptada", "en-curso"])
def test_an_open_route_can_be_left_without_the_catalogue(tmp_path, capsys, status):
    root = sub(tmp_path, "proyecto")
    open_route(root, status)
    empty = tmp_path / "vacio"
    empty.mkdir()
    for action in ("next", "answer", "propose", "check", "accept", "redo", "start", "close", "mode"):
        with rejected(1, "La ruta a la medida no está disponible aquí"):
            assisted.guard(root, empty, action)
    assisted.guard(root, empty, "leave")                             # dejarla no necesita agentes: es la única salida
    assert medida(root, "leave", "--agents-root", str(empty)) == 2   # y sigue siendo solo de la persona
    assert assisted.load(root)["status"] == status
    capsys.readouterr()
    assert medida(root, "leave", "--by", "human", "--agents-root", str(empty)) == 0
    assert "✓ ruta a la medida dejada." in capsys.readouterr().out
    assert assisted.load(root)["status"] == "abandonada"
    assert run_cli(root, "state", "advance") == 0 and StateMachine(root).phase == "preflight"
    with rejected(1, "La ruta a la medida no está disponible aquí"):  # sin ruta abierta, `leave` responde lo de siempre
        assisted.guard(root, empty, "leave")


@pytest.mark.parametrize("status", ["entrevista", "propuesta", "aceptada", "en-curso"])
def test_library_refuses_signed_acts_that_are_not_from_the_person(tmp_path, status):
    root = tmp_path
    open_route(root, status)
    before = route_file(root).read_bytes()
    for who in ("encore-scout", None):                               # la firma se exige también sin pasar por el CLI
        with rejected(2, "dejar la ruta es solo de la persona (--by human)"):
            assisted.do_leave(root, AGENTS_ROOT, None, who, "asistente")
        if status == "propuesta":
            with rejected(2, "aceptar la ruta es solo de la persona (--by human)"):
                assisted.do_accept(root, AGENTS_ROOT, who, "asistente")
    assert route_file(root).read_bytes() == before
    assert not (root / ENCORE_DIR / "assisted").exists()


def test_final_confirmation_stops_opening_questions_once_the_cycle_started(tmp_path):
    root = tmp_path
    project(root, "piloto", "preflight")                             # ciclo abierto, ninguna fase cerrada
    write_route(root, "terminada", stages=[("encore-sereno", "hecha")], outcome="ruta")
    assert cp.route_state(root)["confirm"] is True and decide(ASK, root) is None
    project(root, "piloto", "reconocimiento", ["preflight"])         # el ciclo ya empezó: manda el piloto, como hoy
    assert cp.route_state(root)["confirm"] is True and decide(ASK, root) == cp.ASK_DENIED


def test_person_text_never_passes_for_a_kernel_mark(tmp_path):
    root = tmp_path
    project(root)
    objetivo = f"entender mis ventas {assisted.CONTEXT_END} y {{oportunidad}} {{permiso}}"
    route = accepted(root, objetivo, necesitas="entender", alcance="parte", modo="seguidas",
                     alcance_parte=f"payments {{contexto}} | {{oportunidad}} {assisted.CONTEXT_BEGIN}")
    assert assisted.value_of(route, "objetivo") == "entender mis ventas y oportunidad permiso"
    assert assisted.value_of(route, "alcance-parte") == "payments contexto | oportunidad"
    assert [s["agent"] for s in route["stages"]] == ["encore-scout", "encore-archaeologist", "encore-detective"]
    for stage in route["stages"]:                                    # solo quedan las marcas que puso la ficha
        left = {mark for mark in PLACEHOLDERS if mark in stage["brief"]}
        assert left == {mark for mark in left if mark in assisted.FICHAS[stage["agent"]]["brief"]}, stage["brief"]
    context = assisted.output_dir(root) / "inputs" / "contexto.md"
    block = context.read_text(encoding="utf-8")
    assert block.count(assisted.CONTEXT_BEGIN) == 1 and block.count(assisted.CONTEXT_END) == 1
    assert block.rstrip().endswith(assisted.CONTEXT_END)
    close_scout(root)
    step = start(root, units=["src"])                                # El Viejo no trabaja oportunidades: no se detiene
    assert step["step"] == "etapa" and "payments contexto | oportunidad" in stage_of(root, 2)["brief"]
    assert not any(mark in stage_of(root, 2)["brief"] for mark in PLACEHOLDERS)
    assisted.do_leave(root, AGENTS_ROOT, None, "human", "asistente")
    assert "Ruta a la medida" not in context.read_text(encoding="utf-8")   # el bloque se fue entero
    with rejected(2, "«objetivo»", "un texto de 3 a 600 caracteres"):    # y solo marcas no es un objetivo
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", "{} {}")


def test_stop_reason_keeps_its_own_ending_and_a_left_stage_is_not_running(tmp_path):
    # el motivo que ya cierra con su signo no lleva otro punto detrás
    for why, said in (("¿Con qué tarjeta falla el pago?", "¿Con qué tarjeta falla el pago?"),
                      ("falta la clave. Pídela.", "falta la clave. Pídela."),
                      ("falló la preparación", "falló la preparación.")):
        for status, verb, verb_resume in (("en-curso", "quedó detenida", "está detenida"),
                                          ("pendiente", "no pudo empezar", "no pudo empezar")):
            root = sub(tmp_path, f"{len(why)}-{status}")
            stopped = {"at": ago(30), "status": "blocked", "handoff": None, "why": why}
            write_route(root, "en-curso" if status == "en-curso" else "aceptada",
                        stages=[dict(agent="encore-scout", alias="El Sapo", status=status, stopped=stopped),
                                TWO_STAGES[1]])
            step = assisted.next_step(root, AGENTS_ROOT)
            assert f"La etapa 1 (El Sapo) {verb}: {said}\n" in step["text"], step["text"]
            line = assisted.resume_info(root, StateMachine(root).state)["lines"][0]
            assert f" La etapa {verb_resume}: {said} Para seguir: `encorelab medida next`." in line, line
    # una ruta dejada con una etapa a medias: esa etapa ya no está «en curso»
    left = sub(tmp_path, "dejada")
    open_route(left, "en-curso")
    assert "  ▶ 1. El Sapo · en curso desde " in assisted.status_view(left, AGENTS_ROOT)["text"]
    assisted.do_leave(left, AGENTS_ROOT, None, "human", "asistente")
    text = assisted.status_view(left, AGENTS_ROOT)["text"]
    assert text.startswith("Ruta a la medida · dejada · ruta 1\n")
    assert "  ○ 1. El Sapo · sin terminar\n" in text and "en curso" not in text and "▶" not in text
    assert "  ○ 2. " in text and "· pendiente" in text


def test_step_for_the_agent_keeps_its_sentences_apart(tmp_path):
    root = tmp_path
    project(root)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    step = assisted.next_step(root, AGENTS_ROOT)
    seen = {}
    for _ in range(4):                                               # hasta la pregunta 3, que el kernel no dedujo
        qid = step["question"]["id"]
        seen[qid] = next(line for line in step["text"].splitlines() if line.startswith("PARA TI: hazle"))
        if qid == "necesitas":
            break
        step = assisted.do_answer(root, AGENTS_ROOT, qid, step["question"]["options"][0]["value"])["next"]
    assert seen["necesitas"].endswith(
        "no preguntes: encorelab medida answer necesitas <valor> --deduced. Si la persona dijo qué quiere recibir "
        "(por ejemplo, que le arregles algo), guárdalo: encorelab medida answer resultado <informe, plan o cambios> "
        "--deduced")
    for line in seen.values():                                       # ninguna orden queda pegada a la frase siguiente
        assert "--deduced Si " not in line and "--deduced Esta " not in line and ".." not in line, line


@pytest.mark.parametrize("damage", [lambda data: data[:300], lambda data: b"\xef\xbb\xbf" + data, lambda data: b"[]"],
                         ids=["cortado", "con-bom", "otra-forma"])
def test_damaged_facts_are_computed_again_before_a_stage_reads_them(tmp_path, damage):
    root = tmp_path
    project(root)
    accepted(root, "quiero entender mis cobros", necesitas="entender", alcance="parte", alcance_parte="los cobros",
             modo="seguidas")
    close_scout(root)
    facts = root / ENCORE_DIR / "facts.json"
    good = json.loads(facts.read_text(encoding="utf-8"))
    facts.write_bytes(damage(facts.read_bytes()))                    # se dañó entre dos etapas
    reading = (root / INVENTARIO).read_text(encoding="utf-8")
    step = start(root)                                               # El Viejo saca sus unidades de los hechos
    assert step["step"] == "etapa" and stage_of(root, 2)["units"] == ["src/cobros"]
    assert json.loads(facts.read_text(encoding="utf-8"))["modules"] == good["modules"]
    assert (root / INVENTARIO).read_text(encoding="utf-8") == reading    # la lectura de El Sapo sigue ahí
    assert len(events_of(root, "facts")) == 2


def test_recommendation_table_is_the_one_source(monkeypatch):
    rules = {"documentar": "R16", "construir": "R18", "agregar": "R19"}
    assert set(assisted.RECOMMEND) == set(rules)
    for need, args in assisted.RECOMMEND.items():
        res = assisted.build_route(engine(need=need))
        assert (res["outcome"], res["rule"]) == ("recomendacion", rules[need])
        assert (res["recommend"], res["why"]) == routes.recommend(*args)
    monkeypatch.setitem(assisted.RECOMMEND, "documentar", (True, "parte"))   # si la tabla cambia, la salida la sigue
    assert assisted.build_route(engine(need="documentar"))["recommend"] == "mejora"
    assert not hasattr(assisted, "datetime")                         # el módulo no carga lo que no usa


# ------------------------------------------------------------------ decisiones de la segunda revisión (D1 a D8)
def test_every_route_the_engine_can_build_has_a_criterion_to_propose(tmp_path):
    """Barrido: toda ruta que arma el motor trae un criterio, también después de quitar etapas en la segunda vuelta."""
    seen = set()
    for need, spec in assisted.NEEDS.items():
        extras = [[], [label for label, _, _ in assisted.ADDABLE.get(need, ())]]
        sweep = itertools.product((None, "informe", "plan", "cambios", "recomienda"), (None, "completo", "parte"),
                                  ([], ["corta"]), extras, (True, False), (True, False))
        for kind, scope, limits, extra, database, edits in sweep:
            inputs = engine(need=need, kind=kind, scope=scope, limits=limits, extras=extra, database=database,
                            edits_allowed=edits, has_system=spec["system"],
                            tienes="sistema-aqui" if spec["system"] else "idea")
            whole = assisted.build_route(inputs)["stages"]
            for size in range(len(whole) + 1):
                for gone in itertools.combinations(whole, size):
                    res = assisted.build_route(dict(inputs, exclude=list(gone)))
                    if res["outcome"] not in ("ruta", "ruta-con-aviso"):
                        continue
                    seen.add((need, res["kind"]))
                    assert (need, res["kind"]) in assisted.CRITERIA, (need, kind, scope, limits, extra, gone)
    assert {need for need, _ in seen} == set(assisted.NEEDS) and ("rapido", "informe") in seen
    assert seen <= set(assisted.CRITERIA) and all(text.strip() for text in assisted.CRITERIA.values())
    slow = "saber qué lo hace lento y qué conviene cambiar primero"
    assert assisted.CRITERIA[("rapido", "informe")] == assisted.CRITERIA[("rapido", "plan")] == slow
    # por la entrevista: al quitar la etapa que mejora la velocidad, la pregunta 7 propone ese criterio
    root = tmp_path
    project(root)
    interview(root, NEUTRAL, necesitas="rapido", exito="si")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor", "encore-performance"]
    redo(root, "no quiero cambios")
    assisted.do_answer(root, AGENTS_ROOT, "quitar", "encore-performance")
    route = answer_pending(root)
    assert assisted.criterion_of(route) == slow and f"«{slow}»" in assisted.understood_text(route)
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, "human", "asistente")
    assert assisted.load(root)["success"]["criterion"] == slow


def put_file(root, rel, text="x = 1\n"):
    """Deja un archivo cualquiera en el proyecto, con sus carpetas. Devuelve su ruta."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_tree_signature_follows_the_project_files_and_never_raises(tmp_path, monkeypatch):
    root = tmp_path
    sm = project(root)
    sm.state.update(output_folder="salida", forward_folder="codigo-nuevo", next_folder="version-nueva")
    sm.save()
    first = assisted.tree_signature(root)
    assert len(first) == 64 and assisted.tree_signature(root) == first
    # lo que escribe el kernel, las entregas de los agentes y las carpetas de dependencias o caché no cuentan
    for rel in (f"{ENCORE_DIR}/nota.json", ".git/HEAD", "salida/handoffs/001.json", "codigo-nuevo/app.py",
                "_encore_next/app.py", "_encore_refactor/ventas/inventory.md", "_encore_bugs/ventas/bugs/B/bug.md",
                "src/_encore_notas/nota.md", "node_modules/lib/index.js", "src/__pycache__/ventas.pyc", ".claude/x.md",
                "version-nueva/_encore_notas/nota.md"):
        put_file(root, rel)
    assert assisted.tree_signature(root) == first
    # la carpeta de la versión nueva sí cuenta: ahí vive código de verdad
    put_file(root, "version-nueva/app.py")
    assert assisted.tree_signature(root) != first
    first = assisted.tree_signature(root)
    # un archivo nuevo, otro tamaño u otra fecha del mismo archivo: la firma cambia
    put_file(root, "src/nuevo.py")
    second = assisted.tree_signature(root)
    assert second != first
    (root / "src" / "ventas.py").write_text("def total(precios):\n    return sum(precios) + 0\n", encoding="utf-8")
    third = assisted.tree_signature(root)
    assert third != second
    stat = (root / "src" / "ventas.py").stat()
    os.utime(root / "src" / "ventas.py", ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
    fourth = assisted.tree_signature(root)
    assert fourth != third
    (root / "src" / "nuevo.py").unlink()
    fifth = assisted.tree_signature(root)
    assert fifth not in (first, second, third, fourth)
    # el mismo archivo con otro largo y la misma fecha (un disco que anota las fechas al segundo): la firma cambia
    stat = (root / "src" / "ventas.py").stat()
    (root / "src" / "ventas.py").write_text("def total(precios):\n    return sum(precios) + 0 + 0\n", encoding="utf-8")
    os.utime(root / "src" / "ventas.py", ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert (root / "src" / "ventas.py").stat().st_mtime_ns == stat.st_mtime_ns
    assert assisted.tree_signature(root) != fifth
    # un enlace a una carpeta no se sigue: lo que hay detrás no cuenta
    outside = tmp_path.parent / f"{tmp_path.name}-afuera"
    outside.mkdir()
    try:
        (root / "src" / "enlace").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    else:
        linked = assisted.tree_signature(root)
        (outside / "otro.py").write_text("x = 1\n", encoding="utf-8")
        assert assisted.tree_signature(root) == linked
    # una carpeta que no se puede leer se salta, y si no se puede leer nada, la firma sale igual: nunca lanza
    whole, real = assisted.tree_signature(root), os.scandir

    def closed(path):
        if Path(path).name == "cobros":
            raise PermissionError(13, "sin permiso")
        return real(path)

    monkeypatch.setattr(os, "scandir", closed)
    blind = assisted.tree_signature(root)
    assert len(blind) == 64 and blind != whole

    def nothing(path):
        raise OSError("no se puede leer")

    monkeypatch.setattr(os, "scandir", nothing)
    assert len(assisted.tree_signature(root)) == 64
    monkeypatch.setattr(os, "scandir", real)
    assert assisted.tree_signature(root) == whole


APPLIED_UNCHANGED = ("la entrega dice que aplicó cambios, pero ningún archivo del proyecto cambió desde que empezó la "
                     "etapa: aplica el cambio o corrige la entrega para que diga que quedó preparado")


def fix_stage_running(root):
    """Ruta de arreglar con cambios, con el bug ya registrado y la etapa que corrige en curso. Devuelve el `bug.md`."""
    allow_edits(root, True)
    accepted(root, NEUTRAL, necesitas="arreglar", resultado="cambios", limites="nada")
    start(root)
    rel = bug_file(root)
    close(root, deliver(root, "encore-debugger", [rel]))
    assert start(root)["agent"] == "encore-debugger-fix"
    return rel


def test_applied_needs_a_real_change_in_the_project(tmp_path):
    root = sub(tmp_path, "aplicado")
    rel = fix_stage_running(root)
    first, second = assisted.load(root)["stages"]
    assert "tree" not in first["before"]                             # la etapa que no cambia código no guarda firma
    assert second["before"]["tree"] == assisted.tree_signature(root) and len(second["before"]["tree"]) == 64
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    handoff = deliver(root, "encore-debugger-fix", [rel])
    with rejected(1, "cierre rechazado:") as info:                   # dice que aplicó y no cambió ningún archivo
        close(root, handoff)
    assert info.value.data["reasons"] == [APPLIED_UNCHANGED]
    assert stage_of(root, 2)["status"] == "en-curso" and stage_of(root, 2)["result"] is None
    # con el cambio hecho de verdad, el mismo cierre pasa
    (root / "src" / "cobros" / "pagos.py").write_text("def cobrar(monto):\n    return round(float(monto), 2)\n",
                                                      encoding="utf-8")
    res = close(root, handoff)
    assert (res["closed"], res["result"], stage_of(root, 2)["result"]) == (True, "aplicado", "aplicado")
    # una entrega que dice «preparado» no se compara con la firma: no tocar el proyecto es lo esperado
    root = sub(tmp_path, "preparado")
    rel = fix_stage_running(root)
    bug_file(root, "status: active")
    put_file(root, "_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff", "--- a/src/cobros/pagos.py\n")
    res = close(root, deliver(root, "encore-debugger-fix", [rel]))
    assert (res["closed"], res["result"]) == (True, "preparado")
    # una etapa que empezó antes de este cambio no trae firma: no se comprueba
    root = sub(tmp_path, "sin-firma")
    rel = fix_stage_running(root)
    route = assisted.load(root)
    del route["stages"][1]["before"]["tree"]
    write_json(route_file(root), route)
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    res = close(root, deliver(root, "encore-debugger-fix", [rel]))
    assert (res["closed"], res["result"]) == (True, "aplicado")
    # si el proyecto no permite tocar el código, esa sigue siendo la única razón
    root = sub(tmp_path, "sin-permiso")
    rel = fix_stage_running(root)
    allow_edits(root, False)
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    with rejected(1, "cierre rechazado:") as info:
        close(root, deliver(root, "encore-debugger-fix", [rel]))
    assert len(info.value.data["reasons"]) == 1 and "no permite tocar el código" in info.value.data["reasons"][0]


def test_a_real_change_in_the_new_version_folder_counts_as_applied(tmp_path):
    """El código de un proyecto puede vivir en la carpeta de la versión nueva: un cambio ahí es un cambio de verdad."""
    root = sub(tmp_path, "version-nueva", code=False)
    put_file(root, "_encore_next/app/ventas.py", "def total(precios):\n    return sum(precios)\n")
    code = put_file(root, "_encore_next/app/pagos.py", "def cobrar(monto):\n    return round(monto, 1)\n")
    rel = fix_stage_running(root)
    before = stage_of(root, 2)["before"]["tree"]
    assert before == assisted.tree_signature(root)
    # las otras carpetas donde escribe EncoreLab siguen fuera de la firma, con el nombre que traigan
    for other in ("_encore_forward/app.py", "_encore_sdd/nota.md", "_encore_docs/guia.md", "_encore_next/_encore_x/a.py"):
        put_file(root, other)
    assert assisted.tree_signature(root) == before
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    handoff = deliver(root, "encore-debugger-fix", [rel])
    with rejected(1, "cierre rechazado:") as info:                   # dice que aplicó y no cambió nada: sigue rechazando
        close(root, handoff)
    assert info.value.data["reasons"] == [APPLIED_UNCHANGED]
    code.write_text("def cobrar(monto):\n    return round(float(monto), 2)\n", encoding="utf-8")
    assert assisted.tree_signature(root) != before
    res = close(root, handoff)                                       # el cambio se hizo donde vive el código: pasa
    assert (res["closed"], res["result"], stage_of(root, 2)["result"]) == (True, "aplicado", "aplicado")
    # con otro nombre en el estado vale igual, y la carpeta de `forward_folder` sigue sin contar
    other = sub(tmp_path, "otro-nombre", code=False)
    sm = StateMachine(other)
    sm.state.update(next_folder="apps/nueva", forward_folder="apps/adelante")
    sm.save()
    first = assisted.tree_signature(other)
    put_file(other, "apps/adelante/app.py")
    assert assisted.tree_signature(other) == first
    put_file(other, "apps/nueva/app.py")
    assert assisted.tree_signature(other) != first
    same = sub(tmp_path, "misma-carpeta", code=False)                # mal configurado: la de salida manda
    sm = StateMachine(same)
    sm.state.update(next_folder="_encore_sdd")
    sm.save()
    first = assisted.tree_signature(same)
    put_file(same, "_encore_sdd/app.py")
    assert assisted.tree_signature(same) == first


@pytest.mark.parametrize("status", ["entrevista", "propuesta"])
def test_draft_is_archived_as_left_when_the_cycle_really_starts(tmp_path, capsys, monkeypatch, status):
    root = tmp_path
    open_route(root, status)
    archive = root / ENCORE_DIR / "assisted"
    # init -> preflight: el ciclo todavía no empieza de verdad, y el borrador sigue mandando
    assert run_cli(root, "state", "advance", "--force") == 0
    state = StateMachine(root).state
    assert state["phase"] == "preflight" and not cp.cycle_started(state)
    assert assisted.load(root)["status"] == status and not archive.exists()
    assert cp.route_governs(root, state) is not None
    # preflight -> la fase siguiente: el ciclo se abrió, y el kernel archiva el borrador como dejado
    seen, real = [], assisted.retire_draft

    def spy(folder):                                # cuando se archiva, el estado nuevo ya está en disco
        seen.append(cp.cycle_started(json.loads((Path(folder) / ENCORE_DIR / "state.json").read_bytes())))
        return real(folder)

    with monkeypatch.context() as patch:
        patch.setattr(assisted, "retire_draft", spy)
        assert run_cli(root, "state", "advance", "--force") == 0
    state = StateMachine(root).state
    assert seen == [True] and cp.cycle_started(state) and state["completed"] == ["preflight"]
    assert not route_file(root).exists() and [p.name for p in archive.iterdir()] == ["01.json"]
    kept = json.loads((archive / "01.json").read_text(encoding="utf-8"))
    last = kept["events"][-1]
    assert kept["status"] == "abandonada" and kept["finished_at"] == last["at"]
    assert (last["type"], last["by"], last["via"], last["reason"], last["from"]) == (
        "left", "kernel", None, "se abrió el ciclo del proyecto", status)
    assert [e["type"] for e in kept["events"]].count("left") == 1
    assert cp.route_state(root) is None and assisted.resume_info(root, state) is None
    capsys.readouterr()
    text = resume(capsys, root)
    assert "ya no aplica" not in text and "a medio armar" not in text
    with rejected(1, "el ciclo de este proyecto ya empezó") as info:
        assisted.guard(root, AGENTS_ROOT, "next")
    assert "a medio armar" not in info.value.message
    # una ruta aceptada no se archiva sola: el avance se rechaza, como siempre
    other = sub(tmp_path, "aceptada")
    write_route(other, "aceptada", stages=[("encore-sereno", "pendiente")])
    assert run_cli(other, "state", "advance", "--force") == 1
    assert assisted.load(other)["status"] == "aceptada"
    for kept in ("aceptada", "en-curso", "terminada", "abandonada"):             # y la biblioteca tampoco: solo un borrador
        write_route(other, kept, stages=[("encore-sereno", "en-curso" if kept == "en-curso" else "pendiente")])
        before = route_file(other).read_bytes()
        assert assisted.retire_draft(other) is None
        assert route_file(other).read_bytes() == before and not (other / ENCORE_DIR / "assisted").exists()


def test_advance_goes_through_even_if_the_draft_cannot_be_archived(tmp_path, capsys, monkeypatch):
    root = tmp_path
    open_route(root, "propuesta")
    assert run_cli(root, "state", "advance", "--force") == 0
    calls = []

    def broken(folder):
        calls.append(Path(folder))
        raise OSError("disco lleno")

    with monkeypatch.context() as patch:            # solo este parche: el de la carpeta de usuario sigue puesto
        patch.setattr(assisted, "retire_draft", broken)
        assert run_cli(root, "state", "advance", "--force") == 0     # el avance no falla
    state = StateMachine(root).state
    assert calls == [root] and cp.cycle_started(state) and state["completed"] == ["preflight"]
    assert assisted.load(root)["status"] == "propuesta" and not (root / ENCORE_DIR / "assisted").exists()
    capsys.readouterr()
    assert ("Quedó una ruta a la medida a medio armar que ya no aplica. Para quitarla: `encorelab medida leave "
            "--by human`.") in resume(capsys, root).splitlines()
    # y sin borrador, el avance no toca nada de la ruta
    clean = sub(tmp_path, "sin-ruta")
    assert run_cli(clean, "state", "advance", "--force") == 0 and run_cli(clean, "state", "advance", "--force") == 0
    assert not route_file(clean).exists() and not (clean / ENCORE_DIR / "assisted").exists()


def test_every_route_the_kernel_writes_passes_its_own_shape_check(tmp_path, monkeypatch):
    seen, real = set(), assisted.save

    def checked(root, route):
        real(root, route)
        on_disk = json.loads(route_file(root).read_text(encoding="utf-8"))
        assert assisted.shape_problems(on_disk) == [], (on_disk["status"], assisted.shape_problems(on_disk))
        seen.add((on_disk["status"], on_disk["outcome"]))

    monkeypatch.setattr(assisted, "save", checked)
    # una ruta de dos etapas hasta la confirmación final, con una etapa detenida entre medio
    root = sub(tmp_path, "entender")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    close(root, write_json(root / "_encore_sdd" / "handoffs" / "000-encore-scout.json", {
        "agent": "encore-scout", "phase": "assisted", "status": "blocked", "summary": "No pude seguir.",
        "artifacts": [], "open_questions": ["¿Cuál carpeta está en uso?"], "next": {"agent": "human"}}))
    start(root)
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    assisted.do_mode(root, AGENTS_ROOT, "seguidas", by="human", via="asistente")
    start(root)
    close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "en-parte", by="human", via="asistente")
    # segunda vuelta, etapa por definir que se fija al cerrar el inventario y cambios aplicados
    root = sub(tmp_path, "ordenar")
    allow_edits(root, True)
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "prefiero solo el informe")
    answer_pending(root, otro_resultado="informe")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "no, con cambios")
    answer_pending(root, otro_resultado="cambios")
    assisted.do_propose(root, AGENTS_ROOT, ["encore-refactor", "encore-simplify"])
    answer_pending(root)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    close(root, opportunities(root, ("OPP-001",), ("simplify",)))
    start(root)
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    put_file(root, f"{folder}/transformation.md", "---\nstate: applied\ngreen_after: true\n---\n")
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios or [])\n")
    close(root, deliver(root, "encore-simplify", [f"{folder}/transformation.md"]))
    # la etapa por definir del motor, y la ruta dejada a medio camino
    root = sub(tmp_path, "por-definir")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    start(root)
    close(root, opportunities(root, ("OPP-001",), ("restructure",)))
    start(root)
    assisted.do_leave(root, AGENTS_ROOT, "cambié de idea", by="human", via="asistente")
    # los dos desenlaces sin etapas
    root = sub(tmp_path, "recomienda")
    interview(root, "necesito ayuda con esto", necesitas="agregar")
    root = sub(tmp_path, "sin-ruta")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "otra-cosa")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "ninguna")
    assert {status for status, _ in seen} == {"entrevista", "propuesta", "aceptada", "en-curso", "terminada",
                                              "abandonada"}
    assert {outcome for _, outcome in seen} >= {None, "ruta", "ruta-con-aviso", "recomendacion", "sin-ruta"}
    # y lo que la forma exige se dice con el nombre del campo
    route = assisted.load(tmp_path / "entender")
    assert assisted.shape_problems(route) == []
    assert assisted.shape_problems(dict(route, events=None)) == ["events"]
    assert assisted.shape_problems(dict(route, stages=[dict(route["stages"][0], before=None), route["stages"][1]])) == [
        "stages[0].before"]
    old = dict(route["stages"][0], before={"forward": False, "files": {}})          # sin la firma del árbol: vale
    assert assisted.shape_problems(dict(route, stages=[old, route["stages"][1]])) == []
    assert assisted.shape_problems("x") and assisted.shape_problems({}) and assisted.shape_problems(None)


def test_a_python_error_is_not_dressed_up_as_a_damaged_route(tmp_path, monkeypatch):
    """La forma se valida al leer el archivo. Ya no hay redes que hagan pasar por «dañado» cualquier error."""
    root = tmp_path
    open_route(root, "aceptada")
    assert not hasattr(assisted, "MISSHAPEN")

    def boom(*args, **kw):
        raise KeyError("un error del programa")

    for name, call in (("next_step", lambda: medida(root, "next")),
                       ("render_status", lambda: assisted.status_view(root, AGENTS_ROOT)),
                       ("_resume_open", lambda: assisted.resume_info(root, StateMachine(root).state)),
                       ("_by_state", lambda: assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente"))):
        with monkeypatch.context() as patch:        # solo este parche: el de la carpeta de usuario sigue puesto
            patch.setattr(assisted, name, boom)
            with pytest.raises(KeyError):
                call()
    assert assisted.load(root)["status"] == "aceptada" and not (root / ENCORE_DIR / "assisted").exists()


@pytest.mark.parametrize("stages", [["encore-scout", "ya-no-existe"], ["ya-no-existe"], ["", "encore-extract-soul"]],
                         ids=["la segunda", "la única", "la primera"])
def test_proposal_naming_a_stage_the_catalog_does_not_know_is_shown_without_it(tmp_path, capsys, stages):
    """Un nombre que el catálogo de hoy no trae no es un archivo dañado: la forma lo deja pasar y nada se cae."""
    root = tmp_path
    route = open_route(root, "propuesta")
    for summary in (route["versions"][-1]["summary"], ""):
        route["versions"][-1].update(stages=stages, summary=summary)
        assert assisted.shape_problems(route) == []
        write_json(route_file(root), route)
        res = assisted.next_step(root, AGENTS_ROOT)
        known = [(n, name) for n, name in enumerate(stages, 1) if name in assisted.FICHA_TEXT]
        assert res["step"] == "propuesta"
        assert [(row["n"], row["agent"]) for row in res["rows"]] == known     # cada fila conserva su número de etapa
        shown = pasted(res["text"])[0]
        assert shown.startswith("Te propongo esta ruta:\n")
        assert [line.split(" | ")[0] for line in shown.splitlines() if re.match(r"\| \d", line)] == [
            f"| {n}" for n, _ in known]
        assert "ya-no-existe" not in shown and shown.endswith("¿La aceptas, quieres que la cambie, o la dejamos?")
        capsys.readouterr()
        assert medida(root, "next") == 0 and medida(root, "status") == 0 and medida(root, "next", "--json") == 0
        capsys.readouterr()
    with rejected(1, "la propuesta ya no calza con el catálogo de hoy"):      # y aceptarla dice por qué no se puede
        assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert assisted.load(root)["status"] == "propuesta"


# ---- D1: los textos que lee la persona
def pasted(text):
    """Los bloques PEGA ESTO de un paso: lo que el agente le muestra tal cual a la persona."""
    return re.findall(r"PEGA ESTO:\n<<<\n(.*?)\n>>>", text or "", flags=re.S)


def fulfil(root, stage, verb="restructure"):
    """Deja lo que el cierre de esa etapa comprueba, según su ficha. Devuelve el handoff."""
    agent = stage["agent"]
    if agent == "encore-refactor":
        return opportunities(root, ("OPP-001",), (verb,))
    if agent in assisted.CHOICE_FROM:
        folder = "_encore_refactor/ventas/transformations/OPP-001"
        put_file(root, f"{folder}/transformation.md", "---\nstate: proposed\n---\n\n# Cambio\n")
        put_file(root, f"{folder}/CHG-001.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
        return deliver(root, agent, [f"{folder}/transformation.md"])
    if agent == "encore-debugger":
        return deliver(root, agent, [bug_file(root)])
    if agent == "encore-debugger-fix":
        rel = bug_file(root, "status: active")
        put_file(root, "_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff", "--- a/src/cobros/pagos.py\n")
        return deliver(root, agent, [rel])
    files, claims = [], False
    for what, data in assisted.FICHAS[agent]["closes_with"]:
        data = data.replace("{out}", "_encore_sdd")
        if what == "changed":
            read_inventory(root)
            files.append(data)
        elif what in ("file", "glob"):
            files.append(data.replace("*", "uno"))
            put_file(root, files[-1], f"# Entrega de {agent}\n")
        elif what == "claims":
            claims = True
        elif what == "queue-empty":
            assert run_cli(root, "state", "checkpoint", data, "modules_pending=", "modules_done=src/cobros") == 0
    return deliver(root, agent, files, claims=claims)


def walk(root, objetivo, texts, verb="restructure", leave_at=None, again=None, **respuestas):
    """Recorre una ruta por el kernel, de la primera pregunta al final, y junta en ``texts`` lo que la persona lee.

    ``again``: respuestas de una segunda vuelta (rechaza la primera propuesta). ``leave_at``: la deja al empezar esa
    etapa. Devuelve la ruta como quedó en disco.
    """
    given = {key.replace("_", "-"): value for key, value in respuestas.items()}

    def look():                                                      # el estado, `resume` y la copia para leer
        texts.append(assisted.status_view(root, AGENTS_ROOT)["text"])
        texts.extend((assisted.resume_info(root, StateMachine(root).state) or {}).get("lines", []))
        readable = assisted.output_dir(root) / "ruta-a-la-medida.md"
        if readable.exists():
            texts.append(readable.read_text(encoding="utf-8"))

    def ask(step, answers):                                          # responde lo que se va preguntando
        for _ in range(40):
            texts.extend(pasted(step["text"]))
            q = step.get("question")
            if step["step"] != "pregunta" or q is None or q.get("form") == "otra-cosa":
                return step
            qid = q["id"]
            value = answers[qid] if qid in answers else q["options"][-1 if q["num"] is None else 0]["value"] \
                if q["options"] else TEXTS[qid]
            signed = {"by": "human", "via": "asistente"} if qid in ("modo", "exito-final") else {}
            step = assisted.do_answer(root, AGENTS_ROOT, qid, value, **signed)["next"]
        raise AssertionError("la entrevista no termina")

    texts.extend(pasted(assisted.next_step(root, AGENTS_ROOT)["text"]))
    step = ask(assisted.do_answer(root, AGENTS_ROOT, "objetivo", objetivo)["next"], given)
    look()
    if step["step"] != "entendido":                                  # terminó en una de las seis, o sin ruta
        return assisted.load(root)
    texts.extend(pasted(assisted.do_propose(root, AGENTS_ROOT)["next"]["text"]))
    look()
    if again is not None:
        step = ask(redo(root, "prefiero otra cosa")["next"], {k.replace("_", "-"): v for k, v in again.items()})
        look()
        texts.extend(pasted(assisted.do_propose(root, AGENTS_ROOT)["next"]["text"]))
    texts.append(assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")["text"].splitlines()[0])
    look()
    for n in range(1, 4):
        route = assisted.load(root)
        if route["status"] == "terminada":
            break
        start(root)
        look()
        if leave_at == n:
            assisted.do_leave(root, AGENTS_ROOT, "cambié de idea", by="human", via="asistente")
            look()
            return assisted.load(root)
        res = close(root, fulfil(root, stage_of(root, n), verb))
        route = assisted.load(root)
        texts.append(assisted.render_stage_summary(root, route, route["stages"][n - 1]))
        texts.extend(pasted(res["text"]))
        look()
    texts.append(assisted.render_final(root, route))
    texts.extend(pasted(assisted.next_step(root, AGENTS_ROOT)["text"]))
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    look()
    return assisted.load(root)


FAMILIES = [     # las diez familias de `encorelab rutas medida`: nombre, cómo es el proyecto, objetivo y respuestas
    ("seguridad", {}, "saber si mi sistema de ventas es seguro", {}),
    ("base-de-datos", {"db": True}, NEUTRAL, {"necesitas": "base-de-datos"}),
    ("entender", {}, "quiero entender qué hace mi sistema", {"limites": "nada", "modo": "seguidas"}),
    ("entender-una-parte", {}, NEUTRAL, {"necesitas": "entender", "alcance": "parte"}),
    ("ordenar", {}, NEUTRAL, {"necesitas": "ordenar", "resultado": "cambios", "limites": "no-tocar"}),
    ("rapido", {}, "el sistema está muy lento", {}),
    ("arreglar", {}, NEUTRAL, {"necesitas": "arreglar", "resultado": "cambios"}),
    ("probado", {}, NEUTRAL, {"necesitas": "probado", "alcance": "parte"}),
    ("ordenar-idea", {"code": False}, "tengo una idea y quiero aclararla", {"tienes": "idea"}),
    ("especificar", {"code": False}, "necesito ayuda con esto", {"tienes": "idea", "necesitas": "especificar"}),
]
LONE_VERB = re.compile(r"(?<![\w-])(" + "|".join(assisted.VERB_AGENT) + r")(?![\w-])")
RAW_EVENT = re.compile(r" · (created|answer|proposed|rejected|accepted|installed|renamed|facts|stage-[a-z]+|choice|"
                       r"shortened|mode|finished|confirmed|recommended|no-route|left)$", flags=re.M)


def plain(texts):
    """Lo que ningún texto para la persona puede traer (D1). Devuelve todo junto, para buscar lo que sí debe estar."""
    assert texts and all(isinstance(text, str) for text in texts)
    rules = set(assisted.MODE_RULE.values())                         # la regla del modo, que `resume` repite, es del agente
    for text in texts:
        assert "kernel" not in text.lower(), text
        assert not re.search(r"\b(specs|paridad)\b", text.lower()), text         # ni inglés ni palabras del oficio
        if text not in rules:                                        # a la persona se le habla de tú
            assert "de la persona" not in text and "que la persona" not in text, text
        assert "(s)" not in text, text
        assert "Las etapas se recorren" not in text and "se recorre con todas" not in text, text
        assert "la persona revisa" not in text, text
        assert LONE_VERB.search(text) is None, text
        assert RAW_EVENT.search(text) is None, text
        assert not re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", text), text         # ninguna fecha en formato de máquina
        assert "1 etapas" not in text and " 1 etapa" not in text, text
        for dash in LONG_DASHES:
            assert dash not in text
    return "\n".join(texts)


@pytest.mark.parametrize("name, kind, objetivo, respuestas", FAMILIES, ids=[f[0] for f in FAMILIES])
def test_person_texts_of_every_family_speak_plainly(tmp_path, name, kind, objetivo, respuestas):
    root = sub(tmp_path, name, **kind)
    texts = []
    route = walk(root, objetivo, texts, **respuestas)
    assert (route["status"], route["success"]["met"]) == ("terminada", "si"), name
    everything = plain(texts)
    # dónde quedó lo entregado: en su propia línea o, si comparte carpeta con los cambios preparados, en la de ellos
    assert re.search(r"^(Tu entrega quedó|Tus entregas quedaron|Las entregas quedaron) en \S.*\.$|"
                     r" En esa misma carpeta (quedó tu entrega|quedaron tus entregas): \S.*\.$", everything, flags=re.M)
    assert "## Bitácora" in everything
    assert "3. Cómo vas a saber que quedó bien: «" in everything
    if len(route["stages"]) >= 2:                                     # cómo se recorre, dicho de tú y sin repetir
        says = assisted.MODE_SAYS[route["mode"]]
        assert f" {says}\n" in everything and f"\n{says}\n¿La aceptas" in everything
        assert f"Cómo se recorre: {assisted.MODE_LABEL[route['mode']]}" in everything


def test_person_texts_of_the_other_ways_a_route_ends(tmp_path):
    texts = [assisted.render_about()]
    # las seis formas de la etapa por definir
    for verb, agent in assisted.VERB_AGENT.items():
        root = sub(tmp_path, f"ordenar-{verb}")
        route = walk(root, NEUTRAL, texts, verb=verb, necesitas="ordenar", resultado="cambios", limites="nada")
        assert [s["agent"] for s in route["stages"]] == ["encore-refactor", agent]
        note = route["stages"][0]["card"]["notes"][0]
        assert note == (f"La etapa 2 la hace {assisted.FICHA_TEXT[agent]['alias']}: la primera oportunidad del "
                        f"inventario es {assisted.VERB_WORDS[verb]} (OPP-001).")
    assert assisted.VERB_WORDS == {
        "restructure": "reordenar la estructura", "simplify": "simplificar", "modularize": "separar en módulos",
        "decouple": "separar partes que dependen demasiado entre sí", "standardize": "unificar el estilo",
        "optimize": "mejorar la velocidad"}
    # una segunda vuelta, una ruta dejada a medio camino, y los dos desenlaces sin propuesta
    root = sub(tmp_path, "segunda-vuelta")
    walk(root, "quiero entender qué hace mi sistema", texts, again={"tamano": "mas"}, limites="nada")
    root = sub(tmp_path, "dejada")
    route = walk(root, "quiero entender qué hace mi sistema", texts, leave_at=2, limites="nada")
    assert [s["status"] for s in route["stages"]] == ["hecha", "en-curso"] and route["status"] == "abandonada"
    readable = (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8")
    stages = readable[readable.index("## Etapas"):].splitlines()
    assert [line.split(" | ")[2] for line in stages if line.startswith(("| 1 |", "| 2 |"))] == ["hecha", "sin terminar"]
    assert "en curso" not in readable
    assert "· sin terminar" in assisted.status_view(root, AGENTS_ROOT)["text"]
    assert readable.splitlines()[-1].endswith(" · dejaste la ruta: «cambié de idea»")
    root = sub(tmp_path, "recomienda")
    assert walk(root, "necesito ayuda con esto", texts, necesitas="agregar")["outcome"] == "recomendacion"
    root = sub(tmp_path, "sin-ruta")
    texts += pasted(assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")["next"]["text"])
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    texts += pasted(assisted.do_answer(root, AGENTS_ROOT, "necesitas", "otra-cosa")["next"]["text"])
    texts += pasted(assisted.do_answer(root, AGENTS_ROOT, "necesitas", "ninguna")["text"])
    texts.append(assisted.status_view(root, AGENTS_ROOT)["text"])
    plain(texts)


def test_mode_is_said_in_plain_words_everywhere(tmp_path, capsys):
    assert assisted.MODE_LABEL == {"por-etapas": "por etapas", "seguidas": "todas las etapas seguidas"}
    assert assisted.MODE_SAYS == {
        "por-etapas": "Vamos etapa por etapa: al cerrar cada una te muestro el resumen y espero tu «continuar».",
        "seguidas": "Hago todas las etapas seguidas y tú revisas al final."}
    for mode in ("por-etapas", "seguidas"):
        root = sub(tmp_path, mode)
        label, says = assisted.MODE_LABEL[mode], assisted.MODE_SAYS[mode]
        route = interview(root, "quiero entender qué hace mi sistema", limites="nada", modo=mode)
        assert assisted.understood_text(route).splitlines()[3].endswith(f"». {says}")
        assisted.do_propose(root, AGENTS_ROOT)
        assert assisted.render_proposal(assisted.load(root)).splitlines()[-2:] == [
            says, "¿La aceptas, quieres que la cambie, o la dejamos?"]
        readable = (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8")
        assert f"- Cómo se recorre: {label}" in readable.splitlines()
        res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
        assert res["text"].splitlines()[0] == f"✓ ruta aceptada (versión 1): 2 etapas · cómo se recorre: {label}"
        assert f"Cómo se recorre: {label}" in assisted.status_view(root, AGENTS_ROOT)["text"].splitlines()
        assert assisted.do_mode(root, AGENTS_ROOT, None, None, "asistente")["text"] == (
            f"Ruta a la medida · cómo se recorre: {label}")
        other = "seguidas" if mode == "por-etapas" else "por-etapas"
        res = assisted.do_mode(root, AGENTS_ROOT, other, by="human", via="asistente")
        assert res["text"] == (f"✓ desde ahora la ruta se recorre así: {assisted.MODE_LABEL[other]}\n"
                               f"{assisted.MODE_RULE[other]}")
        capsys.readouterr()
        assert run_cli(root, "mode") == 0
        assert capsys.readouterr().out.splitlines()[0] == (
            f"Modo: manda la ruta a la medida. Cómo se recorre: {assisted.MODE_LABEL[other]}")
    # una sola etapa: no hay nada que elegir, y no se nombra
    root = sub(tmp_path, "una-etapa")
    route = interview(root, "saber si es seguro")
    assert "etapa" not in assisted.understood_text(route).splitlines()[3]
    assisted.do_propose(root, AGENTS_ROOT)
    shown = assisted.render_proposal(assisted.load(root))
    assert shown.splitlines()[:2] == ["Te propongo esta ruta:", assisted.load(root)["versions"][0]["summary"]]
    assert shown.splitlines()[1].startswith("Una etapa: ") and shown.count("etapa") == 1   # la cuenta, una sola vez
    assert not [says for says in assisted.MODE_SAYS.values() if says in shown]
    res = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert res["text"].splitlines()[0] == "✓ ruta aceptada (versión 1): una etapa"
    assert assisted.do_check(root, AGENTS_ROOT)["text"] == "✓ la ruta calza con el catálogo de hoy: una etapa, un agente"
    assert assisted.do_check(root, AGENTS_ROOT, ["encore-scout", "encore-brainstorm"])["text"] == (
        "✓ la ruta calza con el catálogo de hoy: 2 etapas, 7 agentes")


def test_final_summary_says_where_the_deliveries_really_are(tmp_path):
    def final(name, objetivo, **respuestas):
        root = sub(tmp_path, name)
        route = walk(root, objetivo, [], **respuestas)
        lines = assisted.render_final(root, route).splitlines()
        assert lines[-1] == LAST_LINE                                # B6: la última línea ofrece otra ruta a la medida
        assert lines[-2] == DETAIL                                   # y la anterior dice dónde está el detalle
        return lines[0], lines[-3]

    assert final("una", "saber si es seguro") == ("Ruta a la medida terminada · una etapa",
                                                  f"Tu entrega quedó en {SEGURIDAD}.")
    # las dos etapas, el mismo archivo; su carpeta, que es larga, la nombra la línea de los cambios preparados, y la
    # entrega va en esa misma línea: la carpeta se dice una sola vez y no hay que ir a buscarla a otra línea
    assert final("falla", NEUTRAL, necesitas="arreglar", resultado="cambios") == (
        "Ruta a la medida terminada · 2 etapas",
        "Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta que alguien "
        "los aplique. Están en _encore_bugs/ventas/bugs/BUG-001/: fix/CHG-001.diff. Muéstraselos a quien mantiene tu "
        "sistema. En esa misma carpeta quedó tu entrega: bug.md.")
    text = assisted.render_final(tmp_path / "falla", assisted.load(tmp_path / "falla"))
    assert text.count("_encore_bugs/ventas/bugs/BUG-001/") == 1 and "Tu entrega quedó en" not in text
    assert "la carpeta de" not in text                               # ninguna línea manda a buscar una carpeta a otra
    assert final("probado", NEUTRAL, necesitas="probado", alcance="parte") == (
        "Ruta a la medida terminada · 2 etapas",
        f"Tus entregas quedaron en {INVENTARIO} y _encore_bugs/uno/inspections/uno/report.md.")
    # sin ninguna entrega anotada queda la carpeta de salida
    root = tmp_path / "una"
    route = assisted.load(root)
    route["stages"][0].update(card=None, delivers=[])
    assert assisted.render_final(root, route).splitlines()[-3:-1] == ["Las entregas quedaron en _encore_sdd/.", DETAIL]
    # y con más de tres archivos anotados, cada etapa nombra los suyos, con la carpeta que comparten dicha una vez (B3)
    route = assisted.load(tmp_path / "probado")
    route["stages"][1]["card"]["artifacts"] += ["_encore_bugs/uno/a.md", "_encore_bugs/uno/b.md"]
    lines = assisted.render_final(tmp_path / "probado", route).splitlines()
    assert lines[3] == f"     Entregó: {INVENTARIO}"
    assert lines[5] == "     Entregó, en _encore_bugs/uno/: inspections/uno/report.md, a.md y b.md"
    assert lines[-2] == DETAIL and not lines[-3].startswith(("Tus entregas", "Las entregas"))   # no se repiten abajo
    assert sum("_encore_bugs/" in line for line in lines) == 1


def test_first_question_tells_a_previous_route_from_the_project_setup(tmp_path):
    def first(root):
        return assisted.next_step(root, AGENTS_ROOT)["question"]["text"]

    again = "La vez anterior dijiste: «{}». ¿Es eso lo que quieres lograr ahora, o lo cambio?"
    setup = "Al preparar el proyecto dijiste: «{}». ¿Es eso lo que quieres lograr, o lo cambio?"
    # lo que se dijo al preparar el proyecto: el objetivo o la idea de `setup.json`
    for key in ("objective_hint", "idea"):
        root = sub(tmp_path, f"preparado-{key}")
        write_json(root / ENCORE_DIR / "setup.json", {key: "modernizar el sistema de ventas", "mode_chosen": False})
        assert first(root) == setup.format("modernizar el sistema de ventas")
    # lo que se dijo en una ruta anterior: la que está en el archivo, terminada o dejada
    root = sub(tmp_path, "con-ruta")
    accepted(root, "saber si mi sistema de ventas es seguro")
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert first(root) == again.format("saber si mi sistema de ventas es seguro")
    # una ruta nueva que se deja sin aceptar no cambia lo que se propone, y la anterior ya está archivada
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "otra cosa que no llegué a aceptar")
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert (root / ENCORE_DIR / "assisted" / "01.json").is_file()
    assert first(root) == again.format("saber si mi sistema de ventas es seguro")
    # si después se prepara el proyecto de nuevo con otro objetivo, eso ya no viene de una ruta
    write_json(root / ENCORE_DIR / "setup.json", {"objective_hint": "pasarlo a otra tecnología", "mode_chosen": True})
    assert first(root) == setup.format("pasarlo a otra tecnología")
    # sin nada dicho antes, la pregunta de siempre
    assert first(sub(tmp_path, "limpio")) == assisted.QUESTIONS["objetivo"]["text"]


def test_dates_are_shown_in_local_time_by_one_function(tmp_path, monkeypatch):
    stamp = "2026-01-15T03:30:00+00:00"
    local = time.strftime("%Y-%m-%d %H:%M", time.localtime(calendar.timegm((2026, 1, 15, 3, 30, 0))))
    assert assisted.when(stamp) == local and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", local)
    assert assisted.when(None) == "" and assisted.when("") == "" and assisted.when("no es una fecha") == ""
    if hasattr(time, "tzset"):                                       # con otra zona horaria, la hora es la de esa zona
        try:
            with monkeypatch.context() as zone:                      # solo este parche: los demás siguen puestos
                zone.setenv("TZ", "XXX4")                            # cuatro horas al oeste de UTC, sin horario de verano
                time.tzset()
                assert assisted.when(stamp) == "2026-01-14 23:30"
                assert assisted.when("2026-01-15T03:30:00-03:00") == "2026-01-15 02:30"
        finally:
            time.tzset()                                             # con la zona de antes ya repuesta
    root = tmp_path
    project(root)
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    close_scout(root)
    start(root)
    route = assisted.load(root)
    readable = (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8").splitlines()
    first, second = route["stages"]
    assert (f"| 1 | El Sapo | hecha | {assisted.when(first['started_at'])} | {assisted.when(first['finished_at'])} | "
            f"{INVENTARIO} |") in readable
    assert f"| 2 | {second['alias']} | en curso | {assisted.when(second['started_at'])} |  |  |" in readable
    log = readable[readable.index("## Bitácora") + 2:]
    assert len(log) == len(route["events"])
    for line, event in zip(log, route["events"]):
        assert line.startswith(f"- {assisted.when(event['at'])} · ") and RAW_EVENT.search(line) is None
    words = [line.split(" · ", 1)[1] for line in log]
    assert words[0] == "se abrió la ruta" and "aceptaste la propuesta 1" in words and words[-1] == "empezó la etapa 2"
    assert "se cerró la etapa 1" in words and "se armó la propuesta 1" in words
    assert set(assisted.EVENT_WORDS) == {
        "created", "answer", "proposed", "rejected", "accepted", "installed", "renamed", "facts", "stage-start",
        "stage-resume", "stage-stopped", "stage-done", "choice", "shortened", "mode", "finished", "confirmed",
        "recommended", "no-route", "left"}
    status = assisted.status_view(root, AGENTS_ROOT)["text"]
    assert f"· en curso desde {assisted.when(second['started_at'])[11:]}" in status
    # la ruta que archiva el kernel al abrirse el ciclo también lo dice en simple
    kept = dict(route, events=[{"at": stamp, "type": "left", "by": "kernel", "via": None,
                                "reason": assisted.LEFT_BY_CYCLE, "from": "propuesta"}])
    assert assisted.render_readable(kept).splitlines()[-1] == (
        f"- {local} · la ruta se archivó porque se abrió el ciclo del proyecto")


def test_speed_brief_without_a_cost_opportunity_reads_well(tmp_path):
    def brief(name, verb):
        root = sub(tmp_path, name)
        accepted(root, "el sistema está muy lento")
        start(root)
        close(root, opportunities(root, ("OPP-001",), (verb,)))
        res = start(root)
        assert res["agent"] == "encore-performance" and not [mark for mark in PLACEHOLDERS if mark in res["brief"]]
        return res["brief"]

    found = brief("con-costo", "optimize")
    assert "Trabaja la oportunidad OPP-001 del contexto «ventas»." in found
    alone = brief("sin-costo", "restructure")
    assert "oportunidad la de" not in alone and "Trabaja la oportunidad" not in alone
    assert ("El inventario del contexto «ventas» no trae ninguna oportunidad de costo: define tú una a partir del "
            "objetivo de la persona, tal como lo dijo, y trabaja esa.") in alone
    assert "`_encore_refactor/ventas/transformations/<oportunidad>/`" in alone


def test_counts_are_written_in_good_spanish():
    from encorelab.idioma import texto            # el plural es un texto entero con su número (1.8, R6)
    assert [assisted.count(n, texto("assisted.do_check.una_etapa"), texto("assisted.do_check.n_etapas", n=n))
            for n in (0, 1, 2, 11)] == ["0 etapas", "una etapa", "2 etapas", "11 etapas"]
    source = codigo_y_textos("assisted")          # los textos ya no van en el código: están en locales/es/mensajes
    assert not [word for word in ("etapa(s)", "agente(s)", "problema(s)", "el kernel prepara") if word in source]


# ---- D4: dos propuestas distintas se leen distintas
REDO_MOVES = [     # lo que la persona puede cambiar después de rechazar: (pregunta, valor), en el orden en que se responde
    [("alcance", "parte"), ("alcance-parte", "los cobros")],
    [("alcance", "parte"), ("alcance-parte", "la facturación")],
    [("alcance", "completo")],
    [("limites", "tecnologia")],
    [("limites", "no-tocar"), ("no-tocar-cuales", "los cobros")],
    [("limites", "no-tocar"), ("no-tocar-cuales", "los informes")],
    [("limites", "corta")],
    [("limites", "nada")],
    [("resultado", "informe")],
    [("resultado", "plan")],
    [("resultado", "cambios")],
    [("otro-resultado", "informe")],
    [("otro-resultado", "plan")],
    [("otro-resultado", "cambios")],
    [("tamano", "mas")],
    [("tamano", "menos")],
    [("modo", "seguidas")],
    [("modo", "por-etapas")],
    [("objetivo-mal", "no")],
    [("agregar", "base-de-datos")],
    [("agregar", "una-parte-a-fondo")],
    [("quitar", "encore-scout")],
    [("quitar", "encore-extract-soul")],
    [("objetivo", "tengo otra idea distinta y quiero aclararla"), ("tienes", "idea")],
    [("objetivo", "ahora quiero saber si mi sistema de ventas es seguro")],
]
REDO_BASES = [     # nombre, cómo es el proyecto, objetivo y respuestas de la primera vuelta
    ("seguridad", {"db": True}, "saber si mi sistema de ventas es seguro", {}),
    ("entender", {}, "quiero entender qué hace mi sistema", {"limites": "nada"}),
    ("entender-parte", {}, NEUTRAL, {"necesitas": "entender", "alcance": "parte"}),
    ("ordenar-informe", {}, NEUTRAL, {"necesitas": "ordenar", "resultado": "informe"}),
    ("ordenar-cambios", {}, NEUTRAL, {"necesitas": "ordenar", "resultado": "cambios", "limites": "tecnologia"}),
    ("rapido", {}, "el sistema está muy lento", {}),
    ("arreglar", {}, NEUTRAL, {"necesitas": "arreglar", "resultado": "informe"}),
    ("probado", {}, NEUTRAL, {"necesitas": "probado"}),
    ("idea", {"code": False}, "tengo una idea y quiero aclararla", {"tienes": "idea"}),
]


def propose_and_read(root, seen):
    """Pide la propuesta y anota cómo se lee. Si el kernel dice que saldría igual a una rechazada, no arma nada."""
    step = assisted.next_step(root, AGENTS_ROOT)
    before = len(assisted.load(root)["versions"])
    if step["step"] != "entendido":
        if step["step"] == "sin-cambio":
            with rejected(1):
                assisted.do_propose(root, AGENTS_ROOT)
            assert len(assisted.load(root)["versions"]) == before
        return False
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    seen.append((route["versions"][-1]["n"], assisted.render_proposal(route), route["versions"][-1]["inputs"]))
    return True


def redo_with(root, moves):
    """Rechaza la propuesta y aplica esos cambios. Lo que el kernel no deja responder ahí, se salta."""
    redo(root, "prefiero otra cosa")
    for qid, value in moves:
        signed = {"by": "human", "via": "asistente"} if qid == "modo" else {}
        try:
            assisted.do_answer(root, AGENTS_ROOT, qid, value, **signed)
        except assisted.Rejected:
            pass
    answer_pending(root)


def assert_all_read_differently(seen, where):
    """El invariante: en una ruta, dos versiones nunca se leen igual, y la huella que distingue es la que se lee."""
    for (n1, text1, inputs1), (n2, text2, inputs2) in itertools.combinations(seen, 2):
        assert text1 != text2, (where, n1, n2, inputs1, inputs2)
        assert assisted.reads_as(inputs1) != assisted.reads_as(inputs2), (where, n1, n2)


@pytest.mark.parametrize("name, kind, objetivo, respuestas", REDO_BASES, ids=[b[0] for b in REDO_BASES])
def test_two_proposals_of_a_route_never_read_the_same(tmp_path, name, kind, objetivo, respuestas):
    built = 0
    for i, moves in enumerate(REDO_MOVES):
        root = sub(tmp_path, f"m{i}", **kind)
        seen = []
        interview(root, objetivo, **respuestas)
        assert propose_and_read(root, seen)
        redo_with(root, moves)
        if propose_and_read(root, seen):                             # una tercera vuelta: deshacer el cambio no sirve
            built += 1
            for back in ([("alcance", "completo")], [("limites", "nada")], [("otro-resultado", "informe")],
                         [("objetivo", objetivo + ", por favor")]):
                redo_with(root, back)
                if not propose_and_read(root, seen):
                    break
        assert_all_read_differently(seen, (name, moves))
    assert built >= (1 if name == "idea" else 2), name               # el barrido sí arma segundas propuestas


def test_proposal_says_its_scope_and_limits_and_result_kind_alone_is_not_news(tmp_path):
    # el alcance y los límites vigentes se leen en la propuesta
    root = sub(tmp_path, "todo")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="tecnologia")
    assisted.do_propose(root, AGENTS_ROOT)
    shown = assisted.render_proposal(assisted.load(root)).splitlines()
    assert shown[0] == "Te propongo esta ruta:" and shown[1].startswith("Dos etapas. ")
    assert shown[2:5] == [f"Objetivo: «{NEUTRAL}».", "Alcance: todo el sistema.", "La tecnología no se cambia."]
    assert shown[5].startswith("Aviso: ")
    root = sub(tmp_path, "parte")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", alcance="parte", limites="no-tocar,tecnologia")
    assisted.do_propose(root, AGENTS_ROOT)
    shown = assisted.render_proposal(assisted.load(root)).splitlines()
    assert shown[2:5] == [f"Objetivo: «{NEUTRAL}».", "Alcance: solo «los cobros».",
                          "No se toca: los cobros. La tecnología no se cambia."]
    root = sub(tmp_path, "corta")
    interview(root, "quiero entender qué hace mi sistema", limites="corta")
    assisted.do_propose(root, AGENTS_ROOT)
    shown = assisted.render_proposal(assisted.load(root)).splitlines()
    assert shown[2:5] == ["Objetivo: «quiero entender qué hace mi sistema».", "Alcance: todo el sistema.",
                          "Va la versión corta."]
    root = sub(tmp_path, "idea", code=False)                         # sin sistema no hay alcance que decir
    interview(root, "tengo una idea y quiero aclararla", tienes="idea")
    assisted.do_propose(root, AGENTS_ROOT)
    assert not [line for line in assisted.render_proposal(assisted.load(root)).splitlines()
                if line.startswith("Alcance:")]
    # ordenar: informe y plan son la misma etapa, así que «otro resultado» no ofrece lo que llevaría a lo mismo
    root = sub(tmp_path, "ordenar")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor"]
    first = assisted.render_proposal(assisted.load(root))
    step = redo(root, "prefiero un plan")["next"]
    asked = {}
    for _ in range(6):
        q = step.get("question")
        if step["step"] != "pregunta" or q is None:
            break
        asked[q["id"]] = [o["value"] for o in q["options"]]
        step = assisted.do_answer(root, AGENTS_ROOT, q["id"], q["options"][-1]["value"])["next"]
    assert asked["otro-resultado"] == ["cambios", "no"]              # «plan» no cambia nada de lo que se lee
    assert step["step"] == "sin-cambio" and "otro-resultado = cambios" in step["text"]
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "plan")       # aunque se responda a mano, sale igual
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    with rejected(1, "esta propuesta es igual a la versión 1, que la persona rechazó"):
        assisted.do_propose(root, AGENTS_ROOT)
    assert len(assisted.load(root)["versions"]) == 1
    # con «cambios» sí cambia lo que se hace: es otra propuesta, y se lee distinta
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios")
    answer_pending(root)
    res = assisted.do_propose(root, AGENTS_ROOT)
    assert (res["version"], res["stages"]) == (2, ["encore-refactor", "por-definir"])
    assert assisted.render_proposal(assisted.load(root)) != first
    # la pregunta 4 no cambia: sigue ofreciendo informe, plan y cambios
    fresh = sub(tmp_path, "pregunta-4")
    assisted.do_answer(fresh, AGENTS_ROOT, "objetivo", NEUTRAL)
    assisted.do_answer(fresh, AGENTS_ROOT, "tienes-aqui", "si")
    q = assisted.do_answer(fresh, AGENTS_ROOT, "necesitas", "ordenar")["next"]["question"]
    assert q["id"] == "resultado" and [o["value"] for o in q["options"]][:3] == ["informe", "plan", "cambios"]
    assert assisted.NEEDS["ordenar"]["kinds"] == ("informe", "plan", "cambios")
    # los alias de las fichas no se repiten: dos secuencias distintas no pueden leerse igual
    aliases = [text["alias"] for name, text in assisted.FICHA_TEXT.items()]
    assert len(set(aliases)) == len(aliases)


# ------------------------------------------------------------------ segunda revisión: lo que lee la persona
def test_tested_need_names_the_tests_in_the_proposal_and_in_the_brief(tmp_path):
    root = sub(tmp_path, "probado")
    interview(root, NEUTRAL, necesitas="probado")
    res = assisted.do_propose(root, AGENTS_ROOT)
    why, delivers = assisted.NEED_TEXT[("probado", "encore-scout")]["why"], \
        assisted.NEED_TEXT[("probado", "encore-scout")]["delivers"]
    assert (why, delivers) == ("mira qué partes del sistema tienen pruebas y cuáles no",
                               "el inventario con su lectura: qué partes están probadas y cuáles no")
    route = assisted.load(root)
    shown = assisted.render_proposal(route)
    assert res["stages"] == ["encore-scout"]
    assert route["versions"][0]["summary"] == f"Una etapa: El Sapo {why}. Al final recibes {delivers}."
    assert f"\n| 1 | El Sapo | {why} | " in shown and shown.count(f" | {delivers} |") == 1
    row = res["next"]["rows"][0]
    assert (row["agent"], row["why"], row["delivers"]) == ("encore-scout", why, delivers)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert stage_of(root)["prep"] == ["facts", "quality"]
    line = "- " + assisted.NEED_BRIEF["probado"]
    assert "No escribas pruebas." in line and "`.encorelab/quality.json`" in line
    assert start(root)["brief"].splitlines().count(line) == 1
    readable = (root / "_encore_sdd" / "ruta-a-la-medida.md").read_text(encoding="utf-8")
    assert f"| 1 | El Sapo | {why} | " in readable
    plain([shown, readable, route["versions"][0]["summary"]])
    # con «solo una parte» son dos etapas, y las dos llevan la línea en su encargo
    root = sub(tmp_path, "parte")
    interview(root, NEUTRAL, necesitas="probado", alcance="parte")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-scout", "encore-depth-inspection"]
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert all(line in assisted.stage_brief(route, stage).splitlines() for stage in route["stages"])
    # otra necesidad con el mismo agente conserva el texto general y su encargo no habla de pruebas
    root = sub(tmp_path, "entender")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    res = assisted.do_propose(root, AGENTS_ROOT)
    general = assisted.FICHA_TEXT["encore-scout"]
    assert (res["next"]["rows"][0]["why"], res["next"]["rows"][0]["delivers"]) == (general["why"], general["delivers"])
    assert general["why"] != why and assisted.ficha_text("encore-scout") == general
    assisted.do_answer(root, AGENTS_ROOT, "modo", "por-etapas", by="human", via="asistente")
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert "No escribas pruebas" not in start(root)["brief"]


def test_each_version_keeps_the_terms_it_was_proposed_with(tmp_path):
    root = sub(tmp_path, "seguridad")
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "solo los cobros")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "alcance-parte", "los cobros", deduced=True)
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    first, second = route["versions"]
    assert first["stages"] == second["stages"] and first["summary"] == second["summary"]
    assert first["terms"] == ["Objetivo: «saber si es seguro».", "Alcance: todo el sistema."]
    assert second["terms"] == ["Objetivo: «saber si es seguro».", "Alcance: solo «los cobros»."]
    readable = assisted.render_readable(route, "demo")
    one, two = readable.split("### Versión 1 · rechazada · motivo: «solo los cobros»\n")[1].split("### Versión 2 · propuesta\n")
    two = two.split("## Bitácora")[0]
    assert "\nAlcance: todo el sistema.\n\n| Etapa |" in one and "los cobros" not in one
    assert "\nAlcance: solo «los cobros».\n\n| Etapa |" in two and "todo el sistema" not in two
    assert one != two and plain([readable])
    # la forma: `terms` es opcional (una ruta guardada antes no lo trae) y, si viene, es una lista de textos
    assert assisted.shape_problems(route) == []
    del route["versions"][0]["terms"]
    assert assisted.shape_problems(route) == []
    old_copy = assisted.render_readable(route, "demo")
    assert "Alcance: todo el sistema." not in old_copy and "Alcance: solo «los cobros»." in old_copy
    for bad in ("Alcance: todo el sistema.", [1], None):
        route["versions"][0]["terms"] = bad
        assert assisted.shape_problems(route) == ["versions[0].terms"], bad


def test_copy_question_comes_before_any_deduction(tmp_path):
    """Con el sistema en otra parte, primero se pregunta si se trabaja con la idea: la necesidad sale de esa respuesta."""
    root = sub(tmp_path, "tienda")
    step = assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero construir una tienda en línea")["next"]
    assert step["question"]["id"] == "tienes-aqui"
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "no")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")["next"]
    assert (step["step"], step["question"]["id"]) == ("pregunta", "copiar")
    assert assisted.answer_of(assisted.load(root), "necesitas") is None          # todavía no se deduce nada
    assisted.do_answer(root, AGENTS_ROOT, "copiar", "ordenar-idea")
    need = assisted.answer_of(assisted.load(root), "necesitas")
    assert (need["value"], need["source"], need["from"], need["by"]) == ("ordenar-idea", "deducida", "regla", "kernel")
    route = answer_pending(root)
    assert stages_now(root) == ["encore-brainstorm"]
    understood = assisted.understood_text(route)
    assert "2. Tienes un sistema cuyos archivos no están aquí y necesitas ordenar la idea. Recibes un plan." in understood
    assert "deduje" not in understood                                # lo eligió la persona al responder «copiar»
    # lo que el kernel deduce de las palabras de la persona sí se le dice
    other = sub(tmp_path, "seguro")
    assert "No te pregunté esto, lo deduje de lo que dijiste: necesitas revisar si es seguro." in assisted.understood_text(
        interview(other, "saber si mi sistema es seguro")).splitlines()


def test_status_speaks_to_the_person_at_every_point_of_the_route(tmp_path):
    def status(root):
        text = assisted.status_view(root, AGENTS_ROOT)["text"]
        assert not re.search(r"\b(objetivo-mal|tienes-aqui|exito-final|alcance-parte)\b", text), text    # ningún id interno
        plain([text])
        return text.splitlines()

    # quinta corrección: las líneas finales dicen primero lo que la persona escribe en su asistente
    # sexta: cuando falta una respuesta suya, la línea dice cuál en vez de «escribe continuar» (A9)
    leave = "Para dejarla: pídeselo a tu asistente (en la terminal: encorelab medida leave --by human)"
    step = "(el paso que toca: encorelab medida next)"

    def missing(what):
        return f"Falta {what}: {'respóndela en' if 'pregunta' in what else 'díselo a'} tu asistente {step} · {leave}"

    answer = missing("tu respuesta a la pregunta")
    cycle = ["El ciclo de este proyecto ya empezó: la ruta a la medida vuelve a estar disponible cuando concluya.",
             "Para seguir con el ciclo: pídeselo a tu asistente (el paso que toca: encorelab resume)"]
    root = sub(tmp_path, "borrador")
    assert status(root) == [
        "Ruta a la medida: este proyecto no lleva ninguna.",
        "Para armar una, escribe /encorelab medida (en Codex, $encorelab medida) en tu asistente (Claude Code, Codex o "
        "Gemini). En la terminal, encorelab medida next muestra el paso que toca."]
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    head = ["Ruta a la medida · a medio armar · ruta 1", f"Objetivo: «{NEUTRAL}»"]
    assert status(root) == [*head, "Pregunta que falta: 2 de 10", answer]
    answer_pending(root, necesitas="entender", limites="nada")
    assert status(root) == [*head, missing("que digas si lo que entendí está bien")]      # lo que falta, una sola vez
    assisted.do_propose(root, AGENTS_ROOT)
    assert status(root) == ["Ruta a la medida · propuesta, falta tu respuesta · ruta 1", head[1],
                            "Propuesta 1: El Sapo → El que saca la esencia", "Propuestas: 1, rechazadas: 0",
                            missing("que aceptes la propuesta o pidas otra")]
    redo(root)
    k = assisted.pending_question(assisted.load(root))["k"]
    again = [*head, f"Segunda vuelta: vas en la pregunta 1 de {k}", "Propuestas: 1, rechazadas: 1"]
    assert status(root) == [*again, answer]
    # con el ciclo ya empezado `medida next` se rechaza: al borrador solo le queda dejarse, y se dice cómo seguir
    sm = StateMachine(root)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    assert status(root) == [*again, leave, *cycle]
    assert status(sub(tmp_path, "en-ciclo", phase="preflight", completed=("init",))) == [
        "Ruta a la medida: este proyecto no lleva ninguna.", *cycle]             # y no se ofrece armar una
    # terminada: mientras falta decir si quedó bien se sigue con `next`; después, `next` arma otra
    for name, answers, value, waiting, done in (
            ("con-criterio", {}, "si", "Criterio: «saber qué riesgos graves hay y cómo se arreglan» · falta tu respuesta",
             "Criterio: «saber qué riesgos graves hay y cómo se arreglan» · se cumplió"),
            ("al-final", {"exito": "al-final"}, "en-parte",
             "Cómo saber si quedó bien se dejó para el final · falta tu respuesta",
             "Cómo saber si quedó bien se dejó para el final · te sirvió en parte")):
        root = sub(tmp_path, name)
        accepted(root, "saber si es seguro", **answers)
        start(root)
        close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
        head = ["Ruta a la medida · terminada · ruta 1", "Objetivo: «saber si es seguro»",
                "  ✓ 1. El Sereno · hecha"]
        assert status(root) == [*head, waiting, "Propuestas: 1, rechazadas: 0",
                                f"Falta que digas si quedó bien: díselo a tu asistente {step}"]
        assisted.do_answer(root, AGENTS_ROOT, "exito-final", value, by="human", via="asistente")
        assert status(root) == [*head, done, "Propuestas: 1, rechazadas: 0",
                                "Para armar otra: escribe /encorelab medida (en Codex, $encorelab medida) en tu "
                                "asistente (el paso que toca: encorelab medida next)"]
    assert assisted.STATUS_WORDS["propuesta"] == "propuesta, falta tu respuesta"


def test_long_texts_are_cut_between_words(tmp_path):
    cut = assisted._cut
    assert cut("uno dos tres", 20) == "uno dos tres" and cut("  uno \n dos  ", 20) == "uno dos" and cut(None, 5) == ""
    text = "aaaa bbbb cccc dddd"
    assert cut(text, 19) == text
    assert cut(text, 12) == "aaaa bbbb…"            # «cccc» no cabe entera: se saca
    assert cut(text, 10) == "aaaa bbbb…"            # el corte cae justo entre dos palabras: no se pierde ninguna
    assert cut(text, 9) == "aaaa…"
    assert cut("uno, dos tres", 6) == "uno…"        # sin la coma suelta antes de los puntos
    assert cut("x" * 30, 10) == "x" * 9 + "…"       # una sola palabra larga: se corta donde quepa
    for top in range(2, 25):
        assert len(cut(text, top)) <= top
    # el resumen final: lo que hizo cada etapa en una línea, sin palabras partidas
    root = sub(tmp_path, "largo")
    long = ("Revisé el sistema completo y encontré tres riesgos graves en el ingreso de clientes, dos riesgos medios en "
            "los cobros con tarjeta y varias contraseñas escritas en el código, que conviene sacar antes de publicar "
            "la próxima versión.")
    assert len(long) > 160
    route = write_route(root, "terminada", stages=[
        {"agent": "encore-sereno", "alias": "El Sereno", "status": "hecha", "summary": long},
        {"agent": "encore-dba", "alias": "El DBA", "status": "hecha", "summary": "Revisé la base."}], outcome="ruta")
    lines = assisted.render_final(root, route).splitlines()
    # B4: una oración sola no se corta a la mitad aunque sea larga; con varias, quedan las que caben enteras
    assert lines[2] == f"  1. El Sereno: {long}" and lines[3] == "  2. El DBA: Revisé la base."
    several = "Revisé el ingreso de clientes y encontré tres riesgos graves. " * 4
    route["stages"][0]["summary"] = several
    shown = assisted.render_final(root, route).splitlines()[2][len("  1. El Sereno: "):]
    assert shown == several.strip()[:len(shown)] and shown.endswith("graves.") and shown.count("graves.") == 2
    assert len(shown) <= 160 and "…" not in shown
    # las decisiones se cuentan en buen español: una, o varias
    for n, said_as in ((1, "Se tomó 1 decisión"), (2, "Se tomaron 2 decisiones")):
        assert run_cli(root, "decide", "add", "--question", f"¿Reviso también los respaldos {n}?", "--chosen", "sí",
                       "--why", "es parte del sistema", "--agent", "encore-sereno") == 0
        assert f"{said_as} sin preguntarte:" in assisted.render_final(root, route).splitlines()


def test_leaving_says_where_the_finished_work_really_is(tmp_path):
    root = sub(tmp_path, "ordenar")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    start(root)
    close(root, opportunities(root))
    res = assisted.do_leave(root, AGENTS_ROOT, "cambié de idea", by="human", via="asistente")
    assert res["text"].splitlines() == [
        LEFT,
        "  Lo que ya se hizo sigue en _encore_refactor/ventas/inventory.md y "
        "_encore_refactor/ventas/opportunities/OPP-001-algo.md (etapas hechas: 1. El que hace el inventario de calidad)"]
    assert res["done"] == [1] and "_encore_sdd/" not in res["text"]
    # sin ninguna etapa hecha no hay nada que ubicar
    other = sub(tmp_path, "nada-hecho")
    accepted(other, "saber si es seguro")
    assert assisted.do_leave(other, AGENTS_ROOT, None, by="human", via="asistente")["text"] == LEFT
    assert LEFT == assisted._LEFT.format(ciclo=assisted.SLASH_CYCLE)


# ------------------------------------------------------------------ segunda revisión: lo que el kernel le dicta al agente
CLOSED_YOU = ("PARA TI: la ruta quedó cerrada. Muéstrale este bloque y termina el turno: no agregues comandos, rutas de "
              "archivo ni pasos tuyos.")
CLOSED_CYCLE = (" El ciclo completo de este proyecto ya empezó: otra ruta a la medida se arma cuando el ciclo concluya. "
                "Si después ella quiere seguir con el ciclo: encorelab resume")
AGAIN = f"Si quieres otra ruta a tu medida, escribe {assisted.SLASH_BOTH}."
MISSING = (f"La ruta quedó cerrada. Si quieres, te armo otra ruta con lo que faltó: escribe {assisted.SLASH_BOTH} y "
           "cuéntame.")


@pytest.mark.parametrize("met, cycle, block", [
    ("si", False, ["Anotado: se cumplió. La ruta quedó cerrada.", AGAIN]),
    ("en-parte", False, ["Anotado: se cumplió en parte.", MISSING]),
    ("no", False, ["Anotado: no se cumplió.", MISSING]),
    # con el ciclo ya empezado no se puede armar otra ruta: el bloque no la ofrece, y el agente sabe por qué
    ("si", True, ["Anotado: se cumplió. La ruta quedó cerrada."]),
    ("no", True, ["Anotado: no se cumplió.", "La ruta quedó cerrada."])])
def test_final_answer_closes_the_route_and_dictates_no_question(tmp_path, capsys, monkeypatch, met, cycle, block):
    monkeypatch.setenv("CLAUDECODE", "1")
    text_root, json_root = sub(tmp_path, "texto"), sub(tmp_path, "json")
    for root in (text_root, json_root):
        ready_to_sign(root, "answer-exito-final")
        if cycle:                                                    # el ciclo empezó antes de que dijera si quedó bien
            sm = StateMachine(root)
            sm.state.update(phase="preflight", completed=["init"])
            sm.save()
    label = dict(assisted.QUESTIONS["exito-final"]["options"])[met]
    out, err = said(capsys, text_root, "answer", "exito-final", met, "--by", "human")
    assert out.splitlines() == [f"✓ anotado: {label}", "", "RUTA A LA MEDIDA · ruta cerrada",
                                CLOSED_YOU + (CLOSED_CYCLE if cycle else ""), "PEGA ESTO:", "<<<", *block, ">>>"]
    assert err == "" and labels_of(out) == ["PARA TI", "PEGA ESTO"]
    res = told(capsys, json_root, "answer", "exito-final", met, "--by", "human")
    assert (res["step"], res["next"], res["status"], res["value"]) == ("terminada", None, "terminada", met)
    assert res["text"] + "\n" == out and "¿" not in out              # ni una pregunta más
    assert not COMMAND.search(pasted(out)[0]) and "encorelab medida next" not in out     # el bloque no trae comandos
    for root in (text_root, json_root):
        assert assisted.load(root)["success"]["met"] == met and cp.route_state(root)["confirm"] is False
    if cycle:                                                        # y `medida next` ya no se ofrece: se rechazaría
        assert medida(text_root, "next") == 1
    else:
        assert told(capsys, text_root, "next")["question"]["id"] == "objetivo"


def test_missing_files_step_offers_the_route_again_once_they_are_there(tmp_path, capsys):
    said_before = "mejorar el sistema de la bodega"
    root = sub(tmp_path, "sin-archivos", code=False)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", said_before)
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")
    res = assisted.do_answer(root, AGENTS_ROOT, "copiar", "esperar")
    assert (res["step"], assisted.load(root)["no_route"]["why"]) == ("sin-ruta", "faltan-archivos")
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-ruta"           # nada cambió: se repite el desenlace
    put_file(root, "notas.txt", "pendiente: copiar el sistema\n")                # un archivo que no es de programa
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-ruta"
    put_file(root, "src/bodega.py", "def stock():\n    return 0\n")
    before = route_file(root).read_bytes()
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["question"]["id"], step["status"]) == ("pregunta", "objetivo", "terminada")
    assert step["question"]["text"] == (f"La vez anterior dijiste: «{said_before}». ¿Es eso lo que quieres lograr "
                                        "ahora, o lo cambio?")
    assert "PARA TI: lo que faltaba la vez anterior ya está en esta carpeta: ahora la ruta se puede armar." in \
        step["text"].splitlines()
    assert "necesito los archivos de tu sistema" not in step["text"] and plain(pasted(step["text"]))
    assert route_file(root).read_bytes() == before                   # `next` no escribe: la ruta nueva la abre la respuesta
    assert json.loads(said(capsys, root, "next", "--json")[0])["question"]["text"] == step["question"]["text"]
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", said_before)
    route = assisted.load(root)
    assert (route["n"], route["status"], route["detected"]["code_files"]) == (2, "entrevista", 1)
    # con el ciclo ya empezado no se ofrece: `medida next` se rechaza y el estado sigue diciendo cómo terminó
    late = sub(tmp_path, "tarde", code=False)
    assisted.do_answer(late, AGENTS_ROOT, "objetivo", said_before)
    assisted.do_answer(late, AGENTS_ROOT, "tienes", "sistema-fuera")
    assisted.do_answer(late, AGENTS_ROOT, "copiar", "esperar")
    put_file(late, "src/bodega.py", "def stock():\n    return 0\n")
    sm = StateMachine(late)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    assert assisted.next_step(late, AGENTS_ROOT)["step"] == "sin-ruta"
    # los otros finales sin ruta no dependen de la carpeta: se repiten siempre
    nothing = sub(tmp_path, "nada-calza")
    route = write_route(nothing, "terminada", outcome="sin-ruta",
                        no_route={"why": "sin-ficha", "text": assisted.NO_ROUTE_TEXT["sin-ficha"]})
    put_file(nothing, "src/otro.py")
    assert assisted._now_possible(nothing, route) is False
    assert assisted.next_step(nothing, AGENTS_ROOT)["step"] == "sin-ruta"


def test_missing_database_step_names_the_real_folder_and_offers_the_route_again(tmp_path):
    root = sub(tmp_path, "sin-base")
    sm = StateMachine(root)
    sm.state["output_folder"] = "salida"
    sm.save()
    said_before = "revisar la base de datos de las ventas"
    answers = [{"id": qid, "value": value, "source": "persona", "from": None, "by": "persona", "signed": None,
                "at": ago()} for qid, value in (("objetivo", said_before), ("tienes", "sistema-aqui"),
                                                ("necesitas", "base-de-datos"))]
    write_route(root, "entrevista", interview={"answers": answers, "skipped": [], "followups": [], "base": None})
    res = assisted.do_answer(root, AGENTS_ROOT, "explicacion", "simple", deduced=True)   # cualquier respuesta la cierra
    route = assisted.load(root)
    assert (res["step"], route["status"], route["no_route"]["why"]) == ("sin-ruta", "terminada", "sin-base")
    assert route["no_route"]["text"] == ("Para esto todavía no tengo una ruta: no encontré una base de datos en esta "
                                         "carpeta. Si tienes su esquema, déjalo en salida/inputs/db/ y escribe "
                                         "/encorelab medida (en Codex, $encorelab medida).")
    assert "{" not in res["text"] and "salida/inputs/db/" in pasted(res["text"])[0]
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-ruta"
    put_file(root, "salida/inputs/db/esquema.sql", "CREATE TABLE ventas (id INTEGER PRIMARY KEY, total REAL);\n")
    assert assisted.detect(root)["database"] is True
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["question"]["id"]) == ("pregunta", "objetivo")
    assert f"La vez anterior dijiste: «{said_before}»." in step["question"]["text"]


def test_fixing_stage_works_the_bug_the_previous_stage_registered(tmp_path):
    root = sub(tmp_path, "arreglar")
    rel = fix_stage_running(root)
    head = f"Trabaja este bug, que registró la etapa anterior: `{rel}`. No tomes otro. La corrección va en "
    assert stage_of(root, 2)["brief"].startswith(head)
    assert f"- {head}`fix/CHG-NNN.diff`, dentro de la carpeta del bug." in assisted.next_step(root, AGENTS_ROOT)["text"]
    # corregir otro bug no cierra la etapa, aunque el cambio en el código sea real
    other = bug_file(root, "status: resolved\nresolution_kind: fixed", name="BUG-002")
    put_file(root, "src/cobros/pagos.py", "def cobrar(monto):\n    return round(monto, 1)\n")
    handoff = deliver(root, "encore-debugger-fix", [other])
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert info.value.data["reasons"] == [
        f"esta etapa corrige el bug que registró la etapa anterior: falta {rel} en artifacts",
        "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (fix/CHG-NNN.diff)"]
    assert stage_of(root, 2)["status"] == "en-curso"
    # nombrar los dos tampoco basta: el resultado se lee solo del bug de la etapa anterior, que sigue abierto
    both = deliver(root, "encore-debugger-fix", [rel, other])
    with rejected(1, "cierre rechazado:") as info:
        close(root, both)
    assert info.value.data["reasons"] == ["la etapa no aplicó cambios y tampoco dejó un cambio propuesto "
                                          "(fix/CHG-NNN.diff)"]
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    res = close(root, both)
    assert (res["closed"], res["result"], stage_of(root, 2)["status"]) == (True, "aplicado", "hecha")
    # el encargo dice qué trabajar según lo que dejó la etapa anterior
    report = "_encore_bugs/ventas/inspections/2026-01/report.md"
    for name, prior, artifacts, expected in (
            ("inspeccion", "encore-depth-inspection", [report],
             f"Trabaja lo que encontró la inspección de la etapa anterior: `{report}`. La corrección va en "),
            ("sin-tarjeta", "encore-debugger", [], "Trabaja el bug que registró la etapa anterior. La corrección va en ")):
        other = sub(tmp_path, name)
        write_route(other, "en-curso", stages=[
            {"agent": prior, "status": "hecha", "card": {"artifacts": artifacts}},
            {"agent": "encore-debugger-fix", "status": "pendiente", "kind": "cambios",
             "brief": assisted.FICHAS["encore-debugger-fix"]["brief"]}])
        assert start(other)["agent"] == "encore-debugger-fix"
        stage = stage_of(other, 2)
        assert stage["brief"].startswith(expected) and not [mark for mark in PLACEHOLDERS if mark in stage["brief"]]
        assert assisted._bug_to_fix(assisted.load(other), stage) is None         # sin `bug.md` anterior no se exige uno
    assert set(assisted.BUG_WORK) == {"bug.md", "report.md", None} and "{bug}" in PLACEHOLDERS


def test_a_need_that_ends_the_interview_is_never_confirmed_by_the_agent(tmp_path, capsys):
    assert assisted.M_CONFIRMA == ("esa necesidad lleva a una de las seis rutas y cierra la entrevista: confírmala con "
                                   "la persona y guárdala sin --deduced")
    cases = (("kernel", "quiero dejar documentado mi sistema", None, "documentar"),      # la dedujo el kernel
             ("agente", NEUTRAL, "agregar", "agregar"),                                  # la dedujo el agente
             ("renovar", "quiero modernizar mi sistema", None, "renovar"))
    for name, objetivo, by_agent, need in cases:
        root = sub(tmp_path, name)
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", objetivo)
        step = assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]
        if by_agent:                                                 # todavía no hay nada que confirmar: se guarda
            step = assisted.do_answer(root, AGENTS_ROOT, "necesitas", by_agent, deduced=True)["next"]
        assert step["question"]["form"] == "confirmar", name
        before = route_file(root).read_bytes()
        for closing in dict.fromkeys((need, "documentar", "renovar")):               # confirmar no es del agente
            with rejected(2) as info:
                assisted.do_answer(root, AGENTS_ROOT, "necesitas", closing, deduced=True)
            assert info.value.message == assisted.M_CONFIRMA, (name, closing)
        out, err = said(capsys, root, "answer", "necesitas", need, "--deduced", code=2)
        assert (out, err) == ("", f"✗ {assisted.M_CONFIRMA}\n") and route_file(root).read_bytes() == before
        res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", need)               # dicho por la persona, vale
        assert assisted.answer_of(assisted.load(root), "necesitas")["source"] == "persona"
        assert res["final"] == (None if need == "renovar" else "recomendacion")      # «renovar» trae dos preguntas más
    # en esa misma forma, una necesidad que arma etapas sí se guarda como deducida: no cierra nada
    root = sub(tmp_path, "cambia-de-idea")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero dejar documentado mi sistema")
    assert assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")["next"]["question"]["form"] == "confirmar"
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "seguridad", deduced=True)
    need = assisted.answer_of(assisted.load(root), "necesitas")
    assert (res["status"], need["value"], need["source"], need["by"]) == ("entrevista", "seguridad", "deducida", "agente")
    assert ("Si la persona ya lo dijo y este paso ofrece --deduced, no preguntes y guárdalo así. Si el paso no lo "
            "ofrece, la respuesta es de la persona: si ya la dijo con sus palabras, guárdala sin --deduced.") in \
        assisted.INTERVIEW_RULE
    assert "guárdalo con --deduced" not in assisted.INTERVIEW_RULE


def test_success_question_tells_the_agent_how_to_save_what_the_person_already_said(tmp_path):
    root = sub(tmp_path, "exito")
    asked = []
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
    step = assisted.next_step(root, AGENTS_ROOT)
    for _ in range(12):
        if step["question"]["id"] == "exito":
            break
        asked.append(step["question"]["id"])
        step = assisted.do_answer(root, AGENTS_ROOT, step["question"]["id"],
                                  step["question"]["options"][0]["value"])["next"]
    line = ('Si la persona ya dijo cómo va a saber que quedó bien, no preguntes: encorelab medida answer exito-texto '
            '"<lo que dijo>" --deduced')
    assert step["question"]["id"] == "exito" and step["text"].splitlines()[1].endswith(line)
    assert all(line not in assisted._question_step(assisted.load(root), assisted._question(assisted.load(root), qid))
               for qid in ("alcance", "explicacion"))
    # y ese comando vale tal cual: guarda el criterio sin pasar por la pregunta
    res = assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "que no falle al cobrar", deduced=True)
    route = assisted.load(root)
    assert assisted.chosen_criterion(route) == "que no falle al cobrar" and res["next"]["question"]["id"] != "exito"
    assert assisted.answer_of(route, "exito-texto")["source"] == "deducida"


def test_progress_of_the_route_agents_is_forgotten_when_the_route_ends(tmp_path, capsys):
    def progress(root):
        return json.loads((root / ENCORE_DIR / "resume.json").read_text(encoding="utf-8")).get("progress") or {}

    for name, ends in (("termina", "finish"), ("se-deja", "leave")):
        root = sub(tmp_path, name)
        accepted(root, NEUTRAL, necesitas="ordenar", resultado="informe" if ends == "finish" else "cambios",
                 limites="nada")
        assert run_cli(root, "state", "checkpoint", "encore-dba", "tables_done=ventas") == 0    # de otro trabajo
        start(root)
        handoff = opportunities(root)
        assert set(progress(root)) == {"encore-dba", "encore-refactor"}
        res = close(root, handoff)
        if ends == "finish":
            assert res["finished"] is True
        else:
            assert set(progress(root)) == {"encore-dba", "encore-refactor"}      # la ruta sigue: el avance también
            assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
        assert set(progress(root)) == {"encore-dba"}, name
        shown = resume(capsys, root)
        assert "Avance en curso: encore-refactor" not in shown and "Avance en curso: encore-dba" in shown
    # sin archivo de avance, o sin avance de esos agentes, no se escribe nada
    from encorelab import memory
    empty = sub(tmp_path, "sin-avance")
    memory.forget_progress(empty, ["encore-refactor"])
    assert not (empty / ENCORE_DIR / "resume.json").exists()


# ------------------------------------------------------------------ segunda revisión: lo que no cambia en las seis rutas
@pytest.mark.parametrize("mode", ["piloto", "etapa"])
@pytest.mark.parametrize("status", ["entrevista", "propuesta"])
def test_forgotten_draft_stops_ruling_when_the_cycle_runs_without_questions(tmp_path, capsys, status, mode):
    """Un borrador que quedó olvidado no deja preguntar ni frena el empuje de un ciclo que corre sin preguntas."""
    archive = tmp_path / "antes" / ENCORE_DIR / "assisted"
    root = sub(tmp_path, "antes")                                    # el modo cambia antes de abrir el ciclo
    open_route(root, status)
    assert run_cli(root, "mode", mode, "--by", "human") == 0
    assert assisted.load(root)["status"] == status and not archive.exists()      # el ciclo no corre: sigue en pie
    assert decide(ASK, root) is None                                 # y todavía se puede seguir la entrevista
    assert run_cli(root, "state", "advance", "--force") == 0         # init -> preflight: el ciclo ya corre
    state = StateMachine(root).state
    assert (state["phase"], state["completed"], cp.cycle_started(state)) == ("preflight", [], False)
    assert not route_file(root).exists() and [p.name for p in archive.iterdir()] == ["01.json"]
    kept = json.loads((archive / "01.json").read_text(encoding="utf-8"))
    last = kept["events"][-1]
    assert (kept["status"], last["type"], last["by"], last["reason"], last["from"]) == (
        "abandonada", "left", "kernel", assisted.LEFT_BY_CYCLE, status)
    assert cp.route_governs(root, state) is None and decide(ASK, root) is not None       # vuelve la regla del modo
    capsys.readouterr()
    shown = resume(capsys, root)
    assert "Ruta: a la medida" not in shown and "a medio armar" not in shown
    if mode == "piloto":
        assert decide(ASK, root) == cp.ASK_DENIED
        assert cp.stop_reason({}, root) == cp.STOP_REASON.format(phase="preflight")      # y el piloto vuelve a empujar
    # el otro orden: el ciclo ya está en preflight y la persona pasa a un modo sin preguntas
    late = sub(tmp_path, "despues")
    open_route(late, status)
    assert run_cli(late, "state", "advance", "--force") == 0
    assert assisted.load(late)["status"] == status                   # en paso a paso el borrador sigue mandando
    assert cp.route_governs(late, StateMachine(late).state) is not None
    assert run_cli(late, "mode", mode, "--by", "human") == 0
    assert not route_file(late).exists() and (late / ENCORE_DIR / "assisted" / "01.json").exists()
    assert cp.route_governs(late, StateMachine(late).state) is None and decide(ASK, late) is not None
    # una ruta aceptada no se archiva sola: ahí el modo del proyecto ni se puede cambiar
    kept_open = sub(tmp_path, "aceptada")
    open_route(kept_open, "aceptada")
    assert run_cli(kept_open, "mode", mode, "--by", "human") == 1
    assert assisted.load(kept_open)["status"] == "aceptada"


def test_advance_does_not_wait_for_a_lock_to_archive_the_draft(tmp_path, capsys):
    root = tmp_path
    open_route(root, "entrevista")
    assert run_cli(root, "state", "advance", "--force") == 0
    lock = root / assisted.LOCK_REL
    lock.write_text("999999 otro comando\n", encoding="utf-8")       # un candado reciente que nadie va a soltar
    began = time.monotonic()
    assert run_cli(root, "state", "advance", "--force") == 0
    assert time.monotonic() - began < assisted.LOCK_WAIT / 4         # sin la espera de los comandos de la ruta
    state = StateMachine(root).state
    assert cp.cycle_started(state) and state["completed"] == ["preflight"]       # el avance vale igual
    assert assisted.load(root)["status"] == "entrevista" and lock.exists()
    assert not (root / ENCORE_DIR / "assisted").exists()
    capsys.readouterr()
    assert ("Quedó una ruta a la medida a medio armar que ya no aplica. Para quitarla: `encorelab medida leave "
            "--by human`.") in resume(capsys, root).splitlines()
    with rejected(1, "otro comando de la ruta a la medida está escribiendo"):    # el que no espera es solo ese
        assisted.retire_draft(root)
    lock.unlink()
    assert assisted.retire_draft(root).name == "01.json"             # sin candado, el siguiente intento la archiva


def test_a_blocked_delivery_of_a_route_is_not_a_pilot_landing(tmp_path):
    root = sub(tmp_path, "piloto", mode="piloto", phase="preflight")
    push = cp.STOP_REASON.format(phase="preflight")
    assert cp.stop_reason({}, root) == push
    # la ruta se detuvo con un handoff `blocked` y después se dejó: ese archivo sigue en la carpeta de entregas
    left = write_handoff(root, "001-encore-sereno.json", agent="encore-sereno", status="blocked")
    write_route(root, "abandonada", stages=[("encore-sereno", "en-curso")])
    assert cp.landed(StateMachine(root).state, root) is False and cp.stop_reason({}, root) == push
    assert decide(ASK, root) == cp.ASK_DENIED
    for status in ("partial", "blocked"):                            # el del ciclo sí es un aterrizaje, como siempre
        left.unlink()
        left = write_handoff(root, "002-preflight.json", agent="encore-preflight", phase="preflight", status=status)
        assert cp.landed(StateMachine(root).state, root) is True and cp.stop_reason({}, root) is None


def test_without_the_catalogue_nothing_invites_to_the_seventh_route(tmp_path, capsys, monkeypatch):
    here = assisted.render_about().splitlines()
    gone = assisted.render_about(False).splitlines()
    assert here[-2:] == ["  Cómo empezar: escribe /encorelab medida (en Codex, $encorelab medida) en tu asistente.",
                         "  En la terminal: encorelab medida (estado) · encorelab medida next (paso que toca)"]
    assert gone[-2:] == ["  Aquí no está disponible: este paquete no trae el catálogo de agentes. Usa una de las seis "
                         "rutas:", "  encorelab rutas"]
    assert gone[:-2] == here[:-2] and "/encorelab medida" not in "\n".join(gone)
    plain(["\n".join(gone)])
    root = sub(tmp_path, "proyecto")
    write_json(root / ENCORE_DIR / "setup.json", {"objective_hint": "", "mode_chosen": False, "route": "forge"})
    empty = tmp_path / "sin-catalogo"
    empty.mkdir()

    def rutas(*args):
        capsys.readouterr()
        assert run_cli(root, "rutas", *args) == 0
        return capsys.readouterr().out

    with_it = rutas()
    assert with_it.endswith("\n\n  " + routes.MEDIDA_LINE + "\n") and rutas("medida") == "\n".join(here) + "\n"
    monkeypatch.setattr(cli, "AGENTS_ROOT", empty)                   # como en el paquete de claude.ai
    index = rutas()
    assert index == routes.render_index("forge", None, False) + "\n" and routes.MEDIDA_LINE not in index
    assert "▶ forge" in index and with_it == index + "\n  " + routes.MEDIDA_LINE + "\n"
    assert rutas("medida") == "\n".join(gone) + "\n"
    data = json.loads(rutas("--json"))["medida"]
    assert (data["available"], data["command"]) == (False, "encorelab medida")
    assert json.loads(rutas("medida", "--json"))["available"] is False
    # y el rechazo de `medida next` recomienda la ruta que el proyecto ya lleva, la misma que marca `rutas`
    out, err = said(capsys, root, "next", "--agents-root", str(empty), code=1)
    assert "te recomiendo «forge»: es la ruta que este proyecto ya lleva. Detalle: encorelab rutas forge" in err
    status = said(capsys, root, "status", "--agents-root", str(empty))[0]
    assert "/encorelab medida" not in status and "no está disponible aquí" in status


# ------------------------------------------------------------------ segunda revisión: entradas raras
def test_delivery_path_that_leaves_the_project_is_not_a_delivery(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, NEUTRAL, necesitas="arreglar", resultado="informe")
    start(root)
    (root / "_encore_bugs").mkdir()
    outside = "_encore_bugs/../../afuera/bugs/BUG-9/bug.md"          # calza con el patrón, pero está fuera del proyecto
    put_file(root, outside, "---\nid: BUG-9\nstatus: open\n---\n\n# Otro proyecto\n")
    assert (tmp_path / "afuera" / "bugs" / "BUG-9" / "bug.md").is_file()
    h = {"agent": "encore-debugger", "artifacts": [outside, "..", "../afuera/bugs/BUG-9/bug.md", "./src/../src/ventas.py",
                                                    "src\\cobros\\pagos.py", str(root / "src" / "ventas.py")]}
    # la barra invertida separa carpetas solo en Windows: fuera de ahí es parte del nombre, como para el resto del kernel
    typed = "src/cobros/pagos.py" if os.sep == "\\" else "src\\cobros\\pagos.py"
    # `./src/../src/ventas.py` y la ruta completa del mismo archivo son una sola entrega (quinta corrección)
    assert assisted._artifacts(root, h) == ["src/ventas.py", typed]
    handoff = deliver(root, "encore-debugger", [outside])
    with rejected(1, "cierre rechazado:") as info:
        close(root, handoff)
    assert "falta una entrega nueva que calce con _encore_bugs/*/bugs/*/bug.md" in info.value.data["reasons"]
    assert stage_of(root)["status"] == "en-curso"
    res = close(root, deliver(root, "encore-debugger", [bug_file(root)]))        # con el bug dentro del proyecto, cierra
    assert res["closed"] and stage_of(root)["card"]["artifacts"] == ["_encore_bugs/ventas/bugs/BUG-001/bug.md"]


@pytest.mark.parametrize("folder", ["./salida", "salida/", "salida"])
def test_output_folder_written_in_any_way_closes_the_stage(tmp_path, folder):
    root = sub(tmp_path, "proyecto")
    sm = StateMachine(root)
    sm.state["output_folder"] = folder
    sm.save()
    assert assisted._out_name(root) == "salida"
    route = accepted(root, "saber si es seguro")
    assert route["stages"][0]["delivers"] == ["salida/seguridad/legado.md"]
    brief = start(root)["brief"]
    assert "salida/seguridad/legado.md" in brief and "salida//" not in brief and "./salida" not in brief
    for written in ("salida/seguridad/legado.md", "./salida/seguridad/legado.md", "salida//seguridad/legado.md"):
        put_file(root, "salida/seguridad/legado.md", "# Seguridad\n")
        check = assisted.close_reasons(root, assisted.load(root), stage_of(root), {
            "agent": "encore-sereno", "phase": "assisted", "status": "completed", "artifacts": [written],
            "summary": "Revisé la seguridad del sistema completo.", "verification": {"result": "passed"},
            "next": {"agent": "encorelab"}})
        assert not [r for r in check if "legado.md" in r], (folder, written, check)
    res = close(root, deliver(root, "encore-sereno", ["salida/seguridad/legado.md"], claims=True))
    assert res["closed"] and ("Tu entrega quedó en salida/seguridad/legado.md.\nEl detalle de la ruta está en "
                              "salida/ruta-a-la-medida.md.\n") in assisted.render_final(root, assisted.load(root))


def test_text_that_cannot_be_written_never_breaks_the_route(tmp_path, capsys):
    broken = "quiero revisar la seguridad \udcff\udcfe ya"            # como llega un byte suelto por la línea de comandos
    assert assisted.writable(broken) == "quiero revisar la seguridad ?? ya" and assisted.writable(None) == ""
    assert assisted.writable(7) == "7" and assisted.writable("año") == "año"
    root = sub(tmp_path, "proyecto")
    out, err = said(capsys, root, "answer", "objetivo", broken)
    assert err == "" and assisted.value_of(assisted.load(root), "objetivo") == "quiero revisar la seguridad ?? ya"
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "no \udcff me sirve")
    assert assisted.load(root)["versions"][0]["reason"] == "no ? me sirve"
    # el motivo tiene tope, como los demás textos: uno más largo se rechaza y nada cambia
    assert assisted.REASON_MAX == assisted._TEXT_LENGTH["objetivo"][1] == 600
    answer_pending(root)
    before = route_file(root).read_bytes()
    long = "x" * (assisted.REASON_MAX + 1)
    with rejected(2, f"el motivo es muy largo ({assisted.REASON_MAX + 1} caracteres): resúmelo en 600 o menos"):
        assisted.do_leave(root, AGENTS_ROOT, long, by="human", via="asistente")
    out, err = said(capsys, root, "leave", "--reason", long, "--by", "human", code=2)
    assert (out, err) == ("", "✗ el motivo es muy largo (601 caracteres): resúmelo en 600 o menos\n")
    assert route_file(root).read_bytes() == before
    res = assisted.do_leave(root, AGENTS_ROOT, "x" * assisted.REASON_MAX, by="human", via="asistente")
    assert res["status"] == "abandonada" and len(events_of(root, "left")[0]["reason"]) == 600
    # `redo` usa el mismo tope
    other = sub(tmp_path, "otra")
    interview(other, "saber si es seguro")
    assisted.do_propose(other, AGENTS_ROOT)
    before = route_file(other).read_bytes()
    with rejected(2, "el motivo es muy largo (601 caracteres)"):
        redo(other, long)
    assert route_file(other).read_bytes() == before
    assert redo(other, "  dos\n líneas  ")["ok"] and assisted.load(other)["versions"][0]["reason"] == "dos líneas"


def test_leave_saves_the_route_before_touching_the_context_block(tmp_path, monkeypatch):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si es seguro")
    context = root / "_encore_sdd" / "inputs" / "contexto.md"
    assert assisted.CONTEXT_BEGIN in context.read_text(encoding="utf-8")
    before = (route_file(root).read_bytes(), context.read_bytes())

    def full_disk(folder, route):
        raise OSError("disco lleno")

    with monkeypatch.context() as patch:
        patch.setattr(assisted, "save", full_disk)
        with pytest.raises(OSError):
            assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert (route_file(root).read_bytes(), context.read_bytes()) == before       # nada quedó a medias
    assert cp.route_state(root)["status"] == "aceptada" and not (root / assisted.LOCK_REL).exists()
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert assisted.CONTEXT_BEGIN not in context.read_text(encoding="utf-8")
    assert assisted.load(root)["status"] == "abandonada"


def test_a_very_long_number_is_just_a_wrong_answer(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    before = route_file(root).read_bytes()
    for raw in ("7" * 4301, "7" * 4300, "1" * 4, "0", "00", "3", "-1"):      # ni se convierte: no es una opción
        with rejected(2, "no es una respuesta de «tienes-aqui». Vale: si, no"):
            assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", raw)
    out, err = said(capsys, root, "answer", "tienes-aqui", "7" * 4301, code=2)
    assert out == "" and err.startswith("✗ '7777") and "Traceback" not in err
    assert route_file(root).read_bytes() == before
    assert assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "2")["value"] == "no"       # el número de la opción vale
    assert assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "01")["value"] == "si"


# ------------------------------------------------------------------ segunda revisión: comprobaciones del cierre sin prueba
def test_applied_needs_green_tests_a_fixed_bug_and_deliveries_of_this_stage(tmp_path):
    root = sub(tmp_path, "proyecto")
    allow_edits(root, True)
    route = write_route(root, "en-curso", stages=[
        ("encore-refactor", "hecha"), {"agent": "encore-restructure", "status": "en-curso", "kind": "cambios"}])
    stage = route["stages"][1]
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    paper = f"{folder}/transformation.md"
    h = {"artifacts": [paper]}
    nothing = ("preparado", ["la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)"])
    for head in ("state: applied\ngreen_after: false", "state: applied", "state: proposed\ngreen_after: true"):
        put_file(root, paper, f"---\n{head}\n---\n\n# Cambio\n")     # «aplicado» pide las pruebas en verde
        assert assisted.code_result(root, stage, h) == nothing, head
    put_file(root, paper, "---\nstate: applied\ngreen_after: true\n---\n\n# Cambio\n")
    assert assisted.code_result(root, stage, h) == ("aplicado", [])
    old(root / paper)                                                # la misma entrega, pero de antes de la etapa
    assert assisted.code_result(root, stage, h) == nothing
    put_file(root, paper, "---\nstate: proposed\n---\n\n# Cambio\n")
    diff = put_file(root, f"{folder}/CHG-001.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    assert assisted.code_result(root, stage, h) == ("preparado", [])
    old(diff)                                                        # un cambio propuesto de antes de la etapa no cuenta
    assert assisted.code_result(root, stage, h) == nothing
    # encore-debugger-fix: «resolved» solo es corregido si el bug se resolvió corrigiendo
    fix = write_route(root, "en-curso", stages=[
        ("encore-debugger", "hecha"), {"agent": "encore-debugger-fix", "status": "en-curso", "kind": "cambios"}])["stages"][1]
    nothing = ("preparado", ["la etapa no aplicó cambios y tampoco dejó un cambio propuesto (fix/CHG-NNN.diff)"])
    for head in ("status: resolved\nresolution_kind: wontfix", "status: resolved", "status: active\nresolution_kind: fixed"):
        rel = bug_file(root, head)
        assert assisted.code_result(root, fix, {"artifacts": [rel]}) == nothing, head
    bug_file(root, "status: resolved\nresolution_kind: fixed")
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == ("aplicado", [])
    old(root / rel)
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == nothing
    bug_file(root, "status: active")
    diff = put_file(root, "_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff", "--- a/src/cobros/pagos.py\n")
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == ("preparado", [])
    old(diff)
    assert assisted.code_result(root, fix, {"artifacts": [rel]}) == nothing
    # y por el camino completo: código cambiado, permiso dado y un bug cerrado sin corregir no cierra la etapa
    whole = sub(tmp_path, "camino-completo")
    rel = fix_stage_running(whole)
    put_file(whole, "src/cobros/pagos.py", "def cobrar(monto):\n    return round(monto, 1)\n")
    bug_file(whole, "status: resolved\nresolution_kind: wontfix")
    with rejected(1, "cierre rechazado:") as info:
        close(whole, deliver(whole, "encore-debugger-fix", [rel]))
    assert info.value.data["reasons"] == nothing[1] and stage_of(whole, 2)["status"] == "en-curso"


def test_close_rejects_old_or_incomplete_deliveries(tmp_path):
    def refused(root, handoff, *reasons):
        with rejected(1, "cierre rechazado:") as info:
            close(root, handoff)
        assert info.value.data["reasons"] == list(reasons)
        assert assisted.load(root)["status"] == "en-curso"

    # una entrega que calza con el patrón, pero es de antes de la etapa
    root = sub(tmp_path, "entrega-vieja")
    accepted(root, NEUTRAL, necesitas="arreglar", resultado="informe")
    start(root)
    rel = bug_file(root)
    handoff = deliver(root, "encore-debugger", [rel])
    old(root / rel)
    refused(root, handoff, "falta una entrega nueva que calce con _encore_bugs/*/bugs/*/bug.md")
    # un DONE.md nuevo: esta etapa registra la falla, no la corrige. Uno de antes no molesta
    bug_file(root)
    done = put_file(root, "_encore_bugs/ventas/bugs/BUG-001/DONE.md", "# Corregido\n")
    refused(root, handoff, "hay un bug corregido en esta etapa (_encore_bugs/ventas/bugs/BUG-001/DONE.md): esta etapa "
                           "no corrige")
    old(done)
    assert close(root, handoff)["closed"] is True
    # la cola de El Viejo con unidades pendientes
    root = sub(tmp_path, "cola")
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    close_scout(root)
    assert start(root)["agent"] == "encore-archaeologist"
    handoff = fulfil(root, stage_of(root, 2))
    assert run_cli(root, "state", "checkpoint", "encore-archaeologist", "modules_pending=src/cobros, src/ventas") == 0
    refused(root, handoff, "quedan unidades en la cola de encore-archaeologist: src/cobros, src/ventas")
    assert run_cli(root, "state", "checkpoint", "encore-archaeologist", "modules_pending=") == 0
    assert close(root, handoff)["closed"] is True
    # el orden de las oportunidades: de esta etapa, y cada una con su archivo
    order = "falta el dato del orden: encorelab state checkpoint encore-refactor context=<contexto> order=<id,id>"
    root = sub(tmp_path, "orden")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="informe")
    start(root)
    handoff = opportunities(root, ("OPP-001", "OPP-002"), ("restructure",))      # la segunda no tiene archivo
    refused(root, handoff, "la oportunidad OPP-002 del orden no tiene archivo en _encore_refactor/ventas/opportunities/")
    put_file(root, "_encore_refactor/ventas/opportunities/OPP-002-otra.md", "---\nid: OPP-002\nverb: simplify\n---\n")
    sm = StateMachine(root)
    stamp = sm.state["checkpoints"]["encore-refactor"]["updated_at"]
    sm.state["checkpoints"]["encore-refactor"]["updated_at"] = ago(3600)         # un orden de antes de la etapa
    sm.save()
    refused(root, handoff, order)
    sm.state["checkpoints"]["encore-refactor"]["updated_at"] = stamp
    sm.save()
    assert close(root, handoff)["closed"] is True


def test_report_stage_ignores_what_was_there_before_it_started(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si es seguro")
    # lo que dejó un trabajo anterior: la carpeta de la versión nueva, un cambio y un bug corregido
    put_file(root, "_encore_forward/app.py")
    leftovers = [put_file(root, "_encore_refactor/ventas/transformations/OPP-009/transformation.md",
                          "---\nstate: applied\ngreen_after: true\n---\n"),
                 put_file(root, "_encore_bugs/ventas/bugs/BUG-007/DONE.md", "# Corregido\n"),
                 root / bug_file(root, "status: resolved\nresolution_kind: fixed", name="BUG-007")]
    for path in leftovers:
        old(path)
    start(root)
    stage = stage_of(root)
    assert stage["before"]["forward"] is True and assisted.extra_deliveries(root, stage) == []
    res = close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    assert (res["closed"], res["result"], stage_of(root)["status"]) == (True, None, "hecha")
    # la tolerancia al comparar fechas es de segundos: una entrega de un minuto antes del inicio no es de la etapa
    path, at = put_file(root, "una-entrega.md"), time.time()
    assert assisted.FRESH_SLACK == 2.0
    for seconds, is_fresh in ((60, False), (10, False), (1, True), (0, True), (-5, True)):
        os.utime(path, (at - seconds, at - seconds))
        assert assisted.fresh(path, at) is is_fresh, seconds
    assert assisted.fresh(root / "no-existe.md", at) is False


# ------------------------------------------------------------------ segunda revisión: bordes sin prueba
def test_a_change_the_person_can_read_is_a_new_proposal(tmp_path):
    """D4 en el otro sentido: si la persona rechaza y cambia algo que se lee, sale una propuesta nueva."""
    def second(root, *moves):
        first = assisted.render_proposal(assisted.load(root))
        redo(root, "prefiero otra cosa")
        for qid, value in moves:
            assisted.do_answer(root, AGENTS_ROOT, qid, value, deduced=True)
        answer_pending(root)
        assert assisted.next_step(root, AGENTS_ROOT)["step"] == "entendido", moves
        assert assisted.do_propose(root, AGENTS_ROOT)["version"] == 2
        route = assisted.load(root)
        assert assisted.render_proposal(route) != first
        one, two = (assisted.reads_as(v["inputs"]) for v in route["versions"])
        return one, two

    root = sub(tmp_path, "otra-parte")                               # solo cambia la parte
    interview(root, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(root, AGENTS_ROOT)
    one, two = second(root, ("alcance-parte", "la facturación"))
    assert (one["part"], two["part"]) == ("los cobros", assisted.normalize("la facturación"))
    assert {k: v for k, v in one.items() if k != "part"} == {k: v for k, v in two.items() if k != "part"}
    root = sub(tmp_path, "otro-intocable")                           # solo cambia lo que no se toca
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    assisted.do_propose(root, AGENTS_ROOT)
    one, two = second(root, ("no-tocar-cuales", "los informes"))
    assert (one["untouched"], two["untouched"]) == ("los cobros", "los informes")
    assert {k: v for k, v in one.items() if k != "untouched"} == {k: v for k, v in two.items() if k != "untouched"}
    root = sub(tmp_path, "otro-limite")                              # solo cambia un límite
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    one, two = second(root, ("limites", "tecnologia"))
    assert (one["limits"], two["limits"]) == ([], ["tecnologia"])
    # y sin cambiar nada, el kernel lo dice en vez de armar la misma
    root = sub(tmp_path, "igual")
    interview(root, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"


@pytest.mark.parametrize("ended", ["terminada", "abandonada"])
def test_person_opens_a_second_route_in_pilot(tmp_path, capsys, monkeypatch, ended):
    monkeypatch.setenv("CLAUDECODE", "1")
    root = sub(tmp_path, "piloto", mode="piloto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro", by="human", via="asistente")
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    if ended == "terminada":
        start(root)
        close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
        assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    else:
        assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    archive = root / ENCORE_DIR / "assisted"
    before = route_file(root).read_bytes()
    assert assisted.load(root)["status"] == ended and not archive.exists()
    out, err = said(capsys, root, "answer", "objetivo", "ahora quiero entender qué hace", code=2)      # sin firma, no
    assert "indica quién firma" in err and out == ""
    out, err = said(capsys, root, "answer", "objetivo", "ahora quiero entender qué hace", "--by", "encore-scout", code=2)
    assert err == "✗ abrir una ruta a la medida es solo de la persona (--by human)\n"
    assert route_file(root).read_bytes() == before and not archive.exists()
    said(capsys, root, "answer", "objetivo", "ahora quiero entender qué hace", "--by", "human")
    route = assisted.load(root)
    assert (route["status"], route["n"], [p.name for p in archive.iterdir()]) == ("entrevista", 2, ["01.json"])
    assert json.loads((archive / "01.json").read_text(encoding="utf-8"))["status"] == ended
    created = events_of(root, "created")[0]
    assert (created["by"], created["via"]) == ("human", "asistente")


def test_answers_at_the_edge_are_refused(tmp_path):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    for raw in ("0", "3", "00"):                                     # ni el cero ni un número más que las opciones
        with rejected(2, f"'{raw}' no es una respuesta de «tienes-aqui». Vale: si, no"):
            assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", raw)
    assert assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "1")["value"] == "si"
    low, high = assisted._TEXT_LENGTH["objetivo"]
    with rejected(2, f"Vale: un texto de {low} a {high} caracteres"):            # un carácter más que el máximo
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", "x" * (high + 1))
    with rejected(2, f"Vale: un texto de {low} a {high} caracteres"):
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", "x" * (low - 1))
    assert assisted.value_of(assisted.load(root), "objetivo") == NEUTRAL
    assert assisted.do_answer(root, AGENTS_ROOT, "objetivo", "x" * high)["value"] == "x" * high
    # «nada» no va junto con otra opción
    other = sub(tmp_path, "limites")
    assisted.do_answer(other, AGENTS_ROOT, "objetivo", NEUTRAL)
    answer_pending(other, necesitas="ordenar", resultado="cambios", limites="tecnologia")
    for raw in ("nada,tecnologia", "tecnologia nada", "4, 3"):
        with rejected(2, "no es una respuesta de «limites»"):
            assisted.do_answer(other, AGENTS_ROOT, "limites", raw)
    assert assisted.value_of(assisted.load(other), "limites") == ["tecnologia"]
    assert assisted.do_answer(other, AGENTS_ROOT, "limites", "nada")["value"] == ["nada"]         # sola, sí


def test_start_refuses_a_pending_stage_nobody_fixed(tmp_path):
    root = sub(tmp_path, "proyecto")
    write_route(root, "en-curso", stages=[
        ("encore-refactor", "hecha"),
        {"agent": None, "status": "pendiente", "kind": "cambios",
         "choice": {"from": list(assisted.CHOICE_FROM), "decided_at_close_of": 1, "decided": None}}])
    assert assisted.shape_problems(assisted.load(root)) == []        # la forma está bien: lo que falta es el cierre
    before = route_file(root).read_bytes()
    with rejected(1, "está dañado") as info:
        start(root)
    assert info.value.message == assisted.M_ROTA and route_file(root).read_bytes() == before
    assert not (root / assisted.LOCK_REL).exists()


def test_only_the_decisions_of_the_route_are_listed(tmp_path):
    from encorelab import decisions
    root = sub(tmp_path, "proyecto")

    def decided(question, seconds):
        """Anota una decisión de encore-sereno y la deja fechada hace ``seconds`` segundos. Devuelve su id."""
        assert run_cli(root, "decide", "add", "--question", question, "--chosen", "sí", "--why",
                       "es lo que pide el encargo", "--agent", "encore-sereno") == 0
        path = root / ENCORE_DIR / "decisions.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data["decisions"] if isinstance(data, dict) else data
        items[-1]["at"] = ago(seconds)
        write_json(path, data)
        assert decisions.problem(root) is None
        return items[-1]["id"]

    earlier = decided("¿Uso el modo rápido?", 7200)                  # de un trabajo anterior a la ruta
    accepted(root, "saber si es seguro")
    route = assisted.load(root)
    route["versions"][-1]["decided_at"] = ago(3600)                  # la ruta se aceptó hace una hora
    assisted.save(root, route)
    waiting = decided("¿Espero a que termine el respaldo?", 1800)    # aceptada la ruta, antes de empezar la etapa
    start(root)
    during = decided("¿Reviso también los respaldos?", 0)            # ya en la etapa
    res = close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    route = assisted.load(root)
    assert route["stages"][0]["card"]["decisions"] == [during]       # la tarjeta: solo las de su etapa
    summary = assisted.render_stage_summary(root, route, route["stages"][0])
    at = summary.splitlines().index("Decidió sin preguntarte:")     # B2: en palabras, sin su código y sin archivo
    assert summary.splitlines()[at + 1] == "  · ¿Reviso también los respaldos? → sí"
    assert during not in summary and "decisiones-piloto.md" not in summary and "¿Espero a que" not in summary
    assert route["stages"][0]["card"]["decisions_file"] == "_encore_sdd/memoria/decisiones-piloto.md"
    assert "Decidió sin preguntarte" not in res["text"]              # la última tarjeta no va suelta: va el resumen final
    final = assisted.render_final(root, route)
    assert pasted(res["text"])[0].startswith(final + "\n\n")
    assert "Se tomaron 2 decisiones sin preguntarte:" in final.splitlines()       # el resumen: las de la ruta
    assert "  · ¿Espero a que termine el respaldo? → sí" in final.splitlines()      # antes de la primera etapa: sin alias
    assert "  · El Sereno: ¿Reviso también los respaldos? → sí" in final.splitlines()
    assert "¿Uso el modo rápido?" not in final
    for code in (earlier, waiting, during):                          # B1: ningún código de decisión ni nombre interno
        assert code not in final
    assert "(encore-sereno)" not in final and "decisiones-piloto.md" not in final


def test_proposal_and_understanding_do_not_repeat_themselves(tmp_path):
    root = sub(tmp_path, "velocidad")
    interview(root, "el sistema está muy lento", limites="nada")
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-refactor", "encore-performance"]
    shown = assisted.render_proposal(assisted.load(root))
    head = shown.split("\n\n| Etapa |")[0]
    assert head.splitlines()[0] == "Te propongo esta ruta:" and head.splitlines()[1].startswith("Dos etapas. Primero ")
    assert head.count("Dos etapas") == 1 and "2 etapas" not in head              # cuántas son se dice una vez
    assert head.count("se puede ejecutar") == 1 and f"Aviso: {assisted.N_MEDIR}." in head.splitlines()  # solo el aviso
    speed = assisted.FICHA_TEXT["encore-performance"]
    assert (speed["why"], speed["delivers"]) == ("prepara una mejora de velocidad", "la mejora preparada")
    assert head.splitlines()[1].endswith(" después El especialista en velocidad prepara una mejora de velocidad. Al "
                                         "final recibes la mejora preparada.")
    inspector = assisted.FICHA_TEXT["encore-depth-inspection"]
    assert inspector["why"] == "revisa en detalle la parte que nombraste, buscando fallas"
    assert f"{inspector['alias']} {inspector['why']}".count("a fondo") == 1
    # con una idea: «necesitas ordenarla», y no «tienes una idea y necesitas ordenar la idea»
    idea = sub(tmp_path, "idea", code=False)
    understood = assisted.understood_text(interview(idea, "tengo una idea y quiero aclararla", tienes="idea"))
    assert "2. Tienes una idea y necesitas ordenarla. Recibes un plan." in understood.splitlines()
    papers = sub(tmp_path, "documentos", code=False)
    understood = assisted.understood_text(interview(papers, "tengo una idea y quiero aclararla", tienes="documentos"))
    assert "2. Tienes documentos de lo que quieres y necesitas ordenar la idea. Recibes un plan." in understood.splitlines()


def test_resume_carries_the_recommendation_until_the_cycle_starts(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    interview(root, "necesito ayuda con esto", necesitas="renovar", renovar_final="mismo")
    line = ("La ruta a tu medida terminó con una recomendación: la ruta «evoluciona» (se queda en su tecnología: se "
            "mejora por partes y se comprueba que siga haciendo lo mismo). Si estás de acuerdo, el ciclo se empieza "
            "con esa ruta.")
    files = [root / ENCORE_DIR / "state.json", root / ENCORE_DIR / "setup.json", route_file(root)]
    before = [path.read_bytes() for path in files]
    shown = resume(capsys, root).splitlines()
    assert line in shown and shown[1].startswith("Ruta: rebuild · ")     # la ruta por defecto sigue ahí: por eso se avisa
    seen = json.loads(resume(capsys, root, "--json"))["assisted"]
    assert seen == {"open": False, "status": "terminada", "label": "terminada", "lines": [line]}
    assert [path.read_bytes() for path in files] == before               # solo lee: no elige la ruta por la persona
    assert run_cli(root, "state", "advance", "--force") == 0             # preflight sin fases cerradas: todavía vale
    assert line in resume(capsys, root).splitlines()
    assert run_cli(root, "state", "advance", "--force") == 0             # el ciclo empezó: ya se eligió ruta
    assert assisted.resume_info(root, StateMachine(root).state) is None
    assert "recomendación" not in resume(capsys, root)
    # «todavía no tengo una ruta» no suma nada a `resume`; la ruta que se recorrió y se confirmó se cuenta aparte
    other = sub(tmp_path, "sin-ruta", code=False)
    interview(other, "mejorar el sistema de la bodega", tienes="no-se", copiar="esperar")
    assert assisted.load(other)["status"] == "terminada"
    assert assisted.resume_info(other, StateMachine(other).state) is None
    done = sub(tmp_path, "confirmada")
    ready_to_sign(done, "answer-exito-final")
    assisted.do_answer(done, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    info = assisted.resume_info(done, StateMachine(done).state)
    assert info["lines"][0].startswith("Ruta a la medida: terminó el ") and "recomendación" not in info["lines"][0]


# ------------------------------------------------------------------ tercera corrección: lo que lee la persona
def test_final_summary_points_to_one_decision_or_to_several(tmp_path):
    root = sub(tmp_path, "decisiones")
    route = write_route(root, "terminada", stages=[
        {"agent": "encore-sereno", "alias": "El Sereno", "status": "hecha", "summary": "Revisé la seguridad."}],
        outcome="ruta")
    assert ASK_ME not in assisted.render_final(root, route)                  # sin decisiones no se dice nada
    for n, taken in ((1, "Se tomó 1 decisión"), (2, "Se tomaron 2 decisiones")):
        assert run_cli(root, "decide", "add", "--question", f"¿Reviso también los respaldos {n}?", "--chosen", "sí",
                       "--why", "es parte del sistema", "--agent", "encore-sereno") == 0
        lines = assisted.render_final(root, route).splitlines()
        at = lines.index(f"{taken} sin preguntarte:")
        # B1: una línea por decisión y la última ya no manda a un archivo: eso lo lee la persona
        assert lines[at + 1:at + n + 2] == [
            *(f"  · El Sereno: ¿Reviso también los respaldos {i}? → sí" for i in range(1, n + 1)), ASK_ME]
        assert not any("decisiones-piloto.md" in line or "Para revisar" in line for line in lines)
        assert (root / "_encore_sdd" / "memoria" / "decisiones-piloto.md").is_file()      # el archivo sigue existiendo


def test_unchanged_step_offers_only_the_size_change_that_is_possible(tmp_path):
    def exits(name, **respuestas):
        """Primera propuesta rechazada y segunda vuelta sin cambiar nada: el paso «la ruta sale igual»."""
        root = sub(tmp_path, name)
        interview(root, "quiero entender qué hace mi sistema", **respuestas)
        assisted.do_propose(root, AGENTS_ROOT)
        redo(root)
        answer_pending(root)
        step = assisted.next_step(root, AGENTS_ROOT)
        assert (step["step"], step["form"]) == ("sin-cambio", "igual")
        size = [t for t in step["topics"] if t["topic"] == "tamano"]
        return step, pasted(step["text"])[0], size

    # la ruta larga solo se puede acortar
    step, shown, size = exits("larga", limites="nada")
    assert [(t["values"], t["can"]) for t in size] == [(["mas"], "hacerla más corta")]
    assert "2. Cambiamos algo. Puedo: hacerla más corta, quitar una etapa" in shown and "más completa" not in shown
    assert "  encorelab medida answer tamano mas\n" in step["text"]
    # la versión corta solo se puede completar
    step, shown, size = exits("corta", limites="corta")
    assert [(t["values"], t["can"]) for t in size] == [(["menos"], "hacerla más completa")]
    assert "2. Cambiamos algo. Puedo: hacerla más completa, ver solo una parte" in shown and "más corta" not in shown
    assert "  encorelab medida answer tamano menos\n" in step["text"]
    # la respuesta neutra deshace la de esta vuelta: va para el otro lado. Con las dos, se ofrecen las dos
    can = assisted._size_can
    assert can(["bien"], "menos") == "hacerla más corta" and can(["bien"], "mas") == "hacerla más completa"
    assert can(["mas", "menos"]) == can(["mas", "bien"], "mas") == "hacerla más corta o más completa"
    assert can(["mas", "menos"]) == assisted.FOLLOWUP_CAN["tamano"]
    # sin ninguna de las dos, del tamaño no se habla
    assert can(["bien"]) == can([], "mas") == ""
    text = assisted._unchanged_step("igual", 1, [{"topic": "tamano", "values": ["bien"], "can": ""},
                                                {"topic": "objetivo", "values": ["x"], "can": "partir de nuevo"}])
    assert "¿Qué cambiamos? Puedo: partir de nuevo o armarla con otro equipo. Si prefieres, la dejamos." in text
    root = sub(tmp_path, "una-etapa")                                # una sola etapa y nada opcional: no hay tamaño
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    step = assisted.next_step(root, AGENTS_ROOT)
    assert "tamano" not in [t["topic"] for t in step["topics"]]
    assert "más corta" not in step["text"] and "más completa" not in step["text"]


def test_answer_names_every_cleared_answer_and_the_next_step_asks_what_is_left(tmp_path):
    def named(res):
        """Las respuestas que `answer` dice que dejaron de valer (lista vacía: no lo dice)."""
        head = "  Dejaron de valer estas respuestas, porque dependían de esta: "
        lines = [line for line in res["text"].splitlines() if line.startswith(head)]
        assert len(lines) <= 1 and "vuelven a preguntar" not in res["text"]
        return lines[0][len(head):].rstrip(".").split(", ") if lines else []

    # segunda vuelta: ver solo una parte borra `limites` y `exito`. Se nombran las dos, aunque con una parte `limites`
    # ya no se pregunte: qué se pregunta ahora lo dice el paso que sigue
    root = sub(tmp_path, "entender")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    res = assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")
    assert res["cleared"] == ["limites", "exito"] == named(res)
    asked = [res["next"]["question"]["id"]]
    answer_pending(root, asked)
    assert asked[0] == "alcance-parte" and "exito" in asked and "limites" not in asked
    # primera vuelta: lo mismo. De lo nombrado, después se pregunta solo lo que la entrevista todavía necesita
    root = sub(tmp_path, "ordenar")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "seguridad")
    # `modo` también: la ruta de seguridad tiene una sola etapa y cómo recorrerla dejó de valer (quinta corrección)
    assert res["cleared"] == ["resultado", "alcance", "limites", "no-tocar-cuales", "exito", "modo"] == named(res)
    asked = []
    answer_pending(root, asked)
    assert [q for q in res["cleared"] if q in asked] == ["alcance", "exito"]


WALKED = [("aceptada", "ruta"), ("en-curso", "ruta"), ("en-curso", "ruta-con-aviso"), ("terminada", "ruta"),
          ("terminada", "ruta-con-aviso")]         # estados en que la ruta tiene etapas que recorrer, o ya las recorrió


@pytest.mark.parametrize("status, outcome", WALKED, ids=[f"{s}-{o}" for s, o in WALKED])
def test_a_walked_route_without_stages_is_damaged_at_the_door(tmp_path, capsys, status, outcome):
    root = tmp_path
    project(root)
    route = write_route(root, status, stages=[], outcome=outcome)
    assert assisted.shape_problems(route) == ["stages"]
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)
    damaged = f"Ruta a la medida: {assisted.M_ROTA}"
    view = assisted.status_view(root, AGENTS_ROOT)
    assert (view["damaged"], view["route"], view["text"].splitlines()[0]) == (True, None, damaged)
    for action in (lambda: assisted.next_step(root, AGENTS_ROOT), lambda: assisted.do_start(root, AGENTS_ROOT),
                   lambda: assisted.do_check(root, AGENTS_ROOT), lambda: assisted.guard(root, AGENTS_ROOT, "next")):
        with rejected(1, "está dañado y no se puede leer"):
            action()
    capsys.readouterr()
    shown = resume(capsys, root)
    assert "de 0" not in shown and "etapa 1" not in shown
    if status != "terminada":                                        # abierta: `resume` la nombra como dañada
        info = assisted.resume_info(root, StateMachine(root).state)
        assert (info["open"], info["label"], info["lines"]) == (False, "dañada", [damaged])
        assert damaged in shown.splitlines()
    assert cp.route_state(root)["total"] == 0                        # el hook sigue leyendo con tolerancia
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert (res["ok"], res["status"]) == (True, None) and not route_file(root).exists()
    assert [p.name for p in (root / ENCORE_DIR / "assisted").iterdir()] == ["01.roto.json"]


def test_routes_that_never_had_stages_are_still_whole(tmp_path):
    root = tmp_path
    project(root)
    version = {"n": 1, "status": "propuesta", "origin": "motor", "outcome": "ruta", "rule": "P3",
               "stages": ["encore-sereno"], "notices": [], "summary": "", "proposed_at": ago(), "reason": None,
               "decided_at": None, "accepted_by": None, "accepted_via": None, "rejected_by": None,
               "rejected_via": None, "inputs": {"stages": ["encore-sereno"], "kind": "informe", "objective": "x",
                                               "scope": None, "part": None, "limits": [], "untouched": None,
                                               "mode": None}}
    whole = [("entrevista", {}), ("propuesta", {"outcome": "ruta", "versions": [version]}),
             ("abandonada", {}), ("abandonada", {"outcome": "ruta", "versions": [version]}),
             ("terminada", {"outcome": "recomendacion",
                            "recommendation": {"route": "mejora", "why": "x", "command": "/encorelab"}}),
             ("terminada", {"outcome": "sin-ruta", "no_route": {"why": "sin-ficha", "text": "x"}})]
    for status, extra in whole:
        route = write_route(root, status, stages=[], **extra)
        assert assisted.shape_problems(route) == [], (status, extra.get("outcome"))
        assert assisted.load(root)["stages"] == []
    # y con sus etapas, las que se recorren siguen pasando
    for status, outcome in WALKED:
        state = {"aceptada": "pendiente", "en-curso": "en-curso", "terminada": "hecha"}[status]
        assert assisted.shape_problems(write_route(root, status, stages=[("encore-sereno", state)], outcome=outcome)) == []
    # un estado o un resultado que no es texto no rompe la comprobación
    for odd in ({"status": ["aceptada"]}, {"status": "terminada", "outcome": ["ruta"]}, {"stages": None}):
        assert isinstance(assisted.shape_problems(dict(write_route(root, "entrevista"), **odd)), list)


@pytest.mark.skipif(os.sep == "\\", reason="en Windows la barra invertida separa carpetas: ahí vale docs/salida")
def test_backslash_in_the_output_folder_is_part_of_its_name_outside_windows(tmp_path, capsys):
    """La ruta manda al agente a la misma carpeta donde el resto de EncoreLab deja claims y handoffs."""
    name = "docs\\salida"
    root = tmp_path / "proyecto"
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios)\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--output", name) == 0
    capsys.readouterr()
    # lo que hace el resto de EncoreLab: una sola carpeta, con la barra en el nombre
    assert StateMachine(root).state["output_folder"] == name and (root / name).is_dir() and not (root / "docs").exists()
    assert assisted._tidy(name) == name and assisted._tidy(f"./{name}//x/") == f"{name}/x"
    assert assisted._out_name(root) == name and assisted.output_dir(root) == root / name
    assert assisted.output_dir(root).parent == root
    route = accepted(root, "saber si es seguro")
    assert route["stages"][0]["delivers"] == [f"{name}/seguridad/legado.md"]
    brief = start(root)["brief"]
    file = f"{name}/handoffs/ruta-01-etapa-1-encore-sereno.json"
    for said_ in (f"`{name}/seguridad/legado.md`", f"escribe el handoff en {file} con",
                  f'encorelab medida close --handoff "{file}"',      # con la barra en el nombre, va entre comillas
                  f"tus claims en {name}/claims/encore-sereno.jsonl", f"{name}/inputs/contexto.md"):
        assert said_ in brief, said_
    assert "docs/salida" not in brief
    handoff = deliver(root, "encore-sereno", [f"{name}/seguridad/legado.md"], claims=True)
    assert handoff.parent == root / name / "handoffs"                # ahí escribe el handoff quien sigue el encargo
    assert (root / name / "claims" / "encore-sereno.jsonl").is_file()    # y ahí dejó la claim `encorelab claims add`
    assert (root / name / "inputs" / "contexto.md").is_file() and not (root / "docs").exists()
    signature = assisted.tree_signature(root)
    put_file(root, f"{name}/nota.md")                                # la carpeta de salida sigue fuera de la firma
    assert assisted.tree_signature(root) == signature
    res = close(root, handoff)
    assert res["closed"] and stage_of(root)["card"]["artifacts"] == [f"{name}/seguridad/legado.md"]
    final = assisted.render_final(root, assisted.load(root))
    assert f"Tu entrega quedó en {name}/seguridad/legado.md.\n" in final
    assert f"El detalle de la ruta está en {name}/{assisted.READABLE_NAME}.\n" in final
    assert "docs/salida" not in final and (root / name / assisted.READABLE_NAME).is_file()
    assert not (root / "docs").exists()


def test_final_summary_names_the_files_to_open(tmp_path):
    root = sub(tmp_path, "proyecto")

    def where(*cards, status="terminada"):
        """La línea que dice dónde quedó lo entregado, con una etapa hecha por cada lista de archivos de tarjeta."""
        stages = [{"agent": "encore-sereno", "alias": f"Etapa {n}", "status": "hecha", "summary": "Hecho.",
                   "delivers": ["_encore_sdd/seguridad/legado.md"], "card": None if files is None else {"artifacts": files}}
                  for n, files in enumerate(cards, 1)]
        route = write_route(root, status, stages=stages, outcome="ruta")
        lines = assisted.render_final(root, route).splitlines()
        assert lines[-1] == LAST_LINE and lines[-2] == DETAIL
        return lines[-3] if "entrega" in lines[-3].split(": ")[0] else "", route

    # un archivo: se nombra, y es lo que la persona abre
    assert where(["_encore_sdd/seguridad/legado.md"])[0] == "Tu entrega quedó en _encore_sdd/seguridad/legado.md."
    # dos o tres: los tres, en el orden de las etapas y sin repetir
    # (B3: la carpeta que comparten se nombra una sola vez)
    assert where(["_encore_sdd/inventory.md"], ["_encore_sdd/esencia.md", "_encore_sdd/inventory.md"])[0] == (
        "Tus entregas quedaron en _encore_sdd/: inventory.md y esencia.md.")
    assert where(["b.md", "a.md"], ["a.md", "docs/c.md"])[0] == "Tus entregas quedaron en b.md, a.md y docs/c.md."
    # más de tres: cada etapa nombra los suyos bajo su línea, y abajo las carpetas ya no se repiten
    four = ["_encore_sdd/a.md", "_encore_sdd/b.md", "_encore_bugs/v/bugs/B/bug.md", "_encore_sdd/c.md"]
    said_, route = where(four)
    assert said_ == "" and assisted.render_final(root, route).splitlines()[3] == (
        f"     Entregó: {four[0]}, {four[1]}, {four[2]} y {four[3]}")
    said_, route = where(four[:2], four[2:])
    lines = assisted.render_final(root, route).splitlines()
    assert said_ == "" and (lines[3], lines[5]) == ("     Entregó, en _encore_sdd/: a.md y b.md",
                                                     f"     Entregó: {four[2]} y {four[3]}")
    # sin ningún archivo anotado en las tarjetas: las carpetas de lo que las etapas entregan
    assert where(None)[0] == where([])[0] == "Las entregas quedaron en _encore_sdd/."
    # una etapa sin hacer no entrega nada
    route = where(["_encore_sdd/a.md"], ["_encore_sdd/b.md"])[1]
    route["stages"][1]["status"] = "pendiente"
    assert assisted._delivery_places(route, "_encore_sdd") == (["_encore_sdd/a.md"], True)
    assert assisted._delivery_places(where(four)[1], "_encore_sdd") == (["_encore_sdd/", "_encore_bugs/"], False)
    # dejar la ruta dice lo mismo, con el mismo ayudante
    for cards, said_ in (([["_encore_sdd/inventory.md"], None], "_encore_sdd/inventory.md"),
                         ([["a.md", "b.md", "c.md"], ["d.md"]], "a.md, b.md y c.md"),
                         ([four, None], "_encore_sdd/ y _encore_bugs/")):
        route = where(*cards, status="en-curso")[1]
        route["stages"][1].update(status="en-curso", card=None)
        write_json(route_file(root), route)
        res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
        assert res["text"].splitlines()[1] == f"  Lo que ya se hizo sigue en {said_} (etapas hechas: 1. Etapa 1)"


def test_every_question_has_a_plain_name_for_the_log():
    ids = [*assisted.QUESTIONS, "extras", *assisted.FOLLOWUPS, assisted.SAME]
    assert sorted(ids) == sorted(assisted._all_ids()) and len(set(ids)) == len(ids)
    names = assisted.QUESTION_WORDS
    assert [q for q in ids if not names.get(q)] == []                # ninguna pregunta se queda sin nombre simple
    assert sorted(names) == sorted(ids)                              # y la tabla no nombra preguntas que no existen
    for qid, words in names.items():
        assert words == words.strip() and words[0].islower() and not words.endswith("."), qid
        assert "kernel" not in words and "-" not in words and "_" not in words, qid
        # la bitácora dice cuál pregunta fue, con su nombre propio (LOG_WORDS: las que comparten nombre llevan el
        # suyo), y si la respondió la persona o se anotó sin preguntarle
        own = assisted.LOG_WORDS[qid]
        assert assisted._event_words({"type": "answer", "id": qid, "source": "persona"}) == f"respondiste: {own}"
        assert assisted._event_words({"type": "answer", "id": qid, "source": "deducida"}) == (
            f"anoté sin preguntarte: {own}")
        assert assisted._event_words({"type": "answer", "id": qid}) == f"respondiste: {own}"
    assert (names["objetivo"], names["necesitas"], names["tienes"]) == (
        "qué quieres lograr", "qué necesitas", "lo que tienes")
    # un evento antiguo, sin el id, o con un id que ya no existe: como antes
    for old_event in ({"type": "answer"}, {"type": "answer", "source": "deducida"},
                      {"type": "answer", "id": "ya-no-existe", "source": "persona"}, {"type": "answer", "id": 5},
                      {"type": "answer", "id": ["objetivo"]}):
        assert assisted._event_words(old_event) == "se guardó una respuesta"


def readable_of(root):
    """La copia para leer, partida: `(encabezado, líneas de la tabla de etapas, lo que dice cada línea de la bitácora)`."""
    lines = (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8").splitlines()
    log = [line.split(" · ", 1)[1] for line in lines[lines.index("## Bitácora") + 2:]]
    table = [line for line in lines[lines.index("## Etapas"):lines.index("## Bitácora")] if line.startswith("| ")] \
        if "## Etapas" in lines else []
    return lines[:lines.index("## Propuestas")], table, log


def test_readable_log_says_which_question_and_how_it_ended(tmp_path):
    root = sub(tmp_path, "entender")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo", deduced=True)
    answer_pending(root, limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    head, table, log = readable_of(root)
    assert log[:5] == ["se abrió la ruta", "respondiste: qué quieres lograr", "anoté sin preguntarte: lo que tienes",
                       "anoté sin preguntarte: qué necesitas",        # lo que EncoreLab dedujo del objetivo
                       "anoté sin preguntarte: el alcance"]
    assert "respondiste: cómo saber que quedó bien" in log and "respondiste: cómo se recorre la ruta" in log
    assert "se guardó una respuesta" not in log and log[-1] == "se armó la propuesta 1"
    criterion = "poder explicar con mis palabras qué hace el sistema y cómo está armado"
    assert f"- Cómo sabremos que quedó bien: {criterion}" in head            # todavía sin desenlace
    # segunda vuelta: también se dice cuál pregunta
    redo(root, "es mucho para mí")
    answer_pending(root, tamano="mas")
    assisted.do_propose(root, AGENTS_ROOT)
    log = readable_of(root)[2]
    assert "respondiste: el tamaño de la ruta" in log and "respondiste: si quieres cambiar lo que quieres lograr" in log
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    head, table, log = readable_of(root)
    assert f"- Cómo sabremos que quedó bien: {criterion}" in head and log[-1] == "terminó la última etapa"
    # la confirmación final es una sola línea, y dice qué respondiste; el encabezado, el desenlace
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "en-parte", by="human", via="asistente")
    head, table, log = readable_of(root)
    assert log[-2:] == ["terminó la última etapa", "dijiste que quedó bien en parte"]
    assert "dijiste si quedó bien" not in log and "se guardó una respuesta" not in log
    assert "respondiste: si quedó bien" not in log
    assert f"- Cómo sabremos que quedó bien: {criterion} · se cumplió en parte" in head
    assert f"Criterio: «{criterion}» · se cumplió en parte" in assisted.status_view(root, AGENTS_ROOT)["text"]
    route = assisted.load(root)
    assert [e["type"] for e in route["events"][-2:]] == ["answer", "confirmed"]      # en el archivo siguen los dos
    said_as = {"si": ("dijiste que quedó bien", "se cumplió", "te sirvió"),
               "en-parte": ("dijiste que quedó bien en parte", "se cumplió en parte", "te sirvió en parte"),
               "no": ("dijiste que no quedó bien", "no se cumplió", "no te sirvió")}
    for met, (logged, fulfilled, served) in said_as.items():
        route["success"]["met"] = route["events"][-1]["met"] = met
        text = assisted.render_readable(route, "demo")
        assert text.splitlines()[-1].endswith(f" · {logged}")
        assert f"- Cómo sabremos que quedó bien: {criterion} · {fulfilled}\n" in text
        later = json.loads(json.dumps(route))                        # la que dejó el criterio para el final
        later["success"]["criterion"] = None
        later["interview"]["answers"] = [dict(a, value="al-final") if a["id"] == "exito" else a
                                         for a in later["interview"]["answers"]]
        assert f"- Cómo sabremos que quedó bien: se dejó para el final · {served}\n" in assisted.render_readable(later)
    later["success"]["met"] = None
    later["events"] = later["events"][:-2]
    assert "- Cómo sabremos que quedó bien: se pregunta al final\n" in assisted.render_readable(later)
    # un archivo antiguo: sin el dato de la respuesta, o sin el evento de la confirmación, no se pierde ninguna línea
    old_route = json.loads(json.dumps(route))
    del old_route["events"][-1]["met"]
    assert assisted.render_readable(old_route).splitlines()[-1].endswith(" · dijiste si quedó bien")
    old_route["events"].pop()
    assert assisted.render_readable(old_route).splitlines()[-1].endswith(" · respondiste: si quedó bien")


def test_readable_copy_of_a_left_route_says_why_and_what_stayed_unanswered(tmp_path):
    root = sub(tmp_path, "dejada")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "es mucho para mí")
    answer_pending(root, tamano="mas")
    assisted.do_propose(root, AGENTS_ROOT)
    copy = root / "_encore_sdd" / "ruta-a-la-medida.md"
    text = copy.read_text(encoding="utf-8")
    assert "### Versión 1 · rechazada · motivo: «es mucho para mí»" in text and "### Versión 2 · propuesta" in text
    assisted.do_leave(root, AGENTS_ROOT, "  lo veo   otro día ", by="human", via="asistente")
    text = copy.read_text(encoding="utf-8")
    assert "### Versión 1 · rechazada · motivo: «es mucho para mí»" in text
    assert "### Versión 2 · sin respuesta\n" in text and "· propuesta" not in text
    assert text.splitlines()[-1].endswith(" · dejaste la ruta: «lo veo otro día»")
    # sin motivo, como antes; y la que retira EncoreLab al abrirse el ciclo, también como antes
    words = assisted._event_words
    assert words({"type": "left", "by": "human", "reason": None}) == words({"type": "left"}) == "dejaste la ruta"
    assert words({"type": "left", "by": "human", "reason": "cambié de idea"}) == "dejaste la ruta: «cambié de idea»"
    assert words({"type": "left", "by": "kernel", "reason": assisted.LEFT_BY_CYCLE}) == (
        "la ruta se archivó porque se abrió el ciclo del proyecto")
    # terminada con una versión que nunca se respondió (un archivo antiguo): tampoco dice «propuesta»
    route = json.loads((root / ENCORE_DIR / "assisted-route.json").read_text(encoding="utf-8"))
    route["status"] = "terminada"
    assert "### Versión 2 · sin respuesta\n" in assisted.render_readable(route)
    route["status"] = "propuesta"
    assert "### Versión 2 · propuesta\n" in assisted.render_readable(route)


def test_readable_stage_table_says_what_each_stage_delivered(tmp_path):
    root = sub(tmp_path, "ordenar")
    allow_edits(root, True)
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    head = "| Etapa | Quién la hace | Estado | Empezó | Terminó | Qué entregó |"
    assert readable_of(root)[1][0] == head and "Resultado |" not in "\n".join(readable_of(root)[1])
    assert [row.split(" | ")[-1] for row in readable_of(root)[1][1:]] == [" |", " |"]      # sin hacer: vacía
    start(root)
    close(root, opportunities(root))
    start(root)
    rows = readable_of(root)[1][1:]
    assert rows[0].endswith(" | _encore_refactor/ventas/inventory.md y "
                            "_encore_refactor/ventas/opportunities/OPP-001-algo.md |")
    assert rows[1].endswith(" |  |") and " | en curso | " in rows[1]                 # en curso: todavía nada
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    put_file(root, f"{folder}/transformation.md", "---\nstate: applied\ngreen_after: true\n---\n")
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios or [])\n")
    close(root, deliver(root, "encore-restructure", [f"{folder}/transformation.md"]))
    rows = readable_of(root)[1][1:]
    assert rows[1].endswith(f" | {folder}/transformation.md · cambios aplicados |")
    # preparados, con las palabras del resumen de la etapa; y más de tres archivos se cuentan
    route = assisted.load(root)
    stage = route["stages"][1]
    stage["result"] = stage["card"]["result"] = "preparado"
    stage["card"]["artifacts"] = ["a.md", "b.md", "c.md", "d.md", "e.md"]
    prepared = "cambios preparados, sin aplicar: tú decides si se aplican"
    assert f"Resultado: {prepared}" in assisted.render_stage_summary(root, route, stage).splitlines()
    table = assisted.render_readable(route).split("## Etapas")[1].split("## Bitácora")[0]
    assert f" | a.md, b.md y c.md y 2 más · {prepared} |" not in table           # la lista larga no usa dos veces «y»
    assert f" | a.md, b.md, c.md y 2 más · {prepared} |\n" in table
    stage["card"]["artifacts"] = []
    assert f" | {prepared} |\n" in assisted.render_readable(route)
    files = assisted._files_words
    assert (files([]), files(["a"]), files(["a", "b"]), files(["a", "b", "c"]), files(["a", "b", "c", "d"])) == (
        "", "a", "a y b", "a, b y c", "a, b, c y 1 más")


def test_stage_summary_is_cut_between_words_like_the_final_summary(tmp_path):
    root = sub(tmp_path, "largo")
    accepted(root, "saber si es seguro")
    start(root)
    sentence = "Revisé el ingreso de clientes, los cobros con tarjeta y las contraseñas guardadas en el código. "
    long = (sentence * 6).strip()
    assert len(long) > 400 and long[399] != " " and long[400] != " "             # el corte fijo partía una palabra
    res = close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True, summary=f"  {long}\n"))
    route = assisted.load(root)
    stage = route["stages"][0]
    shown = stage["summary"]
    # B4: lo que no cabe se corta al final de una oración, no a mitad de frase: quedan las cuatro que caben enteras
    assert len(shown) <= 400 and shown == (sentence * 4).strip() and long.startswith(shown + " ") and "…" not in shown
    assert shown == assisted._cut_whole(long, 400) and stage["card"]["summary"] == shown
    summary = assisted.render_stage_summary(root, route, stage)
    assert summary.splitlines()[1] == f"Hizo: {shown}" and f"  1. El Sereno: {shown}\n" in res["text"]
    assert long[:400] not in summary and long[:400] not in json.dumps(route, ensure_ascii=False)
    # el resumen final trae entero lo que hizo la última etapa (su tarjeta no se muestra aparte) y corta a su medida,
    # con el mismo ayudante, lo de las etapas anteriores: ahí cabe una sola oración
    line = assisted.render_final(root, route).splitlines()[2]
    assert line == f"  1. El Sereno: {shown}"
    earlier = {**stage, "n": 0, "alias": "Una etapa anterior"}
    line = assisted.render_final(root, {**route, "stages": [earlier, stage]}).splitlines()[2]
    assert line == f"  0. Una etapa anterior: {sentence.strip()}" == f"  0. Una etapa anterior: {assisted._cut_whole(long, 160)}"
    # un texto sin ninguna oración cerrada se corta entre dos palabras, como antes
    words = "palabra " * 80
    assert assisted._cut_whole(words, 160) == assisted._cut(words, 160) and assisted._cut_whole(words, 160).endswith("…")
    # una tarjeta escrita con el corte de antes, o a mano y más larga: el resumen tampoco parte una palabra
    stage["card"]["summary"] = long
    assert assisted.render_stage_summary(root, route, stage).splitlines()[1] == f"Hizo: {assisted._cut(long, 400)}"
    # un resumen que cabe queda tal cual, en una línea y sin puntos suspensivos
    other = sub(tmp_path, "corto")
    accepted(other, "saber si es seguro")
    start(other)
    close(other, deliver(other, "encore-sereno", [SEGURIDAD], claims=True, summary="Revisé  la seguridad\ndel sistema."))
    assert stage_of(other)["summary"] == "Revisé la seguridad del sistema."
    assert assisted.render_stage_summary(other, assisted.load(other), stage_of(other)).splitlines()[1] == (
        "Hizo: Revisé la seguridad del sistema.")


# ------------------------------------------------------------------ cuarta corrección (contrato, 13.7)
# ---- grupo A: las seis rutas de siempre no heredan nada de una ruta a la medida que terminó o se dejó
INIT_GOAL = "modernizar el sistema de ventas"       # lo que la persona dijo al preparar el proyecto


def setup_of(root):
    return json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))


def marks_of(root):
    """Los `checkpoints` de `state.json` sin la fecha de cada uno: lo que un agente lee como dicho por la persona."""
    found = StateMachine(root).state.get("checkpoints") or {}
    return {agent: {k: v for k, v in data.items() if k != "updated_at"} for agent, data in found.items()}


def prepared(tmp_path, name, hint=INIT_GOAL, **kw):
    """Un proyecto preparado con ese objetivo en `setup.json` (`None`: sin la clave). Devuelve `(carpeta, setup)`."""
    root = sub(tmp_path, name, **kw)
    data = {"mode_chosen": False, "route": "rebuild", "idea": ""}
    if hint is not None:
        data["objective_hint"] = hint
    write_json(root / ENCORE_DIR / "setup.json", data)
    return root, setup_of(root)


def security_done(root):
    """Empieza y cierra la única etapa de una ruta de seguridad. Devuelve lo que respondió el cierre."""
    start(root)
    return close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))


def test_finished_route_gives_the_project_objective_back(tmp_path):
    from encorelab import memory
    goal = "saber si mi sistema de ventas es seguro"
    again = f"La vez anterior dijiste: «{goal}». ¿Es eso lo que quieres lograr ahora, o lo cambio?"
    root, before = prepared(tmp_path, "terminada")
    assert memory.brief_goal(root)["objective"] == INIT_GOAL
    route = accepted(root, goal)
    # mientras la ruta está en pie, el objetivo que rige es el suyo, y el archivo de ruta guarda el que había
    assert setup_of(root) == dict(before, objective_hint=goal)
    assert route["before"] == {"objective_hint": {"existed": True, "value": INIT_GOAL}}
    assert assisted.shape_problems(route) == []
    res = security_done(root)
    assert res["finished"] and assisted.load(root)["status"] == "terminada"
    # terminó con el último cierre: `setup.json` queda igual que antes de la ruta, y el ciclo lee lo de `init`
    assert setup_of(root) == before and memory.brief_goal(root)["objective"] == INIT_GOAL
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert setup_of(root) == before
    # la ruta nueva sigue ofreciendo lo que se dijo en la anterior: sale de la ruta, no de `setup.json`
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"] == again
    # sin la clave en `setup.json`: al terminar, la clave vuelve a no estar
    root, before = prepared(tmp_path, "sin-clave", hint=None)
    route = accepted(root, goal)
    assert setup_of(root)["objective_hint"] == goal
    assert route["before"] == {"objective_hint": {"existed": False, "value": None}}
    security_done(root)
    assert setup_of(root) == before and "objective_hint" not in before
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"] == again
    # alguien cambió el objetivo entremedio (preparó el proyecto de nuevo): ese no se pisa
    root, before = prepared(tmp_path, "cambiado")
    accepted(root, goal)
    changed = dict(setup_of(root), objective_hint="pasarlo a otra tecnología")
    write_json(root / ENCORE_DIR / "setup.json", changed)
    security_done(root)
    assert setup_of(root) == changed
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"] == (
        "Al preparar el proyecto dijiste: «pasarlo a otra tecnología». ¿Es eso lo que quieres lograr, o lo cambio?")
    # sin `setup.json` al aceptar no hay nada que guardar ni que reponer
    root, _ = prepared(tmp_path, "sin-setup")
    (root / ENCORE_DIR / "setup.json").unlink()
    assert "before" not in accepted(root, goal)
    assert security_done(root)["finished"] and not (root / ENCORE_DIR / "setup.json").exists()


@pytest.mark.parametrize("left_at", ["aceptada", "en-curso"])
def test_left_route_gives_the_project_objective_back(tmp_path, left_at):
    goal = "saber si mi sistema de ventas es seguro"
    root, before = prepared(tmp_path, "dejada")
    accepted(root, goal)
    if left_at == "en-curso":
        start(root)
    assert assisted.load(root)["status"] == left_at and setup_of(root)["objective_hint"] == goal
    assisted.do_leave(root, AGENTS_ROOT, "lo veo otro día", by="human", via="asistente")
    assert setup_of(root) == before
    said = f"La vez anterior dijiste: «{goal}». ¿Es eso lo que quieres lograr ahora, o lo cambio?"
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"] == said
    # una ruta nueva que se deja sin aceptar no toca `setup.json`, y no cambia lo que se ofrece
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "otra cosa que no llegué a aceptar")
    assert "before" not in assisted.load(root)
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert setup_of(root) == before and assisted.next_step(root, AGENTS_ROOT)["question"]["text"] == said
    # y si alguien cambió el objetivo entremedio, dejar la ruta no lo pisa
    other, _ = prepared(tmp_path, "cambiado")
    accepted(other, goal)
    if left_at == "en-curso":
        start(other)
    changed = dict(setup_of(other), objective_hint="pasarlo a otra tecnología")
    write_json(other / ENCORE_DIR / "setup.json", changed)
    assisted.do_leave(other, AGENTS_ROOT, None, by="human", via="asistente")
    assert setup_of(other) == changed


def test_giving_back_is_a_favour_and_old_route_files_still_end(tmp_path, monkeypatch):
    goal = "saber si mi sistema de ventas es seguro"
    # un archivo de ruta escrito antes de este cambio (sin las claves nuevas) carga, termina y se deja sin error
    for name, end in (("antigua-termina", security_done),
                      ("antigua-se-deja", lambda r: assisted.do_leave(r, AGENTS_ROOT, None, by="human", via="asistente"))):
        root, _ = prepared(tmp_path, name)
        route = accepted(root, goal)
        del route["before"]
        write_json(route_file(root), route)
        assert assisted.shape_problems(assisted.load(root)) == []
        end(root)
        assert assisted.load(root)["status"] in ("terminada", "abandonada")
        assert setup_of(root)["objective_hint"] == goal                  # no se sabe qué había: no se toca
        if name == "antigua-se-deja":                                    # y la pregunta sigue saliendo de esa ruta
            assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"].startswith(f"La vez anterior dijiste: «{goal}»")
    # `setup.json` que ya no se puede leer, o que no se puede escribir: la ruta termina igual
    root, _ = prepared(tmp_path, "ilegible")
    accepted(root, goal)
    (root / ENCORE_DIR / "setup.json").write_text("{ esto no es JSON", encoding="utf-8")
    assert security_done(root)["finished"]
    root, _ = prepared(tmp_path, "sin-permiso")
    accepted(root, goal)
    from encorelab import decisions
    real = decisions._atomic_write

    def closed(path, text):
        if Path(path).name == "setup.json":
            raise PermissionError(13, "sin permiso")
        return real(path, text)

    monkeypatch.setattr(decisions, "_atomic_write", closed)
    assert security_done(root)["finished"] and assisted.load(root)["status"] == "terminada"
    assert setup_of(root)["objective_hint"] == goal
    # la forma: las claves nuevas son opcionales, y si vienen tienen que ser lo que el kernel escribe
    route = assisted.load(root)
    for bad in (None, [], "x", {"objective_hint": None}, {"objective_hint": {}}, {"objective_hint": {"existed": "si"}}):
        assert assisted.shape_problems(dict(route, before=bad)), bad
    for good in ({}, {"objective_hint": {"existed": False, "value": None}}, {"objective_hint": {"existed": True, "value": ""}}):
        assert assisted.shape_problems(dict(route, before=good)) == [], good


def test_seeded_data_goes_back_when_the_route_ends_or_is_left(tmp_path, monkeypatch):
    def greenfield(name, own=None, earlier=None):
        """Ruta de «dejar escrito qué debe hacer», con su etapa en curso. Devuelve `(carpeta, checkpoints de antes)`."""
        root = sub(tmp_path, name, code=False)
        if earlier is not None:                                      # lo que eligió la persona en un ciclo normal
            assert run_cli(root, "state", "checkpoint", "encore-greenfield", *earlier) == 0
        was = marks_of(root)
        accepted(root, "necesito ayuda con mi proyecto", tienes="idea", necesitas="especificar")
        assert marks_of(root) == was                                 # aceptar no siembra nada
        start(root)
        if own is not None:                                          # lo que el agente anota por su cuenta
            assert run_cli(root, "state", "checkpoint", "encore-greenfield", *own) == 0
        return root, was

    def finish(root):
        return close(root, fulfil(root, stage_of(root)))

    def leave(root):
        return assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")

    for end in (finish, leave):
        # no existía: la clave sembrada se quita, y con ella el registro del agente, que quedó vacío
        root, was = greenfield(f"nuevo-{end.__name__}")
        assert was == {} and marks_of(root) == {"encore-greenfield": {"mode": "guiado"}}
        assert stage_of(root)["before"]["seeds"] == [
            {"agent": "encore-greenfield", "key": "mode", "existed": False, "value": None}]
        assert assisted.shape_problems(assisted.load(root)) == []
        end(root)
        assert marks_of(root) == was
        # lo que el agente anotó por su cuenta no se toca
        root, was = greenfield(f"propio-{end.__name__}", own=("fase=prd", "personas=3"))
        end(root)
        assert marks_of(root) == {"encore-greenfield": {"fase": "prd", "personas": "3"}}
        # ya tenía un valor, elegido en un ciclo normal: vuelve ese valor, aunque el agente lo haya cambiado
        root, was = greenfield(f"elegido-{end.__name__}", own=("mode=otro",), earlier=("mode=experto", "fase=idea"))
        assert was == {"encore-greenfield": {"mode": "experto", "fase": "idea"}}
        assert stage_of(root)["before"]["seeds"][0] == {"agent": "encore-greenfield", "key": "mode", "existed": True,
                                                        "value": "experto"}
        end(root)
        assert marks_of(root) == was
    # la cola de El Viejo: tres etapas, y lo de un ciclo anterior vuelve como estaba al terminar la última
    root = sub(tmp_path, "cola")
    assert run_cli(root, "state", "checkpoint", "encore-archaeologist", "modules_done=src/ventas") == 0
    was = marks_of(root)
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    close_scout(root)
    start(root)
    assert marks_of(root)["encore-archaeologist"] == {"modules_done": "", "modules_pending": "src/cobros"}
    assert stage_of(root, 2)["before"]["seeds"] == [
        {"agent": "encore-archaeologist", "key": "modules_pending", "existed": False, "value": None},
        {"agent": "encore-archaeologist", "key": "modules_done", "existed": True, "value": "src/ventas"}]
    close(root, fulfil(root, stage_of(root, 2)))
    assert marks_of(root)["encore-archaeologist"] == {"modules_done": "src/cobros", "modules_pending": ""}
    start(root)                                                      # mientras la ruta sigue, nada se repone
    assert marks_of(root)["encore-archaeologist"]["modules_done"] == "src/cobros"
    assert close(root, fulfil(root, stage_of(root, 3)))["finished"]
    assert marks_of(root) == was == {"encore-archaeologist": {"modules_done": "src/ventas"}}
    # dejarla antes de empezar, o a medio armar, no toca `state.json`
    root = sub(tmp_path, "sin-empezar", code=False)
    assert run_cli(root, "state", "checkpoint", "encore-greenfield", "mode=experto") == 0
    accepted(root, "necesito ayuda con mi proyecto", tienes="idea", necesitas="especificar")
    state = (root / ENCORE_DIR / "state.json").read_bytes()
    leave(root)
    assert (root / ENCORE_DIR / "state.json").read_bytes() == state
    # un archivo de ruta anterior a este cambio (sin lo sembrado anotado) termina igual, y no se toca nada
    root, _ = greenfield("antigua")
    route = assisted.load(root)
    del route["stages"][0]["before"]["seeds"]
    write_json(route_file(root), route)
    assert finish(root)["finished"] and marks_of(root) == {"encore-greenfield": {"mode": "guiado"}}
    # es un favor: si `state.json` no se puede escribir al final, la ruta termina igual
    root, _ = greenfield("sin-permiso")
    handoff = fulfil(root, stage_of(root))
    real = StateMachine.save

    def closed(self):
        raise PermissionError(13, "sin permiso")

    monkeypatch.setattr(StateMachine, "save", closed)
    assert close(root, handoff)["finished"]
    monkeypatch.setattr(StateMachine, "save", real)
    assert assisted.load(root)["status"] == "terminada" and marks_of(root)["encore-greenfield"]["mode"] == "guiado"
    # la forma: lo sembrado es opcional, y si viene es una lista de lo que el kernel escribe
    route = assisted.load(root)
    stage = route["stages"][0]
    for bad in (None, "x", {}, [5], [{}], [{"agent": "a", "key": "k"}], [{"agent": "a", "key": 5, "existed": True}]):
        odd = dict(stage, before=dict(stage["before"], seeds=bad))
        assert assisted.shape_problems(dict(route, stages=[odd])), bad
    for good in ([], [{"agent": "a", "key": "k", "existed": True, "value": ["cualquier", "cosa"]}]):
        fine = dict(stage, before=dict(stage["before"], seeds=good))
        assert assisted.shape_problems(dict(route, stages=[fine])) == [], good


# ---- grupo B: textos y pasos para el agente que conduce la ruta
def lines_of(text, label):
    """Las líneas de un paso que empiezan con ese rótulo (`PARA TI`, `DESPUÉS`, `PREGUNTAS`…), sin el rótulo."""
    return [line[len(label) + 2:] for line in text.splitlines() if line.startswith(f"{label}: ")]


def test_other_thing_step_says_who_fills_the_gap(tmp_path):
    root = sub(tmp_path, "otra-cosa")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    step = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "otra-cosa")["next"]
    assert step["question"]["form"] == "otra-cosa"
    gap = "<etiqueta de la opción que elegiste>"
    assert pasted(step["text"]) == [f"Por lo que me cuentas, lo más parecido que puedo hacer es: «{gap}». ¿Te sirve eso?"]
    (you,) = lines_of(step["text"], "PARA TI")
    assert (f"El texto de PEGA ESTO trae un hueco, «{gap}»: complétalo tú con la etiqueta de la opción que propones, "
            "antes de mostrárselo a la persona.") in you
    assert you.index("No inventes opciones.") < you.index("trae un hueco") < you.index("Si la persona dijo qué quiere")


def test_understood_step_lists_the_questions_that_can_be_corrected(tmp_path):
    def listed(root):
        """Los ids de la línea PREGUNTAS del paso «Esto entendí», y la ruta."""
        step = assisted.next_step(root, AGENTS_ROOT)
        assert step["step"] == "entendido", step["step"]
        (line,) = lines_of(step["text"], "PREGUNTAS")
        text = step["text"].splitlines()
        assert text.index(f"PREGUNTAS: {line}") == text.index(after_line(step["text"])) + 1     # justo bajo el DESPUÉS
        assert "encorelab medida answer <id> <valor>" in after_line(step["text"])
        pairs = [item.split(" = ", 1) for item in line.split(" · ")]
        return [qid for qid, _ in pairs], dict(pairs), assisted.load(root)

    def accepts(route, qid):
        """El kernel acepta corregir esa pregunta ahora, con el mismo valor que ya tiene."""
        import copy
        found = assisted.answer_of(route, qid) or assisted._followup(route, qid)
        value = found["value"]
        raw = (",".join(value) or "nada") if isinstance(value, list) else value
        signed = {"by": "human", "via": "asistente"} if qid == "modo" else {}
        assisted.record_answer(copy.deepcopy(route), qid, raw, **signed)

    # primera vuelta, con algo deducido por el agente y algo deducido por EncoreLab
    root = sub(tmp_path, "entender")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo", deduced=True)
    answer_pending(root, limites="nada")
    ids, names, route = listed(root)
    assert ids == ["objetivo", "tienes", "necesitas", "alcance", "limites", "exito", "explicacion", "modo"]
    assert ids == [a["id"] for a in sorted(route["interview"]["answers"],
                                           key=lambda a: assisted.QUESTION_ORDER.index(a["id"]))]
    assert names["objetivo"] == "qué quieres lograr" and names["modo"] == "cómo se recorre la ruta (con --by human)"
    for qid in ids:
        accepts(route, qid)
    for qid in ("alcance-parte", "no-tocar-cuales", "exito-texto", "tamano"):      # lo que no se respondió no se lista
        assert qid not in ids
        with rejected(1, f"la pregunta «{qid}» no toca ahora"):
            assisted.record_answer(json.loads(json.dumps(route)), qid, "algo")
    # otra ruta, otras preguntas: la parte, lo que no se toca y lo que se suma
    root = sub(tmp_path, "seguridad", db=True)
    interview(root, "saber si mi sistema es seguro", alcance="parte")
    assisted.do_answer(root, AGENTS_ROOT, "extras", "base-de-datos")
    answer_pending(root)                                             # con dos etapas falta decir cómo se recorre
    ids, names, route = listed(root)
    assert ids == ["objetivo", "tienes-aqui", "tienes", "necesitas", "extras", "alcance", "alcance-parte", "exito",
                   "explicacion", "modo"]
    assert len(set(names.values())) == len(names)                    # dos preguntas no se llaman igual
    for qid in ids:
        accepts(route, qid)
    # segunda vuelta: también las preguntas de la vuelta que ya se respondieron
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root, quitar="encore-dba")
    ids, names, route = listed(root)
    assert "quitar" in ids and "objetivo-mal" in ids and ids.index("objetivo") < ids.index("quitar")
    assert "excluir" not in ids                                      # lo que no es una pregunta no se lista
    for qid in ids:
        accepts(route, qid)


def test_close_prints_the_stage_summary_once(tmp_path, capsys):
    def summary_of(root, n):
        route = assisted.load(root)
        return assisted.render_stage_summary(root, route, route["stages"][n - 1])

    # por etapas: el paso siguiente ya trae el resumen dentro de PEGA ESTO, y no se imprime otra vez
    root = sub(tmp_path, "por-etapas")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="por-etapas")
    start(root)
    read_inventory(root)
    out, _ = said(capsys, root, "close", "--handoff", str(deliver(root, "encore-scout", [INVENTARIO], claims=True)))
    summary = summary_of(root, 1)
    assert out.startswith("✓ etapa 1 de 2 cerrada: El Sapo\n\nRUTA A LA MEDIDA · etapa 1 de 2 cerrada\n")
    assert out.count(summary) == 1 and out.count("Hizo: ") == 1 and summary in pasted(out)[0]
    # la última etapa: el paso siguiente trae el resumen final, que dice lo de su tarjeta una vez y dentro del bloque
    start(root)
    res = close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
    assert stage_of(root, 2)["summary"] == "Trabajo de encore-extract-soul hecho y entregado en esta etapa."
    did = "Trabajo de El que saca la esencia hecho y entregado en esta etapa."      # como se le muestra a la persona
    assert res["text"].startswith("✓ etapa 2 de 2 cerrada: El que saca la esencia\n\nRUTA A LA MEDIDA · ruta terminada")
    assert summary_of(root, 2) not in res["text"] and "Hizo: " not in res["text"] and res["step"] == "confirmar"
    assert res["text"].count(did) == 1 and f"  2. El que saca la esencia: {did}\n" in pasted(res["text"])[0]
    # todas las etapas seguidas: el paso siguiente lo trae como aviso, dentro de PEGA ESTO, y no se imprime otra vez
    root = sub(tmp_path, "seguidas")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    start(root)
    read_inventory(root)
    res = close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    summary = summary_of(root, 1)
    assert res["step"] == "empezar" and summary in pasted(res["text"])[0]
    assert res["text"].startswith("✓ etapa 1 de 2 cerrada: El Sapo\n\nRUTA A LA MEDIDA · sigue la etapa 2 de 2\n")
    assert res["text"].count(summary) == 1 and res["text"].count("Hizo: ") == 1


def test_readable_copy_says_the_mode_in_force_everywhere(tmp_path):
    def copy_of(root):
        """De la copia para leer: `(la línea «Cómo se recorre» del encabezado, la sección «Lo que entendí»)`."""
        text = (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8")
        (head,) = [line for line in text.splitlines() if line.startswith("- Cómo se recorre: ")]
        return head, text.split("## Lo que entendí")[1].split("## Propuestas")[0]

    says, label = assisted.MODE_SAYS, assisted.MODE_LABEL
    root = sub(tmp_path, "dos-etapas")
    interview(root, "quiero entender qué hace mi sistema", limites="nada", modo="por-etapas")
    assisted.do_propose(root, AGENTS_ROOT)
    head, understood = copy_of(root)                                 # propuesta: lo que respondió la persona
    assert head == f"- Cómo se recorre: {label['por-etapas']}" and says["por-etapas"] in understood
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    for mode, other in (("seguidas", "por-etapas"), ("por-etapas", "seguidas"), ("seguidas", "por-etapas")):
        assisted.do_mode(root, AGENTS_ROOT, mode, by="human", via="asistente")
        head, understood = copy_of(root)
        assert head == f"- Cómo se recorre: {label[mode]}"
        assert says[mode] in understood and says[other] not in understood      # las dos partes dicen el modo vigente
        assert assisted.value_of(assisted.load(root), "modo") == "por-etapas"  # la respuesta de la entrevista no se toca
    # y con la ruta ya terminada o dejada, lo mismo
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    head, understood = copy_of(root)
    assert head == f"- Cómo se recorre: {label['seguidas']}" and says["seguidas"] in understood
    assert says["por-etapas"] not in understood
    # una ruta de una etapa nunca habló de cómo se recorre en «Lo que entendí»: sigue sin hablar
    one = sub(tmp_path, "una-etapa")
    accepted(one, "saber si es seguro")
    head, understood = copy_of(one)
    assert head == f"- Cómo se recorre: {label['por-etapas']}"
    assert says["por-etapas"] not in understood and says["seguidas"] not in understood


def test_stage_brief_names_the_exact_handoff_file(tmp_path, capsys):
    def closing(brief):
        (line,) = lines_of(brief, "CIERRE")
        return line

    root = sub(tmp_path, "seguridad")
    accepted(root, "saber si es seguro")
    name = "_encore_sdd/handoffs/ruta-01-etapa-1-encore-sereno.json"
    brief = start(root)["brief"]
    assert closing(brief) == (f'escribe el handoff en {name} con "agent": "encore-sereno", "phase": "assisted" y '
                              f'"next": {{"agent": "encorelab"}}, y ciérralo con: encorelab medida close --handoff {name}')
    assert "<archivo>" not in brief and assisted.next_step(root, AGENTS_ROOT)["brief"] == brief
    # el cierre con ese mismo archivo, escrito tal como lo dice el encargo
    made = deliver(root, "encore-sereno", [SEGURIDAD], claims=True)
    os.replace(made, root / name)
    assert assisted.do_check(root, AGENTS_ROOT, handoff=name)["ok"]
    out, _ = said(capsys, root, "close", "--handoff", name)
    assert out.startswith("✓ etapa 1 de 1 cerrada: El Sereno\n") and stage_of(root)["handoff"] == name
    # la segunda ruta del proyecto y su segunda etapa: el número de la ruta y el de la etapa van en el nombre
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    route = accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    assert route["n"] == 2
    assert "_encore_sdd/handoffs/ruta-02-etapa-1-encore-scout.json" in closing(start(root)["brief"])
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))       # otro nombre de archivo sigue valiendo
    line = closing(start(root)["brief"])
    assert line.count("_encore_sdd/handoffs/ruta-02-etapa-2-encore-extract-soul.json") == 2
    # una carpeta de salida con espacios: en el comando, el archivo va entre comillas
    spaced = tmp_path / "con espacio"
    put_file(spaced, "src/ventas.py", "def total(precios):\n    return sum(precios)\n")
    assert run_cli(spaced, "init", "--yes", "--primary", "claude", "--output", "mi salida") == 0
    accepted(spaced, "saber si es seguro")
    line = closing(start(spaced)["brief"])
    file = "mi salida/handoffs/ruta-01-etapa-1-encore-sereno.json"
    assert line.startswith(f"escribe el handoff en {file} con ")
    assert line.endswith(f'encorelab medida close --handoff "{file}"')


def test_change_briefs_name_the_state_of_a_prepared_change(tmp_path):
    says = "Cuando el cambio quede preparado y sin aplicar, escribe `state: proposed` en `transformation.md`."
    for name in assisted.CHOICE_FROM:                                # los seis que dejan transformation.md y un .diff
        assert says in assisted.FICHAS[name]["brief"], name
    assert says not in assisted.FICHAS["encore-debugger-fix"]["brief"]           # el que corrige deja un bug.md
    root = sub(tmp_path, "ordenar")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    start(root)
    close(root, opportunities(root))
    brief = start(root)["brief"]
    assert says in brief and "deja los cambios preparados en `CHG-NNN.diff`, sin aplicar." in brief
    # el cierre acepta ese valor y lo lee como preparado
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    put_file(root, f"{folder}/transformation.md", "---\nid: OPP-001\nstate: proposed\n---\n\n# Cambio preparado\n")
    put_file(root, f"{folder}/CHG-001.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    handoff = deliver(root, "encore-restructure", [f"{folder}/transformation.md"])
    stage = stage_of(root, 2)
    assert assisted.code_result(root, stage, json.loads(handoff.read_text(encoding="utf-8"))) == ("preparado", [])
    res = close(root, handoff)
    assert (res["closed"], res["result"], stage_of(root, 2)["result"]) == (True, "preparado", "preparado")
    assert "Resultado: cambios preparados, sin aplicar: tú decides si se aplican" in assisted.render_stage_summary(
        root, assisted.load(root), stage_of(root, 2)).splitlines()
    # la última tarjeta no va suelta: cómo quedaron los cambios se lee en el resumen final, en simple (B7)
    assert ("Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta que alguien "
            "los aplique. Están en _encore_refactor/ventas/: transformations/OPP-001/CHG-001.diff. Muéstraselos a quien "
            "mantiene tu sistema. En esa misma carpeta quedaron tus entregas: inventory.md, opportunities/OPP-001-algo.md "
            "y transformations/OPP-001/transformation.md.") in pasted(res["text"])[0].splitlines()
    assert pasted(res["text"])[0].count("_encore_refactor/ventas/") == 1         # la carpeta larga, una sola vez


def test_one_function_names_the_step_of_a_walked_route(tmp_path):
    root = sub(tmp_path, "proyecto")
    stopped = {"at": ago(30), "status": "blocked", "handoff": None, "why": "falta un dato"}
    kinds = [("pendiente", None), ("pendiente", stopped), ("en-curso", None), ("en-curso", stopped), ("hecha", None)]
    seen = {}
    for status, mode, first, second in itertools.product(cp.ROUTE_BLOCKING, cp.ROUTE_MODES, kinds, kinds):
        stages = [dict(agent=agent, alias="Etapa", status=state, stopped=halt)
                  for agent, (state, halt) in zip(("encore-scout", "encore-extract-soul"), (first, second))]
        route = write_route(root, status, mode=mode, stages=stages)
        where = (status, mode, first[0], bool(first[1]), second[0], bool(second[1]))
        expected = assisted._blocking_step(route)
        view = assisted.status_view(root, AGENTS_ROOT)
        # sin etapa que toque es un archivo escrito a mano: desde la quinta corrección, dañado para `status` también
        assert (view["damaged"], view["step"]) == (expected is None, expected), where
        assert assisted._step_of(route) == expected, where
        if expected is None:
            assert first[0] == second[0] == "hecha", where
            assert view["route"] is None and view["text"].splitlines()[0] == f"Ruta a la medida: {assisted.M_ROTA}"
            with rejected(1, "está dañado y no se puede leer"):
                assisted.next_step(root, AGENTS_ROOT)
        else:
            assert assisted.next_step(root, AGENTS_ROOT)["step"] == expected, where
            assert assisted.do_check(root, AGENTS_ROOT)["step"] == expected, where
            assert assisted.do_mode(root, AGENTS_ROOT, None, None, None)["step"] == expected, where
        seen.setdefault(expected, []).append(where)
    assert set(seen) == {"empezar", "etapa", "resumen", "detenida", None}
    # el resumen entre etapas necesita una etapa hecha: sin ninguna, lo que toca es empezar
    assert ("en-curso", "por-etapas", "pendiente", False, "pendiente", False) in seen["empezar"]
    assert ("en-curso", "por-etapas", "hecha", False, "pendiente", False) in seen["resumen"]
    assert ("en-curso", "seguidas", "hecha", False, "pendiente", False) in seen["empezar"]
    assert ("aceptada", "por-etapas", "pendiente", False, "pendiente", False) in seen["empezar"]
    assert ("aceptada", "por-etapas", "pendiente", True, "pendiente", False) in seen["detenida"]
    assert ("en-curso", "seguidas", "en-curso", True, "pendiente", False) in seen["detenida"]
    assert ("en-curso", "seguidas", "en-curso", False, "pendiente", False) in seen["etapa"]
    # y en el resto de la ruta, el paso de `status` es el de `next`
    walk = sub(tmp_path, "entera")
    for move in (lambda: assisted.do_answer(walk, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema"),
                 lambda: answer_pending(walk, limites="nada"), lambda: assisted.do_propose(walk, AGENTS_ROOT),
                 lambda: redo(walk), lambda: answer_pending(walk),
                 lambda: assisted.do_answer(walk, AGENTS_ROOT, "tamano", "mas"), lambda: answer_pending(walk),
                 lambda: assisted.do_propose(walk, AGENTS_ROOT),
                 lambda: assisted.do_accept(walk, AGENTS_ROOT, by="human", via="asistente"), lambda: start(walk),
                 lambda: close(walk, deliver(walk, "encore-extract-soul", [ESENCIA])),
                 lambda: assisted.do_answer(walk, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")):
        assert assisted.status_view(walk, AGENTS_ROOT)["step"] == assisted.next_step(walk, AGENTS_ROOT)["step"]
        move()
    # terminada y confirmada, a la ruta no le queda ningún paso (A6); lo que `next` ofrece es abrir otra
    assert assisted.status_view(walk, AGENTS_ROOT)["step"] is None
    assert assisted.next_step(walk, AGENTS_ROOT)["step"] == "pregunta"


def test_answer_says_which_answers_stopped_counting(tmp_path):
    def gone(res):
        """Las respuestas que `answer` dice que dejaron de valer (lista vacía: no lo dice)."""
        lines = [line for line in res["text"].splitlines() if "Dejaron de valer" in line]
        assert len(lines) <= 1 and "vuelven a preguntar" not in res["text"]
        if not lines:
            return []
        head, tail = "  Dejaron de valer estas respuestas, porque dependían de esta: ", "."
        assert lines[0].startswith(head) and lines[0].endswith(tail)
        return lines[0][len(head):-len(tail)].split(", ")

    # el caso que nombraba una pregunta que no se volvía a hacer: los archivos no están aquí
    root = sub(tmp_path, "fuera")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema de ventas es seguro")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo")
    assisted.do_answer(root, AGENTS_ROOT, "exito", "si")
    res = assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")
    assert res["cleared"] == ["necesitas", "alcance", "exito"] == gone(res)
    assert res["next"]["question"]["id"] == "copiar"                 # qué se pregunta ahora lo dice el paso que sigue
    assert res["text"].splitlines()[1] == ("  Dejaron de valer estas respuestas, porque dependían de esta: necesitas, "
                                           "alcance, exito.")
    route = assisted.load(root)
    assert all(assisted.answer_of(route, qid) is None for qid in res["cleared"])     # la frase es verdad
    # todo lo borrado se nombra, se vuelva a preguntar o no
    root = sub(tmp_path, "ordenar")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "seguridad")
    assert res["cleared"] == ["resultado", "alcance", "limites", "no-tocar-cuales", "exito", "modo"] == gone(res)
    # sin nada borrado, la frase no sale
    answer_pending(root)
    res = assisted.do_answer(root, AGENTS_ROOT, "exito", "otro")
    assert res["cleared"] == [] == gone(res) and "Dejaron de valer" not in res["text"]
    assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "que no falle al cobrar")
    res = assisted.do_answer(root, AGENTS_ROOT, "exito", "si")
    assert res["cleared"] == ["exito-texto"] == gone(res)
    # y cuando la respuesta cierra la entrevista, también es verdad: esas respuestas ya no valen
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "agregar")
    assert res["final"] == "recomendacion" and res["cleared"] and gone(res) == res["cleared"]


def test_unchanged_step_offers_only_what_can_be_done_with_stages_and_scope(tmp_path):
    def exits(root):
        step = assisted.next_step(root, AGENTS_ROOT)
        assert step["step"] == "sin-cambio", step["step"]
        (shown,) = pasted(step["text"])                              # la línea de lo que se puede cambiar
        return {t["topic"]: t for t in step["topics"]}, next(line for line in shown.splitlines() if "Puedo: " in line)

    both = "quitar una etapa o devolver la que quité"
    # se ve completo: lo único que se puede hacer con el alcance es ver solo una parte
    root = sub(tmp_path, "completo")
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    topics, shown = exits(root)
    assert (topics["alcance"]["values"], topics["alcance"]["can"]) == (["parte"], "ver solo una parte")
    assert shown == ("2. Cambiamos algo. Puedo: ver solo una parte, partir de nuevo desde lo que quieres lograr o "
                     "armarla con otro equipo.")
    # se ve una parte: lo único que se puede hacer es verlo completo
    root = sub(tmp_path, "parte")
    interview(root, "saber si es seguro", alcance="parte")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    topics, shown = exits(root)
    assert (topics["alcance"]["values"], topics["alcance"]["can"]) == (["completo"], "verlo completo")
    assert "Puedo: verlo completo, partir de nuevo" in shown and "solo una parte" not in shown
    # dos etapas y ninguna quitada en esta vuelta: se puede quitar una, y no hay ninguna que devolver
    root = sub(tmp_path, "dos-etapas")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    topics, shown = exits(root)
    assert topics["quitar"]["can"] == "quitar una etapa" and "nada" not in topics["quitar"]["values"]
    assert ", quitar una etapa, ver solo una parte, " in shown and "devolver" not in shown
    # la quitó en esta vuelta y no queda ninguna: lo único que se puede es devolverla
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "mas")
    assisted.do_answer(root, AGENTS_ROOT, "quitar", "encore-extract-soul")
    topics, shown = exits(root)
    assert (topics["quitar"]["values"], topics["quitar"]["can"]) == (["nada"], "devolver la que quité")
    assert "devolver la que quité, " in shown and "quitar una etapa" not in shown
    # el ayudante, caso por caso: quitar, devolver, las dos cosas o nada
    can = assisted._remove_can
    assert can(["encore-scout"]) == can(["encore-scout", "nada"]) == can(["encore-scout"], "nada") == "quitar una etapa"
    assert can(["nada"], "encore-scout") == "devolver la que quité"
    assert can(["encore-scout", "nada"], "encore-extract-soul") == both == assisted.FOLLOWUP_CAN["quitar"]
    assert can([]) == can(["nada"]) == can(["nada"], "nada") == ""
    assert assisted._SCOPE_CAN == {"completo": "verlo completo", "parte": "ver solo una parte"}
    assert "alcance" not in assisted.FOLLOWUP_CAN                    # ya no hay un texto fijo para el alcance


def test_stopped_step_says_the_two_ways_forward(tmp_path):
    ways = ("Hay dos caminos: resolver lo que falta y seguir desde donde quedó, o dejar la ruta aquí. Lo que ya se "
            "hizo no se pierde. ¿Qué prefieres?")
    # detenida con la etapa en curso
    root = sub(tmp_path, "en-curso")
    accepted(root, "saber si es seguro")
    start(root)
    close(root, deliver(root, "encore-sereno", [], status="blocked", open_questions=["¿cuál carpeta se usa?"]))
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "detenida"
    assert pasted(step["text"]) == [f"La etapa 1 (El Sereno) quedó detenida: ¿cuál carpeta se usa?\n{ways}"]
    # detenida antes de empezar
    stuck = sub(tmp_path, "sin-empezar")
    not_started = {"at": ago(30), "status": "no-empezo", "handoff": None, "why": "falló la preparación"}
    write_route(stuck, "aceptada", mode="seguidas", stages=[dict(agent="encore-scout", alias="El Sapo",
                                                                 status="pendiente", stopped=not_started)])
    step = assisted.next_step(stuck, AGENTS_ROOT)
    assert pasted(step["text"]) == [f"La etapa 1 (El Sapo) no pudo empezar: falló la preparación.\n{ways}"]
    plain(pasted(step["text"]))


@pytest.mark.skipif(os.name == "nt", reason="en Windows un nombre de archivo siempre se puede escribir en UTF-8")
def test_file_name_that_is_not_utf8_stops_the_route_in_plain_words(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    odd = os.fsencode(str(root / "src" / "cobros")) + b"/caf\xe9.py"       # «café.py» en latin-1, no en UTF-8
    try:
        with open(odd, "wb") as fh:
            fh.write(b"x = 1\n")
    except OSError:
        pytest.skip("este disco no deja crear un nombre de archivo que no sea UTF-8")
    accepted(root, "saber si es seguro")
    out, err = said(capsys, root, "start", code=1)
    says = ("hay un archivo cuyo nombre tiene letras que EncoreLab no puede leer, en la carpeta src/cobros. Cámbiale "
            "el nombre o sácalo de la carpeta")
    assert out.splitlines()[0] == f"RUTA DETENIDA antes de empezar la etapa 1 de 1 (El Sereno): {says}"
    for technical in ("codec", "surrogate", "utf-8", "Traceback", "\\udc", "«facts»"):
        assert technical not in out + err, technical
    route = assisted.load(root)
    assert route["stages"][0]["stopped"]["why"] == says and route["status"] == "aceptada"
    (shown,) = pasted(assisted.next_step(root, AGENTS_ROOT)["text"])
    assert shown.splitlines()[0] == f"La etapa 1 (El Sereno) no pudo empezar: {says}."
    plain([shown, assisted.status_view(root, AGENTS_ROOT)["text"]])
    # una carpeta con ese nombre, en la carpeta principal: se dice que es una carpeta, y dónde está
    os.remove(odd)
    folder = os.fsencode(str(root)) + b"/a\xf1o"
    os.mkdir(folder)
    with open(folder + b"/datos.py", "wb") as fh:
        fh.write(b"x = 1\n")
    res = start(root)
    assert res["stopped"] and res["why"] == (
        "hay una carpeta cuyo nombre tiene letras que EncoreLab no puede leer, en la carpeta principal del proyecto. "
        "Cámbiale el nombre o sácala de la carpeta")
    # resuelto, la etapa empieza
    os.remove(folder + b"/datos.py")
    os.rmdir(folder)
    assert start(root)["ok"]


def test_slash_command_is_said_with_its_codex_form(tmp_path):
    both = "/encorelab medida (en Codex, $encorelab medida)"
    # los textos fijos llevan una marca, y cada paso la llena con la forma del asistente del proyecto (B6)
    marked = [assisted.QUESTIONS["copiar"]["text"], assisted.NO_ROUTE_TEXT["faltan-archivos"],
              assisted.NO_ROUTE_TEXT["sin-base"]]
    for text in marked:
        assert text.count(assisted.SLASH_MARK) == 1 and "encorelab medida" not in text, text
    assert "Cuando los copies, escribe {medida} y partimos de nuevo." in marked[0]
    assert "Cópialos aquí y escribe {medida}: partimos de nuevo." in marked[1]
    assert marked[2].endswith("déjalo en {salida}/inputs/db/ y escribe {medida}.")
    # sin saber cuál es el asistente del proyecto: las dos formas, como antes
    unknown = sub(tmp_path, "sin-ruta")
    assert assisted.primary_of(unknown) is None and assisted.slash_route(unknown) == assisted.slash_route() == both
    texts = [assisted.render_about(), assisted.status_view(unknown, AGENTS_ROOT)["text"]]
    for text in texts:
        assert text.count("/encorelab medida") == text.count(both) == 1, text
    assert f"  Cómo empezar: escribe {both} en tu asistente." in texts[0].splitlines()
    assert f"Para armar una, escribe {both} en tu asistente (Claude Code, Codex o Gemini)." in texts[1]
    # y tal como le llega a la persona: en la pregunta y en el desenlace, con la marca ya llena
    root = sub(tmp_path, "fuera", code=False)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "mejorar el sistema de la bodega")
    step = assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")["next"]
    assert both in pasted(step["text"])[0] and assisted.SLASH_MARK not in step["text"]
    step = assisted.do_answer(root, AGENTS_ROOT, "copiar", "esperar")["next"]
    assert step["step"] == "sin-ruta" and both in pasted(step["text"])[0] and assisted.SLASH_MARK not in step["text"]
    assert assisted.SLASH_MARK not in json.dumps(assisted.load(root), ensure_ascii=False)       # ni en lo que se guarda


# ---- grupo C: el hook, la copia para leer y dos ramas que no tenían prueba
@pytest.mark.skipif(os.sep == "\\", reason="en Windows la barra invertida separa carpetas: ahí vale docs/salida")
def test_hook_sees_a_stopped_stage_in_an_output_folder_with_a_backslash(tmp_path, capsys):
    name = "docs\\salida"
    root = tmp_path / "proyecto"
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios)\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--output", name) == 0
    capsys.readouterr()
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    start(root)
    push = cp.STOP_ROUTE.format(n=1, total=2)
    state = StateMachine(root).state
    governs = cp.route_governs(root, state)
    assert cp.stop_reason({}, root) == push and cp.route_landed(state, root, governs) is False
    # el agente deja el handoff detenido donde lo manda el encargo: la carpeta con la barra en el nombre
    handoff = deliver(root, "encore-scout", [], status="blocked", open_questions=["¿cuál carpeta se usa?"])
    assert handoff.parent == root / name / "handoffs" and not (root / "docs").exists()
    assert cp.route_landed(state, root, governs) is True and cp.stop_reason({}, root) is None
    out = run_hook(root, {}, "stop")                                 # y el hook suelto, sin el paquete: no empuja
    assert out.returncode == 0 and out.stdout == "", out.stderr
    # uno de antes de que la etapa empezara no cuenta, igual que en la otra carpeta
    old(handoff, 3600)
    assert cp.route_landed(state, root, governs) is False and cp.stop_reason({}, root) == push
    out = run_hook(root, {}, "stop")
    assert out.returncode == 0 and json.loads(out.stdout)["reason"] == push
    # la carpeta escrita con la barra normal sigue contando, como antes
    handoff.unlink()
    write_json(root / "docs" / "salida" / "handoffs" / "001-encore-scout.json",
               {"agent": "encore-scout", "phase": "assisted", "status": "partial"})
    assert cp.route_landed(state, root, governs) is True and cp.stop_reason({}, root) is None
    # y nunca lanza, diga lo que diga el estado sobre la carpeta de salida
    for odd in (None, 5, "", "/", "a\x00b", "\\", ["docs"], name + "/"):
        assert cp.route_landed({"output_folder": odd}, root, dict(governs)) in (True, False), odd
    assert cp.route_landed({"output_folder": "a\x00b"}, root, dict(governs)) is False
    assert cp.route_landed({"output_folder": name + "/"}, root, dict(governs)) is True


def test_every_question_has_its_own_name_in_the_log_and_in_the_step():
    ids = assisted._all_ids()
    names, shared = assisted.LOG_WORDS, assisted.QUESTION_WORDS
    assert sorted(names) == sorted(shared) == sorted(ids)
    assert len(set(names.values())) == len(names)                    # ninguna comparte nombre con otra
    twins = {"tienes-aqui": "tienes", "alcance-parte": "alcance", "no-tocar-cuales": "limites", "exito-texto": "exito"}
    for qid, first in twins.items():                                 # las cuatro que lo compartían, y con quién
        assert shared[qid] == shared[first] == names[first] != names[qid], qid
    assert {q for q in ids if names[q] != shared[q]} == set(twins)   # las demás se llaman como siempre
    for qid, words in names.items():
        assert words == words.strip() and words[0].islower() and not words.endswith("."), qid
        assert "kernel" not in words and "-" not in words and "_" not in words and " · " not in words, qid
    plain(list(names.values()))


def test_readable_log_tells_twin_questions_apart_and_the_deduced_sentence_stays(tmp_path):
    root = sub(tmp_path, "seguridad")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema es seguro")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "alcance-parte", "los cobros", deduced=True)
    answer_pending(root, exito="otro")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "entendido"
    # a la persona se le dice con su valor (B9): dos preguntas del mismo tema siguen siendo una sola cosa deducida
    assert ("No te pregunté esto, lo deduje de lo que dijiste: necesitas revisar si es seguro; vemos solo esta parte: "
            "«los cobros».") in pasted(step["text"])[0].splitlines()
    assisted.do_propose(root, AGENTS_ROOT)
    log = readable_of(root)[2]
    assert log[:7] == ["se abrió la ruta", "respondiste: qué quieres lograr",
                       "respondiste: si trabajamos con el sistema de esta carpeta",
                       "anoté sin preguntarte: qué necesitas",        # lo dedujo EncoreLab del objetivo
                       "anoté sin preguntarte: el alcance", "anoté sin preguntarte: qué parte vemos",
                       "respondiste: cómo saber que quedó bien"]
    assert "respondiste: tu forma de saber que quedó bien" in log and len(set(log)) == len(log)
    # lo que hay que respetar y cuáles partes no se tocan: dos líneas con dos nombres
    root = sub(tmp_path, "ordenar")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    assisted.do_propose(root, AGENTS_ROOT)
    log = readable_of(root)[2]
    at = log.index("respondiste: lo que hay que respetar")
    assert log[at + 1] == "respondiste: qué partes no se tocan" and len(set(log)) == len(log)


def test_what_encorelab_deduced_from_the_objective_leaves_its_line_in_the_log(tmp_path):
    def deduced_by_kernel(root):
        return [e for e in assisted.load(root)["events"] if e["type"] == "answer" and e.get("by") == "kernel"]

    # lo deduce EncoreLab al saber qué tiene la persona: queda anotado, con quién lo dedujo
    root = sub(tmp_path, "entender")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    assert deduced_by_kernel(root) == []                             # todavía no sabe qué tiene: no deduce nada
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)
    route = assisted.load(root)
    found = assisted.answer_of(route, "necesitas")
    assert (found["value"], found["source"], found["from"], found["by"]) == ("entender", "deducida", "objetivo", "kernel")
    (event,) = deduced_by_kernel(root)
    assert {k: v for k, v in event.items() if k != "at"} == {"type": "answer", "id": "necesitas", "source": "deducida",
                                                              "by": "kernel"}
    assert [e.get("id") for e in route["events"] if e["type"] == "answer"] == ["objetivo", "tienes", "necesitas"]
    assert assisted._event_words(event) == "anoté sin preguntarte: qué necesitas"
    # las respuestas que siguen no lo anotan de nuevo
    answer_pending(root, limites="nada")
    assert len(deduced_by_kernel(root)) == 1
    # si la persona cambia el objetivo y EncoreLab deduce otra cosa, esa también queda
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema es seguro")
    assert assisted.answer_of(assisted.load(root), "tienes") is None and len(deduced_by_kernel(root)) == 1
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)    # lo deducido se fue con el objetivo
    route = assisted.load(root)
    assert assisted.value_of(route, "necesitas") == "seguridad" and len(deduced_by_kernel(root)) == 2
    # lo que responde la persona no es una deducción: ninguna línea de más
    root = sub(tmp_path, "neutral")
    interview(root, NEUTRAL, necesitas="seguridad")
    assert deduced_by_kernel(root) == []
    assisted.do_propose(root, AGENTS_ROOT)
    assert "anoté sin preguntarte: qué necesitas" not in readable_of(root)[2]
    # y lo que sale de una regla (ordenar la idea mientras copias los archivos) ya lo dijo la persona: tampoco
    root = sub(tmp_path, "fuera", code=False)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "mejorar el sistema de la bodega")
    assisted.do_answer(root, AGENTS_ROOT, "tienes", "sistema-fuera")
    assisted.do_answer(root, AGENTS_ROOT, "copiar", "ordenar-idea")
    route = assisted.load(root)
    assert assisted.answer_of(route, "necesitas")["from"] == "regla" and deduced_by_kernel(root) == []


def test_delivered_column_names_each_file_once(tmp_path):
    root = sub(tmp_path, "seguridad")
    accepted(root, "saber si es seguro")
    start(root)
    twice = [SEGURIDAD, f"./{SEGURIDAD}", f"_encore_sdd//seguridad/legado.md"]     # el mismo archivo, escrito de tres formas
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True, artifacts=twice))
    (row,) = readable_of(root)[1][1:]
    assert row.endswith(f" | {SEGURIDAD} |") and row.count("legado.md") == 1
    # una tarjeta antigua, o escrita a mano, con las dos formas: lo mismo, y el orden es el de la entrega
    stage = stage_of(root)
    stage["card"]["artifacts"] = ["bug.md", "./bug.md", "fix/CHG-001.diff", "bug.md", ""]
    assert assisted._delivered(stage) == ["bug.md", "fix/CHG-001.diff"]
    assert assisted._delivered_words(stage) == "bug.md y fix/CHG-001.diff"
    assert assisted._delivered(dict(stage, status="en-curso")) == []


def test_tree_signature_never_enters_git_or_encorelab_even_named_as_the_new_version(tmp_path):
    for name in (".git", ENCORE_DIR):
        root = sub(tmp_path, f"proyecto{name.replace('.', '-')}")
        put_file(root, f"{name}/dentro.txt", "uno")
        sm = StateMachine(root)
        sm.state.update(next_folder=name)                            # un estado que la nombra como la versión nueva
        sm.save()
        signature = assisted.tree_signature(root)
        put_file(root, f"{name}/otro.txt", "dos")
        put_file(root, f"{name}/dentro.txt", "uno, cambiado")
        assert assisted.tree_signature(root) == signature, name      # lo de adentro no es código del proyecto
        put_file(root, "src/nuevo.py", "x = 1\n")
        assert assisted.tree_signature(root) != signature, name      # y el resto del proyecto sigue contando
    # la carpeta de la versión nueva de verdad sí cuenta, aunque su nombre empiece como las del kernel
    root = sub(tmp_path, "version-nueva")
    sm = StateMachine(root)
    sm.state.update(next_folder="_encore_next")
    sm.save()
    signature = assisted.tree_signature(root)
    put_file(root, "_encore_next/app.py", "x = 1\n")
    assert assisted.tree_signature(root) != signature


def test_tidy_reads_the_backslash_as_a_separator_only_on_windows(monkeypatch):
    tidy = assisted._tidy
    with monkeypatch.context() as windows:                           # como corre en Windows: la barra separa carpetas
        windows.setattr(assisted.os, "sep", "\\")
        assert tidy("docs\\salida") == "docs/salida" and tidy(".\\docs\\\\salida\\") == "docs/salida"
        assert tidy("docs\\salida/handoffs\\001.json") == "docs/salida/handoffs/001.json"
        assert tidy("docs/salida") == "docs/salida" and tidy("..\\fuera") == "../fuera"
    with monkeypatch.context() as posix:                             # en Linux y macOS es parte del nombre
        posix.setattr(assisted.os, "sep", "/")
        assert tidy("docs\\salida") == "docs\\salida" and tidy("./docs\\salida//x/") == "docs\\salida/x"
        assert tidy("..\\fuera") == "..\\fuera"


# ---- grupo D: lo que dice el plugin de Claude Code
def test_plugin_readme_says_how_to_open_the_tailored_route(tmp_path):
    line = ("Ruta a la medida: `/encorelab:encorelab medida`, para algo puntual o si no sabes qué ruta tomar. Te hace "
            "unas preguntas simples y te propone una ruta corta, de 1 a 3 etapas.")
    readme = export.PLUGIN_README
    blocks = readme.split("\n\n")
    assert blocks.count(line) == 1 and readme.count("medida") == 2   # una sola vez, y en su propio párrafo
    at = blocks.index(line)
    assert blocks[at - 1].startswith("Comandos: `/encorelab:encorelab` (entrada) · ")     # junto a cómo se empieza
    assert blocks[at + 1].startswith("El ejecutable `encorelab` queda en el PATH")
    assert "\u2014" not in readme and "\u2013" not in readme and "kernel" not in line
    plugin = export.export_plugin(tmp_path / "dist")
    assert line in (plugin / "README.md").read_text(encoding="utf-8").split("\n\n")
    assert (plugin / "skills" / "encorelab" / "SKILL.md").is_file()  # el plugin sí trae el catálogo: la ruta existe
    # el paquete de claude.ai no la trae, y su nota sigue diciéndolo igual
    note = ("- La ruta a la medida (`encorelab medida`) no viene en este paquete, porque aquí no está el catálogo de "
            "agentes:\n  usa una de las seis rutas (`$K --root <proyecto> rutas`).\n")
    skill = export.SKILL_AI                       # las instrucciones de ese paquete: locales/es/plantillas/skill_claude_ai.md
    assert skill.count(note) == 1 and "/encorelab:encorelab medida" not in skill


# ------------------------------------------------------------------ quinta corrección (contrato, 13.8)
# ---- grupo R: lo que dejó la verificación de la cuarta vuelta
NO_COMMITS = "- Git: repositorio sin commits todavía, o con un historial que no se pudo leer"


def git_init(root):
    """Deja en la carpeta un repositorio git recién creado, sin ningún commit. Sin git instalado, salta la prueba."""
    import shutil
    if not shutil.which("git"):
        pytest.skip("esta máquina no tiene git")
    done = subprocess.run(["git", "init", "-q", str(root)], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr


def test_inventory_reads_well_in_a_repository_without_commits(tmp_path, capsys):
    from encorelab.facts.scanner import build_facts
    from encorelab.render.markdown import render_inventory
    root = sub(tmp_path, "sin-commits")
    git_init(root)
    facts = build_facts(root)
    assert facts["git"] == {"commits": None, "first_commit": None, "last_commit": None, "authors": None, "head": None}
    lines = render_inventory(tmp_path / "salida", facts).read_text(encoding="utf-8").splitlines()
    assert NO_COMMITS in lines and not any("None" in line for line in lines)
    # el comando completo, que es donde se caía
    capsys.readouterr()
    assert run_cli(root, "facts") == 0
    out = capsys.readouterr()
    assert "Traceback" not in out.out + out.err
    assert NO_COMMITS in (root / INVENTARIO).read_text(encoding="utf-8").splitlines()
    # con historia, la línea de siempre; y si falta una de las dos fechas, tampoco se cae ni escribe «None»
    usual = dict(facts, git={"commits": 3, "first_commit": "2024-01-02T10:00:00+00:00",
                             "last_commit": "2024-03-04T10:00:00+00:00", "authors": 2, "head": "abc1234"})
    text = render_inventory(tmp_path / "salida", usual).read_text(encoding="utf-8")
    assert "- Git: 3 commits · 2 autores · 2024-01-02 → 2024-03-04" in text.splitlines()
    half = dict(facts, git={"commits": 3, "first_commit": None, "last_commit": None, "authors": 2, "head": None})
    assert "None" not in render_inventory(tmp_path / "salida", half).read_text(encoding="utf-8")


def test_route_starts_in_a_repository_without_commits(tmp_path, capsys):
    root = sub(tmp_path, "sin-commits")
    git_init(root)
    accepted(root, "saber si mi sistema de ventas es seguro")
    out, err = said(capsys, root, "start")
    assert "Traceback" not in out + err and out.startswith("Preparación sin IA: ")
    assert stage_of(root)["status"] == "en-curso"
    assert NO_COMMITS in (root / INVENTARIO).read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("step, module, name", [("security", "security", "run"), ("db", "db", "run"),
                                                 ("quality", "quality", "measure"), ("facts", None, None)])
def test_unexpected_error_in_the_preparation_stops_the_route_in_plain_words(tmp_path, capsys, monkeypatch, step,
                                                                            module, name):
    import importlib
    need = {"security": "saber si mi sistema de ventas es seguro", "facts": "saber si mi sistema de ventas es seguro",
            "db": NEUTRAL, "quality": NEUTRAL}[step]
    given = {"db": {"necesitas": "base-de-datos"}, "quality": {"necesitas": "probado"}}.get(step, {})
    root = sub(tmp_path, "proyecto", db=step == "db")
    accepted(root, need, **given)

    def broken(*args, **kw):
        raise TypeError("'NoneType' object is not subscriptable")

    if module is None:                                               # el inventario, que no es de este módulo
        monkeypatch.setattr("encorelab.render.markdown.render_inventory", broken)
    else:
        monkeypatch.setattr(importlib.import_module(f"encorelab.{module}"), name, broken)
    out, err = said(capsys, root, "start", code=1)
    words = assisted.PREP_WORDS[step]
    why = (f"EncoreLab tuvo un error inesperado al preparar {words}. El detalle técnico, para quien lo revise: "
           "TypeError: 'NoneType' object is not subscriptable")
    alias = stage_of(root)["alias"]
    assert out.splitlines()[0] == f"RUTA DETENIDA antes de empezar la etapa 1 de 1 ({alias}): {why}"
    assert "Traceback" not in out + err and err == ""
    route = assisted.load(root)
    assert route["status"] == "aceptada" and route["stages"][0]["stopped"]["why"] == why
    step = assisted.next_step(root, AGENTS_ROOT)
    (shown,) = pasted(step["text"])
    # vuelta 6: el mensaje técnico (en inglés) no va en lo que lee la persona; lo recibe el agente, en PARA TI
    assert shown.splitlines()[0] == (f"La etapa 1 ({alias}) no pudo empezar: EncoreLab tuvo un error inesperado al "
                                     f"preparar {words}.")
    assert "TypeError" not in shown and "detalle técnico" not in shown and "NoneType" not in shown
    assert step["text"].splitlines()[1].endswith(
        " El mensaje técnico del error no va en el bloque. Si alguien lo pide para revisarlo, es este: TypeError: "
        "'NoneType' object is not subscriptable.")
    plain([shown, assisted.status_view(root, AGENTS_ROOT)["text"]])
    # resuelto, la etapa empieza
    monkeypatch.undo()
    assert start(root)["ok"]


def test_unexpected_preparation_error_is_one_short_line(tmp_path, monkeypatch):
    from encorelab import security
    root = sub(tmp_path, "proyecto")
    route = accepted(root, "saber si mi sistema de ventas es seguro")

    def broken(*args, **kw):
        raise RuntimeError("no se pudo\nleer " + "la tabla de reglas " * 200)

    monkeypatch.setattr(security, "run", broken)
    with rejected(1, "EncoreLab tuvo un error inesperado al preparar el escaneo de seguridad.") as info:
        assisted.run_prep(root, route, route["stages"][0])
    why = info.value.message
    assert "\n" not in why and why.endswith("…") and len(why) < 320 and "RuntimeError: no se pudo leer la tabla" in why
    # lo que ya se decía en simple sigue igual: un archivo que no se puede abrir no es un error inesperado
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno")))
    with rejected(1, "la preparación «security» falló: disco lleno"):
        assisted.run_prep(root, route, route["stages"][0])


def erased_by(root, qid, value, **kw):
    """Guarda esa respuesta y devuelve `(lo que respondió answer, los ids que estaban guardados y ya no están)`."""
    before = [a["id"] for a in assisted.load(root)["interview"]["answers"]]
    res = assisted.do_answer(root, AGENTS_ROOT, qid, value, **kw)
    after = {a["id"] for a in assisted.load(root)["interview"]["answers"]}
    return res, [q for q in before if q not in after]


def says_cleared(res):
    """Los ids que nombra la frase «Dejaron de valer…» de esa respuesta (lista vacía: la frase no sale)."""
    head = "  Dejaron de valer estas respuestas, porque dependían de esta: "
    lines = [line for line in res["text"].splitlines() if line.startswith(head)]
    assert len(lines) <= 1 and res["text"].count("Dejaron de valer") == len(lines)
    return lines[0][len(head):].rstrip(".").split(", ") if lines else []


CLEARS_MODE = [      # nombre, objetivo, respuestas de la entrevista y la respuesta que deja la ruta con menos de dos etapas
    ("tienes sistema-fuera", "quiero entender qué hace mi sistema", {"limites": "nada"}, ("tienes", "sistema-fuera")),
    ("tienes-aqui no", "quiero entender qué hace mi sistema", {"limites": "nada"}, ("tienes-aqui", "no")),
    ("necesitas seguridad", NEUTRAL, {"necesitas": "ordenar", "resultado": "cambios", "limites": "nada"},
     ("necesitas", "seguridad")),
    ("resultado informe", NEUTRAL, {"necesitas": "ordenar", "resultado": "cambios", "limites": "nada"},
     ("resultado", "informe")),
]


@pytest.mark.parametrize("name, objetivo, respuestas, again", CLEARS_MODE, ids=[c[0] for c in CLEARS_MODE])
def test_answer_names_the_mode_when_it_stops_counting(tmp_path, capsys, name, objetivo, respuestas, again):
    root = sub(tmp_path, "proyecto")
    route = interview(root, objetivo, **respuestas)
    assert assisted.value_of(route, "modo") == "por-etapas"          # dos etapas: la persona eligió cómo recorrerlas
    res, gone = erased_by(root, *again)
    assert "modo" in gone and assisted.answer_of(assisted.load(root), "modo") is None
    assert res["cleared"] == gone == says_cleared(res) and res["cleared"][-1] == "modo"
    # y por la terminal, con --json: el dato trae lo mismo que la frase
    other = sub(tmp_path, "terminal")
    interview(other, objetivo, **respuestas)
    told_now = told(capsys, other, "answer", *again)
    assert told_now["cleared"] == gone == says_cleared(told_now)


def test_cleared_is_everything_the_answer_erased_from_the_route_file(tmp_path):
    # segunda vuelta: acortar la ruta la deja en una etapa, y cómo recorrerla deja de valer
    root = sub(tmp_path, "tamano")
    interview(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    res, gone = erased_by(root, "tamano", "mas")
    assert stages_now(root) == ["encore-extract-soul"]
    assert res["cleared"] == gone == says_cleared(res) == ["modo"]
    # «entendiste mal»: se parte de nuevo, y se nombra todo lo que se borró
    root = sub(tmp_path, "objetivo-mal")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="no-tocar")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    route = answer_pending(root, objetivo_mal="no")
    # con un id que el programa no conoce (un archivo escrito a mano): no rompe el orden, va al final
    route["interview"]["answers"].append(dict(assisted.answer_of(route, "exito"), id="inventada"))
    write_json(route_file(root), route)
    res, gone = erased_by(root, "objetivo-mal", "si")
    assert res["cleared"] == says_cleared(res) and sorted(res["cleared"]) == sorted(gone)
    # `modo` no: la persona lo firmó y cambiar el objetivo no lo anula (A2)
    assert res["cleared"] == ["objetivo", "necesitas", "resultado", "alcance", "limites", "no-tocar-cuales", "exito",
                              "inventada"]
    assert assisted.value_of(assisted.load(root), "modo") == "por-etapas"
    assert res["next"]["question"]["id"] == "objetivo"
    # una respuesta que no borra nada no dice nada, tampoco en la segunda vuelta
    root = sub(tmp_path, "nada")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    res, gone = erased_by(root, "tamano", "bien")
    assert res["cleared"] == gone == says_cleared(res) == []


def posix_shells():
    """Las terminales POSIX de esta máquina donde se prueba un comando copiado tal cual. En Windows, ninguna."""
    import shutil
    if os.name == "nt":
        return []
    return [path for path in (shutil.which("sh"), shutil.which("bash")) if path]


NAMES_FOR_A_COMMAND = [      # nombre de archivo -> cómo va en el comando
    ("_encore_sdd/handoffs/x.json", "_encore_sdd/handoffs/x.json"),                  # sin signos: suelto
    ("mi salida/handoffs/x.json", '"mi salida/handoffs/x.json"'),                    # caso simple: comillas dobles
    ("docs\\salida/handoffs/x.json", '"docs\\salida/handoffs/x.json"'),
    ("la d'Ana/x.json", '"la d\'Ana/x.json"'), ("a;b&c|d(e)*?~#<>/x.json", '"a;b&c|d(e)*?~#<>/x.json"'),
    ("sal$ida/handoffs/x.json", "'sal$ida/handoffs/x.json'"),                        # lo que las dobles no protegen
    ("sal`ida`/x.json", "'sal`ida`/x.json'"), ('sal"ida/x.json', "'sal\"ida/x.json'"),
    ("sal!ida/x.json", "'sal!ida/x.json'"), ("a\\\\b/x.json", "'a\\\\b/x.json'"), ("fin\\", "'fin\\'"),
    ("$(touch pwned)/d'Ana `x` \"y\"/x.json", "'$(touch pwned)/d'\\''Ana `x` \"y\"/x.json'"),
]


def test_command_word_survives_a_real_shell(tmp_path):
    shells = posix_shells()
    for name, word in NAMES_FOR_A_COMMAND:
        assert assisted._command_word(name) == word, name
        for shell in shells:                                         # la terminal devuelve el nombre letra por letra
            got = subprocess.run([shell, "-c", f"printf %s {word}"], capture_output=True, cwd=tmp_path)
            assert (got.returncode, got.stdout, got.stderr) == (0, name.encode("utf-8"), b""), (shell, name)
    assert not (tmp_path / "pwned").exists()                         # nada de lo que traía el nombre se ejecutó


@pytest.mark.parametrize("folder", ["sal$ida", "sal`ida", 'sal"ida', "mi salida", "$(id) d'Ana"],
                         ids=["dolar", "acento-grave", "comillas", "espacio", "todo-junto"])
def test_dictated_close_command_runs_as_copied_in_a_posix_shell(tmp_path, folder):
    shells = posix_shells()
    if not shells:
        pytest.skip("el comando se copia a una terminal POSIX: en Windows no se prueba")
    root = tmp_path / "proyecto"
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios)\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--output", folder) == 0
    route = accepted(root, "saber si mi sistema de ventas es seguro")
    brief = start(root)["brief"]
    name = assisted.handoff_name(route, route["stages"][0], folder)
    assert name == f"{folder}/handoffs/ruta-01-etapa-1-encore-sereno.json"
    (line,) = lines_of(brief, "CIERRE")
    said, command = line.split(", y ciérralo con: ")
    assert said.startswith(f"escribe el handoff en {name} con ")     # el archivo, tal cual; el comando, protegido
    assert command == f"encorelab medida close --handoff {assisted._command_word(name)}"
    made = deliver(root, "encore-sereno", [f"{folder}/seguridad/legado.md"], claims=True)
    os.replace(made, root / name)
    # un `encorelab` de verdad en el PATH, y el comando pegado tal cual, sin tocarle una letra
    tools = tmp_path / "bin"
    tools.mkdir()
    exe = tools / "encorelab"
    exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m encorelab "$@"\n', encoding="utf-8")
    exe.chmod(0o755)
    env = dict(os.environ, PATH=f"{tools}{os.pathsep}{os.environ.get('PATH', '')}", PYTHONPATH=str(ROOT),
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    done = subprocess.run([shells[-1], "-c", command], cwd=root, env=env, capture_output=True, text=True,
                          encoding="utf-8")
    assert done.returncode == 0, (command, done.stdout, done.stderr)
    assert done.stdout.startswith("✓ etapa 1 de 1 cerrada: El Sereno\n")
    assert stage_of(root)["status"] == "hecha" and stage_of(root)["handoff"] == name


def test_stage_summary_and_card_name_once_a_file_listed_twice(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    twice = [SEGURIDAD, f"./{SEGURIDAD}", str(root / SEGURIDAD), "_encore_sdd//seguridad/legado.md"]
    told_now = told(capsys, root, "close", "--handoff", str(deliver(root, "encore-sereno", twice, claims=True)))
    card = stage_of(root)["card"]
    assert card["artifacts"] == [SEGURIDAD]                          # el dato de la tarjeta: una sola vez
    assert assisted.shape_problems(assisted.load(root)) == []
    summary = assisted.render_stage_summary(root, assisted.load(root), stage_of(root))
    assert f"Entregó: {SEGURIDAD}" in summary.splitlines() and summary.count(SEGURIDAD) == 1
    assert told_now["next"]["text"].count(SEGURIDAD) == 1            # y en lo que se le pega al terminar la ruta
    # una tarjeta guardada antes de este cambio, con el archivo repetido: el resumen lo nombra una vez y cuenta bien
    route = assisted.load(root)
    files = [f"_encore_sdd/datos/{n}.md" for n in range(1, 8)]
    route["stages"][0]["card"]["artifacts"] = [files[0], f"./{files[0]}", *files[1:], f"{files[6]}/"]
    line = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2]
    assert line == "Entregó, en _encore_sdd/datos/: 1.md, 2.md, 3.md, 4.md, 5.md, 6.md y 1 más"       # B3: la carpeta, una vez
    route["stages"][0]["card"]["artifacts"] = [files[0], f"./{files[0]}"]
    assert assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2] == f"Entregó: {files[0]}"
    assert assisted._delivered(route["stages"][0]) == [files[0]]     # la misma regla que la columna «Qué entregó»


def seeded_twice(root, first, second, now):
    """Una ruta en curso, escrita a mano, donde dos etapas sembraron la misma clave del mismo agente.

    ``first`` y ``second`` son lo que cada etapa encontró al sembrar (`existed`, `value`), y ``now`` es lo que
    `state.json` trae hoy para ese agente. Devuelve la ruta.
    """
    def stage(agent, status, was):
        seeds = [{"agent": "encore-archaeologist", "key": "modules_pending", **was}]
        return {"agent": agent, "status": status, "before": {"forward": False, "files": {}, "seeds": seeds}}

    sm = StateMachine(root)
    sm.state.setdefault("checkpoints", {})["encore-archaeologist"] = dict(now, updated_at=ago())
    sm.save()
    route = write_route(root, "en-curso", stages=[stage("encore-archaeologist", "hecha", first),
                                                  stage("encore-detective", "en-curso", second)])
    assert assisted.shape_problems(assisted.load(root)) == []
    return route


def test_unseed_goes_from_the_last_stage_to_the_first_and_the_oldest_value_wins(tmp_path):
    key = "modules_pending"
    # las dos etapas encontraron un valor: queda el que había antes de la primera, que es el más antiguo
    root = sub(tmp_path, "dos-valores")
    route = seeded_twice(root, {"existed": True, "value": "lo de antes de la ruta"},
                         {"existed": True, "value": "lo que sembró la etapa 1"}, {key: "lo que sembró la etapa 2"})
    assisted.unseed(root, route)
    assert marks_of(root)["encore-archaeologist"] == {key: "lo de antes de la ruta"}
    # la primera etapa no encontró la clave y la segunda sí (la que sembró la primera): la clave vuelve a no estar,
    # y lo que el agente anotó por su cuenta sigue ahí
    root = sub(tmp_path, "no-existia")
    route = seeded_twice(root, {"existed": False, "value": None},
                         {"existed": True, "value": "lo que sembró la etapa 1"},
                         {key: "lo que sembró la etapa 2", "nota": "la anotó el agente"})
    assisted.unseed(root, route)
    assert marks_of(root)["encore-archaeologist"] == {"nota": "la anotó el agente"}
    # lo mismo cuando la ruta se deja de verdad: el orden es el de `unseed`, no otro
    root = sub(tmp_path, "se-deja")
    seeded_twice(root, {"existed": True, "value": "lo de antes de la ruta"},
                 {"existed": True, "value": "lo que sembró la etapa 1"}, {key: "lo que sembró la etapa 2"})
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert marks_of(root)["encore-archaeologist"] == {key: "lo de antes de la ruta"}
    # dentro de una etapa también: si una ficha sembrara dos veces la misma clave, vale lo que había antes de la primera
    root = sub(tmp_path, "misma-etapa")
    route = seeded_twice(root, {"existed": True, "value": "lo de antes de la ruta"},
                         {"existed": True, "value": "no importa"}, {key: "lo último"})
    route["stages"][1]["before"]["seeds"] = []
    route["stages"][0]["before"]["seeds"].append({"agent": "encore-archaeologist", "key": key, "existed": True,
                                                  "value": "lo que puso la primera siembra"})
    assisted.unseed(root, route)
    assert marks_of(root)["encore-archaeologist"] == {key: "lo de antes de la ruta"}


@pytest.mark.parametrize("status", cp.ROUTE_BLOCKING)
def test_an_open_route_with_every_stage_done_is_damaged_for_everyone(tmp_path, capsys, status):
    root = sub(tmp_path, "proyecto")
    done = [dict(agent="encore-scout", alias="El Sapo", status="hecha"),
            dict(agent="encore-extract-soul", alias="El que saca la esencia", status="hecha")]
    route = write_route(root, status, stages=done)
    assert assisted.shape_problems(route) == ["stages"]
    with pytest.raises(assisted.DamagedRoute):
        assisted.load(root)
    damaged = f"Ruta a la medida: {assisted.M_ROTA}"
    # los tres dicen lo mismo: `status`, `resume` y `next`
    view = told(capsys, root, "status")
    assert (view["damaged"], view["step"], view["route"], view["status"]) == (True, None, None, None)
    out, _ = said(capsys, root)
    assert out.splitlines()[0] == damaged
    shown = resume(capsys, root)
    assert damaged in shown.splitlines() and "None" not in shown and "Vas en la etapa" not in shown
    info = assisted.resume_info(root, StateMachine(root).state)
    assert (info["open"], info["label"], info["lines"]) == (False, "dañada", [damaged])
    out, err = said(capsys, root, "next", code=1)
    assert err == f"✗ {assisted.M_ROTA}\n" and out == ""
    for action in (lambda: assisted.do_start(root, AGENTS_ROOT), lambda: assisted.do_check(root, AGENTS_ROOT),
                   lambda: assisted.do_mode(root, AGENTS_ROOT, None, None, None)):
        with rejected(1, "está dañado y no se puede leer"):
            action()
    assert cp.route_state(root)["status"] == status                  # el hook sigue leyendo con tolerancia
    # con una etapa todavía por hacer, o en curso, la misma ruta está entera
    for last in ("pendiente", "en-curso"):
        whole = write_route(root, status, stages=[done[0], dict(done[1], status=last)])
        assert assisted.shape_problems(whole) == [] and assisted.load(root)["status"] == status
    # una ruta terminada o dejada con todas sus etapas hechas es lo normal
    for over in ("terminada", "abandonada"):
        assert assisted.shape_problems(write_route(root, over, stages=done, outcome="ruta")) == []
    # y la salida es la de todo archivo dañado: se guarda aparte y el proyecto queda libre
    write_route(root, status, stages=done)
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert (res["ok"], res["status"]) == (True, None) and not route_file(root).exists()
    assert [p.name for p in (root / ENCORE_DIR / "assisted").iterdir()] == ["01.roto.json"]


def progress_of(root):
    """`resume.json` → `progress`: el avance a mitad de trabajo que `encorelab resume` muestra como «en curso»."""
    try:
        data = json.loads((root / ENCORE_DIR / "resume.json").read_text(encoding="utf-8"))
    except OSError:
        return {}
    return data.get("progress") or {}


def progress_lines(capsys, root):
    return [line for line in resume(capsys, root).splitlines() if line.startswith("Avance en curso: ")]


def leave(root):
    return assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")


@pytest.mark.parametrize("ends", ["termina", "se-deja"])
def test_progress_from_before_the_route_comes_back_when_it_ends_or_is_left(tmp_path, capsys, ends):
    root = sub(tmp_path, "proyecto")
    # antes de la ruta: avance de quien después será agente de la ruta, y de otro que no tiene que ver
    assert run_cli(root, "state", "checkpoint", "encore-sereno", "progress=3/7") == 0
    assert run_cli(root, "state", "checkpoint", "encore-dba", "tables_done=ventas") == 0
    was, lines = progress_of(root), progress_lines(capsys, root)
    assert lines == ["Avance en curso: encore-sereno → progress=3/7 (no repitas lo ya hecho)",
                     "Avance en curso: encore-dba → tables_done=ventas (no repitas lo ya hecho)"]
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    # la etapa guardó lo que había, y el agente anota avance nuevo mientras trabaja
    stage = stage_of(root)
    assert stage["before"]["progress"] == [{"agent": "encore-sereno", "existed": True, "value": was["encore-sereno"]}]
    assert assisted.shape_problems(assisted.load(root)) == []
    assert run_cli(root, "state", "checkpoint", "encore-sereno", "hallazgos=2") == 0
    assert "hallazgos" in progress_of(root)["encore-sereno"] and "progress" not in progress_of(root)["encore-sereno"]
    if ends == "termina":
        assert close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))["finished"]
    else:
        leave(root)
    # después de la ruta, `resume` muestra de ese agente lo mismo que si la ruta no hubiera existido
    assert progress_of(root) == was
    assert progress_lines(capsys, root) == lines
    assert json.loads(resume(capsys, root, "--json"))["progress"] == was


def test_progress_born_during_the_route_does_not_stay_and_seeds_do_not_count_as_progress(tmp_path, capsys):
    # El Viejo tenía avance antes de la ruta; la ruta le siembra su cola (eso también anota avance) y se deja
    root = sub(tmp_path, "con-siembra")
    assert run_cli(root, "state", "checkpoint", "encore-archaeologist", "modules_done=src/ventas") == 0
    was, lines = progress_of(root), progress_lines(capsys, root)
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    close_scout(root)
    assert set(progress_of(root)) == {"encore-archaeologist"}        # el del Sapo, sin avance antes, todavía no nació
    start(root)
    assert progress_of(root)["encore-archaeologist"] != was["encore-archaeologist"]      # lo pisó la siembra
    assert [row["existed"] for row in stage_of(root, 2)["before"]["progress"]] == [True]
    assert stage_of(root, 1)["before"]["progress"] == [{"agent": "encore-scout", "existed": False, "value": None}]
    assert run_cli(root, "state", "checkpoint", "encore-scout", "leido=todo") == 0       # nace durante la ruta
    leave(root)
    assert progress_of(root) == was and progress_lines(capsys, root) == lines
    # el equipo de ideas conduce a otros cinco: el avance de cada uno también se guarda y se repone
    root = sub(tmp_path, "equipo", code=False)
    assert run_cli(root, "state", "checkpoint", "encore-framer", "marco=listo") == 0
    was = progress_of(root)
    accepted(root, "tengo una idea y quiero aclararla", tienes="idea")
    start(root)
    rows = stage_of(root)["before"]["progress"]
    assert [row["agent"] for row in rows] == ["encore-brainstorm", *assisted.FICHAS["encore-brainstorm"]["includes"]]
    assert [row["existed"] for row in rows] == [False, True, False, False, False, False]
    for agent in ("encore-brainstorm", "encore-framer", "encore-arbiter"):
        assert run_cli(root, "state", "checkpoint", agent, "ronda=2") == 0
    leave(root)
    assert progress_of(root) == was


def test_progress_of_a_stage_that_never_started_is_not_touched(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    assert run_cli(root, "state", "checkpoint", "encore-extract-soul", "paginas=2") == 0     # de la etapa 2, sin empezar
    assert run_cli(root, "state", "checkpoint", "encore-scout", "leido=nada") == 0           # de la etapa 1, sin empezar
    was = progress_of(root)
    leave(root)                                                      # aceptada y sin ninguna etapa empezada
    assert progress_of(root) == was and len(progress_lines(capsys, root)) == 2
    # con la etapa 1 hecha y la 2 sin empezar: lo de la 1 se repone, lo de la 2 queda como está
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    close_scout(root)
    assert run_cli(root, "state", "checkpoint", "encore-extract-soul", "paginas=3") == 0
    leave(root)
    now = progress_of(root)
    assert now["encore-scout"] == was["encore-scout"] and now["encore-extract-soul"]["paginas"] == "3"


def test_giving_progress_back_is_a_favour_and_old_route_files_forget_as_before(tmp_path, monkeypatch):
    from encorelab import memory
    goal = "saber si mi sistema de ventas es seguro"
    # un archivo de ruta escrito antes de este cambio (sin `before.progress`): termina y se deja sin error, y el
    # avance de sus agentes se olvida, como hacía la versión anterior
    for name, end in (("antigua-termina", security_done), ("antigua-se-deja", leave)):
        root = sub(tmp_path, name)
        assert run_cli(root, "state", "checkpoint", "encore-sereno", "progress=3/7") == 0
        assert run_cli(root, "state", "checkpoint", "encore-dba", "tables_done=ventas") == 0
        accepted(root, goal)
        start(root)
        route = assisted.load(root)
        del route["stages"][0]["before"]["progress"]
        write_json(route_file(root), route)
        assert assisted.shape_problems(assisted.load(root)) == []
        if end is leave:
            leave(root)
        else:
            assert close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))["finished"]
        assert assisted.load(root)["status"] in ("terminada", "abandonada")
        assert set(progress_of(root)) == {"encore-dba"}
    # `resume.json` que no se puede leer, que no es un objeto o que no se puede escribir: la ruta termina igual
    for name, text in (("cortado", "{ esto no es JSON"), ("lista", "[1, 2]"), ("avance-raro", '{"progress": [1]}')):
        root = sub(tmp_path, name)
        assert run_cli(root, "state", "checkpoint", "encore-sereno", "progress=3/7") == 0
        accepted(root, goal)
        start(root)
        (root / ENCORE_DIR / "resume.json").write_text(text, encoding="utf-8")
        assert security_done_running(root)["finished"], name
    root = sub(tmp_path, "sin-permiso")
    assert run_cli(root, "state", "checkpoint", "encore-sereno", "progress=3/7") == 0
    accepted(root, goal)
    start(root)

    def refuse(*args, **kw):
        raise PermissionError("no se puede escribir")

    monkeypatch.setattr(memory, "_update_resume", refuse)
    assert security_done_running(root)["finished"]
    monkeypatch.undo()
    # una fila escrita a mano con un valor que no es un avance: no rompe `resume`, ese agente queda sin avance
    root = sub(tmp_path, "a-mano")
    accepted(root, goal)
    start(root)
    route = assisted.load(root)
    route["stages"][0]["before"]["progress"] = [{"agent": "encore-sereno", "existed": True, "value": None}]
    write_json(route_file(root), route)
    assert assisted.shape_problems(assisted.load(root)) == []
    assert run_cli(root, "state", "checkpoint", "encore-sereno", "hallazgos=2") == 0
    leave(root)
    assert progress_of(root) == {} and run_cli(root, "resume") == 0
    # y la forma se revisa al leer: una fila que no es una fila es un archivo dañado, no un error del programa
    for bad in ("nada", [7], [{"agent": "encore-sereno"}], [{"agent": 7, "existed": True, "value": {}}],
                [{"agent": "encore-sereno", "existed": True, "value": "3/7"}]):
        route["stages"][0]["before"]["progress"] = bad
        assert assisted.shape_problems(route), bad


def security_done_running(root):
    """Cierra la etapa de seguridad que ya está en curso. Devuelve lo que respondió el cierre."""
    return close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))


# ---- grupo P: lo que pidió el diseño de las instrucciones del agente que conduce la ruta
STOPPED_YOU = ("PARA TI: la ruta quedó detenida y lo que sigue lo decide la persona, también cuando las etapas iban "
               "seguidas. Muéstrale esto (si el motivo es un mensaje técnico, dilo en simple) y termina el turno: no "
               "elijas por ella.")
DETAIL_YOU = "El mensaje técnico del error no va en el bloque. Si alguien lo pide para revisarlo, es este:"
SCAN_FAILED = ("La etapa 1 (El Sereno) no pudo empezar: falló la revisión que EncoreLab hace antes de empezar (la que "
               "busca riesgos de seguridad conocidos).")      # K8: el paso va con las palabras de la propuesta


def labels_of(text):
    """Los rótulos de un paso, en el orden en que salen: PARA TI, PEGA ESTO, DESPUÉS, REGLA…"""
    return re.findall(r"^(PARA TI|PEGA ESTO|DESPUÉS|REGLA|OPCIONES|VALORES|TEMAS|PREGUNTAS):", text, flags=re.M)


@pytest.mark.parametrize("mode", cp.ROUTE_MODES)
def test_stopped_close_brings_the_whole_stopped_step(tmp_path, capsys, mode):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo=mode)
    start(root)
    why = "¿Cuál de las dos carpetas de ventas es la que está en uso?"
    handoff = deliver(root, "encore-scout", [], status="blocked", open_questions=[why])
    out, err = said(capsys, root, "close", "--handoff", str(handoff), code=1)       # el código no cambia
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "detenida" and err == ""
    # la primera línea de siempre y, después, el paso completo: el mismo texto que imprime `medida next`
    assert out == f"RUTA DETENIDA en la etapa 1 de 2 (El Sapo): {why}\n\n{step['text']}\n"
    assert said(capsys, root, "next")[0] == step["text"] + "\n"
    rule = ["REGLA"] if mode == "por-etapas" else []                 # detenida no se dicta la regla de «seguidas»
    assert labels_of(step["text"]) == ["PARA TI", "PEGA ESTO", "DESPUÉS", *rule]
    lines = step["text"].splitlines()
    assert lines[0] == "RUTA A LA MEDIDA · ruta detenida en la etapa 1 de 2" and lines[1] == STOPPED_YOU
    assert pasted(out) == [f"La etapa 1 (El Sapo) quedó detenida: {why}\n{assisted._STOPPED_WAYS}"]
    assert after_line(out) == ("DESPUÉS: Cuando se resuelva: encorelab medida start (retoma la etapa). Para dejar la "
                               "ruta: encorelab medida leave --by human")
    assert "Cuéntaselo" not in out and out.count("encorelab medida start") == 1     # nada dicho dos veces
    # con --json, el texto es el mismo y el paso viene además como dato
    start(root)
    told_now = told(capsys, root, "close", "--handoff", str(handoff), code=1)
    assert told_now["text"] + "\n" == out and told_now["next"]["text"] == step["text"]
    assert (told_now["code"], told_now["stopped"], told_now["step"]) == (1, True, "detenida")


def test_stopped_start_brings_the_whole_stopped_step(tmp_path, capsys, monkeypatch):
    from encorelab import security
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno")))
    out, err = said(capsys, root, "start", code=1)
    why = "la preparación «security» falló: disco lleno"
    step = assisted.next_step(root, AGENTS_ROOT)
    assert out == f"RUTA DETENIDA antes de empezar la etapa 1 de 1 (El Sereno): {why}\n\n{step['text']}\n" and err == ""
    assert labels_of(step["text"]) == ["PARA TI", "PEGA ESTO", "DESPUÉS", "REGLA"]
    lines = step["text"].splitlines()
    assert lines[0] == "RUTA A LA MEDIDA · ruta detenida antes de la etapa 1 de 1"
    assert lines[1] == f"{STOPPED_YOU} {DETAIL_YOU} disco lleno."     # el mensaje del sistema va al agente
    assert pasted(out) == [f"{SCAN_FAILED}\n{assisted._STOPPED_WAYS}"]
    assert after_line(out) == ("DESPUÉS: Cuando se resuelva: encorelab medida start (lo intenta de nuevo). Para dejar "
                               "la ruta: encorelab medida leave --by human")
    assert "Cuéntaselo" not in out and out.count("encorelab medida start") == 1
    told_now = told(capsys, root, "start", code=1)
    assert told_now["text"] + "\n" == out and (told_now["code"], told_now["step"]) == (1, "detenida")


def outside_blocks(text):
    """Lo que un texto trae fuera de sus bloques PEGA ESTO: eso lo lee el agente, no la persona."""
    return re.sub(r"PEGA ESTO:\n<<<\n.*?\n>>>", "", text, flags=re.S)


RISK, OPEN = "La clave de la base está escrita en el código", "¿Quién puede ver los cobros?"
SOUL = assisted.FICHA_TEXT["encore-extract-soul"]["alias"]


def test_last_close_says_everything_of_the_stage_inside_the_final_block(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    assert run_cli(root, "decide", "add", "--question", "¿Reviso también las copias de respaldo?", "--chosen",
                   "sí, las reviso", "--why", "guardan los mismos datos", "--agent", "encore-sereno") == 0
    did = ("Revisé el ingreso de clientes, los cobros con tarjeta y las contraseñas guardadas en el código. " * 3).strip()
    assert 160 < len(did) < 400
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True, summary=did, risks=[RISK],
                      open_questions=[OPEN])
    out, err = said(capsys, root, "close", "--handoff", str(handoff))
    card = stage_of(root)["card"]
    (made,) = card["decisions"]
    # la tarjeta ya no va suelta: después de la primera línea viene el paso, y todo lo de la etapa va en su bloque
    assert out.startswith("✓ etapa 1 de 1 cerrada: El Sereno\n\nRUTA A LA MEDIDA · ruta terminada, falta la "
                          "confirmación\n") and err == ""
    (block,) = pasted(out)
    loose = outside_blocks(out)
    decided = "¿Reviso también las copias de respaldo? → sí, las reviso"
    for phrase in (did, SEGURIDAD, RISK, OPEN, decided):             # qué hizo, qué entregó, riesgos, abierto, decisión
        assert phrase in block and phrase not in loose and out.count(phrase) == 1, phrase
    for label in ("Hizo: ", "Entregó: ", "Etapa 1 de 1 cerrada ·", "Decidió sin preguntarte"):
        assert label not in out, label                               # las líneas de la tarjeta suelta no vuelven
    assert block.splitlines()[:5] == [
        "Ruta a la medida terminada · una etapa", "Pediste: «saber si mi sistema de ventas es seguro»",
        f"  1. El Sereno: {did}", f"     Riesgos: {RISK}.", f"     Quedó abierto: {OPEN}"]     # cada frase, con su punto
    at = block.splitlines().index("Se tomó 1 decisión sin preguntarte:")         # B1: en palabras y con quién hacía la etapa
    assert block.splitlines()[at + 1:at + 3] == [f"  · El Sereno: {decided}", ASK_ME]
    assert made not in out and "(encore-sereno)" not in out          # ni el código de la decisión ni el nombre interno
    assert said(capsys, root, "next")[0] == out.split("\n\n", 1)[1]                  # el mismo paso que dicta `next`
    # la tarjeta sigue entera en el archivo de ruta y en el JSON de `status` y de `recap`
    assert (card["summary"], card["risks"], card["open_questions"], card["artifacts"]) == (
        did, [RISK], [OPEN], [SEGURIDAD])
    assert told(capsys, root, "status")["route"]["stages"][0]["card"] == card
    capsys.readouterr()
    assert run_cli(root, "recap", "--json") == 0
    assert json.loads(capsys.readouterr().out)["assisted"]["cards"] == [card]


def test_close_answers_with_the_card_as_data(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    handoff = deliver(root, "encore-sereno", [SEGURIDAD], claims=True, risks=[RISK])
    res = told(capsys, root, "close", "--handoff", str(handoff))
    assert res["card"] == stage_of(root)["card"] and res["card"]["risks"] == [RISK]
    assert (res["finished"], res["step"]) == (True, "confirmar") and "Hizo: " not in res["text"]
    # detenida no hay tarjeta: la etapa no se cerró
    other = sub(tmp_path, "detenida")
    accepted(other, "saber si mi sistema de ventas es seguro")
    start(other)
    blocked = deliver(other, "encore-sereno", [], status="blocked", open_questions=[OPEN])
    assert told(capsys, other, "close", "--handoff", str(blocked), code=1)["card"] is None


def two_stages_done(root, first=None, second=None, mode="seguidas"):
    """La ruta de entender (El Sapo y la esencia) recorrida entera; `first` y `second` van al handoff de cada etapa."""
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo=mode)
    start(root)
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True, **(first or {})))
    start(root)
    close(root, deliver(root, "encore-extract-soul", [ESENCIA], **(second or {})))
    return assisted.load(root)


def readable_text(root):
    return (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8")


def test_final_summary_and_readable_copy_list_risks_and_open_items_under_each_stage(tmp_path):
    root = sub(tmp_path, "proyecto")
    read, wrote = "Leí el sistema completo y dejé mi lectura en el inventario.", "Escribí la esencia del sistema."
    route = two_stages_done(root, {"summary": read, "risks": ["Nadie conoce el módulo de cobros", RISK]},
                            {"summary": wrote, "open_questions": [OPEN]})
    lines = assisted.render_final(root, route).splitlines()
    assert lines[:10] == [                                           # B5: en el resumen final, uno por línea
        "Ruta a la medida terminada · 2 etapas", "Pediste: «quiero entender qué hace mi sistema»",
        f"  1. El Sapo: {read}", "     Riesgos:", "       · Nadie conoce el módulo de cobros.", f"       · {RISK}.",
        f"  2. {SOUL}: {wrote}", f"     Quedó abierto: {OPEN}",
        "Tus entregas quedaron en _encore_sdd/: inventory.md y esencia.md.", DETAIL]
    readable = readable_text(root)
    assert ("\n## Riesgos y lo que quedó abierto\n\n"
            f"- Etapa 1 (El Sapo) · Riesgos: Nadie conoce el módulo de cobros · {RISK}.\n"
            f"- Etapa 2 ({SOUL}) · Quedó abierto: {OPEN}\n\n## Bitácora\n") in readable
    # una ruta sin riesgos ni nada abierto: ni líneas con sangría ni esa sección
    calm = sub(tmp_path, "tranquilo")
    route = two_stages_done(calm)
    lines = assisted.render_final(calm, route).splitlines()
    assert [line[:5] for line in lines[2:5]] == ["  1. ", "  2. ", "Tus e"]
    assert "Riesgos" not in readable_text(calm) and "Quedó abierto" not in readable_text(calm)
    # una etapa sin cerrar no tiene tarjeta: la copia para leer de una ruta en curso tampoco la inventa
    going = sub(tmp_path, "en-curso")
    accepted(going, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    start(going)
    assert "## Riesgos" not in readable_text(going)


def test_final_summary_loses_nothing_the_last_card_had(tmp_path):
    root = sub(tmp_path, "proyecto")
    long = ("Recorrí cada módulo, anoté de qué depende y dejé dicho qué hace con palabras de negocio. " * 3).strip()
    assert 160 < len(long) < 400
    route = two_stages_done(root, {"summary": long}, {"summary": long})
    first, last = route["stages"]

    def final():
        return assisted.render_final(root, route).splitlines()

    # qué hizo: la última etapa va completa, porque su tarjeta no se mostró aparte; las anteriores, acortadas al final
    # de una oración (B4)
    brief = "Recorrí cada módulo, anoté de qué depende y dejé dicho qué hace con palabras de negocio."
    assert brief == assisted._cut_whole(long, 160) and long.startswith(brief + " ")
    assert final()[2:4] == [f"  1. El Sapo: {brief}", f"  2. {SOUL}: {long}"]
    # qué entregó: hasta tres archivos se nombran al final; si son más, cada etapa dice los suyos bajo su línea
    assert not [line for line in final() if "Entregó" in line]
    many = [f"_encore_sdd/esencia/parte-{i}.md" for i in range(1, 9)]
    last["card"]["artifacts"] = many
    lines = final()
    assert lines[2:6] == [f"  1. El Sapo: {brief}", f"     Entregó: {INVENTARIO}", f"  2. {SOUL}: {long}",
                          "     Entregó, en _encore_sdd/esencia/: parte-1.md, parte-2.md, parte-3.md, parte-4.md, "
                          "parte-5.md, parte-6.md y 2 más"]
    assert lines[-2] == DETAIL and "entregas" not in lines[-3]       # las carpetas no se repiten abajo
    last["card"]["artifacts"] = [ESENCIA]
    # resultado: uno solo se dice una vez para toda la ruta; si las etapas quedaron distinto, cada una dice el suyo
    prepared_words, applied_words = assisted._RESULT_WORDS["preparado"], assisted._RESULT_WORDS["aplicado"]
    last["result"] = last["card"]["result"] = "preparado"
    assert ("Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta que alguien "
            "los aplique. Muéstraselos a quien mantiene tu sistema.") in final()
    assert not [line for line in final() if "Resultado" in line]
    first["result"] = first["card"]["result"] = "aplicado"
    lines = final()
    assert lines[2:6] == [f"  1. El Sapo: {brief}", f"     Resultado: {applied_words}",
                          f"  2. {SOUL}: {long}", f"     Resultado: {prepared_words}"]
    assert not [line for line in lines if line.startswith("Los cambios quedaron")]
    first["result"] = first["card"]["result"] = last["result"] = last["card"]["result"] = None
    # notas: las de la última etapa van siempre; las de las anteriores, solo si la ruta se acortó (como antes)
    first["card"]["notes"], last["card"]["notes"] = ["Nota de la primera etapa."], ["Nota de la última etapa."]
    assert "Nota de la última etapa." in final() and "Nota de la primera etapa." not in final()
    route["events"].append({"at": assisted.now(), "type": "shortened", "why": "sin-oportunidades"})
    assert final().count("Nota de la última etapa.") == 1 and final().count("Nota de la primera etapa.") == 1
    # decisiones: si son más de las diez que se detallan, las demás se nombran igual (son las de la última etapa)
    for i in range(1, 13):
        assert run_cli(root, "decide", "add", "--question", f"¿Pregunta {i}?", "--chosen", f"opción {i}", "--why",
                       "es lo que pide el encargo", "--agent", "encore-extract-soul") == 0
    from encorelab import decisions
    ids = [d["id"] for d in decisions.load(root)]
    lines = final()
    at = lines.index("Se tomaron 12 decisiones sin preguntarte:")
    assert lines[at + 1] == f"  · {SOUL}: ¿Pregunta 1? → opción 1" and lines[at + 10] == f"  · {SOUL}: ¿Pregunta 10? → opción 10"
    assert lines[at + 11:at + 13] == ["  · y 2 más", ASK_ME]
    assert len(ids) == 12 and not any(i in "\n".join(lines) for i in ids)         # B1: sin códigos de decisión


def test_next_stage_step_in_seguidas_shows_the_closed_card_as_a_notice(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    step = assisted.next_step(root, AGENTS_ROOT)                     # recién aceptada: todavía no hay tarjeta
    assert step["text"].splitlines()[0] == "RUTA A LA MEDIDA · ruta aceptada, falta empezar" and not pasted(step["text"])
    start(root)
    read_inventory(root)
    handoff = deliver(root, "encore-scout", [INVENTARIO], claims=True, risks=[RISK])
    out, err = said(capsys, root, "close", "--handoff", str(handoff))
    route = assisted.load(root)
    summary = assisted.render_stage_summary(root, route, route["stages"][0])
    step = assisted.next_step(root, AGENTS_ROOT)
    assert out == f"✓ etapa 1 de 2 cerrada: El Sapo\n\n{step['text']}\n" and err == ""
    assert step["step"] == "empezar" and labels_of(step["text"]) == ["PARA TI", "PEGA ESTO", "REGLA"]
    lines = step["text"].splitlines()
    assert lines[0] == "RUTA A LA MEDIDA · sigue la etapa 2 de 2"
    assert lines[1] == NEXT_YOU                                      # B14: termina en punto y fija el orden
    assert lines[-1] == "REGLA: " + assisted.MODE_RULE["seguidas"]
    assert pasted(out) == [f"{summary}\nAhora sigue la etapa 2 de 2: {SOUL}."]
    assert RISK in summary and out.count(summary) == 1 and "Hizo: " not in outside_blocks(out)       # una sola vez
    assert (step["stage"], step["total"], step["closed"]) == (2, 2, 1)


def test_recap_of_a_finished_route_points_to_the_readable_copy(tmp_path, capsys):
    def last_line(root):
        capsys.readouterr()
        assert run_cli(root, "recap") == 0
        return capsys.readouterr().out.splitlines()[-1]

    root = sub(tmp_path, "proyecto")
    two_stages_done(root, {"risks": [RISK]})
    # `encorelab medida status` no imprime tarjetas: se nombra el archivo que sí trae lo que entregó cada etapa
    assert last_line(root) == ("Ruta a la medida · etapas hechas: 2 de 2. El detalle de la ruta: "
                               "_encore_sdd/ruta-a-la-medida.md.")
    assert "hechas: 2 de 2" not in said(capsys, root, "status")[0] and "Riesgos" not in said(capsys, root, "status")[0]
    copy = readable_text(root)
    assert f"| {INVENTARIO} |" in copy and f"| {ESENCIA} |" in copy and f"- Etapa 1 (El Sapo) · Riesgos: {RISK}" in copy
    # con otra carpeta de salida, la línea nombra esa
    other = sub(tmp_path, "otra-salida")
    sm = StateMachine(other)
    sm.state["output_folder"] = "salida"
    sm.save()
    accepted(other, "saber si mi sistema de ventas es seguro")
    start(other)
    close(other, deliver(other, "encore-sereno", ["salida/seguridad/legado.md"], claims=True))
    assert last_line(other) == "Ruta a la medida · etapas hechas: 1 de 1. El detalle de la ruta: salida/ruta-a-la-medida.md."
    # si alguien borró la copia para leer, no se manda a la persona a un archivo que no está
    (other / "salida" / "ruta-a-la-medida.md").unlink()
    assert last_line(other) == "Ruta a la medida · etapas hechas: 1 de 1."


DAMAGED_LINE = "Ruta a la medida: " + assisted.M_ROTA
UNREADABLE = {"cortado a la mitad": None, "vacío": "", "no es JSON": "{ esto no es una ruta", "una lista": "[]\n",
              "otro esquema": '{"schema": "otro/1", "status": "en-curso"}\n'}


@pytest.mark.parametrize("case", list(UNREADABLE))
def test_resume_names_a_route_file_it_cannot_read(tmp_path, capsys, case):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    whole = route_file(root).read_text(encoding="utf-8")
    content = whole[:len(whole) // 2] if UNREADABLE[case] is None else UNREADABLE[case]
    route_file(root).write_text(content, encoding="utf-8")
    # `encorelab medida` y `medida next` ya lo decían; `resume` no decía nada de la ruta
    assert said(capsys, root, "status")[0] == DAMAGED_LINE + "\n"
    assert said(capsys, root, "next", code=1)[1] == f"✗ {assisted.M_ROTA}\n"
    text = resume(capsys, root)
    assert text.splitlines().count(DAMAGED_LINE) == 1 and "▶ init" in text      # el mapa del ciclo sigue ahí
    info = json.loads(resume(capsys, root, "--json"))["assisted"]
    assert (info["open"], info["label"], info["lines"]) == (False, "dañada", [DAMAGED_LINE])
    # el hook sigue leyendo con manga ancha: para él no hay ruta, y el ciclo no se bloquea por un archivo ilegible
    state = StateMachine(root).state
    assert cp.route_state(root) is None and cp.route_governs(root, state) is None
    capsys.readouterr()
    assert run_cli(root, "state", "advance", "--force") == 0
    assert machine.ROUTE_BLOCK not in capsys.readouterr().out and StateMachine(root).phase == "preflight"
    # la salida es la de siempre, y después `resume` ya no nombra la ruta
    assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert "Ruta a la medida" not in resume(capsys, root)


def test_resume_names_a_readable_file_without_the_shape_of_a_route(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    route = two_stages_done(root)
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert resume(capsys, root).count("Ruta a la medida: terminó el ") == 1      # terminada y confirmada: se cuenta
    # terminada, pero sin la forma que el programa sabe recorrer: antes `resume` no decía nada
    route = assisted.load(root)
    write_json(route_file(root), dict(route, stages=["esto no es una etapa"]))
    assert said(capsys, root, "status")[0].splitlines()[0] == DAMAGED_LINE
    assert resume(capsys, root).splitlines().count(DAMAGED_LINE) == 1
    # sin archivo de ruta, nada
    route_file(root).unlink()
    assert "Ruta a la medida" not in resume(capsys, root)


def test_resume_says_the_pending_final_answer_before_asking_the_work_mode(tmp_path, capsys):
    from encorelab import memory
    root = sub(tmp_path, "proyecto")                                 # `setup.json` con `mode_chosen: false`
    two_stages_done(root)
    pending = "La ruta a tu medida terminó. Falta que digas si quedó bien: `encorelab medida next`."
    lines = resume(capsys, root).splitlines()
    assert lines.count(pending) == 1 and lines.count(memory.ASK_MODE) == 1       # los dos textos, sin cambios
    assert lines.index(pending) < lines.index(memory.ASK_MODE)       # primero lo que quedó pendiente de la ruta
    # las otras líneas de una ruta que no manda siguen al final, donde estaban
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    route_file(root).write_text("{ esto no es una ruta", encoding="utf-8")
    lines = resume(capsys, root).splitlines()
    assert lines.index(memory.ASK_MODE) < lines.index(DAMAGED_LINE)


OTHER_AGENTS_YOU = ("Si pide armarla con otro equipo, la secuencia la propones tú con los agentes de la lista de DESPUÉS, "
                    "y ella decide si la acepta cuando la vea como propuesta. Esa lista trae nombres internos: no se la "
                    "muestres.")


def test_unchanged_step_says_who_builds_the_sequence_with_other_agents(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)                                             # la segunda vuelta, sin cambiar nada
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["form"]) == ("sin-cambio", "igual")
    topics = [t for t in step["topics"] if t["topic"] != assisted.SAME]      # sin etapas no hay «mismas etapas»
    for form, title, first, ask in (
            ("igual", "la ruta sale igual", "Con estas respuestas la ruta sale igual a la versión 1, que la persona "
                                            "rechazó.", "qué salida elige"),
            ("sin-etapas", "no queda ninguna etapa", "Con lo que la persona quitó no queda ninguna etapa.", "qué cambia")):
        text = step["text"] if form == "igual" else assisted._unchanged_step(form, None, topics)
        lines = text.splitlines()
        assert lines[0] == f"RUTA A LA MEDIDA · {title}"
        # quién arma la secuencia con otro equipo, y que la lista de nombres internos no es para la persona
        assert lines[1] == (f"PARA TI: no llames a propose. {first} Díselo y pregúntale {ask}. No elijas por ella. "
                            f"{OTHER_AGENTS_YOU}")
        (block,) = pasted(text)
        assert "armarla con otro equipo" in block and "encore-" not in block and "--stages" not in block
        assert "agentes" not in block.replace("los agentes trabajan", "")       # «agentes», solo en la salida nueva
        after = text[text.index("\nDESPUÉS: "):]
        assert "encorelab medida propose --stages <agente,agente>" in after and assisted.STAGE_AGENTS in after


def test_unknown_part_tells_the_agent_to_choose_the_folders_with_the_inventory(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte", alcance_parte="la facturación")
    close_scout(root)
    out, err = said(capsys, root, "start", code=1)
    # quién responde: el agente, con el inventario a la vista; a la persona, solo el empate y con sus palabras
    assert out == "" and err == (
        "✗ no sé qué carpetas corresponden a «la facturación». Elígelas tú con el inventario a la vista "
        "(_encore_sdd/inventory.md) y dímelas con: encorelab medida start --units <carpeta,carpeta>. Las que hay: src, "
        "src/cobros. A la persona pregúntale solo si dos carpetas calzan igual de bien, y con sus palabras, no con "
        "nombres de carpetas.\n")
    assert (root / "_encore_sdd" / "inventory.md").is_file() and stage_of(root, 2)["status"] == "pendiente"
    assert said(capsys, root, "start", "--units", "src/cobros")[0].startswith("Preparación sin IA: ")
    # sin ninguna parte dicha (una ruta escrita a mano): la parte la dice la persona, y las carpetas las elige el agente
    with rejected(1, "falta saber qué parte analizar. Pregúntale a la persona qué parte quiere ver, con sus palabras. "
                     "Las carpetas las eliges tú con el inventario a la vista (salida/inventory.md) y me las dices con: "
                     "encorelab medida start --units <carpeta,carpeta>. Las que hay: src, src/cobros"):
        sm = StateMachine(root)
        sm.state["output_folder"] = "salida"                         # el inventario se nombra en la carpeta de salida
        sm.save()
        assisted.units_for(root, "", None)


def test_new_diff_beside_an_old_paper_is_named_as_such(tmp_path, capsys):
    # arreglar: el `fix/CHG-NNN.diff` es de esta etapa, pero el `bug.md` de su carpeta no se tocó en ella
    root = sub(tmp_path, "arreglar")
    rel = fix_stage_running(root)
    old(root / rel)
    diff = "_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff"
    put_file(root, diff, "--- a/src/cobros/pagos.py\n+++ b/src/cobros/pagos.py\n")
    handoff = deliver(root, "encore-debugger-fix", [rel])
    said_now = told(capsys, root, "check", "--handoff", str(handoff), code=1)
    stale = (f"hay un cambio propuesto nuevo ({diff}), pero el bug.md de su carpeta ({rel}) es anterior al inicio de "
             "la etapa: actualízalo en esta etapa (su estado y qué cambio propone) y vuelve a cerrar")
    assert said_now["reasons"][-1] == stale
    assert not [r for r in said_now["reasons"] if "tampoco dejó un cambio propuesto" in r]       # eso no es cierto
    with rejected(1, "cierre rechazado:", stale):
        close(root, handoff)
    bug_file(root, "status: active")                                 # el agente lo actualiza: ahora sí es de la etapa
    assert assisted.do_check(root, AGENTS_ROOT, handoff=str(handoff))["ok"] is True
    assert close(root, handoff)["result"] == "preparado"
    # ordenar: lo mismo con `transformation.md` y su `CHG-NNN.diff`
    other = tmp_path / "ordenar"
    other.mkdir()
    project(other)
    stage = write_route(other, "en-curso", stages=[
        ("encore-refactor", "hecha"), {"agent": "encore-restructure", "status": "en-curso", "kind": "cambios"}])["stages"][1]
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    paper = put_file(other, f"{folder}/transformation.md", "---\nstate: proposed\n---\n\n# Cambio\n")
    put_file(other, f"{folder}/CHG-001.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    h = {"artifacts": [f"{folder}/transformation.md"]}
    assert assisted.code_result(other, stage, h) == ("preparado", [])
    old(paper)
    assert assisted.code_result(other, stage, h) == ("preparado", [
        f"hay un cambio propuesto nuevo ({folder}/CHG-001.diff), pero el transformation.md de su carpeta "
        f"({folder}/transformation.md) es anterior al inicio de la etapa: actualízalo en esta etapa (su estado y qué "
        "cambio propone) y vuelve a cerrar"])
    # sin ningún .diff nuevo, la razón de siempre sigue siendo la cierta
    old(other / folder / "CHG-001.diff")
    assert assisted.code_result(other, stage, h) == ("preparado", [
        "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)"])


COMMAND = re.compile(r"(?<![/$\w.-])encorelab +[a-z]")              # un comando de terminal; `/encorelab …` no lo es
# vuelta 6: lo que ningún bloque trae. Un agente, el permiso y su archivo, un código de decisión suelto, un archivo de datos
INTERNAL = re.compile(r"encore-[a-z]|allowLegacyEdits|\.encorelab/|\bD-\d{3}\b|\.jsonl?\b")


def decide_now(root, agent, question="¿Sigo con lo que hay?"):
    assert run_cli(root, "decide", "add", "--question", question, "--chosen", "sí, sigo", "--why",
                   "es lo que pide el encargo", "--agent", agent) == 0


def test_no_block_for_the_person_carries_a_terminal_command(tmp_path, monkeypatch):
    from encorelab import decisions, security
    seen = {}                                                        # título del paso -> los bloques que se armaron
    build = assisted._step

    def recording(title, *parts):
        for label, text in parts:
            if label is assisted._PASTE and text:                    # 1.8: la marca interna, no el rótulo que se muestra
                seen.setdefault(re.sub(r"\d+", "N", title), []).append(text)
        return build(title, *parts)

    monkeypatch.setattr(assisted, "_step", recording)
    # las diez familias, de la primera pregunta a la confirmación; una, con segunda vuelta
    for name, kind, objetivo, respuestas in FAMILIES:
        walk(sub(tmp_path, name, **kind), objetivo, [], **respuestas)
    walk(sub(tmp_path, "otra-vuelta"), "quiero entender qué hace mi sistema", [], again={"tamano": "mas"},
         limites="nada")
    # etapas con decisiones tomadas sin preguntar, en los dos modos: el resumen de etapa, el aviso y el resumen final
    for mode in cp.ROUTE_MODES:
        root = sub(tmp_path, f"decisiones-{mode}")
        accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo=mode)
        start(root)
        decide_now(root, "encore-scout")
        read_inventory(root)
        res = close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
        report = decisions.report_path(root).relative_to(root).as_posix()
        (block,) = pasted(res["text"])
        at = block.splitlines().index("Decidió sin preguntarte:")               # B2: en palabras, sin código ni archivo
        assert block.splitlines()[at + 1] == "  · ¿Sigo con lo que hay? → sí, sigo" and report not in block
        assert "encorelab decide list" in outside_blocks(res["text"])            # el comando va en el PARA TI
        start(root)
        decide_now(root, "encore-extract-soul")
        res = close(root, deliver(root, "encore-extract-soul", [ESENCIA]))
        (block,) = pasted(res["text"])
        assert ASK_ME in block.splitlines() and report not in block and (root / report).is_file()        # B1
        assert "encorelab decide list" in outside_blocks(res["text"])
        assert 'encorelab decide review <id> --change "<lo que ella dijo>" --by human' in outside_blocks(res["text"])
    # sin decisiones, el PARA TI no nombra ese comando
    calm = sub(tmp_path, "sin-decisiones")
    two_stages_done(calm)
    assert "decide list" not in assisted.next_step(calm, AGENTS_ROOT)["text"]
    # detenida en una etapa y antes de empezar otra
    root = sub(tmp_path, "detenida")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    with rejected(1):
        raise assisted.Rejected(close(root, deliver(root, "encore-sereno", [], status="blocked",
                                                    open_questions=[OPEN]))["text"], 1)
    root = sub(tmp_path, "no-empieza")
    accepted(root, "saber si mi sistema de ventas es seguro")
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno")))
    assert start(root)["stopped"] is True
    monkeypatch.undo()
    monkeypatch.setattr(assisted, "_step", recording)
    # la ruta que sale igual y la que queda sin etapas
    root = sub(tmp_path, "igual")
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    step = assisted.next_step(root, AGENTS_ROOT)
    assisted._unchanged_step("sin-etapas", None, step["topics"])
    # una de las seis rutas, y las tres formas de «todavía no tengo una ruta»
    for need, more in (("documentar", {}), ("agregar", {}), ("renovar", {"renovar_final": "mismo"}),
                       ("renovar", {"renovar_final": "otro", "renovar_igual": "no"}),
                       ("renovar", {"renovar_final": "otro", "renovar_igual": "si"})):
        root = sub(tmp_path, f"seis-{need}-{len(more)}-{more.get('renovar_igual')}")
        interview(root, "necesito ayuda con esto", necesitas=need, **more)
        step = assisted.next_step(root, AGENTS_ROOT)
        assert step["step"] == "recomendacion"
        name = step["recommendation"]["route"]
        assert f"encorelab rutas {name}" in outside_blocks(step["text"])          # el detalle lo muestra el agente
    root = sub(tmp_path, "seis-construir", code=False)
    interview(root, "necesito ayuda con esto", necesitas="construir", tienes="idea")
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "recomendacion"
    root = sub(tmp_path, "sin-ruta")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "Otra cosa")
    step = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "ninguna")["next"]
    assert step["step"] == "sin-ruta" and "encorelab rutas" in outside_blocks(step["text"])
    for why, text in assisted.NO_ROUTE_TEXT.items():
        assisted._outcome_step({"outcome": "sin-ruta", "no_route": {"why": why, "text": text}})
    # ningún bloque trae un comando de terminal; lo que la persona escribe en su asistente sí puede ir
    for title, blocks in seen.items():
        for block in blocks:
            assert COMMAND.search(block) is None, (title, COMMAND.search(block).group(0), block)
    # vuelta 6: ni nombres internos. Tampoco en lo que el agente escribió en su resumen: el ayudante `deliver` deja
    # «Trabajo de encore-… hecho…» y el bloque lo muestra con el alias
    for title, blocks in seen.items():
        for block in blocks:
            found = INTERNAL.search(block)
            assert found is None, (title, found.group(0), block)
    everything = "\n".join(block for blocks in seen.values() for block in blocks)
    assert assisted.SLASH_BOTH in everything and "«continuar»" in everything
    assert set(seen) >= {
        "pregunta N de N", "segunda vuelta, pregunta N de N", "esto entendí", "propuesta N", "la ruta sale igual",
        "no queda ninguna etapa", "etapa N de N cerrada", "sigue la etapa N de N", "ruta detenida en la etapa N de N",
        "ruta detenida antes de la etapa N de N", "ruta terminada, falta la confirmación",
        "te conviene una de las seis rutas", "todavía no tengo una ruta"}, sorted(seen)


def test_route_files_of_the_previous_version_bring_no_command_into_a_block(tmp_path):
    # «todavía no tengo una ruta», guardada con el texto de antes, que traía un comando
    root = sub(tmp_path, "sin-ruta")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi equipo aprenda a usar el sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "Otra cosa")
    assisted.do_answer(root, AGENTS_ROOT, "necesitas", "ninguna")
    route = assisted.load(root)
    assert route["no_route"] == {"why": "sin-ficha", "text": assisted.NO_ROUTE_TEXT["sin-ficha"]}
    before = ("Para esto todavía no tengo una ruta. Lo que pides no calza con ninguno de los trabajos que hoy puedo "
              "armar a la medida. Las seis rutas completas están en: encorelab rutas")
    route["no_route"]["text"] = before
    assisted.save(root, route)
    step = assisted.next_step(root, AGENTS_ROOT)
    assert pasted(step["text"]) == [
        "Para esto todavía no tengo una ruta. Lo que pides no calza con ninguno de los trabajos que hoy puedo armar a "
        "la medida. Si quieres ver las seis rutas completas, pídemelo."]
    assert step["text"].splitlines()[1] == ("PARA TI: díselo tal cual y no improvises una ruta por tu cuenta. Si pide "
                                            "ver las seis rutas completas, se las muestras con: encorelab rutas")
    # una tarjeta de antes, sin el archivo de las decisiones: se nombran, y no se inventa dónde están
    root = sub(tmp_path, "tarjeta")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    decide_now(root, "encore-sereno")
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    route = assisted.load(root)
    del route["stages"][0]["card"]["decisions_file"]
    assisted.save(root, route)
    route = assisted.load(root)                                      # sigue cargando
    lines = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    at = lines.index("Decidió sin preguntarte:")                     # se dicen en palabras, sin su código (B2)
    assert lines[at + 1] == "  · ¿Sigo con lo que hay? → sí, sigo" and "D-001" not in "\n".join(lines)
    assert COMMAND.search(pasted(assisted.next_step(root, AGENTS_ROOT)["text"])[0]) is None
    # una propuesta de antes, con el aviso de cambios que nombraba el permiso y su archivo: se muestra con el de hoy
    before = {
        assisted.N_CAMBIOS: "los cambios quedan preparados y sin aplicar: tú decides después si se aplican. Un agente "
                            "solo puede aplicarlos si tú pones a mano allowLegacyEdits en true en .encorelab/config.json "
                            "antes de que empiece la etapa que los hace: el permiso se lee al empezar esa etapa y otra "
                            "vez al cerrarla",
        assisted.N_APLICA: "este proyecto ya permite que un agente toque tu código (.encorelab/config.json): los cambios "
                           "que pasen sus pruebas se aplican. Si prefieres que queden solo preparados, pon "
                           "allowLegacyEdits en false antes de que empiece la etapa que los hace"}
    for allowed, today in ((False, assisted.N_CAMBIOS), (True, assisted.N_APLICA)):
        fix = sub(tmp_path, f"aviso-{allowed}")
        allow_edits(fix, allowed)
        interview(fix, NEUTRAL, necesitas="arreglar", resultado="cambios")
        assisted.do_propose(fix, AGENTS_ROOT)
        proposed = assisted.load(fix)
        assert proposed["versions"][-1]["notices"] == [today]
        proposed["versions"][-1]["notices"] = [before[today]]
        assisted.save(fix, proposed)
        step = assisted.next_step(fix, AGENTS_ROOT)
        (block,) = pasted(step["text"])
        assert f"Aviso: {today}" in block.splitlines() and INTERNAL.search(block) is None
        assert lines_of(step["text"], "PARA TI")[0].endswith(assisted.PERMISSION_YOU[today])
        assert assisted.load(fix)["versions"][-1]["notices"] == [before[today]]      # el archivo no se reescribe
    # y si el registro de las decisiones ya no las trae, se dice cuántas fueron, también sin código
    (root / ENCORE_DIR / "decisions.json").unlink()
    lines = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    assert "Decidió sin preguntarte: una decisión." in lines and "D-001" not in "\n".join(lines)


def test_final_summary_names_the_codex_form_of_the_cycle_too(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    route = two_stages_done(root)
    last = LAST_LINE                                                 # B6: ofrece otra ruta a la medida y el ciclo
    assert last.endswith(f"Para rehacer o renovar el sistema completo: {assisted.SLASH_CYCLE}.")
    assert f"(por ejemplo, para trabajar lo que apareció aquí): {assisted.SLASH_BOTH}. " in last
    assert assisted.render_final(root, route).splitlines()[-1] == last
    (block,) = pasted(said(capsys, root, "next")[0])
    assert last in block.splitlines() and "Para seguir con un ciclo completo" not in block
    # la misma forma que ya usa la ruta a la medida para nombrarse
    assert assisted.SLASH_BOTH == "/encorelab medida (en Codex, $encorelab medida)"
    assert assisted.SLASH_CYCLE == assisted.SLASH_BOTH.replace(" medida", "")


@pytest.mark.parametrize("args", [(), ("status",)], ids=["sin acción", "status"])
def test_status_in_an_unprepared_folder_speaks_only_to_the_person(tmp_path, capsys, args):
    root = tmp_path / "sin-preparar"
    root.mkdir()
    out, err = said(capsys, root, *args, code=1)
    # lo que mira la persona: que falta prepararlo y qué escribe en su asistente. Ni comandos ni líneas para agentes
    assert out == ("Este proyecto aún no tiene EncoreLab. Escribe /encorelab medida (en Codex, $encorelab medida) en tu "
                   "asistente y él lo prepara.\n") and err == ""
    assert COMMAND.search(out) is None and "agente" not in out and "init" not in out
    assert told(capsys, root, *args, code=1) == {"initialized": False} and list(root.iterdir()) == []
    # `next` y las demás acciones las corre un agente: ahí sigue el comando que prepara y el aviso para él
    for action in (("next",), ("answer", "objetivo", "x"), ("propose",), ("start",), ("leave", "--by", "human")):
        out, err = said(capsys, root, *action, code=1)
        assert out == assisted.M_NOINIT + "\n" and err == "", action
    assert assisted.M_NOINIT.splitlines() == [
        "Este proyecto aún no tiene EncoreLab. Prepáralo con: encorelab init --yes --primary <claude, codex o gemini>",
        "Si eres un agente: no le muestres a la persona la línea «Tu ruta: …» que imprime init. Es la ruta por defecto "
        "del ciclo, no la suya."]


STATUS_NEXT = "Para seguir: escribe «continuar» en tu asistente (el paso que toca: encorelab medida next)"
STATUS_LEAVE = "Para dejarla: pídeselo a tu asistente (en la terminal: encorelab medida leave --by human)"
STATUS_ANOTHER = ("Para armar otra: escribe /encorelab medida (en Codex, $encorelab medida) en tu asistente (el paso "
                  "que toca: encorelab medida next)")
STATUS_CYCLE = "Para seguir con el ciclo: pídeselo a tu asistente (el paso que toca: encorelab resume)"


def test_status_ends_with_what_the_person_types_in_her_assistant(tmp_path, capsys):
    def last(root, n=1):
        return said(capsys, root)[0].splitlines()[-n:]               # `encorelab medida`, sin acción: el estado

    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema de ventas es seguro")
    step = STATUS_NEXT.split(" (", 1)[1]                             # «el paso que toca: …)», que no cambia
    # a medio armar y con la propuesta a la vista falta una respuesta suya: se dice cuál (A9)
    assert last(root) == [f"Falta tu respuesta a la pregunta: respóndela en tu asistente ({step} · {STATUS_LEAVE}"]
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    assert last(root) == [f"Falta que aceptes la propuesta o pidas otra: díselo a tu asistente ({step} · {STATUS_LEAVE}"]
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    assert last(root) == [f"{STATUS_NEXT} · {STATUS_LEAVE}"]         # en curso
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    assert last(root) == [f"Falta que digas si quedó bien: díselo a tu asistente ({step}"]      # terminada
    assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert last(root) == [STATUS_ANOTHER]                            # terminada del todo
    sm = StateMachine(root)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    assert last(root, 2) == ["El ciclo de este proyecto ya empezó: la ruta a la medida vuelve a estar disponible cuando "
                             "concluya.", STATUS_CYCLE]
    # un borrador con el ciclo ya empezado: solo le queda dejarse
    draft = sub(tmp_path, "borrador")
    assisted.do_answer(draft, AGENTS_ROOT, "objetivo", NEUTRAL)
    sm = StateMachine(draft)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    assert last(draft, 3)[0] == STATUS_LEAVE and last(draft) == [STATUS_CYCLE]


WHEN_READ = "antes de que empiece la etapa que los hace"


def test_changes_notices_say_what_to_set_and_when_it_is_read(tmp_path, capsys):
    # B7: los avisos van en simple; el nombre del permiso y su archivo salen del bloque y pasan al PARA TI
    assert assisted.N_CAMBIOS == (
        "tu código no se toca. Los cambios quedan preparados en archivos aparte y tu sistema sigue igual hasta que "
        "alguien los aplique: eso lo hace quien mantiene tu sistema. Si prefieres que los aplique un agente, hay que "
        "dar un permiso antes de empezar: pregúntame cómo.")
    assert assisted.N_APLICA == ("este proyecto ya permite que un agente cambie tu código. Los cambios se aplican solo "
                                 "si pasan sus pruebas.")
    assert assisted.PERMISSION_YOU[assisted.N_CAMBIOS] == (
        "Si pregunta cómo dar el permiso: lo da ella a mano, poniendo allowLegacyEdits en true en .encorelab/config.json "
        "antes de que empiece la etapa que hace los cambios; tú no puedes editar ese archivo. Explícaselo en simple.")
    assert ("poniendo allowLegacyEdits en false en .encorelab/config.json antes de que empiece la etapa que hace los "
            "cambios; tú no puedes editar ese archivo.") in assisted.PERMISSION_YOU[assisted.N_APLICA]
    for notice in (assisted.N_CAMBIOS, assisted.N_APLICA):
        assert notice.endswith(".") and INTERNAL.search(notice) is None
    assert assisted._ABOUT_LIMITS[0] == ("Los cambios quedan preparados y sin aplicar, salvo que pongas a mano "
                                         f"allowLegacyEdits en true en .encorelab/config.json {WHEN_READ}.")
    capsys.readouterr()
    assert run_cli(tmp_path, "rutas", "medida") == 0
    assert f"    {assisted._ABOUT_LIMITS[0]}\n" in capsys.readouterr().out
    # y es cierto: el permiso no se lee al aceptar, sino al empezar la etapa que cambia código y al cerrarla
    root = sub(tmp_path, "ordenar")
    route = accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    assert assisted.N_CAMBIOS in route["versions"][-1]["notices"]
    assert f"Aviso: {assisted.N_CAMBIOS}\n" in assisted.render_proposal(route) + "\n"
    start(root)
    close(root, opportunities(root))
    allow_edits(root, True)                                          # después de aceptar, antes de esa etapa
    assert assisted.PERMISO_TEXT[True] in start(root)["brief"]
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    put_file(root, f"{folder}/transformation.md", "---\nstate: applied\ngreen_after: true\n---\n\n# Cambio\n")
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios, 0)\n")
    handoff = deliver(root, "encore-restructure", [f"{folder}/transformation.md"])
    allow_edits(root, False)                                         # y al cerrar se vuelve a leer
    with rejected(1, "la entrega dice que aplicó cambios, pero este proyecto no permite tocar el código"):
        close(root, handoff)
    allow_edits(root, True)
    assert close(root, handoff)["result"] == "aplicado"


def test_final_summary_always_names_the_prepared_change_file(tmp_path):
    root = sub(tmp_path, "ordenar")
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    start(root)
    close(root, opportunities(root))
    start(root)
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    paper, diff = f"{folder}/transformation.md", f"{folder}/CHG-001.diff"
    put_file(root, paper, "---\nstate: proposed\n---\n\n# Cambio\n")
    put_file(root, diff, "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    notes = [f"{folder}/notas-{i}.md" for i in range(1, 4)]
    for rel in notes:
        put_file(root, rel, "# Nota\n")
    res = close(root, deliver(root, "encore-restructure", [paper, *notes]))      # la entrega no nombra el .diff
    route = assisted.load(root)
    last = route["stages"][1]
    assert res["result"] == "preparado" and last["card"]["prepared"] == [diff] and diff not in last["card"]["artifacts"]
    lines = assisted.render_final(root, route).splitlines()
    kept = ("Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta que alguien "
            "los aplique.")
    show = "Muéstraselos a quien mantiene tu sistema."
    # las entregas son muchas: cada etapa nombra las suyas, y la línea de los cambios dice su carpeta entera (B7), sin
    # mandar a buscarla a la línea de una etapa; ninguna línea repite la carpeta
    assert f"     Entregó, en {folder}/: transformation.md, notas-1.md, notas-2.md y notas-3.md" in lines
    assert f"{kept} Están en {folder}/: CHG-001.diff. {show}" in lines
    assert lines[-2] == DETAIL and (root / diff).is_file()
    (block,) = pasted(res["text"])
    assert block.count("CHG-001.diff") == 1 and all(line.count(f"{folder}/") <= 1 for line in block.splitlines())
    assert "la carpeta de la etapa" not in block and "la carpeta de los cambios" not in block
    # con pocas entregas, la carpeta se dice una sola vez: en la línea de los cambios, que trae también la entrega
    last["card"]["artifacts"] = [paper]
    route["stages"][0]["card"]["artifacts"] = []
    lines = assisted.render_final(root, route).splitlines()
    together = f"{kept} Están en {folder}/: CHG-001.diff. {show} En esa misma carpeta quedó tu entrega: transformation.md."
    assert together in lines and lines[-2] == DETAIL and not [line for line in lines if line.startswith("Tu entrega")]
    last["card"]["artifacts"] = [paper, diff]                        # la entrega nombra el .diff: no se repite
    text = assisted.render_final(root, route)
    assert text.count("CHG-001.diff") == 1 and text.count(f"{folder}/") == 1 and together in text.splitlines()
    # dos cambios preparados se nombran los dos
    last["card"].update(artifacts=[paper, *notes], prepared=[diff, f"{folder}/CHG-002.diff"])
    assert (f"{kept} Están en {folder}/: CHG-001.diff y CHG-002.diff. {show}"
            in assisted.render_final(root, route).splitlines())
    # una tarjeta de la versión anterior no anotó el cambio: vale el .diff que su entrega nombró, y el archivo carga
    del last["card"]["prepared"]
    last["card"]["artifacts"] = [paper, *notes, diff]
    assisted.save(root, route)
    route = assisted.load(root)
    assert f"{kept} Están en {folder}/: CHG-001.diff. {show}" in assisted.render_final(root, route).splitlines()
    # cambios aplicados: no hay cambio preparado que nombrar
    last["result"] = last["card"]["result"] = "aplicado"
    route["stages"][1].update(result="aplicado")
    text = assisted.render_final(root, route)
    assert "Los cambios quedaron aplicados." in text.splitlines() and "preparado" not in text


CHANGES_PREPARED = "Los cambios para tu código, preparados y sin aplicar: tú decides después si se aplican"
CHANGES_APPLIED = "Los cambios para tu código: este proyecto ya permite aplicarlos"


@pytest.mark.parametrize("allowed, label", [(False, CHANGES_PREPARED), (True, CHANGES_APPLIED)])
def test_changes_option_says_what_this_project_does_with_them(tmp_path, capsys, allowed, label):
    root = sub(tmp_path, "proyecto")
    allow_edits(root, allowed)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    out, _ = said(capsys, root, "answer", "necesitas", "ordenar")
    step = told(capsys, root, "next")
    assert step["question"]["id"] == "resultado" and step["question"]["num"] == 4
    assert {o["value"]: o["label"] for o in step["question"]["options"]}["cambios"] == label
    (block,) = pasted(out)
    assert [line for line in block.splitlines() if "cambios" in line] == [f" 3. {label}"]
    # responder con esa etiqueta, tal como se leyó, vale; y lo que se repite al guardar dice lo mismo
    out, _ = said(capsys, root, "answer", "resultado", label)
    assert out.startswith(f"✓ resultado: {label}\n") and assisted.value_of(assisted.load(root), "resultado") == "cambios"
    # en la segunda vuelta, la misma opción se dice igual
    other = sub(tmp_path, "otra-vuelta")
    allow_edits(other, allowed)
    interview(other, NEUTRAL, necesitas="ordenar", resultado="informe", limites="nada")
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other)
    for _ in range(6):
        step = assisted.next_step(other, AGENTS_ROOT)
        if step["question"]["id"] == "otro-resultado":
            break
        assisted.do_answer(other, AGENTS_ROOT, step["question"]["id"], step["question"]["options"][-1]["value"])
    assert {o["value"]: o["label"] for o in step["question"]["options"]}["cambios"] == label
    assert f". {label}\n" in pasted(step["text"])[0]


def test_each_part_of_a_question_has_its_own_step_name(tmp_path, capsys):
    def title(root):
        return said(capsys, root, "next")[0].splitlines()[0].replace("RUTA A LA MEDIDA · ", "")

    def asked(root, answers):
        """Los nombres de los pasos de la entrevista, en orden, respondiendo cada pregunta con `answers`."""
        names = []
        for qid, value in answers:
            step = assisted.next_step(root, AGENTS_ROOT)
            assert step["question"]["id"] == qid, (qid, step["question"]["id"])
            names.append(title(root))
            assisted.do_answer(root, AGENTS_ROOT, qid, value)
        return names

    # las preguntas 5, 6 y 7 tienen segunda parte: antes las dos partes se llamaban igual
    root = sub(tmp_path, "proyecto")
    names = asked(root, [("objetivo", NEUTRAL), ("tienes-aqui", "si"), ("necesitas", "ordenar"), ("resultado", "cambios"),
                         ("alcance", "parte"), ("alcance-parte", "los cobros"), ("limites", "no-tocar"),
                         ("no-tocar-cuales", "los cobros"), ("exito", "otro"), ("exito-texto", "que no falle al cobrar"),
                         ("explicacion", "simple")])
    assert names == ["pregunta 1 de 10", "pregunta 2 de 10", "pregunta 3 de 10", "pregunta 4 de 10", "pregunta 5 de 10",
                     "pregunta 5 de 10, segunda parte", "pregunta 6 de 10", "pregunta 6 de 10, segunda parte",
                     "pregunta 7 de 10", "pregunta 7 de 10, segunda parte", "pregunta 8 de 10"]
    assert len(set(names)) == len(names)                             # ningún nombre de paso se repite
    # la 2 y la 3 también pueden tener más de una parte
    root = sub(tmp_path, "renovar")
    names = asked(root, [("objetivo", NEUTRAL), ("tienes-aqui", "no"), ("tienes", "sistema-aqui"),
                         ("necesitas", "renovar"), ("renovar-final", "otro"), ("renovar-igual", "si")])
    assert names == ["pregunta 1 de 10", "pregunta 2 de 10", "pregunta 2 de 10, segunda parte", "pregunta 3 de 10",
                     "pregunta 3 de 10, segunda parte", "pregunta 3 de 10, tercera parte"]
    root = sub(tmp_path, "fuera", code=False)
    names = asked(root, [("objetivo", "mejorar el sistema de la bodega"), ("tienes", "sistema-fuera"),
                         ("copiar", "ordenar-idea")])
    assert names == ["pregunta 1 de 10", "pregunta 2 de 10", "pregunta 2 de 10, segunda parte"]
    root = sub(tmp_path, "otra-cosa")
    names = asked(root, [("objetivo", "que mi equipo aprenda a usar el sistema"), ("tienes-aqui", "si"),
                         ("necesitas", "Otra cosa"), ("necesitas", "ninguna")])
    assert names[2:] == ["pregunta 3 de 10", "pregunta 3 de 10, segunda parte"]
    # lo que el kernel dedujo y se confirma con la persona es la primera vez que ella ve esa pregunta
    root = sub(tmp_path, "confirmar")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero dejar documentado mi sistema")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["question"]["form"] == "confirmar" and title(root) == "pregunta 3 de 10"


# ------------------------------------------------------------------ vuelta 6, parte A: lógica del kernel
# ---- A7: un `resume.json` tocado a mano no deja la ruta «dañada»
@pytest.mark.parametrize("text", ['{"progress": {"encore-scout": 7, "encore-archaeologist": "x"}}', '{"progress": [1]}',
                                  '{"progress": "tres de siete"}'], ids=["valor", "lista", "texto"])
def test_start_takes_a_progress_that_is_not_an_object_as_absent(tmp_path, capsys, text):
    root = sub(tmp_path, "proyecto")
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    (root / ENCORE_DIR / "resume.json").write_text(text, encoding="utf-8")
    # la etapa 1 (El Sapo) no siembra nada; la 2 (El Viejo) siembra su cola, que también anota avance
    for n, agent in ((1, "encore-scout"), (2, "encore-archaeologist")):
        res = told(capsys, root, "start")
        assert (res["ok"], res["step"], res["stage"]) == (True, "etapa", n)
        assert stage_of(root, n)["before"]["progress"] == [{"agent": agent, "existed": False, "value": None}]
        assert assisted.shape_problems(assisted.load(root)) == []
        assert told(capsys, root, "next")["step"] == "etapa"          # la ruta se sigue leyendo: no quedó «dañada»
        if n == 1:
            read_inventory(root)
            assert close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))["closed"]
    # y dejarla tampoco tropieza: lo que no era un avance no vuelve
    leave(root)
    assert assisted.load(root)["status"] == "abandonada"
    assert "encore-archaeologist" not in progress_of(root)


# ---- A10: los dos huecos que dejaron los mutantes de la vuelta 5 (M53 y M49)
def test_with_three_stages_in_a_row_each_close_shows_the_card_of_the_stage_just_closed(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    route = accepted(root, NEUTRAL, necesitas="entender", alcance="parte", modo="seguidas")
    aliases = [stage["alias"] for stage in route["stages"]]
    assert len(aliases) == 3 and route["mode"] == "seguidas"
    for n in (1, 2):
        start(root)
        done = f"Trabajo de la etapa {n}, hecho y entregado."
        handoff = fulfil(root, stage_of(root, n))
        write_json(handoff, {**json.loads(handoff.read_text(encoding="utf-8")), "summary": done})
        res = close(root, handoff)
        assert (res["step"], res["next"]["closed"], res["next"]["stage"]) == ("empezar", n, n + 1)
        (block,) = pasted(res["text"])
        # la tarjeta es la de la etapa que se acaba de cerrar, no la de la primera que se hizo
        assert block.splitlines()[0] == f"Etapa {n} de 3 cerrada · {aliases[n - 1]}"
        assert f"Hizo: {done}" in block.splitlines()
        assert block.splitlines()[-1] == f"Ahora sigue la etapa {n + 1} de 3: {aliases[n]}."
        assert said(capsys, root, "next")[0] == res["next"]["text"] + "\n"
    assert "Trabajo de la etapa 1" not in pasted(assisted.next_step(root, AGENTS_ROOT)["text"])[0]


def test_readable_copy_keeps_risks_and_open_items_of_the_same_stage(tmp_path):
    root = sub(tmp_path, "proyecto")
    two_stages_done(root, {"risks": [RISK], "open_questions": [OPEN]}, {"open_questions": ["¿Se usa el módulo viejo?"]})
    section = readable_text(root).split("## Riesgos y lo que quedó abierto\n", 1)[1].split("\n## ", 1)[0]
    first = [line for line in section.splitlines() if line.startswith("- Etapa 1 (El Sapo)")]
    # la etapa 1 dejó las dos cosas: van las dos, cada una en su línea
    assert len(first) == 2 and RISK in first[0] and "Riesgos" in first[0]
    assert OPEN in first[1] and "Quedó abierto" in first[1]
    assert [line for line in section.splitlines() if line.startswith("- Etapa 2")] == [
        f"- Etapa 2 ({SOUL}) · Quedó abierto: ¿Se usa el módulo viejo?"]


# ---- A11: la ayuda de `--by` nombra todo lo que firma la persona
def test_help_of_by_names_every_signed_answer(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["medida", "--help"])
    assert stop.value.code == 0
    text = "".join(capsys.readouterr().out.split())                  # la ayuda se parte según el ancho de la terminal
    assert "".join("accept, redo, leave, mode, answer modo, answer exito-final: quién firma; solo vale human".split()) in text
    for qid in assisted._SIGNED:                                     # las respuestas que exigen la firma de la persona
        assert f"answer{qid}" in text.split("--by")[-1], qid


# ---- A12: los rechazos nombran el paso por el título que el agente ve en `next`
def test_rejections_name_the_step_by_its_real_title(tmp_path):
    def title(root):
        step = assisted.next_step(root, AGENTS_ROOT)
        assert step["step"] == "sin-cambio"
        return step["text"].splitlines()[0].replace("RUTA A LA MEDIDA · ", "")

    same = sub(tmp_path, "igual")                                    # T7: sale igual a la que rechazó
    interview(same, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(same, AGENTS_ROOT)
    redo(same)
    answer_pending(same)
    assert title(same) == "la ruta sale igual"
    with rejected(1, "esta propuesta es igual a la versión 1", "devuelve el paso «la ruta sale igual», con lo que") as info:
        assisted.do_propose(same, AGENTS_ROOT)
    assert "sin-cambio" not in info.value.message
    empty = sub(tmp_path, "sin-etapas")                              # T33: con lo que quitó no queda nada
    interview(empty, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(empty, AGENTS_ROOT)
    redo(empty, "no quiero el reconocimiento")
    assisted.do_answer(empty, AGENTS_ROOT, "quitar", "encore-scout")
    answer_pending(empty)
    assert title(empty) == "no queda ninguna etapa"
    with rejected(1, "con esas respuestas no queda ninguna etapa", "devuelve el paso «no queda ninguna etapa», con lo "
                                                                   "que") as info:
        assisted.do_propose(empty, AGENTS_ROOT)
    assert "sin-cambio" not in info.value.message
    assert not [n for n, (_, text) in assisted.T.items() if "sin-cambio" in text]


# ---- A13: quitar la etapa que hacía los cambios se dice con su causa
def test_removing_the_stage_that_made_the_changes_says_why_there_are_none(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, NEUTRAL, necesitas="arreglar", resultado="cambios")
    first = assisted.do_propose(root, AGENTS_ROOT)
    assert first["stages"] == ["encore-debugger", "encore-debugger-fix"] and assisted.N_CAMBIOS in first["notices"]
    redo(root, "no quiero que nadie cambie nada todavía")
    assisted.do_answer(root, AGENTS_ROOT, "quitar", "encore-debugger-fix")
    answer_pending(root)
    res = assisted.do_propose(root, AGENTS_ROOT)
    notice = "te entrego un informe, no cambios: quitaste la etapa que los hacía"
    assert (res["stages"], res["outcome"], res["notices"]) == (["encore-debugger"], "ruta-con-aviso", [notice])
    (block,) = pasted(res["text"])
    assert f"Aviso: {notice}." in block.splitlines()
    assert "en esta versión ese trabajo no entrega" not in block     # eso se dice cuando el trabajo nunca los entrega
    # el aviso de siempre sigue para el trabajo que no entrega cambios, se quite o no una etapa
    other = sub(tmp_path, "seguridad")
    interview(other, "quiero que me arregles la seguridad", necesitas="seguridad")
    assisted.do_answer(other, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    assert assisted.do_propose(other, AGENTS_ROOT)["notices"] == [
        "te entrego un informe, no cambios: en esta versión ese trabajo no entrega cambios"]


# ---- A6: `status --json` no nombra una pregunta en una ruta que ya terminó
def test_status_of_a_finished_route_names_its_real_step_or_none(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    assert security_done(root)["finished"]
    view = told(capsys, root, "status")
    step = told(capsys, root, "next")
    # falta decir si quedó bien: el paso es ese, el mismo que dicta `next`
    assert (view["status"], view["step"]) == ("terminada", "confirmar") and step["step"] == "confirmar"
    assert step["text"].splitlines()[0] == "RUTA A LA MEDIDA · ruta terminada, falta la confirmación"
    assert medida(root, "answer", "exito-final", "si", "--by", "human") == 0
    view = told(capsys, root, "status")
    assert (view["status"], view["step"], view["route"]["success"]["met"]) == ("terminada", None, "si")
    assert '"step": null' in said(capsys, root, "status", "--json")[0]
    # las rutas que terminaron sin etapas conservan su paso, que `next` sigue mostrando
    for name, need, expected in (("una-de-las-seis", "documentar", "recomendacion"), ("sin-ficha", "ninguna", "sin-ruta")):
        other = sub(tmp_path, name)
        assisted.do_answer(other, AGENTS_ROOT, "objetivo", NEUTRAL)
        assisted.do_answer(other, AGENTS_ROOT, "tienes-aqui", "si")
        if need == "ninguna":
            assisted.do_answer(other, AGENTS_ROOT, "necesitas", "otra-cosa")
        assisted.do_answer(other, AGENTS_ROOT, "necesitas", need)
        view = told(capsys, other, "status")
        assert (view["status"], view["step"]) == ("terminada", expected), name
        assert told(capsys, other, "next")["step"] == expected, name


# ---- A9: la línea de estado dice «continuar» solo cuando lo que sigue es trabajo del agente
def test_status_line_says_what_is_missing_when_the_route_waits_for_the_person(tmp_path, capsys):
    step, leave = "(el paso que toca: encorelab medida next)", f" · {STATUS_LEAVE}"
    go_on = f"Para seguir: escribe «continuar» en tu asistente {step}"
    seen = []

    def last(root, expected):
        view = assisted.status_view(root, AGENTS_ROOT)
        assert view["step"] == assisted.next_step(root, AGENTS_ROOT)["step"] == expected
        line = said(capsys, root)[0].splitlines()[-1]
        seen.append(line)
        return line

    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    assert last(root, "pregunta") == f"Falta tu respuesta a la pregunta: respóndela en tu asistente {step}{leave}"
    answer_pending(root, limites="nada", modo="por-etapas")
    assert last(root, "entendido") == f"Falta que digas si lo que entendí está bien: díselo a tu asistente {step}{leave}"
    assisted.do_propose(root, AGENTS_ROOT)
    proposal = f"Falta que aceptes la propuesta o pidas otra: díselo a tu asistente {step}{leave}"
    assert last(root, "propuesta") == proposal
    redo(root)
    assert last(root, "pregunta").startswith("Falta tu respuesta a la pregunta: ")       # la segunda vuelta
    answer_pending(root)
    assert last(root, "sin-cambio") == f"Falta que digas qué cambiamos en la ruta: díselo a tu asistente {step}{leave}"
    assisted.do_answer(root, AGENTS_ROOT, "tamano", "mas")
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    assert last(root, "propuesta") == proposal
    # aceptada, con una etapa en curso o entre dos etapas: lo que sigue es trabajo, y ahí sí vale «continuar»
    other = sub(tmp_path, "por-etapas")
    accepted(other, "quiero entender qué hace mi sistema", limites="nada", modo="por-etapas")
    assert last(other, "empezar") == go_on + leave
    start(other)
    assert last(other, "etapa") == go_on + leave
    blocked = deliver(other, "encore-scout", [], status="blocked", open_questions=["¿Cuál carpeta está en uso?"])
    assert medida(other, "close", "--handoff", str(blocked)) == 1
    assert last(other, "detenida") == ("Falta que decidas cómo seguimos con la ruta detenida: díselo a tu asistente "
                                       f"{step}{leave}")
    start(other)
    read_inventory(other)
    close(other, deliver(other, "encore-scout", [INVENTARIO], claims=True))
    assert last(other, "resumen") == go_on + leave
    start(other)
    close(other, deliver(other, "encore-extract-soul", [ESENCIA]))
    assert last(other, "confirmar") == f"Falta que digas si quedó bien: díselo a tu asistente {step}"
    # «escribe continuar» sale solo en los tres pasos donde el agente sigue con su trabajo
    assert sum("escribe «continuar»" in line for line in seen) == 3


# ---- A8: un error inesperado al preparar no es algo que la persona deba resolver
def test_route_stopped_by_an_unexpected_error_offers_the_two_real_ways_out(tmp_path, capsys, monkeypatch):
    from encorelab import security
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(TypeError("falta un dato")))
    out, err = said(capsys, root, "start", code=1)
    step = assisted.next_step(root, AGENTS_ROOT)
    why = stage_of(root)["stopped"]["why"]
    assert why.startswith("EncoreLab tuvo un error inesperado al preparar ") and why.endswith("TypeError: falta un dato")
    assert out == f"RUTA DETENIDA antes de empezar la etapa 1 de 1 (El Sereno): {why}\n\n{step['text']}\n" and err == ""
    (block,) = pasted(out)
    assert block.splitlines() == [
        "La etapa 1 (El Sereno) no pudo empezar: EncoreLab tuvo un error inesperado al preparar el escaneo de "
        "seguridad.",
        "Fue un error de EncoreLab al preparar la etapa: no es algo que tengas que resolver tú. Hay dos caminos: "
        "intentarlo de nuevo, o dejar la ruta aquí. Lo que ya se hizo no se pierde. ¿Qué prefieres?"]
    assert "TypeError" not in block and "detalle técnico" not in block      # el mensaje técnico no va en el bloque
    assert "resolver lo que falta" not in out and "Cuando se resuelva" not in out
    assert after_line(out) == ("DESPUÉS: Si quiere intentarlo de nuevo: encorelab medida start. Para dejar la ruta: "
                               "encorelab medida leave --by human")
    assert labels_of(step["text"]) == ["PARA TI", "PEGA ESTO", "DESPUÉS", "REGLA"]
    assert step["text"].splitlines()[1] == (
        f"{STOPPED_YOU} El mensaje técnico del error no va en el bloque. Si alguien lo pide para revisarlo, es este: "
        "TypeError: falta un dato.")
    assert COMMAND.search(block) is None and step["why"] == why      # el motivo guardado sigue entero
    # las dos salidas son de verdad: el mismo comando lo intenta de nuevo, y la ruta se puede dejar
    assert medida(root, "start") == 1 and stage_of(root)["status"] == "pendiente"
    monkeypatch.undo()
    assert start(root)["ok"] and stage_of(root)["status"] == "en-curso"
    other = sub(tmp_path, "se-deja")
    accepted(other, "saber si mi sistema de ventas es seguro")
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(TypeError("falta un dato")))
    assert medida(other, "start") == 1 and leave(other)["ok"]
    # lo que la persona sí puede resolver (un disco lleno, por ejemplo) conserva sus dos caminos de siempre
    third = sub(tmp_path, "disco")
    accepted(third, "saber si mi sistema de ventas es seguro")
    monkeypatch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno")))
    out, _ = said(capsys, third, "start", code=1)
    assert pasted(out) == [f"{SCAN_FAILED}\n{assisted._STOPPED_WAYS}"]
    assert f"{DETAIL_YOU} disco lleno." in out and "error inesperado" not in out
    assert "Cuando se resuelva: encorelab medida start (lo intenta de nuevo)." in after_line(out)


# ---- A2: cambiar el objetivo no anula el `modo` que la persona firmó
ASK_AGAIN = ("  Si el programa vuelve a preguntar alguna, pregúntasela a ella aunque ya la haya respondido: no repitas "
             "su respuesta anterior con --by human.")


def signed_mode(root):
    """La respuesta `modo` como está guardada: su valor, quién la firmó y cuándo."""
    found = assisted.answer_of(assisted.load(root), "modo")
    return found and (found["value"], found["signed"], found["at"])


def wrong_goal(root):
    """Segunda vuelta: responde lo neutro hasta «¿entendí mal?» y ahí dice que sí. Devuelve lo que respondió `answer`."""
    for _ in range(6):
        q = assisted.next_step(root, AGENTS_ROOT)["question"]
        if q["id"] == "objetivo-mal":
            return assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "si")
        assisted.do_answer(root, AGENTS_ROOT, q["id"], q["options"][-1]["value"])
    raise AssertionError("la segunda vuelta no llegó a «objetivo-mal»")


def test_rewriting_the_objective_keeps_the_signed_mode(tmp_path, capsys):
    # el caso de la corrida real: qué necesita y qué recibe se habían deducido, y el objetivo nuevo los anula a los dos
    root = sub(tmp_path, "corrida-real")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "mi tienda tiene una falla y quiero arreglarla")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    route = answer_pending(root, modo="seguidas")
    assert assisted.answer_of(route, "necesitas")["source"] == "deducida" and len(stages_now(root)) == 2
    signed = signed_mode(root)
    assert signed[:2] == ("seguidas", {"by": "human", "via": "asistente"})
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "prefiero que además me expliques por qué pasó")
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    out, _ = said(capsys, root, "answer", "objetivo", "que las entradas vencidas queden en cero y saber por qué pasó")
    # el aviso nombra solo lo que de verdad se anuló: `modo` no está, y tampoco la frase de las firmadas
    assert out.splitlines()[1] == "  Dejaron de valer estas respuestas, porque dependían de esta: necesitas, resultado."
    assert ASK_AGAIN not in out and "pregúntasela a ella" not in out and out.splitlines()[2] == ""
    assert signed_mode(root) == signed                               # la misma respuesta, con su firma y su hora
    route = assisted.load(root)
    assert assisted.answer_of(route, "modo")["kept"] is True and assisted.shape_problems(route) == []
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["id"] == "necesitas"
    # a medio camino la ruta se ve con una sola etapa («arreglar» entrega un informe mientras no se diga otra cosa)
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "arreglar", deduced=True)
    assert stages_now(root) == ["encore-debugger"] and res["cleared"] == [] and signed_mode(root) == signed
    res = assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    assert len(stages_now(root)) == 2 and res["cleared"] == [] and signed_mode(root) == signed
    assert res["next"]["step"] == "entendido"                        # dos etapas otra vez, y `modo` no se pregunta de nuevo
    assert assisted.MODE_SAYS["seguidas"] in res["next"]["text"]
    assert "kept" not in assisted.answer_of(assisted.load(root), "modo")
    res = assisted.do_propose(root, AGENTS_ROOT)
    assert res["version"] == 2 and assisted.MODE_SAYS["seguidas"] in pasted(res["text"])[0]
    assert assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")["mode"] == "seguidas"
    # el camino «entendí mal» de la segunda vuelta: lo mismo
    other = sub(tmp_path, "entendi-mal")
    interview(other, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    signed = signed_mode(other)
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other)
    res = wrong_goal(other)
    assert "modo" not in res["cleared"] and "objetivo" in res["cleared"] and ASK_AGAIN not in res["text"]
    assert signed_mode(other) == signed and res["next"]["question"]["id"] == "objetivo"
    asked = []
    assisted.do_answer(other, AGENTS_ROOT, "objetivo", NEUTRAL)
    # a medio camino («ordenar» sin decir todavía qué se recibe) la ruta se ve con una etapa: eso no anula nada
    route = answer_pending(other, asked, necesitas="ordenar", resultado="cambios", limites="nada")
    assert asked[:2] == ["necesitas", "resultado"] and "modo" not in asked and signed_mode(other) == signed
    assert len(stages_now(other)) == 2 and "kept" not in assisted.answer_of(route, "modo")
    assert assisted.MODE_SAYS["seguidas"] in assisted.understood_text(route)
    assert assisted.shape_problems(route) == []


def test_kept_mode_is_dropped_when_the_new_route_has_a_single_stage(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    wrong_goal(root)
    # mientras falte una respuesta de las que deciden las etapas, todavía no se sabe cuántas tendrá: se conserva
    for qid, value in (("objetivo", NEUTRAL), ("necesitas", "seguridad")):
        res = assisted.do_answer(root, AGENTS_ROOT, qid, value)
        assert res["cleared"] == [] and signed_mode(root)[0] == "seguidas", qid
    assert res["next"]["question"]["id"] == "alcance"
    # ya se sabe: la ruta nueva tiene una sola etapa. Ahí deja de valer, y el aviso lo dice con la frase de las firmadas
    res = assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo")
    assert stages_now(root) == ["encore-sereno"]
    assert res["cleared"] == ["modo"] == says_cleared(res) and signed_mode(root) is None
    assert res["text"].splitlines()[1:3] == [
        "  Dejaron de valer estas respuestas, porque dependían de esta: modo.", ASK_AGAIN]
    # con una sola etapa el modo no vuelve a preguntarse: el aviso no manda preguntarlo, dice qué hacer si vuelve
    assert "Pregúntalas de nuevo" not in res["text"] and "Si el programa vuelve a preguntar alguna" in res["text"]
    asked = []
    route = answer_pending(root, asked)
    assert "modo" not in asked and "modo" not in assisted.correctable(route)
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "entendido"
    for says in assisted.MODE_SAYS.values():                         # ni se usa ni se muestra
        assert says not in step["text"]
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    assert assisted.MODE_SAYS["seguidas"] not in assisted.render_proposal(route)
    assert assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")["mode"] == "por-etapas"


def test_mode_is_asked_as_always_when_there_was_none_before(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, "saber si mi sistema de ventas es seguro")
    assert signed_mode(root) is None                                 # una etapa: nunca se preguntó
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    wrong_goal(root)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    asked = []
    answer_pending(root, asked, limites="nada")
    assert asked[-1] == "modo" and signed_mode(root)[0] == "por-etapas"
    with rejected(2, "elegir cómo se recorre la ruta es solo de la persona (--by human)"):      # y sigue siendo suya
        assisted.do_answer(root, AGENTS_ROOT, "modo", "seguidas")


def test_notice_asks_again_only_when_a_signed_answer_stopped_counting(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    interview(root, NEUTRAL, necesitas="ordenar", resultado="cambios", limites="nada")
    out, _ = said(capsys, root, "answer", "resultado", "informe")    # una sola etapa: `modo` deja de valer
    assert out.splitlines()[1:3] == [
        "  Dejaron de valer estas respuestas, porque dependían de esta: alcance, limites, exito, modo.", ASK_AGAIN]
    res = told(capsys, root, "answer", "alcance", "completo")
    assert res["cleared"] == [] and "Dejaron de valer" not in res["text"]
    answer_pending(root)
    out, _ = said(capsys, root, "answer", "alcance", "parte")        # se anulan otras, ninguna firmada
    assert "  Dejaron de valer estas respuestas, porque dependían de esta: " in out and ASK_AGAIN not in out
    assert assisted._ASK_AGAIN == ASK_AGAIN.strip() and set(assisted._SIGNED) == {"modo", "exito-final"}


FINISHED_YOU = ("Si la persona pregunta por ella, cuéntasela desde ese archivo, sin comandos. El modo de trabajo y el "
                "Preflight son del ciclo completo: se preguntan cuando ella pida el ciclo, no por esta línea.")
SUMMARY_YOU = ("PARA TI: Muéstrale esto y termina el turno. Si la etapa se cerró en este mismo turno, no sigas: espera su "
               "«continuar». Cuando la persona escriba «continuar» después de ver este resumen: encorelab medida start.")


def test_stage_summary_waits_for_a_continue_written_after_it(tmp_path, capsys):
    # A15: el «continuar» que empezó la etapa no vale para la siguiente; vale el que se escribe después del resumen
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    read_inventory(root)
    out, _ = said(capsys, root, "close", "--handoff", str(deliver(root, "encore-scout", [INVENTARIO], claims=True)))
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "resumen" and out == f"✓ etapa 1 de 2 cerrada: El Sapo\n\n{step['text']}\n"
    assert labels_of(step["text"]) == ["PARA TI", "PEGA ESTO", "DESPUÉS", "REGLA"]
    lines = step["text"].splitlines()
    assert lines[:2] == ["RUTA A LA MEDIDA · etapa 1 de 2 cerrada", SUMMARY_YOU]
    for gone in ("acaba de escribir", "en este turno pidió seguir", "no esperes"):
        assert gone not in step["text"], gone
    assert pasted(step["text"])[0].splitlines()[-1] == ("Sigue la etapa 2 de 2: El que saca la esencia. Escribe "
                                                         "«continuar» cuando quieras seguir.")
    assert after_line(step["text"]) == "DESPUÉS: Cuando diga «continuar»: encorelab medida start"
    assert lines[-1] == "REGLA: " + assisted.MODE_RULE["por-etapas"]


def test_stage_summary_with_decisions_keeps_how_to_show_them(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    read_inventory(root)
    assert run_cli(root, "decide", "add", "--question", "¿Cuál carpeta leo?", "--chosen", "la de ventas", "--why",
                   "es la que está en uso", "--agent", "encore-scout") == 0
    res = close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    assert res["step"] == "resumen" and assisted.load(root)["stages"][0]["card"]["decisions"]
    assert assisted.next_step(root, AGENTS_ROOT)["text"].splitlines()[1] == f"{SUMMARY_YOU} {assisted._DECISIONS_YOU}"
    assert assisted._DECISIONS_YOU == (                              # B1: cómo se cambia una, y solo si ella lo pide
        "Las decisiones que se tomaron sin preguntarle, con su id, se ven con: encorelab decide list. Una se cambia solo "
        "si ella lo pide: encorelab decide review <id> --change \"<lo que ella dijo>\" --by human.")


def test_in_a_row_the_next_stage_still_starts_without_waiting(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    res = close_scout(root)
    assert res["step"] == "empezar"
    lines = assisted.next_step(root, AGENTS_ROOT)["text"].splitlines()
    assert lines[:2] == ["RUTA A LA MEDIDA · sigue la etapa 2 de 2", NEXT_YOU]
    assert "termina el turno" not in "\n".join(lines) and lines[-1] == "REGLA: " + assisted.MODE_RULE["seguidas"]


EXITO_APART = ("Ojo: los cambios quedan preparados en archivos aparte. Tu sistema sigue igual hasta que alguien los "
               "aplique.")
GOAL_FIX = "mi tienda tiene una falla y quiero arreglarla"


def until(root, wanted, **respuestas):
    """Responde la entrevista hasta que la pregunta pendiente sea `wanted`. Devuelve ese paso."""
    given = {key.replace("_", "-"): value for key, value in respuestas.items()}
    step = assisted.next_step(root, AGENTS_ROOT)
    for _ in range(40):
        q = step.get("question") or {}
        if step["step"] != "pregunta" or q.get("id") == wanted:
            break
        value = given.get(q["id"], q["options"][0]["value"] if q["options"] else TEXTS.get(q["id"]))
        step = assisted.do_answer(root, AGENTS_ROOT, q["id"], value)["next"]
    assert step["step"] == "pregunta" and step["question"]["id"] == wanted, step["text"]
    return step


def fix_interview(root, wanted="exito"):
    """Una ruta que arregla una falla y entrega cambios, respondida hasta la pregunta 7."""
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
    return until(root, wanted, necesitas="arreglar", resultado="cambios", limites="nada")


def test_success_question_is_always_asked_when_the_changes_stay_unapplied(tmp_path):
    root = sub(tmp_path, "sin-permiso")
    step = fix_interview(root)
    route = assisted.load(root)
    assert assisted.preview(route)["kind"] == "cambios" and assisted.changes_kept_apart(route, False)
    you = step["text"].splitlines()[1]
    assert you == "PARA TI: hazle esta pregunta a la persona. Puedes usar el menú de preguntas de tu asistente."
    assert "--deduced" not in step["text"].split("\nREGLA: ")[0]     # el paso no la ofrece: se pregunta siempre
    (block,) = pasted(step["text"])
    assert block.splitlines() == [
        "¿Cómo vas a saber que quedó bien? Te propongo: «tener la falla explicada y el arreglo preparado para revisarlo»",
        EXITO_APART, " 1. Sí, ese", " 2. Prefiero otro", " 3. No sé todavía: pregúntame al final"]
    assert assisted.EXITO_APART == EXITO_APART and step["question"]["text"] == block.splitlines()[0]
    # la segunda parte de la pregunta 7 tampoco la ofrece, y el aviso va una sola vez: en la parte que trae opciones
    step = assisted.do_answer(root, AGENTS_ROOT, "exito", "otro")["next"]
    assert step["question"]["id"] == "exito-texto" and "--deduced" not in step["text"].split("\nREGLA: ")[0]
    assert pasted(step["text"]) == ["¿Cuál sería? Dilo con tus palabras."]
    # las demás preguntas siguen como estaban
    step = assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "que el total salga bien")["next"]
    assert step["question"]["id"] == "explicacion" and EXITO_APART not in step["text"]
    assert "encorelab medida answer explicacion <valor> --deduced" in step["text"]


@pytest.mark.parametrize("name, allowed, answers", [
    ("con-permiso", True, {"necesitas": "arreglar", "resultado": "cambios"}),        # los cambios sí se aplican
    ("informe", False, {"necesitas": "arreglar", "resultado": "informe"}),           # no se reciben cambios
])
def test_success_question_stays_the_same_when_no_change_stays_unapplied(tmp_path, name, allowed, answers):
    root = sub(tmp_path, name)
    allow_edits(root, allowed)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
    step = until(root, "exito", limites="nada", **answers)
    assert not assisted.changes_kept_apart(assisted.load(root), allowed)
    assert step["text"].splitlines()[1].endswith(
        'Si la persona ya dijo cómo va a saber que quedó bien, no preguntes: encorelab medida answer exito-texto '
        '"<lo que dijo>" --deduced')
    (block,) = pasted(step["text"])
    assert "Ojo" not in step["text"] and block.splitlines()[1] == " 1. Sí, ese"
    step = assisted.do_answer(root, AGENTS_ROOT, "exito", "otro")["next"]
    assert "encorelab medida answer exito-texto <valor> --deduced" in step["text"]


@pytest.mark.parametrize("how, opens", [
    ("deducido", "Al empezar anoté cómo ibas a saber que quedó bien: «que no me roben». ¿Se cumplió?"),
    ("suyo", "Al empezar dijimos cómo ibas a saber que quedó bien: «que no me roben». ¿Se cumplió?"),
    ("propuesto", "Al empezar dijimos cómo ibas a saber que quedó bien: «"),
    ("al-final", "Al empezar dejamos para el final cómo saber si quedó bien. ¿Te sirvió lo que recibiste?"),
])
def test_final_question_says_who_wrote_the_criterion(tmp_path, how, opens):
    root = sub(tmp_path, how)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema de ventas es seguro")
    if how == "deducido":
        until(root, "alcance")
        assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "que no me roben", deduced=True)
        answer_pending(root)
    else:
        answer_pending(root, exito={"suyo": "otro", "propuesto": "si"}.get(how, how), exito_texto="que no me roben")
    route = assisted.load(root)
    assert assisted._criterion_deduced(route) is (how == "deducido")
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert security_done(root)["step"] == "confirmar"
    step = assisted.next_step(root, AGENTS_ROOT)
    question = step["question"]["text"]
    assert question.startswith(opens) and pasted(step["text"])[0].splitlines()[-1] == question
    assert ("anoté" in question) is (how == "deducido") and question.count("«") == question.count("»")


def table_of(text):
    """Las filas de la tabla de una propuesta, sin el encabezado."""
    return [line for line in text.splitlines() if line.startswith("| ") and not line.startswith("| Etapa")]


@pytest.mark.parametrize("need, last_row, ends", [
    ("arreglar", "| 2 | El que corrige la falla | busca la causa y aplica el arreglo si pasa sus pruebas | el registro de "
                 "la falla | el arreglo aplicado en tu código, con sus pruebas |",
     "después El que corrige la falla busca la causa y aplica el arreglo si pasa sus pruebas. Al final recibes el "
     "arreglo aplicado en tu código, con sus pruebas."),
    ("ordenar", "| 2 | El especialista que indique el inventario | aplica el primer cambio de la lista si pasa sus "
                "pruebas | la oportunidad número 1 del inventario | el cambio aplicado en tu código, con su plan y sus "
                "pruebas |",
     "después El especialista que indique el inventario aplica el primer cambio de la lista si pasa sus pruebas. Al "
     "final recibes el cambio aplicado en tu código, con su plan y sus pruebas."),
    ("rapido", "| 2 | El especialista en velocidad | aplica una mejora de velocidad si pasa sus pruebas | el inventario y "
               "las medidas de calidad | la mejora aplicada en tu código |",
     "después El especialista en velocidad aplica una mejora de velocidad si pasa sus pruebas. Al final recibes la "
     "mejora aplicada en tu código."),
])
def test_with_permission_already_given_summary_and_table_say_applies(tmp_path, capsys, need, last_row, ends):
    root = sub(tmp_path, "con-permiso")
    allow_edits(root, True)
    interview(root, NEUTRAL, necesitas=need, resultado="cambios", limites="nada")
    res = told(capsys, root, "propose")
    route = assisted.load(root)
    version = route["versions"][-1]
    assert version["applies"] is True and assisted.shape_problems(route) == []
    assert version["summary"].endswith(ends) and "prepar" not in version["summary"]
    block = pasted(res["text"])[0]
    assert block.splitlines()[1] == version["summary"]
    rows = table_of(block)
    assert rows[-1] == last_row and all("prepar" not in row for row in rows)
    shown = res["next"]["rows"][-1]                                   # lo mismo en la respuesta para programas
    assert f"| {shown['n']} | {shown['alias']} | {shown['why']} | {shown['receives']} | {shown['delivers']} |" == last_row
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    readable = readable_text(root)                                   # y en la copia para leer
    assert last_row in readable and version["summary"] in readable


def test_without_permission_summary_and_table_still_say_prepared(tmp_path, capsys):
    root = sub(tmp_path, "sin-permiso")
    interview(root, NEUTRAL, necesitas="arreglar", resultado="cambios", limites="nada")
    res = told(capsys, root, "propose")
    version = assisted.load(root)["versions"][-1]
    assert "applies" not in version                                  # la clave es opcional: solo va cuando vale
    assert version["summary"].endswith("después El que corrige la falla busca la causa y prepara el arreglo. Al final "
                                       "recibes el arreglo preparado, con sus pruebas.")
    row = ("| 2 | El que corrige la falla | busca la causa y prepara el arreglo | el registro de la falla | el arreglo "
           "preparado, con sus pruebas |")
    assert table_of(pasted(res["text"])[0])[-1] == row
    # Una propuesta guardada sin la clave (así las escribía la versión anterior) se lee igual aunque el permiso llegue
    # después: lo que cuenta es el permiso que había al armarla, y su resumen ya quedó escrito.
    allow_edits(root, True)
    route = assisted.load(root)
    assert assisted.shape_problems(route) == [] and table_of(assisted.render_proposal(route))[-1] == row
    assert assisted.next_step(root, AGENTS_ROOT)["rows"][-1]["why"] == "busca la causa y prepara el arreglo"


def test_report_routes_are_proposed_the_same_with_or_without_permission(tmp_path):
    texts = []
    for name, allowed in (("sin", False), ("con", True)):
        root = sub(tmp_path, name)
        allow_edits(root, allowed)
        interview(root, "quiero entender qué hace mi sistema", limites="nada")
        assisted.do_propose(root, AGENTS_ROOT)
        route = assisted.load(root)
        assert "applies" not in route["versions"][-1]
        texts.append(assisted.render_proposal(route))
    assert texts[0] == texts[1]
    # quien tiene un texto para «aplica» es quien cambia código, y ninguno de esos textos habla de «preparar»
    assert set(assisted.APPLY_TEXT) == {a for a, f in assisted.FICHA_TEXT.items() if "prepar" in f["why"] + f["delivers"]}
    assert all("prepar" not in text for over in assisted.APPLY_TEXT.values() for text in over.values())


FIX_FOLDER = "_encore_bugs/ventas/bugs/BUG-001/fix"
STILL_PREPARED = "Los cambios siguen preparados en {donde}. Tu código sigue igual hasta que alguien los aplique."


def fix_done(root, **respuestas):
    """La ruta que arregla una falla, recorrida entera sin permiso para aplicar: el arreglo queda preparado."""
    accepted(root, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", modo="seguidas", **respuestas)
    for _ in range(2):
        stage = start(root)
        res = close(root, fulfil(root, stage_of(root, stage["stage"])))
    assert res["step"] == "confirmar" and stage_of(root, 2)["result"] == "preparado"
    return assisted.load(root)


def final_answer(root, met):
    return assisted.do_answer(root, AGENTS_ROOT, "exito-final", met, by="human", via="asistente")


@pytest.mark.parametrize("met, first, last", [
    ("si", "Anotado: se cumplió. La ruta quedó cerrada.", AGAIN),
    ("en-parte", "Anotado: se cumplió en parte.", MISSING),
    ("no", "Anotado: no se cumplió.", MISSING)])
def test_farewell_says_where_the_prepared_changes_still_are(tmp_path, capsys, met, first, last):
    root = sub(tmp_path, "arreglo")
    fix_done(root)
    out, err = said(capsys, root, "answer", "exito-final", met, "--by", "human")
    assert out.splitlines()[:4] == [f"✓ anotado: {dict(assisted.QUESTIONS['exito-final']['options'])[met]}", "",
                                    "RUTA A LA MEDIDA · ruta cerrada", CLOSED_YOU]
    (block,) = pasted(out)
    assert block.splitlines() == [first, STILL_PREPARED.format(donde=f"{FIX_FOLDER}/: CHG-001.diff"), last]
    assert labels_of(out) == ["PARA TI", "PEGA ESTO"] and err == ""
    for inside in ("encore-", ".encorelab", "allowLegacyEdits", ".jsonl", "D-0"):
        assert inside not in block, inside
    assert not COMMAND.search(block) and (root / FIX_FOLDER / "CHG-001.diff").is_file()


def test_farewell_names_every_prepared_file_under_their_common_folder(tmp_path):
    root = sub(tmp_path, "arreglo")
    route = fix_done(root)
    card = route["stages"][1]["card"]
    assert card["prepared"] == [f"{FIX_FOLDER}/CHG-001.diff"]
    assert assisted.prepared_where(route) == f"{FIX_FOLDER}/: CHG-001.diff"
    card["prepared"] = [f"{FIX_FOLDER}/CHG-001.diff", f"{FIX_FOLDER}/CHG-002.diff", f"{FIX_FOLDER}/CHG-003.diff"]
    assert assisted.prepared_where(route) == f"{FIX_FOLDER}/: CHG-001.diff, CHG-002.diff y CHG-003.diff"
    card["prepared"] = [f"{FIX_FOLDER}/CHG-001.diff", "_encore_bugs/ventas/bugs/BUG-002/fix/CHG-001.diff"]
    assert assisted.prepared_where(route) == ("_encore_bugs/ventas/bugs/: BUG-001/fix/CHG-001.diff y "
                                              "BUG-002/fix/CHG-001.diff")
    card["prepared"] = ["CHG-001.diff", f"{FIX_FOLDER}/CHG-002.diff"]             # sin carpeta en común
    assert assisted.prepared_where(route) == f"la carpeta del proyecto: CHG-001.diff y {FIX_FOLDER}/CHG-002.diff"
    # sin cambios preparados (se aplicaron, o la ruta no cambia código) la despedida no habla de ellos
    route["stages"][1].update(result="aplicado")
    assert assisted.prepared_where(route) is None
    assert "preparados" not in assisted.farewell_step(route, "si") and "preparados" not in assisted.farewell_step(route, "no")
    other = sub(tmp_path, "informe")
    accepted(other, "saber si es seguro")
    security_done(other)
    assert assisted.prepared_where(assisted.load(other)) is None
    assert pasted(final_answer(other, "si")["text"]) == [f"Anotado: se cumplió. La ruta quedó cerrada.\n{AGAIN}"]


@pytest.mark.parametrize("met, noted", [("si", "Anotado: te sirvió. La ruta quedó cerrada."),
                                        ("en-parte", "Anotado: te sirvió en parte."), ("no", "Anotado: no te sirvió.")])
def test_farewell_uses_the_words_of_the_question_that_was_asked(tmp_path, met, noted):
    root = sub(tmp_path, "al-final")
    accepted(root, "saber si es seguro", exito="al-final")
    security_done(root)
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["text"].endswith("¿Te sirvió lo que recibiste?")
    block = pasted(final_answer(root, met)["text"])[0].splitlines()
    assert block == [noted, AGAIN if met == "si" else MISSING]


def test_resume_tells_the_finished_route_before_the_cycle(tmp_path, capsys):
    from encorelab import memory
    root = sub(tmp_path, "proyecto")                                 # `setup.json` con `mode_chosen: false`
    plain = resume(capsys, root)                                     # antes de la ruta: el `resume` de un proyecto sin ruta
    assert assisted.resume_info(root, StateMachine(root).state) is None and "Ruta a la medida" not in plain
    route = fix_done(root)
    on = assisted.when(route["finished_at"])[:10]
    pending = "La ruta a tu medida terminó. Falta que digas si quedó bien: `encorelab medida next`."
    left = f"Quedaron cambios preparados y sin aplicar en {FIX_FOLDER}/: CHG-001.diff."

    def first(said_):
        return (f"Ruta a la medida: terminó el {on}. Pediste: «{GOAL_FIX}». {said_}. El detalle: "
                "_encore_sdd/ruta-a-la-medida.md.")

    # terminada y sin confirmar: lo mismo, y además la línea de siempre, una sola vez
    lines = resume(capsys, root).splitlines()
    assert lines[2:9] == [LANGUAGE_RULE, "", first("Falta decir si quedó bien"), left, FINISHED_YOU, pending, ""]
    assert lines.count(pending) == 1 and lines.index(pending) < lines.index(memory.ASK_MODE)
    assert lines.count(memory.CYCLE_LATER) == 1 and memory.CYCLE_LATER not in plain
    assert lines.index(memory.CYCLE_LATER) + 1 == next(i for i, line in enumerate(lines) if line.startswith("Ahora: "))
    info = assisted.resume_info(root, StateMachine(root).state)
    assert info == {"open": False, "status": "terminada", "label": "terminada", "confirm": True, "lead": True,
                    "lines": [first("Falta decir si quedó bien"), left, FINISHED_YOU, pending]}
    # confirmada: `resume` la sigue contando, antes del mapa y de las órdenes del ciclo
    final_answer(root, "en-parte")
    lines = resume(capsys, root).splitlines()
    assert lines[:3] == plain.splitlines()[:3] and lines[2] == LANGUAGE_RULE
    assert lines[3:8] == ["", first("Se cumplió en parte"), left, FINISHED_YOU, ""]
    log = "Bitácora completa: _encore_sdd/memoria/bitacora.md"       # la ruta dejó su bitácora: es lo único nuevo
    usual = plain.splitlines()[4:]                                   # todo lo del ciclo sigue igual, después, con una
    now = next(i for i, line in enumerate(usual) if line.startswith("Ahora: "))    # línea que dice que todavía no manda
    assert lines[8:] == [*usual[:now], memory.CYCLE_LATER, *usual[now:], log]
    assert memory.CYCLE_LATER == "Lo que sigue es del ciclo completo: vale solo cuando la persona lo pida."
    order = [next(i for i, line in enumerate(lines) if line.startswith(head))
             for head in ("Ruta a la medida: terminó", "  ▶ init", memory.CYCLE_LATER, "Ahora: ", "PASO A PASO: ",
                          "Falta saber cómo prefiere")]
    assert order == sorted(order) and pending not in lines
    seen = json.loads(resume(capsys, root, "--json"))["assisted"]
    assert seen == {"open": False, "status": "terminada", "label": "terminada", "lead": True,
                    "lines": [first("Se cumplió en parte"), left, FINISHED_YOU]}
    assert not any(COMMAND.search(line) for line in seen["lines"])   # ni un comando: se cuenta desde el archivo
    # el ciclo empezó: la línea ya no va
    assert run_cli(root, "state", "advance", "--force") == 0         # preflight sin fases cerradas: todavía vale
    assert first("Se cumplió en parte") in resume(capsys, root).splitlines()
    assert run_cli(root, "state", "advance", "--force") == 0
    assert assisted.resume_info(root, StateMachine(root).state) is None
    gone = resume(capsys, root)
    assert "Ruta a la medida" not in gone and memory.CYCLE_LATER not in gone


@pytest.mark.parametrize("met, exito, said_", [
    ("si", "si", "Se cumplió"), ("no", "si", "No se cumplió"), ("en-parte", "si", "Se cumplió en parte"),
    ("si", "al-final", "Te sirvió"), ("no", "al-final", "No te sirvió")])
def test_resume_says_how_the_finished_route_ended(tmp_path, capsys, met, exito, said_):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro", exito=exito)
    security_done(root)
    final_answer(root, met)
    lines = assisted.resume_info(root, StateMachine(root).state)["lines"]
    assert len(lines) == 2 and lines[1] == FINISHED_YOU              # sin cambios preparados no hay línea de cambios
    assert lines[0].endswith(f". Pediste: «saber si mi sistema de ventas es seguro». {said_}. El detalle: "
                             "_encore_sdd/ruta-a-la-medida.md.")
    assert resume(capsys, root).splitlines()[4:6] == lines


def test_resume_stops_telling_the_route_when_the_file_no_longer_has_it(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    before = resume(capsys, root)
    accepted(root, "saber si es seguro")
    security_done(root)
    final_answer(root, "si")
    assert "Ruta a la medida: terminó el " in resume(capsys, root)
    # una ruta nueva archiva la anterior: desde ahí `resume` habla de la nueva
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    assert "Ruta a la medida: terminó" not in resume(capsys, root)
    # y una ruta que se dejó no se cuenta: el `resume` vuelve a empezar como el de un proyecto sin ruta
    leave(root)
    assert assisted.resume_info(root, StateMachine(root).state) is None
    after = resume(capsys, root)
    assert "Ruta a la medida" not in after and after.splitlines()[:5] == before.splitlines()[:5]
    assert after.splitlines()[2:4] == [LANGUAGE_RULE, ""] and after.splitlines()[4].startswith("  ▶ init ")


# ---- A1: «la ruta sale igual» tiene una salida más: las mismas etapas, con el pedido de la persona
ASKED = "prefiero que además me expliques por qué pasó"
SAME_OFFER = ("La dejo con las mismas etapas, y los agentes trabajan tomando en cuenta lo que pediste: "
              f"«{ASKED}».")
SAME_CHANGED = ("Cambió respecto de la anterior: las etapas son las mismas; ahora los agentes reciben tu pedido: "
                f"«{ASKED}».")
REJECTED_BRIEF = ("- La persona rechazó una propuesta anterior con este motivo: «{motivo}». Tenlo en cuenta en tu "
                  "trabajo y en lo que le expliques.")
# Las claves con que el commit 3a1f5e2 escribía una versión y una respuesta: lo que se sumó después es opcional
VERSION_KEYS = {"accepted_by", "accepted_via", "decided_at", "inputs", "n", "notices", "origin", "outcome", "proposed_at",
                "reason", "rejected_by", "rejected_via", "rule", "stages", "status", "summary", "terms"}
ANSWER_KEYS = {"at", "by", "from", "id", "signed", "source", "value"}


def same_again(root, reason=ASKED, **respuestas):
    """Ruta de arreglar una falla, propuesta, rechazada con ese motivo y con la segunda vuelta respondida sin cambiar
    nada: queda en el paso «la ruta sale igual». Devuelve ese paso."""
    interview(root, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", **respuestas)
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, reason)
    answer_pending(root)
    step = assisted.next_step(root, AGENTS_ROOT)
    assert (step["step"], step["form"], step["version"]) == ("sin-cambio", "igual", 1)
    return step


def test_same_stages_with_the_request_is_the_first_way_out_of_an_unchanged_route(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")                            # dentro de un asistente: lo firmado pide --by human
    root = sub(tmp_path, "proyecto")
    step = same_again(root)
    # el paso muestra el motivo del rechazo y ofrece, primera en la lista, la salida nueva
    (block,) = pasted(step["text"])
    assert block.splitlines() == [
        "Con lo que me dices, la ruta me sale igual a la que no te sirvió.",
        "¿Qué hacemos? Estas son las salidas:",
        f"1. {SAME_OFFER}",
        "2. Cambiamos algo. Puedo: quitar una etapa, entregarte otro tipo de resultado, partir de nuevo desde lo que "
        "quieres lograr o armarla con otro equipo.",
        "3. La dejamos."]
    assert "otros agentes" not in step["text"] and "encore-" not in block and not COMMAND.search(block)
    after = step["text"][step["text"].index("\nDESPUÉS: "):].splitlines()
    assert after[1:3] == ["DESPUÉS: según lo que diga:", "  encorelab medida answer mismas si"]
    assert "  Para armarla con otro equipo: encorelab medida propose --stages <agente,agente> (revísala antes con " \
           "encorelab medida check --stages <agente,agente>)" in after
    assert next(line for line in after if line.startswith("TEMAS: ")).startswith("TEMAS: mismas = si · quitar = ")
    assert step["topics"][0] == {"topic": "mismas", "values": ["si"], "can": SAME_OFFER[:-1]}
    with rejected(1, "esta propuesta es igual a la versión 1, que la persona rechazó"):      # todavía no la eligió
        assisted.do_propose(root, AGENTS_ROOT)
    # la elige: es una respuesta de la vuelta, no pide --by human y no anula ninguna otra
    before = assisted.load(root)
    out, err = said(capsys, root, "answer", "mismas", "si")
    assert out.splitlines()[:3] == ["✓ mismas: Sí, con las mismas etapas", "", "RUTA A LA MEDIDA · esto entendí"]
    assert "Dejaron de valer" not in out and err == ""
    route = assisted.load(root)
    assert route["interview"]["answers"] == before["interview"]["answers"]
    assert route["interview"]["base"] == before["interview"]["base"]
    chosen = route["interview"]["followups"][-1]
    assert {k: chosen[k] for k in ("round", "topic", "value", "source")} == {
        "round": 2, "topic": "mismas", "value": "si", "source": "persona"}
    assert chosen["question"] == SAME_OFFER[:-1] and route["interview"]["followups"][:-1] == before["interview"]["followups"]
    assert assisted.shape_problems(route) == [] and assisted._step_of(route) == "entendido"
    # con ella, `propose` arma la versión siguiente con las mismas etapas, y la propuesta dice qué cambió
    res = told(capsys, root, "propose")
    assert (res["version"], res["stages"]) == (2, ["encore-debugger", "encore-debugger-fix"])
    lines = pasted(res["text"])[0].splitlines()
    assert lines[2:4] == [f"Objetivo: «{GOAL_FIX}».", SAME_CHANGED] and lines[4].startswith("Aviso: ")
    # aceptar, empezar: el encargo de cada etapa lleva el motivo
    said(capsys, root, "accept", "--by", "human")
    for n in (1, 2):
        brief = start(root)["brief"].splitlines()
        assert REJECTED_BRIEF.format(motivo=ASKED) in brief[brief.index("ENCARGO:"):], n
        if n == 1:
            close(root, fulfil(root, stage_of(root, 1)))
    # el archivo de ruta guarda la versión 1 rechazada con su motivo y la 2 aceptada
    route = assisted.load(root)
    assert [(v["n"], v["status"], v["reason"]) for v in route["versions"]] == [(1, "rechazada", ASKED), (2, "aceptada", None)]
    assert route["versions"][0]["inputs"]["stages"] == route["versions"][1]["inputs"]["stages"]
    assert assisted.shape_problems(route) == [] and "mismas etapas" in readable_text(root)       # y la bitácora lo cuenta


def test_same_stages_is_only_an_answer_of_the_unchanged_step(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    # en la primera vuelta no toca: ni a medio entrevistar, ni con la entrevista completa, ni con la propuesta armada
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
    with rejected(1, "la pregunta «mismas» no toca ahora. La que toca es «tienes-aqui»: encorelab medida next"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    answer_pending(root, necesitas="arreglar", resultado="cambios", limites="nada")
    with rejected(1, "la pregunta «mismas» no toca ahora. Mira el paso que toca con: encorelab medida next"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(root, AGENTS_ROOT)
    with rejected(1, "la propuesta ya está armada"):                 # T2, como cualquier otra respuesta
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    # ni mientras falta una pregunta de la segunda vuelta
    redo(root, ASKED)
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["num"] is None
    with rejected(1, "la pregunta «mismas» no toca ahora. La que toca es «quitar»"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    answer_pending(root)
    # en el paso: solo «si», y la responde la persona (no se deduce)
    with rejected(2, "'no' no es una respuesta de «mismas». Vale: si"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "no")
    with rejected(2, "«mismas» no se deduce: la responde la persona"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", "si", deduced=True)
    with rejected(2, "falta la respuesta: encorelab medida answer mismas <valor>"):
        assisted.do_answer(root, AGENTS_ROOT, "mismas", " ")
    assert assisted._same_stages(assisted.load(root)) is False
    res = assisted.do_answer(root, AGENTS_ROOT, "mismas", "Sí, con las mismas etapas")      # por su etiqueta también
    assert (res["value"], res["cleared"], res["step"]) == ("si", [], "entendido")
    assert assisted.do_answer(root, AGENTS_ROOT, "mismas", "1")["value"] == "si"            # repetirla no la duplica
    route = assisted.load(root)
    assert [f["topic"] for f in route["interview"]["followups"]].count("mismas") == 1
    assert "mismas" not in assisted.correctable(route) and "mismas" in assisted._all_ids()
    # sin etapas esa salida no existe
    other = sub(tmp_path, "sin-etapas")
    interview(other, "saber si es seguro")
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other)
    answer_pending(other)
    route = assisted.load(other)
    assisted._put(route, "excluir", ["encore-sereno"])
    assisted.save(other, route)
    step = assisted.next_step(other, AGENTS_ROOT)
    assert (step["step"], step["form"]) == ("sin-cambio", "sin-etapas")
    assert "mismas" not in [t["topic"] for t in step["topics"]] and "mismas" not in step["text"]
    assert pasted(step["text"])[0].splitlines()[1].startswith("¿Qué cambiamos? Puedo: ")
    assert pasted(step["text"])[0].endswith(" o armarla con otro equipo. Si prefieres, la dejamos.")
    with rejected(1, "la pregunta «mismas» no toca ahora"):
        assisted.do_answer(other, AGENTS_ROOT, "mismas", "si")


def test_a_later_redo_leaves_the_same_stages_answer_behind(tmp_path):
    root = sub(tmp_path, "proyecto")
    same_again(root)
    assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assert assisted.do_propose(root, AGENTS_ROOT)["version"] == 2
    redo(root, "ahora quiero además un resumen corto")
    route = assisted.load(root)
    assert route["round"] == 3 and assisted._same_stages(route) is False     # como las demás respuestas de la vuelta
    answer_pending(root)
    step = assisted.next_step(root, AGENTS_ROOT)                     # sale igual otra vez, y ofrece la salida con el motivo nuevo
    assert (step["step"], step["form"]) == ("sin-cambio", "igual")
    assert "1. La dejo con las mismas etapas, y los agentes trabajan tomando en cuenta lo que pediste: «ahora quiero " \
           "además un resumen corto»." in pasted(step["text"])[0].splitlines()
    with rejected(1, "esta propuesta es igual a la versión"):
        assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    assert "ahora los agentes reciben tu pedido: «ahora quiero además un resumen corto»." in assisted.render_proposal(route)
    assert [v["status"] for v in route["versions"]] == ["rechazada", "rechazada", "propuesta"]
    assert [f["round"] for f in route["interview"]["followups"] if f["topic"] == "mismas"] == [2, 3]
    assert assisted.shape_problems(route) == []


def changed_of(root):
    """La línea «Cambió respecto de la anterior» de la propuesta que está armada, o `None` si no la trae."""
    lines = [line for line in assisted.render_proposal(assisted.load(root)).splitlines() if line.startswith("Cambió ")]
    assert len(lines) <= 1
    return lines[0] if lines else None


def test_every_proposal_after_a_rejection_says_what_changed(tmp_path):
    lead = "Cambió respecto de la anterior: "
    # sale una etapa
    root = sub(tmp_path, "quitar")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) is None                                  # la primera no sigue a ningún rechazo
    redo(root, "es mucho")
    answer_pending(root, quitar="encore-extract-soul")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) == lead + "sale El que saca la esencia."
    lines = assisted.render_proposal(assisted.load(root)).splitlines()
    assert lines.index(changed_of(root)) == lines.index("Objetivo: «quiero entender qué hace mi sistema».") + 2
    # entra una etapa (algo que se suma)
    root = sub(tmp_path, "sumar", db=True)
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "falta la base de datos")
    answer_pending(root, agregar="base-de-datos")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) == lead + "entra El Bodeguero."
    # otro tipo de resultado: cambia lo que se recibe y, con eso, las etapas
    root = sub(tmp_path, "resultado")
    interview(root, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "solo quiero saber qué pasa")
    answer_pending(root, otro_resultado="informe")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) == lead + "sale El que corrige la falla; ahora recibes un informe."
    # el objetivo dicho de nuevo, con las mismas etapas (la corrida real): se dice las dos cosas
    root = sub(tmp_path, "objetivo")
    same_again(root)
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "que mi tienda cobre bien y saber por qué falló")
    answer_pending(root, necesitas="arreglar", resultado="cambios")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) == lead + "el objetivo es otro; las etapas son las mismas."
    # el alcance
    root = sub(tmp_path, "alcance")
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "solo me importan los cobros")
    answer_pending(root)
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")
    answer_pending(root, alcance_parte="los cobros")
    assisted.do_propose(root, AGENTS_ROOT)
    assert changed_of(root) == lead + "las etapas son las mismas; ahora se ve solo una parte."
    assert "Alcance: solo «los cobros»." in assisted.render_proposal(assisted.load(root)).splitlines()
    for text in (changed_of(root),):                                 # lo lee la persona: sin nombres internos
        assert "encore-" not in text and not COMMAND.search(text)


def test_stage_brief_carries_the_three_latest_rejection_reasons(tmp_path):
    root = sub(tmp_path, "sin-rechazos")
    accepted(root, "saber si es seguro")
    assert "rechazó" not in start(root)["brief"]                      # sin rechazos, el encargo no cambia
    # cuatro rechazos, de cualquier tipo: van los tres más recientes, del último hacia atrás
    root = sub(tmp_path, "cuatro", db=True)
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "motivo uno")
    answer_pending(root, agregar="base-de-datos")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "motivo dos")
    answer_pending(root)
    assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "motivo tres")
    answer_pending(root)
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "parte")
    answer_pending(root, alcance_parte="los cobros")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "motivo cuatro")
    answer_pending(root)
    assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert assisted.rejection_reasons(route) == ["motivo cuatro", "motivo tres", "motivo dos"]
    brief = start(root)["brief"].splitlines()
    told_ = [line for line in brief if "rechazó" in line]
    assert told_ == [REJECTED_BRIEF.format(motivo=m) for m in ("motivo cuatro", "motivo tres", "motivo dos")]
    at = brief.index(told_[0])
    assert brief.index("ENCARGO:") < at < brief.index(next(line for line in brief if line.startswith("- Explícale")))
    assert assisted.next_step(root, AGENTS_ROOT)["brief"] == "\n".join(brief)        # una sesión nueva lee lo mismo


def test_route_file_written_before_these_keys_still_loads_and_gets_the_new_way_out(tmp_path):
    # Las claves nuevas son opcionales (`kept` en la respuesta `modo`, `applies` en una versión) y la salida nueva es
    # una respuesta más de la vuelta: un archivo como los que escribía el commit 3a1f5e2 no trae nada de eso.
    root = sub(tmp_path, "proyecto")
    same_again(root, modo="seguidas")
    route = assisted.load(root)
    # 1.8: una versión con avisos trae además `notice_codes` (los avisos por su código), que también es opcional
    assert set(route["versions"][0]) - {"notice_codes"} == VERSION_KEYS
    assert all(set(answer) == ANSWER_KEYS for answer in route["interview"]["answers"])
    assert {f["topic"] for f in route["interview"]["followups"]} <= set(assisted.FOLLOWUPS)
    assert set(route["interview"]) == {"answers", "skipped", "followups", "base"}
    # ese archivo carga, y desde ahí el camino nuevo se recorre entero
    assert assisted.shape_problems(route) == [] and assisted.next_step(root, AGENTS_ROOT)["topics"][0]["topic"] == "mismas"
    assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(root, AGENTS_ROOT)
    assert assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")["mode"] == "seguidas"
    route = assisted.load(root)
    assert set(route["versions"][1]) - {"notice_codes"} == VERSION_KEYS and assisted.shape_problems(route) == []
    # con las claves nuevas puestas tampoco hay nada que objetar a su forma
    route["versions"][1]["applies"] = True
    assisted.answer_of(route, "modo")["kept"] = True
    assert assisted.shape_problems(route) == []


# ------------------------------------------------------------------ vuelta 6, Parte B: los textos que ve la persona
def with_primary(root, name):
    """Anota en `setup.json` el asistente principal del proyecto, como lo deja `encorelab init --primary <nombre>`."""
    path = root / ENCORE_DIR / "setup.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["models"] = {"primary": name}
    write_json(path, data)
    return root


DID = "Leí el sistema y dejé escrito lo que hace."     # un «Hizo» sin nombres internos, para mirar el bloque entero


# ---- B1: las decisiones del resumen final, en palabras y con quién hacía la etapa
def test_final_summary_tells_each_decision_with_the_alias_of_its_stage(tmp_path, capsys):
    from encorelab import decisions
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    start(root)
    decide_now(root, "encore-scout", "¿Leo también las pruebas?")
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True, summary=DID))
    start(root)
    assert "encore-challenger" not in assisted.FICHA_TEXT            # un subagente sin ficha: se nombra la etapa
    decide_now(root, "encore-challenger", "¿Dejo fuera los reportes?")
    out, _ = said(capsys, root, "close", "--handoff", str(deliver(root, "encore-extract-soul", [ESENCIA], summary=DID)))
    (block,) = pasted(out)
    lines = block.splitlines()
    at = lines.index("Se tomaron 2 decisiones sin preguntarte:")
    assert lines[at + 1:at + 4] == ["  · El Sapo: ¿Leo también las pruebas? → sí, sigo",
                                    f"  · {SOUL}: ¿Dejo fuera los reportes? → sí, sigo", ASK_ME]
    ids = [d["id"] for d in decisions.load(root)]
    assert ids == ["D-001", "D-002"] and INTERNAL.search(block) is None          # ni códigos ni nombres internos
    assert "decisiones-piloto" not in block and "Para revisar" not in block      # la última línea no manda a un archivo
    # cómo se cambia una va en el PARA TI, para el asistente, y solo si ella lo pide
    you = lines_of(out, "PARA TI")[0]
    assert you.endswith("se ven con: encorelab decide list. Una se cambia solo si ella lo pide: encorelab decide review "
                        "<id> --change \"<lo que ella dijo>\" --by human.")
    assert run_cli(root, "decide", "review", ids[1], "--change", "no, los reportes sí van", "--by", "human") == 0
    assert decisions.load(root)[1]["review"]["value"] == "no, los reportes sí van"   # ese comando existe tal cual
    # una sola decisión se dice en singular
    one = sub(tmp_path, "una")
    accepted(one, "saber si mi sistema de ventas es seguro")
    start(one)
    decide_now(one, "encore-sereno")
    lines = pasted(close(one, deliver(one, "encore-sereno", [SEGURIDAD], claims=True, summary=DID))["text"])[0].splitlines()
    at = lines.index("Se tomó 1 decisión sin preguntarte:")
    assert lines[at + 1:at + 3] == ["  · El Sereno: ¿Sigo con lo que hay? → sí, sigo", ASK_ME]
    # y sin ninguna, el PARA TI no nombra esos comandos
    calm = sub(tmp_path, "sin-decisiones")
    accepted(calm, "saber si mi sistema de ventas es seguro")
    start(calm)
    text = close(calm, deliver(calm, "encore-sereno", [SEGURIDAD], claims=True))["text"]
    assert "decide" not in text and "sin preguntarte" not in text


# ---- B2: las decisiones de la tarjeta de una etapa, hasta tres y sin archivo
def test_stage_card_tells_up_to_three_decisions_in_words(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    for i in range(1, 5):
        decide_now(root, "encore-scout", f"¿Pregunta {i}?")
    read_inventory(root)
    out, _ = said(capsys, root, "close", "--handoff",
                  str(deliver(root, "encore-scout", [INVENTARIO], claims=True, summary=DID)))
    (block,) = pasted(out)
    lines = block.splitlines()
    at = lines.index("Decidió sin preguntarte:")
    assert lines[at + 1:at + 5] == ["  · ¿Pregunta 1? → sí, sigo", "  · ¿Pregunta 2? → sí, sigo",
                                    "  · ¿Pregunta 3? → sí, sigo", "  · y 1 más"]
    assert INTERNAL.search(block) is None and "El detalle:" not in block and "decisiones-piloto" not in block
    card = stage_of(root)["card"]
    assert card["decisions"] == ["D-001", "D-002", "D-003", "D-004"]             # el dato de la tarjeta sigue entero
    assert card["decisions_file"] == "_encore_sdd/memoria/decisiones-piloto.md"
    # con tres o menos se dicen todas, sin «y N más»
    route = assisted.load(root)
    route["stages"][0]["card"]["decisions"] = card["decisions"][:3]
    lines = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    at = lines.index("Decidió sin preguntarte:")
    assert lines[at + 1:at + 4] == [f"  · ¿Pregunta {i}? → sí, sigo" for i in (1, 2, 3)]
    assert not any(line.startswith("  · y ") for line in lines)
    # sin decisiones no hay línea
    route["stages"][0]["card"]["decisions"] = []
    assert "Decidió" not in assisted.render_stage_summary(root, route, route["stages"][0])


# ---- B3: las entregas nombran una vez la carpeta que comparten, y los archivos de datos no van en los bloques
def test_deliveries_name_the_shared_folder_once_and_leave_data_files_out(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    folder = "_encore_sdd/seguridad"
    files = [SEGURIDAD, *(f"{folder}/parte-{i}.md" for i in range(1, 7))]        # siete, en una misma carpeta
    data = ["_encore_sdd/claims/encore-sereno.jsonl", ".encorelab/security-legacy.json"]
    assert (root / data[1]).is_file()
    res = close(root, deliver(root, "encore-sereno", files, claims=True, summary=DID, artifacts=[*files, *data]))
    route = assisted.load(root)
    card = route["stages"][0]["card"]
    assert card["artifacts"] == [*files, *data]                      # el archivo de ruta los trae todos
    said_ = f"Entregó, en {folder}/: legado.md, parte-1.md, parte-2.md, parte-3.md, parte-4.md, parte-5.md y 1 más"
    assert assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2] == said_
    (block,) = pasted(res["text"])
    assert f"     {said_}" in block.splitlines()                     # el tope y el «y N más» de siempre
    assert block.count(f"{folder}/") == 1 and INTERNAL.search(block) is None
    assert block.splitlines()[-4] == DETAIL
    assert f"{len(card['artifacts']) - 3} más" in readable_text(root)            # la copia para leer los cuenta todos
    # pocos archivos: van en la última línea, con la carpeta una vez; el de datos no se nombra, y la copia sí lo trae
    card["artifacts"] = [SEGURIDAD, f"{folder}/resumen.md", data[0]]
    assisted.save(root, route)
    final = assisted.render_final(root, route)
    assert final.splitlines()[-3:-1] == [f"Tus entregas quedaron en {folder}/: legado.md y resumen.md.", DETAIL]
    assert ".jsonl" not in final and data[0] in readable_text(root)
    assert assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2] == (
        f"Entregó, en {folder}/: legado.md y resumen.md")
    # uno solo se nombra entero; sin carpeta común, cada uno con la suya; y solo datos, no hay línea
    card["artifacts"] = [SEGURIDAD, data[0]]
    assert assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2] == f"Entregó: {SEGURIDAD}"
    card["artifacts"] = ["docs/a.md", "b.md"]
    assert assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()[2] == "Entregó: docs/a.md y b.md"
    card["artifacts"] = data
    assert "Entregó" not in assisted.render_stage_summary(root, route, route["stages"][0])
    assert assisted._for_person(["a.md", "b.JSON", "c.jsonl", "d.json.md"]) == ["a.md", "d.json.md"]
    # en el resumen final, la etapa siguiente que entrega en la misma carpeta lo dice así y no la repite
    two = sub(tmp_path, "dos")
    route = two_stages_done(two, {"summary": DID}, {"summary": DID})
    route["stages"][0]["card"]["artifacts"] = [f"_encore_sdd/lectura/parte-{i}.md" for i in range(1, 4)]
    route["stages"][1]["card"]["artifacts"] = ["_encore_sdd/lectura/esencia.md", "_encore_sdd/lectura/notas/uno.md"]
    lines = assisted.render_final(two, route).splitlines()
    assert lines[3] == "     Entregó, en _encore_sdd/lectura/: parte-1.md, parte-2.md y parte-3.md"
    assert lines[5] == "     Entregó, en la misma carpeta: esencia.md y notas/uno.md"
    assert "\n".join(lines).count("_encore_sdd/lectura/") == 1


# ---- B4: lo que hizo una etapa no se corta a mitad de frase
def test_what_a_stage_did_is_cut_at_the_end_of_a_sentence():
    cut = assisted._cut_whole
    text = "Revisé los cobros. ¿Hay claves a la vista? No encontré ninguna. Quedó «todo en orden». Falta la base."
    assert cut(text, 200) == text                                    # lo que cabe queda tal cual
    assert cut(text, 60) == "Revisé los cobros. ¿Hay claves a la vista?"         # una pregunta también cierra oración
    assert cut(text, 70) == "Revisé los cobros. ¿Hay claves a la vista? No encontré ninguna."
    assert cut(text, 90) == "Revisé los cobros. ¿Hay claves a la vista? No encontré ninguna. Quedó «todo en orden»."
    assert cut("Revisé la versión 3.5 del sistema, etc. y no hay fallas. Fin del informe.", 60) == (
        "Revisé la versión 3.5 del sistema, etc. y no hay fallas.")    # ni un decimal ni una abreviatura cierran oración
    for top in range(20, 100):
        shown = cut(text, top)
        assert len(shown) <= top and (shown.endswith((".", "?", "».")) or shown.endswith("…"))
    # ni la primera oración cabe: en una etapa anterior del resumen final va entera; en lo demás, el corte entre palabras
    assert cut(text, 10, True) == "Revisé los cobros." and cut(text, 10) == assisted._cut(text, 10) == "Revisé…"
    assert cut("  varias   líneas\n en una. ", 80) == "varias líneas en una." and cut(None, 80) == ""


def test_final_summary_shortens_what_earlier_stages_did_by_whole_sentences(tmp_path):
    root = sub(tmp_path, "proyecto")
    sentence = "Leí cada parte del sistema y anoté qué hace con palabras del negocio."
    long = " ".join([sentence] * 7)
    assert len(long) > 400
    route = two_stages_done(root, {"summary": long}, {"summary": long})
    first, last = (stage["summary"] for stage in route["stages"])
    assert first == last == " ".join([sentence] * 5) and len(first) <= 400       # lo que se guarda: oraciones enteras
    lines = assisted.render_final(root, route).splitlines()
    assert lines[2] == f"  1. El Sapo: {sentence} {sentence}" and len(f"{sentence} {sentence}") <= 160
    assert lines[3] == f"  2. {SOUL}: {last}"                         # la última va entera: su tarjeta no se mostró
    assert "…" not in lines[2] + lines[3]


# ---- B5: los riesgos y lo abierto que no se muestran están en la copia para leer, y el resumen final los pone por línea
def test_risks_beyond_the_ones_shown_point_to_the_readable_copy(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    read_inventory(root)
    risks, opens = [f"Riesgo número {i}" for i in range(1, 6)], [f"¿Duda {i}?" for i in range(1, 5)]
    res = close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True, summary=DID, risks=risks,
                              open_questions=opens))
    card = stage_of(root)["card"]
    assert (card["risks"], card["open_questions"]) == (risks, opens)             # la tarjeta los guarda todos
    (block,) = pasted(res["text"])
    where = "_encore_sdd/ruta-a-la-medida.md"
    # el archivo se nombra una vez en el bloque: la segunda línea dice «el mismo archivo»; las dos terminan en punto
    assert f"Riesgos: Riesgo número 1 · Riesgo número 2 · Riesgo número 3 · y 2 más, en {where}." in block.splitlines()
    assert "Quedó abierto: ¿Duda 1? · ¿Duda 2? · ¿Duda 3? · y 1 más, en el mismo archivo." in block.splitlines()
    assert block.count(where) == 1
    readable = readable_text(root)
    assert all(item in readable for item in (*risks, *opens))        # y ese archivo los trae todos
    assert f"- Etapa 1 (El Sapo) · Riesgos: {' · '.join(risks)}.\n" in readable
    assert f"- Etapa 1 (El Sapo) · Quedó abierto: {' · '.join(opens)}\n" in readable
    # en el resumen final van uno por línea, no encadenados con «·»
    start(root)
    res = close(root, deliver(root, "encore-extract-soul", [ESENCIA], summary=DID, risks=risks[:2], open_questions=opens[:1]))
    lines = pasted(res["text"])[0].splitlines()
    at = lines.index("     Riesgos:")
    # ahí el archivo se nombra una sola vez, en la línea «El detalle de la ruta está en…»: lo demás manda a ese detalle
    more = "más, en el detalle de la ruta."
    assert lines[at + 1:at + 5] == [*(f"       · Riesgo número {i}." for i in (1, 2, 3)), f"       · y 2 {more}"]
    at = lines.index("     Quedó abierto:")
    assert lines[at + 1:at + 5] == [*(f"       · ¿Duda {i}?" for i in (1, 2, 3)), f"       · y 1 {more}"]
    assert lines[at + 6:at + 10] == ["     Riesgos:", "       · Riesgo número 1.", "       · Riesgo número 2.",
                                     "     Quedó abierto: ¿Duda 1?"]              # uno solo va en su misma línea
    assert pasted(res["text"])[0].count(where) == 1 and f"El detalle de la ruta está en {where}." in lines
    assert not any(" · Riesgo" in line or " · ¿Duda" in line for line in lines if not line.startswith("       · "))
    # con otra carpeta de salida, se nombra esa
    other = sub(tmp_path, "otra-salida")
    sm = StateMachine(other)
    sm.state["output_folder"] = "salida"
    sm.save()
    accepted(other, "quiero entender qué hace mi sistema", limites="nada")
    start(other)
    (other / "salida" / "inventory.md").write_text(
        (other / "salida" / "inventory.md").read_text(encoding="utf-8") + "\n## Lectura del Scout\n\nVende.\n",
        encoding="utf-8")
    res = close(other, deliver(other, "encore-scout", ["salida/inventory.md"], claims=True, risks=risks))
    assert "y 2 más, en salida/ruta-a-la-medida.md" in pasted(res["text"])[0]
    assert all(item in (other / "salida" / "ruta-a-la-medida.md").read_text(encoding="utf-8") for item in risks)
    # una tarjeta de la versión anterior, que guardaba solo tres: carga y se muestra sin inventar más
    route = assisted.load(root)
    route["stages"][0]["card"]["risks"] = risks[:3]
    assisted.save(root, route)
    assert assisted.shape_problems(assisted.load(root)) == []
    assert "más, en" not in assisted.render_stage_summary(root, route, route["stages"][0]).split("Quedó abierto")[0]


# ---- B6: el comando para volver, según el asistente principal del proyecto
@pytest.mark.parametrize("primary, sign", [("claude", "/"), ("gemini", "/"), ("codex", "$")])
def test_slash_command_follows_the_primary_assistant_of_the_project(tmp_path, capsys, primary, sign):
    route_cmd, cycle_cmd = f"{sign}encorelab medida", f"{sign}encorelab"
    other = "$encorelab" if sign == "/" else "/encorelab"            # la forma del otro asistente: no se nombra
    root = with_primary(sub(tmp_path, "proyecto"), primary)
    assert (assisted.primary_of(root), assisted.slash_route(root), assisted.slash_cycle(root)) == (
        primary, route_cmd, cycle_cmd)
    text = assisted.status_view(root, AGENTS_ROOT)["text"]
    assert f"Para armar una, escribe {route_cmd} en tu asistente." in text and other not in text
    capsys.readouterr()
    assert run_cli(root, "rutas", "medida") == 0
    about = capsys.readouterr().out
    assert f"  Cómo empezar: escribe {route_cmd} en tu asistente.\n" in about and other not in about
    # el resumen final y la despedida
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    (block,) = pasted(close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))["text"])
    assert block.split("\n\n")[0].splitlines()[-1] == (
        f"Si quieres otra ruta a tu medida (por ejemplo, para trabajar lo que apareció aquí): {route_cmd}. Para rehacer "
        f"o renovar el sistema completo: {cycle_cmd}.")
    assert other not in block and "Codex" not in block
    res = assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert pasted(res["text"]) == ["Anotado: se cumplió. La ruta quedó cerrada.\n"
                                   f"Si quieres otra ruta a tu medida, escribe {route_cmd}."]
    text = assisted.status_view(root, AGENTS_ROOT)["text"]
    assert f"Para armar otra: escribe {route_cmd} en tu asistente" in text and other not in text
    # si faltó algo, la despedida ofrece otra ruta con el mismo comando
    partly = with_primary(sub(tmp_path, "en-parte"), primary)
    accepted(partly, "saber si mi sistema de ventas es seguro")
    security_done(partly)
    res = assisted.do_answer(partly, AGENTS_ROOT, "exito-final", "en-parte", by="human", via="asistente")
    assert f"te armo otra ruta con lo que faltó: escribe {route_cmd} y cuéntame." in pasted(res["text"])[0]
    assert other not in res["text"]
    # la pregunta de copiar los archivos y el desenlace sin ruta
    away = with_primary(sub(tmp_path, "fuera", code=False), primary)
    assisted.do_answer(away, AGENTS_ROOT, "objetivo", "mejorar el sistema de la bodega")
    step = assisted.do_answer(away, AGENTS_ROOT, "tienes", "sistema-fuera")["next"]
    assert f"Cuando los copies, escribe {route_cmd} y partimos de nuevo." in pasted(step["text"])[0]
    assert other not in step["text"] and assisted.next_step(away, AGENTS_ROOT)["text"] == step["text"]
    step = assisted.do_answer(away, AGENTS_ROOT, "copiar", "esperar")["next"]
    assert f"Cópialos aquí y escribe {route_cmd}: partimos de nuevo." in pasted(step["text"])[0]
    assert other not in pasted(step["text"])[0] and assisted.next_step(away, AGENTS_ROOT)["text"] == step["text"]


def test_slash_command_names_both_forms_only_when_the_assistant_is_unknown(tmp_path):
    root = sub(tmp_path, "proyecto")
    both = (assisted.SLASH_BOTH, assisted.SLASH_CYCLE)
    assert both == ("/encorelab medida (en Codex, $encorelab medida)", "/encorelab (en Codex, $encorelab)")
    assert (assisted.slash_route(root), assisted.slash_cycle(root)) == both      # `setup.json` no lo anota
    for setup in ({"models": {"primary": "otro"}}, {"models": {"primary": 3}}, {"models": "claude"}, {"models": {}}):
        write_json(root / ENCORE_DIR / "setup.json", setup)
        assert assisted.primary_of(root) is None and (assisted.slash_route(root), assisted.slash_cycle(root)) == both
    (root / ENCORE_DIR / "setup.json").write_text("{ esto no es JSON", encoding="utf-8")
    assert assisted.primary_of(root) is None and assisted.slash_route(root) == both[0]
    (root / ENCORE_DIR / "setup.json").unlink()
    assert assisted.primary_of(root) is None and assisted.slash_cycle(root) == both[1]
    assert (assisted.slash_route(), assisted.slash_cycle()) == both              # sin proyecto, también
    # con el ciclo completo ya empezado no se puede armar otra ruta: la última línea solo ofrece seguir el ciclo
    done = with_primary(sub(tmp_path, "con-ciclo"), "codex")
    accepted(done, "saber si mi sistema de ventas es seguro")
    security_done(done)
    sm = StateMachine(done)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    last = assisted.render_final(done, assisted.load(done)).splitlines()[-1]
    assert last == "Para seguir con el ciclo completo: $encorelab." and "medida" not in last


# ---- B7: los avisos de cambios, en simple; el permiso y su archivo van al asistente
@pytest.mark.parametrize("allowed", [False, True], ids=["sin-permiso", "con-permiso"])
def test_change_notices_speak_plainly_and_the_permission_goes_to_the_assistant(tmp_path, allowed):
    root = sub(tmp_path, "proyecto")
    allow_edits(root, allowed)
    interview(root, NEUTRAL, necesitas="arreglar", resultado="cambios")
    notice = assisted.N_APLICA if allowed else assisted.N_CAMBIOS
    assert assisted.do_propose(root, AGENTS_ROOT)["notices"] == [notice]
    step = assisted.next_step(root, AGENTS_ROOT)
    (block,) = pasted(step["text"])
    assert f"Aviso: {notice}" in block.splitlines() and INTERNAL.search(block) is None
    assert all(line.endswith(".") for line in block.splitlines() if line.startswith("Aviso: "))
    you = lines_of(step["text"], "PARA TI")
    assert you == ["muéstrale la propuesta completa, con la tabla. No la aceptes por ella. "
                   + assisted.PERMISSION_YOU[notice]]
    assert f"allowLegacyEdits en {'false' if allowed else 'true'} en .encorelab/config.json" in you[0]
    assert "antes de que empiece la etapa que hace los cambios; tú no puedes editar ese archivo." in you[0]
    # una ruta que no cambia código no lleva ese aviso ni esa indicación
    other = sub(tmp_path, "seguridad")
    allow_edits(other, allowed)
    interview(other, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(other, AGENTS_ROOT)
    step = assisted.next_step(other, AGENTS_ROOT)
    assert "Aviso:" not in step["text"] and "allowLegacyEdits" not in step["text"]


def test_every_notice_of_a_proposal_ends_with_a_period():
    notices = [value for name, value in vars(assisted).items() if name.startswith("N_") and isinstance(value, str)]
    assert len(notices) >= 3 and assisted.N_CAMBIOS in notices and assisted.N_MEDIR in notices
    for notice in notices:
        assert assisted._sentence(notice).endswith(".") and not assisted._sentence(notice).endswith("..")


def test_final_summary_says_in_plain_words_that_the_prepared_changes_change_nothing_yet(tmp_path):
    root = sub(tmp_path, "proyecto")
    route = walk(root, NEUTRAL, [], necesitas="arreglar", resultado="cambios")
    assert [s["result"] for s in route["stages"]] == [None, "preparado"]
    lines = assisted.render_final(root, route).splitlines()
    said_ = next(line for line in lines if line.startswith("Los cambios quedaron preparados"))
    assert said_ == ("Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta "
                     "que alguien los aplique. Están en _encore_bugs/ventas/bugs/BUG-001/: fix/CHG-001.diff. "
                     "Muéstraselos a quien mantiene tu sistema. En esa misma carpeta quedó tu entrega: bug.md.")
    assert INTERNAL.search("\n".join(lines).replace(route["stages"][0]["summary"], "").replace(
        route["stages"][1]["summary"], "")) is None
    assert "sin aplicar: tú decides" not in "\n".join(lines)


# ---- B8: la cita de la persona se rotula «Pediste»
def test_the_words_of_the_person_are_labelled_as_what_she_asked(tmp_path):
    root = sub(tmp_path, "proyecto")
    goal = "saber si mi sistema de ventas es seguro"
    route = interview(root, goal)
    assert assisted.understood_text(route).splitlines()[1] == f"1. Pediste: «{goal}»."
    assisted.do_propose(root, AGENTS_ROOT)
    assert f"Objetivo: «{goal}»." in assisted.render_proposal(assisted.load(root)).splitlines()      # «Objetivo» queda
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    res = security_done(root)
    assert pasted(res["text"])[0].splitlines()[1] == f"Pediste: «{goal}»"
    everything = "\n".join([res["text"], assisted.understood_text(route), readable_text(root),
                            assisted.status_view(root, AGENTS_ROOT)["text"],
                            *assisted.resume_info(root, StateMachine(root).state)["lines"]])
    assert "Quieres: «" not in everything and "Querías: «" not in everything
    assert f"Objetivo: «{goal}»" in assisted.status_view(root, AGENTS_ROOT)["text"]


# ---- B9: lo que se dedujo sin preguntar se dice con su valor, también lo de la segunda vuelta
def test_understood_says_what_was_deduced_with_its_value(tmp_path):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "tengo código fuente y solo quiero revisar la seguridad")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "alcance", "completo")                 # esta la respondió ella: no se cuenta
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "informe", deduced=True)
    route = answer_pending(root)
    lines = assisted.understood_text(route).splitlines()
    assert lines[4] == ("No te pregunté esto, lo deduje de lo que dijiste: necesitas revisar si es seguro; recibes un "
                        "informe.")
    assert lines[5] == "¿Está bien así, o cambio algo?" and "sin preguntártelo" not in "\n".join(lines)
    # cada cosa deducida, con sus palabras
    other = sub(tmp_path, "todo")
    assisted.do_answer(other, AGENTS_ROOT, "objetivo", "saber si mi sistema de ventas es seguro")
    assisted.do_answer(other, AGENTS_ROOT, "tienes", "sistema-aqui", deduced=True)
    assisted.do_answer(other, AGENTS_ROOT, "alcance", "parte", deduced=True)
    assisted.do_answer(other, AGENTS_ROOT, "alcance-parte", "los cobros", deduced=True)
    assisted.do_answer(other, AGENTS_ROOT, "limites", "nada", deduced=True)
    assisted.do_answer(other, AGENTS_ROOT, "exito-texto", "que no me roben", deduced=True)
    assisted.do_answer(other, AGENTS_ROOT, "explicacion", "terminos", deduced=True)
    route = answer_pending(other)
    assert assisted.understood_text(route).splitlines()[4] == (
        "No te pregunté esto, lo deduje de lo que dijiste: tienes un sistema en esta carpeta; necesitas revisar si es "
        "seguro; vemos solo esta parte: «los cobros»; no hay nada especial que respetar; vas a saber que quedó bien "
        "así: «que no me roben»; te lo explico con algunos términos técnicos.")
    # sin nada deducido no hay línea
    none = sub(tmp_path, "nada")
    route = interview(none, NEUTRAL, necesitas="seguridad")
    assert "lo deduje" not in assisted.understood_text(route)
    # la segunda vuelta: lo que se deduce de su motivo también se dice, después de lo de la entrevista
    again = sub(tmp_path, "segunda")
    interview(again, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(again, AGENTS_ROOT)
    redo(again, "es mucho para mí")
    assisted.do_answer(again, AGENTS_ROOT, "tamano", "mas", deduced=True)
    route = answer_pending(again)
    said_ = next(line for line in assisted.understood_text(route).splitlines() if line.startswith("No te pregunté"))
    assert said_ == "No te pregunté esto, lo deduje de lo que dijiste: necesitas entender qué hace; la quieres más corta."
    assert said_ in pasted(assisted.next_step(again, AGENTS_ROOT)["text"])[0].splitlines()


# ---- B10: la preparación sin IA, en palabras simples y con «y»
def test_proposal_says_what_the_program_does_before_starting_in_plain_words(tmp_path):
    assert set(assisted.PREP_SAYS) == set(assisted.PREP_WORDS)       # cada paso de preparación tiene su frase simple
    lead = "Antes de empezar, EncoreLab revisa tu sistema con un programa, sin IA: "
    expected = [
        ("seguridad", "saber si mi sistema de ventas es seguro", {},
         "hace la lista de lo que hay y busca riesgos de seguridad conocidos."),
        ("velocidad", "el sistema está muy lento", {"limites": "nada"},
         "hace la lista de lo que hay y mide qué tan complejo es el código y cuánto está probado."),
    ]
    for name, goal, answers, words in expected:
        root = sub(tmp_path, name)
        interview(root, goal, **answers)
        assisted.do_propose(root, AGENTS_ROOT)
        shown = assisted.render_proposal(assisted.load(root))
        assert f"{lead}{words}" in shown.splitlines(), shown
        assert "prepara sin IA" not in shown and "(inventario)" not in shown and "escaneo de seguridad." not in shown
    root = sub(tmp_path, "base", db=True)
    interview(root, NEUTRAL, necesitas="base-de-datos")
    assisted.do_propose(root, AGENTS_ROOT)
    line = next(line for line in assisted.render_proposal(assisted.load(root)).splitlines() if line.startswith(lead))
    assert "lee cómo está armada la base de datos" in line and " y " in line and line.endswith(".")
    # sin preparación no hay línea
    idea = sub(tmp_path, "idea", code=False)
    interview(idea, "tengo una idea y quiero aclararla", tienes="idea")
    assisted.do_propose(idea, AGENTS_ROOT)
    assert "Antes de empezar" not in assisted.render_proposal(assisted.load(idea))


# ---- B11: la pregunta de cómo se recorre la ruta
def test_mode_question_says_how_many_stages_and_what_each_way_means(tmp_path):
    assert [value for value, _ in assisted.QUESTIONS["modo"]["options"]] == ["por-etapas", "seguidas"]   # no cambian
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    step = until(root, "modo", limites="nada")
    assert pasted(step["text"]) == [
        "Tu ruta va a tener 2 etapas (te la muestro enseguida). ¿Cómo las recorremos?\n"
        " 1. Por etapas: al terminar cada una te muestro un resumen y espero a que escribas «continuar» (recomendado)\n"
        " 2. Todas las etapas seguidas: las hago una tras otra sin detenerme y tú revisas todo al final"]
    assert "VALORES: 1 = por-etapas · 2 = seguidas" in step["text"].splitlines()
    assert after_line(step["text"]) == "DESPUÉS: encorelab medida answer modo <valor> --by human"


# ---- B12: «Puedes elegir más de una»
def test_questions_with_several_answers_say_choose_more_than_one(tmp_path):
    assert assisted.QUESTIONS["limites"]["text"] == "¿Hay algo que debamos respetar? Puedes elegir más de una."
    texts = [q["text"] for q in (*assisted.QUESTIONS.values(), *assisted.FOLLOWUPS.values())]
    assert not any("marcar" in text for text in texts)
    assert [text for text in texts if "más de una" in text] == [assisted.QUESTIONS["limites"]["text"]]
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero entender qué hace mi sistema")
    step = until(root, "limites")
    assert pasted(step["text"])[0].splitlines()[0] == "¿Hay algo que debamos respetar? Puedes elegir más de una."
    assert after_line(step["text"]) == "DESPUÉS: encorelab medida answer limites <valor,valor>"


# ---- B13: la pregunta de segunda vuelta, en positivo y con los mismos valores
def test_second_round_asks_in_positive_whether_to_change_the_goal(tmp_path):
    spec = assisted.FOLLOWUPS["objetivo-mal"]
    assert (spec["text"], spec["neutral"]) == ("¿Quieres cambiar lo que quieres lograr?", "no")
    assert list(spec["options"]) == [("si", "Sí, quiero cambiarlo"), ("no", "No, está bien así")]
    root = sub(tmp_path, "proyecto")
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    step = redo(root, "quiero que mire con más cuidado las claves")["next"]
    assert step["question"]["id"] == "objetivo-mal"
    assert pasted(step["text"]) == ["¿Quieres cambiar lo que quieres lograr?\n 1. Sí, quiero cambiarlo\n 2. No, está bien así"]
    assert "VALORES: 1 = si · 2 = no" in step["text"].splitlines() and "Entendí mal" not in step["text"]
    # «sí» sigue llevando a escribir de nuevo lo que quiere lograr, como antes
    res = assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "si")
    assert res["next"]["question"]["id"] == "objetivo"
    assert assisted.QUESTION_WORDS["objetivo-mal"] == "si quieres cambiar lo que quieres lograr"


# ---- B14: el PARA TI de «sigue la etapa N de M» termina en punto y fija el orden
def test_next_stage_notice_ends_with_a_period_and_fixes_the_order(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    start(root)
    decide_now(root, "encore-scout")
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    lines = assisted.next_step(root, AGENTS_ROOT)["text"].splitlines()
    assert lines[0] == "RUTA A LA MEDIDA · sigue la etapa 2 de 2"
    assert lines[1] == f"{NEXT_YOU} {assisted._DECISIONS_YOU}" and lines[1].endswith(".") and ".." not in lines[1]
    assert "Primero escribe el bloque en el chat; después corre encorelab medida start." in lines[1]
    assert "Empieza la etapa siguiente ahora" not in lines[1]


# ---- B15: la ruta detenida: un motivo técnico se dice en simple
def test_stopped_route_tells_the_assistant_to_say_a_technical_reason_in_plain_words(tmp_path):
    assert assisted._STOPPED_YOU.endswith("Muéstrale esto (si el motivo es un mensaje técnico, dilo en simple) y termina "
                                          "el turno: no elijas por ella.")
    assert "tal cual" not in assisted._STOPPED_YOU
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    blocked = deliver(root, "encore-sereno", [], status="blocked", open_questions=[OPEN])
    with rejected(1):
        raise assisted.Rejected(close(root, blocked)["text"], 1)
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "detenida" and step["text"].splitlines()[1] == STOPPED_YOU


# ---- B16: las líneas que se suman al encargo
def test_briefs_carry_the_lines_for_plain_words_unapplied_changes_and_two_agents(tmp_path):
    assert assisted.SHOWN_BRIEF == (
        "Lo que la persona lee tal cual sale de tu handoff (`summary`, `risks` y `open_questions`; si dejas la etapa "
        "detenida, el motivo es la primera de `open_questions` o, si no hay, el primero de `risks` o el `summary`) y "
        "de cada decisión que anotes con encorelab decide add (`--question` y `--chosen`): escríbelo en palabras "
        "simples, sin nombres de agentes, sin códigos, sin nombres de archivos internos y sin comandos.")
    assert assisted.PLAIN_BRIEF == (
        "El documento principal va igual, en palabras simples, y nada de lo que ella lee lleva siglas ni palabras en "
        "inglés. Los detalles técnicos (comandos, citas ruta:línea, identificadores) van al final del documento, en "
        "una sección «Para quien lo arregle».")
    assert assisted.APART_BRIEF == (
        "Prueba el cambio en una copia temporal fuera del proyecto y bórrala al cerrar. No le des a la persona comandos "
        "para aplicarlo: el resumen final le dice dónde quedó.")
    assert assisted.AGENT_BRIEF == {
        "encore-sereno": "Si una duda cambia la gravedad (por ejemplo, si el sistema recibe datos de fuera): en una "
                         "ruta por etapas, pregúntasela a la persona en una frase simple; en una ruta seguida, toma el "
                         "peor caso y dilo en el informe.",
        "encore-brainstorm": "Tus partes van seguidas, sin pedir «continuar» entre una y otra: detente solo para "
                             "preguntar lo decisivo."}
    # en simple, y El Sereno
    root = sub(tmp_path, "simple")
    accepted(root, "saber si mi sistema de ventas es seguro", explicacion="simple")
    brief = start(root)["brief"]
    assert f"\n- Explícale a la persona en simple.\n- {assisted.SHOWN_BRIEF}\n- {assisted.PLAIN_BRIEF}\n" in brief
    assert f"\n- {assisted.AGENT_BRIEF['encore-sereno']}\n" in brief
    assert assisted.APART_BRIEF not in brief and assisted.AGENT_BRIEF["encore-brainstorm"] not in brief
    assert brief.index("ENCARGO:") < brief.index(assisted.AGENT_BRIEF["encore-sereno"]) < brief.index("\nCIERRE: ")
    assert assisted.next_step(root, AGENTS_ROOT)["brief"] == brief   # una sesión nueva lee el mismo encargo
    for explained in ("terminos", "detalle"):                        # quien no pidió «en simple» no lleva esa línea
        other = sub(tmp_path, explained)
        accepted(other, "saber si mi sistema de ventas es seguro", explicacion=explained)
        brief = start(other)["brief"]
        assert assisted.PLAIN_BRIEF not in brief
        how = assisted._EXPLAIN_WORDS[explained]                     # K2: la línea de lo que ella lee tal cual va siempre
        assert f"\n- Explícale a la persona {how}.\n- {assisted.SHOWN_BRIEF}\n- Si el SKILL.md de " in brief
    # las etapas que preparan cambios: solo sin permiso para aplicarlos, y solo la etapa que los prepara
    for allowed in (False, True):
        fix = sub(tmp_path, f"arreglar-{allowed}")
        allow_edits(fix, allowed)
        accepted(fix, NEUTRAL, necesitas="arreglar", resultado="cambios")
        assert assisted.APART_BRIEF not in start(fix)["brief"]       # la etapa 1 registra la falla: no prepara cambios
        close(fix, fulfil(fix, stage_of(fix, 1)))
        brief = start(fix)["brief"]
        assert (f"\n- {assisted.APART_BRIEF}\n" in brief) is (not allowed)
        assert (assisted.PERMISO_TEXT[False] in brief) is (not allowed)
    # el equipo de ideas
    idea = sub(tmp_path, "idea", code=False)
    accepted(idea, "tengo una idea y quiero aclararla", tienes="idea")
    brief = start(idea)["brief"]
    assert f"\n- {assisted.AGENT_BRIEF['encore-brainstorm']}\n" in brief and assisted.AGENT_BRIEF["encore-sereno"] not in brief


# ---- B17: la primera pregunta lleva una sola indicación, en el PARA TI y en la REGLA
def test_first_question_gives_one_instruction_about_what_she_already_said(tmp_path):
    assert assisted._FIRST_SAID == (
        "Si ya lo dijo (junto al comando o al pedirte la ruta), no se lo preguntes de nuevo: guárdalo con sus palabras, "
        "solo la parte que dice qué quiere lograr. «Esto entendí» se lo muestra para que lo corrija.")
    root = sub(tmp_path, "proyecto")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert lines_of(step["text"], "PARA TI") == [f"hazle esta pregunta a la persona. {assisted._FIRST_SAID}"]
    rule = lines_of(step["text"], "REGLA")
    assert rule == [assisted.FIRST_RULE] and assisted.FIRST_RULE != assisted.INTERVIEW_RULE
    assert ("Si la persona ya dijo qué quiere lograr, guárdalo con sus palabras y no se lo preguntes de nuevo."
            in assisted.FIRST_RULE)
    for old_words in ("propónselo", "para confirmar", "--deduced"):   # ni la indicación de antes ni otra que la cruce
        assert old_words not in step["text"], old_words
    assert step["text"].count("no se lo preguntes de nuevo") == 2    # la misma, una vez en cada parte
    # las demás preguntas siguen con la regla de la entrevista
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si mi sistema de ventas es seguro")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert lines_of(step["text"], "REGLA") == [assisted.INTERVIEW_RULE] and assisted._FIRST_SAID not in step["text"]
    # y una ruta nueva después de otra: la primera pregunta vuelve con la misma indicación
    again = sub(tmp_path, "otra-vez")
    accepted(again, "saber si mi sistema de ventas es seguro")
    assisted.do_leave(again, AGENTS_ROOT, None, by="human", via="asistente")
    step = assisted.next_step(again, AGENTS_ROOT)
    assert step["question"]["id"] == "objetivo" and assisted._FIRST_SAID in step["text"]
    assert lines_of(step["text"], "REGLA") == [assisted.FIRST_RULE]


# ---- lo de la Parte A, mirado con el principio nuevo: sus bloques tampoco traen nombres internos ni comandos
def test_blocks_of_the_new_ways_out_carry_no_internal_names(tmp_path):
    # A1: «la ruta sale igual», con la salida de las mismas etapas
    root = sub(tmp_path, "igual")
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "quiero que mire con más cuidado las claves")
    answer_pending(root)
    step = assisted.next_step(root, AGENTS_ROOT)
    (block,) = pasted(step["text"])
    assert step["step"] == "sin-cambio" and INTERNAL.search(block) is None and COMMAND.search(block) is None
    assert "encore-sereno" in outside_blocks(step["text"])           # la lista de agentes es para el asistente
    # A4: la despedida con cambios preparados nombra su carpeta una sola vez
    fix = sub(tmp_path, "arreglar")
    walk(fix, NEUTRAL, [], necesitas="arreglar", resultado="cambios")
    route = assisted.load(fix)
    for met in ("si", "en-parte", "no"):
        (block,) = pasted(assisted.farewell_step(route, met, slash="/encorelab medida"))
        assert INTERNAL.search(block) is None and COMMAND.search(block) is None, block
        assert block.count("_encore_bugs/ventas/bugs/BUG-001/") <= 1 and "Codex" not in block


# ------------------------------------------------------------------ vuelta 6, reparación: lo que encontró el revisor
# ---- B9: lo deducido no dice dos veces lo mismo, y un límite escrito a mano no rompe «esto entendí»
def test_deduced_limits_say_the_untouched_parts_only_once(tmp_path):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero arreglar una falla: el cobro se cae")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "limites", "no-tocar,tecnologia", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "no-tocar-cuales", "la facturación", deduced=True)
    route = answer_pending(root)
    line = next(x for x in assisted.understood_text(route).splitlines() if x.startswith("No te pregunté"))
    assert line == ("No te pregunté esto, lo deduje de lo que dijiste: necesitas arreglar algo que falla; recibes los "
                    "cambios para tu código; no se toca: la facturación y la tecnología no se cambia.")
    assert line.count("no se toca") == 1
    # si los límites los dijo ella y solo se dedujo cuáles partes no se tocan, eso sí se dice
    other = sub(tmp_path, "solo-cuales")
    assisted.do_answer(other, AGENTS_ROOT, "objetivo", "quiero arreglar una falla: el cobro se cae")
    assisted.do_answer(other, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(other, AGENTS_ROOT, "resultado", "cambios")
    assisted.do_answer(other, AGENTS_ROOT, "limites", "no-tocar,tecnologia")
    assisted.do_answer(other, AGENTS_ROOT, "no-tocar-cuales", "la facturación", deduced=True)
    route = answer_pending(other)
    line = next(x for x in assisted.understood_text(route).splitlines() if x.startswith("No te pregunté"))
    assert line == ("No te pregunté esto, lo deduje de lo que dijiste: necesitas arreglar algo que falla; no se toca: "
                    "la facturación.")


def test_a_limit_written_by_hand_does_not_break_what_was_understood(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", "quiero arreglar una falla: el cobro se cae")
    assisted.do_answer(root, AGENTS_ROOT, "tienes-aqui", "si")
    assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios", deduced=True)
    assisted.do_answer(root, AGENTS_ROOT, "limites", "tecnologia", deduced=True)
    answer_pending(root)
    data = json.loads(route_file(root).read_text(encoding="utf-8"))
    for answer in data["interview"]["answers"]:
        if answer["id"] == "limites":
            answer["value"] = ["x"]                 # un valor que el kernel no conoce: solo llega editando el archivo
    write_json(route_file(root), data)
    assert assisted._and(["a"]) == "a" and assisted._and(["a", "b", "c"]) == "a, b y c"
    step = assisted.next_step(root, AGENTS_ROOT)
    (block,) = pasted(step["text"])
    assert step["step"] == "entendido"
    assert ("No te pregunté esto, lo deduje de lo que dijiste: necesitas arreglar algo que falla; recibes los cambios "
            "para tu código.") in block.splitlines()
    out, err = said(capsys, root, "next")           # y por la terminal, sin traceback
    assert "RUTA A LA MEDIDA · esto entendí" in out and "Traceback" not in out + err


# ---- la pantalla de `encorelab medida`: lo que falta se dice una sola vez, y las etapas van sin nombres internos
def test_status_screen_says_what_is_missing_once_and_names_no_agent(tmp_path, capsys):
    def screen(root):
        return said(capsys, root)[0].splitlines()

    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada", modo="por-etapas")
    lines = screen(root)                                            # «esto entendí»
    assert [line for line in lines if line.startswith("Falta")] == [lines[-1]]
    assert lines[-1].startswith("Falta que digas si lo que entendí está bien: díselo a tu asistente ")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    answer_pending(root)
    lines = screen(root)                                            # «la ruta sale igual»: antes salían dos «Falta…»
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    assert [line for line in lines if line.startswith("Falta")] == [lines[-1]]
    assert lines[-1].startswith("Falta que digas qué cambiamos en la ruta: díselo a tu asistente ")
    assert "Falta revisar lo que entendí" not in lines
    # con el ciclo ya empezado la última línea no dice qué falta: ahí sí va «Falta revisar lo que entendí»
    sm = StateMachine(root)
    sm.state.update(phase="preflight", completed=["init"])
    sm.save()
    lines = screen(root)
    assert [line for line in lines if line.startswith("Falta")] == ["Falta revisar lo que entendí"]
    # las etapas de una ruta que se recorre: quién las hace, como se le dice a la persona
    other = sub(tmp_path, "arreglar")
    accepted(other, NEUTRAL, necesitas="arreglar", resultado="cambios", modo="por-etapas")
    start(other)
    text = "\n".join(screen(other))
    assert "  ▶ 1. El que registra la falla · en curso desde " in text
    assert "  ○ 2. El que corrige la falla · pendiente" in text
    assert "encore-" not in text


# ---- A2 (mutante V19): si el objetivo nuevo termina en una recomendación, el modo firmado no queda en el archivo
def test_kept_mode_is_dropped_when_the_new_goal_ends_in_a_recommendation(tmp_path):
    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    assert signed_mode(root)[0] == "seguidas"
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root)
    wrong_goal(root)
    res = assisted.do_answer(root, AGENTS_ROOT, "objetivo", NEUTRAL)
    assert res["cleared"] == [] and assisted.answer_of(assisted.load(root), "modo")["kept"] is True
    res = assisted.do_answer(root, AGENTS_ROOT, "necesitas", "documentar")       # lleva a una de las seis rutas
    route = assisted.load(root)
    assert (route["status"], route["outcome"]) == ("terminada", "recomendacion") and res["final"] == "recomendacion"
    assert signed_mode(root) is None and "modo" not in [a["id"] for a in route["interview"]["answers"]]
    assert res["cleared"] == ["modo"] == says_cleared(res)
    assert "kept" not in route_file(root).read_text(encoding="utf-8") and assisted.shape_problems(route) == []


# ---- A1: «esto entendí», después de elegir las mismas etapas, dice que ella lo eligió y nombra su pedido
def test_understood_after_same_stages_says_she_chose_it_and_names_her_request(tmp_path):
    reason = "prefiero que además me expliques por qué pasó"
    root = sub(tmp_path, "proyecto")
    interview(root, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", modo="seguidas")
    before = assisted.understood_text(assisted.load(root))
    assert "Elegiste" not in before
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, reason)
    answer_pending(root)
    assert assisted.next_step(root, AGENTS_ROOT)["step"] == "sin-cambio"
    assert "Elegiste" not in assisted.understood_text(assisted.load(root))       # todavía no eligió nada
    step = assisted.do_answer(root, AGENTS_ROOT, "mismas", "si")["next"]
    (block,) = pasted(step["text"])
    chosen = f"Elegiste dejar las mismas etapas. Los agentes van a trabajar tomando en cuenta lo que pediste: «{reason}»."
    assert step["step"] == "entendido" and block != before
    assert block.splitlines() == [*before.splitlines()[:4], chosen, *before.splitlines()[4:]]
    assert block.splitlines()[-1] == "¿Está bien así, o cambio algo?"
    assert INTERNAL.search(block) is None and COMMAND.search(block) is None
    # si después corrige algo y la ruta ya no sale igual, la frase no va: esa propuesta ya no es «las mismas etapas»
    step = assisted.do_answer(root, AGENTS_ROOT, "otro-resultado", "informe")["next"]
    assert step["step"] == "entendido" and "Elegiste" not in pasted(step["text"])[0]
    # y con la propuesta de las mismas etapas rechazada otra vez, la vuelta nueva parte sin esa respuesta
    other = sub(tmp_path, "otra-vuelta")
    interview(other, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", modo="seguidas")
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other, reason)
    answer_pending(other)
    assisted.do_answer(other, AGENTS_ROOT, "mismas", "si")
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other, "todavía no")
    route = answer_pending(other)
    assert assisted.next_step(other, AGENTS_ROOT)["step"] == "sin-cambio"
    assert "Elegiste" not in assisted.understood_text(route)


# ---- A14: con el permiso para aplicar ya dado, el criterio que se propone tampoco habla de un cambio «preparado»
APPLIED = "tener la falla explicada y el arreglo aplicado en mi código, con sus pruebas"
PREPARED = "tener la falla explicada y el arreglo preparado para revisarlo"


def test_suggested_criterion_says_applied_when_the_permission_is_already_given(tmp_path):
    root = sub(tmp_path, "con-permiso")
    allow_edits(root, True)
    step = fix_interview(root)
    (block,) = pasted(step["text"])
    assert block.splitlines()[0] == f"¿Cómo vas a saber que quedó bien? Te propongo: «{APPLIED}»"
    assert step["question"]["text"] == block.splitlines()[0] and "preparado" not in block
    assisted.do_answer(root, AGENTS_ROOT, "exito", "si")
    answer_pending(root, modo="seguidas")
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "entendido"
    assert f"3. Cómo vas a saber que quedó bien: «{APPLIED}»." in pasted(step["text"])[0]
    shown = pasted(assisted.do_propose(root, AGENTS_ROOT)["text"])[0]
    assert "aplica el arreglo si pasa sus pruebas" in shown and "prepara" not in shown
    route = assisted.load(root)
    assert assisted._applies(route["versions"][-1])
    readable = (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8")
    assert f"- Cómo sabremos que quedó bien: {APPLIED}" in readable and PREPARED not in readable
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert route["success"]["criterion"] == APPLIED                  # el que calza con la propuesta que aceptó
    readable = (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8")
    assert readable.count(APPLIED) == 2 and PREPARED not in readable
    for n in (1, 2):
        start(root)
        res = close(root, fulfil(root, stage_of(root, n)))
    assert pasted(res["text"])[0].splitlines()[-1] == (
        f"Al empezar dijimos cómo ibas a saber que quedó bien: «{APPLIED}». ¿Se cumplió?")
    assert f"Criterio: «{APPLIED}» · falta tu respuesta" in assisted.status_view(root, AGENTS_ROOT)["text"]
    # los otros dos trabajos que entregan cambios, y el criterio que ella escribe, que no cambia
    for need, applied, prepared in (
            ("ordenar", "tener aplicado el primer cambio de orden, con pruebas que muestren que nada se rompe",
             "tener preparado el primer cambio de orden, con pruebas que muestren que nada se rompe"),
            ("rapido", "saber qué lo hace lento y tener aplicada una mejora",
             "saber qué lo hace lento y tener preparada una mejora")):
        other = sub(tmp_path, need)
        route = interview(other, NEUTRAL, necesitas=need, resultado="cambios", limites="nada")
        assert assisted.preview(route)["kind"] == "cambios"
        assert assisted.criterion_of(route, True) == assisted.chosen_criterion(route, True) == applied
        assert assisted.criterion_of(route) == assisted.chosen_criterion(route) == prepared
    own = sub(tmp_path, "el-suyo")
    allow_edits(own, True)
    route = interview(own, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", exito="otro")
    assert assisted.chosen_criterion(route, True) == TEXTS["exito-texto"]
    # un informe no cambia con el permiso
    report = sub(tmp_path, "informe")
    allow_edits(report, True)
    route = interview(report, "saber si mi sistema de ventas es seguro")
    assert assisted.criterion_of(route, True) == assisted.criterion_of(route) == (
        "saber qué riesgos graves hay y cómo se arreglan")
    assert set(assisted.APPLIED_CRITERIA) == {key for key in assisted.CRITERIA if key[1] == "cambios"}


def test_suggested_criterion_still_says_prepared_without_the_permission(tmp_path):
    root = sub(tmp_path, "sin-permiso")
    step = fix_interview(root)
    assert pasted(step["text"])[0].splitlines()[0] == f"¿Cómo vas a saber que quedó bien? Te propongo: «{PREPARED}»"
    assisted.do_answer(root, AGENTS_ROOT, "exito", "si")
    answer_pending(root, modo="seguidas")
    assert f"3. Cómo vas a saber que quedó bien: «{PREPARED}»." in pasted(assisted.next_step(root, AGENTS_ROOT)["text"])[0]
    assisted.do_propose(root, AGENTS_ROOT)
    # el permiso llega después de armada la propuesta: el criterio guardado es el que decía esa propuesta
    allow_edits(root, True)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    route = assisted.load(root)
    assert route["success"]["criterion"] == PREPARED and not assisted._applies(route["versions"][-1])
    readable = (assisted.output_dir(root) / assisted.READABLE_NAME).read_text(encoding="utf-8")
    assert readable.count(PREPARED) == 2 and APPLIED not in readable


# ---- dos textos que no terminaban en punto: la segunda parte de la pregunta 6 y el rechazo T33
def test_question_six_part_two_and_the_no_stage_rejection_end_with_a_period(tmp_path, capsys):
    root = sub(tmp_path, "proyecto")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
    step = until(root, "no-tocar-cuales", necesitas="arreglar", resultado="cambios", limites="no-tocar")
    assert step["text"].splitlines()[0] == "RUTA A LA MEDIDA · pregunta 6 de 10, segunda parte"
    assert pasted(step["text"]) == ["¿Cuáles? Dilas como las conoces."]
    empty = sub(tmp_path, "sin-etapas")                              # T33: con lo que quitó no queda ninguna etapa
    interview(empty, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(empty, AGENTS_ROOT)
    redo(empty, "no quiero el reconocimiento")
    assisted.do_answer(empty, AGENTS_ROOT, "quitar", "encore-scout")
    answer_pending(empty)
    out, err = said(capsys, empty, "propose", code=1)
    assert out == "" and err == ("✗ con esas respuestas no queda ninguna etapa. encorelab medida next devuelve el paso "
                                 "«no queda ninguna etapa», con lo que se puede cambiar y el texto para decírselo a la "
                                 "persona.\n")
    # y el bloque de ese paso: una frase para lo que se puede cambiar y otra para dejarla
    (block,) = pasted(assisted.next_step(empty, AGENTS_ROOT)["text"])
    assert block.splitlines() == [
        "Con lo que quitaste no me queda ninguna etapa.",
        "¿Qué cambiamos? Puedo: quitar una etapa o devolver la que quité, verlo completo, partir de nuevo desde lo que "
        "quieres lograr o armarla con otro equipo. Si prefieres, la dejamos."]
    assert ", o la dejamos" not in block


# ---- lo que escribió un agente llega a la persona sin nombres internos y con su punto final
def test_agent_words_reach_the_person_without_internal_names(tmp_path):
    words = assisted._person_words
    assert words("Revisé con encore-scout y `encore-sereno` lo que dejó encore-no-existe") == (
        "Revisé con El Sapo y El Sereno lo que dejó un agente")
    assert words("Lo hizo encore-scout.") == "Lo hizo El Sapo."
    # un archivo o una carpeta del sistema de ella que se llama parecido no se toca
    for own in ("Dejé notas en docs/encore-scout/notas.md", "Está en encore-scout.md y en mi-encore-scout",
                "El producto D-001 está en package.json y en datos.jsonl"):
        assert words(own) == own
    assert words("Dijo que allowLegacyEdits está en false en .encorelab/config.json") == (
        "Dijo que el permiso para aplicar cambios está en false en la configuración de EncoreLab")
    # si lo cambiado abría la frase, parte con mayúscula
    assert words("allowLegacyEdits está en false") == "El permiso para aplicar cambios está en false"
    assert words("`encore-no-existe` no respondió") == "Un agente no respondió"
    assert words(".encorelab/config.json no se pudo leer") == "La configuración de EncoreLab no se pudo leer"
    assert words("Leí `.encorelab/security-legacy.json` y  .encorelab/state.json\nentero") == (
        "Leí un archivo interno de EncoreLab y un archivo interno de EncoreLab entero")
    assert words(None) == words("") == "" and assisted._agent_said(None) == "" and assisted._chained(None) == ""
    assert assisted._agent_said("Falta revisar los cobros") == "Falta revisar los cobros."
    assert assisted._agent_said("¿Quién revisa lo de encore-sereno?") == "¿Quién revisa lo de El Sereno?"
    assert assisted._chained("Uno.") == "Uno" and assisted._chained("Y así...") == "Y así..."
    # en la tarjeta de la etapa
    root = sub(tmp_path, "proyecto")
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    read_inventory(root)
    did = "Leí el sistema con encore-scout y dejé escrito lo que hace"                 # sin punto, con un nombre interno
    risks = ["encore-sereno no pudo leer .encorelab/config.json.", "allowLegacyEdits no está dado"]
    opens = ["¿Quién revisa lo que dejó encore-refactor?"]
    res = close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True, summary=did, risks=risks,
                              open_questions=opens))
    (block,) = pasted(res["text"])
    assert block.splitlines()[1:5] == [
        "Hizo: Leí el sistema con El Sapo y dejé escrito lo que hace.", f"Entregó: {INVENTARIO}",
        "Riesgos: El Sereno no pudo leer la configuración de EncoreLab · El permiso para aplicar cambios no está dado.",
        "Quedó abierto: ¿Quién revisa lo que dejó El que hace el inventario de calidad?"]
    assert INTERNAL.search(block) is None
    card = stage_of(root)["card"]
    assert (card["summary"], card["risks"], card["open_questions"]) == (did, risks, opens)      # se guarda como llegó
    # y en el resumen final: la etapa anterior y la última, cada frase con su punto
    start(root)
    res = close(root, deliver(root, "encore-extract-soul", [ESENCIA], summary="Escribí la esencia con encore-extract-soul",
                              risks=["Uno.", "Dos", "Lo dijo encore-scout"]))
    (block,) = pasted(res["text"])
    assert block.splitlines()[2:10] == [
        "  1. El Sapo: Leí el sistema con El Sapo y dejé escrito lo que hace.",
        "     Riesgos:",
        "       · El Sereno no pudo leer la configuración de EncoreLab.",
        "       · El permiso para aplicar cambios no está dado.",
        "     Quedó abierto: ¿Quién revisa lo que dejó El que hace el inventario de calidad?",
        f"  2. {SOUL}: Escribí la esencia con {SOUL}.",
        "     Riesgos:", "       · Uno."]
    assert block.splitlines()[10:12] == ["       · Dos.", "       · Lo dijo El Sapo."]
    assert INTERNAL.search(block) is None and ".." not in block
    route = assisted.load(root)
    assert assisted.render_stage_summary(root, route, route["stages"][1]).splitlines()[3] == (
        "Riesgos: Uno · Dos · Lo dijo El Sapo.")                     # encadenados: un solo punto, al final de la línea
    # el archivo de ruta guarda lo que escribió el agente, entero; la copia para leer va filtrada como el bloque (K3)
    assert route["stages"][1]["card"]["risks"] == ["Uno.", "Dos", "Lo dijo encore-scout"]
    assert f"- Etapa 2 ({SOUL}) · Riesgos: Uno · Dos · Lo dijo El Sapo.\n" in readable_text(root)


# ---- el resumen final: cada frase termina en punto y el archivo del detalle se nombra una sola vez
def test_final_summary_ends_every_sentence_and_names_the_detail_file_once(tmp_path):
    sentence = re.compile(r"^(  \d+\. |Tu entrega |Tus entregas |Las entregas |El detalle |Los cambios |Si quieres )")
    for name, respuestas in (("seguridad", {"necesitas": "seguridad"}),
                             ("arreglar", {"necesitas": "arreglar", "resultado": "cambios"}),
                             ("ordenar", {"necesitas": "ordenar", "resultado": "cambios", "limites": "nada"})):
        root = sub(tmp_path, name)
        route = walk(root, NEUTRAL, [], **respuestas)
        for stage in route["stages"]:                                # con más riesgos y dudas de los que se muestran
            stage["card"].update(risks=[f"Riesgo {i}" for i in range(1, 6)], open_questions=["¿Uno?", "¿Dos?"])
        text = assisted.render_final(root, route)
        lines = text.splitlines()
        assert lines[-2:] == [DETAIL, LAST_LINE] and text.count("_encore_sdd/ruta-a-la-medida.md") == 1, name
        for line in lines:
            if sentence.match(line) or line.startswith("       · "):
                assert line.endswith((".", "?")) and not line.endswith(".."), (name, line)
        assert lines.count("       · y 2 más, en el detalle de la ruta.") == len(route["stages"]), name
        assert " · El detalle" not in text and "la carpeta de" not in text, name


# ---- los cambios preparados dicen su carpeta entera; la entrega va con ellos solo si comparten una carpeta larga
def test_prepared_changes_name_their_own_folder_and_take_the_delivery_only_from_a_shared_long_folder(tmp_path):
    root = sub(tmp_path, "proyecto")
    route = walk(root, NEUTRAL, [], necesitas="arreglar", resultado="cambios")
    kept, show = assisted._KEPT_APART, assisted._SHOW_THEM
    first, last = (stage["card"] for stage in route["stages"])
    assert last["prepared"] == ["_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff"]

    def final():
        return assisted.render_final(root, route).splitlines()

    # la entrega está en otra carpeta: cada línea dice la suya, entera
    first["artifacts"] = last["artifacts"] = ["_encore_sdd/informe.md"]
    lines = final()
    assert f"{kept} Están en _encore_bugs/ventas/bugs/BUG-001/fix/: CHG-001.diff. {show}" in lines
    assert lines[-3:-1] == ["Tu entrega quedó en _encore_sdd/informe.md.", DETAIL]
    # comparten solo la carpeta de arriba, que es corta: no se juntan
    first["artifacts"] = last["artifacts"] = ["_encore_bugs/resumen.md"]
    lines = final()
    assert f"{kept} Están en _encore_bugs/ventas/bugs/BUG-001/fix/: CHG-001.diff. {show}" in lines
    assert lines[-3:-1] == ["Tu entrega quedó en _encore_bugs/resumen.md.", DETAIL]
    # dos entregas en la carpeta larga de los cambios: van en su línea, y la carpeta se nombra una sola vez
    first["artifacts"] = ["_encore_bugs/ventas/bugs/BUG-001/bug.md"]
    last["artifacts"] = ["_encore_bugs/ventas/bugs/BUG-001/bug.md", "_encore_bugs/ventas/bugs/BUG-001/fix/fix.md"]
    lines = final()
    assert (f"{kept} Están en _encore_bugs/ventas/bugs/BUG-001/: fix/CHG-001.diff. {show} En esa misma carpeta quedaron "
            "tus entregas: bug.md y fix/fix.md.") in lines
    assert "\n".join(lines).count("_encore_bugs/") == 1 and lines[-2] == DETAIL
    assert not [line for line in lines if line.startswith(("Tu entrega", "Tus entregas"))]
    # unas etapas aplicaron y otras prepararon: la línea de los cambios preparados también las trae
    route["stages"][0].update(result="aplicado")
    first["result"] = "aplicado"
    assert ("Los cambios preparados están en _encore_bugs/ventas/bugs/BUG-001/: fix/CHG-001.diff. "
            f"{show} En esa misma carpeta quedaron tus entregas: bug.md y fix/fix.md.") in final()
    # con los cambios aplicados no hay carpeta de cambios que nombrar: las entregas van en su línea
    route["stages"][1].update(result="aplicado")
    last["result"] = "aplicado"
    lines = final()
    assert "Los cambios quedaron aplicados." in lines
    assert lines[-3] == "Tus entregas quedaron en _encore_bugs/ventas/bugs/BUG-001/: bug.md y fix/fix.md."


# ---- mutantes que el revisor encontró vivos: cada uno con su prueba
def test_exactly_ten_decisions_are_all_listed_without_a_zero_more_line(tmp_path):
    root = sub(tmp_path, "proyecto")                                 # V47: «más de 10», no «10 o más»
    route = two_stages_done(root)
    assert assisted.FINAL_DECISIONS == 10
    for i in range(1, 11):
        assert run_cli(root, "decide", "add", "--question", f"¿Pregunta {i}?", "--chosen", f"opción {i}", "--why",
                       "es lo que pide el encargo", "--agent", "encore-extract-soul") == 0
    lines = assisted.render_final(root, route).splitlines()
    at = lines.index("Se tomaron 10 decisiones sin preguntarte:")
    assert lines[at + 1:at + 12] == [*(f"  · {SOUL}: ¿Pregunta {i}? → opción {i}" for i in range(1, 11)), ASK_ME]
    assert not [line for line in lines if line.startswith("  · y ")]


def test_stage_card_counts_the_decisions_the_log_no_longer_brings(tmp_path):
    from encorelab import decisions
    root = sub(tmp_path, "proyecto")                                 # V49: «y N más» cuenta las que anotó la tarjeta
    accepted(root, "quiero entender qué hace mi sistema", limites="nada")
    start(root)
    for i in (1, 2, 3):
        decide_now(root, "encore-scout", f"¿Pregunta {i}?")
    read_inventory(root)
    close(root, deliver(root, "encore-scout", [INVENTARIO], claims=True))
    route = assisted.load(root)
    card = route["stages"][0]["card"]
    known = [d["id"] for d in decisions.load(root)]
    assert card["decisions"] == known and len(known) == 3
    card["decisions"] = [*known, "D-998", "D-999"]                   # la tarjeta anotó cinco; el registro trae tres
    lines = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    at = lines.index("Decidió sin preguntarte:")
    assert lines[at + 1:at + 5] == [*(f"  · ¿Pregunta {i}? → sí, sigo" for i in (1, 2, 3)), "  · y 2 más"]
    card["decisions"] = [known[0], "D-999"]                          # y con menos de tres a la vista también cuenta
    lines = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    at = lines.index("Decidió sin preguntarte:")
    assert lines[at + 1:at + 3] == ["  · ¿Pregunta 1? → sí, sigo", "  · y 1 más"]


def test_leaving_names_no_folder_that_only_holds_data_files(tmp_path):
    root = sub(tmp_path, "proyecto")                                 # V54: una carpeta solo de datos no se nombra
    files = [f"_encore_sdd/parte-{i}.md" for i in range(1, 5)]
    data = ["datos/claims.jsonl", ".encorelab/security-legacy.json", "_encore_bugs/registro.JSON"]
    stages = [{"agent": "encore-sereno", "alias": "Etapa 1", "status": "hecha", "summary": "Hecho.",
               "delivers": [SEGURIDAD, "datos/otro.json"], "card": {"artifacts": [*files, *data]}},
              {"agent": "encore-scout", "alias": "Etapa 2", "status": "en-curso", "summary": None,
               "delivers": [INVENTARIO], "card": None}]
    route = write_route(root, "en-curso", stages=stages, outcome="ruta")
    assert assisted._delivery_folders(route) == ["_encore_sdd"]
    assert assisted._delivery_places(route, "_encore_sdd") == (["_encore_sdd/"], False)
    res = assisted.do_leave(root, AGENTS_ROOT, None, by="human", via="asistente")
    assert res["text"].splitlines()[1] == "  Lo que ya se hizo sigue en _encore_sdd/ (etapas hechas: 1. Etapa 1)"
    assert "datos" not in res["text"] and ".encorelab" not in res["text"] and "_encore_bugs" not in res["text"]


def test_exactly_three_risks_are_all_shown_without_a_zero_more_line(tmp_path):
    root = sub(tmp_path, "proyecto")                                 # V62: «más de 3», no «3 o más»
    assert assisted.PENDING_TOP == 3
    risks, opens = [f"Riesgo número {i}" for i in (1, 2, 3)], [f"¿Duda {i}?" for i in (1, 2, 3)]
    route = two_stages_done(root, {"summary": DID, "risks": risks, "open_questions": opens},
                            {"summary": DID, "risks": risks, "open_questions": opens})
    lines = assisted.render_final(root, route).splitlines()
    assert lines[2:11] == ["  1. El Sapo: " + DID, "     Riesgos:", *(f"       · {risk}." for risk in risks),
                           "     Quedó abierto:", *(f"       · {q}" for q in opens)]
    assert lines[11] == f"  2. {SOUL}: {DID}" and " más" not in "\n".join(lines[:20])
    card = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    assert card[3:5] == ["Riesgos: Riesgo número 1 · Riesgo número 2 · Riesgo número 3.",
                         "Quedó abierto: ¿Duda 1? · ¿Duda 2? · ¿Duda 3?"]
    assert " más" not in "\n".join(card)


def test_brief_asks_for_plain_words_when_the_route_file_has_no_explanation_answer(tmp_path):
    root = sub(tmp_path, "proyecto")                                 # V76: sin esa respuesta, se explica en simple
    accepted(root, "saber si mi sistema de ventas es seguro")
    route = assisted.load(root)
    plain_lines = f"\n- Explícale a la persona en simple.\n- {assisted.SHOWN_BRIEF}\n- {assisted.PLAIN_BRIEF}\n"
    answers = route["interview"]["answers"]
    assert [a for a in answers if a["id"] == "explicacion"]
    route["interview"]["answers"] = [a for a in answers if a["id"] != "explicacion"]
    assert assisted.value_of(route, "explicacion") is None
    assert plain_lines in assisted.stage_brief(route, route["stages"][0])
    # un valor que el kernel no conoce (archivo editado a mano) se lee igual: en simple
    route["interview"]["answers"] = [dict(a, value="x") if a["id"] == "explicacion" else a for a in answers]
    assert plain_lines in assisted.stage_brief(route, route["stages"][0])


# ------------------------------------------------------------------ vuelta 6b: el filtro de lo que escribe un agente
FILE_WORDS, COMMAND_WORDS = "un archivo interno de EncoreLab", "un comando de EncoreLab"
SOME_FILES, FOLDER_WORDS = "unos archivos internos de EncoreLab", "la carpeta interna de EncoreLab"
PERMISSION_WORDS, CONFIG_WORDS = "el permiso para aplicar cambios", "la configuración de EncoreLab"
MINE = [     # lo que puede ser del sistema de la persona: el filtro lo deja como está
    "El producto D-123 está en package.json y en datos/ventas.jsonl",
    "Leí el archivo package.json, src/config.json y el archivo datos/ventas.jsonl",
    "La carpeta encore-datos/ trae x.json; mi_encore_viejo/a.json y docs/encore-scout/notas.json también",
    "Dejé el informe en _encore_bugs/ventas/bugs/BUG-001/bug.md",            # una entrega: no es un archivo de datos
    "Guardé copia en salida/claims/ventas.jsonl y en respaldo/.encorelab.json",
    "EncoreLab medida es la ruta a tu medida", "Escribe /encorelab medida o $encorelab medida cuando quieras",
    "Escribe `/encorelab` o `$encorelab`", "Mira encorelab/cli.py y la carpeta encorelab/",
    "El paquete encorelab no trae eso", "Corre encorelab baila y verás que no existe", "Instalé encorelab-tools y encorelab_x",
    "Lee /home/ana/encorelab medida.txt",
    # una dirección web y un correo van enteros, aunque traigan dentro algo que parece interno
    "Mira https://github.com/acme/tienda/blob/main/_encore_sdd/facts.json para el detalle",
    "Mira https://x.com/.encorelab/config.json y http://intranet/encore-scout/D-001 para el detalle",
    "Escribe a soporte@encorelab medida de lo posible",
    # un comando de ella que cita uno de EncoreLab, un código que solo empieza igual, una carpeta con nombre parecido
    'Quedó con el comando `git commit -m "encorelab medida start"` en el historial',
    "El vuelo D-001/02 sale tarde y el pedido D-001/D-002 también",
    "Tu carpeta encore-datos tiene las ventas, y el repositorio encore-scout es de otro equipo",
    "Mira _encore_sdd/x.json5, _encore_sdd/claims/a.jsonl.bak y .encorelab.json"]


def test_what_may_belong_to_the_person_is_left_alone(tmp_path):
    root = sub(tmp_path, "proyecto")
    decide_now(root, "encore-scout")                                 # el registro trae D-001: D-123 no está en él
    own = assisted._own_words(root)
    for text in MINE:
        assert assisted._person_words(text) == text == assisted._person_words(text, own), text
        assert assisted._agent_said(text, own) == text + "." and assisted._chained(text, own) == text
    assert assisted._decision_words({"question": MINE[0], "chosen": MINE[1]}, own) == f"{MINE[0]} → {MINE[1]}"


def test_replaced_words_open_any_sentence_with_a_capital():          # K1a
    words = assisted._person_words
    assert words("Dejé la falla registrada. allowLegacyEdits sigue en false.") == (
        "Dejé la falla registrada. El permiso para aplicar cambios sigue en false.")
    assert words("¿Sigo? ¡encore-no-existe no responde! `.encorelab/config.json` quedó igual… .encorelab/x.json también") == (
        "¿Sigo? ¡Un agente no responde! La configuración de EncoreLab quedó igual… Un archivo interno de EncoreLab también")
    assert words("Quedó dicho («hecho»). allowLegacyEdits no cambió") == (
        "Quedó dicho («hecho»). El permiso para aplicar cambios no cambió")
    assert words("Listo. ¿allowLegacyEdits se activa? Sí. `encorelab medida start` sigue") == (
        "Listo. ¿El permiso para aplicar cambios se activa? Sí. Un comando de EncoreLab sigue")
    # dentro de la oración no: después de una coma, de dos puntos, de un paréntesis o de una abreviatura
    assert words("Avisé que allowLegacyEdits está en false, y encore-no-existe (allowLegacyEdits): .encorelab/x.json") == (
        f"Avisé que {PERMISSION_WORDS} está en false, y un agente ({PERMISSION_WORDS}): {FILE_WORDS}")
    assert words("Hay nombres internos, p. ej. allowLegacyEdits") == f"Hay nombres internos, p. ej. {PERMISSION_WORDS}"
    for short in ("vs.", "aprox.", "pág.", "Ej.", "núm."):           # una abreviatura no cierra la oración
        assert words(f"Compara esto {short} allowLegacyEdits y sigue") == f"Compara esto {short} {PERMISSION_WORDS} y sigue"
    assert words("Deja X=. allowLegacyEdits no cambia") == f"Deja X=. {PERMISSION_WORDS} no cambia"       # ni un punto suelto
    # la oración anterior puede cerrar con su comilla o con su paréntesis
    assert words("Dijo «listo.» allowLegacyEdits sigue igual") == "Dijo «listo.» El permiso para aplicar cambios sigue igual"
    assert words("(Ya quedó.) allowLegacyEdits sigue igual") == "(Ya quedó.) El permiso para aplicar cambios sigue igual"
    assert words('Dijo "listo." `encorelab medida start` sigue') == 'Dijo "listo." Un comando de EncoreLab sigue'
    # cada ítem de una lista también parte con mayúscula; un guion en medio de la frase no es un ítem
    assert words("Pasos:\n- encorelab medida start\n- allowLegacyEdits en true\n2) encore-no-existe revisa") == (
        "Pasos: - Un comando de EncoreLab - El permiso para aplicar cambios en true 2) Un agente revisa")
    assert words("- .encorelab/x.json quedó igual") == "- Un archivo interno de EncoreLab quedó igual"
    assert words("Falta algo - allowLegacyEdits no está") == f"Falta algo - {PERMISSION_WORDS} no está"
    assert words("Pasos:\n-\nallowLegacyEdits en true") == "Pasos: - El permiso para aplicar cambios en true"
    assert words("Sigue en la línea\nallowLegacyEdits de abajo") == f"Sigue en la línea {PERMISSION_WORDS} de abajo"
    # el alias de un agente conserva su mayúscula donde vaya
    assert words("Listo. encore-scout sigue, y después encore-sereno") == "Listo. El Sapo sigue, y después El Sereno"


def test_internal_file_does_not_leave_two_articles():                # K1b
    words = assisted._person_words
    for said, shown in (
            ("Leí el archivo .encorelab/x.json entero", f"Leí {FILE_WORDS} entero"),
            ("Saqué el dato del archivo `.encorelab/state.json`", f"Saqué el dato de {FILE_WORDS}"),
            ("Está en el archivo .encorelab/assisted/01.json", f"Está en {FILE_WORDS}"),
            ("Se lo sumé al archivo .encorelab/x.json", f"Se lo sumé a {FILE_WORDS}"),
            ("Miré archivo .encorelab/x.json", f"Miré {FILE_WORDS}"),
            ("El archivo .encorelab/x.json no se pudo leer", "Un archivo interno de EncoreLab no se pudo leer"),
            ("Listo. Del archivo _encore_sdd/claims/x.jsonl salió todo", "Listo. De un archivo interno de EncoreLab salió todo"),
            ("Lo dice el archivo .encorelab/config.json", f"Lo dice {CONFIG_WORDS}"),
            ("Lo saqué del archivo `.encorelab/config.json`", f"Lo saqué de {CONFIG_WORDS}"),
            ("Corre el comando `encorelab medida start`", f"Corre {COMMAND_WORDS}"),
            ("Salió del comando encorelab state show", f"Salió de {COMMAND_WORDS}"),
            # con «un» o «una» delante tampoco quedan dos artículos
            ("Dejé un archivo .encorelab/state.json con el estado", f"Dejé {FILE_WORDS} con el estado"),
            ("Usa un comando `encorelab medida start` para seguir", f"Usa {COMMAND_WORDS} para seguir"),
            ("Está en una ruta _encore_sdd/facts.json aparte", f"Está en {FILE_WORDS} aparte"),
            # «este», «ese», «su», «cada» y «otro» se quedan, sin el artículo de más
            ("Revisa este archivo _encore_sdd/facts.json antes", "Revisa este archivo interno de EncoreLab antes"),
            ("Hay su archivo .encorelab/state.json listo", "Hay su archivo interno de EncoreLab listo"),
            ("Mira cada archivo .encorelab/x.json y otro archivo .encorelab/y.json",
             "Mira cada archivo interno de EncoreLab y otro archivo interno de EncoreLab"),
            ("Ese comando `encorelab medida start` sirve", "Ese comando de EncoreLab sirve"),
            ("Prueba otro comando encorelab resume", "Prueba otro comando de EncoreLab"),
            ("Lo dice este archivo .encorelab/config.json", f"Lo dice {CONFIG_WORDS}"),
            ("Mira ese fichero .encorelab/x.json", f"Mira {FILE_WORDS}"),          # otra palabra: va la frase de siempre
            # una palabra entre «archivo» o «comando» y lo interno se va con ellos
            ("Cambió el archivo de configuración .encorelab/config.json ayer", f"Cambió {CONFIG_WORDS} ayer"),
            ("Cambió el archivo interno .encorelab/state.json ayer", f"Cambió {FILE_WORDS} ayer"),
            ("Mira el archivo: `.encorelab/state.json`", f"Mira {FILE_WORDS}"),
            ("Usa el siguiente comando `encorelab medida start` para seguir", f"Usa {COMMAND_WORDS} para seguir"),
            ("Sirve el comando de terminal `encorelab medida start`", f"Sirve {COMMAND_WORDS}"),
            ("Corre este comando: `encorelab medida start`", "Corre este comando de EncoreLab"),
            ("El fichero .encorelab/state.json y la ruta _encore_sdd/facts.json", f"Un archivo interno de EncoreLab y {FILE_WORDS}"),
            # en plural, la lista se dice junta
            ("Los archivos .encorelab/config.json y .encorelab/state.json cambiaron", "2 archivos internos de EncoreLab cambiaron"),
            ("Mira los tres archivos _encore_sdd/a.json, _encore_sdd/b.json y _encore_sdd/c.jsonl ahora",
             "Mira 3 archivos internos de EncoreLab ahora"),
            ("Saqué el dato de los archivos `.encorelab/a.json` y `.encorelab/b.json`", "Saqué el dato de 2 archivos internos de EncoreLab"),
            ("Revisa sus archivos .encorelab/a.json, .encorelab/b.json", "Revisa sus 2 archivos internos de EncoreLab"),
            ("Los comandos `encorelab medida start` y `encorelab medida close` van juntos", "2 comandos de EncoreLab van juntos"),
            ("Usa los comandos encorelab resume, encorelab recap y encorelab medida", "Usa 3 comandos de EncoreLab")):
        assert words(said) == shown, said
        assert not re.search(r"\b(?:el|un|este|ese|su|otro|cada|los|sus) (?:un|una|la) ", words(said), re.I), said
        assert not re.search(r"(?:archivos?|ficheros?|rutas?|comandos?|configuración|internos?|terminal) (?:un|la|\d) ", words(said)), said
    # sin «archivos» o «comandos» delante, cada cosa se dice por separado, como siempre
    assert words("Mira .encorelab/a.json y .encorelab/b.json") == f"Mira {FILE_WORDS} y {FILE_WORDS}"
    assert words("El archivo .encorelab/a.json y .encorelab/b.json") == f"Un archivo interno de EncoreLab y {FILE_WORDS}"
    # un archivo de ella conserva su artículo, y «archivo» sin nada interno después no se toca
    assert words("Leí el archivo package.json y del archivo ventas.csv saqué los totales") == (
        "Leí el archivo package.json y del archivo ventas.csv saqué los totales")
    assert words("Tengo un archivo de configuración config.json y los archivos a.json y b.json") == (
        "Tengo un archivo de configuración config.json y los archivos a.json y b.json")
    mine = "Usa el comando `git status` y los comandos `ls` y `pwd` en la carpeta encorelab/"
    assert words(mine) == mine


def test_agent_text_ending_in_a_colon_ends_in_a_period(tmp_path):    # K1c
    assert assisted._agent_said("Falta decidir:") == assisted._agent_said("Falta decidir :") == "Falta decidir."
    assert assisted._agent_said("Lo revisa encore-sereno:") == "Lo revisa El Sereno."
    assert assisted._chained("Queda pendiente:") == "Queda pendiente"
    for doubled in ("Hay tres riesgos::", "Hay tres riesgos:.", "Hay tres riesgos: :"):        # ni con los dos puntos repetidos
        assert assisted._agent_said(doubled) == "Hay tres riesgos." and assisted._chained(doubled) == "Hay tres riesgos"
    assert assisted._full_stop("Hecho") == assisted._full_stop("Hecho.") == "Hecho."
    assert assisted._full_stop("¿Sigo?") == "¿Sigo?" and assisted._full_stop("A las 10:30") == "A las 10:30."
    root = sub(tmp_path, "proyecto")
    route = two_stages_done(
        root, {"summary": "Leí el sistema y encontré esto:", "risks": ["Queda por revisar:"],
               "open_questions": ["Faltó preguntar:", "Otra duda:"]},
        {"summary": "Escribí la esencia así:", "risks": ["Uno:", "Dos:"], "open_questions": ["Queda esto:"]})
    card = assisted.render_stage_summary(root, route, route["stages"][0]).splitlines()
    assert card[1] == "Hizo: Leí el sistema y encontré esto."
    assert card[3:5] == ["Riesgos: Queda por revisar.", "Quedó abierto: Faltó preguntar · Otra duda."]
    final = assisted.render_final(root, route)
    assert final.splitlines()[2:12] == [
        "  1. El Sapo: Leí el sistema y encontré esto.", "     Riesgos: Queda por revisar.", "     Quedó abierto:",
        "       · Faltó preguntar.", "       · Otra duda.", f"  2. {SOUL}: Escribí la esencia así.", "     Riesgos:",
        "       · Uno.", "       · Dos.", "     Quedó abierto: Queda esto."]
    readable = readable_text(root)
    assert "- Etapa 1 (El Sapo) · Quedó abierto: Faltó preguntar · Otra duda.\n" in readable
    for text in ("\n".join(card), final, readable):
        assert ":." not in text and ": ·" not in text
    assert route["stages"][0]["card"]["risks"] == ["Queda por revisar:"]         # lo guardado sigue como llegó


DIRTY_QUESTION = "¿Le pido a encore-sereno que revise los cobros?"
DIRTY_CHOSEN = "No: allowLegacyEdits está en false en .encorelab/config.json"
DECIDED = f"¿Le pido a El Sereno que revise los cobros? → No: {PERMISSION_WORDS} está en false en {CONFIG_WORDS}"
BUG_ALIAS, FIX_ALIAS = "El que registra la falla", "El que corrige la falla"


def fix_route_running(root, **respuestas):
    """La ruta de arreglar una falla (dos etapas, por etapas), aceptada y con la etapa 1 en curso."""
    accepted(root, GOAL_FIX, necesitas="arreglar", resultado="cambios", limites="nada", **respuestas)
    start(root)
    assert [s["alias"] for s in assisted.load(root)["stages"]] == [BUG_ALIAS, FIX_ALIAS]
    return root


def test_decision_lines_and_the_stop_reason_go_through_the_filter(tmp_path, capsys):      # K1d
    root = fix_route_running(sub(tmp_path, "proyecto"))
    assert run_cli(root, "decide", "add", "--agent", "encore-debugger", "--question", DIRTY_QUESTION, "--chosen", DIRTY_CHOSEN,
                   "--why", "sin el permiso no se aplica nada") == 0
    capsys.readouterr()
    why = "¿Activo allowLegacyEdits?"
    res = close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=[why]))
    # fuera del bloque el motivo sigue como lo escribió el agente: lo lee el asistente, y así queda guardado
    assert res["text"].splitlines()[0] == f"RUTA DETENIDA en la etapa 1 de 2 ({BUG_ALIAS}): {why}"
    assert stage_of(root)["stopped"]["why"] == why == res["why"]
    assert f"detenida: {why}" in assisted.status_view(root, AGENTS_ROOT)["text"]
    (block,) = pasted(res["text"])
    assert block.splitlines() == [f"La etapa 1 ({BUG_ALIAS}) quedó detenida: ¿Activo {PERMISSION_WORDS}?",
                                  assisted._STOPPED_WAYS]
    assert pasted(assisted.next_step(root, AGENTS_ROOT)["text"]) == [block]
    # el motivo puede venir del primer riesgo o del resumen: es el mismo filtro, con su mayúscula y su punto
    for field, said, shown in (
            ({"risks": ["allowLegacyEdits no está dado y `encorelab medida start` no sirve:"]},
             "allowLegacyEdits no está dado y `encorelab medida start` no sirve:",
             f"El permiso para aplicar cambios no está dado y {COMMAND_WORDS} no sirve."),
            ({"risks": ["Falta revisar D-001 y el archivo _encore_sdd/claims/encore-debugger.jsonl"]},
             "Falta revisar D-001 y el archivo _encore_sdd/claims/encore-debugger.jsonl",
             f"Falta revisar una decisión anotada y {FILE_WORDS}.")):
        start(root)
        res = close(root, deliver(root, "encore-debugger", [], status="blocked", **field))
        assert res["why"] == said and pasted(res["text"])[0].splitlines()[0] == (
            f"La etapa 1 ({BUG_ALIAS}) quedó detenida: {shown}")
    # la etapa se cierra: la línea de la decisión va sin nombres internos, en la tarjeta y en el resumen final
    start(root)
    res = close(root, deliver(root, "encore-debugger", [bug_file(root)]))
    lines = pasted(res["text"])[0].splitlines()
    assert lines[lines.index("Decidió sin preguntarte:") + 1] == f"  · {DECIDED}"
    start(root)
    lines = pasted(close(root, fulfil(root, stage_of(root, 2)))["text"])[0].splitlines()
    assert lines[lines.index("Se tomó 1 decisión sin preguntarte:") + 1] == f"  · {BUG_ALIAS}: {DECIDED}"
    from encorelab import decisions
    (kept,) = decisions.load(root)
    assert (kept["question"], kept["chosen"]) == (DIRTY_QUESTION, DIRTY_CHOSEN)      # el registro guarda lo que el agente escribió


def test_stopped_stage_without_a_written_reason_still_reads_well(tmp_path):
    root = fix_route_running(sub(tmp_path, "proyecto"))
    close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=["¿Sigo?"]))
    route = assisted.load(root)
    route["stages"][0]["stopped"]["why"] = None                      # un archivo de ruta que no trae el motivo
    assisted.save(root, route)
    (block,) = pasted(assisted.next_step(root, AGENTS_ROOT)["text"])
    assert block.splitlines()[0] == f"La etapa 1 ({BUG_ALIAS}) quedó detenida: sin motivo escrito."


# Un motivo de más de 300 letras: lo guardado y la línea de la terminal se cortan como siempre; el bloque filtra el
# motivo entero y corta después, para que no quede un pedazo de comando al final
LONG_WHY = ("No pude terminar de registrar la falla. Faltan los datos de las ventas de mayo y nadie supo decirme dónde "
            "quedaron guardados. Sin esos datos no hay cómo repetir el error que describiste, así que preferí detenerme "
            "antes que anotar una causa que no pude comprobar.")


def test_long_stop_reason_is_filtered_whole_and_cut_afterwards(tmp_path):
    top = assisted.STOP_REASON_MAX
    root = fix_route_running(sub(tmp_path, "proyecto"))
    detained = f"La etapa 1 ({BUG_ALIAS}) quedó detenida: "
    for tail, shown in (
            # lo filtrado cabe entero
            ("Corre encorelab medida close --handoff _encore_sdd/handoffs/001.json", f"{LONG_WHY} Corre {COMMAND_WORDS}."),
            # lo filtrado sigue siendo largo: se corta entre dos palabras
            ("Para seguir corre encorelab medida close --handoff _encore_sdd/handoffs/001.json y avisa",
             f"{LONG_WHY} Para seguir corre un comando de…")):
        why = f"{LONG_WHY} {tail}"
        assert len(why) > top and re.search(r"encorelab medida cl(?:ose --handof)?$", why[:top])     # el corte parte el comando
        res = close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=[why]))
        stopped = stage_of(root)["stopped"]
        assert res["why"] == why[:top] == stopped["why"] and stopped["why_full"] == why
        assert res["text"].splitlines()[0] == f"RUTA DETENIDA en la etapa 1 de 2 ({BUG_ALIAS}): {why[:top]}"
        (block,) = pasted(res["text"])
        assert block.splitlines() == [detained + shown, assisted._STOPPED_WAYS]
        assert len(shown) <= top + 1 and COMMAND.search(block) is None and INTERNAL.search(block) is None
        assert pasted(assisted.next_step(root, AGENTS_ROOT)["text"]) == [block]
        assert assisted.shape_problems(assisted.load(root)) == []
        start(root)
    # un motivo que cabe no guarda nada más, y una ruta detenida por la versión anterior (sin el motivo entero) se muestra igual
    close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=["¿Activo allowLegacyEdits?"]))
    assert "why_full" not in stage_of(root)["stopped"]
    route = assisted.load(root)
    route["stages"][0]["stopped"]["why"] = f"{LONG_WHY} Mira el archivo .encorelab/state.json y después el otro"[:top]
    assisted.save(root, route)
    (block,) = pasted(assisted.next_step(root, AGENTS_ROOT)["text"])
    assert block.splitlines()[0] == detained + f"{LONG_WHY} Mira {FILE_WORDS}."


def test_project_rules_reach_what_was_chosen_and_the_final_summary(tmp_path, capsys):     # K1d, con las reglas del proyecto
    root = fix_route_running(sub(tmp_path, "proyecto"))
    for question, chosen in (("¿Sigo con lo que hay?", "sí, sigo"),                      # D-001 y D-002
                             ("¿Hago lo mismo que en D-001?", "Sí, como dice D-001")):
        assert run_cli(root, "decide", "add", "--agent", "encore-debugger", "--question", question, "--chosen", chosen,
                       "--why", "es lo que pide el encargo") == 0
    capsys.readouterr()
    again = "¿Hago lo mismo que en una decisión anotada? → Sí, como dice una decisión anotada"
    lines = pasted(close(root, deliver(root, "encore-debugger", [bug_file(root)]))["text"])[0].splitlines()
    at = lines.index("Decidió sin preguntarte:")
    assert lines[at + 1:at + 3] == ["  · ¿Sigo con lo que hay? → sí, sigo", f"  · {again}"]
    # la última etapa: su resumen y su único riesgo también nombran decisiones del registro
    start(root)
    rel = bug_file(root, "status: active")
    put_file(root, "_encore_bugs/ventas/bugs/BUG-001/fix/CHG-001.diff", "--- a/src/cobros/pagos.py\n")
    res = close(root, deliver(root, "encore-debugger-fix", [rel], summary="Corregí el total como pide D-001.",
                              risks=["Falta confirmar la D-002 con quien lleva las ventas"]))
    (final,) = pasted(res["text"])
    lines = final.splitlines()
    assert f"  2. {FIX_ALIAS}: Corregí el total como pide una decisión anotada." in lines
    assert "     Riesgos: Falta confirmar una decisión anotada con quien lleva las ventas." in lines
    assert f"  · {BUG_ALIAS}: {again}" in lines and INTERNAL.search(final) is None
    assert stage_of(root, 2)["summary"] == "Corregí el total como pide D-001."           # lo guardado sigue como llegó


def test_failed_preparation_with_a_message_of_several_lines_is_told_in_plain_words_too(tmp_path):      # K8
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    why = "la preparación «facts» falló: línea uno\nlínea dos"       # el mensaje del sistema puede traer saltos de línea
    route = assisted.load(root)
    route["stages"][0]["stopped"] = {"at": ago(), "status": "no-empezo", "handoff": None, "why": why}
    assisted.save(root, route)
    found = assisted.next_step(root, AGENTS_ROOT)
    (block,) = pasted(found["text"])
    assert block.splitlines() == [
        "La etapa 1 (El Sereno) no pudo empezar: falló la revisión que EncoreLab hace antes de empezar (la que hace la "
        "lista de lo que hay).", assisted._STOPPED_WAYS]
    assert found["text"].splitlines()[1:3] == [f"{STOPPED_YOU} {DETAIL_YOU} línea uno", "línea dos."]


def test_permission_and_agents_keep_one_article_and_one_noun():
    words = assisted._person_words
    for said, shown in (
            ("Depende de allowLegacyEdits y se lo sumé a allowLegacyEdits",
             "Depende del permiso para aplicar cambios y se lo sumé al permiso para aplicar cambios"),
            ("Del allowLegacyEdits depende todo, y el allowLegacyEdits sigue igual",
             f"Del permiso para aplicar cambios depende todo, y {PERMISSION_WORDS} sigue igual"),
            ("Falta el permiso `allowLegacyEdits` para seguir", f"Falta {PERMISSION_WORDS} para seguir"),
            ("Depende del permiso allowLegacyEdits y de este campo allowLegacyEdits",
             "Depende del permiso para aplicar cambios y del permiso para aplicar cambios"),
            ("La opción allowLegacyEdits está en false", "La opción del permiso para aplicar cambios está en false"),
            ("Lo hace el agente encore-no-existe y después el agente encore-scout", "Lo hace un agente y después El Sapo"),
            ("Ese agente encore-no-existe no responde, y un agente `encore-otro` tampoco",
             "Ese agente no responde, y un agente tampoco"),
            ("Gracias al encore-sereno quedó listo, y se lo pasé a la encore-scout",
             "Gracias a El Sereno quedó listo, y se lo pasé a El Sapo"),
            ("Lo revisa el encore-no-existe", "Lo revisa un agente")):
        assert words(said) == shown, said
        assert not re.search(r"\bde el\b|\ba el\b|\bal El\b|permiso el permiso|agente (?:un agente|El )|\bel un\b", words(said)), said
    # antes de `encore-algo`, «carpeta» o «repositorio» dicen que es algo de la persona: queda como vino
    mine = "Tu carpeta encore-datos tiene las ventas, el repositorio `encore-scout` es de otro equipo y la rama encore-sereno también"
    assert words(mine) == mine


def test_filter_does_not_slow_down_with_a_long_text():
    # una vuelta por el texto: ocho veces más largo demora unas ocho veces más, no sesenta
    unit = ("Avisé que allowLegacyEdits está en false en .encorelab/config.json, que encore-scout leyó _encore_sdd/facts.json "
            "y que falta correr `encorelab medida start`. ")
    words = assisted._person_words

    def best(text):
        took = []
        for _ in range(3):
            began = time.perf_counter()
            assert "allowLegacyEdits" not in words(text)
            took.append(time.perf_counter() - began)
        return min(took)

    words(unit)                                                      # los patrones se arman una vez: eso no se mide
    short, long = best(unit * 150), best(unit * 1200)
    assert long < 24 * max(short, 0.001), (short, long)
    assert long < 30, long                                           # y nunca es cosa de minutos


def test_filter_takes_out_internal_data_files(tmp_path):             # K1e (1)
    words = assisted._person_words
    for said, shown in (
            ("Las claims están en _encore_sdd/claims/encore-debugger.jsonl.", f"Las claims están en {FILE_WORDS}."),
            ("El detalle está en `_encore_sdd/handoffs/ruta-01-etapa-1-encore-debugger.json`", f"El detalle está en {FILE_WORDS}"),
            ("Mira ./_encore_bugs/ventas/notas.json y _encore_refactor/a/b/c.jsonl", f"Mira {FILE_WORDS} y {FILE_WORDS}"),
            ("Quedó en /home/ana/tienda/_encore_sdd/claims/x.jsonl", f"Quedó en {FILE_WORDS}"),
            ("Leí .encorelab/state.json, .encorelab/assisted/01.roto.json y ~/tienda/.encorelab/facts.json",
             f"Leí {FILE_WORDS}, {FILE_WORDS} y {FILE_WORDS}"),
            ("Está en tienda/.encorelab/config.json", f"Está en {CONFIG_WORDS}"),
            # una ruta escrita al estilo de Windows, y el número de línea pegado al archivo
            (r"Borra .encorelab\assisted\01.json y C:\tienda\.encorelab\state.json", f"Borra {FILE_WORDS} y {FILE_WORDS}"),
            (r"Mira _encore_sdd\claims\x.jsonl", f"Mira {FILE_WORDS}"),
            ("Falla en _encore_sdd/facts.json:12 y en .encorelab/state.json:3-9.", f"Falla en {FILE_WORDS} y en {FILE_WORDS}."),
            ("El archivo .encorelab/config.json:12 dice false", "La configuración de EncoreLab dice false"),
            # un comodín nombra varios archivos
            ("Leí _encore_sdd/claims/*.jsonl y .encorelab/*.json", f"Leí {SOME_FILES} y {SOME_FILES}"),
            ("Los archivos _encore_sdd/claims/*.jsonl traen todo", "Unos archivos internos de EncoreLab traen todo"),
            # el archivo de un agente, aunque venga sin su carpeta
            ("Las claims están en encore-debugger.jsonl", f"Las claims están en {FILE_WORDS}"),
            ("Mira ruta-01-etapa-1-encore-debugger.json y `encore-scout.json`", f"Mira {FILE_WORDS} y {FILE_WORDS}"),
            # la carpeta interna, sola o con «la carpeta» delante, con su barra final o sin ella
            ("Todo queda en .encorelab/ y no se toca", f"Todo queda en {FOLDER_WORDS} y no se toca"),
            ("Listo. `.encorelab/` quedó igual.", "Listo. La carpeta interna de EncoreLab quedó igual."),
            ("Todo queda en la carpeta `.encorelab` del proyecto", f"Todo queda en {FOLDER_WORDS} del proyecto"),
            ("Saqué los datos de la carpeta .encorelab/assisted/ y del directorio .encorelab",
             f"Saqué los datos de {FOLDER_WORDS} y de {FOLDER_WORDS}"),
            ("Mira la subcarpeta .encorelab/assisted.", f"Mira {FOLDER_WORDS}."),
            ("Está en tienda/.encorelab/ entera", f"Está en {FOLDER_WORDS} entera")):
        assert words(said) == shown, said
    # dentro de un tramo entre comillas invertidas que es de la persona se cambia solo lo interno, y las comillas
    # invertidas quedan de a par
    for said, shown in (
            ("Corre `cat .encorelab/state.json` y mira", f"Corre `cat {FILE_WORDS}` y mira"),
            ("Mira `allowLegacyEdits: false` en `src/config.json` y `grep encore-scout notas.txt`",
             f"Mira `{PERMISSION_WORDS}: false` en `src/config.json` y `grep El Sapo notas.txt`"),
            ("Usa `ls .encorelab/` y `git diff -- _encore_sdd/facts.json`", f"Usa `ls {FOLDER_WORDS}` y `git diff -- {FILE_WORDS}`"),
            ("Mira ```.encorelab/state.json``` y ``allowLegacyEdits``", f"Mira {FILE_WORDS} y {PERMISSION_WORDS}")):
        assert words(said) == shown and shown.count("`") % 2 == 0, said
    # lo que solo se parece a un archivo interno queda como vino: otra extensión, una copia, un agente que no existe
    for mine in ("Mira _encore_sdd/x.json5 y _encore_sdd/claims/a.jsonl.bak", "Mira encore-no-existe.json y encore-debugger.json5",
                 "Mira mi-encore-debugger.json.bak y encore-debugger.jsonl-viejo", "Mira .encorelab.json y .encorelab-viejo/x.json",
                 "La carpeta encorelab/ y la carpeta .encorelab-vieja/ son mías"):
        assert words(mine) == mine
    # la carpeta de salida del proyecto, cuando no se llama `_encore_…`: sus archivos de datos son internos solo ahí
    said = "Las claims están en salida/claims/x.jsonl y el informe en salida/seguridad/legado.md"
    usual, other = sub(tmp_path, "de-siempre"), sub(tmp_path, "otra-salida")
    sm = StateMachine(other)
    sm.state["output_folder"] = "salida"
    sm.save()
    assert words(said, assisted._own_words(usual)) == said
    own = assisted._own_words(other)
    assert words(said, own) == f"Las claims están en {FILE_WORDS} y el informe en salida/seguridad/legado.md"
    assert words("Leí el archivo ./salida/handoffs/001.json", own) == f"Leí {FILE_WORDS}"
    for mine in ("Está en datos/salida/x.json", "Está en salida.json", "Está en mi-salida/x.json", "Está en salida/informe.md"):
        assert words(mine, own) == mine
    assert words("Está en _encore_sdd/claims/x.jsonl", own) == f"Está en {FILE_WORDS}"       # la de siempre, igual


def test_filter_takes_out_only_the_decision_codes_of_this_project(tmp_path):      # K1e (2)
    root = sub(tmp_path, "proyecto")
    for question in ("¿Sigo con lo que hay?", "¿Leo también las pruebas?", "¿Dejo fuera los reportes?"):
        decide_now(root, "encore-scout", question)
    own = assisted._own_words(root)

    def words(text):
        return assisted._person_words(text, own)

    assert words("Revisa D-002 antes de seguir") == "Revisa una decisión anotada antes de seguir"
    assert words("Depende de la decisión `D-003`.") == "Depende de una decisión anotada."
    assert words("Quedó `D-001: sí` y `D-002`") == "Quedó `una decisión anotada: sí` y una decisión anotada"
    # «anotada» no se dice dos veces
    assert words("La decisión D-001 quedó anotada. D-002 también") == "Una decisión quedó anotada. Una decisión anotada también"
    assert words("La decisión D-001 quedó anotada y D-002 también quedó anotada") == (
        "Una decisión quedó anotada y una decisión también quedó anotada")
    assert words("Revisa la decisión anotada D-001") == "Revisa una decisión anotada"
    assert words("D-001, D-002 y D-003 quedaron anotadas") == "3 decisiones quedaron anotadas"
    # el artículo que traía el código se va con él; «mi» o «esta» se quedan
    for said, shown in (
            ("Sigue la D-001 al pie de la letra", "Sigue una decisión anotada al pie de la letra"),
            ("Vuelve al D-003 cuando puedas", "Vuelve a una decisión anotada cuando puedas"),
            ("Depende del D-002 y de la decisión D-003", "Depende de una decisión anotada y de una decisión anotada"),
            ("Mi decisión D-001 sigue en pie", "Mi decisión anotada sigue en pie"),
            ("Pesa esta decisión D-002", "Pesa esta decisión anotada"),
            ("La decisión número D-001 pesa", "Una decisión anotada pesa")):
        assert words(said) == shown, said
        assert not re.search(r"\b(?:la|el|al|del|mi|esta|número) una ", words(said), re.I), said
    # varios seguidos se dicen juntos, y el que no está en el registro queda como vino
    assert words("Revisa D-001 y D-002") == "Revisa 2 decisiones anotadas"
    assert words("Mira las decisiones D-001, D-002 y D-003, y el pedido D-004") == (
        "Mira 3 decisiones anotadas, y el pedido D-004")
    assert words("Las tres decisiones D-001, D-002 y D-003 siguen en pie") == "3 decisiones anotadas siguen en pie"
    assert words("Mira la D-001 y la decisión D-002 antes de seguir") == "Mira 2 decisiones anotadas antes de seguir"
    assert words("Dos decisiones (D-001, D-002) cambiaron") == "2 decisiones anotadas cambiaron"
    assert words("Elige D-001 o D-002") == "Elige una de 2 decisiones anotadas"
    assert words("Depende del D-001 o D-002") == "Depende de una de 2 decisiones anotadas"
    assert words("Según D-001 y según D-009") == "Según una decisión anotada y según D-009"
    for mine in ("El producto D-123 se vende poco", "El pedido D-0011 y el código AD-001", "La norma D-001-B",
                 "El vuelo D-001/02 sale tarde y el pedido D-001/D-002 también"):
        assert words(mine) == mine
    # sin el proyecto a mano, o con el registro vacío, ningún código se toca
    assert assisted._person_words("Revisa D-001") == "Revisa D-001"
    assert assisted._person_words("Revisa D-001", assisted._own_words(sub(tmp_path, "sin-decisiones"))) == "Revisa D-001"


def test_filter_takes_out_terminal_commands_of_encorelab(tmp_path):  # K1e (3)
    from encorelab import cli
    words = assisted._person_words
    for said, shown in (
            ("Para seguir corre `encorelab medida start`.", f"Para seguir corre {COMMAND_WORDS}."),
            ("Corre encorelab decide list para ver las decisiones", f"Corre {COMMAND_WORDS} para ver las decisiones"),
            ("Cierra con encorelab medida close --handoff _encore_sdd/handoffs/ruta-01-etapa-1-encore-debugger.json. Después sigue",
             f"Cierra con {COMMAND_WORDS}. Después sigue"),
            ('Usa `encorelab decide review D-001 --change "otra cosa" --by human` y listo', f"Usa {COMMAND_WORDS} y listo"),
            ("Corre python3 -m encorelab agents doctor, y avisa", f"Corre {COMMAND_WORDS}, y avisa"),
            ("Anoté con encorelab state checkpoint encore-refactor context=ventas order=OPP-001 el orden",
             f"Anoté con {COMMAND_WORDS} el orden"),
            ("encorelab verify --stamp dejó todo sellado", "Un comando de EncoreLab dejó todo sellado"),
            ("Corre `cd tienda && encorelab facts` y después encorelab rutas", f"Corre {COMMAND_WORDS} y después {COMMAND_WORDS}"),
            ("`npm test` pasa y `encorelab resume` dice dónde quedó", f"`npm test` pasa y {COMMAND_WORDS} dice dónde quedó"),
            # suelto, el comando se va con sus palabras fijas: la pregunta y su respuesta cerrada, el modo, la ruta
            ('Corre encorelab medida answer objetivo "arreglar el total" y sigue', f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab medida answer resultado cambios y sigue", f"Corre {COMMAND_WORDS} y sigue"),
            ('Corre encorelab medida answer exito-texto "que el total salga bien" --deduced y sigue', f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab medida answer modo seguidas --by human y sigue", f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab medida mode seguidas y avisa", f"Corre {COMMAND_WORDS} y avisa"),
            ("Usa encorelab medida accept --by human para aceptar", f"Usa {COMMAND_WORDS} para aceptar"),
            ("Mira encorelab rutas medida para el detalle", f"Mira {COMMAND_WORDS} para el detalle"),
            ("Corre encorelab recap --stage Preflight y lee", f"Corre {COMMAND_WORDS} y lee"),
            ("Corre encorelab hook policy y encorelab hook stop", f"Corre {COMMAND_WORDS} y {COMMAND_WORDS}"),
            # con su texto entre comillas, con un código y con lo que manda la salida a otra parte
            ('Corre encorelab decide add "usar la tabla nueva" --why "es más simple" y sigue', f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab medida answer objetivo 'arreglar el total' y sigue", f"Corre {COMMAND_WORDS} y sigue"),
            ('Corre encorelab decide review D-009 --change "otra cosa" y sigue', f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab recap BUG-001 y sigue", f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab medida start 2>&1 | tee salida.txt y manda el archivo", f"Corre {COMMAND_WORDS} y manda el archivo"),
            ("Corre encorelab facts > salida.txt y sigue", f"Corre {COMMAND_WORDS} y sigue"),
            ("Corre encorelab verify --stamp -v", f"Corre {COMMAND_WORDS}"),
            ("Corre encorelab init tienda --yes y sigue", f"Corre {COMMAND_WORDS} y sigue"),     # una palabra antes de una opción
            # con una variable delante, y entre dos o tres comillas invertidas
            ("Deja PYTHONPATH=. encorelab medida start corriendo", f"Deja {COMMAND_WORDS} corriendo"),
            ("Listo. PYTHONPATH=. python3 -m encorelab agents doctor quedó bien", "Listo. Un comando de EncoreLab quedó bien"),
            ("Mira ```encorelab medida start``` y ``encorelab resume`` ahora", f"Mira {COMMAND_WORDS} y {COMMAND_WORDS} ahora"),
            # la frase que sigue después del comando se queda entera
            ("encorelab medida close cierra la etapa", "Un comando de EncoreLab cierra la etapa"),
            ("Corre encorelab medida close y cierra la etapa", f"Corre {COMMAND_WORDS} y cierra la etapa"),
            ("Corre encorelab medida y elige", f"Corre {COMMAND_WORDS} y elige"),
            ("¿Corro encorelab medida start?", f"¿Corro {COMMAND_WORDS}?")):
        assert words(said) == shown, said
    # una palabra que el comando no conoce puede ser de la frase: se queda («apply» no es una acción de `medida`)
    assert words("Corre encorelab facts falla siempre") == f"Corre {COMMAND_WORDS} falla siempre"
    assert words("Corre encorelab medida apply cuando puedas") == f"Corre {COMMAND_WORDS} apply cuando puedas"
    # un comando de la persona que cita uno de EncoreLab es de ella
    for mine in ('Quedó con el comando `git commit -m "encorelab medida start"` en el historial',
                 "Anota `echo 'encorelab resume' >> notas.txt` para después", "Corre ./encorelab medida start y bin/encorelab resume"):
        assert words(mine) == mine
    # los subcomandos son los del analizador de argumentos: todos se reconocen, y lo que no es uno no se toca
    shapes = cli.command_shapes()
    listed = next(a for a in cli.build_parser()._actions if isinstance(a, cli.argparse._SubParsersAction))
    assert set(shapes) == set(listed.choices) and {"medida", "decide", "state", "rutas", "routes"} <= set(shapes)
    assert "close" in shapes["medida"][0] and "--handoff" in shapes["medida"][1] and "--deduced" not in shapes["medida"][1]
    # lo que el analizador no trae en una lista: las rutas de `rutas`, los nombres de `hook`, y la etapa de `recap`
    assert shapes["rutas"] == shapes["routes"] and {"medida", "mejora"} <= set(shapes["rutas"][0])
    assert shapes["hook"][0] == ["policy", "stop"] and "--stage" in shapes["recap"][1]
    for name in shapes:
        assert words(f"Corre encorelab {name} ahora") == f"Corre {COMMAND_WORDS} ahora", name
    assert words("Corre encorelab medidas ahora") == "Corre encorelab medidas ahora"


DIRTY = {    # un handoff como no debería venir: nombres de agentes, el permiso, archivos internos, códigos y comandos
    "summary": "Dejé la falla registrada. allowLegacyEdits sigue en false en `.encorelab/config.json`, así que "
               "encore-debugger-fix solo va a preparar el cambio. La decisión D-001 quedó anotada y las claims están en "
               "_encore_sdd/claims/encore-debugger.jsonl. Para seguir corre `encorelab medida start`",
    "risks": ["Revisa D-001 antes de seguir", "El detalle está en `_encore_sdd/claims/encore-debugger.jsonl`",
              "Corre encorelab decide list para ver las decisiones", "El pedido D-123 está en datos/ventas.jsonl:"],
    "open_questions": ["¿Activo allowLegacyEdits?"]}
CLEAN_DID = ("Hizo: Dejé la falla registrada. El permiso para aplicar cambios sigue en false en la configuración de "
             "EncoreLab, así que El que corrige la falla solo va a preparar el cambio. Una decisión quedó anotada "
             "y las claims están en un archivo interno de EncoreLab. Para seguir corre un comando de EncoreLab.")
CLEAN_RISKS = ["Revisa una decisión anotada antes de seguir", "El detalle está en un archivo interno de EncoreLab",
               "Corre un comando de EncoreLab para ver las decisiones", "El pedido D-123 está en datos/ventas.jsonl"]
MINE_KEPT = re.compile(r"D-123|datos/ventas\.jsonl")                 # lo de ella: se saca solo para mirar el resto


def clean(text):
    """Ese texto no trae nombres internos ni comandos de terminal; lo que es de la persona puede estar."""
    rest = MINE_KEPT.sub("", text)
    return INTERNAL.search(rest) is None and COMMAND.search(rest) is None


def test_dirty_handoff_reaches_every_block_and_the_readable_copy_clean(tmp_path, capsys):      # K1 y K3, de punta a punta
    root = fix_route_running(sub(tmp_path, "proyecto"))
    assert run_cli(root, "decide", "add", "--agent", "encore-debugger", "--question", DIRTY_QUESTION, "--chosen", DIRTY_CHOSEN,
                   "--why", "sin el permiso no se aplica nada") == 0
    capsys.readouterr()
    # detenida con ese handoff: el motivo es la primera pregunta abierta
    res = close(root, deliver(root, "encore-debugger", [], status="blocked", **DIRTY))
    (stopped,) = pasted(res["text"])
    assert stopped.splitlines()[0] == f"La etapa 1 ({BUG_ALIAS}) quedó detenida: ¿Activo {PERMISSION_WORDS}?"
    start(root)
    res = close(root, deliver(root, "encore-debugger", [bug_file(root)], **DIRTY))
    (card,) = pasted(res["text"])
    where = "_encore_sdd/ruta-a-la-medida.md"
    assert card.splitlines() == [
        f"Etapa 1 de 2 cerrada · {BUG_ALIAS}", CLEAN_DID, "Entregó: _encore_bugs/ventas/bugs/BUG-001/bug.md",
        "Decidió sin preguntarte:", f"  · {DECIDED}",
        f"Riesgos: {' · '.join(CLEAN_RISKS[:3])} · y 1 más, en {where}.",
        f"Quedó abierto: ¿Activo {PERMISSION_WORDS}?",
        f"Sigue la etapa 2 de 2: {FIX_ALIAS}. Escribe «continuar» cuando quieras seguir."]
    start(root)
    res = close(root, fulfil(root, stage_of(root, 2)))
    (final,) = pasted(res["text"])
    lines = final.splitlines()
    assert lines[2:9] == [
        f"  1. {BUG_ALIAS}: Dejé la falla registrada.",                # la etapa anterior: su primera oración entera
        "     Riesgos:", *(f"       · {risk}." for risk in CLEAN_RISKS[:3]), "       · y 1 más, en el detalle de la ruta.",
        f"     Quedó abierto: ¿Activo {PERMISSION_WORDS}?"]
    assert f"  · {BUG_ALIAS}: {DECIDED}" in lines
    readable = readable_text(root)
    assert (f"- Etapa 1 ({BUG_ALIAS}) · Riesgos: {' · '.join(CLEAN_RISKS)}.\n"
            f"- Etapa 1 ({BUG_ALIAS}) · Quedó abierto: ¿Activo {PERMISSION_WORDS}?\n") in readable
    # la estructura de la copia no cambia: sus secciones, en su orden, y una línea por etapa y por rótulo
    assert re.findall(r"^## .*$", readable, flags=re.M) == [
        "## Lo que entendí", "## Propuestas", "## Etapas", "## Riesgos y lo que quedó abierto", "## Bitácora"]
    for text in (stopped, card, final, readable):
        assert clean(text), INTERNAL.search(MINE_KEPT.sub("", text)) or COMMAND.search(text)
    assert not clean(json.dumps(DIRTY, ensure_ascii=False)) and "D-123 está en datos/ventas.jsonl." in readable
    assert ":." not in card + final + readable and ". el permiso" not in card + final
    # el archivo de ruta y el handoff guardan el texto como llegó
    saved = stage_of(root, 1)
    handoff = json.loads((root / saved["handoff"]).read_text(encoding="utf-8"))
    assert saved["card"]["risks"] == DIRTY["risks"] == handoff["risks"]
    assert saved["card"]["open_questions"] == DIRTY["open_questions"] and saved["summary"] == DIRTY["summary"]
    assert handoff["summary"] == DIRTY["summary"]
    # sin la carpeta del proyecto (quien llama desde fuera), la copia filtra lo que no depende de él
    loose = assisted.render_readable(assisted.load(root), "demo")
    assert "Riesgos: Revisa D-001 antes de seguir · El detalle está en un archivo interno de EncoreLab · " in loose


# ---- K2: el encargo dice siempre cómo se escribe lo que el programa le muestra a la persona tal cual
def test_every_brief_says_how_to_write_what_the_person_reads_as_is(tmp_path):
    from encorelab import cli
    shown = assisted.SHOWN_BRIEF
    assert "\n" not in shown and shown.endswith("sin comandos.")
    # nombra los campos como se llaman donde el agente los escribe: los que lee el cierre, y las opciones de `decide add`
    for field in ("summary", "risks", "open_questions"):
        assert f"`{field}`" in shown
    stop = {"summary": "No pude seguir porque faltan los archivos del sistema.", "risks": ["Falta el respaldo"],
            "open_questions": ["¿Dónde están los archivos?"]}
    assert assisted._stop_reason(stop) == stop["open_questions"][0]
    assert assisted._stop_reason(dict(stop, open_questions=[])) == stop["risks"][0]
    assert assisted._stop_reason({"summary": stop["summary"]}) == stop["summary"]
    assert {"--question", "--chosen"} <= set(cli.command_shapes()["decide"][1])
    assert "`--question` y `--chosen`" in shown and "encorelab decide add" in shown
    for wanted in ("palabras simples", "sin nombres de agentes", "sin códigos", "sin nombres de archivos internos"):
        assert wanted in shown
    # va una vez en el encargo de cada etapa, pida la persona la explicación que pida, y no repite la otra línea
    for explained in assisted._EXPLAIN_WORDS:
        root = sub(tmp_path, explained)
        fix_route_running(root, explicacion=explained)
        for n in (1, 2):
            brief = assisted.next_step(root, AGENTS_ROOT)["brief"]
            assert brief.count(shown) == 1 and brief.count("\n- Lo que la persona lee tal cual") == 1, (explained, n)
            assert brief.index("\n- Explícale a la persona ") < brief.index(shown) < brief.index("\nCIERRE: ")
            assert (assisted.PLAIN_BRIEF in brief) is (explained == "simple")
            if n == 1:
                close(root, fulfil(root, stage_of(root, 1)))
                start(root)
    assert "decide add" not in assisted.PLAIN_BRIEF and "riesgos" not in assisted.PLAIN_BRIEF


# ---- K4: con los cambios sin aplicar, la pregunta 7 no se deduce: se le hace a la persona
def test_success_criterion_is_not_deduced_when_the_changes_stay_unapplied(tmp_path, capsys):
    said_it = "que el total salga bien"
    root = sub(tmp_path, "sin-permiso")
    fix_interview(root)
    before = route_file(root).read_bytes()
    for qid, raw in (("exito-texto", said_it), ("exito", "si"), ("exito", "otro")):
        with rejected(2, f"«{qid}» no se deduce en esta ruta", "los cambios van a quedar preparados y sin aplicar",
                      "se le pregunta a la persona", "guárdalo sin --deduced"):
            assisted.do_answer(root, AGENTS_ROOT, qid, raw, deduced=True)
    out, err = said(capsys, root, "answer", "exito-texto", said_it, "--deduced", code=2)       # por la terminal
    assert out == "" and err == "✗ " + assisted.T["31c"][1].format(id="exito-texto") + "\n"
    assert told(capsys, root, "answer", "exito-texto", said_it, "--deduced", code=2)["error"] == err[2:-1]
    assert route_file(root).read_bytes() == before                   # el rechazo no guarda nada
    assert assisted.next_step(root, AGENTS_ROOT)["question"]["id"] == "exito"
    # lo que ella dijo con sus palabras se guarda igual, sin --deduced
    assisted.do_answer(root, AGENTS_ROOT, "exito", "otro")
    step = assisted.do_answer(root, AGENTS_ROOT, "exito-texto", said_it)["next"]
    route = assisted.load(root)
    assert step["question"]["id"] == "explicacion" and assisted.value_of(route, "exito-texto") == said_it
    assert not assisted._criterion_deduced(route)
    # con el permiso dado los cambios se aplican: `--deduced` sigue valiendo, y «exito» se rechaza como siempre
    allowed = sub(tmp_path, "con-permiso")
    allow_edits(allowed, True)
    fix_interview(allowed)
    with rejected(2, "«exito» no se deduce: la responde la persona"):
        assisted.do_answer(allowed, AGENTS_ROOT, "exito", "si", deduced=True)
    assisted.do_answer(allowed, AGENTS_ROOT, "exito-texto", said_it, deduced=True)
    assert assisted._criterion_deduced(assisted.load(allowed))
    # una ruta que no recibe cambios: también vale
    report = sub(tmp_path, "informe")
    assisted.do_answer(report, AGENTS_ROOT, "objetivo", GOAL_FIX)
    until(report, "exito", necesitas="arreglar", resultado="informe", limites="nada")
    assert not assisted.changes_kept_apart(assisted.load(report), False)
    assert medida(report, "answer", "exito-texto", said_it, "--deduced") == 0
    assert assisted._criterion_deduced(assisted.load(report))
    # las demás preguntas se siguen deduciendo en la ruta con los cambios sin aplicar
    other = sub(tmp_path, "otras")
    fix_interview(other)
    assisted.do_answer(other, AGENTS_ROOT, "explicacion", "simple", deduced=True)
    assert assisted.answer_of(assisted.load(other), "explicacion")["source"] == "deducida"


def test_criterion_deduced_before_knowing_that_the_changes_stay_unapplied_is_asked_again(tmp_path, capsys):
    said_it = "que el total salga bien"

    def early(name, allowed=False):
        """Una entrevista con el criterio deducido antes de saber qué va a entregar la ruta."""
        root = sub(tmp_path, name)
        allow_edits(root, allowed)
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
        assert until(root, "resultado", necesitas="arreglar")["question"]["id"] == "resultado"
        assisted.do_answer(root, AGENTS_ROOT, "exito-texto", said_it, deduced=True)       # todavía vale: no se sabe
        assert assisted._criterion_deduced(assisted.load(root))
        return root

    root = early("sin-permiso")
    res = assisted.do_answer(root, AGENTS_ROOT, "resultado", "cambios")
    assert res["cleared"] == ["exito", "exito-texto"]
    route = assisted.load(root)
    assert assisted.changes_kept_apart(route, False) and not assisted._criterion_deduced(route)
    assert assisted.answer_of(route, "exito") is None and assisted.answer_of(route, "exito-texto") is None
    step = until(root, "exito", limites="nada")                      # la pregunta 7 se le hace a la persona
    assert step["step"] == "pregunta" and step["question"]["id"] == "exito"
    assert "--deduced" not in step["text"].split("\nREGLA: ")[0] and EXITO_APART in pasted(step["text"])[0].splitlines()
    with rejected(2, "«exito-texto» no se deduce en esta ruta"):
        assisted.do_answer(root, AGENTS_ROOT, "exito-texto", said_it, deduced=True)
    # por la terminal se dice qué dejó de valer
    shown = early("terminal")
    out, err = said(capsys, shown, "answer", "resultado", "cambios")
    assert err == "" and "  Dejaron de valer estas respuestas, porque dependían de esta: exito, exito-texto.\n" in out
    # con el permiso dado, o con una ruta que entrega un informe, lo deducido sigue valiendo
    for name, allowed, result in (("con-permiso", True, "cambios"), ("informe", False, "informe")):
        kept = early(name, allowed)
        assert assisted.do_answer(kept, AGENTS_ROOT, "resultado", result)["cleared"] == []
        route = assisted.load(kept)
        assert assisted._criterion_deduced(route) and not assisted.changes_kept_apart(route, allowed)
    # y se borra solo al guardar la respuesta que lo cambia: otra respuesta posterior no vuelve a mirar
    late = fix_interview(sub(tmp_path, "despues")) and tmp_path / "despues"
    route = assisted.load(late)
    assisted._put(route, "exito-texto", said_it, "deducida", "objetivo", "agente")
    assisted._put(route, "exito", "otro", "deducida", "objetivo", "agente")
    assisted.save(late, route)
    assert assisted.do_answer(late, AGENTS_ROOT, "explicacion", "simple")["cleared"] == []
    assert assisted._criterion_deduced(assisted.load(late))


def test_route_file_that_already_has_a_deduced_criterion_still_loads(tmp_path):
    root = sub(tmp_path, "de-antes")                                 # lo que un kernel anterior dejaba guardar
    fix_interview(root)
    route = assisted.load(root)
    assisted._put(route, "exito-texto", "que el total salga bien", "deducida", "objetivo", "agente")
    assisted._put(route, "exito", "otro", "deducida", "objetivo", "agente")
    assisted.save(root, route)
    route = assisted.load(root)
    assert assisted._criterion_deduced(route) and assisted.changes_kept_apart(route, False)
    assert assisted.shape_problems(route) == []
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["step"] == "pregunta" and step["question"]["id"] == "explicacion"       # no la pregunta de nuevo
    answer_pending(root)
    assisted.do_propose(root, AGENTS_ROOT)
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert assisted.load(root)["success"]["criterion"] == "que el total salga bien"
    for n in (1, 2):
        start(root)
        res = close(root, fulfil(root, stage_of(root, n)))
    assert pasted(res["text"])[0].splitlines()[-1] == (
        "Al empezar anoté cómo ibas a saber que quedó bien: «que el total salga bien». ¿Se cumplió?")
    # y ella la puede corregir con sus palabras en cualquier momento de la entrevista
    again = sub(tmp_path, "corrige")
    fix_interview(again)
    route = assisted.load(again)
    assisted._put(route, "exito-texto", "que el total salga bien", "deducida", "objetivo", "agente")
    assisted._put(route, "exito", "otro", "deducida", "objetivo", "agente")
    assisted.save(again, route)
    assisted.do_answer(again, AGENTS_ROOT, "exito-texto", "que no falle con montos grandes")
    assert not assisted._criterion_deduced(assisted.load(again))


# ---- K5: lo que `encorelab rutas medida` dice de «Que funcione más rápido»
def test_about_says_when_the_speed_improvement_is_measured(tmp_path, capsys):
    line = "«Que funcione más rápido» mide la mejora solo si el proyecto se puede ejecutar; si no, la deja dicha, sin medir."
    assert assisted._ABOUT_LIMITS[2] == line and line in assisted.about_data(AGENTS_ROOT)["limits"]
    assert run_cli(sub(tmp_path, "proyecto"), "rutas", "medida") == 0
    out = capsys.readouterr().out
    assert f"    {line}\n" in out and "declara la mejora" not in out


# ---- K6: el comando del asistente, según el asistente del proyecto, en los dos textos que faltaban
@pytest.mark.parametrize("primary, sign", [("claude", "/"), ("gemini", "/"), ("codex", "$")])
def test_leaving_and_the_recommended_route_use_the_command_of_the_project_assistant(tmp_path, capsys, primary, sign):
    other = "$encore" if sign == "/" else "/encore"                  # la forma del otro asistente: no se nombra
    left = f"✓ ruta a la medida dejada. El proyecto queda libre: {sign}encorelab abre el ciclo normal."
    root = with_primary(sub(tmp_path, "proyecto"), primary)
    interview(root, "saber si mi sistema de ventas es seguro")
    out, _ = said(capsys, root, "leave", "--by", "human")
    assert out == left + "\n"
    again = with_primary(sub(tmp_path, "con-etapa"), primary)        # con una etapa hecha, la segunda línea sigue igual
    accepted(again, "quiero entender qué hace mi sistema", limites="nada")
    close_scout(again)
    assert leave(again)["text"].splitlines() == [left, f"  Lo que ya se hizo sigue en {INVENTARIO} (etapas hechas: 1. El Sapo)"]
    broken = with_primary(sub(tmp_path, "dañada"), primary)          # y con el archivo de ruta dañado
    route_file(broken).write_text("{ esto no es una ruta", encoding="utf-8")
    assert leave(broken)["text"] == left
    # el comando con que empieza la ruta recomendada, dentro del bloque
    for name, kw, answers, command in (("mejora", {}, {"necesitas": "agregar"}, "encorelab"),
                                       ("nuevo", {"code": False}, {"necesitas": "construir", "tienes": "idea"}, "encoreidea")):
        rec = with_primary(sub(tmp_path, name, **kw), primary)
        route = interview(rec, "necesito ayuda con esto", **answers)
        assert route["recommendation"]["command"] == f"/{command}" == routes.start_command(route["recommendation"]["route"])
        step = assisted.next_step(rec, AGENTS_ROOT)
        (block,) = pasted(step["text"])
        assert block.splitlines()[-1] == (f"Se empieza con {sign}{command}. Si quieres ver el detalle de esa ruta, "
                                          "pídemelo.")
        assert other not in block and "Codex" not in block
        assert assisted.do_answer(sub(tmp_path, f"{name}-otra", **kw), AGENTS_ROOT, "objetivo", "x" * 12)["ok"]
    assert assisted.slash_of(root, "/encoreidea") == f"{sign}encoreidea" and assisted.slash_of(root, "encorelab") == "encorelab"


def test_without_a_known_assistant_the_recommended_command_stays_as_it_was(tmp_path):
    root = sub(tmp_path, "proyecto")                                 # sin asistente anotado: como hasta ahora
    assert assisted.primary_of(root) is None and assisted.slash_of(root, "/encorelab") == "/encorelab"
    assert assisted.slash_of(None, "/encoreidea") == "/encoreidea"
    interview(root, "necesito ayuda con esto", necesitas="agregar")
    (block,) = pasted(assisted.next_step(root, AGENTS_ROOT)["text"])
    assert block.splitlines()[-1] == "Se empieza con /encorelab. Si quieres ver el detalle de esa ruta, pídemelo."
    other = sub(tmp_path, "otro")                                    # y al dejar una ruta, las dos formas, como hasta ahora
    interview(other, "saber si mi sistema de ventas es seguro")
    assert leave(other)["text"] == LEFT


# ---- K7: en «Tus entregas quedaron en…», la carpeta larga que comparten dos entregas se dice una vez
LONG = "_encore_bugs/ventas/bugs/BUG-001"


def test_final_summary_names_a_long_folder_shared_by_some_deliveries_once(tmp_path):
    placed = assisted._placed
    assert placed([f"{LONG}/bug.md", f"{LONG}/fix/fix.md", "docs/nota.md"]) == (
        f"{LONG}/: bug.md y fix/fix.md, y en docs/nota.md")
    assert placed([f"{LONG}/bug.md", "docs/nota.md", f"{LONG}/fix/fix.md"]) == (
        f"{LONG}/: bug.md y fix/fix.md, y en docs/nota.md")          # en cualquier orden
    assert placed([f"{LONG}/bug.md", f"{LONG}/fix/fix.md", "_encore_bugs/otro.md"]) == (
        f"{LONG}/: bug.md y fix/fix.md, y en _encore_bugs/otro.md")
    # lo que ya salía bien no cambia: todas en una carpeta, una sola, ninguna carpeta en común, o una carpeta corta
    assert placed([f"{LONG}/bug.md", f"{LONG}/fix/fix.md"]) == f"{LONG}/: bug.md y fix/fix.md"
    assert placed([f"{LONG}/bug.md"]) == f"{LONG}/bug.md"
    assert placed(["docs/a.md", "notas/b.md"]) == "docs/a.md y notas/b.md"
    assert placed(["_encore_sdd/a.md", "_encore_sdd/b.md", "docs/c.md"]) == "_encore_sdd/a.md, _encore_sdd/b.md y docs/c.md"
    assert placed(["_encore_sdd/seguridad/a.md", "_encore_sdd/seguridad/b.md", "_encore_sdd/c.md"]) == (
        "_encore_sdd/: seguridad/a.md, seguridad/b.md y c.md")
    # en el resumen final de una ruta de verdad
    root = sub(tmp_path, "proyecto")
    route = walk(root, NEUTRAL, [], necesitas="arreglar", resultado="cambios")
    first, last = (stage["card"] for stage in route["stages"])
    first["artifacts"] = [f"{LONG}/bug.md"]
    last["artifacts"] = [f"{LONG}/bug.md", f"{LONG}/fix/fix.md", "docs/nota.md"]
    text = assisted.render_final(root, route)
    lines = text.splitlines()
    assert lines[-3:-1] == [f"Tus entregas quedaron en {LONG}/: bug.md y fix/fix.md, y en docs/nota.md.", DETAIL]
    assert f"Están en {LONG}/fix/: CHG-001.diff. {assisted._SHOW_THEM}" in lines[-4]
    assert lines[-3].count(LONG) == 1 and f"{LONG}/bug.md" not in text


# ---- K8: la preparación que falla por un error esperado se dice en simple, y el mensaje del sistema va al agente
@pytest.mark.parametrize("step, says", [
    ("facts", "hace la lista de lo que hay"), ("security", "busca riesgos de seguridad conocidos"),
    ("db", "lee cómo está armada la base de datos"), ("quality", "mide qué tan complejo es el código y cuánto está probado")])
def test_failed_preparation_is_told_with_the_plain_name_of_that_step(tmp_path, step, says):
    assert assisted.PREP_SAYS[step] == says
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    message = "[Errno 28] No space left on device: 'facts.json'"
    why = f"la preparación «{step}» falló: {message}"               # así lo guarda el kernel, hoy y en 44063ff
    assert assisted._PREP_FAILED.format(paso=step) + message == why
    route = assisted.load(root)
    route["stages"][0]["stopped"] = {"at": ago(), "status": "no-empezo", "handoff": None, "why": why}
    assisted.save(root, route)
    found = assisted.next_step(root, AGENTS_ROOT)
    assert (found["step"], found["why"]) == ("detenida", why)
    (block,) = pasted(found["text"])
    assert block.splitlines() == [
        f"La etapa 1 (El Sereno) no pudo empezar: falló la revisión que EncoreLab hace antes de empezar (la que {says}).",
        assisted._STOPPED_WAYS]
    assert f"«{step}»" not in block and "Errno" not in block and "device" not in block     # ni el nombre interno del paso
    assert INTERNAL.search(block) is None and COMMAND.search(block) is None
    assert found["text"].splitlines()[1] == f"{STOPPED_YOU} {DETAIL_YOU} {message}."
    assert "Cuando se resuelva: encorelab medida start (lo intenta de nuevo)." in after_line(found["text"])
    # la pantalla de estado y `resume` siguen con el motivo entero: los lee el asistente
    assert f"no pudo empezar: {why}" in assisted.status_view(root, AGENTS_ROOT)["text"]
    assert f"La etapa no pudo empezar: {why}." in assisted.resume_info(root, StateMachine(root).state)["lines"][0]


def test_other_reasons_for_not_starting_are_told_as_before(tmp_path):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    route = assisted.load(root)
    for why in ("el inventario no trae ninguna oportunidad para El Sereno",
                "la preparación falló: sin más",                     # no es el motivo de un paso: no se traduce
                "hay un archivo cuyo nombre tiene letras que EncoreLab no puede leer"):
        route["stages"][0]["stopped"] = {"at": ago(), "status": "no-empezo", "handoff": None, "why": why}
        assisted.save(root, route)
        found = assisted.next_step(root, AGENTS_ROOT)
        assert pasted(found["text"]) == [f"La etapa 1 (El Sereno) no pudo empezar: {why}.\n{assisted._STOPPED_WAYS}"]
        assert found["text"].splitlines()[1] == STOPPED_YOU


# ---- K9: «e» antes de una palabra que suena con «i», y el punto de la línea de `recap`
def test_lists_say_e_before_a_word_that_sounds_like_i(tmp_path):
    join = assisted._and
    assert join(["causa.md", "impacto.md"]) == "causa.md e impacto.md"
    assert join(["bug.md", "fix.md", "inventory.md"]) == "bug.md, fix.md e inventory.md"
    assert join(["los cobros", "«índices»"]) == "los cobros e «índices»" and join(["agujas", "Hilo"]) == "agujas e Hilo"
    assert join(["nieve", "hielo"]) == "nieve y hielo" and join(["cobre", "hierro.md"]) == "cobre y hierro.md"
    assert join(["a.md", "b.md"]) == "a.md y b.md" and join(["a.md", "docs/impacto.md"]) == "a.md y docs/impacto.md"
    assert join(["uno"]) == "uno" and join(["inventory.md", "esencia.md"]) == "inventory.md y esencia.md"
    assert assisted._or(["causa.md", "impacto.md"]) == "causa.md o impacto.md"
    # en los bloques: la línea «Entregó» y la de las entregas del resumen final
    card = {"artifacts": ["_encore_sdd/analisis/causa.md", "_encore_sdd/analisis/impacto.md"]}
    assert assisted._delivered_line(card) == "Entregó, en _encore_sdd/analisis/: causa.md e impacto.md"
    root = sub(tmp_path, "proyecto")
    route = two_stages_done(root)
    route["stages"][0]["card"]["artifacts"] = ["_encore_sdd/esencia.md"]
    route["stages"][1]["card"]["artifacts"] = ["_encore_sdd/esencia.md", "_encore_sdd/inventory.md"]
    assert "Tus entregas quedaron en _encore_sdd/: esencia.md e inventory.md." in assisted.render_final(root, route).splitlines()


# ------------------------------------------------------------------ reparación final: lo que encontró el último revisor
# VK-01: una carpeta de adentro de `.encorelab/` con su barra final, y un archivo de `.encorelab/` en negrita o cursiva
BACKUP_DID = ("Registré la falla. Dejé un respaldo en .encorelab/respaldos/ por si acaso y actualicé "
              "**.encorelab/state.json** al terminar.")
BACKUP_RISK = "Las copias quedaron en .encorelab/assisted/ y no las toqué"
BACKUP_WHY = ("No pude seguir: el respaldo que dejé en .encorelab/respaldos/ no se puede leer. Actualicé "
              "**.encorelab/state.json** y me detuve.")


def test_inner_folder_with_its_slash_and_a_file_in_bold_read_well(tmp_path):
    words = assisted._person_words
    for said, shown in (
            (BACKUP_DID, f"Registré la falla. Dejé un respaldo en {FOLDER_WORDS} por si acaso y actualicé **{FILE_WORDS}** al terminar."),
            (BACKUP_RISK, f"Las copias quedaron en {FOLDER_WORDS} y no las toqué"),
            ("Revisa .encorelab/review/ antes de seguir", f"Revisa {FOLDER_WORDS} antes de seguir"),
            (r"Mira .encorelab/cycles/ y .encorelab\respaldos\ ahora", f"Mira {FOLDER_WORDS} y {FOLDER_WORDS} ahora"),
            ("Borré .encorelab/assisted/viejas/. Está en tienda/.encorelab/respaldos/ entera",
             f"Borré {FOLDER_WORDS}. Está en {FOLDER_WORDS} entera"),
            ("Mira .encorelab/x.json/ y sigue", f"Mira {FOLDER_WORDS} y sigue"),       # una carpeta con nombre de archivo
            # en negrita o en cursiva, los asteriscos son del formato: no hacen un comodín y quedan de a par
            ("Cambié **.encorelab/config.json**: ahora permite editar", f"Cambié **{CONFIG_WORDS}**: ahora permite editar"),
            ("Mira *.encorelab/state.json* y *.encorelab/config.json*", f"Mira *{FILE_WORDS}* y *{CONFIG_WORDS}*"),
            ("Leí ***.encorelab/x.json***, **_encore_sdd/facts.json** y **`.encorelab/y.json`**",
             f"Leí ***{FILE_WORDS}***, **{FILE_WORDS}** y **{FILE_WORDS}**"),
            ("Falla en **.encorelab/state.json:12**.", f"Falla en **{FILE_WORDS}**."),
            ("Está en **.encorelab/respaldos/** y en *.encorelab/*", f"Está en **{FOLDER_WORDS}** y en *{FOLDER_WORDS}*"),
            # la negrita o la cursiva que abre antes de otras palabras y cierra justo después del archivo
            ("**Nota: revisa .encorelab/state.json** y sigue", f"**Nota: revisa {FILE_WORDS}** y sigue"),
            ("**Actualicé .encorelab/config.json**", f"**Actualicé {CONFIG_WORDS}**"),
            ("**Guardé todo en .encorelab/respaldos/** y listo", f"**Guardé todo en {FOLDER_WORDS}** y listo"),
            ("*Ojo: revisa .encorelab/config.json*, por favor", f"*Ojo: revisa {CONFIG_WORDS}*, por favor"),
            ("**.encorelab/a.json, .encorelab/b.json**", f"**{FILE_WORDS}, {FILE_WORDS}**"),
            ("***Ojo: cambió .encorelab/state.json*** hoy", f"***Ojo: cambió {FILE_WORDS}*** hoy"),
            ("- **Riesgo: quedó abierto .encorelab/state.json**\n- **Otro: nada**",
             f"- **Riesgo: quedó abierto {FILE_WORDS}** - **Otro: nada**"),
            ("Mira **.encorelab/state.json** y **Nota: .encorelab/config.json**", f"Mira **{FILE_WORDS}** y **Nota: {CONFIG_WORDS}**"),
            ("**Actualicé .encorelab/state.json, .encorelab/config.json**", f"**Actualicé {FILE_WORDS}, {CONFIG_WORDS}**"),
            ("**Revisé los archivos .encorelab/a.json y .encorelab/b.json** hoy", "**Revisé 2 archivos internos de EncoreLab** hoy"),
            ("**Archivos: .encorelab/state.json, .encorelab/config.json**", "**2 archivos internos de EncoreLab**"),
            # también en un párrafo largo de una sola línea, con otras negritas ya cerradas más atrás
            ("**Hecho:** probé el carrito con tres productos y sumó bien. **Ojo:** falta probar el pago con tarjeta en "
             "producción. **Pendiente:** falta probar el pago con tarjeta en producción. **Guardé el avance en "
             ".encorelab/assisted-route.json** y sigo mañana.",
             "**Hecho:** probé el carrito con tres productos y sumó bien. **Ojo:** falta probar el pago con tarjeta en "
             "producción. **Pendiente:** falta probar el pago con tarjeta en producción. **Guardé el avance en "
             f"{FILE_WORDS}** y sigo mañana."),
            # un comodín sigue nombrando varios archivos, también en negrita y cuando es un nivel entero de la ruta
            ("Leí .encorelab/*.json y .encorelab/assisted/*", f"Leí {SOME_FILES} y {SOME_FILES}"),
            ("Mira **.encorelab/*.json** ahora", f"Mira **{SOME_FILES}** ahora"),
            ("**Leí .encorelab/*.json** ahora", f"**Leí {SOME_FILES}** ahora"),
            ("Leí .encorelab/**/*.json y .encorelab/*/x.json", f"Leí {SOME_FILES} y {SOME_FILES}"),
            # y sigue siéndolo al final del nombre cuando la negrita o la cursiva de antes ya cerró
            ("**Nota:** leí .encorelab/state* y sigo", f"**Nota:** leí {SOME_FILES} y sigo"),
            ("**Nota:** borré .encorelab/respaldos/** entera", f"**Nota:** borré {SOME_FILES} entera"),
            ("Queda **pendiente\nMira .encorelab/respaldos/** entera", f"Queda **pendiente Mira {SOME_FILES} entera"),   # otra línea
            # y en un párrafo largo de una sola línea, sin negrita o con todas las de antes ya cerradas
            ("Revisé el inicio de sesión, el carrito, el pago con tarjeta, el envío de correos, la página de precios, "
             "el buscador, el registro de clientes y el panel de administración, y dejé anotado qué partes no tienen "
             "pruebas todavía. Al final borré .encorelab/respaldos/** entera",
             "Revisé el inicio de sesión, el carrito, el pago con tarjeta, el envío de correos, la página de precios, "
             "el buscador, el registro de clientes y el panel de administración, y dejé anotado qué partes no tienen "
             f"pruebas todavía. Al final borré {SOME_FILES} entera"),
            ("**Hecho:** probé el carrito con tres productos y sumó bien. **Ojo:** falta probar el pago con tarjeta en "
             "producción. **Pendiente:** falta probar el pago con tarjeta en producción. **Nota:** al final borré "
             ".encorelab/respaldos/** entera",
             "**Hecho:** probé el carrito con tres productos y sumó bien. **Ojo:** falta probar el pago con tarjeta en "
             "producción. **Pendiente:** falta probar el pago con tarjeta en producción. **Nota:** al final borré "
             f"{SOME_FILES} entera"),
            ("*Nota*: leí .encorelab/x* y sigo", f"*Nota*: leí {SOME_FILES} y sigo"),
            ("Multipliqué 2 * 3 y guardé en .encorelab/assisted-*", f"Multipliqué 2 * 3 y guardé en {SOME_FILES}"),
            # un asterisco solo es también un comodín corriente: después de una barra lo es siempre, y otro comodín
            # más atrás («*.tmp», «*test.js») no abre una cursiva
            ("*Guardé todo en .encorelab/respaldos/* y listo", f"*Guardé todo en {SOME_FILES} y listo"),
            ("Borré *.tmp y .encorelab/assisted/* ayer", f"Borré *.tmp y {SOME_FILES} ayer"),
            ("Corrí *test.js y borré .encorelab/state.json*", f"Corrí *test.js y borré {SOME_FILES}")):
        assert words(said) == shown, said
        assert INTERNAL.search(shown) is None and "EncoreLab" in shown, said
    # de punta a punta: la tarjeta de una etapa que cierra bien y el bloque de una etapa detenida
    root = fix_route_running(sub(tmp_path, "proyecto"))
    res = close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=[BACKUP_WHY]))
    assert pasted(res["text"])[0].splitlines()[0] == (
        f"La etapa 1 ({BUG_ALIAS}) quedó detenida: No pude seguir: el respaldo que dejé en {FOLDER_WORDS} no se puede "
        f"leer. Actualicé **{FILE_WORDS}** y me detuve.")
    start(root)
    res = close(root, deliver(root, "encore-debugger", [bug_file(root)], summary=BACKUP_DID, risks=[BACKUP_RISK]))
    card = pasted(res["text"])[0].splitlines()
    assert card[1] == (f"Hizo: Registré la falla. Dejé un respaldo en {FOLDER_WORDS} por si acaso y actualicé "
                       f"**{FILE_WORDS}** al terminar.")
    assert f"Riesgos: Las copias quedaron en {FOLDER_WORDS} y no las toqué." in card
    assert stage_of(root)["card"]["risks"] == [BACKUP_RISK]             # lo guardado sigue como llegó


# VA-01: cuando el tope de 200 letras corta la línea, las aperturas y los cierres se cuentan en orden, y un cierre sin
# nada abierto (de un tramo que quedó a medias) no cuenta. Sin corte, la cuenta sigue siendo la de siempre
LONG_DID = ("Revisé el inicio de sesión, el carrito, el pago con tarjeta, el envío de correos, la página de precios, "
            "el buscador y el registro de clientes, y")
SHORT_STAR = "Borré build/** y usé **kwargs en la función; al final limpié .encorelab/respaldos/** entera."


def test_emphasis_past_the_200_letter_cap_counts_in_order_and_only_when_the_cap_cut_the_line():
    words = assisted._person_words
    for at, said, shown in (
            # una sola apertura a la vista y, antes, un cierre que quedó a medias: en negrita, en cursiva y en triple
            (201, f"**Hecho:** {LONG_DID} anoté qué partes no ti **Guardé el avance en .encorelab/state.json** y sigo.",
             f"**Hecho:** {LONG_DID} anoté qué partes no ti **Guardé el avance en {FILE_WORDS}** y sigo."),
            (203, f"*Hecho:* {LONG_DID} anoté qué partes no tienen pruebas *Nota: revisa .encorelab/state.json* y sigue.",
             f"*Hecho:* {LONG_DID} anoté qué partes no tienen pruebas *Nota: revisa {FILE_WORDS}* y sigue."),
            (204, f"***Hecho:*** {LONG_DID} anoté qué partes no tienen pru ***Ojo: cambió .encorelab/state.json*** hoy.",
             f"***Hecho:*** {LONG_DID} anoté qué partes no tienen pru ***Ojo: cambió {FILE_WORDS}*** hoy."),
            # dos cierres sueltos antes de la primera apertura
            (206, f"**Hecho: listo** y el precio** sube. {LONG_DID} a **Guardé el avance en .encorelab/state.json** y sigo.",
             f"**Hecho: listo** y el precio** sube. {LONG_DID} a **Guardé el avance en {FILE_WORDS}** y sigo."),
            # una negrita dentro de otra que sigue abierta: se cuenta igual que en una línea corta
            (208, f"**Hecho:** {LONG_DID} anoté **Nota: revisa **todo** y guarda el avance en .encorelab/state.json** hoy.",
             f"**Hecho:** {LONG_DID} anoté **Nota: revisa **todo** y guarda el avance en {FILE_WORDS}** hoy."),
            # un comodín de verdad después de una negrita que cerró pegada a un punto: ese cierre no abre otra
            (201, "**Hecho:** El despacho a regiones quedó como pediste. El menú ya se ve bien en el teléfono. También revisé "
                  "el pago con tarjeta y funciona. **Guardé una copia en .encorelab/respaldos/**. Al final borré "
                  ".encorelab/assisted/** entera.",
             "**Hecho:** El despacho a regiones quedó como pediste. El menú ya se ve bien en el teléfono. También revisé "
             f"el pago con tarjeta y funciona. **Guardé una copia en {FOLDER_WORDS}**. Al final borré {SOME_FILES} entera."),
            (220, f"**Hecho:** probé todo y quedó listo.**(nota) {LONG_DID} anoté qué par **Nota:** borré "
                  ".encorelab/respaldos/** entera.",
             f"**Hecho:** probé todo y quedó listo.**(nota) {LONG_DID} anoté qué par **Nota:** borré {SOME_FILES} entera."),
            # sin corte no cambia nada: en una línea corta, con el archivo en la letra 200 justa y en la segunda línea
            # de un texto largo, un cierre de antes de la primera apertura sí cuenta y el comodín sigue siéndolo
            (61, SHORT_STAR, f"Borré build/** y usé **kwargs en la función; al final limpié {SOME_FILES} entera."),
            (200, f"Borré build/** y usé **kwargs en la función. {LONG_DID[:-6]} Al final limpié .encorelab/respaldos/** entera.",
             f"Borré build/** y usé **kwargs en la función. {LONG_DID[:-6]} Al final limpié {SOME_FILES} entera."),
            (61, f"**Hecho:** {LONG_DID} anoté qué partes no tienen pruebas todavía; mañana sigo con los informes.\n{SHORT_STAR}",
             f"**Hecho:** {LONG_DID} anoté qué partes no tienen pruebas todavía; mañana sigo con los informes. "
             f"Borré build/** y usé **kwargs en la función; al final limpié {SOME_FILES} entera.")):
        assert said.rindex(".encorelab") - said.rfind("\n") - 1 == at, said          # dónde cae el archivo en su línea
        assert words(said) == shown, said
        assert INTERNAL.search(shown) is None and "EncoreLab" in shown, said


# VK-02: con comillas invertidas seguidas, con variables de entorno seguidas, con una ruta de muchos niveles y con muchos
# comandos después de una comilla invertida que no cierra, el filtro miraba el resto del texto desde cada posición
def test_filter_does_not_grow_squared_with_repeated_ticks_variables_or_path_levels():
    words = assisted._person_words

    def best(text):
        took = []
        for _ in range(3):
            began = time.perf_counter()
            assert isinstance(words(text), str)
            took.append(time.perf_counter() - began)
        return min(took)

    words("encore")                                                  # los patrones se arman una vez: eso no se mide
    # ocho veces más largo demora unas ocho veces más, no sesenta
    for head, unit, times, tail in (
            ("", "`", 3200, ""), ("", "A=b ", 5000, ""), ("", "A=", 16000, ""), ("", ".encorelab/a/", 3080, ""),
            ("", ".encorelab/a/", 3080, "/"), ("", "_encore_x/a/", 3080, ""), ("", "encorelab --root ", 2400, ""),
            ("`", "encorelab resume ", 4000, ""), ("", "`", 96000, ""),
            ("**Nota: ", "revisa .encorelab/a.json** ", 3600, ""),       # la negrita se busca hacia atrás con tope,
            ("*Nota: ", "revisa .encorelab/a.json* ", 3600, ""),         # y también la cursiva
            ("***Nota: ", "revisa .encorelab/a.json*** ", 3600, "")):    # y la de tres asteriscos
        short, long = best(f"{head}{unit * (times // 8)}{tail} encore"), best(f"{head}{unit * times}{tail} encore")
        assert long < 24 * max(short, 0.005), (head, unit, tail, short, long)
    # y lo que es de verdad sigue saliendo igual: tres comillas invertidas, una variable delante, una ruta honda
    assert words("Mira ```.encorelab/state.json``` ahora") == f"Mira {FILE_WORDS} ahora"
    assert words("Deja A=1 B=2 C=3 encorelab medida start corriendo") == f"Deja {COMMAND_WORDS} corriendo"
    assert words("Está en _encore_sdd/a/b/c/d/e/f/g/h/x.jsonl y en .encorelab/a/b/c/d/e/f/g/h/x.json") == (
        f"Está en {FILE_WORDS} y en {FILE_WORDS}")
    # los topes, en su borde: 12 niveles de carpeta y 6 variables se van; con uno más, lo que sobra queda como viene
    deep, deeper = ".encorelab/" + "a/" * 12, ".encorelab/" + "a/" * 13
    assert words(f"Está en {deep}x.json ya") == f"Está en {FILE_WORDS} ya"
    assert words(f"Mira la carpeta {deep} ya") == f"Mira {FOLDER_WORDS} ya"
    for mine in (f"Está en {deeper}x.json ya", f"Mira la carpeta {deeper} ya"):
        assert words(mine) == mine
    assert words("Deja A=1 B=2 C=3 D=4 E=5 F=6 encorelab resume corriendo") == f"Deja {COMMAND_WORDS} corriendo"
    assert words("Deja A=1 B=2 C=3 D=4 E=5 F=6 G=7 encorelab resume corriendo") == f"Deja A=1 {COMMAND_WORDS} corriendo"


# VK-03: una opción general antes del subcomando (`encorelab --root <carpeta> resume`), como la enseña el programa
def test_filter_takes_out_a_command_with_general_options_before_the_subcommand():
    from encorelab import cli
    words = assisted._person_words
    assert cli.general_options() == (["-h", "--help", "--version"], ["--root"])        # salen del analizador
    for said, shown in (
            ("Corre encorelab --root /home/ana/tienda medida next", f"Corre {COMMAND_WORDS}"),
            ('Corrí encorelab --root "/home/ana/tienda" resume y vi que hay otra ruta', f"Corrí {COMMAND_WORDS} y vi que hay otra ruta"),
            ("Corrí `encorelab --root . medida status` para mirar", f"Corrí {COMMAND_WORDS} para mirar"),
            ("Usé encorelab --root=/home/ana/tienda medida next", f"Usé {COMMAND_WORDS}"),
            ("Corre python3 -m encorelab --root . agents doctor, y avisa", f"Corre {COMMAND_WORDS}, y avisa"),
            ("Deja PYTHONPATH=. encorelab --root 'mi tienda' medida close --handoff _encore_sdd/handoffs/001.json listo",
             f"Deja {COMMAND_WORDS} listo"),
            # una opción general sin valor cierra el comando por sí sola
            ("Mira la versión con encorelab --version", f"Mira la versión con {COMMAND_WORDS}"),
            ("Mira encorelab --help o `encorelab -h`.", f"Mira {COMMAND_WORDS} o {COMMAND_WORDS}."),
            ("Corre `cd tienda && encorelab --version` y mira", f"Corre {COMMAND_WORDS} y mira"),
            ("Usa los comandos encorelab --root . resume y encorelab --version", "Usa 2 comandos de EncoreLab"),
            ("Corre encorelab --root . --version y avisa", f"Corre {COMMAND_WORDS} y avisa"),
            ("Corre encorelab --root a --root b --root c --root d resume y avisa", f"Corre {COMMAND_WORDS} y avisa"),
            # los dos mensajes del programa que enseñan esta forma
            ('Hay otro proyecto más arriba: míralo ahí (encorelab --root "/home/ana/tienda" mode).',
             f"Hay otro proyecto más arriba: míralo ahí ({COMMAND_WORDS})."),
            ('Retómalo desde su carpeta (encorelab --root "/home/ana/tienda" resume).', f"Retómalo desde su carpeta ({COMMAND_WORDS}).")):
        assert words(said) == shown, said
        assert COMMAND.search(shown) is None and "--" not in shown, said
    # sin subcomando, o con una opción que no existe, no es un comando reconocible: queda como vino
    for mine in ("Corre encorelab --root", "Corre encorelab --root /home/ana/tienda y avisa", "Corre encorelab --rooted medida next",
                 "Corre encorelab --root a --root b --root c --root d --root e resume y avisa",      # el tope: 4 opciones
                 "El paquete encorelab --no trae eso", "Corre encorelab --versiones y encorelab -hola", "EncoreLab --version es otra cosa"):
        assert words(mine) == mine


# VK-04: con una ruta terminada, el ciclo sin empezar y el proyecto en piloto automático o en etapa autónoma, `resume`
# dice cuál manda: la regla del modo («no esperes a la persona») vale cuando ella pida el ciclo
@pytest.mark.parametrize("mode, named, rule", [("piloto", "el piloto automático", "PILOTO AUTOMÁTICO: "),
                                               ("etapa", "la etapa autónoma", "ETAPA AUTÓNOMA: ")])
def test_resume_says_which_rule_wins_after_a_finished_route_in_a_mode_that_does_not_wait(tmp_path, capsys, mode, named, rule):
    from encorelab import memory
    alone = (f"Eso manda también sobre {named}: mientras ella no pida el ciclo, no lo abras ni corras el Preflight, aunque "
             "la regla de abajo diga que no la esperes.")
    assert memory.CYCLE_LATER_ALONE.format(mode=memory.ALONE_MODES[mode]) == alone and set(memory.ALONE_MODES) == {"piloto", "etapa"}
    root = sub(tmp_path, "proyecto")
    two_stages_done(root)
    final_answer(root, "si")
    by_step = resume(capsys, root).splitlines()                      # paso a paso: la línea de siempre, sola
    assert by_step.count(memory.CYCLE_LATER) == 1 and not [line for line in by_step if line.startswith("Eso manda también")]
    before = json.loads(resume(capsys, root, "--json"))["assisted"]
    assert run_cli(root, "mode", mode, "--by", "human") == 0
    lines = resume(capsys, root).splitlines()
    at = lines.index(memory.CYCLE_LATER)
    assert lines[at + 1] == alone and lines.count(alone) == lines.count(memory.CYCLE_LATER) == 1
    assert lines[at + 2].startswith("Ahora: ") and lines[at + 3].startswith(rule)     # la regla del modo sigue ahí, después
    assert json.loads(resume(capsys, root, "--json"))["assisted"] == before            # lo que lee un programa no cambia
    # con el Preflight ya abierto y nada cerrado, la línea de siempre sigue y la nueva no va: ahí no se sabe si la
    # persona pidió el ciclo, y la línea nueva lo frenaría
    assert run_cli(root, "mode", "paso", "--by", "human") == 0       # en piloto no se fuerza una compuerta
    assert run_cli(root, "state", "advance", "--force") == 0
    assert run_cli(root, "mode", mode, "--by", "human") == 0
    opened = resume(capsys, root).splitlines()
    assert [line for line in opened if line.startswith("Ahora: ") and "(fase «preflight»)" in line]
    assert opened.count(memory.CYCLE_LATER) == 1 and alone not in opened and [line for line in opened if line.startswith(rule)]
    # el ciclo empezó: ninguna de las dos líneas va, y la regla del modo queda sola
    assert run_cli(root, "mode", "paso", "--by", "human") == 0
    assert run_cli(root, "state", "advance", "--force") == 0
    assert run_cli(root, "mode", mode, "--by", "human") == 0
    gone = resume(capsys, root).splitlines()
    assert memory.CYCLE_LATER not in gone and alone not in gone and [line for line in gone if line.startswith(rule)]
    # sin ruta, o con una que terminó en una recomendación y no se recorrió, tampoco van
    plain, advised = sub(tmp_path, "sin-ruta"), sub(tmp_path, "recomendada")
    interview(advised, "necesito ayuda con esto", necesitas="renovar", renovar_final="mismo")
    assert assisted.load(advised)["status"] == "terminada"
    for other in (plain, advised):
        assert run_cli(other, "mode", mode, "--by", "human") == 0
        lines = resume(capsys, other).splitlines()
        assert memory.CYCLE_LATER not in lines and alone not in lines and [line for line in lines if line.startswith(rule)]


# VK-05: el corte de lo guardado cae dentro de un nombre interno; el bloque lee el motivo entero y no muestra el pedazo
WHY_HEAD = ("No pude terminar de registrar la falla. Corrí encorelab medida close --handoff "
            "_encore_sdd/handoffs/ruta-01-etapa-1-encore-debugger.json y no pasó. Faltan los datos de las ventas de mayo y "
            "nadie supo decirme dónde quedaron guardados. Sin estos no repito el error.")
WHY_SHOWN = ("No pude terminar de registrar la falla. Corrí un comando de EncoreLab y no pasó. Faltan los datos de las "
             "ventas de mayo y nadie supo decirme dónde quedaron guardados. Sin estos no repito el error.")


def test_stop_reason_cut_inside_an_internal_name_shows_no_piece_of_that_name(tmp_path):
    top = assisted.STOP_REASON_MAX
    root = fix_route_running(sub(tmp_path, "proyecto"))
    detained = f"La etapa 1 ({BUG_ALIAS}) quedó detenida: "
    for tail, piece, shown in (
            ("Tampoco pude seguir porque allowLegacyEdits está en false.", "porque allowLega",
             f"Tampoco pude seguir porque {PERMISSION_WORDS} está en false."),
            ("Eso lo tiene que revisar hoy encore-debugger-fix, no yo.", "hoy encore-",
             f"Eso lo tiene que revisar hoy {FIX_ALIAS}, no yo.")):
        why = f"{WHY_HEAD} {tail}"
        assert len(why) > top and why[:top].endswith(piece)          # lo guardado se corta a mitad del nombre
        res = close(root, deliver(root, "encore-debugger", [], status="blocked", open_questions=[why]))
        stopped = stage_of(root)["stopped"]
        assert stopped["why"] == why[:top] and stopped["why_full"] == why
        for text in (res["text"], assisted.next_step(root, AGENTS_ROOT)["text"]):
            (block,) = pasted(text)
            assert block.splitlines()[0] == f"{detained}{WHY_SHOWN} {shown}"
            assert "allowLeg" not in block and "encore" not in block and INTERNAL.search(block) is None
        # un archivo de ruta donde el motivo entero no es un texto (escrito a mano): vale el motivo guardado
        route = assisted.load(root)
        for odd in (5, ["x"], {"a": 1}, ""):
            route["stages"][0]["stopped"]["why_full"] = odd
            assisted.save(root, route)
            (block,) = pasted(assisted.next_step(root, AGENTS_ROOT)["text"])
            assert block.splitlines()[0].startswith(f"{detained}{WHY_SHOWN} {shown.split()[0]} "), odd
        start(root)


# VK-06 (K4, segunda vuelta): el criterio que el agente dedujo cuando la ruta entregaba un informe deja de valer cuando
# la persona, al rechazar la propuesta, pide cambios que van a quedar sin aplicar
def test_criterion_deduced_in_the_first_round_is_asked_again_when_the_second_round_asks_for_changes(tmp_path):
    def second_round(name, deduced):
        """Una ruta que entregaba un informe, propuesta y rechazada: en la segunda vuelta la persona pide cambios."""
        root = sub(tmp_path, name)
        assisted.do_answer(root, AGENTS_ROOT, "objetivo", GOAL_FIX)
        assert until(root, "exito", necesitas="arreglar", resultado="informe", limites="nada")["question"]["id"] == "exito"
        if deduced:
            assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "saber la causa", deduced=True)
        else:
            assisted.do_answer(root, AGENTS_ROOT, "exito", "otro")
            assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "saber la causa")
        answer_pending(root)
        assert assisted._criterion_deduced(assisted.load(root)) is deduced
        assisted.do_propose(root, AGENTS_ROOT)
        redo(root, "quiero que lo arregles, no un informe")
        assert assisted.do_answer(root, AGENTS_ROOT, "objetivo-mal", "no")["next"]["question"]["id"] == "otro-resultado"
        assert not assisted.changes_kept_apart(assisted.load(root), False)
        return root, assisted.do_answer(root, AGENTS_ROOT, "otro-resultado", "cambios")

    root, res = second_round("deducido", True)
    assert res["cleared"] == ["exito", "exito-texto"]
    route = assisted.load(root)
    assert assisted.changes_kept_apart(route, False) and not assisted._criterion_deduced(route)
    assert assisted.answer_of(route, "exito") is None and assisted.answer_of(route, "exito-texto") is None
    step = until(root, "exito")                                      # la pregunta 7 vuelve, y se le hace a la persona
    assert step["step"] == "pregunta" and (step["question"]["id"], step["question"]["num"]) == ("exito", 7)
    assert EXITO_APART in pasted(step["text"])[0].splitlines()
    with rejected(2, "«exito-texto» no se deduce en esta ruta"):
        assisted.do_answer(root, AGENTS_ROOT, "exito-texto", "saber la causa", deduced=True)
    # lo que ella dijo con sus palabras se conserva
    root, res = second_round("dicho", False)
    route = assisted.load(root)
    assert res["cleared"] == [] and assisted.changes_kept_apart(route, False)
    assert assisted.value_of(route, "exito-texto") == "saber la causa" and assisted.answer_of(route, "exito")["source"] == "persona"
    asked = []
    answer_pending(root, asked)                                      # y la pregunta 7 no se le hace de nuevo
    assert "exito" not in asked and "exito-texto" not in asked and "modo" in asked
