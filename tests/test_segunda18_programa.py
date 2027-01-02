"""Los arreglos del programa que pidió la segunda entrega de los tres idiomas (1.8.0).

Un paquete exportado no deja un proyecto en un idioma con los agentes de otro; el bloqueo y el programa entienden los
mismos nombres de idioma, también con la tilde como carácter aparte; un número larguísimo en un menú no es un error de
Python; y las preguntas de sí o no entienden los sí y los no de los tres idiomas.
"""
from __future__ import annotations

import ast
import builtins
import json
import re
import shutil
import unicodedata
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, cli, decisions, idioma, routes
from encorelab import setup_wizard as sw
from encorelab.agents import installer
from encorelab.hooks import check_policy as cp
from tests.conftest import publicar, publicar_en, run_cli
from tests.test_elegir18_cambiar import correr, foto
from tests.test_elegir18_kernel import (MARCA, anotado, casa, dos, estado, exportado, persona, preparar,  # noqa: F401
                                        solo_zz, tres, zz_con_agentes)
from tests.test_elegir18_exportar import _escribe, _motivo, _suelto

TRES = ("es", "en", "pt")


# ------------------------------------------------------------------ 1 · `init` dentro de un paquete exportado
def test_init_en_un_paquete_se_detiene_si_la_variable_pide_otro_idioma(exportado, tmp_path):
    """Dejaba el proyecto en español con los agentes de «zz». Ahora da el mismo error que ``--lang``."""
    root = tmp_path / "p"
    root.mkdir()
    con_opcion = exportado(root, "init", "--yes", "--lang", "es", lang="zz")
    assert con_opcion.returncode == 2 and "trae los agentes solo en zz, no en Español. No cambié nada." in con_opcion.stderr
    for argv in (("init", "--yes"), ("init", "--yes", "--force"), ("init", "--bare"), ("init", "--yes", "--nested")):
        r = exportado(root, *argv, lang="es")
        assert (r.returncode, r.stdout, r.stderr) == (2, con_opcion.stdout, con_opcion.stderr), argv
        assert foto(root, casa()) == {}, argv
    # solo `init`: los demás comandos siguen, y los que no preparan nada no tienen por qué detenerse
    for argv in (("rutas",), ("agents", "list"), ("resume",), ("lang",)):
        r = exportado(root, *argv, lang="es")
        assert r.returncode == 0 and "trae los agentes solo en" not in r.stderr, (argv, r.stderr)
    # en el idioma del paquete prepara el proyecto como siempre
    assert exportado(root, "init", "--yes", "--primary", "claude", "--secondary", "none", lang="zz").returncode == 0
    assert estado(root)["lang"] == "zz" == anotado(root)["lang"]


@pytest.mark.parametrize("variable", ["klingon", "", "fr_FR.UTF-8"])
def test_init_en_un_paquete_usa_el_idioma_del_paquete_si_nadie_eligio(exportado, tmp_path, variable):
    """Una variable que no es un idioma no cuenta. Quedaba el español: ``init`` dejaba ``state.json`` en español, no ponía
    los agentes y aun así decía «No cambié nada»."""
    root = tmp_path / "p"
    root.mkdir()
    r = exportado(root, "init", "--yes", "--primary", "claude", "--secondary", "none", lang=variable)
    assert r.returncode == 0 and r.stderr == "", (r.stdout, r.stderr)
    assert estado(root)["lang"] == "zz" == anotado(root)["lang"]
    assert MARCA in (root / ".claude/skills/encorelab/SKILL.md").read_text(encoding="utf-8")
    bare = tmp_path / "bare"
    bare.mkdir()
    assert exportado(bare, "init", "--bare", lang=variable).returncode == 0 and estado(bare)["lang"] == "zz"


def test_init_en_un_paquete_no_pregunta_el_idioma(solo_zz, persona, monkeypatch, tmp_path, capsys):
    """Trae un solo idioma: elegir otro en la pregunta era un error, y nadie tendría por qué verla."""
    persona()
    monkeypatch.setattr("encorelab.setup_wizard.ask_language", lambda *a: pytest.fail("preguntó el idioma"))
    run_cli(tmp_path, "init", "--objective", "una agenda para mi negocio")
    assert estado(tmp_path)["lang"] == "zz", capsys.readouterr().out


