"""1.8 · tres idiomas, paso 1.2, área «respuestas»: lo que EncoreLab escribe en un idioma lo entiende en todos.

Cada prueba mira un punto donde el programa vuelve a leer algo que escribió él, un agente o la persona: los rótulos
de ``decisiones-piloto.md`` y ``questions.md``, lo que la persona responde (sí, no, «no sé», un cambio), los campos
de una tarea, ``--confidence``, la severidad del fiscal, los nombres de columna y las frases que quedan guardadas.
Tres formas: (a) se escribe en un idioma, se cambia y se lee; (b) lo que guardó la 1.7.0 se sigue leyendo; (c) en
español sale lo mismo que antes.
"""
from __future__ import annotations

import json
import re

import pytest

from encorelab import db, decisions as dc, hypothesis as hy, idioma, odd, review, security
from encorelab.claims import model as claims_model
from encorelab.claims.model import Claim, Evidence
from encorelab.claims.store import ClaimStore
from encorelab.cli import main
from encorelab.render import markdown as md
from encorelab.render.markdown import render_questions, unapplied_answers, written_answers
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import idioma_de_prueba

WHY = "es lo que mejor sirve al objetivo del brief"

# Un idioma inventado que se parece a uno de verdad: otros rótulos, otro separador y ninguna marca alrededor. Lo que no
# está en esta tabla queda como en español.
OTRO = {
    "### {id} · {dato} · {dato2} · impacto {impact} · {label}": "### {id} — {dato} — {dato2} — impact {impact} — {label}",
    "- **Lo que habría preguntado:** {flat}": "- **What it would have asked:** {flat}",
    "- **Tu respuesta:** {written}": "- **Your answer:** {written}",
    "- **Tu respuesta:** {loose}": "- **Your answer:** {loose}",
    "## Detalle": "## Details",
    "## Respuestas sin aplicar": "## Answers not applied",
    "## Ciclos anteriores": "## Earlier cycles",
    "- **Revisión ({at}):** ": "- **Review ({at}):** ",
    "- **Respuesta:**": "- **Answer:**",
    "# Respuestas sin aplicar": "# Answers not applied",
    "⛔ bloqueante": "⛔ blocking",
    "- **Unidad:** `{unit}` · **Tipo:** {kind} · **Estado:** {status}": "- **Unit:** `{unit}` · **Type:** {kind} · **Status:** {status}",
    "(contexto que encierra el extracto)": "(what encloses the excerpt)",
    "Piloto automático": "Autopilot",
    "Etapa autónoma": "Autonomous stage",
}


@pytest.fixture
def otro_idioma(tmp_path_factory):
    """El idioma «zz» con los rótulos de ``OTRO``, disponible mientras dura la prueba. No lo activa."""
    antes = idioma.RAIZ
    idioma.RAIZ = idioma_de_prueba(tmp_path_factory.mktemp("locales"), cambiar=lambda t: OTRO.get(t, t))
    idioma.recargar()
    yield "zz"
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


def leer_tambien(modulo: str, tabla: dict, codigo: str = "zz") -> None:
    """Le da al idioma de prueba su archivo ``lectura/<módulo>.json``: lo que ese idioma agrega a lo que se entiende."""
    carpeta = idioma.RAIZ / codigo / "lectura"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{modulo}.json").write_text(json.dumps(tabla, ensure_ascii=False), encoding="utf-8")
    idioma.recargar()


def cli(root, *args):
    return main(["--root", str(root), *args])


def project(root, mode="etapa", phase="excavacion"):
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=[], route="rebuild")
    sm.save()
    return sm


def add(root, question="¿Qué motor de base conviene?", chosen="PostgreSQL", **kw):
    return dc.add(root, question, chosen, kw.pop("why", WHY), **kw)


def report(root):
    return dc.report_path(root).read_text(encoding="utf-8")


def gap(root, cid="C-pagos-001"):
    c = Claim(id=cid, unit="pagos", kind="business_rule", statement="El tope diario de pagos no está en el código",
              confidence="gap", source_agent="encore-detective", question="¿Cuál es el tope diario?", blocking=True)
    ClaimStore(root / "_encore_sdd").append("encore-detective", c)
    return c


def questions(root):
    out = root / "_encore_sdd"
    return render_questions(out, ClaimStore(out).load_all()).read_text(encoding="utf-8")


# ------------------------------------------------------------------ idioma.armado
def test_lo_armado_con_lo_leido_se_arma_una_vez_y_se_pone_al_dia_solo(idioma_falso, tmp_path):
    """Las tablas de lectura juntan todos los idiomas: se arman una vez y se rearman cuando cambia lo que hay en disco
    o el idioma activo, sin que nadie las registre."""
    veces = []

    @idioma.armado
    def tabla():
        veces.append(idioma.activo())
        return idioma.lectura_todos("decisions.si")

    assert tabla() is tabla() and veces == ["es"]
    idioma.usar("zz")
    assert tabla() is tabla() and veces == ["es", "zz"]
    leer_tambien("decisions", {"si": ["yep"]})                    # cambió lo que hay en disco
    assert "yep" in tabla() and "sí" in tabla() and len(veces) == 3
    idioma.RAIZ = idioma_de_prueba(tmp_path / "otros")           # otra carpeta de idiomas, sin avisar
    assert "yep" not in tabla() and "sí" in tabla() and len(veces) == 4
    assert tabla() is tabla() and len(veces) == 4


# ------------------------------------------------------------------ 8.1 · decisiones-piloto.md: los rótulos (R1)
INFORME_1_7 = """# Decisiones y dudas por revisar

> Lo que EncoreLab decidió sin preguntarte, para que lo revises cuando quieras. No frena el trabajo.

**Por revisar: 2** · confirmadas: 0 · cambiadas: 0

| | ID | Fase | Agente | Lo que habría preguntado | Lo que decidió | Impacto | Estado |
|---|---|---|---|---|---|---|---|
| ○ | D-001 | excavacion | encore-dba | ¿Qué motor de base conviene? | PostgreSQL | medio | por revisar |
| ○ | D-002 | excavacion | encore-archaeologist | ¿Usamos cola de mensajes? | Sí, RabbitMQ | bajo | por revisar |

## Detalle

### D-001 · excavacion · encore-dba · impacto medio · por revisar

- **Lo que habría preguntado:** ¿Qué motor de base conviene?
- **Otras opciones que consideró:** MySQL
- **Decisión:** PostgreSQL
- **Por qué:** es lo que mejor sirve al objetivo del brief
- **Tu respuesta:** usa SQL Server, ya pagamos la licencia
## y además
- queda en el mismo servidor

### ✅ D-002 · excavacion · encore-archaeologist · impacto bajo · por revisar

- **Lo que habría preguntado:** ¿Usamos cola de mensajes?
- **Decisión:** Sí, RabbitMQ
- **Por qué:** es lo que mejor sirve al objetivo del brief
- **Tu respuesta:** no sé todavía

## Respuestas sin aplicar

Son de decisiones que ya no están en este ciclo.

### D-009

- **Tu respuesta:** 30 días
"""
RESPUESTAS_1_7 = {"D-001": "usa SQL Server, ya pagamos la licencia ## y además - queda en el mismo servidor",
                  "D-002": "no sé todavía", "D-009": "30 días"}


def _dos_decisiones(root):
    project(root)
    add(root, options=["MySQL", "PostgreSQL"], agent="encore-dba")
    add(root, "¿Usamos cola de mensajes?", "Sí, RabbitMQ", impact="bajo")


def test_el_informe_escrito_en_otro_idioma_se_lee_en_espanol(tmp_path, otro_idioma):
    """(a) La persona instaló en otro idioma, respondió en el archivo y después pasó a español: su respuesta sigue ahí."""
    leer_tambien("decisions", EN_OTRO)                                        # lo que ese idioma agrega a lo que se entiende
    idioma.usar(otro_idioma)
    _dos_decisiones(tmp_path)
    text = report(tmp_path)
    assert text.count("- **Your answer:** ") == 2 and "- **Tu respuesta:**" not in text and " — impact medio — " in text
    said = "use SQL Server, we already pay for it\n## and also\n- it stays on the same server"
    text = text.replace("- **Your answer:** ", "- **Your answer:** " + said, 1).replace("### D-002 —", "### ✅ D-002 —")
    dc.report_path(tmp_path).write_text(text.replace("- **Your answer:** \n", "- **Your answer:** not sure yet\n"),
                                        encoding="utf-8")
    idioma.usar("es")
    assert dc._parse_answers(report(tmp_path)) == {"D-001": said, "D-002": "not sure yet"}
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")                    # se reescribe, ahora en español
    text = report(tmp_path)
    assert "- **Tu respuesta:** " + said in text and "- **Tu respuesta:** not sure yet" in text
    assert "Your answer" not in text and "## Details" not in text and text.count("- **Tu respuesta:**") == 3
    out = dc.review_file(tmp_path)
    assert [d["id"] for d in out["changed"]] == ["D-001"] and out["confirmed"] == []      # «not sure yet» no responde nada
    assert dc.load(tmp_path)[0]["review"]["value"].startswith("use SQL Server, we already pay for it")


