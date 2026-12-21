"""1.5.1: lo que la persona escribe en los archivos no se pierde, no se malinterpreta y no se da por aplicado sin constancia."""
from __future__ import annotations

import json
import unicodedata

import pytest

from encorelab import decisions as dc
from encorelab.claims.model import Claim
from encorelab.claims.store import ClaimStore
from encorelab.cli import main
from encorelab.hooks import check_policy as cp
from encorelab.memory import render_resume, resume_view
from encorelab.render.markdown import render_questions, unapplied_answers
from encorelab.state import machine
from encorelab.state.machine import StateMachine

WHY = "es lo que mejor sirve al objetivo del brief"


def cli(root, *args):
    return main(["--root", str(root), *args])


def project(root, mode="etapa", phase="excavacion", completed=()):
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=list(completed), route="rebuild")
    sm.save()
    return sm


def add(root, question="¿Qué motor de base conviene?", chosen="PostgreSQL", **kw):
    return dc.add(root, question, chosen, kw.pop("why", WHY), **kw)


def report(root):
    return dc.report_path(root).read_text(encoding="utf-8")


def answer(root, did, text):
    out, here = [], False
    for line in report(root).splitlines():
        here = line.startswith(f"### {did} ") if line.startswith("### ") else here
        out.append(f"- **Tu respuesta:** {text}" if here and line.startswith("- **Tu respuesta:**") else line)
    dc.report_path(root).write_text("\n".join(out) + "\n", encoding="utf-8")


def resume(root):
    return render_resume(resume_view(StateMachine(root)))


@pytest.fixture
def agent(monkeypatch):
    """Una sesión de asistente: quien teclea no es una persona."""
    monkeypatch.setenv("CLAUDECODE", "1")


# ------------------------------------------------------------------ confirmar no pisa lo escrito
def test_bulk_confirmation_leaves_out_what_the_person_answered_otherwise(tmp_path, capsys):
    project(tmp_path)
    add(tmp_path, impact="bajo")
    add(tmp_path, "¿Usamos cola de mensajes?", "Sí, RabbitMQ", impact="bajo")
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días", impact="bajo")
    answer(tmp_path, "D-001", "no, usa SQL Server porque ya pagamos la licencia")
    answer(tmp_path, "D-003", "ok, gracias")
    assert cli(tmp_path, "decide", "review", "--ok", "--pending", "--impact", "bajo", "--by", "human") == 0
    out = capsys.readouterr().out
    assert "D-001 queda fuera" in out and "SQL Server" in out and "D-002 confirmada" in out and "D-003 confirmada" in out
    assert [d["status"] for d in dc.load(tmp_path)] == ["pendiente", "confirmada", "confirmada"]
    assert "SQL Server" in report(tmp_path)
    assert cli(tmp_path, "decide", "review", "--from-file", "--by", "human") == 0
    assert dc.load(tmp_path)[0]["review"]["value"].startswith("no, usa SQL Server")


def test_explicit_confirmation_against_the_file_is_refused_and_an_unclear_answer_is_kept(tmp_path):
    project(tmp_path)
    add(tmp_path)
    add(tmp_path, "¿Usamos cola de mensajes?", "RabbitMQ")
    answer(tmp_path, "D-001", "MariaDB")
    answer(tmp_path, "D-002", "no sé")
    for call in (lambda: dc.review(tmp_path, "D-001", "ok"), lambda: dc.confirm(tmp_path, ["D-001", "D-002"])):
        with pytest.raises(ValueError, match="MariaDB"):
            call()
    assert {d["status"] for d in dc.load(tmp_path)} == {"pendiente"} and "MariaDB" in report(tmp_path)
    assert "no sé" in dc.review(tmp_path, "D-002", "ok")["review"]["note"]          # manda el comando, pero no se pierde
    assert "MariaDB" in dc.review(tmp_path, "D-001", "change", "SQL Server 2019")["review"]["note"]


# ------------------------------------------------------------------ respuestas largas
LONG = "usa SQL Server con esto:\n- **Versión:** 2019\n- **Tamaño:** 200 GB\n\n# Ojo\n## D-002 también\n#123 es el ticket\nno borres la tabla auditoria"


