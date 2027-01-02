"""1.8, paso 1.2 (pantalla): lo que el kernel lee, guarda y muestra en el instalador, las tarjetas, las rutas y la
línea de comandos funciona igual en cualquier idioma.

Cada prueba mira un punto de lectura del inventario (sección 8) con el idioma inventado «zz» de ``conftest``: sus
mensajes son los del español entre «⟦» y «⟧», y aquí se le cambian textos o tablas de ``lectura/`` cuando hace falta.
"""
from __future__ import annotations

import copy
import json
import re
import sys

import pytest

from encorelab import ENCORE_DIR, cards, cli, decisions as dc, idioma, routes, setup_wizard as sw, telemetry
from encorelab.agents.registry import Registry
from encorelab.brief import TEMPLATE, validate_brief
from encorelab.hooks import check_policy as cp
from encorelab.idioma import texto
from encorelab.memory import render_resume, resume_view
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import proyecto_en, run_cli

GOAL = "bajar los costos de soporte"


# ------------------------------------------------------------------ ayudas
def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _setup(root):
    return _json(root / ENCORE_DIR / "setup.json")


def _zz_textos(modulo: str, cambios: dict) -> None:
    """Cambia textos del idioma inventado: para probar con una frase que no se parece a la del español."""
    path = idioma.RAIZ / "zz" / "mensajes" / f"{modulo}.json"
    path.write_text(json.dumps({**_json(path), **cambios}, ensure_ascii=False), encoding="utf-8")
    idioma.recargar()


def _zz_lectura(modulo: str, tabla: dict) -> None:
    """Le da al idioma inventado su propia tabla de ``lectura/``."""
    path = idioma.RAIZ / "zz" / "lectura" / f"{modulo}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(tabla, ensure_ascii=False), encoding="utf-8")
    idioma.recargar()


def _init(root, *args):
    root.mkdir(exist_ok=True)
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "none", *args) == 0
    return root


def _adopt(root, phase="excavacion"):
    """La Brújula cerró el brief y el ciclo sigue en ``phase``."""
    brief = {**copy.deepcopy(TEMPLATE), "objective": GOAL, "route": "evoluciona", "success_metrics": ["paridad 100 %"],
             "reviewers": {"mode": "single", "critic": "claude", "cross": "codex", "optimizer": "codex", "sample": 20}}
    brief["decision"].update(choice="reengineer", why="la lógica de negocio sirve y está probada")
    assert validate_brief(brief) == []
    (root / ENCORE_DIR / "brief.json").write_text(json.dumps(brief), encoding="utf-8")
    sm = StateMachine(root)
    sm.state.update(phase=phase, route=brief["route"], completed=["init", "preflight"])
    sm.save()


def _project(root, mode="etapa", phase="excavacion", completed=(), route="rebuild"):
    sm = StateMachine(root)
    sm.set_mode(mode)
    sm.state.update(project="demo", phase=phase, completed=list(completed), route=route)
    sm.save()
    return sm


def _advance(root, monkeypatch, capsys):
    monkeypatch.setattr(StateMachine, "gate_report", lambda self, h, v: [])
    capsys.readouterr()
    assert run_cli(root, "state", "advance") == 0
    return capsys.readouterr().out


def _resume(root):
    return render_resume(resume_view(StateMachine(root)))


def _pegados(text: str) -> list[str]:
    """Las líneas donde un texto del idioma inventado quedó pegado al que sigue: la columna no le dejó espacio."""
    return [line for line in text.splitlines() if re.search(r"⟧[\w⟦]", line)]


class _Tty:
    def __init__(self, base):
        self._b = base

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._b, name)


@pytest.fixture
def entrevista(monkeypatch):
    """Corre ``encorelab init`` como una persona que acepta todo con Enter. Devuelve el código y lo que se le preguntó."""
    def run(root, *args, say=None):
        asked = []

        def typed(prompt=""):
            asked.append(prompt)
            assert len(asked) < 60, f"pregunta sin fin: {prompt}"
            return next((v for k, v in (say or {}).items() if k in prompt), "")
        with monkeypatch.context() as m:
            for name in machine.ASSISTANT_ENV:
                m.delenv(name, raising=False)
            m.setattr("builtins.input", typed)
            m.setattr(sys, "stdin", _Tty(sys.stdin))
            return run_cli(root, "init", *args), asked
    return run


def _answer(monkeypatch, typed: str, default: bool = True) -> bool:
    monkeypatch.setattr("builtins.input", lambda prompt="": typed)
    return sw.UI(False).yes("¿Seguimos?", default)