def test_init_en_un_proyecto_ya_preparado_no_mira_la_variable(exportado, tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    assert exportado(root, "init", "--yes", "--primary", "claude", "--secondary", "none", lang="zz").returncode == 0
    for argv, sale in ((("init", "--yes"), 1), (("init", "--yes", "--force"), 0)):      # sin --force: «ya está preparado»
        r = exportado(root, *argv, lang="es")
        assert r.returncode == sale and "trae los agentes solo en" not in r.stderr, (argv, r.stdout, r.stderr)
    assert estado(root)["lang"] == "zz" == anotado(root)["lang"]


def test_init_en_un_paquete_tampoco_toma_otro_idioma_del_computador(solo_zz, monkeypatch, capsys, tmp_path):
    """El lanzador siempre deja la variable puesta; si alguien corre el programa sin él, decide el computador."""
    idioma.guardar_computador("es")
    rc, out, err = correr(capsys, tmp_path, "init", "--yes")
    assert rc == 2 and out == "" and "trae los agentes solo en zz, no en Español" in err
    assert not (tmp_path / ENCORE_DIR).exists()


# ------------------------------------------------------------------ 2 · un proyecto sin agentes y un paquete en otro idioma
def test_un_paquete_no_pone_sus_agentes_en_un_proyecto_sin_agentes_que_esta_en_otro_idioma(exportado, tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    assert run_cli(root, "init", "--bare") == 0                              # en español, con el EncoreLab instalado
    assert estado(root)["lang"] == "es" and not (root / installer.MANIFEST).exists()
    antes = foto(root, casa())
    for argv in (("agents", "install", "--engine", "claude-code"), ("agents", "install", "--engine", "codex"),
                 ("init", "--yes", "--force")):
        r = exportado(root, *argv)
        assert r.returncode == 1 and "Traceback" not in r.stderr, (argv, r.stdout, r.stderr)
        assert "este proyecto está en Español" in r.stderr and "quedarían en un idioma que no es el del proyecto" in r.stderr
        assert "No cambié nada." in r.stderr and "`encorelab lang zz --project-only`" in r.stderr
        assert foto(root, casa()) == antes, argv
    # lo que no copia agentes sigue igual, y la salida que dice el mensaje sirve
    assert exportado(root, "init", "--bare", "--force").returncode == 0 and estado(root)["lang"] == "es"
    assert exportado(root, "update").returncode == 0 and not (root / ".claude").exists()
    assert exportado(root, "lang", "zz", "--project-only").returncode == 0
    assert exportado(root, "agents", "install", "--engine", "claude-code").returncode == 0
    assert estado(root)["lang"] == "zz" == anotado(root)["lang"]
    assert MARCA in (root / ".claude/skills/encorelab/SKILL.md").read_text(encoding="utf-8")


def test_sin_agentes_tampoco_se_mira_lo_que_eligio_la_persona_ni_el_paquete_sin_catalogo(solo_zz, monkeypatch, tmp_path):
    (tmp_path / "p" / ENCORE_DIR).mkdir(parents=True)
    root = tmp_path / "p"
    (root / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": "es"}), encoding="utf-8")
    assert "quedarían en un idioma" in installer.catalogue_problem(root, solo_zz)
    shutil.copytree(solo_zz, tmp_path / "agentes")                           # `--agents-root`: la carpeta la eligió la persona
    assert installer.catalogue_problem(root, tmp_path / "agentes") is None
    (root / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": "zz"}), encoding="utf-8")
    assert installer.catalogue_problem(root, solo_zz) is None
    # el paquete para claude.ai no trae agentes que copiar: prepara el proyecto sin ellos, esté en el idioma que esté
    (root / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": "es"}), encoding="utf-8")
    shutil.rmtree(solo_zz)
    monkeypatch.setattr(installer, "_kernel_only", lambda: True)
    monkeypatch.setattr(installer, "PACKAGE_SKILLS", solo_zz)
    monkeypatch.setattr(idioma, "del_paquete", lambda: "zz")
    assert idioma.no_viaja("es") and installer.catalogue_problem(root, solo_zz) is None


# ------------------------------------------------------------------ 3 y 4 · el nombre del idioma, en el programa y en el bloqueo
FORMAS = ("English", "ENGLISH", " english ", "inglés", "Ingles", "inglês", "eng", "en-US", "en_GB.UTF-8@euro", "español", "ESPAÑOL",
          "espanol", "castellano", "Spanish", "espanhol", "es_CL.UTF-8", "es-419", "português", "Português", "portugués",
          "portugues", "Portuguese", "pt-BR", "pt_BR", "PTBR", "pt br", "brasileiro", "Português (Brasil)", "brazilian",
          "klingon", "", "  ", "-", "fr", "espa", "portu", "english please", "no")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def test_el_bloqueo_lleva_la_misma_lista_de_nombres_y_no_importa_nada_del_paquete():
    assert cp.LANG_NAMES == idioma.ALIAS and set(cp.LANG_NAMES.values()) == set(cp.LANGS)
    arbol = ast.parse(Path(cp.__file__).read_text(encoding="utf-8"))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            assert nodo.level == 0 and nodo.module.split(".")[0] != "encorelab"
        if isinstance(nodo, ast.Import):
            assert not any(x.name.split(".")[0] == "encorelab" for x in nodo.names)


@pytest.mark.parametrize("publicados", [("es",), ("es", "en"), TRES])
def test_el_bloqueo_y_el_programa_entienden_lo_mismo(monkeypatch, publicados):
    publicar(monkeypatch, *publicados)
    for forma in FORMAS + tuple(idioma.ALIAS):
        for escrito in (forma, _nfd(forma), forma.upper()):
            assert cp._lang_code(escrito) == idioma.publicado(escrito), (publicados, escrito)
    for raro in (None, 3, ["en"], {"lang": "en"}, True):
        assert cp._lang_code(raro) is None and idioma.publicado(raro) is None


@pytest.mark.parametrize("escrito, codigo", [("English", "en"), ("português", "pt"), (_nfd("português"), "pt"), (_nfd("inglés"), "en"),
                                             (_nfd("Español"), "es"), ("Brasileiro", "pt")])
def test_el_bloqueo_suelto_habla_el_idioma_escrito_con_su_nombre(tmp_path, monkeypatch, escrito, codigo):
    """Corre como queda en un proyecto: un solo archivo, en un proceso aparte y sin el paquete."""
    suelto = tmp_path / "suelto" / "check_policy.py"
    suelto.parent.mkdir()
    shutil.copyfile(cp.__file__, suelto)
    publicar_en(suelto.parent, "en", "pt")
    nuevo, preparado = tmp_path / "n", tmp_path / "p"
    (nuevo / ENCORE_DIR).mkdir(parents=True)                                # la carpeta existe; el proyecto no está preparado
    (preparado / ENCORE_DIR).mkdir(parents=True)
    (preparado / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": escrito}), encoding="utf-8")
    dice = cp.say(codigo, "no_config", shown="src/a.js", config=cp.CONFIG_REL)
    assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(nuevo)}, ENCORELAB_LANG=escrito)) == dice
    assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(preparado)})) == dice
    hogar = tmp_path / "hogar"
    (hogar / ".encorelab").mkdir(parents=True)
    (hogar / ".encorelab" / "lang").write_text(escrito + "\n", encoding="utf-8")
    assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(nuevo)}, ENCORELAB_HOME=str(hogar))) == dice