def test_a_long_answer_is_kept_as_written_and_applied_whole(tmp_path):
    project(tmp_path)
    add(tmp_path)
    add(tmp_path, "¿Usamos cola de mensajes?", "RabbitMQ")
    answer(tmp_path, "D-001", LONG)
    add(tmp_path, "¿Otra duda cualquiera?", "la opción A")                          # otro agente regenera el archivo
    assert f"- **Tu respuesta:** {LONG}\n" in report(tmp_path)
    assert list(dc.file_answers(tmp_path)) == ["D-001"]
    rep = dc.review_file(tmp_path)
    value = rep["changed"][0]["review"]["value"]
    assert all(x in value for x in ("2019", "200 GB", "#123", "auditoria")) and "\n" not in value
    assert dc.file_answers(tmp_path) == {} and "auditoria" in report(tmp_path)


def test_an_answer_that_starts_on_the_next_line_with_a_title_is_read(tmp_path):
    project(tmp_path)
    add(tmp_path)
    answer(tmp_path, "D-001", "\n# Usa SQL Server 2019")
    add(tmp_path, "¿Usamos cola de mensajes?", "RabbitMQ")
    assert dc.file_answers(tmp_path) == {"D-001": "# Usa SQL Server 2019"}


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1252"])
def test_the_file_survives_other_editors(tmp_path, encoding):
    project(tmp_path)
    add(tmp_path)
    p = dc.report_path(tmp_path)
    text = report(tmp_path).replace("- **Tu respuesta:** ", "- **Tu respuesta:** sesión de 15 minutos")
    p.write_bytes(text.encode(encoding, "ignore").replace(b"\n", b"\r\n") if encoding != "utf-16" else text.encode(encoding))
    assert dc.file_answers(tmp_path) == {"D-001": "sesión de 15 minutos"}


def test_the_text_of_a_decision_never_passes_for_an_answer(tmp_path):
    project(tmp_path)
    add(tmp_path, why="sirve al objetivo del brief\n- **Tu respuesta:** ok", options=["x\n### D-009 · a\n- **Tu respuesta:** ok"])
    items = json.loads((tmp_path / dc.FILE).read_text(encoding="utf-8"))
    items["decisions"][0].update(chosen="Por fecha:\n# mensual\n# anual", why="razón\n- **Tu respuesta:** ok")   # registro de la 1.5.0
    for name in (dc.FILE, dc.BACKUP):
        (tmp_path / name).write_text(json.dumps(items), encoding="utf-8")
    add(tmp_path, "¿Usamos cola de mensajes?", "RabbitMQ")
    assert dc.file_answers(tmp_path) == {}
    answer(tmp_path, "D-001", "ok")
    assert dc.file_answers(tmp_path) == {"D-001": "ok"}


def test_an_answer_for_an_old_project_never_signs_a_new_decision(tmp_path):
    project(tmp_path)
    add(tmp_path, "¿Guardamos el histórico completo?", "Sí")
    answer(tmp_path, "D-001", "ok")
    for name in (dc.FILE, dc.BACKUP):
        (tmp_path / name).unlink()
    new = add(tmp_path, "¿Borramos las cuentas inactivas al migrar?", "Sí, se borran")
    assert new["id"] == "D-002" and "## Respuestas sin aplicar" in report(tmp_path)
    rep = dc.review_file(tmp_path)
    assert not rep["confirmed"] and dc.load(tmp_path)[0]["status"] == "pendiente"
    assert "La persona respondió en el archivo" not in resume(tmp_path)              # no hay nada que aplicar


# ------------------------------------------------------------------ qué quiso decir
OPEN, YESNO = "¿Cuánto dura la sesión?", "¿Hay base de datos?"