# ------------------------------------------------------------------ 8.1 · el sí del instalador (R1)
def test_el_si_del_instalador_se_entiende_en_cualquier_idioma(idioma_falso, monkeypatch):
    _zz_lectura("setup_wizard", {"si": ["j", "ja"]})
    for lang in ("es", "zz"):                       # lo que vale en un idioma vale con cualquiera activo
        idioma.usar(lang)
        for word in ("s", "si", "sí", "SÍ", "y", "yes", "j", "Ja"):
            assert _answer(monkeypatch, word, default=False) is True, (lang, word)
        for word in ("n", "no", "NO."):
            assert _answer(monkeypatch, word, default=True) is False, (lang, word)
        for word in ("nein", "x"):              # no se entiende: se pregunta de nuevo y a la tercera queda lo marcado
            assert _answer(monkeypatch, word, True) is True and _answer(monkeypatch, word, False) is False, (lang, word)
        assert _answer(monkeypatch, "", True) is True and _answer(monkeypatch, "", False) is False     # Enter: lo propuesto


def test_el_si_se_entiende_aunque_la_lista_de_un_idioma_venga_con_mayusculas(idioma_falso, monkeypatch):
    """Quien traduce puede escribir «J» como la muestra el rótulo «J/n»: la persona teclea «j» y es un sí."""
    _zz_lectura("setup_wizard", {"si": ["J", "Ja ", "DA"]})
    for lang in ("es", "zz"):
        idioma.usar(lang)
        for word in ("j", "J", "ja", "JA", "da", "Sí", "YES"):
            assert _answer(monkeypatch, word, default=False) is True, (lang, word)
        assert _answer(monkeypatch, "jaja", default=False) is False                       # se parece, pero no es un sí


def test_la_letra_que_muestra_el_instalador_para_el_si_es_una_que_entiende():
    """«S/n» promete que la primera letra es un sí: tiene que estar en la lista de lo que se entiende."""
    understood = idioma.lectura_todos("setup_wizard.si")
    for shown in (texto("setup_wizard.ui.yes.s_n"), texto("setup_wizard.ui.yes.s_n_2")):
        yes, _, no = shown.partition("/")
        assert yes.lower() in understood and no.lower() not in understood, shown
    assert set(understood) >= {"s", "si", "sí", "y", "yes"}                  # lo que entendía la 1.7.0 se sigue entendiendo


# ------------------------------------------------------------------ 8.3 · los cambios para el brief siguiente (R2)
def test_los_cambios_para_el_brief_siguiente_se_guardan_con_la_clave_del_campo(tmp_path, monkeypatch, capsys, idioma_falso):
    root = _init(tmp_path / "p", "--objective", GOAL, "--route", "evoluciona")
    _adopt(root)
    noted = {"objective": [GOAL, "vender mas"]}
    proyecto_en(root, "zz")      # se anota con el instalador en otro idioma
    capsys.readouterr()
    assert run_cli(root, "init", "--force", "--yes", "--objective", "vender mas") == 0
    assert f"⟦objetivo⟧: {GOAL} → vender mas" in capsys.readouterr().out                 # el rótulo es de quien lo mira
    assert _setup(root)["pending_changes"] == noted                                      # la clave, no «⟦objetivo⟧»
    proyecto_en(root, "es")
    assert run_cli(root, "init", "--force", "--yes") == 0                                # y se lee en español
    assert f"objetivo: {GOAL} → vender mas" in capsys.readouterr().out
    assert _setup(root)["pending_changes"] == noted
    sm = StateMachine(root)
    sm.state.update(phase="preflight", cycle=2)     # al preparar el brief siguiente, `resume` lo recuerda
    sm.save()
    assert resume_view(StateMachine(root))["setup_changes"] == noted
    assert f"objetivo: {GOAL} → vender mas" in _resume(root)
    idioma.usar("zz")
    assert f"⟦objetivo⟧: {GOAL} → vender mas" in _resume(root)


def test_lo_que_la_1_7_guardo_con_rotulos_en_espanol_se_sigue_leyendo(tmp_path, monkeypatch, capsys, idioma_falso):
    root = _init(tmp_path / "p", "--objective", GOAL, "--route", "evoluciona")
    _adopt(root)
    assert run_cli(root, "init", "--force", "--yes", "--route", "rebuild", "--objective", "vender mas", "--level", "detallado") == 0
    by_key = {"route": ["evoluciona", "rebuild"], "objective": [GOAL, "vender mas"], "sample": [20, 40]}
    assert _setup(root)["pending_changes"] == by_key
    # así lo dejaba la 1.7.0: con el rótulo que se mostraba en español
    old = {"camino": by_key["route"], "objetivo": by_key["objective"], "muestra de Los Fiscales": by_key["sample"]}
    (root / ENCORE_DIR / "setup.json").write_text(json.dumps({**_setup(root), "pending_changes": old}), encoding="utf-8")
    for lang in ("es", "zz"):                       # con cualquier idioma activo
        idioma.usar(lang)
        assert sw.noted_changes(_setup(root)) == by_key
        assert resume_view(StateMachine(root))["setup_changes"] == by_key
    proyecto_en(root, "zz")
    capsys.readouterr()
    assert run_cli(root, "init", "--force", "--yes") == 0                  # nadie pide nada: lo anotado sigue en pie
    out = capsys.readouterr().out
    assert "⟦camino⟧: evoluciona → rebuild" in out and f"⟦objetivo⟧: {GOAL} → vender mas" in out
    assert "⟦muestra de Los Fiscales⟧: 20 → 40" in out
    assert _setup(root)["pending_changes"] == by_key                       # y queda guardado con la clave
    idioma.usar("es")
    sm = StateMachine(root)
    sm.state.update(phase="preflight", cycle=2)
    sm.save()
    assert f"camino: evoluciona → rebuild · objetivo: {GOAL} → vender mas · muestra de Los Fiscales: 20 → 40" in _resume(root)