def test_la_tilde_como_caracter_aparte_vale_en_todo_lo_que_lee_el_programa(tres, monkeypatch, tmp_path, capsys):
    """Un archivo o un texto pegado desde macOS puede traer «inglés» con la tilde suelta: es el mismo nombre."""
    assert _nfd("inglés") != "inglés"
    for nombre, codigo in (("inglés", "en"), ("español", "es"), ("português", "pt"), ("portugués", "pt"), ("inglês", "en")):
        suelta = _nfd(nombre)
        assert idioma.normalizar(suelta) == idioma.conocido(suelta) == idioma.publicado(suelta) == codigo
        monkeypatch.setenv("ENCORELAB_LANG", suelta)
        assert idioma.decidir("computador") == (codigo, "variable") == (cp.hook_lang(tmp_path), "variable")
        monkeypatch.delenv("ENCORELAB_LANG")
        archivo = idioma.archivo_computador()
        archivo.parent.mkdir(exist_ok=True)
        archivo.write_text(suelta + "\n", encoding="utf-8")
        assert idioma.del_computador() == codigo == cp.hook_lang(tmp_path)
        archivo.unlink()
    rc, out, _ = correr(capsys, tmp_path, "setup", "--engine", "claude", "--lang", _nfd("português"))
    assert rc == 0 and idioma.del_computador() == "pt"


# ------------------------------------------------------------------ 5 · un número larguísimo en un menú
LARGOS = ("9" * 5000, "1" * 4301, "0" * 5000 + "9", "1000", "99", "0", "-1", "²", "1.0")


