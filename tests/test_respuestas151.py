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
    *[(t, OPEN, "8 horas", "ok") for t in ("sí po", "claro que sí", "sí, claro", "exacto", "totalmente de acuerdo", "ok por mí",
                                          "ok, sigamos", "dale nomás")],
    *[(t, OPEN, "8 horas", "unclear") for t in (
        "aún no sé", "todavía no sé, lo veo con tesorería", "no sé, decide tú", "no se todavía", "no entiendo la pregunta",
        "lo confirmo mañana", "te confirmo después", "pendiente, lo ve Pedro", "hay que preguntarle a Juan", "me da igual",
        "decide tú", "voy a consultarlo con el área", "claro", "ya", "por supuesto", "déjalo así")],
    *[(t, OPEN, "8 horas", "change") for t in (
        "no se cierra", "no se cierra nunca", "no estoy seguro, pero usa la del banco", "pendiente de pago", "lo que diga el banco",
        "hay que preguntar antes de cerrarla", "no sé, mejor corta", "te confirmo que son 4 horas")],
    # lo decidido empieza con «No» o «Si», pero no es la respuesta a una pregunta de sí o no
    ("no", "¿Cuántos intentos se permiten?", "No más de 3 y se bloquea", "unclear"),
    ("sí", "¿Qué hacemos con el histórico de 2015?", "No migrarlo, queda para consulta", "ok"),
    ("no", "¿Cuándo se suspende la cuenta?", "Si pasan 30 días sin pago", "unclear"),
    ("no", "Para el histórico, ¿qué hacemos?", "No migrarlo", "unclear"),
    ("sí, correcto", YESNO, "No, son archivos", "unclear"), ("sí, todo", "¿Migramos el histórico?", "Sí, dos años", "change"),
])
def test_what_the_person_meant(text, question, chosen, kind):
    assert dc._kind(text, {"question": question, "chosen": chosen}) == kind


def test_an_exact_option_is_a_choice_even_if_it_reads_like_a_doubt():
    d = {"question": "¿En qué estado parten?", "chosen": "Activo", "options": ["Activo", "Pendiente"]}
    assert dc._kind("pendiente", d) == "change" and dc._kind("activo", d) == "ok"


@pytest.mark.parametrize("head", ["### ✅ D-002 ·", "### D-002 ✅ ·", "### D-002 (respondida) ·", "## D-002 ·", "### ~~D-002~~ ·"])
def test_marking_the_heading_of_a_decision_does_not_lose_the_answer(tmp_path, head):
    project(tmp_path)
    add(tmp_path)
    add(tmp_path, "¿Dónde se guardan los archivos?", "En la base")
    answer(tmp_path, "D-001", "ok")
    answer(tmp_path, "D-002", "en S3, ya lo pagamos")
    p = dc.report_path(tmp_path)
    p.write_text(report(tmp_path).replace("### D-002 ·", head), encoding="utf-8")
    assert dc.file_answers(tmp_path) == {"D-001": "ok", "D-002": "en S3, ya lo pagamos"}
    for name in (dc.FILE, dc.BACKUP):
        (tmp_path / name).unlink()
    assert add(tmp_path)["id"] == "D-003" and "en S3, ya lo pagamos" in report(tmp_path)


def test_a_report_that_cannot_be_read_is_not_rewritten(tmp_path, monkeypatch, capsys):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "5 millones")
    add(tmp_path)
    answer(tmp_path, "D-001", "SQL Server 2019")
    real = dc.read_text
    monkeypatch.setattr(dc, "read_text", lambda p: None if p.name in (dc.REPORT, "questions.md") else real(p))
    assert add(tmp_path, "¿Dónde se guardan los archivos?", "En la base")["id"] == "D-002"
    with pytest.raises(ValueError, match="no pude leer"):
        dc.review_file(tmp_path)
    assert "5 millones" in questions(tmp_path) and capsys.readouterr().err.count("no lo reescribí") == 2
    monkeypatch.undo()
    assert dc.file_answers(tmp_path) == {"D-001": "SQL Server 2019"} and len(dc.load(tmp_path)) == 2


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


@pytest.mark.parametrize("head", ["## C-pagos-001 ⛔ bloqueante ✅", "## ✅ C-pagos-001", "### C-pagos-001", "## C-pagos-001 (respondida)"])
def test_marking_the_heading_of_a_question_does_not_lose_the_answer(tmp_path, head):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "5 millones\n\n## C-pagos-001 también vale en feriados")
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.write_text(p.read_text(encoding="utf-8").replace("## C-pagos-001 ⛔ bloqueante", head), encoding="utf-8")
    assert "C-pagos-001" in resume(tmp_path) and "5 millones\n\n## C-pagos-001 también vale en feriados" in questions(tmp_path)


