"""1.8, paso 1.7 (revisión final, área «publicado»): un idioma sin publicar es como si no existiera.

El programa que se entrega trae los mensajes en inglés y portugués, pero solo el español está publicado. Aquí se corre
tal como se entrega, sin publicar nada, y se comprueba que por ningún camino se llega a otro idioma ni queda guardado:
la variable ``ENCORELAB_LANG``, ``~/.encorelab/lang``, ``lang`` en ``state.json``, ``global.json`` y el registro de
agentes, el bloqueo y lo exportado. Lo que ya estaba guardado no se reescribe: el día que ese idioma se publique vuelve
a valer, y eso también se prueba (``publicar``). Al final van los demás arreglos de la misma revisión.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import encorelab
from encorelab import ENCORE_DIR, cli, export, global_setup as gs, idioma, setup_wizard as sw
from encorelab.agents import installer
from encorelab.hooks import check_policy as cp
from tests.conftest import publicar, run_cli
from tests.test_elegir18_cambiar import PUERTA, correr, foto, leer, poner
from tests.test_elegir18_exportar import _escribe, _lanzar, _motivo, _suelto
from tests.test_elegir18_kernel import (MARCA, anotado, casa, dos, estado, guardado, persona, preparar,  # noqa: F401
                                        reglas, tres, zz_con_agentes)

PAQUETE = Path(encorelab.__file__).resolve().parent
SIN_PUBLICAR = ("en", "pt")
LO_DICE = {"en": "answers the person in English", "pt": "responde à pessoa em português"}


@pytest.fixture(params=SIN_PUBLICAR)
def otro(request):
    """Un idioma que viene en el paquete y no está publicado. Ninguna prueba de las que lo piden lo publica al empezar."""
    assert request.param in idioma.existentes() and idioma.disponibles() == ("es",)
    return request.param


def _del_computador(codigo: str) -> Path:
    archivo = casa() / ENCORE_DIR / "lang"
    archivo.parent.mkdir(exist_ok=True)
    archivo.write_bytes(f"{codigo}\n".encode("utf-8"))                         # en bytes: igual en los tres sistemas
    return archivo


def _bloquea(root: Path) -> str:
    """Lo que dice el bloqueo que quedó copiado en el proyecto, corrido como lo corre el asistente."""
    return _motivo(_suelto(root / ENCORE_DIR / "hooks" / "check_policy.py", {**_escribe(), "cwd": str(root)},
                           **{k: os.environ[k] for k in ("ENCORELAB_LANG",) if k in os.environ}))


# ------------------------------------------------------------------ la lista
def test_el_programa_y_el_bloqueo_publican_los_mismos_idiomas():
    """El bloqueo corre suelto y lleva su propia lista. Publicar un idioma (paso 2.8) es cambiar las dos líneas."""
    assert cp.PUBLISHED == idioma.PUBLICADOS == ("es",)
    assert set(cp.PUBLISHED) <= set(cp.LANGS) == set(cp.TEXTS)


def test_ninguna_variable_del_entorno_publica_un_idioma(monkeypatch, tmp_path):
    """Sin puerta trasera: las dos listas son una tupla escrita, no algo que se arma al cargar el programa."""
    for archivo, linea in (("idioma.py", 'PUBLICADOS = ("es",)'), ("hooks/check_policy.py", 'PUBLISHED = ("es",)')):
        codigo = leer(PAQUETE / archivo)
        nombre = linea.split(" ")[0]
        assert codigo.count(f"\n{linea}") == 1 and codigo.count(f"{nombre} =") == 1, archivo
    # los dos archivos que deciden qué idioma vale leen del entorno solo esto: quien sume una variable pasa por aquí
    leen = {"idioma.py": {"VARIABLE", '"ENCORELAB_HOME"', "variable"},           # `variable`: LC_ALL, LC_MESSAGES y LANG
            "hooks/check_policy.py": {"LANG_ENV", '"ENCORELAB_HOME"', '"CLAUDE_PROJECT_DIR"'}}
    for archivo, esperadas in leen.items():
        assert set(re.findall(r"\benviron(?:\.get)?[\[(]([^\])]+)[\])]", leer(PAQUETE / archivo))) == esperadas, archivo
    # el interruptor de los instaladores enciende su pregunta, no los idiomas del programa
    for variable in ("ENCORELAB_ASK_LANG", "ENCORELAB_PUBLICADOS", "ENCORELAB_PUBLISHED"):
        monkeypatch.setenv(variable, "1")
    monkeypatch.setenv("ENCORELAB_LANG", "pt")
    assert idioma.disponibles() == ("es",) and idioma.decidir("computador") == ("es", "defecto") and cp.hook_lang(tmp_path) == "es"


# ------------------------------------------------------------------ la variable
def test_con_la_variable_en_un_idioma_sin_publicar_todo_sigue_en_espanol(otro, monkeypatch, tmp_path, capsys):
    comandos = (("lang",), ("lang", "--json"), ("resume",), ("rutas",), ("doctor",), ("setup", "--engine", "claude"), ("lang",))

    def recorrer() -> list:
        vistos = [correr(capsys, tmp_path, *argv) for argv in comandos]
        with pytest.raises(SystemExit):
            run_cli(tmp_path, "--help")
        vistos.append(capsys.readouterr().out)
        assert guardado() is None and json.loads(leer(gs.manifest_path()))["lang"] == "es"     # `setup` no lo guardó
        gs.uninstall()
        return vistos
    sin_variable = recorrer()
    for escrito in (otro, {"en": "English", "pt": "pt-BR"}[otro]):
        monkeypatch.setenv("ENCORELAB_LANG", escrito)
        assert idioma.decidir("computador") == idioma.decidir("proyecto", tmp_path) == ("es", "defecto")
        assert recorrer() == sin_variable, escrito                           # ni siquiera `lang` la nombra
    root = preparar(tmp_path / "p")
    assert (estado(root)["lang"], estado(root)["chat_language"], estado(root)["doc_language"], anotado(root)["lang"]) == ("es",) * 4
    assert "le responde a la persona en español" in reglas(root)[1]
    assert run_cli(root, "export", "plugin", "--dest", str(tmp_path / "dist")) == 0
    assert '"ENCORELAB_LANG") or "es"' in leer(tmp_path / "dist" / "encorelab-plugin" / "lib" / "run.py")


# ------------------------------------------------------------------ el archivo del computador
def test_el_computador_guardado_en_un_idioma_sin_publicar_no_manda_y_no_se_reescribe(otro, monkeypatch, tmp_path, capsys):
    archivo = _del_computador(otro)
    assert idioma.del_computador() is None and idioma.decidir("computador") == ("es", "defecto")
    assert "Este computador: Español (nadie ha elegido otro)" in correr(capsys, tmp_path, "lang")[1]
    rc, out, err = correr(capsys, tmp_path, "setup", "--engine", "claude")
    assert rc == 0 and "comandos disponibles en todos tus proyectos" in out and err == ""
    assert json.loads(leer(gs.manifest_path()))["lang"] == "es"
    root = preparar(tmp_path / "p")
    assert (estado(root)["lang"], estado(root)["chat_language"], estado(root)["doc_language"], anotado(root)["lang"]) == ("es",) * 4
    assert "le responde a la persona en español" in reglas(root)[1] and "EncoreLab bloquea escribir" in _bloquea(root)
    assert archivo.read_bytes() == f"{otro}\n".encode()
    publicar(monkeypatch, *SIN_PUBLICAR)                                     # el día que se publique, vuelve a valer
    assert idioma.decidir("computador") == (otro, "computador")
    with pytest.raises(ValueError):
        idioma.guardar_computador("klingon")


def test_un_idioma_sin_publicar_no_se_puede_guardar_en_el_computador(otro):
    with pytest.raises(ValueError):
        idioma.guardar_computador(otro)
    assert guardado() is None


# ------------------------------------------------------------------ el proyecto
def test_un_proyecto_anotado_en_un_idioma_sin_publicar_habla_espanol_y_no_pierde_lo_anotado(otro, monkeypatch, tmp_path, capsys):
    root = preparar(tmp_path / "p")
    mirar = (("resume",), ("rutas",), ("doctor",), ("lang", "--project-only"), ("decide", "list"))
    antes = {argv: correr(capsys, root, *argv) for argv in mirar}
    bloqueo = _bloquea(root)
    assert "EncoreLab bloquea escribir" in bloqueo
    poner(root, "state.json", lang=otro)
    assert idioma.anotado_en(root) == ("es", "sin_anotar") and cp.hook_lang(root) == "es"
    # igual que uno en español; `doctor` no aconseja terminar un cambio que `encorelab lang` después rechaza
    assert {argv: correr(capsys, root, *argv) for argv in mirar} == antes and _bloquea(root) == bloqueo
    assert "Este proyecto: Español" in correr(capsys, root, "lang")[1]
    rc, _, err = correr(capsys, root, "lang", otro, "--project-only")
    assert rc == 2 and f"no tengo el idioma «{otro}»" in err
    # cualquier comando que guarde deja el campo como estaba
    for argv in (("update",), ("mode", "etapa"), ("state", "set", "user_name=Ana"), ("init", "--yes", "--force"),
                 ("init", "--bare", "--force", "--doc-language", "es-CL"), ("agents", "install", "--engine", "codex")):
        rc, out, err = correr(capsys, root, *argv)
        assert rc == 0 and estado(root)["lang"] == otro, (argv, out, err)
        assert "le responde a la persona en español" in reglas(root)[1], argv
    assert estado(root)["user_name"] == "Ana" and anotado(root)["lang"] == "es"       # el registro dice lo que se copió
    publicar(monkeypatch, *SIN_PUBLICAR)                                     # el día que se publique, vuelve a su idioma
    assert idioma.anotado_en(root) == (otro, "estado") == (cp.hook_lang(root), "estado")
    rc, out, _ = correr(capsys, root, "doctor")
    assert rc == 1 and f"`encorelab lang {otro} --project-only`" in out      # y `doctor` dice cómo terminar, con razón
    assert run_cli(root, "lang", otro, "--project-only") == 0 and run_cli(root, "doctor") == 0


def test_elegir_espanol_en_un_proyecto_anotado_en_otro_idioma_cambia_tambien_el_del_asistente(otro, tmp_path, capsys):
    """Un proyecto que nació en otro idioma tiene los tres campos iguales: al pedir español cambian los tres."""
    root = preparar(tmp_path / "p")
    poner(root, "state.json", lang=otro, chat_language=otro, doc_language="fr")
    rc, out, _ = correr(capsys, root, "lang", "es", "--project-only")
    assert rc == 0 and (estado(root)["lang"], estado(root)["chat_language"], estado(root)["doc_language"]) == ("es", "es", "fr")
    assert "le responde a la persona en español" in reglas(root)[1]


# ------------------------------------------------------------------ los registros de lo instalado
def test_los_registros_en_un_idioma_sin_publicar_tampoco_mandan(otro, monkeypatch, tmp_path, capsys):
    root = preparar(tmp_path / "p")
    gs.install(cli.AGENTS_ROOT, ["claude"])
    de_usuario = gs.manifest_path()
    de_usuario.write_text(json.dumps({**json.loads(leer(de_usuario)), "lang": otro}), encoding="utf-8")
    poner(root, "manifest.json", lang=otro)
    antes = foto(casa(), root)
    assert gs.status()["lang"] == "es" and gs.refresh_if_stale() is None and gs.differs_from_project(root) == []
    (root / ENCORE_DIR / "state.json").write_text("{ cortado", encoding="utf-8")     # dañado: lo diría el registro
    assert idioma.anotado_en(root) == ("es", "danado") and cp.hook_lang(root) == "es"
    (root / ENCORE_DIR / "state.json").write_bytes(antes[str(root / ENCORE_DIR / "state.json")])
    assert foto(casa(), root) == antes                                       # y nada se reescribió
    # en el registro queda a qué idioma se copiaron de verdad: el consejo de `doctor` se puede seguir
    _, out, _ = correr(capsys, root, "doctor")
    assert "`encorelab lang es --project-only`" in out and f"lang {otro}" not in out
    assert run_cli(root, "lang", "es", "--project-only") == 0 and anotado(root)["lang"] == "es"


def test_doctor_no_aconseja_pasar_a_un_idioma_que_ya_no_esta_publicado(zz_con_agentes, monkeypatch, tmp_path, capsys):
    """Un proyecto y un computador que dejó una copia con más idiomas, abiertos con la que se entrega: el consejo de
    `doctor` no puede nombrar un idioma que `encorelab lang` rechaza, y `update` deja los agentes en español."""
    gs.install(cli.AGENTS_ROOT, ["claude"])
    root = preparar(tmp_path / "p", "--lang", "zz")
    assert "`encorelab lang zz`" in gs.differs_from_project(root)[0]
    publicar(monkeypatch)                                                    # solo el español, como se entrega
    idioma.usar("es")
    _, out, _ = correr(capsys, root, "doctor")
    assert "lang zz" not in out and "no es igual a la de usuario" in out
    assert run_cli(root, "update") == 0 and estado(root)["lang"] == "zz" and anotado(root)["lang"] == "es"
    assert MARCA not in leer(root / PUERTA) and reglas(root)[1].startswith("EncoreLab siempre") and gs.differs_from_project(root) == []


def test_agents_status_dice_espanol_en_un_proyecto_que_no_anota_idioma(tmp_path, capsys):
    """Uno de la 1.7.0: el registro no trae ``lang`` y salía ``null``."""
    root = preparar(tmp_path / "p")
    poner(root, "manifest.json", lang=None)
    assert "lang" not in anotado(root) and installer.manifest_status(root)["lang"] == "es"
    assert json.loads(correr(capsys, root, "agents", "status")[1])["lang"] == "es"


# ------------------------------------------------------------------ lo exportado
def test_no_se_exporta_en_un_idioma_sin_publicar_por_ningun_camino(otro, monkeypatch, tmp_path, capsys):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    for destino in ("plugin", "claude-ai"):
        rc, out, err = correr(capsys, vacia, "export", destino, "--dest", str(tmp_path / "no"), "--lang", otro)
        assert rc == 2 and out == "" and "no es un idioma que EncoreLab tenga publicado" in err
    for exportar in (export.export_plugin, export.export_claude_ai):
        with pytest.raises(export.IdiomaNoDisponible):
            exportar(tmp_path / "no", lang=otro)
    assert not (tmp_path / "no").exists()
    en_espanol = foto(export.export_plugin(tmp_path / "dist"), export.export_claude_ai(tmp_path / "dist").parent / "encorelab")
    shutil.rmtree(tmp_path / "dist")
    monkeypatch.setenv("ENCORELAB_LANG", otro)                               # sin --lang, con la variable y el computador
    _del_computador(otro)
    for destino in ("plugin", "claude-ai"):
        assert run_cli(vacia, "export", destino, "--dest", str(tmp_path / "dist")) == 0
    assert foto(tmp_path / "dist" / "encorelab-plugin", tmp_path / "dist" / "claude-ai" / "encorelab") == en_espanol


def test_lo_exportado_habla_espanol_aunque_la_terminal_pida_un_idioma_sin_publicar(otro, tmp_path):
    lib = export.export_plugin(tmp_path / "dist") / "lib"
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    for argv in (("rutas",), ("init", "--yes", "--primary", "claude", "--secondary", "none"), ("update",), ("resume",)):
        habla = _lanzar(lib / "run.py", "--root", str(vacia), *argv, ENCORELAB_LANG=otro)
        assert habla.returncode == 0, (argv, habla.stdout, habla.stderr)
        assert LO_DICE[otro] not in habla.stdout
    assert estado(vacia)["lang"] == "es" == anotado(vacia)["lang"] and "en español" in habla.stdout
    suelto = _suelto(lib / "encorelab" / "hooks" / "check_policy.py", {**_escribe(), "cwd": str(vacia)}, ENCORELAB_LANG=otro)
    assert "EncoreLab bloquea escribir" in _motivo(suelto)
    # un paquete que dejó otra copia con el lanzador en ese idioma: lleva los agentes en español, y eso es
    lanzador = lib / "run.py"
    lanzador.write_text(leer(lanzador).replace('or "es"', f'or "{otro}"'), encoding="utf-8")
    for argv in (("resume",), ("update",)):
        habla = _lanzar(lanzador, "--root", str(vacia), *argv)
        assert habla.returncode == 0 and LO_DICE[otro] not in habla.stdout, (argv, habla.stderr)


def test_un_paquete_que_no_anota_su_idioma_no_toma_de_la_variable_uno_sin_publicar(idioma_falso, monkeypatch):
    """Un paquete de antes: su lanzador no dice el idioma y no viaja ninguna skill. Ahí vale la variable, si está publicada."""
    monkeypatch.setattr(idioma, "_exportado", lambda: True)
    monkeypatch.setattr(idioma, "_del_lanzador", lambda: None)
    monkeypatch.setenv("ENCORELAB_LANG", idioma_falso)
    assert idioma_falso in idioma.existentes() and not any((idioma.RAIZ / x / "skills").is_dir() for x in idioma.existentes())
    assert idioma.del_paquete() == "es" and not idioma.no_viaja("es")
    publicar(monkeypatch, idioma_falso)
    assert idioma.del_paquete() == idioma_falso


# ------------------------------------------------------------------ el bloqueo
def test_el_bloqueo_tal_como_se_entrega_habla_solo_espanol(otro, monkeypatch, tmp_path):
    suelto = tmp_path / "suelto" / "check_policy.py"
    suelto.parent.mkdir()
    shutil.copyfile(cp.__file__, suelto)
    preparado, nuevo = tmp_path / "p", tmp_path / "n"
    for root in (preparado, nuevo):
        (root / ENCORE_DIR).mkdir(parents=True)
    (preparado / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": otro}), encoding="utf-8")
    _del_computador(otro)
    for root in (preparado, nuevo):
        for entorno in ({}, {"ENCORELAB_LANG": otro}):
            dicho = _motivo(_suelto(suelto, {**_escribe(), "cwd": str(root)}, **entorno))
            assert dicho == cp.say("es", "no_config", shown="src/a.js", config=cp.CONFIG_REL)


# ------------------------------------------------------------------ con los tres publicados, todo sigue como estaba
def test_con_los_tres_publicados_cada_camino_vuelve_a_valer(monkeypatch, tmp_path, capsys):
    """Con los textos de verdad, sin idiomas de mentira: es lo que enciende la segunda entrega."""
    publicar(monkeypatch, *SIN_PUBLICAR)
    monkeypatch.setenv("ENCORELAB_LANG", "pt")
    assert "Este projeto: nenhum" in correr(capsys, tmp_path, "lang")[1]
    assert run_cli(tmp_path, "setup", "--engine", "claude") == 0 and guardado() == "pt\n"
    monkeypatch.delenv("ENCORELAB_LANG")
    root = preparar(tmp_path / "p")                                          # por el computador
    assert estado(root)["lang"] == "pt" and LO_DICE["pt"] in reglas(root)[1] and cp.hook_lang(root) == "pt"
    poner(root, "state.json", lang="en")                                     # por el proyecto
    assert "This project: English" in correr(capsys, root, "lang")[1] and cp.hook_lang(root) == "en"
    monkeypatch.setenv("ENCORELAB_LANG", "en")
    assert "A variável ENCORELAB_LANG diz English" in " ".join(correr(capsys, tmp_path, "lang", "pt")[1].split())


# ------------------------------------------------------------------ los otros arreglos
@pytest.mark.parametrize("escrito, codigo", [("inglés", "en"), ("Inglés", "en"), ("ingles", "en"), ("inglês", "en"),
                                             ("portugués", "pt"), ("PORTUGUÉS", "pt"), ("portugues", "pt"), ("português", "pt")])
def test_se_entiende_el_nombre_del_idioma_escrito_en_espanol_con_y_sin_tilde(monkeypatch, escrito, codigo):
    assert idioma.conocido(escrito) == codigo and idioma.publicado(escrito) is None
    publicar(monkeypatch, *SIN_PUBLICAR)
    assert idioma.publicado(escrito) == codigo


@pytest.mark.parametrize("tecla", ["²", "³", "①"])
def test_un_numero_que_python_no_lee_se_vuelve_a_preguntar(tres, persona, monkeypatch, capsys, tecla):
    """``"²".isdigit()`` es verdadero e ``int("²")`` falla: la pregunta terminaba en un error de Python."""
    preguntas = persona(tecla, "3")
    assert sw.ask_language() == "pt" and len(preguntas) == 2
    teclas = iter([tecla, "2"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(teclas))
    assert sw.UI(False).choose("¿cuál?", [("a", "uno"), ("b", "dos")]) == "b"


def test_con_ctrl_d_lo_que_sigue_no_queda_pegado_a_la_pregunta_del_idioma(tres, monkeypatch, capsys):
    def ctrl_d(prompt=""):
        sys.stdout.write(prompt)
        raise EOFError()
    monkeypatch.setattr("builtins.input", ctrl_d)
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):                       # la marcada no sale del sistema de quien prueba
        monkeypatch.delenv(variable, raising=False)
    assert sw.ask_language() == "es" and capsys.readouterr().out.endswith("  > [2] \n")


@pytest.mark.parametrize("valor, pregunta", [("true", False), ("1", False), ("True", False), ("woodpecker", False), ("", True),
                                             ("0", True), ("false", True), ("False", True), ("no", True)])
def test_con_ci_encendida_setup_no_pregunta_el_idioma(tres, persona, monkeypatch, capsys, valor, pregunta):
    monkeypatch.setenv("CI", valor)
    preguntas = persona("3", nadie=not pregunta)
    assert cli.main(["setup", "--engine", "claude"]) == 0
    assert (len(preguntas), guardado()) == ((1, "pt\n") if pregunta else (0, None))


def test_con_ci_encendida_init_tampoco_pregunta_el_idioma(tres, persona, monkeypatch, tmp_path, capsys):
    """La misma regla vale para `init`: con `CI` hace la entrevista, como en la 1.7.0, pero no pregunta el idioma."""
    con, sin = tmp_path / "con", tmp_path / "sin"
    con.mkdir(), sin.mkdir()
    monkeypatch.setenv("CI", "true")
    persona(nadie=True)
    assert run_cli(con, "init") == 0 and estado(con)["lang"] == "es" and guardado() is None
    monkeypatch.setenv("CI", "false")
    preguntas = persona("3")
    assert run_cli(sin, "init") == 0 and estado(sin)["lang"] == "pt" and (len(preguntas), guardado()) == (1, "pt\n")


@pytest.mark.parametrize("argv", [("init", "--yes"), ("init",), ("init", "--bare")])
def test_init_con_la_entrada_cerrada_no_termina_en_un_error(monkeypatch, tmp_path, capsys, argv):
    """Con ``encorelab init <&-``, Python deja ``sys.stdin`` en None."""
    monkeypatch.setattr(sys, "stdin", None)
    assert run_cli(tmp_path, *argv) == 0 and estado(tmp_path)["lang"] == "es"


@pytest.mark.parametrize("argv, nivel", [(("--l", "ligero"), "esencial"), (("--l=ligero",), "esencial"), (("--le", "ligero"), "esencial"),
                                         (("--l", "detallado"), "detallado"), (("--la", "es"), None), (("--lan=es", "--l", "ligero"), "esencial")])
def test_init_sigue_entendiendo_l_como_nivel(tmp_path, argv, nivel):
    """Hasta la 1.7.0 ``--l`` era una abreviatura de ``--level``; con ``--lang`` al lado quedó ambigua."""
    de_fabrica = estado(preparar(tmp_path / "control"))["doc_level"]
    assert estado(preparar(tmp_path / "p", *argv))["doc_level"] == (nivel or de_fabrica)


def test_la_abreviatura_l_no_sale_en_la_ayuda(tmp_path, capsys):
    with pytest.raises(SystemExit):
        run_cli(tmp_path, "init", "--help")
    ayuda = capsys.readouterr().out
    assert "--level" in ayuda and "--lang" in ayuda and "--l " not in ayuda and "--l{" not in ayuda


@pytest.mark.parametrize("del_paquete, guardado_, sale", [("en", None, False), ("en", "es", True), ("es", None, True), (None, None, True)])
def test_un_paquete_en_un_solo_idioma_no_dice_que_el_computador_esta_en_espanol(monkeypatch, tmp_path, capsys, del_paquete,
                                                                                guardado_, sale):
    """Nadie lo eligió y ese paquete no habla español. Si alguien sí lo guardó, se dice; en el paquete en español, también."""
    publicar(monkeypatch, *SIN_PUBLICAR)
    monkeypatch.setattr(idioma, "del_paquete", lambda: del_paquete)
    monkeypatch.setenv("ENCORELAB_LANG", del_paquete or "es")                # así lo deja su lanzador
    if guardado_:
        idioma.guardar_computador(guardado_)
    _, out, _ = correr(capsys, tmp_path, "lang")
    assert (("Español" in out.splitlines()[1]) and out.splitlines()[1].startswith(("This computer:", "Este computador:"))) is sale
    if not sale:
        assert out.splitlines()[1] == "This EncoreLab has only one language: English."