def _responde(monkeypatch, *respuestas: str) -> list[str]:
    """Deja esas respuestas en la entrada, en orden. Devuelve la lista donde quedan las preguntas hechas."""
    preguntas, faltan = [], list(respuestas)

    def entrada(prompt=""):
        preguntas.append(prompt)
        if not faltan:
            raise EOFError
        return faltan.pop(0)
    monkeypatch.setattr("builtins.input", entrada)
    return preguntas


def test_un_numero_larguisimo_en_un_menu_se_pregunta_de_nuevo(monkeypatch, capsys):
    """Python no convierte un número de más de 4.300 cifras: ``int`` lanza ValueError y el asistente se caía."""
    opciones = [("a", "una"), ("b", "dos"), ("c", "tres")]
    for largo in LARGOS:
        preguntas = _responde(monkeypatch, largo, "2")
        assert sw.UI(False).choose("¿Cuál?", opciones) == "b" and len(preguntas) == 2, largo[:10]
        assert "elige un número entre 1 y 3" in capsys.readouterr().out
    for vale, sale in (("1", "a"), ("3", "c"), ("002", "b"), ("0" * 5000 + "3", "c"), ("٢", "b"), ("", "a")):
        _responde(monkeypatch, vale)
        assert sw.UI(False).choose("¿Cuál?", opciones) == sale, vale[:10]


def test_un_numero_larguisimo_en_la_pregunta_del_idioma_se_pregunta_de_nuevo(tres, monkeypatch):
    for largo in LARGOS:
        preguntas = _responde(monkeypatch, largo, "3")
        assert sw.ask_language(sw.UI(False)) == "pt" and len(preguntas) == 2, largo[:10]
        preguntas = _responde(monkeypatch, largo, largo, largo, "3")
        assert sw.ask_language(sw.UI(False)) == "es" and len(preguntas) == 3, largo[:10]


# ------------------------------------------------------------------ 6 · las preguntas [S/n]
SI = ("s", "S", "si", "sí", "Sí.", "y", "Y.", "yes", "yes.", "Yes!", "sim", "Sim.", "ok", "OK", "Ok.", "okay", "vale", "Vale!", "dale",
      "de acuerdo", "claro", "claro que sí", "sí, gracias", "ya", "yep", "sure", "of course", "go ahead", "yes, please", "pode",
      "pode sim", "beleza", "com certeza", "sim, por favor", "👍", "no hay problema", "no problem", unicodedata.normalize("NFD", "sí"))
NO = ("n", "N", "no", "No.", "NO", "nope", "não", "Não.", "nao", "no, gracias", "No gracias", "no, thanks", "não, obrigado", "no, no",
      "don't", "of course not", "incorrecto", "cancelar", "Cancelar.", "cancel", "salir", "sair", "quit", "stop", unicodedata.normalize("NFD", "não"))
NO_SE_SABE = ("x", "q", "1", "0", "nein", "quizás", "maybe", "talvez", "no sé", "not sure", "não sei", "¿sí?", "ok?", "sí y no",
              "not bad", "no está mal", "sí, pero sin Claude", "después", "...", "S/n", "n/a", "gracias",
              "don't stop", "no canceles", "para mañana")


@pytest.mark.parametrize("activo", TRES)
def test_las_preguntas_de_si_o_no_entienden_los_tres_idiomas(monkeypatch, capsys, activo):
    idioma.usar(activo)
    ui = sw.UI(False)
    for lista, sale in ((SI, True), (NO, False)):
        for dicho in lista:
            for marcado in (True, False):
                preguntas = _responde(monkeypatch, dicho)
                assert ui.yes("¿Seguimos?", marcado) is sale and len(preguntas) == 1, (activo, dicho, marcado)
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("activo, otra_vez, sigue", [
    ("es", "no te entendí: responde sí o no", "no te entendí: sigo con la opción marcada"),
    ("en", "that was not clear: answer yes or no", "that was not clear: going on with the default option"),
    ("pt", "não entendi: responda sim ou não", "não entendi: sigo com a opção marcada")])