# ------------------------------------------------------------------ 8.3 · la cabecera de contexto.md (R1)
@pytest.mark.parametrize("wrote, updates", [("es", "zz"), ("zz", "es")])
def test_la_cabecera_del_contexto_se_reconoce_aunque_se_escribio_en_otro_idioma(tmp_path, idioma_falso, wrote, updates):
    path = tmp_path / "inputs" / "contexto.md"
    before = {"project": "demo", "route": "shift", "system": "ventas", "scope": ["pagos", "caja"],
              "company": {"name": "Acme", "industry": "retail", "country": "Chile"}, "objective_hint": GOAL}
    after = {**before, "objective_hint": "vender mas"}
    idioma.usar(wrote)
    assert sw.write_context(path, before, {}) == "guardado"
    path.write_text(path.read_text(encoding="utf-8") + "\nNota de la persona: revisar el cierre de caja.\n", encoding="utf-8")
    idioma.usar(updates)
    assert sw.write_context(path, after, before) == "guardado"               # antes: «editado», y no se ponía al día
    text = path.read_text(encoding="utf-8")
    assert text.startswith(sw._context_head(after)) and GOAL not in text
    assert "Nota de la persona: revisar el cierre de caja." in text          # lo que agregó la persona no se toca
    assert sw.write_context(path, after, before) == "igual"
    # la cabecera que la persona cambió a mano se sigue respetando
    path.write_text(text.replace("Acme", "Acme S.A."), encoding="utf-8")
    assert sw.write_context(path, {**after, "system": "bodega"}, after) == "editado"


# ------------------------------------------------------------------ 8.3 · la ruta dañada (R3)
def test_el_instalador_avisa_de_la_ruta_danada_en_cualquier_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    root = _init(tmp_path / "p")
    (root / cp.ASSISTED_REL).write_text("{esto no es json", encoding="utf-8")
    for lang, mark in (("es", ""), ("zz", "⟦")):
        proyecto_en(root, lang)
        capsys.readouterr()
        assert run_cli(root, "init", "--force", "--yes") == 0
        out = capsys.readouterr().out
        from encorelab import assisted
        line = assisted.resume_info(root, StateMachine(root).state)["lines"][0]
        assert line.startswith(mark) and f"   ! {line}" in out, lang       # antes solo salía si la etiqueta decía «dañada»


# ------------------------------------------------------------------ 8.3 · la etapa: clave guardada y nombre visible (R2)
def test_la_etapa_se_guarda_con_su_clave_y_se_muestra_con_su_nombre(tmp_path, monkeypatch, capsys, idioma_falso):
    _zz_textos("routes", {"stage_name.forja": "Schmiede", "stage_name.giro": "Wende"})
    _project(tmp_path, "etapa", "ronda", ["reconocimiento", "excavacion"])
    proyecto_en(tmp_path, "zz")
    out = _advance(tmp_path, monkeypatch, capsys)                          # cierra la Forja y sigue el Giro
    assert "Schmiede" in out and "Wende" in out and "Forja" not in out.replace("/encoreforge", "")
    # lo guardado no cambia con el idioma: lo leen el hook y las versiones anteriores
    saved = cards.load(tmp_path)
    assert saved[-1]["stage"] == "Forja" and saved[-1]["next"]["stage"] == "Giro"
    sm = StateMachine(tmp_path)
    assert resume_view(sm)["stage"] == "Giro" and sm.status()["stage"] == "Giro"
    assert cp.stage_of("ronda") == "Forja" and list(cp.STAGES)[:3] == ["Preflight", "Idea", "Forja"]
    assert routes.STAGE_NAME["Forja"] == "Schmiede" and routes.stage_name("Forja") == "Schmiede"
    assert "Wende" in _resume(tmp_path)                                    # la regla de la etapa nombra la de ahora
    capsys.readouterr()
    assert run_cli(tmp_path, "recap", "--json") == 0
    assert [c["stage"] for c in json.loads(capsys.readouterr().out)["cards"]] == ["Forja"]
    # en español se ve como siempre
    proyecto_en(tmp_path, "es")
    assert run_cli(tmp_path, "recap", "--stage", "Forja") == 0
    assert "Etapa cerrada · Forja (/encoreforge)" in capsys.readouterr().out
    assert routes.STAGE_NAME == {k: k for k in (*cp.STAGES, "Encore")}


