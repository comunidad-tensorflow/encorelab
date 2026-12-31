"""1.8, paso 1.2 (la unión): lo que solo se ve con las tres áreas juntas, y lo que dejaron escrito versiones anteriores.

Los puntos de cada área tienen sus pruebas en ``test_lectura18_respuestas.py``, ``test_lectura18_medida.py`` y
``test_lectura18_pantalla.py``. Aquí van los cruces entre áreas y un proyecto de verdad de la 1.5.0
(``tests/datos/proyecto_1_5``: lo escribió el programa de esa versión, sin retoques).
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from encorelab import db, decisions as dc, idioma
from encorelab.state import machine
from tests.conftest import run_cli

PROYECTO_1_5 = Path(__file__).parent / "datos" / "proyecto_1_5"


@pytest.fixture
def proyecto_1_5(tmp_path):
    root = tmp_path / "demo"
    shutil.copytree(PROYECTO_1_5, root)
    return root


# ------------------------------------------------------------------ lo que escribió la 1.5.0
@pytest.mark.parametrize("activo", ["es", "zz"])
def test_el_informe_de_la_1_5_no_se_toma_por_ajeno_y_gana_donde_responder(proyecto_1_5, idioma_falso, activo):
    """El informe de la 1.5.0 no traía «Tu respuesta». No es de otro idioma: se reconoce por «Lo que habría preguntado»
    y se vuelve a generar con dónde responder, sea cual sea el idioma activo."""
    idioma.usar(activo)
    antes = dc._report_text(proyecto_1_5)
    assert "- **Lo que habría preguntado:**" in antes and "Tu respuesta" not in antes
    assert not dc._foreign(antes) and not dc._has_field(proyecto_1_5)
    assert dc.refresh_report(proyecto_1_5) is True
    despues = dc._report_text(proyecto_1_5)
    assert dc._has_field(proyecto_1_5) and not dc._foreign(despues)
    assert despues.count("D-001") >= 2 and "PostgreSQL" in despues and "Solo los últimos 2 años" in despues
    assert dc.refresh_report(proyecto_1_5) is False                         # ya trae dónde responder: no se toca más


def test_lo_respondido_en_el_informe_generado_en_un_idioma_se_aplica_en_otro(proyecto_1_5, idioma_falso, capsys):
    """El cruce completo: el informe se genera con un idioma activo, la persona responde ahí y el programa lo lee
    y lo aplica con otro idioma activo."""
    idioma.usar("zz")
    assert dc.refresh_report(proyecto_1_5) is True
    path = dc.report_path(proyecto_1_5)
    lines = path.read_text(encoding="utf-8").splitlines()
    campo = [i for i, x in enumerate(lines) if dc._answer_start(x)]
    assert len(campo) == 2                                                  # un lugar para responder por decisión
    assert all(lines[i].endswith("⟧") for i in campo)                        # el rótulo de ese idioma cierra la línea
    lines[campo[0]] = lines[campo[0]][:-1] + "ok⟧"                           # la persona escribe donde va la respuesta
    lines[campo[1]] = lines[campo[1]][:-1] + "los últimos 5 años⟧"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    idioma.usar("es")
    assert dc._parse_answers(path.read_text(encoding="utf-8")) == {"D-001": "ok", "D-002": "los últimos 5 años"}
    assert dc.refresh_report(proyecto_1_5) is False                         # trae dónde responder, en otro idioma


# ------------------------------------------------------------------ cruces entre áreas
def test_el_nombre_del_modo_al_empezar_una_frase_es_uno_solo_para_todo_el_programa(idioma_falso):
    """`db` lo toma de `machine.MODE_TITLE`: un solo texto por modo, no una copia por módulo."""
    assert db._mode_title("piloto") == machine.MODE_TITLE["piloto"] == "Piloto automático"
    assert db._mode_title("etapa") == machine.MODE_TITLE["etapa"] == "Etapa autónoma"
    idioma.usar("zz")
    assert db._mode_title("piloto") == machine.MODE_TITLE["piloto"] == "⟦Piloto automático⟧"
    assert not idioma.hay("db.mode_title.piloto")


def test_update_no_ofrece_responder_un_informe_que_ya_lo_permite_en_otro_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    """`encorelab update` anuncia «Ahora puedes responder…» solo cuando recién agregó dónde responder. Con el informe
    escrito en un idioma y `update` corrido en otro, no lo anuncia de nuevo ni reescribe el informe."""
    root = tmp_path / "p"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--project", "demo", "--user", "ana", "--no-hook") == 0
    for escrito, corrido in (("zz", "es"), ("es", "zz")):
        monkeypatch.setenv("ENCORELAB_LANG", escrito)
        assert run_cli(root, "decide", "add", "--question", f"¿Sirve en {escrito}?", "--chosen", "sí",
                       "--why", "es lo que pide el objetivo del proyecto") == 0
        informe = dc.report_path(root).read_text(encoding="utf-8")
        monkeypatch.setenv("ENCORELAB_LANG", corrido)
        capsys.readouterr()
        assert run_cli(root, "update") == 0
        out = capsys.readouterr().out
        assert dc.report_path(root).relative_to(root).as_posix() not in out
        assert dc.report_path(root).read_text(encoding="utf-8") == informe