def test_lo_que_no_se_entiende_se_pregunta_de_nuevo_y_a_la_tercera_queda_lo_marcado(monkeypatch, capsys, activo, otra_vez, sigue):
    """«ok», «vale» y cualquier otra palabra se leían como un no, también con el sí marcado."""
    idioma.usar(activo)
    ui = sw.UI(False)
    for dicho in NO_SE_SABE:
        for marcado in (True, False):
            preguntas = _responde(monkeypatch, dicho, dicho, dicho, "no" if marcado else "sí")
            assert ui.yes("¿Seguimos?", marcado) is marcado and len(preguntas) == 3, (dicho, marcado)
            assert len(set(preguntas)) == 1                                  # la misma pregunta, con lo marcado a la vista
            out = capsys.readouterr().out
            assert out.count(otra_vez) == 2 and out.count(sigue) == 1, (dicho, out)
            preguntas = _responde(monkeypatch, dicho, "no" if marcado else "sí")
            assert ui.yes("¿Seguimos?", marcado) is (not marcado) and len(preguntas) == 2, dicho
            capsys.readouterr()
    for marcado in (True, False):                                            # Enter, y nadie que pueda responder
        preguntas = _responde(monkeypatch, "")
        assert ui.yes("¿Seguimos?", marcado) is marcado and len(preguntas) == 1
        preguntas = _responde(monkeypatch)
        assert ui.yes("¿Seguimos?", marcado) is marcado and len(preguntas) == 1
        _responde(monkeypatch, "x", "")
        assert ui.yes("¿Seguimos?", marcado) is marcado
    assert sigue not in capsys.readouterr().out


def test_el_si_y_el_no_salen_de_las_listas_que_ya_habia(monkeypatch):
    """Una sola lectura: las de las respuestas al piloto (``decisions``) y los sí propios de estas preguntas."""
    for codigo in TRES:
        for clave, sale in (("decisions.ok", True), ("decisions.si", True), ("decisions.no", False)):
            for palabra in idioma.lectura(clave, codigo):
                assert decisions.yes_no(palabra) is sale, (codigo, clave, palabra)
        for palabra in idioma.lectura("setup_wizard.si", codigo):
            assert decisions.yes_no(palabra, idioma.lectura_todos("setup_wizard.si")) is True, (codigo, palabra)


def test_init_entiende_vale_y_un_no_con_cortesia(persona, monkeypatch, tmp_path, capsys):
    """De punta a punta: «no, gracias» al final no escribe nada, y «vale» instala."""
    persona()
    contesta = builtins.input
    for nombre, dicho, sale in (("no", "no, gracias", False), ("si", "vale", True)):
        root = tmp_path / nombre
        root.mkdir()
        vistas = []

        def entrada(prompt="", dicho=dicho):
            vistas.append(prompt)
            return dicho if "¿Instalar con esta configuración?" in prompt else contesta(prompt)
        monkeypatch.setattr("builtins.input", entrada)
        run_cli(root, "init", "--objective", "una agenda para mi negocio")
        assert sum("¿Instalar con esta configuración?" in x for x in vistas) == 1
        assert (root / ENCORE_DIR / "state.json").exists() is sale, capsys.readouterr().out


# ------------------------------------------------------------------ 10 · el consejo de la ruta rebuild
def test_el_consejo_de_detenerse_en_arquitectura_va_en_su_idioma(monkeypatch, tmp_path, capsys):
    """Decía `/encoreauto hasta arquitectura` también en inglés y en portugués."""
    publicar(monkeypatch, "en", "pt")
    consejos = {"es": "`/encoreauto hasta arquitectura`", "en": "`/encoreauto until architecture`", "pt": "`/encoreauto até arquitetura`"}
    for codigo in TRES:
        monkeypatch.setenv("ENCORELAB_LANG", codigo)
        assert run_cli(tmp_path, "rutas", "rebuild") == 0
        out = capsys.readouterr().out
        assert [c for c in TRES if consejos[c] in out] == [codigo]
        # la fase se llama igual que en el resto del programa, con minúscula y sin artículo
        fase = consejos[codigo].strip("`").rsplit(" ", 1)[1]
        assert idioma.en_idioma(codigo, lambda: routes.phase_name("arquitectura")).lower() == fase


# ------------------------------------------------------------------ 11 · los números con decimales
FLOJO = "def a(x):\n    if x:\n        return 1\n    for i in x:\n        if i:\n            return i\n\n\ndef b():\n    return 2\n"
MEJOR = "def a(x):\n    if x:\n        return 1\n\n\ndef b():\n    return 2\n\n\ndef c():\n    return 3\n"