def test_recap_acepta_la_etapa_por_su_clave_o_por_su_nombre_en_cualquier_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    _zz_textos("routes", {"stage_name.forja": "Schmiede", "stage_name.obra": "Werk"})
    _project(tmp_path, "etapa", "ronda", ["reconocimiento", "excavacion"])
    _advance(tmp_path, monkeypatch, capsys)
    for lang in ("es", "zz"):
        proyecto_en(tmp_path, lang)
        for said in ("Forja", "forja", "Schmiede", "SCHMIEDE"):
            capsys.readouterr()
            assert run_cli(tmp_path, "recap", "--stage", said) == 0, (lang, said)
            assert "/encoreforge" in capsys.readouterr().out
    assert routes.stage_key("werk") == "Obra" and routes.stage_key("Obra") == "Obra" and routes.stage_key("") is None
    capsys.readouterr()
    assert run_cli(tmp_path, "recap", "--stage", "nada") == 2              # con zz activo: la lista trae sus nombres
    err = capsys.readouterr().err
    assert "Schmiede" in err and "Werk" in err and "'nada'" in err


def test_el_cierre_de_etapa_le_dice_al_agente_el_nombre_de_la_etapa_en_su_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    _zz_textos("routes", {"stage_name.forja": "Schmiede", "stage_name.giro": "Wende"})
    _project(tmp_path, "paso", "ronda", ["reconocimiento", "excavacion"])
    proyecto_en(tmp_path, "zz")
    out = " ".join(_advance(tmp_path, monkeypatch, capsys).split())
    assert "⟦Etapa Schmiede cerrada." in out and "Wende (/encoreshift)" in out
    idioma.usar("es")                                                      # un proyecto nuevo nace en el idioma del proceso
    other = tmp_path / "otro"
    other.mkdir()
    _project(other, "paso", "ronda", ["reconocimiento", "excavacion"])
    out = " ".join(_advance(other, monkeypatch, capsys).split())
    assert "Etapa Forja cerrada. Detente aquí" in out and "pide confirmación para seguir con Giro (/encoreshift)" in out


# ------------------------------------------------------------------ 8.3 · la fila «Datos» (R3)
def test_la_fila_de_la_base_de_datos_se_descarta_por_su_codigo_y_no_por_su_rotulo(tmp_path, monkeypatch, capsys, idioma_falso):
    for lang, label in (("es", "Datos"), ("zz", "⟦Datos⟧")):
        root = tmp_path / lang
        root.mkdir()
        _project(root, "etapa", "ronda", ["revision"], route="forge")
        (root / ENCORE_DIR / "db-legacy.json").write_text(json.dumps({"tables": [{"name": "ventas"}], "findings": []}),
                                                          encoding="utf-8")
        proyecto_en(root, lang)
        out = _advance(root, monkeypatch, capsys)                           # la ruta forge termina ahí: etapa y ciclo
        stage, cycle = out[:out.index("Ciclo 1")], out[out.index("Ciclo 1"):]
        assert re.search(r"^%s\s" % re.escape(label), stage, re.M), lang    # la tarjeta de la etapa la trae
        assert label not in cycle, lang                                     # la del ciclo no la repite, en ningún idioma
    assert [f[0] for f in cards._stage_facts(root, StateMachine(root).state, "Forja", cards.load(root))] == ["datos"]


# ------------------------------------------------------------------ 8.3 · los alias ya escritos (R3)
def test_el_alias_se_saca_de_la_fase_al_mostrar_y_no_de_lo_que_quedo_escrito(tmp_path, monkeypatch, capsys, idioma_falso):
    _project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    _advance(tmp_path, monkeypatch, capsys)                                 # se guarda con EncoreLab en español
    saved = cards.load(tmp_path)[-1]
    assert (saved["alias"], saved["next"]["alias"]) == ("El Viejo", "El Sabueso")
    assert "next_alias" in _json(tmp_path / ENCORE_DIR / "resume.json")
    proyecto_en(tmp_path, "zz")
    capsys.readouterr()
    assert run_cli(tmp_path, "recap") == 0
    card = capsys.readouterr().out
    assert "⟦El Viejo⟧ (encore-archaeologist)" in card and "⟦El Sabueso⟧ (encore-detective)" in card
    assert " El Viejo " not in card and " El Sabueso " not in card
    assert run_cli(tmp_path, "recap", "--json") == 0
    shown = json.loads(capsys.readouterr().out)["cards"][-1]
    assert (shown["alias"], shown["next"]["alias"], shown["phase"]) == ("⟦El Viejo⟧", "⟦El Sabueso⟧", "excavacion")
    assert _json(tmp_path / ENCORE_DIR / "resume.json")["next_alias"] == "El Sabueso"
    assert resume_view(StateMachine(tmp_path))["last"]["next_alias"] == "⟦El Sabueso⟧"
    assert cards.load(tmp_path)[-1] == saved                                # el archivo queda como estaba
    idioma.usar("es")
    # un registro de una fase que ya no existe conserva el alias que traía
    assert cards.shown({"phase": "fase-vieja", "alias": "El Antiguo", "next": {"phase": None, "alias": None}})["alias"] == "El Antiguo"
    assert cards.shown(saved) == saved