def test_el_informe_escrito_en_espanol_se_lee_en_otro_idioma(tmp_path, otro_idioma):
    """(a) Al revés: lo escrito en español se conserva cuando el archivo se vuelve a escribir en el otro idioma, y lo
    que quedó escrito así se lee otra vez, en cualquiera de los dos."""
    _dos_decisiones(tmp_path)
    text = report(tmp_path).replace("- **Tu respuesta:** ", "- **Tu respuesta:** no sé, lo veo con finanzas", 1)
    dc.report_path(tmp_path).write_text(text, encoding="utf-8")
    idioma.usar(otro_idioma)
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")
    text = report(tmp_path)
    assert "- **Your answer:** no sé, lo veo con finanzas" in text and "- **Tu respuesta:**" not in text
    add(tmp_path, "¿Se migra el historial?", "No, se archiva")                # otra vuelta, ya escrito en el otro idioma
    assert dc.file_answers(tmp_path) == {"D-001": "no sé, lo veo con finanzas"}
    idioma.usar("es")
    assert dc.file_answers(tmp_path) == {"D-001": "no sé, lo veo con finanzas"}


def test_el_informe_que_escribio_la_1_7_se_lee_con_cualquier_idioma_activo(tmp_path, otro_idioma):
    """(b) Un informe tal como lo dejó la 1.7.0, con respuestas de varias líneas, un encabezado marcado y una respuesta
    suelta: se lee igual en español y en otro idioma, y nada se pierde al reescribirlo."""
    _dos_decisiones(tmp_path)
    dc.report_path(tmp_path).write_text(INFORME_1_7, encoding="utf-8")
    assert dc.file_answers(tmp_path) == RESPUESTAS_1_7
    idioma.usar(otro_idioma)
    assert dc.file_answers(tmp_path) == RESPUESTAS_1_7
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")
    text = report(tmp_path)
    assert "- **Your answer:** usa SQL Server, ya pagamos la licencia\n## y además\n- queda en el mismo servidor" in text
    assert "## Answers not applied" in text and "### D-009\n\n- **Your answer:** 30 días" in text
    assert dc.file_answers(tmp_path) == RESPUESTAS_1_7


def test_un_informe_con_las_marcas_del_idioma_inventado_tambien_se_lee(tmp_path, idioma_falso):
    """(a) Con el idioma de marcas «⟦…⟧», donde el rótulo sigue después de la respuesta: tampoco se pierde."""
    idioma.usar(idioma_falso)
    _dos_decisiones(tmp_path)
    text = report(tmp_path)
    assert "⟦- **Tu respuesta:** ⟧" in text
    dc.report_path(tmp_path).write_text(text.replace("⟦- **Tu respuesta:** ⟧", "⟦- **Tu respuesta:** 200 mil filas⟧", 1),
                                        encoding="utf-8")
    assert dc.file_answers(tmp_path) == {"D-001": "200 mil filas"}
    idioma.usar("es")
    assert dc.file_answers(tmp_path) == {"D-001": "200 mil filas"}
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")
    assert "- **Tu respuesta:** 200 mil filas\n" in report(tmp_path) and "⟦" not in report(tmp_path)


AJENO = """# Décisions à revoir

## Détail

### D-001 · fouille · encore-dba · impact moyen · à revoir

- **Ce qu'il aurait demandé :** Quel moteur convient ?
- **Votre réponse :** utilisez MySQL, la licence est déjà payée
"""


def test_un_informe_en_un_idioma_que_no_esta_no_se_reescribe(tmp_path, capsys):
    """Si el archivo trae decisiones y ningún rótulo que se reconozca, lo escribió un idioma que este programa no
    tiene: reescribirlo borraría lo que la persona respondió ahí. Se deja como está y se avisa."""
    _dos_decisiones(tmp_path)
    p = dc.report_path(tmp_path)
    p.write_text(AJENO, encoding="utf-8")
    capsys.readouterr()
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")                    # el registro sí se guarda
    err = capsys.readouterr().err
    assert p.read_text(encoding="utf-8") == AJENO and len(dc.load(tmp_path)) == 3
    assert "no reconozco los títulos" in err and str(p) in err and "—" not in err and "–" not in err
    assert dc.refresh_report(tmp_path) is False and p.read_text(encoding="utf-8") == AJENO
    assert dc.review_file(tmp_path) == {"confirmed": [], "changed": [], "skipped": []}
    assert p.read_text(encoding="utf-8") == AJENO
    p.unlink()                                                                # lo que el aviso propone
    assert dc.refresh_report(tmp_path) is True and report(tmp_path).count("- **Tu respuesta:**") == 3


def test_el_aviso_del_informe_ajeno_no_salta_con_un_informe_propio(tmp_path, capsys, otro_idioma):
    """El aviso es solo para lo que no se reconoce: un informe en español o en otro idioma que sí existe se reescribe,
    igual que uno de una versión anterior que todavía no traía dónde responder."""
    _dos_decisiones(tmp_path)
    p = dc.report_path(tmp_path)
    old = "\n".join(x for x in report(tmp_path).splitlines() if not x.startswith("- **Tu respuesta:**"))
    p.write_text(old, encoding="utf-8")
    assert not dc._foreign(old) and dc.refresh_report(tmp_path) is True
    idioma.usar(otro_idioma)
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")
    assert not dc._foreign(report(tmp_path)) and "- **Your answer:**" in report(tmp_path)
    idioma.usar("es")
    add(tmp_path, "¿Se migra el historial?", "No, se archiva")
    assert "no reconozco" not in capsys.readouterr().err and report(tmp_path).count("- **Tu respuesta:**") == 4


# ------------------------------------------------------------------ 8.1 · qué quiso decir la persona (R1)
EN_OTRO = {
    "ok": ["agreed", "fine", "approved"], "dato": ["approved"], "si": ["yes", "yep", "sim"], "no": ["nope", "não"],
    "rechazo": ["wrong"], "relleno": ["thanks", "it", "is"], "vago": ["sure"],
    "sin_respuesta": ["i don't know", "no idea", "later"], "despues": ["later", "tomorrow"], "cortesia": ["please"],
    "no_es_visto_bueno_antes_de": ["that"],
    "pregunta": {"antes": ["in", "for"], "segura": ["what", "which", "how"], "dudosa": ["when"]},
    "expresiones": {
        "duda_antes": ["well", "hmm+"],
        "duda": ["i (?:do not|don't) know\\b", "not sure\\b", "i'll (?:check|ask) {despues}", "pending{fin}"],
        "trae_dato": ["but", "use"],
        "visto_bueno": ["looks good", "sounds good"],
        "si_con_enfasis": ["yes,? of course"]}}
