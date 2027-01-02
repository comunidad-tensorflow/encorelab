"""1.8, paso 1.7c, área «textos»: lo que encontró la revisión final en las pantallas en inglés y portugués, y que
``resume`` no arma el vocabulario de las respuestas cuando no hay ninguna que entender.
"""
from __future__ import annotations

import json
import re

import pytest

from encorelab import cards, db, decisions as dc, idioma, memory
from encorelab.claims.store import ClaimStore
from encorelab.render.markdown import unapplied_answers
from encorelab.state.machine import StateMachine
from tests.test_lectura18_respuestas import add, gap, project


def leer(codigo: str, archivo: str) -> str:
    return (idioma._PAQUETE / codigo / archivo).read_text(encoding="utf-8")


# ------------------------------------------------------------------ quién respondió, en el idioma activo
def _respondida(root, *como):
    project(root)
    gap(root)
    add(root, "¿Cuál es el tope diario?", "30 días", claim="C-pagos-001", impact="bajo")
    dc.review(root, "D-001", *como)
    return ClaimStore(root / "_encore_sdd")


@pytest.mark.parametrize("codigo, dice", [
    ("es", "respondido: respuesta de la persona a D-001: {}"), ("en", "filled: the person's answer to D-001: {}"),
    ("pt", "preenchida: resposta da pessoa a D-001: {}")])
@pytest.mark.parametrize("como, respuesta", [(("change", "15 días"), "15 días"), (("ok",), "30 días")])
def test_resume_dice_quien_respondio_en_el_idioma_activo_y_lo_guardado_no_cambia(tmp_path, codigo, dice, como, respuesta):
    """La claim guarda siempre la misma frase en español, porque después se busca ahí. `resume` la muestra traducida."""
    idioma.usar(codigo)
    store = _respondida(tmp_path, *como)
    vista = memory.resume_view(StateMachine(tmp_path))
    assert f"  ✓ C-pagos-001 {dice.format(respuesta)}" in memory.render_resume(vista).splitlines()
    assert vista["questions"]["answered"][0]["answer"] == dice.split(": ", 1)[1].format(respuesta)
    guardado = store.load_all()
    assert guardado[0].history[-1]["reason"] == f"respuesta de la persona a D-001: {respuesta}"
    assert unapplied_answers(tmp_path / "_encore_sdd", guardado) == {}


@pytest.mark.parametrize("motivo", [None, "", "15 días", "dijo: respuesta de la persona a D-001: 15 días", "respuesta de la persona a mano"])
def test_otro_motivo_se_muestra_tal_cual(motivo):
    idioma.usar("en")
    assert memory._shown_answer(motivo) == motivo
    assert memory._shown_answer("respuesta de la persona a D-1001: a: {b}\nc") == "the person's answer to D-1001: a: {b}\nc"


# ------------------------------------------------------------------ un idioma anotado y sin publicar
def test_resume_no_dice_un_idioma_que_no_esta_publicado(tmp_path, monkeypatch):
    """Con `"lang": "en"` en un proyecto y el inglés sin publicar, el programa habla español: `resume` dice lo mismo. Lo
    anotado no se toca, y el día que se publique vuelve a valer. Lo que se eligió en `chat_language` se respeta siempre."""
    sm = project(tmp_path)
    sm.state["lang"] = "en"
    sm.state.pop("chat_language", None)
    idiomas = lambda: [memory.resume_view(sm)[x] for x in ("lang", "chat_language")]
    monkeypatch.setattr(idioma, "PUBLICADOS", ("es",))
    assert idiomas() == ["es", "es"] and sm.state["lang"] == "en"
    monkeypatch.setattr(idioma, "PUBLICADOS", ("es", "en"))
    assert idiomas() == ["en", "en"]
    sm.state["chat_language"] = "pt"
    assert idiomas() == ["en", "pt"]


# ------------------------------------------------------------------ las respuestas se interpretan solo si las hay
@pytest.mark.parametrize("decision", [False, True])
def test_sin_respuestas_escritas_no_se_arma_el_vocabulario(tmp_path, monkeypatch, decision):
    """`resume` se corre al empezar cada sesión. Leer un informe sin respuestas necesita los rótulos y nada más."""
    sm = project(tmp_path)
    if decision:
        add(tmp_path, "¿Cuál es el tope diario?", "30 días", impact="bajo")
        assert dc._has_field(tmp_path)

    pedidas = []
    armar = dc._lee
    monkeypatch.setattr(dc, "_lee", lambda: pedidas.append(1) or armar())
    vista = memory.resume_view(sm)
    assert not pedidas and not vista["decisions"]["damaged"] and vista["decisions"]["total"] == decision
    if decision:
        path = dc.report_path(tmp_path)
        rotulo = idioma.texto("decisions.render.tu_respuesta", written="").rstrip()
        path.write_text(path.read_text(encoding="utf-8").replace(rotulo, rotulo + " ok"), encoding="utf-8")
        assert dc.summary(tmp_path)["answers"] == ["D-001"] and pedidas


# ------------------------------------------------------------------ detalles de texto
def test_fuera_del_espanol_ninguna_pantalla_nombra_la_ley_chilena():
    """Sección 7 del plan: la ley chilena pasa a «your local data protection law» y a la LGPD."""
    for codigo in ("en", "pt"):
        for archivo in sorted((idioma._PAQUETE / codigo).glob("mensajes/*.json")) + sorted((idioma._PAQUETE / codigo).glob("plantillas/*")):
            assert not re.search(r"21\.719|\bChile\b", archivo.read_text(encoding="utf-8")), archivo
    idioma.usar("en")
    schema = db.parse_ddl("CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(120));", "schema.sql")
    assert any("as your local data protection law requires" in str(h) for h in db.lint(schema))


def test_los_conteos_de_la_tarjeta_en_ingles_llevan_rotulo_y_numero():
    idioma.usar("en")
    dicho = cards._claims_text({"total": 28, "confirmed": 22, "inferred": 3, "gap": 3, "blocking": 1})
    assert dicho.startswith("🟢 firm: 22 · 🟡 eyeballed: 3 · 🔴 gaps: 3") and "blocking" in dicho


def test_los_textos_corregidos_en_ingles_y_portugues():
    ayuda = leer("en", "plantillas/ayuda.txt")
    assert "Diagnosis" not in ayuda and "encorelab doctor      Diagnostics: your computer" in ayuda   # como en la lista de comandos
    assert json.loads(leer("en", "mensajes/cli.json"))["build_parser.diagnostico_tu_computador_los_agentes"].startswith("Diagnostics:")
    assert "**Dual Examiners**" in leer("en", "plantillas/skill_claude_ai.md")
    assert json.loads(leer("en", "mensajes/assisted.json"))["render_final.si_alguna_no_te_calza"] == "If anything there does not suit you, tell me."
    reglas = leer("pt", "plantillas/reglas.md")
    assert "ultimo=units/pagamentos" in reglas and "units/pagos" not in reglas and "um “pronto”:" in reglas
    unidades = json.loads(leer("pt", "mensajes/render_markdown.json"))["render_units.prosa_del_writer_arriba_de"]
    assert "O texto do Escrivão" in unidades and "Writer" not in unidades