def _numeros(root, codigo, capsys):
    """Lo que muestran y guardan `quality`, `hypothesis`, `metrics` y `facts` en ese idioma: (texto, datos)."""
    (root / "src").mkdir(parents=True)
    (root / "src" / "a.py").write_text(FLOJO, encoding="utf-8")
    (root / "src" / "z.py").write_text("x = 1\n", encoding="utf-8")
    (root / "src" / "w.py").write_text("y = 1\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_a.py").write_text("def test_a():\n    assert True\n", encoding="utf-8")

    def ver(*argv):
        assert run_cli(root, *argv) == 0, argv
        return capsys.readouterr().out
    ver("init", "--bare", "--project", "qq", "--route", "rebuild", "--lang", codigo)
    ver("facts")
    dicho = [ver("quality")]                                   # solo el legado
    (root / "_encore_next").mkdir()
    (root / "_encore_next" / "a.py").write_text(MEJOR, encoding="utf-8")
    dicho.append(ver("quality"))                               # antes y después
    ver("hypothesis", "add", "--si", "qq 1 zz", "--entonces", "zz 2 qq", "--metric", "quality.cc_per_function", "--op", "<=", "--target", "-10%")
    ver("hypothesis", "add", "--si", "qq 1 zz", "--entonces", "zz 2 qq", "--metric", "quality.cc_per_function", "--op", "<=", "--target", "1.5")
    dicho.append(ver("hypothesis", "check"))
    for i, nivel in enumerate(("confirmed", "inferred", "inferred")):
        ver("claims", "add", "--agent", "encore-archaeologist", "--unit", "src", "--kind", "business_rule", "--confidence", nivel,
            "--statement", f"Qq zz qq zz numero {i}", "--evidence", "src/a.py:1-3", *(("--evidence", "src/z.py:1-1") if i else ()), "--stamp")
    ver("verify")
    dicho.append(ver("metrics"))
    ver("render")
    sdd, enc = root / "_encore_sdd", root / ENCORE_DIR
    for informe in ("quality-report.md", "hipotesis.md", "confidence-report.md", "inventory.md"):
        dicho.append((sdd / informe).read_text(encoding="utf-8"))
    datos = {n: json.loads((enc / n).read_text(encoding="utf-8")) for n in ("quality.json", "metrics.json", "hypotheses.json")}
    datos["metrics.json"].pop("usage", None)
    return "\n".join(dicho), datos


def test_los_decimales_van_con_coma_en_portugues_y_el_espanol_no_cambia(monkeypatch, tmp_path, capsys):
    publicar(monkeypatch, "en", "pt")
    dicho, datos = {}, {}
    for codigo in TRES:
        dicho[codigo], datos[codigo] = _numeros(tmp_path / codigo, codigo, capsys)
    # en español y en inglés, con punto, como en la 1.7
    decimales = {c: re.findall(r"(?<![\w.,-])[+-]?\d+[.,]\d+(?![\w.,]*\.[a-z])", dicho[c]) for c in TRES}
    assert len(decimales["es"]) > 30 and not [x for x in decimales["es"] + decimales["en"] if "," in x]
    assert "cc_per_function  3.5 → 1.33 (-62.0%)" in dicho["es"] and "(-62.0%)" in dicho["en"]
    assert "cambio -62.0% (legado 3.5 → nueva 1.33); objetivo <= -10%" in dicho["es"]
    assert "valor 1.33; objetivo <= 1.5" in dicho["es"] and "índice 66.7% · densidad 1.67" in dicho["es"]
    # en portugués los mismos números, con coma
    assert [x.replace(",", ".") for x in decimales["pt"]] == decimales["es"] == decimales["en"]
    # lo único que queda con punto es la meta, que va como la escribió la persona
    assert {x for x in decimales["pt"] if "." in x} == {"1.5"}
    assert "mudança -62,0% (sistema legado 3,5 → nova 1,33); meta <= -10%" in dicho["pt"] and "valor 1,33; meta <= 1,5" in dicho["pt"]
    # lo que se guarda para el programa no cambia con el idioma
    for archivo in ("quality.json", "metrics.json"):
        sin_ruta = [json.dumps(datos[c][archivo], sort_keys=True).replace(json.dumps(str(tmp_path / c))[1:-1], "") for c in TRES]
        assert sin_ruta[0] == sin_ruta[1] == sin_ruta[2], archivo
    assert len({json.dumps([(h["value"], h["baseline"], h["target"], h["status"]) for h in datos[c]["hypotheses.json"]["hypotheses"]])
                for c in TRES}) == 1


def test_sin_nada_que_medir_la_medida_no_se_rompe():
    idioma_de = {"es": "0.5", "en": "0.5", "pt": "0,5"}
    for codigo, sale in idioma_de.items():
        assert idioma.en_idioma(codigo, lambda: (idioma.medida(0.5), idioma.medida(None), idioma.medida(3))) == (sale, "None", "3")
