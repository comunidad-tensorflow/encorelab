"""Un valor guardado se muestra con su nombre en el idioma activo, y el español se ve como siempre.

Lo que se guarda es la clave (``alto``, ``excavacion``, ``inconclusa``). Lo que ve la persona es el nombre visible. Hay
una prueba por cada lugar donde salía español dentro de una pantalla en inglés o portugués, y al final un recorrido por
todo el programa que falla si vuelve a pasar.
"""
from __future__ import annotations

import json
import re

import pytest

from encorelab import assisted, cards, cli, db, decisions, hypothesis, idioma, routes, security
from encorelab.parity.runner import render_parity_report
from encorelab.render.markdown import render_inventory
from encorelab.state.machine import PHASES, StateMachine
from tests import recorrido18 as recorrido
from tests import test_medida17
from tests.conftest import idioma_de_prueba, run_cli

LANGS = ("es", "en", "pt")


@pytest.fixture
def proyecto(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "qq", "--route", "rebuild") == 0
    return legacy


def _fase(root, phase):
    p = root / ".encorelab" / "state.json"
    st = json.loads(p.read_text(encoding="utf-8"))
    st["phase"] = phase
    p.write_text(json.dumps(st), encoding="utf-8")


def _vista(capsys, root, *args) -> str:
    capsys.readouterr()
    try:
        run_cli(root, *args)
    except SystemExit:
        pass
    got = capsys.readouterr()
    return got.out + got.err


def _usar(monkeypatch, lang):
    monkeypatch.setenv("ENCORELAB_LANG", lang)
    idioma.usar(lang)


# ------------------------------------------------------------------ los nombres
NOMBRES = [(routes.phase_name, tuple(PHASES)), (decisions.impact_name, decisions.IMPACTS),
           (hypothesis.status_name, ("abierta", "confirmada", "refutada", "inconclusa", "descartada")),
           (security.severity_name, ("critica", "alta", "media", "baja")),
           (db.family_name, tuple(sorted({e[0] if isinstance(e, tuple) else e for e in db.FAMILY_NAME})))]


@pytest.mark.parametrize("nombre, claves", NOMBRES, ids=lambda x: getattr(x, "__name__", None))
def test_en_espanol_el_nombre_es_la_clave_y_en_los_demas_tiene_el_suyo(nombre, claves):
    assert [nombre(k) for k in claves] == list(claves)
    for lang in ("en", "pt"):
        idioma.usar(lang)
        names = [nombre(k) for k in claves]
        assert all(names) and len(set(names)) == len(names) and names != list(claves)
        assert nombre("qq-zz") == "qq-zz" and nombre(None) is None and nombre(3) == 3        # lo desconocido, tal cual


# ------------------------------------------------------------------ 1. impacto de una decisión
PREGUNTA = "¿Qq zz qq zz qq zz?"


def _decidir(root, impact="alto"):
    return decisions.add(root, PREGUNTA, "Qq", "qq zz qq zz qq zz qq", impact=impact)


@pytest.mark.parametrize("lang, sale, log", [("es", "impacto alto", "alto"), ("en", "impact: high", "high"), ("pt", "impacto médio", "médio")])
def test_1_el_impacto_se_muestra_en_el_idioma_y_se_guarda_la_clave(proyecto, capsys, monkeypatch, lang, sale, log):
    _usar(monkeypatch, lang)
    key = "medio" if lang == "pt" else "alto"
    said = _vista(capsys, proyecto, "decide", "add", "--question", PREGUNTA, "--chosen", "Qq", "--why", "qq zz qq zz qq zz",
                  "--impact", key)
    assert log in said and (lang == "es" or not re.search(rf"\b{key}\b", said))
    listed = _vista(capsys, proyecto, "decide", "list")
    assert sale in listed
    report = decisions.report_path(proyecto).read_text(encoding="utf-8")
    assert f"| {log} |" in report
    book = (proyecto / "_encore_sdd" / "memoria" / "bitacora.md").read_text(encoding="utf-8")
    assert log in book.lower()
    assert decisions.load(proyecto)[0]["impact"] == key