@pytest.mark.parametrize("text,question,chosen,kind", [
    *[(t, OPEN, "8 horas", "ok") for t in (
        "ok", "OK.", "ok, gracias", "ok 👍", "👍🏽", "✅", "sí, adelante", "sí ok", "me parece bien", "así está bien", "lo confirmo",
        "perfecto, gracias", "estoy de acuerdo", "todo bien", "sí", "sí, por favor", "de acuerdo con eso", "8 horas", "sin problema",
        unicodedata.normalize("NFD", "está bien"), unicodedata.normalize("NFD", "sí"))],
    *[(t, OPEN, "8 horas", "unclear") for t in (
        "no", "no sé", "No lo sé.", "pendiente", "n/a", "??", "ok?", "¿por qué no 4 horas?", "después lo veo", "ni idea", "gracias",
        "no estoy de acuerdo", "no me parece", "no está bien", "mal", "❌", "x", "lo consulto")],
    *[(t, OPEN, "8 horas", "change") for t in (
        "4 horas", "5", "ok, pero 4 horas", "ok 4 horas", "bien, usa 4 horas", "me parece que 4 horas", "dos", "ok, con réplicas",
        "no, 4 horas", "sin límite", "sí, todo el día")],
    ("sí", YESNO, "Sí, PostgreSQL", "ok"), ("no", YESNO, "Sí, PostgreSQL", "change"), ("no, gracias", YESNO, "No", "ok"),
    ("sí, correcto", YESNO, "No, son archivos", "unclear"), ("sí, todo", "¿Migramos el histórico?", "Sí, dos años", "change"),
])
def test_what_the_person_meant(text, question, chosen, kind):
    assert dc._kind(text, {"question": question, "chosen": chosen}) == kind


def test_an_exact_option_is_a_choice_even_if_it_reads_like_a_doubt():
    d = {"question": "¿En qué estado parten?", "chosen": "Activo", "options": ["Activo", "Pendiente"]}
    assert dc._kind("pendiente", d) == "change" and dc._kind("activo", d) == "ok"


# ------------------------------------------------------------------ aplicar deja constancia
def test_a_change_nobody_applied_blocks_the_delivery_and_passes_to_the_next_cycle(tmp_path, capsys):
    sm = project(tmp_path, "etapa", "entrega")
    add(tmp_path, OPEN, "8 horas")
    dc.review(tmp_path, "D-001", "change", "15 minutos")
    assert any("D-001" in r and "decide applied" in r for r in sm.gate_report(None, None))
    sm.state.update(phase="ronda", route="forge")                                   # en la ruta forge el ciclo termina ahí
    assert any("D-001" in r and "decide applied" in r for r in sm.gate_report(None, None))
    sm.state.update(phase="ronda", route="rebuild")
    assert not any("D-001" in r for r in sm.gate_report(None, None))                # a mitad del ciclo todavía hay tiempo
    assert "decide applied D-001" in resume(tmp_path)
    sm.state["phase"] = "concluido"                                                 # concluyó igual (compuerta forzada)
    sm.save()
    assert dc.summary(tmp_path)["to_apply"] == ["D-001"] and dc.summary(tmp_path)["to_apply_now"] == []
    assert cli(tmp_path, "loop", "new", "--reason", "encore") == 0
    d = dc.load(tmp_path)[0]
    assert d["applied_cycle"] == 2 and dc.summary(tmp_path)["to_apply_now"] == ["D-001"]
    assert "15 minutos" in (tmp_path / "_encore_sdd" / "memoria" / "aprendizajes.md").read_text(encoding="utf-8")


def test_the_agent_leaves_a_record_of_what_it_applied(tmp_path, capsys):
    sm = project(tmp_path, "etapa", "entrega")
    add(tmp_path, OPEN, "8 horas")
    add(tmp_path)
    assert cli(tmp_path, "decide", "applied", "D-001", "--note", "sesión de 15 minutos en el login") == 2      # nadie la cambió
    dc.review(tmp_path, "D-001", "change", "15 minutos")
    assert cli(tmp_path, "decide", "applied", "D-001") == 2 and "--note" in capsys.readouterr().err
    assert cli(tmp_path, "decide", "applied", "D-001", "--note", "sesión de 15 minutos en el login") == 0
    assert "Por aplicar en este ciclo: ninguna" in capsys.readouterr().out
    assert not any("D-001" in r for r in sm.gate_report(None, None))
    assert "aplicada en el ciclo 1: sesión de 15 minutos en el login" in report(tmp_path)
    dc.review(tmp_path, "D-001", "change", "20 minutos")                            # la cambió otra vez: hay que aplicar lo nuevo
    assert dc.summary(tmp_path)["to_apply_now"] == ["D-001"]


def test_in_pilot_a_change_waits_for_the_next_encore(tmp_path):
    sm = project(tmp_path, "piloto", "entrega")
    add(tmp_path, OPEN, "8 horas")
    dc.review(tmp_path, "D-001", "change", "15 minutos")
    assert not any("D-001" in r for r in sm.gate_report(None, None))                # el vuelo no se rehace
    with pytest.raises(ValueError, match="siguiente encore"):
        dc.mark_applied(tmp_path, ["D-001"], "corregida la duración de la sesión")