# ------------------------------------------------------------------ 8.5 · el nombre corto del modo (R6)
def test_el_nombre_corto_del_modo_es_un_texto_y_no_un_corte_en_los_dos_puntos(tmp_path, monkeypatch, capsys, idioma_falso):
    assert {m: cli.MODE_LABEL[m].partition(":")[0] for m in cli.MODE_LABEL} == cli.MODE_SHORT     # en español, lo mismo
    _zz_textos("cli", {"mode_label.etapa": "jede Etappe läuft allein und ohne Fragen", "mode_short.etapa": "Etappe allein"})
    _init(tmp_path / "p")
    proyecto_en(tmp_path / "p", "zz")
    capsys.readouterr()
    assert run_cli(tmp_path / "p", "mode", "etapa", "--by", "human") == 0
    assert "jede Etappe läuft allein und ohne Fragen" in capsys.readouterr().out
    log = (tmp_path / "p" / "_encore_sdd" / "memoria" / "bitacora.md").read_text(encoding="utf-8")
    assert "⟦modo cambiado a Etappe allein⟧" in log and "jede Etappe" not in log


def test_el_modo_al_empezar_una_frase_es_un_texto_y_no_un_corte_por_posicion(idioma_falso):
    assert machine.MODE_TITLE == {"paso": "Paso a paso", "etapa": "Etapa autónoma", "piloto": "Piloto automático"}
    assert machine.MODE_TITLE == {m: name[3:].capitalize() for m, name in machine.MODE_NAME.items()}   # lo que se veía
    idioma.usar("zz")
    assert machine.MODE_TITLE["piloto"] == "⟦Piloto automático⟧"            # entero, sin perder letras del principio
    assert machine.MODE_NAME["piloto"][3:].capitalize() != machine.MODE_TITLE["piloto"]


# ------------------------------------------------------------------ 8.5 · los signos de pregunta (R6)
def test_los_signos_de_pregunta_de_una_decision_los_pone_el_texto_de_cada_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    _zz_textos("cli", {"cmd_decide.pregunta_y_eleccion": "      Q: {question}? => {chosen}"})
    root = _init(tmp_path / "p")
    dc.add(root, "¿Qué motor de base conviene?", "PostgreSQL", "es lo que mejor sirve al objetivo", impact="alto")
    capsys.readouterr()
    assert run_cli(root, "decide", "list") == 0
    assert "      ¿Qué motor de base conviene? → PostgreSQL" in capsys.readouterr().out
    proyecto_en(root, "zz")
    assert run_cli(root, "decide", "list") == 0
    out = capsys.readouterr().out
    assert "      Q: Qué motor de base conviene? => PostgreSQL" in out and "¿" not in out


def test_la_opcion_de_init_va_dentro_de_la_frase_y_no_pegada_al_final(tmp_path, monkeypatch, capsys, idioma_falso):
    _zz_textos("cli", {"cmd_mode.este_proyecto_aun_no_tiene": "Run `encorelab init --yes{opcion}` first."})
    for value, flag in (("piloto", " --autopilot"), ("etapa", " --mode etapa"), ("paso", "")):
        monkeypatch.delenv("ENCORELAB_LANG", raising=False)
        capsys.readouterr()
        assert run_cli(tmp_path, "mode", value) == 1
        assert capsys.readouterr().out == f"Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init --yes{flag}\n"
        monkeypatch.setenv("ENCORELAB_LANG", "zz")
        assert run_cli(tmp_path, "mode", value) == 1
        assert capsys.readouterr().out == f"Run `encorelab init --yes{flag}` first.\n"


# ------------------------------------------------------------------ 8.5 · el ancho de las columnas
def test_el_ancho_de_una_columna_es_el_de_siempre_o_el_del_texto_mas_largo():
    assert routes.fit(12, ["Etapa", "Decisiones"]) == 12                    # en español nada se mueve
    assert routes.fit(12, ["Entscheidungen"]) == 16 and routes.fit(10, ["Entscheidungen"], 0) == 14
    assert routes.fit(12, []) == 12


def test_las_tarjetas_no_pegan_la_etiqueta_con_el_texto_en_otro_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    _project(tmp_path, "etapa", "revision", ["reconocimiento", "excavacion"])
    proyecto_en(tmp_path, "zz")
    phase = _advance(tmp_path, monkeypatch, capsys)                         # fase cerrada, a mitad de etapa
    stage = _advance(tmp_path, monkeypatch, capsys)                         # etapa cerrada
    capsys.readouterr()
    assert run_cli(tmp_path, "recap", "--cycle") == 0
    cycle = capsys.readouterr().out
    for name, card in (("fase", phase), ("etapa", stage), ("ciclo", cycle)):
        assert "⟦Decisiones⟧  " in card, name                              # 12 letras no cabían en una columna de 12
        assert _pegados(card) == [], name
    head = next(line for line in cycle.splitlines() if "⟦Fases⟧" in line)
    assert re.search(r"⟦Etapa⟧ +⟦Fases⟧ +⟦Duración⟧ +⟦Decis\.⟧ +\S", head)
    row = next(line for line in cycle.splitlines() if line.startswith("⟦Forja⟧"))
    head = head[1:]                                                        # la marca con que empieza el texto de los títulos
    assert [row.index(x) for x in (" 2 ", "⟦menos")] == [head.index("⟦Fases⟧") - 1, head.index("⟦Duración⟧")]   # cada dato bajo su título
    assert max(len(line) for line in cycle.splitlines()) <= cards.WIDTH