@pytest.mark.parametrize("escribe", LANGS)
@pytest.mark.parametrize("lee", LANGS)
def test_1_el_informe_de_un_idioma_se_lee_en_cualquier_otro(proyecto, escribe, lee):
    """Ida y vuelta: los títulos llevan la fase y el impacto traducidos, y la respuesta de la persona no se pierde."""
    _fase(proyecto, "datos-objetivo")
    idioma.usar(escribe)
    for impact in decisions.IMPACTS:
        _decidir(proyecto, impact)
    p = decisions.report_path(proyecto)
    text = p.read_text(encoding="utf-8")
    assert all(f"| {decisions.impact_name(i)} |" in text for i in decisions.IMPACTS) and routes.phase_name("datos-objetivo") in text
    lines, now = [], None
    answer = idioma.texto("decisions.render.tu_respuesta", written="")
    for line in text.splitlines():
        now = line.split()[1] if line.startswith("### ") else now
        lines.append(line.rstrip() + {"D-001": " ok", "D-002": " Zz qq"}.get(now, "") if line.strip() == answer.strip() else line)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    idioma.usar(lee)
    assert decisions.file_answers(proyecto) == {"D-001": "ok", "D-002": "Zz qq"}
    _decidir(proyecto)                                                  # se vuelve a escribir, ahora en el otro idioma
    assert decisions.file_answers(proyecto) == {"D-001": "ok", "D-002": "Zz qq"}
    decisions.review_file(proyecto)
    assert [d["status"] for d in decisions.load(proyecto)] == ["confirmada", "cambiada", "pendiente", "pendiente"]
    assert [d["impact"] for d in decisions.load(proyecto)] == [*decisions.IMPACTS, "alto"]
    assert {d["phase"] for d in decisions.load(proyecto)} == {"datos-objetivo"}


# ------------------------------------------------------------------ 2. estado de una hipótesis
@pytest.mark.parametrize("lang, abierta, retirada", [("es", "inconclusa", "descartada"), ("en", "inconclusive", "withdrawn"),
                                                     ("pt", "inconclusiva", "retirada")])
def test_2_el_estado_de_una_hipotesis(proyecto, capsys, monkeypatch, lang, abierta, retirada):
    _usar(monkeypatch, lang)
    hypothesis.add(proyecto, "qq zz", "zz qq", "quality.cc_per_function", "<=", "-30%")
    hypothesis.add(proyecto, "qq zz", "zz qq", "manual")
    assert abierta in _vista(capsys, proyecto, "hypothesis", "check")
    assert retirada in _vista(capsys, proyecto, "hypothesis", "close", "H-002", "--result", "descartada", "--note", "Qq zz qq zz",
                              "--by", "human")
    table = (proyecto / "_encore_sdd" / "hipotesis.md").read_text(encoding="utf-8")
    assert f"| {abierta}: " in table and f"| {retirada}: " in table
    assert [h["status"] for h in hypothesis.load(proyecto)] == ["inconclusa", "descartada"]
    hypothesis.carry_over(proyecto, 1)
    learned = (proyecto / "_encore_sdd" / "memoria" / "aprendizajes.md").read_text(encoding="utf-8")
    assert abierta in learned
    if lang == "en":
        assert not re.search("inconclusa|descartada", table + learned)


# ------------------------------------------------------------------ 3. estado de la ruta a la medida
@pytest.mark.parametrize("lang, name", [("es", "entrevista"), ("en", "interview"), ("pt", "entrevista")])
def test_3_el_estado_de_la_ruta_a_la_medida(tmp_path, capsys, monkeypatch, lang, name):
    _usar(monkeypatch, lang)
    test_medida17.project(tmp_path)
    _vista(capsys, tmp_path, "medida", "next")
    _vista(capsys, tmp_path, "medida", "answer", "objetivo", "Qq zz qq")
    assert f"({name})" in _vista(capsys, tmp_path, "rutas")
    assert cli.ROUTE_STATUS["en-curso"] == {"es": "en-curso", "en": "in progress", "pt": "em andamento"}[lang]