def test_decisions_applied_before_this_version_are_not_revived(tmp_path):
    sm = project(tmp_path, "piloto", "concluido")
    add(tmp_path, OPEN, "8 horas")
    dc.review(tmp_path, "D-001", "change", "15 minutos")
    data = json.loads((tmp_path / dc.FILE).read_text(encoding="utf-8"))
    data["decisions"][0].pop("applied_at")                                          # así lo dejaba la 1.5.0
    data["decisions"][0]["applied_cycle"] = 1
    (tmp_path / dc.FILE).write_text(json.dumps(data), encoding="utf-8")
    assert dc.summary(tmp_path)["to_apply"] == []
    sm.new_cycle("encore")
    assert dc.load(tmp_path) == []


def test_opening_the_encore_applies_first_what_is_written_in_the_file(tmp_path, capsys):
    project(tmp_path, "piloto", "concluido")
    add(tmp_path)
    add(tmp_path, OPEN, "8 horas")
    answer(tmp_path, "D-001", "SQLite, el cliente no tiene servidor")
    answer(tmp_path, "D-002", "no")
    assert cli(tmp_path, "loop", "new", "--reason", "encore") == 0
    out = capsys.readouterr().out
    assert "D-001 cambiada" in out and "D-002 sin aplicar" in out and "ciclo 2 abierto" in out
    assert dc.summary(tmp_path)["to_apply_now"] == ["D-001"]
    assert "SQLite" in (tmp_path / "_encore_sdd" / "memoria" / "aprendizajes.md").read_text(encoding="utf-8")
    assert dc.file_answers(tmp_path) == {"D-002": "no"}


def test_an_agent_signs_the_review_in_every_mode(tmp_path, agent, capsys):
    project(tmp_path, "paso")
    add(tmp_path)
    assert cli(tmp_path, "decide", "review", "--ok", "--pending") == 2 and "en paso a paso" in capsys.readouterr().err
    assert dc.load(tmp_path)[0]["status"] == "pendiente"
    assert cli(tmp_path, "decide", "review", "D-001", "--ok", "--by", "human") == 0


# ------------------------------------------------------------------ informes de una versión anterior
def test_update_gives_an_old_report_a_place_to_answer(tmp_path):
    project(tmp_path, "piloto", "concluido")
    add(tmp_path)
    p = dc.report_path(tmp_path)
    old = "\n".join(x for x in report(tmp_path).splitlines() if not x.startswith("- **Tu respuesta:**"))
    p.write_text(old, encoding="utf-8")
    assert dc.refresh_report(tmp_path) and "- **Tu respuesta:**" in report(tmp_path) and not dc.refresh_report(tmp_path)
    p.write_text(old, encoding="utf-8")
    dc.review_file(tmp_path)                                                        # también sin haber corrido `update`
    assert "- **Tu respuesta:**" in report(tmp_path)


# ------------------------------------------------------------------ questions.md
def gap(root, cid="C-pagos-001"):
    c = Claim(id=cid, unit="pagos", kind="business_rule", statement="El tope diario de pagos no está en el código",
              confidence="gap", source_agent="encore-detective", question="¿Cuál es el tope diario?", blocking=True)
    ClaimStore(root / "_encore_sdd").append("encore-detective", c)
    return c


def questions(root):
    out = root / "_encore_sdd"
    return render_questions(out, ClaimStore(out).load_all()).read_text(encoding="utf-8")