def test_las_rutas_no_pegan_las_columnas_en_otro_idioma(tmp_path, capsys, idioma_falso):
    _zz_textos("routes", {"stage_name.preflight": "Vorbereitung und Auftrag"})
    idioma.usar("zz")
    one = routes.render_route("rebuild")
    index = routes.render_index("rebuild")
    plan = "\n".join(routes.plan_lines("rebuild", mode="paso"))
    for name, text in (("ruta", one), ("índice", index), ("plan", plan)):
        assert _pegados(text) == [], name
    assert re.search(r"Vorbereitung und Auftrag +/encorelab", one)          # un nombre largo empuja su columna
    starts = {line.index("/encore") for line in one.splitlines() if re.match(r"\s+\d\. ", line)}
    assert len(starts) == 1                                                 # y los comandos siguen alineados


def test_resume_no_pega_el_alias_con_el_comando_en_otro_idioma(tmp_path, idioma_falso):
    _zz_textos("state_machine", {"phases.construccion.alias": "Der Technische Meister der neuen Fassung"})
    sm = _project(tmp_path, "etapa", "excavacion", ["reconocimiento"])
    idioma.usar("zz")
    text = render_resume(resume_view(sm))
    line = next(x for x in text.splitlines() if "Der Technische Meister" in x)
    assert re.search(r"\(encore-[a-z-]+\) +/encorebuild$", line), line       # 44 columnas no alcanzaban
    steps = [x for x in text.splitlines() if re.search(r"\) +/encore", x)]
    assert len({x.rindex(" /encore") for x in steps}) == 1                  # todos los comandos en la misma columna


def test_el_recuadro_del_resumen_del_instalador_mantiene_su_ancho(idioma_falso):
    rows = (("Proyecto", "demo"), ("Secundario", "ninguno"), ("Camino", "x" * 90))
    box = sw.summary_box(sw.UI(False), rows)
    assert box[0] == " ┌─ RESUMEN " + "─" * 64 + "┐"                         # en español, el de siempre
    assert box[1] == " │ " + f"{'Proyecto':<11} {'demo':<61}" + "│" and box[3] == " │ Camino      " + "x" * 60 + " │"
    idioma.usar("zz")
    long = (("⟦Zweites Modell⟧", "⟦keines⟧"), ("⟦Weg⟧", "y" * 90))
    box = sw.summary_box(sw.UI(False), long)
    assert {len(line) for line in box} == {77}                              # el borde derecho no se mueve
    assert box[0].startswith(texto("setup_wizard.run_wizard.resumen")) and box[0].endswith("─┐")
    assert " │ ⟦Zweites Modell⟧  ⟦keines⟧ " in box[1] and " │ ⟦Weg⟧             yyy" in box[2] and box[2].endswith("y │")


def test_el_instalador_muestra_el_recuadro_y_propone_el_pais_de_cada_idioma(tmp_path, monkeypatch, capsys, entrevista, idioma_falso):
    """8.6: el país que se propone es un dato de cada idioma (``lectura/setup_wizard.json``), no un texto que se traduce."""
    _zz_lectura("setup_wizard", {"si": ["j"], "pais_propuesto": ""})
    rc, asked = entrevista(tmp_path / "es", "--idea", "agenda de horas")
    out = capsys.readouterr().out
    assert rc == 0 and any("País" in q and "[Chile]" in q for q in asked)
    assert _setup(tmp_path / "es")["company"]["country"] == "Chile"         # en español, como siempre
    assert " ┌─ RESUMEN " + "─" * 64 + "┐" in out and " │ Proyecto    es" + " " * 59 + "│" in out
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    rc, asked = entrevista(tmp_path / "zz", "--idea", "agenda de horas")
    out = capsys.readouterr().out
    country = next(q for q in asked if "⟦País⟧" in q)
    assert rc == 0 and "Chile" not in country and "[" not in country        # este idioma no propone ninguno
    assert _setup(tmp_path / "zz")["company"]["country"] == ""
    lines = out.splitlines()
    top, bottom = next(i for i, x in enumerate(lines) if "RESUMEN" in x), next(i for i, x in enumerate(lines) if x.startswith(" └"))
    box = lines[top:bottom + 1]
    assert len(box) == 10 and {len(line) for line in box} == {77}, box      # ocho filas entre los dos bordes
    assert " │ ⟦Secundario⟧  ⟦ninguno⟧" in out
    _zz_lectura("setup_wizard", {"pais_propuesto": "Schweiz"})
    rc, asked = entrevista(tmp_path / "zz2", "--idea", "agenda de horas")
    assert rc == 0 and _setup(tmp_path / "zz2")["company"]["country"] == "Schweiz"