# ------------------------------------------------------------------ 4. severidad
@pytest.mark.parametrize("lang, alta", [("es", "alta"), ("en", "high"), ("pt", "alta")])
def test_4_la_severidad_en_db_y_security(proyecto, capsys, monkeypatch, lang, alta):
    (proyecto / "migrations" / "009.sql").write_text(recorrido.SQL, encoding="utf-8")
    (proyecto / "src" / "k.js").write_text('const password = "qqzzqqzz1";\n', encoding="utf-8")
    _usar(monkeypatch, lang)
    media = {"es": "media", "en": "medium", "pt": "média"}[lang]
    for command, name in (("db", media), ("security", alta)):
        said = _vista(capsys, proyecto, command)
        assert re.search(rf"\[{name} *\]", said)
        assert len({line.index("]") for line in said.splitlines() if re.match(r"\s+\[", line)}) == 1       # columna pareja
    for f, name in (("datos/esquema-detectado.md", media), ("seguridad/escaneo-legado.md", alta)):
        assert re.search(rf"\| {name}\b", (proyecto / "_encore_sdd" / f).read_text(encoding="utf-8"))
    saved = json.loads((proyecto / ".encorelab" / "security-legacy.json").read_text(encoding="utf-8"))
    assert '"alta"' in json.dumps(saved)


# ------------------------------------------------------------------ 5. fases
@pytest.mark.parametrize("lang, name", [("es", "excavacion"), ("en", "excavation"), ("pt", "escavação")])
def test_5_las_fases_en_tarjetas_memoria_y_rutas(proyecto, capsys, monkeypatch, lang, name):
    _fase(proyecto, "excavacion")
    _usar(monkeypatch, lang)
    st = StateMachine(proyecto).state
    card = {"phase": "excavacion", "agent": "encore-archaeologist", "stage": "forge", "position": [2, 7], "cycle": 1,
            "route": "rebuild", "next": {"phase": "interpretacion", "agent": "encore-detective", "stage": "forge"}}
    said = {"tarjeta": cards.render_phase(card), "resume": _vista(capsys, proyecto, "resume"), "rutas": _vista(capsys, proyecto, "rutas", "rebuild")}
    assert all(name in text for text in said.values()), said
    assert routes.phase_name("interpretacion") in said["tarjeta"]
    if lang != "es":
        assert not re.search(r"\b(excavacion|interpretacion|reconocimiento|generacion)\b", " ".join(said.values()))
    assert routes.phase_name("diseno*") == {"es": "diseno*", "en": "design*", "pt": "design*"}[lang]
    assert st["phase"] == "excavacion"