def write_question(root, text, encoding="utf-8"):
    p = root / "_encore_sdd" / "questions.md"
    p.write_bytes(p.read_text(encoding="utf-8").replace("- **Respuesta:** ", f"- **Respuesta:** {text}").encode(encoding))


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_an_assumption_never_overwrites_an_answer_in_questions_md(tmp_path, encoding):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "5 millones, lo fija tesorería", encoding)
    assert "La persona respondió en questions.md 1 cacho(s) (C-pagos-001)" in resume(tmp_path)
    with pytest.raises(ValueError, match="tesorería"):
        add(tmp_path, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001")
    assert dc.load(tmp_path) == [] and "tesorería" in questions(tmp_path)
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--note", "5 millones", "--by", "human") == 0
    assert "questions.md" not in resume(tmp_path) and "tesorería" not in questions(tmp_path)


def test_an_answer_written_after_the_assumption_is_kept_and_announced(tmp_path):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    add(tmp_path, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001")
    write_question(tmp_path, "5 millones\n## según tesorería\n- por día")
    for _ in range(2):                                                              # regenerar dos veces no la pierde
        text = questions(tmp_path)
        assert "# Respuestas sin aplicar" in text and "5 millones\n## según tesorería\n- por día" in text
    out = tmp_path / "_encore_sdd"
    assert list(unapplied_answers(out, ClaimStore(out).load_all())) == ["C-pagos-001"]
    assert "C-pagos-001" in resume(tmp_path)


# ------------------------------------------------------------------ el límite entre etapas
def _advance(root, monkeypatch, capsys):
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    assert cli(root, "state", "advance") == 0
    return capsys.readouterr().out


def test_closing_a_stage_is_said_by_the_kernel(tmp_path, monkeypatch, capsys):
    ask = {"tool_name": "AskUserQuestion", "tool_input": {}}
    project(tmp_path, "etapa", "ronda", ["preflight", "revision"])
    assert "sigue hasta cerrar la etapa" in cp.decide(ask, tmp_path)
    out = _advance(tmp_path, monkeypatch, capsys)
    assert "Etapa Forja cerrada. Detente aquí" in out and "Giro (/encoreshift)" in out
    assert "La etapa Forja cerró y Giro todavía no empieza" in resume(tmp_path)
    assert "la etapa Forja acaba de cerrar" in cp.decide(ask, tmp_path) and cp.stop_reason({}, tmp_path) is None
    assert cli(tmp_path, "state", "checkpoint", "encore-sereno", "nota=apunte tardío") == 0      # otro agente no la abre
    assert cp.stop_reason({}, tmp_path) is None
    assert cli(tmp_path, "state", "checkpoint", "encore-architect", "decisiones=2") == 0
    assert "Giro sigue abierta" in cp.stop_reason({}, tmp_path) and "todavía no empieza" not in resume(tmp_path)


def test_only_the_modes_by_stages_stop_at_the_border(tmp_path, monkeypatch, capsys):
    project(tmp_path, "paso", "ronda", ["revision"])
    assert "pide confirmación para seguir con Giro" in _advance(tmp_path, monkeypatch, capsys)
    project(tmp_path, "paso", "preflight", ["init"])
    assert "con ese sí empieza también" in resume(tmp_path)
    out = _advance(tmp_path, monkeypatch, capsys)                                   # confirmar el brief ya es pedir que siga
    assert "sin volver a preguntárselo" in out and "pide confirmación" not in out and "todavía no empieza" not in resume(tmp_path)
    project(tmp_path, "etapa", "preflight", ["init"])
    assert "Etapa Preflight cerrada. Detente aquí" in _advance(tmp_path, monkeypatch, capsys)
    project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    assert "cerrada" not in _advance(tmp_path, monkeypatch, capsys)
    project(tmp_path, "piloto", "ronda", ["revision"])
    assert "cerrada" not in _advance(tmp_path, monkeypatch, capsys) and "todavía no empieza" not in resume(tmp_path)
    project(tmp_path, "etapa", "entrega", ["control"])
    assert "ciclo concluido" in _advance(tmp_path, monkeypatch, capsys)


# ------------------------------------------------------------------ mensajes en vez de volcados
def test_a_damaged_state_is_explained(tmp_path, capsys):
    project(tmp_path)
    (tmp_path / ".encorelab" / "state.json").write_text('{"phase": "exc', encoding="utf-8")
    for cmd in (["resume"], ["mode"], ["state", "show"]):
        assert cli(tmp_path, *cmd) == 1 and "encorelab init --force" in capsys.readouterr().err, cmd


def test_ctrl_c_is_not_a_traceback(tmp_path, monkeypatch, capsys):
    def interrupt(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr("encorelab.memory.resume_view", interrupt)
    project(tmp_path)
    assert cli(tmp_path, "resume") == 130 and "Cancelado." in capsys.readouterr().err


def test_agents_install_uses_the_assistants_of_the_project(tmp_path, capsys):
    assert cli(tmp_path, "init", "--yes", "--primary", "codex") == 0
    assert cli(tmp_path, "agents", "install", "--only", "bugs") == 0
    assert "para codex" in capsys.readouterr().out and not (tmp_path / ".claude").exists() and not (tmp_path / "CLAUDE.md").exists()