# ------------------------------------------------------------------ 8.5 · los números
def test_los_numeros_de_las_tarjetas_siguen_al_idioma(idioma_falso):
    assert cards._tokens(1_250_000) == "1,2 millones de tokens" and cards._pct(0.85) == "85 %"     # en español, como siempre
    assert cards._measure(3.77) == "3.77" and cards._measure("+21.5") == "+21.5"
    _zz_lectura("cards", {"numeros": {"decimal": ".", "decimal_medidas": ",", "por_ciento": "{n}%"}})
    idioma.usar("zz")
    assert cards._tokens(1_250_000) == "⟦1.2 millones de tokens⟧" and cards._pct(0.85) == "85%"
    assert cards._measure(3.77) == "3,77" and cards._measure("+21.5") == "+21,5"
    _zz_lectura("cards", {})                         # lo que un idioma no trae, del español
    assert cards._tokens(1_250_000) == "⟦1,2 millones de tokens⟧" and cards._pct(0.85) == "85 %"


def test_los_numeros_de_la_tabla_de_uso_siguen_al_idioma(idioma_falso):
    usage = {"phases": [{"phase": "excavacion", "agent": "encore-archaeologist", "seconds": 90, "engine_calls": 2,
                         "engine_tokens": 1234567, "claude_in": 0, "claude_out": 0, "claude_cache": 0}],
             "total": {"seconds": 90, "engine_calls": 2, "engine_tokens": 1234567, "claude_in": 0, "claude_out": 0,
                       "claude_cache": 0}, "claude_included": False}
    table = telemetry.render_table(usage)
    assert "1.5 min" in table and "1.234.567" in table                      # en español, como siempre
    _zz_lectura("telemetry", {"numeros": {"miles": ",", "decimal": ","}})
    idioma.usar("zz")
    table = telemetry.render_table(usage)
    assert "1,5 min" in table and "1,234,567" in table and "1.234.567" not in table


def test_la_guia_del_producto_se_reconoce_con_el_nombre_de_cualquier_idioma(tmp_path, idioma_falso):
    _zz_lectura("cards", {"guias": ["LIESMICH.md"]})
    sm = _project(tmp_path, "etapa", "entrega", ["construccion", "control"], route="nuevo")
    (tmp_path / "_encore_next").mkdir()
    assert "pídeselo a /encorebuild" in cards._run_text(tmp_path, sm.state, [])
    (tmp_path / "_encore_next" / "LIESMICH.md").write_text("# So startet man es\n", encoding="utf-8")
    text = cards._run_text(tmp_path, sm.state, [])                          # con EncoreLab en español
    assert "_encore_next/LIESMICH.md" in text and "pídeselo" not in text
    (tmp_path / "_encore_next" / "README.md").write_text("# Cómo se ejecuta\n", encoding="utf-8")
    assert "_encore_next/README.md" in cards._run_text(tmp_path, sm.state, [])                     # el de siempre va primero


# ------------------------------------------------------------------ 8.6 · la revisión de descripciones (R1)
def _agent(folder, name, description):
    skill = folder / "core" / "prueba" / name / "SKILL.md"
    (skill.parent / "agents").mkdir(parents=True)
    skill.write_text(f"---\nname: {name}\ndescription: {description}\n"
                     "disable-model-invocation: true\nencorelab:\n  role: specialist\n  invocation: user\n---\n\n"
                     f"# {name}\n", encoding="utf-8")
    (skill.parent / "agents" / "openai.yaml").write_text("policy:\n  allow_implicit_invocation: false\n", encoding="utf-8")


def test_el_doctor_reconoce_una_lista_de_gatillos_en_espanol_portugues_ingles_y_otro_idioma(tmp_path, idioma_falso):
    _zz_lectura("agents_registry", {"gatillos": ["Benutze es, wenn der Nutzer schreibt"]})
    con_tabla = {idioma_falso, "es"}
    for codigo in ("en", "pt"):                      # cada idioma trae las suyas, en su propia carpeta
        tabla = idioma._PAQUETE / codigo / "lectura" / "agents_registry.json"
        if tabla.is_file():
            (idioma.RAIZ / codigo / "mensajes").mkdir(parents=True)
            (idioma.RAIZ / codigo / "lectura").mkdir()
            (idioma.RAIZ / codigo / "lectura" / tabla.name).write_bytes(tabla.read_bytes())
            con_tabla.add(codigo)
    idioma.recargar()
    said = {"limpio": "Revisa la paridad entre el sistema original y la versión nueva.",
            "clean": "Reviews parity between the original system and the new version.",
            "es": 'Use cuando el usuario escriba "revisa la paridad".',
            "pt": 'Use com "revisar paridade" ou "comparar versões".',
            "en": 'Use when the user types "check parity" or "compare versions".',
            "en2": 'Checks parity. Trigger with "parity" or "compare".',
            "zz": "Benutze es, wenn der Nutzer schreibt: Parität prüfen."}
    for name, description in said.items():
        _agent(tmp_path / "agentes", f"encore-{name}", description)
    for lang in ("es", "zz"):
        idioma.usar(lang)
        errors = Registry(tmp_path / "agentes").doctor()
        flagged = sorted(n for n in said if any(f"encore-{n}:" in e or f"encore-{n} " in e or e.rstrip("⟧").endswith(f"encore-{n}")
                                                for e in errors))
        assert flagged == [n for n in ("en", "en2", "es", "pt", "zz") if n[:2] in con_tabla], (lang, errors)
    idioma.usar("es")
    assert Registry(sw.AGENTS_ROOT).doctor() == []                          # el catálogo de verdad sigue limpio