MOTOR = {"question": "What engine should we use?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]}
COLA = {"question": "Is there a message queue?", "chosen": "Yes, RabbitMQ"}
PRESUPUESTO = {"question": "Is the budget approved or pending?", "chosen": "pending"}


@pytest.mark.parametrize("activo", ["es", "zz"])
def test_lo_que_la_persona_responde_se_entiende_en_el_idioma_en_que_lo_escribio(idioma_falso, activo):
    """(a) Sí, no, «no sé» y un cambio, dichos en otro idioma: valen lo mismo, sea cual sea el idioma activo."""
    leer_tambien("decisions", EN_OTRO)
    idioma.usar(activo)
    for said in ("agreed", "Fine.", "Looks good, thanks", "please, agreed", "sounds good", "yes", "✅"):
        assert dc._kind(said, MOTOR) == "ok", said                           # la pregunta pide un dato: el «yes» confirma
    for said in ("nope", "wrong", "sure", "I don’t know", "later", "which one do you recommend?"):
        assert dc._kind(said, MOTOR) == "unclear", said
    for said in ("use MySQL", "MySQL", "agreed, but 4 hours", "I don't know, but use 30 days"):
        assert dc._kind(said, MOTOR) == "change", said
    assert dc._kind("yep", COLA) == "ok" and dc._kind("yes, of course", COLA) == "ok"
    assert dc._kind("nope", COLA) == "change" and dc._kind("não", COLA) == "change"
    assert dc._kind("approved", PRESUPUESTO) == "unclear"                    # ahí «approved» es el dato, no un visto bueno
    assert dc._kind("approved", MOTOR) == "ok"
    # el español se sigue entendiendo a la vez
    assert dc._kind("dale", MOTOR) == "ok" and dc._kind("no sé", MOTOR) == "unclear" and dc._kind("sí", COLA) == "ok"


@pytest.mark.parametrize("activo", ["es", "zz"])
def test_la_duda_en_otro_idioma_no_responde_nada(idioma_falso, activo):
    leer_tambien("decisions", EN_OTRO)
    idioma.usar(activo)
    for said in ("I don't know", "I don’t know", "Well, I don’t know yet", "hmmm, not sure", "no idea", "I'll check tomorrow",
                 "pending", "pending.", "PENDING (finance)", "no sé", "lo veo después"):
        assert dc.is_doubt(said), said
    for said in ("I don't know, but use 30 days", "not sure, use MySQL", "pending review by the DBA", "I'll check the logs",
                 "PostgreSQL", "agreed"):
        assert not dc.is_doubt(said), said


@pytest.mark.parametrize("activo", ["es", "zz"])
def test_la_pregunta_abierta_se_reconoce_en_otro_idioma(idioma_falso, activo):
    """La pregunta que quedó guardada en otro idioma (la escribe un agente, o ``hypothesis close``) se sigue leyendo
    bien: una que pide un dato no se responde con sí o no."""
    leer_tambien("decisions", EN_OTRO)
    idioma.usar(activo)
    for q in ("What engine should we use?", "In which timezone do the closings run?", "how many days of backup?",
              "When does it expire?", "¿Qué motor conviene?", "¿En qué zona horaria corren los cierres?"):
        assert dc._asks_for_data(q), q
    for q in ("Is there a database?", "When it expires, is it renewed?", "Do we use a queue?", "¿Hay base de datos?",
              "Cuando se cancela un pedido, ¿se reembolsa?"):
        assert not dc._asks_for_data(q), q
    assert dc._kind("yes", {"question": "Is there a database?", "chosen": "PostgreSQL"}) == "unclear"
    assert dc._kind("no", {"question": "What engine should we use?", "chosen": "PostgreSQL"}) == "unclear"


@pytest.mark.parametrize("activo", ["es", "zz"])
def test_con_que_empieza_lo_decidido_tambien_en_otro_idioma(idioma_falso, activo):
    """``_polarity`` devuelve una marca interna («sí» o «no»), no una palabra del idioma activo."""
    leer_tambien("decisions", EN_OTRO)
    idioma.usar(activo)
    assert [dc._polarity(t) for t in ("Yes, RabbitMQ", "Yep (with backup)", "Sim, RabbitMQ", "Sí, RabbitMQ")] == ["sí"] * 4
    assert [dc._polarity(t) for t in ("Nope", "Não, são arquivos", "No, se archiva", "No - son archivos")] == ["no"] * 4
    assert [dc._polarity(t) for t in ("Yesterday's dump", "Not migrating it", "No migrarlo", "PostgreSQL", "s, claro")] == [None] * 5
    assert (dc._YES, dc._NO, dc._OK) == ("sí", "no", "ok")


def test_las_comillas_y_el_apostrofo_del_telefono_son_los_mismos(idioma_falso):
    """Las comillas tipográficas alrededor de la respuesta y el apóstrofo curvo no cambian lo que se dijo."""
    es = {"question": "¿Qué motor de base conviene?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]}
    assert dc._kind("“PostgreSQL”", es) == "ok" and dc._kind("“MySQL”", es) == "change" and dc._kind("„ok“", es) == "ok"
    assert dc._plain("‘No sé’") == "no sé" and dc._plain("“Sí”.") == "sí"
    leer_tambien("decisions", {"expresiones": {"duda": ["i don't know\\b", "je ne sais pas\\b", "l'ignoro\\b"]}})
    for said in ("I don’t know yet", "I donʼt know yet", "I don't know yet", "l’ignoro per ora"):
        assert dc.is_doubt(said), said


# (respuesta, qué es para cada decisión de ``DECISIONES_ES`` [o = confirma, c = cambio, u = no se sabe] + «?» si es duda)
DECISIONES_ES = [
    {"question": "¿Qué motor de base conviene?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]},
    {"question": "¿Usamos cola de mensajes?", "chosen": "Sí, RabbitMQ"},
    {"question": "¿Se migra el historial?", "chosen": "No, se archiva"},
    {"question": "Cuando se cancela un pedido, ¿se reembolsa?", "chosen": "reembolso total"},
    {"question": "¿El redondeo es exacto o con tolerancia?", "chosen": "con tolerancia", "options": ["exacto", "con tolerancia"]},
]
FOTO_ES_1_7 = [
    ("ok", "ooooo"), ("OK.", "ooooo"), ("dale", "ooooo"), ("sí", "oocuu"), ("si", "oocuu"), ("Sí.", "oocuu"),
    ("no", "ucouu"), ("no sé", "uuuuu?"), ("no se", "uuuuu?"), ("no se migra", "ccccc"), ("ni idea", "uuuuu?"),
    ("pendiente", "uuuuu?"), ("lo veo después", "uuuuu?"), ("claro", "uuuuu"), ("ya", "uuuuu"),
    ("ok, gracias", "ooooo"), ("ok, pero 4 horas", "ccccc"), ("me parece bien", "ooooo"), ("todo bien", "ooooo"),
    ("perfecto, sigamos", "ooooo"), ("👍", "ooooo"), ("✅", "ooooo"), ("claro que sí", "oocuu"),
    ("sí, claro", "oocuu"), ("no, usa MySQL", "ccccc"), ("MySQL", "ccccc"), ("exacto", "ooooc"), ("mal", "uuuuu"),
    ("incorrecto", "uuuuu"), ("no estoy seguro, pero usa 30 días", "ccccc"), ("no estoy segura", "uuuuu?"),
    ("¿cuál recomiendan?", "uuuuu?"), ("tal cual", "ooooo"), ("sin problema", "ooooo"), ("por favor ok", "ooooo"),
    ("de acuerdo", "ooooo"), ("está bien así", "ooooo"), ("gracias", "uuuuu?"), ("x", "uuuuu"), ("7", "ccccc"),
    ("todavía no sé", "uuuuu?"), ("mmm no sé", "uuuuu?"), ("hay que preguntar a tesorería", "uuuuu?"),
    ("decidan ustedes", "uuuuu?"), ("me da igual", "uuuuu?"), ("no hay problema", "ooooo"),
    ("me parece que no", "ccccc"), ("aprobado", "ooooo"), ("confirmo todo", "ooooo"), ("sí y no", "ccccc"),
    ("ok no", "uuuuu"), ("no, gracias", "ucouu"), ("sí po", "oocuu"), ("conforme", "ooooo"),
    ("lo confirmo mañana", "uuuuu?"), ("por definir con finanzas", "uuuuu?"), ("no lo entiendo", "uuuuu?"),
    ("usa SQL Server porque ya pagamos la licencia", "ccccc"), ("luego", "uuuuu?"), ("n/a", "uuuuu?"),
    ("s", "oocuu"), ("n", "ucouu"),
]
PREGUNTAS_ES_1_7 = {
    "¿Qué motor conviene?": True, "¿Hay base de datos?": False, "Cuando se cancela un pedido, ¿se reembolsa?": False,
    "El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?": False, "¿Como máximo 30 días?": True,
    "¿Cuando vence, se renueva?": False, "¿En qué zona horaria corren los cierres?": True, "¿Con cuántos decimales?": True,
    "¿Que tan grande es la tabla?": True, "¿Cuántos días de respaldo?": True,
    "Hay dos opciones. ¿Cuál conviene? ¿Cómo se despliega?": True, "¿Se usa caché?": False}
# las listas de la 1.7.0, tal como estaban en el código
OK_1_7 = {"ok", "okay", "okey", "oki", "confirmo", "confirmado", "confirmada", "correcto", "correcta", "acuerdo", "conforme",
          "bien", "vale", "dale", "perfecto", "perfecta", "apruebo", "aprobado", "aprobada", "adelante", "exacto", "sigamos"}
SIN_RESPUESTA_1_7 = {
    "no sé", "no se", "no lo sé", "no lo se", "no sé aún", "no sé todavía", "ni idea", "no tengo idea", "no estoy seguro",
    "no estoy segura", "pendiente", "por definir", "por confirmar", "por ver", "a revisar", "lo reviso", "lo reviso después",
    "después", "despues", "después lo veo", "lo veo después", "luego", "luego lo veo", "más tarde", "mas tarde", "n a", "tbd",
    "lo consulto", "lo pregunto", "tengo que preguntar", "tengo que consultar", "debo preguntar", "debo consultar",
    "hay que preguntar", "hay que consultar", "gracias"}


def test_el_espanol_se_entiende_igual_que_en_la_1_7(idioma_falso):
    """(c) El vocabulario salió del código a ``lectura/decisions.json``: con solo el español, cada respuesta se entiende
    exactamente como la entendía la 1.7.0 (la foto se tomó corriendo el código de antes)."""
    letra = {"ok": "o", "change": "c", "unclear": "u"}
    for activo in ("es", "zz"):                                              # el idioma inventado no agrega vocabulario
        idioma.usar(activo)
        hoy = [(said, "".join(letra[dc._kind(said, d)] for d in DECISIONES_ES) + ("?" if dc.is_doubt(said) else ""))
               for said, _ in FOTO_ES_1_7]
        assert hoy == FOTO_ES_1_7
        assert {q: dc._asks_for_data(q) for q in PREGUNTAS_ES_1_7} == PREGUNTAS_ES_1_7
        r = dc._lee()
        assert r.ok == OK_1_7 and r.unsure == SIN_RESPUESTA_1_7 and r.yes == {"si", "sí", "s", "yes"} and r.no == {"no", "n"}
        assert r.data == {"exacto", "conforme", "confirmado", "confirmada", "aprobado", "aprobada"}
        assert r.reject == {"mal", "incorrecto", "incorrecta", "rechazo", "rechazada", "rechazado"}
        assert r.vague == {"claro", "ya", "obvio", "por supuesto", "déjalo", "dejalo", "déjalo así", "dejalo asi", "sigue"}


def test_el_vocabulario_de_las_respuestas_ya_no_esta_en_el_codigo():
    """R1: las palabras del español viven en ``locales/es/lectura/decisions.json``; el código solo arma con ellas."""
    code = (idioma._PAQUETE.parent / "decisions.py").read_text(encoding="utf-8")
    code = code[code.index('_K = constantes(globals(), "decisions")'):]       # sin el texto de ayuda del módulo
    code = "\n".join(line.split("#", 1)[0] for line in code.splitlines() if not line.lstrip().startswith(('"""', "Con ", "«")))
    for word in ('"dale"', '"confirmo"', "ni idea", '"pendiente", "por definir"', "no estoy segur", '"rechazo"', "por supuesto",
                 "cuánto", '"gracias"', "tal cual", "me parece"):
        assert word not in code, word
    tabla = json.loads((idioma._PAQUETE / "es" / "lectura" / "decisions.json").read_text(encoding="utf-8"))
    assert {"ok", "dato", "si", "no", "rechazo", "relleno", "vago", "sin_respuesta", "despues", "cortesia", "pregunta",
            "expresiones"} <= set(tabla)
    for key, items in tabla["expresiones"].items():                           # las del español compilan todas
        for item in items:
            re.compile(item.replace("{fin}", "$").replace("{despues}", "x")), key


def test_una_tabla_de_lectura_mal_escrita_no_bota_el_programa(idioma_falso):
    """Una expresión que no compila se deja fuera y lo demás sigue valiendo."""
    leer_tambien("decisions", {"expresiones": {"duda": ["(sin cerrar", "no sei\\b"], "visto_bueno": ["[", "tudo certo"],
                                               "duda_antes": ["*"]},
                               "ok": ["", "certo"], "si": "sim"})             # y una palabra suelta vale como lista
    assert dc.is_doubt("no sei") and dc.is_doubt("no sé") and not dc.is_doubt("PostgreSQL")
    assert dc._kind("tudo certo", MOTOR) == "ok" and dc._kind("certo", MOTOR) == "ok" and dc._polarity("Sim, RabbitMQ") == "sí"


def test_sin_tablas_de_lectura_nada_calza_con_todo(tmp_path):
    """Una lista vacía no calza con nada (nunca con todo): sin vocabulario, un texto cualquiera sigue siendo un cambio."""
    antes = idioma.RAIZ
    try:
        idioma.RAIZ = idioma_de_prueba(tmp_path / "locales")
        (idioma.RAIZ / "es" / "lectura" / "decisions.json").write_text("{}", encoding="utf-8")
        idioma.recargar()
        d = {"question": "¿Qué motor de base conviene?", "chosen": "PostgreSQL"}
        assert dc._kind("SQL Server 2022", d) == "change" and dc._kind("PostgreSQL", d) == "ok" and dc._kind("ok", d) == "ok"
        assert not dc.is_doubt("SQL Server 2022") and dc.is_doubt("") and dc.is_doubt("¿cuál?")
        assert not dc._asks_for_data("¿Qué motor de base conviene?") and dc._kind("dale", d) == "change"
        assert dc._polarity("Dale, sí") is None and dc._polarity("No, se archiva") == "no"       # las marcas internas quedan
    finally:
        idioma.RAIZ = antes
        idioma.recargar()


# ------------------------------------------------------------------ 8.1 · questions.md: los rótulos (R1)
PREGUNTAS_1_7 = """# Preguntas para validación humana

> Una por cacho 🔴. Responda en el campo **Respuesta**; luego `encorelab claims answer <id> --confidence firme|ojimetro --note "..."`.

## C-pagos-001 ⛔ bloqueante

- **Unidad:** `pagos` · **Tipo:** business_rule · **Estado:** open
- **Afirmación:** El tope diario de pagos no está en el código
- **Pregunta:** ¿Cuál es el tope diario?
- **Evidencia parcial:** —
- **Respuesta:** 5 millones, lo fija tesorería
## según tesorería
- por día

# Respuestas sin aplicar

Las escribió la persona y no se han aplicado.

## C-ventas-007

- **Respuesta:** se factura al despacho
"""
ESCRITO_1_7 = {"C-pagos-001": "5 millones, lo fija tesorería\n## según tesorería\n- por día",
               "C-ventas-007": "se factura al despacho"}


def test_questions_escrito_en_otro_idioma_se_lee_en_espanol(tmp_path, otro_idioma):
    """(a) La respuesta que la persona escribió bajo los rótulos de otro idioma se lee y se conserva en español."""
    idioma.usar(otro_idioma)
    project(tmp_path)
    gap(tmp_path)
    text = questions(tmp_path)
    assert "## C-pagos-001 ⛔ blocking" in text and "- **Unit:** `pagos`" in text and text.count("- **Answer:**") == 1
    said = "5 million, set by treasury\n## according to treasury\n- per day"
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.write_text(text.replace("- **Answer:** ", "- **Answer:** " + said).replace("⛔ blocking", "⛔ blocking ✅"), encoding="utf-8")
    assert written_answers(p) == {"C-pagos-001": said}
    idioma.usar("es")
    assert written_answers(p) == {"C-pagos-001": said}
    out = tmp_path / "_encore_sdd"
    assert unapplied_answers(out, ClaimStore(out).load_all()) == {"C-pagos-001": said}
    text = questions(tmp_path)                                                # se reescribe, ahora en español
    assert "- **Respuesta:** " + said in text and "Answer" not in text and "## C-pagos-001 ⛔ bloqueante" in text
    with pytest.raises(ValueError, match="treasury"):                         # un supuesto no pisa lo que respondió
        add(tmp_path, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001")


def test_questions_que_escribio_la_1_7_se_lee_con_cualquier_idioma_activo(tmp_path, otro_idioma):
    """(b) y (a): el archivo de la 1.7.0 se lee en otro idioma, se reescribe en ese idioma sin perder nada (tampoco la
    sección de respuestas sueltas) y lo que quedó escrito así se vuelve a leer."""
    project(tmp_path)
    gap(tmp_path)
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(PREGUNTAS_1_7, encoding="utf-8")
    assert written_answers(p) == ESCRITO_1_7
    idioma.usar(otro_idioma)
    assert written_answers(p) == ESCRITO_1_7
    text = questions(tmp_path)
    assert "- **Answer:** 5 millones, lo fija tesorería\n## según tesorería\n- por día" in text
    assert "# Answers not applied" in text and "## C-ventas-007\n\n- **Answer:** se factura al despacho" in text
    assert "Respuesta:" not in text and written_answers(p) == ESCRITO_1_7
    idioma.usar("es")
    assert written_answers(p) == ESCRITO_1_7


def test_questions_con_las_marcas_del_idioma_inventado_tambien_se_lee(tmp_path, idioma_falso):
    idioma.usar(idioma_falso)
    project(tmp_path)
    gap(tmp_path)
    text = questions(tmp_path)
    assert "## C-pagos-001 ⟦⛔ bloqueante⟧" in text and "⟦- **Respuesta:**⟧ \n" in text
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.write_text(text.replace("⟦- **Respuesta:**⟧ ", "⟦- **Respuesta:**⟧ 5 millones"), encoding="utf-8")
    idioma.usar("es")
    assert written_answers(p) == {"C-pagos-001": "5 millones"}
    assert "- **Respuesta:** 5 millones\n" in questions(tmp_path)


PREGUNTAS_AJENAS = """# Questions à valider

## C-pagos-001 ⛔ bloquant

- **Unité :** `pagos` · **Type :** business_rule
- **Réponse :** 5 millions, fixé par la trésorerie
"""


def test_questions_en_un_idioma_que_no_esta_no_se_reescribe(tmp_path, capsys):
    project(tmp_path)
    gap(tmp_path)
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(PREGUNTAS_AJENAS, encoding="utf-8")
    assert questions(tmp_path) == PREGUNTAS_AJENAS
    err = capsys.readouterr().err
    assert "no reconozco los títulos" in err and str(p) in err and "—" not in err and "–" not in err
    p.unlink()                                                                # lo que el aviso propone
    assert "- **Respuesta:**" in questions(tmp_path) and capsys.readouterr().err == ""


# ------------------------------------------------------------------ 8.3 · las dos frases que quedan guardadas (R2)
def _supuesto_respondido(root):
    """Un cacho resuelto por supuesto (D-001), con otra respuesta de la persona en questions.md, que después cambia
    la decisión por comando: en la claim queda la huella de las dos cosas."""
    project(root)
    gap(root)
    text = questions(root)
    add(root, "¿Cuál es el tope diario?", "sin tope", claim="C-pagos-001", impact="bajo")
    label = md._ANSWER
    (root / "_encore_sdd" / "questions.md").write_text(text.replace(label + " ", label + " 5 millones, lo fija tesorería"),
                                                       encoding="utf-8")
    dc.review(root, "D-001", "change", "8 millones")
    out = root / "_encore_sdd"
    return out, ClaimStore(out).load_all()[0]


def test_las_frases_guardadas_no_cambian_con_el_idioma(tmp_path, idioma_falso):
    """R2: «respuesta de la persona a D-…» y «en questions.md decía: » se guardan en la claim y después se buscan ahí.
    Son claves del archivo, no texto que se muestra: con otro idioma activo se escriben igual y se reconocen igual."""
    idioma.usar(idioma_falso)
    out, c = _supuesto_respondido(tmp_path)
    reasons = [str(h.get("reason")) for h in c.history if h.get("by") == "human"]
    notes = [str(e.note) for e in c.evidence if e.path == "questions.md"]
    assert any(r.startswith("respuesta de la persona a D-001: 8 millones") for r in reasons)
    assert notes == ["en questions.md decía: 5 millones, lo fija tesorería"] and dc.SEEN == "en questions.md decía: "
    assert unapplied_answers(out, [c]) == {}                                 # lo escrito ahí ya se tuvo en cuenta
    idioma.usar("es")
    assert unapplied_answers(out, ClaimStore(out).load_all()) == {}


def test_lo_que_guardo_la_1_7_en_la_claim_se_reconoce_en_otro_idioma(tmp_path, idioma_falso):
    """(b) Una claim tal como la dejó la 1.7.0, leída con otro idioma activo."""
    c = Claim(id="C-pagos-001", unit="pagos", kind="business_rule", statement="El tope diario es de 8 millones",
              confidence="inferred", source_agent="encore-detective", question="¿Cuál es el tope diario?", status="validated",
              evidence=[Evidence(path="questions.md", kind="external", note="en questions.md decía: 5 millones, lo fija tesorería")],
              history=[{"at": "2026-01-10T10:00:00+00:00", "from": "gap", "to": "inferred", "by": "human",
                        "reason": "respuesta de la persona a D-001: 8 millones"}])
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        assert md._is_applied(c, "8 millones") and md._is_applied(c, "5 millones, lo fija tesorería")
        assert not md._is_applied(c, "10 millones")


def test_ningun_texto_de_mensajes_forma_parte_de_esas_frases():
    """Ninguna de las dos se arma con un texto de ``mensajes/``: están escritas en el código, una sola vez cada una."""
    code = {name: (idioma._PAQUETE.parent / name).read_text(encoding="utf-8")
            for name in ("decisions.py", "render/markdown.py")}
    assert 'SEEN = "en questions.md decía: "' in code["decisions.py"]
    assert """f"respuesta de la persona a {d['id']}: {answer}\"""" in code["decisions.py"]
    assert 'r"^respuesta de la persona a D-\\d+: "' in code["render/markdown.py"]
    assert '.startswith("respuesta de la persona a D-")' in code["render/markdown.py"]
    for lang in idioma.existentes():
        for name in ("decisions", "render_markdown"):
            path = idioma.RAIZ / lang / "mensajes" / f"{name}.json"
            if path.is_file():
                for key, value in json.loads(path.read_text(encoding="utf-8")).items():
                    assert "respuesta de la persona a" not in value and "decía: " not in value, (lang, key)


# ------------------------------------------------------------------ 8.2 · los campos de una tarea (R2)
def test_los_campos_de_una_tarea_son_claves_y_admiten_otras_formas(idioma_falso):
    """Las claves se leen igual con cualquier idioma activo; lo que un agente escribiría en su idioma vale como otra
    forma del mismo campo. Una clave nunca pasa a significar otro campo."""
    line = "- [x] T-001 Cobrar · claims: C-pagos-001 · acepta: pasa la suite · evidencia: pytest → 3 passed · commit: abc1234 · riesgo: alto · hipotesis: H-001"
    expected = {"claims": ["C-pagos-001"], "accept": "pasa la suite", "evidence": "pytest → 3 passed", "commit": "abc1234",
                "risk": "alto", "hypotheses": ["H-001"]}
    pick = lambda text: {k: v for k, v in odd.parse_tasks(text)[0].items() if k in expected}
    assert pick(line) == expected
    assert pick(line.replace("hipotesis:", "Hipótesis:"))["hypotheses"] == ["H-001"]          # la que ya valía en la 1.7.0
    idioma.usar(idioma_falso)
    assert pick(line) == expected
    assert pick(line.replace("acepta:", "accepts:"))["accept"] is None                       # todavía nadie la declaró
    leer_tambien("odd", {"campos": {"acepta": ["accepts", "aceita"], "evidencia": ["evidence", "evidência"],
                                    "riesgo": ["risk", "acepta"], "hipotesis": ["hypothesis", "hipótese"]}})
    other = line.replace("acepta:", "Accepts:").replace("evidencia:", "evidência:").replace("riesgo:", "risk:").replace("hipotesis:", "hipótese:")
    for activo in ("zz", "es"):
        idioma.usar(activo)
        assert pick(other) == expected and pick(line) == expected            # «acepta» sigue siendo «acepta», no «riesgo»
    both = "- [ ] T-002 Dos · hypothesis: H-002 · hipotesis: H-001 · accepts: lo otro · acepta: lo de la clave"
    assert pick(both)["hypotheses"] == ["H-001", "H-002"] and pick(both)["accept"] == "lo de la clave"


def test_la_plantilla_de_tareas_de_cada_idioma_usa_las_claves(tmp_path):
    """La tarea de ejemplo que trae la plantilla de cada idioma que venga con el programa se tiene que poder leer."""
    for n, lang in enumerate(idioma.existentes()):
        idioma.usar(lang)
        p = odd.new_feature(tmp_path / str(n), "Cobro con tarjeta")
        tasks = odd.parse_tasks(p.read_text(encoding="utf-8"))
        assert [t["id"] for t in tasks] == ["T-001"], lang
        assert tasks[0]["claims"] == ["C-xxx-001"] and tasks[0]["accept"] and tasks[0]["hypotheses"] == ["H-001"], lang


# ------------------------------------------------------------------ 8.2 · --confidence (R2)
CONFIANZA_1_7 = {"firme": "confirmed", "ok": "confirmed", "confirmado": "confirmed", "confirmed": "confirmed",
                 "ojimetro": "inferred", "ojímetro": "inferred", "al-ojimetro": "inferred", "inferido": "inferred",
                 "inferred": "inferred", "cacho": "gap", "laguna": "gap", "gap": "gap"}


def test_la_confianza_se_escribe_con_claves_y_admite_otras_formas(idioma_falso):
    """(c) y R2: todo lo que aceptaba la 1.7.0 sigue valiendo, con cualquier idioma activo; otro idioma agrega sus
    formas en ``lectura/claims_model.json`` y no puede cambiar lo que significa una clave."""
    assert claims_model.confidence_aliases() == CONFIANZA_1_7
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        for word, level in CONFIANZA_1_7.items():
            assert claims_model.normalize_confidence(word) == level
            assert claims_model.normalize_confidence(f"  {word.upper()} ") == level
        assert claims_model.normalize_confidence("ojímetro") == "inferred"        # la «í» en dos piezas, como la pega un teléfono
        with pytest.raises(ValueError):
            claims_model.normalize_confidence("firm")
    leer_tambien("claims_model", {"confianza": {"confirmed": ["firm"], "inferred": ["eyeballed", "olhômetro"],
                                                "gap": ["lacuna", "firme"]}})
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        assert [claims_model.normalize_confidence(w) for w in ("firm", "Eyeballed", "olhômetro", "lacuna")] == \
            ["confirmed", "inferred", "inferred", "gap"]
        assert claims_model.normalize_confidence("firme") == "confirmed"          # una clave nunca cambia de sentido
        assert {w: claims_model.normalize_confidence(w) for w in CONFIANZA_1_7} == CONFIANZA_1_7
    assert set(claims_model.CONFIDENCE_ALIASES) == {"firme", "confirmed", "ojimetro", "inferred", "cacho", "gap"}


def test_la_confianza_en_otro_idioma_llega_hasta_la_claim(tmp_path, idioma_falso):
    project(tmp_path)
    gap(tmp_path)
    leer_tambien("claims_model", {"confianza": {"confirmed": ["firm"]}})
    idioma.usar(idioma_falso)
    assert cli(tmp_path, "claims", "answer", "C-pagos-001", "--confidence", "firm", "--note", "5 millones", "--by", "human") == 0
    assert ClaimStore(tmp_path / "_encore_sdd").load_all()[0].confidence == "confirmed"


# ------------------------------------------------------------------ 8.2 · la severidad del fiscal (R2)
SEVERIDAD_1_7 = {"alta": "alta", "critica": "alta", "crítica": "alta", "critical": "alta", "high": "alta",
                 "media": "media", "medium": "media", "baja": "baja", "low": "baja"}


def _finding(severity):
    return {"claim_id": "C-pagos-001", "severity": severity, "file": "app.py", "line": 3, "finding": "no valida el monto"}


def test_la_severidad_del_fiscal_son_claves_y_admite_otras_formas(idioma_falso, capsys):
    """(c) y R2: la tabla salió del código a ``lectura/review.json`` y vale lo mismo que en la 1.7.0."""
    assert review.severity_words() == SEVERIDAD_1_7 and review.SEVERITIES == ("alta", "media", "baja")
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        rows = review.normalize_findings([_finding(w) for w in SEVERIDAD_1_7] + [_finding(" CRÍTICA "), _finding("grave")])
        assert [r["severity"] for r in rows] == list(SEVERIDAD_1_7.values()) + ["alta", "media"]
        assert [r.get("severity_unknown") for r in rows] == [None] * 10 + ["grave"]
    leer_tambien("review", {"severidad": {"alta": ["grave", "crítico", "baja"], "media": ["média"], "baja": ["baixa"]}})
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        rows = review.normalize_findings([_finding(w) for w in ("Grave", "crítico", "média", "baixa", "baja", "urgente")])
        assert [r["severity"] for r in rows] == ["alta", "alta", "media", "baja", "baja", "media"]     # «baja» sigue siendo baja
        assert [r.get("severity_unknown") for r in rows] == [None] * 5 + ["urgente"]
    capsys.readouterr()


def test_las_plantillas_del_fiscal_piden_las_mismas_claves_en_todos_los_idiomas():
    """Lo que el otro modelo devuelve se lee por claves fijas: cada idioma que venga con el programa las tiene que
    pedir tal cual, y con los mismos datos que el español."""
    claves = {"fiscal.md": ['"supported"', '"partial"', '"unsupported"', '"unverifiable"', '"claim_id"', '"verdict"',
                            "supported|partial|unsupported|unverifiable", "confirmed|inferred|gap", '"suggested_confidence"'],
              "fiscal_entrega.md": ['"claim_id"', '"severity": "alta|media|baja"', '"file"', '"line"', '"finding"', '"test"'],
              "fiscal_optimizador.md": ['"title"', '"problem"', '"proposal"', '"wave"', '"effort": "S|M|L"', '"benefit"',
                                        '"risk"', '"claims"', '"ownership": "ai|human|hybrid"']}
    datos = lambda text: set(re.findall(r"(?<!\{)\{([a-z_]+)\}(?!\})", text))
    for name, keys in claves.items():
        base = (idioma.RAIZ / "es" / "plantillas" / name).read_text(encoding="utf-8")
        for lang in idioma.existentes():
            path = idioma.RAIZ / lang / "plantillas" / name
            text = path.read_text(encoding="utf-8") if path.is_file() else base
            for key in keys:
                assert key in text, (lang, name, key)
            assert datos(text) == datos(base), (lang, name)
    assert "scope_mark" in datos((idioma.RAIZ / "es" / "plantillas" / "fiscal.md").read_text(encoding="utf-8"))
    assert review.VERDICTS == ("supported", "partial", "unsupported", "unverifiable")


# ------------------------------------------------------------------ R5 · la cita del encargo y la marca del extracto
FUENTE = ("def cobrar(pedido):\n    if pedido.total > 0:\n        a = 1\n        b = 2\n        c = 3\n        d = 4\n"
          "        return pedido.total * 1.19\n")


def _paquete(root):
    (root / "app.py").write_text(FUENTE, encoding="utf-8")
    c = Claim(id="C-pagos-001", unit="pagos", kind="business_rule", statement="El cobro lleva IVA", confidence="confirmed",
              source_agent="encore-detective", evidence=[Evidence(path="app.py", line_start=7, line_end=7)])
    return review.build_packet(root, [c])


def _cita(prompt: str) -> str:
    """La frase que el encargo pone entre comillas para explicar la marca del extracto."""
    return prompt.split("\n")[2].split('"')[1]


def test_la_cita_del_encargo_es_la_marca_del_extracto_en_cada_idioma(tmp_path, otro_idioma):
    """R5: el encargo le explica al fiscal una línea del extracto citándola. La cita y la línea salen del mismo texto,
    así que calzan en todos los idiomas; y en español se ve igual que antes."""
    packet = _paquete(tmp_path)
    excerpt = packet["items"][0]["evidence"][0]["excerpt"]
    assert excerpt.split("\n")[2] == "  ... | (contexto que encierra el extracto)"              # (c) como en la 1.7.0
    prompt = review.build_prompt("critic", packet)
    assert 'Las líneas que aparecen antes de "(contexto que encierra el extracto)" son las condiciones' in prompt
    assert "  ... | " + _cita(prompt) + "\n" in prompt
    idioma.usar(otro_idioma)
    other = _paquete(tmp_path)
    assert other["items"][0]["evidence"][0]["excerpt"].split("\n")[2] == "  ... | (what encloses the excerpt)"
    prompt = review.build_prompt("critic", other)
    assert _cita(prompt) == "(what encloses the excerpt)" and "  ... | (what encloses the excerpt)\n" in prompt
    # un paquete que se armó en español y se manda con otro idioma activo: la marca se pone al día con la cita
    prompt = review.build_prompt("critic", packet)
    assert "  ... | " + _cita(prompt) + "\n" in prompt and "(contexto que encierra el extracto)" not in prompt
    assert excerpt.split("\n")[2] == "  ... | (contexto que encierra el extracto)"              # el paquete no se toca
    idioma.usar("es")
    prompt = review.build_prompt("critic", other)                                               # y al revés
    assert "  ... | " + _cita(prompt) + "\n" in prompt and "what encloses" not in prompt


# ------------------------------------------------------------------ 8.2 · mapeo.json: acciones y severidades (R2)
def test_las_acciones_del_mapeo_son_claves_en_todos_los_idiomas(tmp_path, idioma_falso):
    """``action`` se escribe con la clave, sea cual sea el idioma: no se traduce ni se acepta traducida."""
    p = tmp_path / "_encore_sdd" / "datos" / "mapeo.json"
    p.parent.mkdir(parents=True)
    tables = [{"legacy": "clientes", "action": "migrar", "target": "customers"},
              {"legacy": "tmp_carga", "action": "descartar", "note": "tabla de paso, sin uso desde 2019"},
              {"legacy": "pedidos", "action": "⟦migrar⟧", "target": "orders"},
              {"legacy": "ventas", "action": "migrate", "target": "sales"}]
    p.write_text(json.dumps({"tables": tables}), encoding="utf-8")
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        assert db.ACTIONS == ("migrar", "transformar", "fusionar", "dividir", "descartar")
        assert db.SEVERITIES == ("alta", "media", "baja")
        m, errs = db.load_map(tmp_path)
        assert len(errs) == 2 and all("migrar, transformar, fusionar, dividir, descartar" in e for e in errs)
        assert "pedidos" in errs[0] and "ventas" in errs[1]


def test_las_severidades_del_esquema_y_de_seguridad_no_cambian_con_el_idioma(tmp_path, idioma_falso):
    """Las pone el programa, como clave; el identificador de cada hallazgo tampoco depende del idioma."""
    ddl = "CREATE TABLE ventas (id SERIAL PRIMARY KEY, rut_cliente VARCHAR(12), valor_bruto FLOAT);"
    (tmp_path / "app.py").write_text('password = "hunter2-hunter2"\nurl = "http://intranet.acme.test/api"\n', encoding="utf-8")
    seen = []
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        found = db.lint(db.parse_ddl(ddl, "schema.sql"))
        sec = security.scan(tmp_path)
        seen.append(([(f["id"], f["rule"], f["severity"]) for f in found], [(f["id"], f["rule"], f["severity"]) for f in sec]))
        assert {f["severity"] for f in found} <= set(db.SEVERITIES) and {f["severity"] for f in sec} <= set(security.SEVERITIES)
    assert seen[0] == seen[1] and seen[0][0] and [s for _, _, s in seen[0][1]] == ["alta", "baja"]


# ------------------------------------------------------------------ 8.2 · nombres de columna en inglés y portugués
@pytest.mark.parametrize("column", [
    "cpf", "CPF", "cpf_cliente", "clienteCpf", "CPFCliente", "cpfcliente", "nrocpf", "cnpj", "CNPJ_EMPRESA", "cnpjfornecedor",
    "senha", "novaSenha", "senha_hash", "novasenha", "segredo", "telefone", "telefone_celular", "endereco", "endereco_entrega",
    "cartao", "numero_cartao", "nascimento", "dt_nasc", "data_nascimento", "rg", "rg_cliente", "clienteRg", "conta",
    "conta_bancaria", "numeroConta", "saude", "plano_saude", "account", "account_number", "bankAccount", "mobile",
    "mobile_phone", "pwd", "user_pwd", "dob", "date_of_birth"])
def test_una_columna_personal_en_portugues_o_ingles_tambien_se_marca(column):
    assert db.is_sensitive(column)


@pytest.mark.parametrize("column", [
    "resenha", "desenhado", "desenha", "rgb", "RGBColor", "cargo", "org_id", "contador", "contagem", "contato_tipo",
    "accounting_period", "accountant", "mobility", "descricao", "nome", "quantidade", "custom_label", "renda_tipo", "sandbox",
    "created_at"])
def test_una_palabra_que_solo_se_parece_no_se_marca(column):
    assert not db.is_sensitive(column)


def test_el_dinero_y_las_fechas_de_auditoria_tambien_en_portugues(idioma_falso):
    """Los nombres de columna son del sistema que se revisa, no del idioma en que se usa EncoreLab: valen todos a la vez
    y con cualquier idioma activo. Lo que ya se detectaba se sigue detectando."""
    ddl = ("CREATE TABLE vendas (id SERIAL PRIMARY KEY, preco_unitario FLOAT, custo REAL, montante DOUBLE PRECISION, "
           "valor_bruto FLOAT, customer_score FLOAT, custodia FLOAT, cpf_cliente VARCHAR(14), criado_em TIMESTAMP);"
           "CREATE TABLE itens (id SERIAL PRIMARY KEY, quantidade INT);"
           "CREATE TABLE logs (id SERIAL PRIMARY KEY, data_atualizacao TIMESTAMP);"
           "CREATE TABLE pagos (id SERIAL PRIMARY KEY, monto FLOAT, fecha_creacion TIMESTAMP);")
    for activo in ("es", idioma_falso):
        idioma.usar(activo)
        found = db.lint(db.parse_ddl(ddl, "schema.sql"))
        assert {f["column"] for f in found if f["rule"] == "DB-MONEY-FLOAT"} == \
            {"preco_unitario", "custo", "montante", "valor_bruto", "monto"}
        assert {f["column"] for f in found if f["rule"] == "DB-SENSITIVE"} == {"cpf_cliente"}
        assert {f["table"] for f in found if f["rule"] == "DB-NO-AUDIT"} == {"itens"}
    for name in ("created_at", "updated", "creado_en", "actualizado", "fecha_crea", "modified_on", "modificado", "criado_em",
                 "atualizado_em", "alterado_em", "data_criacao", "dataAtualizacao"):
        assert db.TIMESTAMP.search(name), name
    for name in ("price", "precio", "amount", "monto", "total", "saldo", "balance", "importe", "costo", "cost", "valor",
                 "preco", "custos", "quantia"):
        assert db.MONEY.search(name), name
    assert not db.MONEY.search("customer") and not db.MONEY.search("custom_field") and not db.TIMESTAMP.search("data_venda")


# ------------------------------------------------------------------ 8.5 · el nombre del modo (R6)
def _sin_esquema(root, mode):
    (root / "package.json").parent.mkdir(parents=True, exist_ok=True)
    (root / "package.json").write_text(json.dumps({"dependencies": {"pg": "^8"}}), encoding="utf-8")
    project(root, mode)
    return db.run(root)["requests"][0]


def test_el_nombre_del_modo_es_una_frase_entera_por_idioma(tmp_path, otro_idioma):
    """R6: antes el nombre se sacaba cortando por posición «el piloto automático» y poniendo la mayúscula; eso solo
    calza en español. Ahora cada modo tiene su texto, y en español se lee igual que antes."""
    assert _sin_esquema(tmp_path / "a", "piloto").startswith(
        "No encontré el esquema en archivos. Piloto automático: no se lo pidas a la persona")
    assert _sin_esquema(tmp_path / "b", "etapa").startswith(
        "No encontré el esquema en archivos. Etapa autónoma: no se lo pidas a la persona")
    assert _sin_esquema(tmp_path / "c", "paso").startswith("No encontré el esquema en archivos. Pide a la persona")
    for mode in ("piloto", "etapa"):                                         # (c) lo mismo que daba el corte de la 1.7.0
        assert db._mode_title(mode) == machine.MODE_NAME[mode][3:].capitalize()
    idioma.usar(otro_idioma)
    assert (db._mode_title("piloto"), db._mode_title("etapa")) == ("Autopilot", "Autonomous stage")
    assert "Autopilot: no se lo pidas" in _sin_esquema(tmp_path / "d", "piloto")
    assert "Autonomous stage: no se lo pidas" in _sin_esquema(tmp_path / "e", "etapa")


# ------------------------------------------------------------------ 8.1 · hypothesis.py: nada se vuelve a leer
def test_lo_que_guarda_una_hipotesis_no_se_vuelve_a_leer_como_texto(tmp_path, idioma_falso):
    """El estado y la métrica son claves; la nota solo se muestra. Una hipótesis cerrada con otro idioma activo vale lo
    mismo al volver al español, y la pregunta que ``close`` deja en las decisiones se sigue leyendo como pregunta abierta."""
    project(tmp_path, "piloto")
    idioma.usar(idioma_falso)
    hy.add(tmp_path, "separar reglas", "baja la complejidad", "manual", author="human")
    hy.add(tmp_path, "separar reglas", "baja la complejidad", "quality.loc", "<=", "1000", author="human")
    hy.close(tmp_path, "H-001", "refutada", "se midió a mano y no bajó")
    saved = {h["id"]: h for h in hy.load(tmp_path)}
    assert (saved["H-001"]["status"], saved["H-002"]["status"]) == ("refutada", "abierta")
    assert saved["H-001"]["note"] == "se midió a mano y no bajó" and saved["H-002"]["metric"] == "quality.loc"
    now = hy.evaluate(saved["H-002"], tmp_path)
    assert now["status"] == "inconclusa" and "⟦" in now["note"]                # la nota es texto: se muestra, no se compara
    question = idioma.texto("hypothesis.close.que_hacer_con_la_hipotesis", hid="H-002", entonces="baja la complejidad")
    assert "⟦" in question and dc._asks_for_data(question)
    d = {"question": question, "chosen": idioma.texto("hypothesis.close.retirarla_y_dejarlo_anotado")}
    idioma.usar("es")
    assert {h["id"]: h["status"] for h in hy.load(tmp_path)} == {"H-001": "refutada", "H-002": "abierta"}
    assert dc._asks_for_data(question) and dc._kind("sí", d) == "ok" and dc._kind("no", d) == "unclear"


# ------------------------------------------------------------------ brief.py: la clave que otro módulo busca
def test_los_avisos_de_target_path_nombran_la_clave_en_todos_los_idiomas():
    """``state/machine.py`` cambia «target_path» por el nombre de la opción dentro de estos avisos: la clave tiene que
    venir tal cual en cada idioma que venga con el programa."""
    for lang in idioma.existentes():
        textos = json.loads((idioma.RAIZ / lang / "mensajes" / "brief.json").read_text(encoding="utf-8"))
        avisos = {k: v for k, v in textos.items() if k.startswith("normalize_target_path.target_path_")}
        assert len(avisos) >= 7 and all("target_path" in v for v in avisos.values()), lang


# ------------------------------------------------------------------ revisión · un idioma a medio traducir no rompe a los demás
# Los rótulos con que se lee, como quedan en una traducción a medio hacer: vacíos, con un espacio o solo con su dato.
A_MEDIAS = {
    "### {id} · {dato} · {dato2} · impacto {impact} · {label}": "### {id} {dato}",
    "- **Lo que habría preguntado:** {flat}": "{flat}",
    "- **Tu respuesta:** {written}": "{written}",
    "- **Tu respuesta:** {loose}": "",
    "## Detalle": "",
    "## Respuestas sin aplicar": " ",
    "## Ciclos anteriores": "",
    "- **Revisión ({at}):** ": "{at}",
    "- **Respuesta:**": "",
    "# Respuestas sin aplicar": "",
    "⛔ bloqueante": "",
    "- **Unidad:** `{unit}` · **Tipo:** {kind} · **Estado:** {status}": "`{unit}`",
}
MAS_LINEAS = "\n\n: la licencia vence en marzo\n(ver el contrato)\n### D-001 lo veo con finanzas"


@pytest.fixture
def idioma_a_medias(tmp_path_factory):
    antes = idioma.RAIZ
    idioma.RAIZ = idioma_de_prueba(tmp_path_factory.mktemp("locales"), cambiar=lambda t: A_MEDIAS.get(t, t))
    idioma.recargar()
    yield "zz"
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


def test_un_rotulo_vacio_en_otro_idioma_no_corta_las_respuestas_del_informe(tmp_path, idioma_a_medias):
    """Lo que se lee junta los rótulos de todos los idiomas: uno vacío calzaría con cualquier línea. Con un idioma así
    en la carpeta, el informe en español se lee igual que sin él y al reescribirlo no se pierde nada."""
    _dos_decisiones(tmp_path)
    text = INFORME_1_7.replace("- queda en el mismo servidor\n", "- queda en el mismo servidor" + MAS_LINEAS + "\n")
    dc.report_path(tmp_path).write_text(text, encoding="utf-8")
    said = "usa SQL Server, ya pagamos la licencia\n## y además\n- queda en el mismo servidor" + MAS_LINEAS
    assert dc._parse_answers(text) == {"D-001": said, "D-002": "no sé todavía", "D-009": "30 días"}
    assert not dc._foreign(text)
    add(tmp_path, "¿Cuántos días de respaldo?", "30 días")                    # se reescribe, en español
    assert "- **Tu respuesta:** " + said + "\n" in report(tmp_path)
    assert dc._parse_answers(report(tmp_path)) == {"D-001": said, "D-002": "no sé todavía", "D-009": "30 días"}
    closed = text.replace("lo veo con finanzas\n", "lo veo con finanzas\n- **Revisión (2026-01-05):** confirmada\n")
    assert dc._parse_answers(closed)["D-001"] == said                        # la línea «Revisión» sigue cerrando la respuesta
    dc.review(tmp_path, "D-002", "ok")
    assert dc._parse_answers(report(tmp_path)) == {"D-001": said, "D-009": "30 días"}


def test_un_rotulo_vacio_en_otro_idioma_no_borra_lo_respondido_en_questions(tmp_path, idioma_a_medias):
    project(tmp_path)
    gap(tmp_path)
    p = tmp_path / "_encore_sdd" / "questions.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    text = PREGUNTAS_1_7.replace("- por día\n", "- por día\n\nlo confirma el acta de marzo\n")
    p.write_text(text, encoding="utf-8")
    said = dict(ESCRITO_1_7, **{"C-pagos-001": ESCRITO_1_7["C-pagos-001"] + "\n\nlo confirma el acta de marzo"})
    assert written_answers(p) == said and not md._foreign(p)
    again = questions(tmp_path)                                               # se reescribe: lo escrito sigue ahí
    assert "- **Respuesta:** " + said["C-pagos-001"] + "\n" in again and "- **Respuesta:** se factura al despacho" in again
    assert written_answers(p) == said


def test_el_encabezado_de_cada_idioma_se_reconoce_con_su_propio_separador():
    """El separador puede ir pegado al id («### {id}: …»). Un texto sin separador, o sin nada antes del id, no sirve
    para reconocer el encabezado: cualquier título de la persona que nombre una decisión calzaría."""
    rx = re.compile("^(?:" + dc._head_rx("### {id}: {dato}, {label}") + ")$")
    assert rx.match("### D-001: excavacion, por revisar").group(1) == "D-001" and rx.match("### D-001")
    assert not rx.match("### D-001 lo veo con finanzas") and not rx.match("### D-001 · excavacion")
    es = re.compile("^(?:" + dc._head_rx(idioma.texto("decisions.render.impacto")) + ")$")
    assert es.match("### D-001 · excavacion · encore-dba · impacto medio · por revisar") and not es.match("### D-001· x")
    assert dc._head_rx("### {id} {dato}") is None and dc._head_rx("{id} · {dato}") is None and dc._head_rx("") is None


def test_una_expresion_que_solo_compila_sola_no_bota_la_lectura(idioma_falso):
    """Las expresiones de todos los idiomas se juntan en una: la que trae una marca para toda la expresión o un grupo
    con número o con nombre compila sola y rompe (o cambia) a las demás al juntarlas. Se deja fuera y lo demás vale."""
    leer_tambien("decisions", {"expresiones": {
        "duda": ["(?i)nao faco ideia", "(?x) sei la", "(?P<que>nao) sei{fin}", "(nao) lembro \\1", "(?i:talvez){fin}"],
        "duda_antes": ["(?P<que>bom)", "(?s)olha"],
        "visto_bueno": ["(?i)pode ser", "(tudo) certo", "(?:tudo|esta) otimo"],
        "trae_dato": ["(?x) usa r"], "si_con_enfasis": ["(claro) que sim"]}})
    assert dc.is_doubt("no sé") and dc.is_doubt("la verdad, no estoy seguro") and not dc.is_doubt("PostgreSQL")
    assert dc.is_doubt("talvez") and not dc.is_doubt("nao sei") and not dc.is_doubt("sei la")
    d = {"question": "¿Qué motor de base conviene?", "chosen": "PostgreSQL"}
    assert dc._kind("tudo otimo", d) == "ok" and dc._kind("me parece bien", d) == "ok"
    assert dc._kind("tudo certo", d) == "change" and dc._kind("claro que sí", d) == "ok"
    assert not dc.is_doubt("no sé, pero usa 30 días") and dc.is_doubt("no sé, la otra")


def test_las_palabras_sueltas_de_cada_idioma_son_una_sola_palabra():
    """En estas listas de ``lectura/decisions.json`` cada entrada es una palabra: la respuesta se compara palabra por
    palabra y una entrada de dos («all good») no calzaría nunca, sin avisar. Un visto bueno de varias palabras va en
    ``expresiones.visto_bueno``; una duda, en ``sin_respuesta`` o en ``vago``. Vale para cada idioma que venga."""
    for lang in idioma.existentes():
        path = idioma.RAIZ / lang / "lectura" / "decisions.json"
        if not path.is_file():
            continue
        tabla = json.loads(path.read_text(encoding="utf-8"))
        for key in ("ok", "dato", "si", "no", "rechazo", "relleno"):
            for word in tabla.get(key, []):
                assert len(re.findall(r"[^\W_]+", dc._plain(word))) == 1, (lang, key, word)
        for key, items in tabla.get("expresiones", {}).items():              # y cada expresión entra a la lista
            for item in items:
                assert dc._expr([item], fin="$", despues="x") != dc._NUNCA, (lang, key, item)


# ------------------------------------------------------------------ revisión · los campos de una tarea, sin caerse
@pytest.mark.parametrize("field", ["CLAİMS", "rıesgo", "claimſ", "commıt"])
def test_una_forma_de_campo_que_solo_calza_sin_mayusculas_no_bota_la_lectura(field):
    """Al no distinguir mayúsculas, la expresión acepta letras que en minúscula son otras («İ», «ı», «ſ»). Esa forma
    no es de ningún campo: la 1.7.0 la dejaba pasar y los demás campos se leían. Ahora también."""
    line = f"- [ ] T-001 Cobrar · {field}: algo · claims: C-pagos-001 · acepta: pasa la suite · riesgo: alto · commit: abc1234"
    task = odd.parse_tasks(line)[0]
    assert (task["claims"], task["accept"], task["risk"], task["commit"]) == (["C-pagos-001"], "pasa la suite", "alto", "abc1234")


# ------------------------------------------------------------------ revisión · nombres de columna que faltaban o sobraban
@pytest.mark.parametrize("column", ["precondition", "preconditions_met", "precomputed_score", "precompute_ms", "preconfig",
                                    "preconfigured_rate", "precommit_hash", "preconceito"])
def test_preco_no_cuenta_donde_empieza_otra_palabra(column):
    assert not db.MONEY.search(column)
    found = db.lint(db.parse_ddl(f"CREATE TABLE t (id SERIAL PRIMARY KEY, {column} FLOAT, created_at TIMESTAMP);", "s.sql"))
    assert [f["rule"] for f in found] == []


@pytest.mark.parametrize("column", ["preco", "precos", "preco_unitario", "precounitario", "precovenda", "precocompra",
                                    "precomedio", "preconovo", "preconormal", "vl_preco", "PRECO_TOTAL"])
def test_preco_sigue_siendo_dinero(column):
    found = db.lint(db.parse_ddl(f"CREATE TABLE t (id SERIAL PRIMARY KEY, {column} FLOAT, created_at TIMESTAMP);", "s.sql"))
    assert [(f["rule"], f["column"]) for f in found] == [("DB-MONEY-FLOAT", column.lower())]


@pytest.mark.parametrize("column", [
    "dt_criacao", "dt_atualizacao", "dt_alteracao", "data_alteracao", "dataAlteracao", "data_inclusao", "dt_inclusao",
    "data_cadastro", "dt_cadastro", "data_modificacao", "dtcriacao", "dt_ult_alteracao", "data_ultima_alteracao",
    "creation_date", "date_creation", "create_time", "createTime", "create_date", "update_time", "update_date",
    "create_datetime", "update_timestamp", "last_update_date", "last_updated", "lastUpdate", "last_modified_by",
    "inserted_at", "changed_at", "changed_on"])
def test_la_fecha_de_auditoria_como_se_escribe_en_portugues_y_en_ingles(column):
    found = db.lint(db.parse_ddl(f"CREATE TABLE t (id SERIAL PRIMARY KEY, nome VARCHAR(40), {column} TIMESTAMP);", "s.sql"))
    assert [f["rule"] for f in found] == []


@pytest.mark.parametrize("column", [
    "data_venda", "dt_venda", "data_nascimento_pet", "data", "dt", "datos", "update_type", "update_timezone", "create_token",
    "recreation_area", "last_name", "inserted_online", "changed_attr", "updates", "cadastro_tipo", "inclusao_social"])
def test_una_fecha_o_un_nombre_que_no_es_de_auditoria_no_cuenta(column):
    assert not db.TIMESTAMP.search(column)
    found = db.lint(db.parse_ddl(f"CREATE TABLE t (id SERIAL PRIMARY KEY, nome VARCHAR(40), {column} VARCHAR(20));", "s.sql"))
    assert "DB-NO-AUDIT" in [f["rule"] for f in found]


def test_el_telefono_abreviado_en_portugues_tambien_se_marca():
    for column in ("fone", "FONE", "fones", "fone_res", "fone1", "foneCliente", "clienteFone", "nro_fone"):
        assert db.is_sensitive(column), column
    for column in ("microfone", "interfone", "fonema", "fonetica", "headfone", "xilofone"):
        assert not db.is_sensitive(column), column


# ------------------------------------------------------------------ revisión · un rótulo no se confunde con otro campo
def _solo_la_respuesta_abre_una_respuesta(base):
    """En el informe y en questions.md de cada idioma, las únicas líneas que se leen como el comienzo de una respuesta
    son las de su propio campo. Los rótulos de todos los idiomas valen a la vez: si «Tu respuesta» de uno se escribiera
    igual que otro campo de cualquier otro («Decisión», «Pregunta»), ese campo se leería como lo que dijo la persona."""
    for n, lang in enumerate(idioma.existentes()):
        idioma.usar(lang)
        root = base / str(n)
        _dos_decisiones(root)
        add(root, "¿Cuántos días de respaldo?", "30 días", options=["7 días", "30 días"], claim=gap(root).id)
        dc.review(root, "D-002", "change", "No, por ahora no")
        mine = dc.before_data(idioma.texto("decisions.render.tu_respuesta"))
        starts = [line for line in report(root).splitlines() if dc._answer_start(line)]
        assert len(starts) == 2 and all(line.startswith(mine) for line in starts), (lang, starts)
        mine = idioma.texto("render_markdown.answer").rstrip()
        gap(root, "C-pagos-002")
        starts = [line for line in questions(root).splitlines() if line.startswith(md._lee().answers)]
        assert starts and all(line.startswith(mine) for line in starts), (lang, starts)
    idioma.usar("es")


def test_el_rotulo_de_la_respuesta_no_es_otro_campo_en_ningun_idioma_que_venga(tmp_path):
    _solo_la_respuesta_abre_una_respuesta(tmp_path)


def test_el_rotulo_de_la_respuesta_no_es_otro_campo_con_un_idioma_mas(tmp_path, otro_idioma):
    _solo_la_respuesta_abre_una_respuesta(tmp_path)
    assert dc._answer_start("- **Your answer:** x") and dc._answer_start("- **Tu respuesta:** x")
    assert not dc._answer_start("- **Decisión:** x") and len(dc._rotulos().answers) == 2