@pytest.mark.parametrize("text", ["no sé", "pendiente", "no sé, decidan ustedes", "¿por día o por mes?"])
def test_a_doubt_in_questions_md_does_not_close_the_gap(tmp_path, text):
    project(tmp_path, "piloto")
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, text)
    out = resume(tmp_path)
    assert "La persona respondió en questions.md" not in out and "no dicen qué hacer (C-pagos-001)" in out
    assert add(tmp_path, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001")["claim"] == "C-pagos-001"
    after = questions(tmp_path)                                                    # el supuesto no se lo borra
    assert text in after and "valen como sin responder" in after
    assert "no dicen qué hacer" not in resume(tmp_path)                             # ya se supuso: no se pide suponerlo otra vez
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--note", "5 millones", "--by", "human") == 0
    assert text not in questions(tmp_path) and "no dicen qué hacer" not in resume(tmp_path)


def test_a_yes_or_a_no_in_questions_md_is_an_answer(tmp_path):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "no")
    with pytest.raises(ValueError, match="ya respondió"):
        add(tmp_path, "¿Hay tope diario?", "sin tope", claim="C-pagos-001")


def _assumed(root, mode="etapa", said="5 millones, lo fija tesorería"):
    """Un cacho resuelto por supuesto (D-001) que la persona responde después en questions.md."""
    project(root, mode)
    gap(root)
    questions(root)
    add(root, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001", impact="bajo")
    write_question(root, said)


def test_confirming_the_assumption_never_drops_the_answer_in_questions_md(tmp_path, capsys):
    _assumed(tmp_path)
    assert cli(tmp_path, "decide", "review", "--ok", "--pending", "--impact", "bajo", "--by", "human") == 0
    out = capsys.readouterr().out
    assert "D-001 queda fuera" in out and "tesorería" in out and "claims answer C-pagos-001" in out
    for call in (lambda: dc.review(tmp_path, "D-001", "ok"), lambda: dc.confirm(tmp_path, ["D-001"])):
        with pytest.raises(ValueError, match="tesorería"):
            call()
    answer(tmp_path, "D-001", "ok")
    assert "tesorería" in dict(dc.review_file(tmp_path)["skipped"])["D-001"]
    assert dc.load(tmp_path)[0]["status"] == "pendiente" and "tesorería" in questions(tmp_path)


def test_an_equal_answer_in_both_files_does_not_get_in_the_way(tmp_path):
    _assumed(tmp_path, said="sin tope")
    assert dc.review(tmp_path, "D-001", "ok")["status"] == "confirmada"
    assert "respondió en questions.md" not in resume(tmp_path)


def test_a_late_correction_and_a_reopened_gap_are_announced(tmp_path):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "5 millones, lo fija tesorería")
    p = tmp_path / "_encore_sdd" / "questions.md"
    ans, open_in_editor = ("claims", "answer", "C-pagos-001", "--by", "human", "--confidence"), p.read_text(encoding="utf-8")
    assert cli(tmp_path, *ans, "firme", "--note", "5 millones") == 0 and "en questions.md" not in resume(tmp_path)
    assert "tesorería" not in p.read_text(encoding="utf-8")                          # lo aplicado sale del archivo en el acto
    p.write_text(open_in_editor, encoding="utf-8")
    assert "en questions.md" not in resume(tmp_path)                                # guardar lo mismo no lo vuelve a pedir
    p.write_text(open_in_editor.replace("5 millones, lo fija tesorería", "8 millones, me equivoqué"), encoding="utf-8")
    assert "La persona respondió en questions.md 1" in resume(tmp_path) and "8 millones, me equivoqué" in questions(tmp_path)
    assert cli(tmp_path, *ans, "firme") == 0                                        # sin nota, vale lo que escribió
    assert "me equivoqué" not in questions(tmp_path)
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "cacho", "--by", "encoreloop", "--note", "cambió") == 0
    questions(tmp_path)
    write_question(tmp_path, "10 millones")
    assert "La persona respondió en questions.md 1" in resume(tmp_path)
    with pytest.raises(ValueError, match="10 millones"):
        add(tmp_path, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001")


@pytest.mark.parametrize("mode", ["etapa", "piloto"])
def test_answering_an_assumed_gap_reviews_its_decision(tmp_path, capsys, mode):
    _assumed(tmp_path, mode)
    answer(tmp_path, "D-001", "ok")                                                  # lo había confirmado antes de corregirse
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--note", "5 millones", "--by", "human") == 0
    assert "D-001 cambiada por la persona: 5 millones" in capsys.readouterr().out
    d = dc.load(tmp_path)[0]
    assert (d["status"], d["review"]["value"], d["applied_cycle"]) == ("cambiada", "5 millones", 1 if mode == "etapa" else None)
    assert "«ok»" in d["review"]["note"] and dc.file_answers(tmp_path) == {}
    c = ClaimStore(tmp_path / "_encore_sdd").load_all()[0]
    assert (c.confidence, c.status) == ("confirmed", "validated")                    # la claim queda como la dejó la persona
    assert bool(dc.gate_reasons(tmp_path)) == (mode == "etapa")
    if mode == "etapa":
        dc.mark_applied(tmp_path, ["D-001"], "corregí el tope en la spec de pagos")
        assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--note", "5 millones", "--by", "human") == 0
        assert dc.load(tmp_path)[0]["applied_at"]                                    # repetir lo mismo no la reabre


def test_the_same_answer_to_a_reopened_gap_is_a_new_answer(tmp_path):
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "sí")
    ans = ("claims", "answer", "C-pagos-001", "--confidence")
    assert cli(tmp_path, *ans, "firme", "--by", "human") == 0
    assert cli(tmp_path, *ans, "cacho", "--by", "encoreloop", "--note", "cambió el código") == 0
    assert "respondió en questions.md" not in resume(tmp_path)                       # la de antes no contesta la de ahora
    write_question(tmp_path, "sí")
    assert "La persona respondió en questions.md 1" in resume(tmp_path)
    with pytest.raises(ValueError, match="«sí»"):
        add(tmp_path, "¿Sigue vigente el tope?", "No, se elimina", claim="C-pagos-001")