# ------------------------------------------------------------------ lo nuevo de idioma.py
def test_en_cada_idioma_arma_lo_mismo_con_los_textos_de_cada_uno(idioma_falso):
    build = lambda: texto("setup_wizard.brief_fields.route") + " · " + texto("setup_wizard.brief_fields.idea")
    assert idioma.en_cada_idioma(build) == ("camino · idea", "⟦camino⟧ · ⟦idea⟧")        # el español primero
    assert idioma.en_cada_idioma(lambda: "igual en todos") == ("igual en todos",)        # sin repetir
    idioma.usar("zz")
    assert idioma.en_cada_idioma(build) == ("camino · idea", "⟦camino⟧ · ⟦idea⟧") and idioma.activo() == "zz"
    with pytest.raises(ZeroDivisionError):
        idioma.en_cada_idioma(lambda: 1 / 0)
    assert idioma.activo() == "zz" and texto("setup_wizard.brief_fields.route") == "⟦camino⟧"       # deja el idioma como estaba


# ------------------------------------------------------------------ las comillas de una cita las pone el texto
def test_las_comillas_de_lo_que_quedo_abierto_las_pone_el_texto_de_cada_idioma(idioma_falso):
    card = {"open_questions": ["quién aprueba los descuentos", "otra"], "risks": ["el respaldo es manual"]}
    assert cards._open_text([card]) == "2 preguntas abiertas · 1 riesgo · «quién aprueba los descuentos»"     # como siempre
    assert cards._open_text([{}]) == "nada quedó abierto"
    _zz_textos("cards", {"open_text.el_primero": ", zuerst „{first}“"})
    idioma.usar("zz")
    assert cards._open_text([card]) == "2 ⟦preguntas abiertas⟧ · 1 ⟦riesgo⟧, zuerst „quién aprueba los descuentos“"


# ------------------------------------------------------------------ lo que `upgrade` lee de otro proceso
_RENOVADO = {"targets": [
    {"dir": "/casa/.claude/skills", "installed": ["encorelab"], "updated": [], "retired": ["encorenew"], "stale": [],
     "error": None, "kept": [], "why": {}},
    {"dir": "/casa/.agents/skills", "installed": [], "updated": [], "retired": [], "stale": [],
     "error": "sin permiso", "kept": [], "why": {}},
    {"dir": "/casa/.otra/skills", "installed": [], "updated": [], "retired": [], "stale": [],
     "error": None, "kept": ["encoreforge"], "why": {"encoreforge": "enlace"}},
]}


def test_upgrade_recoge_los_avisos_de_la_version_nueva_en_cualquier_idioma(monkeypatch, idioma_falso):
    """R5: ``upgrade`` corre un comando de la versión recién instalada y se queda con las líneas que empiezan con
    «encorelab:». Ese comienzo lo escribe el código y no el texto: lo que se traduce es lo que sigue."""
    from types import SimpleNamespace

    from encorelab import __version__, global_setup as gs, upgrade as up

    assert gs.refresh_notice(_RENOVADO) == [                        # en español se ve lo mismo que en 1.7.0
        f"encorelab: comandos de usuario actualizados a la versión {__version__}",
        "encorelab: /encorenew ahora se llama /encoreidea: quité el anterior",
        "encorelab: no pude renovar los comandos de usuario en /casa/.agents/skills: sin permiso",
        "encorelab: no renové encoreforge en /casa/.otra/skills porque no están como EncoreLab los dejó (los modificaste,"
        " o no son suyos); siguen en su versión anterior. Son enlaces a otra carpeta: actualízala ahí, o usa"
        " `encorelab setup --force` (quita el enlace, no la carpeta).",
    ]
    idioma.usar("zz")
    notes = gs.refresh_notice(_RENOVADO)
    assert len(notes) == 4 and all(n.startswith("encorelab: ⟦") for n in notes), notes
    said = "\n".join(["Agentes instalados:", *notes, "  ⟦encorelab: esto no es un aviso⟧"]) + "\n"
    monkeypatch.setattr(up.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="", stderr=said))
    assert up._refresh_doors() == notes                             # ninguno se pierde por venir en otro idioma
