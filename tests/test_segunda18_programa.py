"""Los arreglos del programa que pidió la segunda entrega de los tres idiomas (1.8.0).

Un paquete exportado no deja un proyecto en un idioma con los agentes de otro; el bloqueo y el programa entienden los
mismos nombres de idioma, también con la tilde como carácter aparte; un número larguísimo en un menú no es un error de
Python; y las preguntas de sí o no entienden los sí y los no de los tres idiomas.
"""
from __future__ import annotations

import ast
import json
import unicodedata
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, cli, decisions, idioma
from encorelab import setup_wizard as sw
from encorelab.agents import installer
from encorelab.hooks import check_policy as cp
from tests.conftest import publicar, run_cli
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
    # en el idioma del paquete, y con un idioma que no existe, prepara el proyecto como siempre
    assert exportado(root, "init", "--yes", "--primary", "claude", "--secondary", "none", lang="zz").returncode == 0
    assert estado(root)["lang"] == "zz" == anotado(root)["lang"]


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
    import shutil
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
    import shutil
    from tests.conftest import publicar_en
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