@pytest.mark.parametrize("mode", ["etapa", "piloto"])
def test_the_newest_answer_wins_over_what_questions_md_said(tmp_path, mode):
    _assumed(tmp_path, mode, "10 millones")
    assert cli(tmp_path, "decide", "review", "D-001", "--change", "20 millones", "--by", "human") == 0
    d = dc.load(tmp_path)[0]
    assert d["review"]["value"] == "20 millones" and "en questions.md decía «10 millones»" in d["review"]["note"]
    assert "respondió en questions.md" not in resume(tmp_path) and "10 millones" not in questions(tmp_path)


def test_a_second_correction_keeps_the_first_one_on_record(tmp_path):
    project(tmp_path)
    add(tmp_path, "¿Cuál es el tope diario?", "5 millones")
    answer(tmp_path, "D-001", "8 millones, lo dijo tesorería")
    dc.review(tmp_path, "D-001", "change", "10 millones")
    d = dc.review(tmp_path, "D-001", "change", "20 millones")
    assert d["review"]["value"] == "20 millones" and [r["value"] for r in d["earlier_reviews"]] == ["10 millones"]
    assert "8 millones, lo dijo tesorería" in d["earlier_reviews"][0]["note"]


def test_two_different_answers_are_not_chosen_by_the_agent(tmp_path, capsys):
    _assumed(tmp_path, said="10 millones")
    answer(tmp_path, "D-001", "20 millones")
    out = resume(tmp_path)
    assert "algo distinto en cada archivo (D-001 y C-pagos-001)" in out
    assert "aplícalas con" not in out and "aplica sus respuestas" not in out
    rep = dc.review_file(tmp_path)
    assert "dos cosas distintas" in dict(rep["skipped"])["D-001"] and dc.load(tmp_path)[0]["status"] == "pendiente"
    assert dc.file_answers(tmp_path) == {"D-001": "20 millones"} and "10 millones" in questions(tmp_path)
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.write_text(p.read_text(encoding="utf-8").replace("10 millones", "20 millones"), encoding="utf-8")
    assert [d["id"] for d in dc.review_file(tmp_path)["changed"]] == ["D-001"] and "respondió" not in resume(tmp_path).split("Cachos:")[0]


def test_an_answer_reaches_only_the_decision_that_assumed_the_gap(tmp_path):
    _assumed(tmp_path, said="")
    add(tmp_path, "¿Qué hacemos cuando un pago supera el tope?", "rechazarlo", claim="C-pagos-001")
    write_question(tmp_path, "10 millones")
    dc.review(tmp_path, "D-002", "change", "dejarlo en espera")
    assert "La persona respondió en questions.md 1" in resume(tmp_path)              # responder la otra no tapa esta
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--by", "human") == 0
    assert [d["review"]["value"] for d in dc.load(tmp_path)] == ["10 millones", "dejarlo en espera"]


def test_a_bare_no_does_not_answer_the_opposite_question(tmp_path):
    project(tmp_path)
    c = Claim(id="C-pagos-001", unit="pagos", kind="business_rule", statement="Nadie sabe si la tabla auditoria se usa",
              confidence="gap", source_agent="encore-detective", question="¿Se puede borrar la tabla auditoria?")
    ClaimStore(tmp_path / "_encore_sdd").append("encore-detective", c)
    questions(tmp_path)
    add(tmp_path, "¿Conservamos la tabla auditoria al migrar?", "Sí, se conserva completa", claim="C-pagos-001")
    write_question(tmp_path, "no")
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firme", "--by", "human") == 0
    assert dc.load(tmp_path)[0]["status"] == "pendiente"
    assert ClaimStore(tmp_path / "_encore_sdd").load_all()[0].status == "validated"