# ------------------------------------------------------------------ 6. otros valores
def test_6_la_familia_del_motor_de_base_de_datos(proyecto, capsys, monkeypatch):
    """La pantalla de `db` y su informe decían «relacional» en cualquier idioma."""
    for lang, name in (("es", "relacional"), ("en", "relational"), ("pt", "relacional")):
        _usar(monkeypatch, lang)
        assert f"({name})" in _vista(capsys, proyecto, "db")
        assert f"| {name} |" in (proyecto / "_encore_sdd" / "datos" / "esquema-detectado.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ 7. la ayuda
def test_7_la_ayuda_principal(tmp_path, capsys, monkeypatch):
    said = {}
    for lang in LANGS:
        _usar(monkeypatch, lang)
        said[lang] = _vista(capsys, tmp_path, "--help")
    commands = {k: re.findall(r"^ *encorelab ([\w-]+)", v, re.M) for k, v in said.items()}
    assert len(commands["es"]) > 10 and commands["es"] == commands["en"] == commands["pt"]
    for lang in ("en", "pt"):
        ours, base = said[lang].split("positional arguments")[0].split("options:")[0], said["es"]
        prose = [x for x in ours.splitlines() if re.search(r"\s{2,}\S", x.strip()) and " | " not in x]    # «claims   add | list»: comandos
        assert prose and not [x for x in prose if x in base.splitlines()]


# ------------------------------------------------------------------ 8. comillas
@pytest.mark.parametrize("lang, a, b", [("es", "«", "»"), ("en", '"', '"'), ("pt", "“", "”")])
def test_8_las_comillas_son_las_del_idioma(lang, a, b):
    idioma.usar(lang)
    for said in (assisted.same_offer("Qq zz"), assisted._event_words({"type": "left", "reason": "Qq zz", "by": "persona"}),
                 decisions._contradicts({"D-001": "Qq zz"})):
        assert f"{a}Qq zz{b}" in said
        assert lang == "es" or "«" not in said


# ------------------------------------------------------------------ 9. tokens
@pytest.mark.parametrize("lang, point, want", [
    ("es", ",", ["1 token", "999 tokens", "12 mil tokens", "1,2 millones de tokens", "2,0 millones de tokens"]),
    ("en", ".", ["1 token", "999 tokens", "12K tokens", "1.2M tokens", "2.0M tokens"]),
    ("pt", ",", ["1 token", "999 tokens", "12 mil tokens", "1,2 milhão de tokens", "2,0 milhões de tokens"])])
def test_9_los_tokens(monkeypatch, lang, point, want):
    idioma.usar(lang)
    monkeypatch.setattr(cards, "_decimal", lambda n: n.replace(".", point))      # el signo decimal sale de otra tabla (`lectura/`)
    assert [cards._tokens(n) for n in (1, 999, 12_000, 1_200_000, 1_960_000)] == want
    assert cards._tokens(0) == "" and cards._tokens(None) == ""


# ------------------------------------------------------------------ 10. listas
@pytest.mark.parametrize("lang, two, three, either", [("es", "a y b", "a, b y c", "a, b o c"),
                                                      ("en", "a and b", "a, b, and c", "a, b, or c"), ("pt", "a e b", "a, b e c", "a, b ou c")])
def test_10_la_lista_de_dos_y_la_de_tres(lang, two, three, either):
    idioma.usar(lang)
    assert (assisted._and(["a", "b"]), assisted._and("abc"), assisted._or("abc")) == (two, three, either)
    assert assisted._and(["a"]) == assisted._or(["a"]) == "a"


# ------------------------------------------------------------------ 11. uno y varios
@pytest.mark.parametrize("lang, one, many", [("es", "1 hallazgo", "2 hallazgos"), ("en", "1 finding", "2 findings"),
                                             ("pt", "1 achado", "2 achados")])
def test_11_un_hallazgo_y_varios(lang, one, many, proyecto, capsys, monkeypatch):
    _usar(monkeypatch, lang)
    src = proyecto / "_encore_next" / "src"
    src.mkdir(parents=True)
    (src / "a.js").write_text('const password = "qqzzqqzz1";\n', encoding="utf-8")
    assert re.search(rf"\b{one}\b(?!s)", _vista(capsys, proyecto, "security", "--target"))
    assert f"**{one}**" in security.render(security.run(proyecto, "target"))
    (src / "b.js").write_text('const password = "qqzzqqzz2";\n', encoding="utf-8")
    assert many in _vista(capsys, proyecto, "security", "--target")


@pytest.mark.parametrize("lang, file, module", [("es", "1 archivo ", "1 manifiesto "), ("en", "1 file ", "1 manifest "),
                                                ("pt", "1 arquivo ", "1 manifesto ")])
def test_11_facts_y_paridad_con_uno(lang, file, module, tmp_path, capsys, monkeypatch):
    _usar(monkeypatch, lang)
    (tmp_path / "package.json").write_text('{"name": "qq"}', encoding="utf-8")
    said = _vista(capsys, tmp_path, "facts")
    assert file in said and module in said
    report = {"ok": True, "passed": 1, "scenarios": 1, "sides_run": ["legacy"], "sides_skipped": {}, "results": [], "ran_at": ""}
    text = render_parity_report(report, tmp_path / "paridad.md").read_text(encoding="utf-8")
    assert re.search(r"1/1 (escenario|scenario|cenário)\b", text)


# ------------------------------------------------------------------ 12. dos fallas que también se veían en español
@pytest.mark.parametrize("lang", LANGS)
def test_12a_el_inventario_dice_que_no_hay_puntos_de_entrada(tmp_path, capsys, lang, monkeypatch):
    _usar(monkeypatch, lang)
    (tmp_path / "qq.sql").write_text("SELECT 1;\n", encoding="utf-8")
    _vista(capsys, tmp_path, "facts")
    facts = json.loads((tmp_path / ".encorelab" / "facts.json").read_text(encoding="utf-8"))
    assert facts["entry_points"] == []
    lines = render_inventory(tmp_path / "out", facts).read_text(encoding="utf-8").splitlines()
    at = lines.index(idioma.texto("render_markdown.render_inventory.puntos_de_entrada"))
    assert lines[at + 2] == idioma.texto("render_markdown.render_inventory.ninguno_detectado")


def _ruta(excluir=()):
    answers = {"objetivo": "Qq zz", "tienes": "sistema-aqui", "necesitas": "seguridad", "resultado": "informe",
               "extras": ["base-de-datos"], "excluir": list(excluir)}
    return {"interview": {"answers": [{"id": k, "value": v, "source": "persona"} for k, v in answers.items()]}}


def test_12b_esto_entendi_no_nombra_la_base_de_datos_que_la_persona_quito(monkeypatch):
    monkeypatch.setattr(assisted, "preview", lambda route: {"kind": "informe"})
    monkeypatch.setattr(assisted, "chosen_criterion", lambda route, applies=False: None)
    monkeypatch.setattr(assisted, "TIENES_WORDS", {"sistema-aqui": "qq"})
    assert "y además la base de datos" in " ".join(assisted._understood_lines(_ruta()))
    assert "base de datos" not in " ".join(assisted._understood_lines(_ruta(["encore-dba"])))


# ------------------------------------------------------------------ 13. el ejemplo del error de ENCORELAB_REVIEW_ENGINES
@pytest.mark.parametrize("lang, sample", [("es", "--opcion"), ("en", "--option"), ("pt", "--opcao")])
def test_13_el_ejemplo_de_la_opcion_va_en_el_idioma(lang, sample):
    idioma.usar(lang)
    said = idioma.texto("review.run_engine.review_engines_debe_ser_una", engine="qq")
    assert sample in said and (lang == "es" or "opcion" not in said)


# ------------------------------------------------------------------ el programa entero
HUECO = re.compile(r"(\{\w+\})")


def _borrar(text: str) -> str:
    """El mismo texto con cada letra cambiada por «ж», sin tocar los datos: una palabra que se lee no salió de aquí."""
    return "".join(p if HUECO.fullmatch(p) else re.sub(r"[^\W\d_]", "ж", p) for p in HUECO.split(text))


# Lo que sí puede verse tal cual: comandos, rutas de archivo, nombres de agente, columnas y las filas de valores que
# la persona escribe («VALORES: 1 = si · 2 = no»)
CODIGO = re.compile(r"`[^`]*`|<!--.*?-->|\bencorelab [a-z].*|\S*[/\\]\S*|\S+\.(?:md|json|js|sql|yaml|toml|db)\b|\bencore-\w[\w-]*|^\W*[\w-]+: .*\b[\w-]+ = .*$"
                    r"|^✓ [\w-]+: |\b\w+(?:_\w+)+\b|\b[DSCH]-[\w.-]+|^- .* `[^`]*` _\w+_$", re.M)
# Datos que ponen los ayudantes de test_medida17, que escriben en español, y los nombres de las columnas del proyecto
DATOS = re.compile(r"Trabajo de .* hecho y entregado en esta etapa\.|sí, sigo|es lo que pide el encargo|^# Entrega de .*", re.M)
# Las plantillas largas no se borran en el idioma de prueba, y la entrega de la revisión trae un ejemplo de JSON con claves
SALTAR = ("brief", "review", "doctor", "facts", "_encore_sdd/inventory.md", "_encore_sdd/datos/")
NO_ES_TEXTO = set("""qq zz encore encorelab forge rebuild nuevo mejora evoluciona shift evolve medida demo claude code
    users orders user float total price password email money sensitive text int serial role status notes numeric mermaid erdiagram
    postgresql open none files modules quitar por definir etapas seguidas nada""".split())


def _claves() -> set[str]:
    return {*PHASES, *decisions.IMPACTS, *security.SEVERITY_NAME, *hypothesis.STATUS_NAME, *cli.ROUTE_STATUS, *db.FAMILY_NAME}


def _recorrer(tmp_path, capsys, monkeypatch, routes_=4):
    seen = recorrido.ciclo(tmp_path, capsys, monkeypatch)
    tailored = [("a", "seguridad", None, False), ("b", "arreglar", "cambios", False), ("c", "ordenar", "cambios", False),
                ("d", "entender", None, True)]
    for name, need, kind, leave in tailored[:routes_]:
        seen += recorrido.medida(tmp_path, capsys, name, need, kind, leave)
    assert len(seen) > 200
    return [(command, CODIGO.sub(" ", DATOS.sub(" ", text))) for command, text in seen if not command.startswith(SALTAR)]


def test_ninguna_pantalla_trae_palabras_que_no_salgan_de_los_archivos_de_mensajes(tmp_path, capsys, monkeypatch):
    """Con un idioma que no se puede leer, cualquier palabra que se lea la puso el código."""
    before = idioma.RAIZ
    idioma.RAIZ = idioma_de_prueba(tmp_path / "idiomas", cambiar=_borrar)
    idioma.recargar()
    _usar(monkeypatch, "zz")
    try:
        seen = _recorrer(tmp_path, capsys, monkeypatch)
    finally:
        idioma.usar(idioma.BASE)
        idioma.RAIZ = before
        idioma.recargar()
    # el nombre de cada pregunta de la entrevista es un código: la persona lo escribe en `encorelab medida answer`
    asked = {w for command, _ in seen if command.startswith("medida answer ") for w in command.split()[2].split("-")}
    found = {}
    for command, text in seen:
        for line in text.splitlines():
            for word in re.findall(r"[^\W\d_ж]{3,}", line):
                if word.lower() not in NO_ES_TEXTO | asked:
                    found.setdefault(word, (command, line))
    assert not found, sorted(found)


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_ninguna_pantalla_trae_una_clave_en_espanol(tmp_path, capsys, monkeypatch, lang):
    keys = _claves()
    _usar(monkeypatch, lang)
    names = {*routes.PHASE_NAME.values(), *decisions.IMPACT_NAME.values(), *security.SEVERITY_NAME.values(),
             *hypothesis.STATUS_NAME.values(), *cli.ROUTE_STATUS.values(), *db.FAMILY_NAME.values()}
    spanish = keys - {w for name in names for w in name.split()} - {"init", "control", "documental"}    # se escriben igual
    assert {"excavacion", "reconocimiento", "inconclusa", "critica", "medio"} <= spanish
    rx = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, spanish), key=len, reverse=True)) + r")(?![\w-])", re.I)
    found = [(command, line) for command, text in _recorrer(tmp_path, capsys, monkeypatch, 2) for line in text.splitlines()
             if rx.search(line)]
    assert not found