def test_going_back_after_the_change_was_built_is_also_a_change(tmp_path):
    project(tmp_path)
    add(tmp_path, "¿Cuál es el tope diario?", "5 millones")
    dc.review(tmp_path, "D-001", "change", "10 millones")
    assert dc.review(tmp_path, "D-001", "ok")["status"] == "confirmada"              # nadie alcanzó a construirlo
    dc.review(tmp_path, "D-001", "change", "10 millones")
    dc.mark_applied(tmp_path, ["D-001"], "spec y migración con 10 millones")
    for _ in range(2):                                                               # decirlo dos veces no lo da por hecho
        d = dc.review(tmp_path, "D-001", "ok")
        assert (d["status"], d["review"]["value"]) == ("cambiada", "5 millones") and dc.gate_reasons(tmp_path)
    dc.mark_applied(tmp_path, ["D-001"], "spec y migración de vuelta en 5 millones")
    assert dc.review(tmp_path, "D-001", "ok")["status"] == "confirmada" and not dc.gate_reasons(tmp_path)


def test_a_new_cycle_takes_what_was_answered_in_questions_md(tmp_path, monkeypatch, capsys):
    _assumed(tmp_path, "piloto")
    sm = StateMachine(tmp_path)
    sm.state["phase"] = "concluido"
    sm.save()
    assert cli(tmp_path, "loop", "new") == 0
    d = dc.load(tmp_path)[0]
    assert (d["status"], d["review"]["value"], d["applied_cycle"]) == ("cambiada", "5 millones, lo fija tesorería", 2)
    assert "Aplica en este ciclo lo que la persona cambió: D-001" in resume(tmp_path) and dc.gate_reasons(tmp_path)


def test_what_150_validated_is_not_asked_again(tmp_path):
    """La 1.5.0 no dejaba en la claim el texto del archivo: una corrección posterior no se pisa con él."""
    import os
    project(tmp_path)
    gap(tmp_path)
    questions(tmp_path)
    write_question(tmp_path, "10 millones, lo fija tesorería")
    store = ClaimStore(tmp_path / "_encore_sdd")
    cs = store.load("encore-detective")
    cs[0].reclassify("confirmed", "20 millones, se corrigió en el chat", by="human")
    cs[0].status = "validated"
    store.save("encore-detective", cs)
    p = tmp_path / "_encore_sdd" / "questions.md"
    os.utime(p, (p.stat().st_atime, p.stat().st_mtime - 60))
    assert "respondió en questions.md" not in resume(tmp_path)
    write_question(tmp_path, "")
    os.utime(p, (p.stat().st_atime, p.stat().st_mtime + 60))                         # la volvió a guardar después
    assert "La persona respondió en questions.md 1" in resume(tmp_path)


def test_a_word_that_names_an_option_is_not_an_ok():
    d = {"question": "¿El calce de los pagos debe ser exacto o con tolerancia?", "options": ["Calce exacto", "Con tolerancia"],
         "chosen": "Con tolerancia"}
    assert dc._kind("exacto", d) == "unclear" and dc._kind("ok", d) == "ok" and dc._kind("calce exacto", d) == "change"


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
    assert "salvo que la persona ya haya escrito /encoreshift" in out                # si ya la pidió, no hay dos órdenes opuestas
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
    out = _advance(tmp_path, monkeypatch, capsys)                                   # a mitad de etapa: tarjeta de fase, sin pausa
    assert "Fase cerrada · excavacion" in out and "Etapa cerrada" not in out and "Detente" not in out
    project(tmp_path, "piloto", "ronda", ["revision"])
    out = _advance(tmp_path, monkeypatch, capsys)                                   # el piloto avisa el paso de etapa y sigue
    assert "Etapa cerrada · Forja" in out and "sigue con Giro (/encoreshift) sin detenerte" in out and "Detente" not in out
    assert "todavía no empieza" not in resume(tmp_path)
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


def test_reviewing_step_by_step_without_a_person_needs_a_signature(tmp_path, monkeypatch, capsys):
    """Codex no se anuncia con una variable propia: cuenta que no haya una persona en la terminal."""
    for name in machine.ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    project(tmp_path, "paso")
    add(tmp_path)
    assert cli(tmp_path, "decide", "review", "D-001", "--ok") == 2 and "--by human" in capsys.readouterr().err
    assert cli(tmp_path, "decide", "review", "D-001", "--ok", "--by", "human") == 0
