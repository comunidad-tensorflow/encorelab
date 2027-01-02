"""1.8, paso 1.5 (área «kernel»): el programa sabe en qué idioma hablar y la instalación deja ese idioma.

Cada prueba cuida una regla de las secciones 4, 5 y 6 de ``i18n/PLAN.md``. Hoy solo el español está publicado, así que
todo se prueba con idiomas de mentira: «zz» (la fixture ``idioma_falso``, con cada mensaje entre «⟦» y «⟧»), publicado
solo mientras dura la prueba (``dos``), o los tres de verdad armados en una carpeta temporal (``tres``), para ver la
pregunta completa. ``zz_con_agentes`` le da a «zz» su propia carpeta de agentes, con una marca en cada ``SKILL.md``.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, cli, global_setup as gs, idioma, setup_wizard as sw, upgrade as up
from encorelab.agents import installer
from encorelab.agents.installer import BLOCK_BEGIN, BLOCK_END, MANIFEST, USER_LEVEL
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import fingir_sistema, idioma_de_prueba, proyecto_en, publicar, publicar_en, run_cli

REGLA = "EncoreLab siempre le responde a la persona en {}, sin importar en qué idioma estén el código o los documentos."
MARCA = "⟦agente en zz⟧"


# ------------------------------------------------------------------ ayudantes
@pytest.fixture
def dos(idioma_falso, monkeypatch):
    """Dos idiomas publicados mientras dura la prueba: el español y el inventado «zz»."""
    publicar(monkeypatch, "zz")
    return idioma_falso


@pytest.fixture
def zz_con_agentes(dos):
    """«zz» con su propia carpeta de agentes: los del español, con una marca al final de cada ``SKILL.md``."""
    destino = idioma.RAIZ / "zz" / "skills"
    shutil.copytree(idioma.carpeta_skills("es"), destino)
    for skill in destino.rglob("SKILL.md"):
        with open(skill, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"\n{MARCA}\n")
    return destino


@pytest.fixture
def tres(tmp_path_factory, monkeypatch):
    """Español, inglés y portugués publicados, como van a quedar: el inglés y el portugués son de mentira (los
    mensajes del español con «[en] » o «[pt] » adelante), salvo la palabra de la pregunta del idioma."""
    dest = idioma_de_prueba(tmp_path_factory.mktemp("tres"), "en", lambda v: "Language" if v == "Idioma" else f"[en] {v}")
    shutil.copytree(dest / "en", dest / "pt")
    for archivo in sorted((dest / "pt" / "mensajes").glob("*.json")):
        textos = json.loads(archivo.read_text(encoding="utf-8"))
        archivo.write_text(json.dumps({k: "Idioma" if v == "Language" else v.replace("[en] ", "[pt] ", 1)
                                       for k, v in textos.items()}, ensure_ascii=False), encoding="utf-8")
    antes = idioma.RAIZ
    idioma.RAIZ = dest
    idioma.recargar()
    publicar(monkeypatch, "en", "pt")
    yield ("en", "es", "pt")
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


class _Terminal:
    """La entrada de siempre, pero que se declara terminal."""

    def __init__(self, stream):
        self._stream = stream

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._stream, name)


@pytest.fixture
def persona(monkeypatch):
    """Una persona en la terminal. ``persona("3")`` responde eso a la pregunta del idioma (si se la hacen más de una
    vez, las siguientes en orden y después Enter) y devuelve la lista de las veces que se le preguntó. A todo lo demás
    que pregunte ``init`` contesta Enter, o un texto si el dato era obligatorio. ``persona(nadie=True)`` es la misma
    terminal, pero la prueba falla si alguien le pregunta el idioma."""
    def sentar(*respuestas, nadie=False, de_verdad=False):
        preguntas, quedan, otras = [], list(respuestas), []

        def tecleado(prompt=""):
            if prompt.lstrip().startswith("> ["):                            # la pregunta del idioma
                if nadie:
                    pytest.fail(f"se preguntó el idioma: {prompt!r}")
                preguntas.append(prompt)
                assert len(preguntas) < 10, "pregunta del idioma sin fin"
                return quedan.pop(0) if quedan else ""
            otras.append(prompt)
            assert len(otras) < 80, f"pregunta sin fin: {prompt}"
            # un dato obligatorio se vuelve a pedir igual: ahí va un texto (las opciones numeradas no traen «\n»)
            return "una agenda para mi negocio" if "\n" in prompt and otras[-2:-1] == [prompt] else ""
        for nombre in machine.ASSISTANT_ENV:
            monkeypatch.delenv(nombre, raising=False)
        for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
            monkeypatch.delenv(variable, raising=False)
        if de_verdad:                        # que lo diga `person_at_terminal`: la entrada y la salida son una terminal
            monkeypatch.setattr(sys, "stdout", _Terminal(sys.stdout))
        else:
            monkeypatch.setattr(machine, "person_at_terminal", lambda: True)
        monkeypatch.setattr(sys, "stdin", _Terminal(sys.stdin))
        monkeypatch.setattr("builtins.input", tecleado)
        return preguntas
    return sentar


def casa() -> Path:
    """La carpeta del usuario de esta prueba (la fixture ``_user_home`` la deja en ``HOME``)."""
    return idioma.carpeta_usuario()


def guardado() -> str | None:
    """Lo que dice ``~/.encorelab/lang``, tal cual. None si no está."""
    archivo = casa() / ENCORE_DIR / "lang"
    return archivo.read_bytes().decode("ascii") if archivo.exists() else None


def estado(root: Path) -> dict:
    return json.loads((root / ENCORE_DIR / "state.json").read_text(encoding="utf-8"))


def anotado(root: Path) -> dict:
    return json.loads((root / MANIFEST).read_text(encoding="utf-8"))


def reglas(root: Path, archivo: str = "CLAUDE.md") -> list[str]:
    """Las líneas del bloque de EncoreLab de un archivo de reglas, desde su marca de inicio."""
    lineas = (root / archivo).read_text(encoding="utf-8").splitlines()
    return lineas[lineas.index(BLOCK_BEGIN):]


def preparar(root: Path, *args: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "none", *args) == 0
    return root


# ------------------------------------------------------------------ dónde se guarda (decisión 1)
def test_el_idioma_del_computador_es_un_archivo_de_una_linea(dos, monkeypatch, tmp_path):
    assert idioma.del_computador() is None                                   # un computador de la 1.7.0: sin archivo
    archivo = idioma.guardar_computador("zz")
    assert archivo == casa() / ".encorelab" / "lang" and archivo.read_bytes() == b"zz\n"
    assert idioma.del_computador() == "zz"
    assert [p.name for p in archivo.parent.iterdir()] == ["lang"]            # sin restos del archivo temporal
    # lo que no es un idioma que exista cuenta como «sin idioma guardado»
    for contenido in (b"", b"\n", b"klingon\n", b"xx\n", b"\xff\xfe\x00\xd8"):
        archivo.write_bytes(contenido)
        assert idioma.del_computador() is None, contenido
    # lo pudo escribir otro programa: con espacios, con BOM, en UTF-16 (PowerShell 5.1) o con la forma larga
    for contenido in (b"  zz \r\n", b"\xef\xbb\xbfzz\n", "zz\r\n".encode("utf-16"), b"ZZ\notra cosa\n"):
        archivo.write_bytes(contenido)
        assert idioma.del_computador() == "zz", contenido
    with pytest.raises(ValueError):
        idioma.guardar_computador("klingon")                                 # no existe: no se guarda nada
    assert idioma.del_computador() == "zz"
    assert idioma.borrar_computador() is True and not archivo.exists() and idioma.borrar_computador() is False
    # la carpeta del usuario es la de `global_setup.home()`, que respeta ENCORELAB_HOME
    monkeypatch.setenv("ENCORELAB_HOME", str(tmp_path / "otra"))
    assert idioma.guardar_computador("es") == tmp_path / "otra" / ".encorelab" / "lang"
    assert idioma.archivo_computador().parent == gs.home() / ENCORE_DIR


def test_el_idioma_del_proyecto_es_el_campo_lang_del_estado(dos, tmp_path):
    assert idioma.del_proyecto(tmp_path) is None                             # una carpeta sin preparar no decide nada
    base = tmp_path / ".encorelab"
    base.mkdir()
    (base / "manifest.json").write_text(json.dumps({"lang": "zz"}), encoding="utf-8")
    assert idioma.del_proyecto(tmp_path) is None                             # agentes sin estado: tampoco
    for campos, esperado in (({}, "es"), ({"lang": "zz"}, "zz"), ({"lang": "ZZ"}, "zz"), ({"lang": "klingon"}, "es"),
                             ({"lang": None}, "es"), ({"lang": 7}, "es"), ({"chat_language": "zz"}, "es")):
        (base / "state.json").write_text(json.dumps({"project": "x", **campos}), encoding="utf-8")
        assert idioma.del_proyecto(tmp_path) == esperado, campos             # sin el campo, el proyecto es español
    # si `state.json` se daña, el idioma se recupera del registro de lo instalado
    (base / "state.json").write_text("{ esto no es json", encoding="utf-8")
    assert idioma.del_proyecto(tmp_path) == "zz"
    (base / "manifest.json").unlink()
    assert idioma.del_proyecto(tmp_path) == "es"


# ------------------------------------------------------------------ los dos órdenes (decisión 2)
def _poner(monkeypatch, root, fuente, codigo):
    """Deja ``codigo`` en una de las fuentes del idioma. Devuelve lo que hay que pasar en ``--lang``."""
    if fuente == "proyecto":
        (root / ".encorelab").mkdir(exist_ok=True)
        (root / ".encorelab" / "state.json").write_text(json.dumps({"lang": codigo}), encoding="utf-8")
    elif fuente == "variable":
        monkeypatch.setenv("ENCORELAB_LANG", codigo)
    elif fuente == "computador":
        idioma.guardar_computador(codigo)
    return codigo if fuente == "opcion" else None


@pytest.mark.parametrize("ambito, orden", [("computador", ("opcion", "variable", "computador")),
                                           ("proyecto", ("proyecto", "opcion", "variable", "computador"))])
def test_cada_orden_decide_de_mas_a_menos_fuerte_y_dice_de_donde_salio(dos, monkeypatch, tmp_path, ambito, orden):
    assert idioma.decidir(ambito, tmp_path) == ("es", "defecto")             # nadie eligió: español
    for i, fuente in enumerate(orden):
        for gana, pierde in (("zz", "es"), ("es", "zz")):
            with monkeypatch.context() as m:
                root = tmp_path / f"{ambito}-{fuente}-{gana}"
                root.mkdir()
                pedido = _poner(m, root, fuente, gana)
                for debil in orden[i + 1:]:                                  # todo lo más débil dice el otro idioma
                    pedido = _poner(m, root, debil, pierde) or pedido
                assert idioma.decidir(ambito, root, pedido) == (gana, fuente), (fuente, gana)
            idioma.borrar_computador()
    assert set(orden) | {"pregunta", "defecto"} <= set(idioma.ORIGENES)


def test_el_computador_nunca_mira_el_proyecto(dos, tmp_path):
    _poner(None, tmp_path, "proyecto", "zz")
    assert idioma.decidir("proyecto", tmp_path) == ("zz", "proyecto")
    assert idioma.decidir("computador", tmp_path) == ("es", "defecto")


def test_ni_la_variable_ni_lang_aceptan_un_idioma_que_existe_y_no_esta_publicado(idioma_falso, monkeypatch, tmp_path):
    assert idioma.disponibles() == ("es",) and "zz" in idioma.existentes()   # «zz» existe, pero no está publicado
    assert idioma.decidir("computador", None, "zz") == ("es", "defecto")     # en --lang no vale: el error lo da `main`
    assert idioma.publicado("zz") is None and idioma.publicado("es") == "es" and idioma.publicado("Español") == "es"
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    assert idioma.decidir("computador") == idioma.decidir("proyecto", tmp_path) == ("es", "defecto")
    assert idioma.variable_distinta("es") is None
    monkeypatch.setenv("ENCORELAB_LANG", "klingon")                          # lo mismo que con uno que no existe
    assert idioma.decidir("computador") == ("es", "defecto")
    publicar(monkeypatch, "zz")
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    assert idioma.decidir("computador") == ("zz", "variable") and idioma.decidir("proyecto", tmp_path) == ("zz", "variable")
    assert idioma.variable_distinta("es") == "zz"
    assert idioma.publicado(" ZZ ") == "zz" and idioma.opciones() == ("es", "zz")
    assert idioma.decidir("computador", None, "zz") == ("zz", "opcion")


# ------------------------------------------------------------------ 1 · el idioma se decide antes de armar los comandos
def test_lo_que_main_mira_antes_de_armar_los_comandos():
    assert cli._peek(["--root", "x", "init", "--lang", "pt", "--yes"]) == ("init", "x", "pt")
    assert cli._peek(["--root=x", "setup", "--lang=pt-BR"]) == ("setup", "x", "pt-BR")
    assert cli._peek(["init", "--yes"]) == ("init", ".", None)
    assert cli._peek(["--root", "x", "resume", "--lang", "pt"]) == ("resume", "x", None)      # ahí `--lang` no es de idioma
    assert cli._peek(["export", "--lang", "pt"]) == ("export", ".", None)    # el de `export` es el idioma de lo exportado
    assert cli._peek(["init", "--", "--lang", "pt"]) == ("init", ".", None)
    assert cli._peek([]) == (None, ".", None)
    assert cli._peek(["--root", "x", "agents", "setup", "--lang", "pt"]) == ("agents", "x", None)   # el comando es el primero
    assert cli._peek(["init", "--root", "y", "--lang"]) == ("init", ".", "")                         # --root va antes del comando


def test_el_lang_de_otro_comando_no_es_el_idioma_del_programa(idioma_falso, tmp_path):
    import argparse
    a = argparse.Namespace(cmd="export", fn=cli.cmd_export, root=str(tmp_path), lang="klingon")     # lo lee `cmd_export`
    assert cli._settle_language(a, (str(tmp_path), None), ("es", "defecto")) == 0 and a.language == ("es", "defecto")
    a = argparse.Namespace(cmd="init", fn=cli.cmd_init, root=str(tmp_path), lang="klingon")
    assert cli._settle_language(a, (str(tmp_path), "klingon"), ("es", "defecto")) == 2
    assert cli.LANG_SCOPE == {"setup": "computador", "init": "proyecto"}


def _ayuda(capsys, *argv) -> str:
    capsys.readouterr()
    with pytest.raises(SystemExit) as salida:
        cli.main([*argv, "--help"])
    assert salida.value.code == 0
    return capsys.readouterr().out


def test_la_ayuda_ya_sale_en_el_idioma_decidido(dos, tmp_path, capsys):
    en_es, en_zz = preparar(tmp_path / "en-es"), preparar(tmp_path / "en-zz", "--lang", "zz")
    idioma.guardar_computador("zz")                                          # el computador en un idioma…
    assert "⟦" not in _ayuda(capsys, "--root", str(en_es))                   # …y el proyecto en otro: manda el proyecto
    assert "⟦" not in _ayuda(capsys, "--root", str(en_es), "update")
    assert "⟦" not in _ayuda(capsys, "--root", str(en_es), "init")
    for comando in ((), ("update",), ("init",)):
        assert "⟦" in _ayuda(capsys, "--root", str(en_zz), *comando), comando
    # `setup` es del computador: no mira el proyecto donde se corre
    assert "⟦" in _ayuda(capsys, "--root", str(en_es), "setup")
    idioma.guardar_computador("es")
    assert "⟦" not in _ayuda(capsys, "--root", str(en_zz), "setup")
    assert "⟦" in _ayuda(capsys, "--root", str(en_zz), "setup", "--lang", "zz")   # la opción ya cuenta para su propia ayuda
    assert "⟦" in _ayuda(capsys, "--root", str(tmp_path / "nueva"), "init", "--lang=zz")
    assert "⟦" not in _ayuda(capsys, "--root", str(en_es), "init", "--lang", "zz")


def test_cada_comando_habla_el_idioma_de_su_proyecto(dos, monkeypatch, tmp_path, capsys):
    en_es, en_zz = preparar(tmp_path / "en-es"), preparar(tmp_path / "en-zz", "--lang", "zz")
    monkeypatch.setenv("ENCORELAB_LANG", "zz")                               # ni la variable ni el computador le ganan
    idioma.guardar_computador("zz")
    capsys.readouterr()
    assert run_cli(en_es, "resume") == 0 and idioma.activo() == "es"
    assert "⟦" not in capsys.readouterr().out
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    idioma.guardar_computador("es")
    assert run_cli(en_zz, "resume") == 0 and idioma.activo() == "zz"
    assert "⟦" in capsys.readouterr().out
    # donde todavía no hay proyecto valen la variable y, después, el computador
    idioma.guardar_computador("zz")
    assert run_cli(tmp_path, "rutas") == 0 and idioma.activo() == "es"
    assert "⟦" not in capsys.readouterr().out
    monkeypatch.delenv("ENCORELAB_LANG")
    assert run_cli(tmp_path, "rutas") == 0 and idioma.activo() == "zz"
    assert "⟦" in capsys.readouterr().out


# ------------------------------------------------------------------ 2 · de dónde salen los agentes
@pytest.mark.parametrize("argv", [("agents", "list"), ("medida", "status"), ("doctor",), ("setup", "--status"), ("update",)])
def test_agents_root_queda_vacio_y_se_resuelve_con_el_idioma_decidido(zz_con_agentes, tmp_path, argv):
    a = cli.build_parser().parse_args(["--root", str(tmp_path), *argv])
    assert a.agents_root is None                                             # ya no es siempre la carpeta del español
    assert cli._settle_language(a, (str(tmp_path), None), ("zz", "variable")) == 0
    assert a.language == ("zz", "variable") and Path(a.agents_root) == zz_con_agentes == idioma.carpeta_skills("zz")
    a = cli.build_parser().parse_args(["--root", str(tmp_path), *argv])
    assert cli._settle_language(a, (str(tmp_path), None), ("es", "defecto")) == 0
    assert Path(a.agents_root) == cli.AGENTS_ROOT
    a = cli.build_parser().parse_args(["--root", str(tmp_path), *argv, "--agents-root", "otra"])
    assert cli._settle_language(a, (str(tmp_path), None), ("zz", "variable")) == 0 and a.agents_root == "otra"


def test_los_agentes_del_proyecto_salen_de_la_carpeta_de_su_idioma(zz_con_agentes, monkeypatch, tmp_path, capsys):
    en_zz, en_es = preparar(tmp_path / "en-zz", "--lang", "zz"), preparar(tmp_path / "en-es")
    puerta = Path(".claude") / "skills" / "encorelab" / "SKILL.md"
    assert MARCA in (en_zz / puerta).read_text(encoding="utf-8") and MARCA not in (en_es / puerta).read_text(encoding="utf-8")
    assert anotado(en_zz)["lang"] == "zz" and anotado(en_es)["lang"] == "es"         # el registro anota el idioma
    assert installer.manifest_status(en_zz)["lang"] == "zz"
    # poner al día no cambia de idioma, diga lo que diga el entorno: manda el proyecto
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    idioma.guardar_computador("es")
    (en_zz / puerta).unlink()
    (en_es / puerta).unlink()
    assert run_cli(en_zz, "update") == 0 and run_cli(en_es, "update") == 0
    assert MARCA in (en_zz / puerta).read_text(encoding="utf-8") and MARCA not in (en_es / puerta).read_text(encoding="utf-8")
    assert anotado(en_zz)["lang"] == "zz" and estado(en_zz)["lang"] == "zz"
    # y lo que el proyecto le muestra al agente es su versión (los comandos del computador la leen con `agents show`)
    capsys.readouterr()
    assert run_cli(en_zz, "agents", "show", "encorelab") == 0
    assert MARCA in capsys.readouterr().out
    assert run_cli(en_es, "agents", "show", "encorelab") == 0
    assert MARCA not in capsys.readouterr().out


def _global() -> dict:
    return json.loads((casa() / ENCORE_DIR / "global.json").read_text(encoding="utf-8"))


def _puerta_de_usuario() -> str:
    return (casa() / ".claude" / "skills" / "encorelab" / "SKILL.md").read_text(encoding="utf-8")


def _envejecer(**campos) -> None:
    """Deja el registro de los comandos de usuario como si lo hubiera escrito otra versión u otro idioma."""
    archivo = casa() / ENCORE_DIR / "global.json"
    datos = {**_global(), **campos}
    archivo.write_text(json.dumps({k: v for k, v in datos.items() if v is not None}), encoding="utf-8")


def test_la_puesta_al_dia_automatica_usa_el_idioma_guardado_en_el_computador(zz_con_agentes, monkeypatch, tmp_path):
    en_zz, en_es = preparar(tmp_path / "en-zz", "--lang", "zz"), preparar(tmp_path / "en-es")
    gs.install(cli.AGENTS_ROOT, ["claude"])
    assert _global()["lang"] == "es" and MARCA not in _puerta_de_usuario()
    # el computador no tiene idioma guardado: se renueva en español, aunque el proyecto y la variable digan otro
    _envejecer(version="1.3.0")
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    assert run_cli(en_zz, "resume") == 0
    assert _global()["version"] == __version__ and _global()["lang"] == "es" and MARCA not in _puerta_de_usuario()
    # el computador está en «zz»: se renueva en «zz», aunque el proyecto y la variable digan español
    idioma.guardar_computador("zz")
    _envejecer(version="1.3.0")
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    assert run_cli(en_es, "resume") == 0
    assert _global()["version"] == __version__ and _global()["lang"] == "zz" and MARCA in _puerta_de_usuario()
    assert gs.status()["lang"] == "zz" and gs.status()["current"] is True
    assert gs.refresh_if_stale() is None                                     # al día y en su idioma: no hace nada


def test_la_puesta_al_dia_automatica_tambien_renueva_si_cambio_el_idioma_del_computador(zz_con_agentes):
    gs.install(cli.AGENTS_ROOT, ["claude"])
    assert gs.refresh_if_stale() is None
    idioma.guardar_computador("zz")                                          # por ejemplo, respondió la pregunta de `init`
    res = gs.refresh_if_stale()
    assert res and res["lang"] == "zz" and _global()["lang"] == "zz" and MARCA in _puerta_de_usuario()
    assert gs.refresh_if_stale() is None
    _envejecer(lang=None)                                                    # un registro de la 1.7.0 no anota idioma: español
    assert gs.status()["lang"] == "es"
    idioma.guardar_computador("es")
    assert gs.refresh_if_stale() is None and MARCA in _puerta_de_usuario()   # dice español y el computador también: nada
    _envejecer(version="99.0.0", lang="zz")                                  # lo instaló un kernel más nuevo: no se toca
    assert gs.refresh_if_stale() is None and _global()["lang"] == "zz"


def test_si_la_copia_falla_el_registro_conserva_el_idioma_anterior_y_se_reintenta(zz_con_agentes, monkeypatch):
    gs.install(cli.AGENTS_ROOT, ["claude"])
    idioma.guardar_computador("zz")
    with monkeypatch.context() as m:
        m.setattr(gs, "_put_skill", lambda *a, **k: (_ for _ in ()).throw(OSError(28, "disco lleno")))
        res = gs.refresh_if_stale()
        assert res and not res["ok"] and res["targets"][0]["error"]
    assert _global()["lang"] == "es" and gs.status()["lang"] == "es"         # no se da por hecho lo que no se copió
    res = gs.refresh_if_stale()                                              # el siguiente comando lo vuelve a intentar
    assert res and res["ok"] and _global()["lang"] == "zz" and MARCA in _puerta_de_usuario()


# ------------------------------------------------------------------ 3 · encorelab setup
def test_setup_guarda_el_idioma_que_alguien_eligio_y_lo_anota(zz_con_agentes, monkeypatch, capsys):
    assert cli.main(["setup", "--engine", "claude"]) == 0                    # nadie eligió: español, y no se guarda
    assert guardado() is None and _global()["lang"] == "es" and "⟦" not in capsys.readouterr().out
    assert cli.main(["setup", "--engine", "claude", "--lang", "zz"]) == 0    # con --lang
    assert guardado() == "zz\n" and _global()["lang"] == "zz" and MARCA in _puerta_de_usuario()
    assert "⟦" in capsys.readouterr().out                                    # y ya habla en él
    assert json.loads(_salida(capsys, "setup", "--status", "--json"))["lang"] == "zz"
    monkeypatch.setenv("ENCORELAB_LANG", "es")                               # con la variable: así lo pasan los instaladores
    assert cli.main(["setup", "--engine", "claude"]) == 0
    assert guardado() == "es\n" and _global()["lang"] == "es" and MARCA not in _puerta_de_usuario()
    assert cli.main(["setup", "--engine", "claude", "--lang", "ZZ"]) == 0    # --lang le gana a la variable
    assert guardado() == "zz\n" and _global()["lang"] == "zz"
    monkeypatch.delenv("ENCORELAB_LANG")
    assert cli.main(["setup", "--engine", "claude"]) == 0                    # ya tiene idioma: se queda con él
    assert guardado() == "zz\n" and _global()["lang"] == "zz" and MARCA in _puerta_de_usuario()


def _salida(capsys, *argv) -> str:
    capsys.readouterr()
    cli.main(list(argv))
    return capsys.readouterr().out


def test_setup_con_idioma_guardado_no_pregunta_y_lo_dice_en_una_linea(dos, persona, capsys):
    idioma.guardar_computador("zz")
    persona(nadie=True)
    out = _salida(capsys, "setup", "--engine", "claude")
    assert "⟦Idioma de este computador: zz. Para cambiarlo: encorelab lang es⟧" in out.splitlines()
    idioma.guardar_computador("es")
    out = _salida(capsys, "setup", "--engine", "claude")
    assert "Idioma de este computador: Español. Para cambiarlo: encorelab lang zz" in out.splitlines()
    assert "Idioma de este computador" not in _salida(capsys, "setup", "--status")
    assert "Idioma de este computador" not in _salida(capsys, "setup", "--engine", "claude", "--json")
    assert "Idioma de este computador" not in _salida(capsys, "setup", "--engine", "claude", "--lang", "es")


def test_con_un_solo_idioma_publicado_setup_no_dice_nada_del_idioma(idioma_falso, persona, capsys):
    persona(nadie=True)                                                      # así se entrega este paso: nada que elegir
    assert "dioma" not in _salida(capsys, "setup", "--engine", "claude") and guardado() is None
    idioma.guardar_computador("es")
    assert "dioma" not in _salida(capsys, "setup", "--engine", "claude")


def test_setup_uninstall_borra_tambien_el_idioma_guardado(dos, capsys):
    assert cli.main(["setup", "--engine", "claude", "--lang", "zz"]) == 0 and guardado() == "zz\n"
    assert json.loads(_salida(capsys, "setup", "--uninstall", "--json"))["lang_removed"] is True
    assert guardado() is None and not (casa() / ENCORE_DIR / "global.json").exists()
    idioma.guardar_computador("zz")                                          # sin comandos instalados, también se va
    assert cli.main(["setup", "--uninstall"]) == 0 and guardado() is None
    assert gs.uninstall()["lang_removed"] is False
    for _ in range(2):                                                       # con comandos instalados y sin ellos, se dice
        idioma.guardar_computador("zz")
        assert "idioma guardado" in _salida(capsys, "setup", "--uninstall")
        gs.install(cli.AGENTS_ROOT, ["claude"])
    assert "idioma" not in _salida(capsys, "setup", "--uninstall")           # si no había, no se nombra


def test_el_idioma_guardado_es_del_computador_y_no_de_un_proyecto(dos, tmp_path):
    assert "lang" in USER_LEVEL and USER_LEVEL[:3] == ("global.json", ".lock", "respaldos")
    hogar = casa()                                                           # alguien preparó su carpeta de usuario como proyecto
    assert cli.main(["setup", "--engine", "claude", "--lang", "zz"]) == 0
    installer.install(hogar, cli.AGENTS_ROOT, ["claude-code"])
    installer.uninstall(hogar)                                               # quitar ese proyecto no se lleva lo de `setup`
    assert guardado() == "zz\n" and (hogar / ENCORE_DIR / "global.json").exists()


# ------------------------------------------------------------------ la pregunta (decisión 5)
def test_la_pregunta_sale_en_los_idiomas_publicados_a_la_vez_y_es_lo_primero(tres, persona, capsys):
    preguntas = persona("3")
    assert cli.main(["setup", "--engine", "claude"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Language / Idioma / Idioma:\n  [1] English   [2] Español   [3] Português\n")
    assert preguntas == ["  > [2] "]                                         # la marcada es Español si el sistema no dice otra
    assert guardado() == "pt\n" and _global()["lang"] == "pt"                # la respuesta queda guardada
    assert "[pt] " in out.split("Português\n", 1)[1]                         # y lo que sigue ya sale en ese idioma
    persona(nadie=True)
    assert cli.main(["setup", "--engine", "claude"]) == 0                    # ya tiene idioma: no vuelve a preguntar


@pytest.mark.parametrize("sistema, marcada, tecleado, queda", [
    (None, 2, "", "es"),                     # Enter acepta la marcada
    ("pt_BR.UTF-8", 3, "", "pt"),            # el idioma del sistema solo marca la opción sugerida
    ("en_US.UTF-8", 1, "", "en"),
    ("en_US.UTF-8", 1, "2", "es"),
    ("ja_JP.UTF-8", 2, "", "es"),            # un sistema en un idioma que no se ofrece: Español
    ("C", 2, "1", "en"),
    (None, 2, "pt-BR", "pt"),                # valen el número, el código y las formas comunes
    (None, 2, "português", "pt"),
    (None, 2, "English", "en"),
])
def test_la_opcion_marcada_sale_del_sistema_y_enter_la_acepta(tres, persona, monkeypatch, capsys, sistema, marcada, tecleado, queda):
    preguntas = persona(tecleado)
    if sistema:
        monkeypatch.setenv("LANG", sistema)
    assert idioma.sugerido() == ("en", "es", "pt")[marcada - 1]
    assert cli.main(["setup", "--engine", "claude"]) == 0
    assert preguntas == [f"  > [{marcada}] "] and guardado() == f"{queda}\n"


_DE_WINDOWS = idioma._de_windows             # la de verdad: en las pruebas va tapada (conftest, `_sin_idioma_de_windows`)


@pytest.mark.parametrize("numero, codigo", [(0x0409, "en"), (0x0809, "en"), (0x0C0A, "es"), (0x080A, "es"), (0x0416, "pt"),
                                            (0x0816, "pt"), (0x040C, ""), (0, "")])
def test_en_windows_sin_variables_el_idioma_del_sistema_es_el_de_sus_pantallas(monkeypatch, numero, codigo):
    import ctypes
    import types

    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(variable, raising=False)
    kernel32 = types.SimpleNamespace(GetUserDefaultUILanguage=lambda: numero)
    with monkeypatch.context() as solo_aqui:   # `os.name` cambiado rompe `pathlib` en el otro sistema: solo mientras se pregunta
        solo_aqui.setattr(ctypes, "windll", types.SimpleNamespace(kernel32=kernel32), raising=False)
        solo_aqui.setattr(idioma, "_de_windows", _DE_WINDOWS)
        solo_aqui.setattr(idioma.os, "name", "nt")
        dice = idioma._del_sistema()
        solo_aqui.setenv("LANG", "pt_BR.UTF-8")                              # una variable puesta manda sobre Windows
        con_variable = idioma._del_sistema()
        solo_aqui.delenv("LANG")
        solo_aqui.setattr(kernel32, "GetUserDefaultUILanguage", lambda: 1 // 0)   # si Windows no contesta, no se cae
        sin_respuesta = idioma._del_sistema()
        solo_aqui.setattr(kernel32, "GetUserDefaultUILanguage", lambda: 0x0416)   # contestaría «pt», pero…
        solo_aqui.setattr(idioma.os, "name", "posix")                        # fuera de Windows no se le pregunta a nadie
        fuera = idioma._del_sistema()
    assert (dice, con_variable, sin_respuesta, fuera) == (codigo, "pt_BR.UTF-8", "", "")
    assert idioma._de_windows() == "" and idioma._del_sistema() == ""        # y en las pruebas va tapada


def test_la_pregunta_se_repite_hasta_tres_veces_y_despues_vale_la_marcada(tres, persona, monkeypatch, capsys):
    preguntas = persona("klingon", "9", "3")
    assert sw.ask_language() == "pt" and len(preguntas) == 3
    assert capsys.readouterr().out.count("Language / Idioma / Idioma:") == 3
    preguntas = persona("klingon", "0", "zz", "3")
    assert sw.ask_language() == "es" and len(preguntas) == 3                 # tres que no se entienden: la marcada
    monkeypatch.setattr("builtins.input", lambda prompt="": (_ for _ in ()).throw(EOFError()))
    monkeypatch.setenv("LC_ALL", "pt_BR.UTF-8")
    assert sw.ask_language() == "pt"                                         # nadie puede responder: la marcada


@pytest.mark.parametrize("argv, entorno", [
    (("setup", "--engine", "claude", "--yes"), {}),
    (("setup", "--engine", "claude", "--json"), {}),
    (("setup", "--status"), {}),
    (("setup", "--uninstall"), {}),
    (("setup", "--engine", "claude", "--lang", "pt"), {}),
    (("setup", "--engine", "claude"), {"ENCORELAB_LANG": "pt"}),
    (("init", "--yes"), {}),
    (("init", "--bare"), {}),
    (("init", "--lang", "en"), {}),
    (("init",), {"ENCORELAB_LANG": "pt"}),
    (("resume",), {}),                       # solo preguntan `setup` e `init`
    (("update",), {}),
    (("doctor",), {}),
])
def test_donde_no_se_pregunta_el_idioma(tres, persona, monkeypatch, tmp_path, capsys, argv, entorno):
    preguntas = persona("1")                                                 # el control: aquí mismo, `setup` sí pregunta
    assert cli.main(["setup", "--engine", "claude"]) == 0 and len(preguntas) == 1 and idioma.borrar_computador()
    capsys.readouterr()
    persona(nadie=True)
    for variable, valor in entorno.items():
        monkeypatch.setenv(variable, valor)
    assert run_cli(tmp_path, *argv) in (0, 1)
    assert "Language / Idioma" not in capsys.readouterr().out


@pytest.mark.parametrize("comando", ["setup", "init"])
def test_sin_una_persona_en_la_terminal_nunca_se_pregunta(tres, persona, monkeypatch, tmp_path, capsys, comando):
    argv = (comando, "--engine", "claude") if comando == "setup" else (comando,)
    uno, dos_, tres_ = (tmp_path / nombre for nombre in ("uno", "dos", "tres"))
    for carpeta in (uno, dos_, tres_):
        carpeta.mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt="": pytest.fail(f"preguntó: {prompt!r}"))
    assert not machine.person_at_terminal()                                  # así corre CI o una tubería
    assert run_cli(uno, *argv) == 0
    assert "Language / Idioma" not in capsys.readouterr().out and guardado() is None      # español, y nada guardado
    assert comando == "setup" or estado(uno)["lang"] == "es"
    persona(nadie=True, de_verdad=True)                                      # una terminal de verdad…
    assert machine.person_at_terminal()
    monkeypatch.setenv("CLAUDECODE", "1")                                    # …pero dentro de un asistente
    assert not machine.person_at_terminal()
    assert run_cli(dos_, *argv) == 0
    assert "Language / Idioma" not in capsys.readouterr().out and guardado() is None
    monkeypatch.delenv("CLAUDECODE")                                         # y con la persona de verdad, sí
    preguntas = persona("1", de_verdad=True)
    assert run_cli(tres_, *argv) == 0
    assert preguntas == ["  > [2] "] and guardado() == "en\n"


# ------------------------------------------------------------------ 4 · encorelab init
@pytest.mark.parametrize("modo", ["--yes", "--bare"])
def test_init_lang_prepara_el_proyecto_en_ese_idioma(dos, tmp_path, capsys, modo):
    root = tmp_path / "nuevo"
    root.mkdir()
    assert run_cli(root, "init", modo, "--lang", "zz") == 0
    st = estado(root)
    assert (st["lang"], st["chat_language"], st["doc_language"]) == ("zz", "zz", "zz")    # parten iguales al elegido
    assert "⟦" in capsys.readouterr().out                                    # y ya habló en él
    assert guardado() is None                                                # --lang no es la pregunta: el computador no cambia
    assert run_cli(root, "resume") == 0 and idioma.activo() == "zz"
    otro = tmp_path / "a-mano"                                               # …salvo que se pasen a mano
    otro.mkdir()
    assert run_cli(otro, "init", modo, "--lang", "zz", "--chat-language", "pt", "--doc-language", "en") == 0
    st = estado(otro)
    assert (st["lang"], st["chat_language"], st["doc_language"]) == ("zz", "pt", "en")
    tercero = tmp_path / "abreviada"                                         # una opción abreviada también se entiende
    tercero.mkdir()
    assert run_cli(tercero, "init", modo, "--lan=zz") == 0 and estado(tercero)["lang"] == "zz"


@pytest.mark.parametrize("modo", ["--yes", "--bare"])
def test_un_proyecto_nuevo_sin_idioma_pedido_sale_en_el_de_la_variable_o_el_del_computador(dos, monkeypatch, tmp_path, modo):
    for nombre, variable, computador, esperado in (("a", None, None, "es"), ("b", None, "zz", "zz"), ("c", "zz", "es", "zz"),
                                                   ("d", "es", "zz", "es")):
        root = tmp_path / nombre
        root.mkdir()
        idioma.guardar_computador(computador) if computador else idioma.borrar_computador()
        with monkeypatch.context() as m:
            if variable:
                m.setenv("ENCORELAB_LANG", variable)
            assert run_cli(root, "init", modo) == 0
        st = estado(root)
        assert (st["lang"], st["chat_language"], st["doc_language"]) == (esperado,) * 3, nombre
        assert guardado() == (f"{computador}\n" if computador else None)     # `init` sin pregunta no escribe el computador


def test_init_pregunta_solo_si_el_computador_no_tiene_idioma_y_guarda_la_respuesta_en_los_dos(tres, persona, tmp_path, capsys):
    uno, otro = tmp_path / "uno", tmp_path / "otro"
    uno.mkdir()
    otro.mkdir()
    preguntas = persona("3")
    assert run_cli(uno, "init") == 0
    out = capsys.readouterr().out
    assert out.startswith("Language / Idioma / Idioma:\n  [1] English   [2] Español   [3] Português\n")   # lo primero
    assert preguntas == ["  > [2] "]
    st = estado(uno)
    assert (st["lang"], st["chat_language"], st["doc_language"]) == ("pt", "pt", "pt") and anotado(uno)["lang"] == "pt"
    assert guardado() == "pt\n"                                              # vale para este proyecto y para los que vengan
    persona(nadie=True)                                                      # el computador ya tiene idioma: no pregunta
    assert run_cli(otro, "init") == 0
    assert estado(otro)["lang"] == "pt" and "Language / Idioma" not in capsys.readouterr().out
    assert run_cli(uno, "init", "--force") == 0                              # un proyecto ya preparado tampoco pregunta
    assert estado(uno)["lang"] == "pt"


def test_init_cancelado_en_la_pregunta_siguiente_no_guarda_el_idioma(tres, persona, monkeypatch, tmp_path):
    persona("3")
    real = sw.UI.ask
    monkeypatch.setattr(sw.UI, "ask", lambda self, *a, **k: (_ for _ in ()).throw(KeyboardInterrupt()))
    assert run_cli(tmp_path, "init") == 130
    assert guardado() is None and not (tmp_path / ENCORE_DIR / "state.json").exists()
    monkeypatch.setattr(sw.UI, "ask", real)


@pytest.mark.parametrize("modo", [("--yes",), ("--force", "--yes"), ("--bare",), ("--bare", "--force")])
def test_init_lang_no_cambia_un_proyecto_que_ya_esta_en_otro_idioma(zz_con_agentes, tmp_path, capsys, modo):
    en_es, en_zz = preparar(tmp_path / "en-es"), preparar(tmp_path / "en-zz", "--lang", "zz")
    def las_reglas():                        # hasta la marca de cierre: la plantilla de «zz» trae su marca después
        return [(root / "CLAUDE.md").read_text(encoding="utf-8").split(BLOCK_END)[0] for root in (en_es, en_zz)]
    antes = las_reglas()
    capsys.readouterr()
    assert run_cli(en_es, "init", *modo, "--lang", "zz") in (0, 1)           # sin --force, `init` no rehace nada
    out = capsys.readouterr().out
    assert "Este proyecto ya está en Español y --lang no lo cambia. Para cambiarlo: encorelab lang zz" in out
    assert "⟦" not in out and estado(en_es)["lang"] == "es" and anotado(en_es)["lang"] == "es"
    assert run_cli(en_zz, "init", *modo, "--lang", "es") in (0, 1)
    assert "⟦Este proyecto ya está en zz y --lang no lo cambia. Para cambiarlo: encorelab lang es⟧" in capsys.readouterr().out
    assert estado(en_zz)["lang"] == "zz" and anotado(en_zz)["lang"] == "zz"
    assert antes == las_reglas() and antes[1].splitlines()[1].startswith("⟦EncoreLab siempre le responde")
    assert MARCA in (en_zz / ".claude" / "skills" / "encorelab" / "SKILL.md").read_text(encoding="utf-8")
    assert run_cli(en_es, "init", *modo, "--lang", "es") in (0, 1)           # pedir el que ya tiene no dice nada
    assert "--lang no lo cambia" not in capsys.readouterr().out


def test_un_proyecto_de_la_1_7_0_es_espanol_y_no_cambia_solo(zz_con_agentes, monkeypatch, tmp_path, capsys):
    root = preparar(tmp_path / "viejo")
    for archivo in (root / ENCORE_DIR / "state.json", root / MANIFEST):      # como lo dejó la 1.7.0: sin el campo
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        del datos["lang"]
        archivo.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setenv("ENCORELAB_LANG", "zz")                               # todo lo demás dice otro idioma
    idioma.guardar_computador("zz")
    capsys.readouterr()
    assert run_cli(root, "resume") == 0 and idioma.activo() == "es"
    assert "⟦" not in capsys.readouterr().out
    assert run_cli(root, "state", "set", "user_name=Ana") == 0               # guardar el estado no le pone idioma
    assert "lang" not in estado(root) and estado(root)["user_name"] == "Ana"
    assert StateMachine(root).state.get("lang") is None
    assert run_cli(root, "update") == 0 and run_cli(root, "init", "--force", "--yes") == 0
    assert "lang" not in estado(root) and anotado(root)["lang"] == "es"      # sigue en español: lo anota el registro
    assert MARCA not in (root / ".claude" / "skills" / "encorelab" / "SKILL.md").read_text(encoding="utf-8")
    assert reglas(root)[1] == REGLA.format("español")
    assert "⟦" not in capsys.readouterr().out


# ------------------------------------------------------------------ 5 · las reglas del asistente (decisión 6)
def test_las_reglas_del_asistente_empiezan_con_el_idioma_en_que_responde(tmp_path):
    root = preparar(tmp_path / "p", "--secondary", "codex")
    for archivo in ("CLAUDE.md", "AGENTS.md"):
        bloque = reglas(root, archivo)
        assert bloque[:3] == [BLOCK_BEGIN, REGLA.format("español"), ""], archivo           # la primera línea del bloque
        assert bloque[3].startswith("# EncoreLab")
    otro = preparar(tmp_path / "q", "--chat-language", "pt", "--doc-language", "en")
    assert reglas(otro)[1] == REGLA.format("portugués")                      # sale de `chat_language`, no del de los documentos


@pytest.mark.parametrize("escrito, nombre", [("es", "español"), ("en", "inglés"), ("pt", "portugués"), ("pt-BR", "portugués"),
                                             ("English", "inglés"), ("", "español"), (None, "español"),
                                             ("fr", "fr"), ("  alemán  de Suiza ", "alemán de Suiza")])
def test_el_nombre_del_idioma_va_con_textos_propios_y_cualquier_otro_tal_cual(idioma_falso, escrito, nombre):
    assert installer.chat_language_name(escrito) == nombre
    assert installer.language_rule(escrito) == REGLA.format(nombre)
    assert REGLA.format(nombre) in installer.policy_block("docs", "docs/forward", True, escrito).splitlines()[1]
    idioma.usar("zz")                                                        # en otro idioma, con los textos de ese idioma
    conocido = nombre in ("español", "inglés", "portugués")
    assert installer.chat_language_name(escrito) == (f"⟦{nombre}⟧" if conocido else nombre)
    assert installer.language_rule(escrito) == "⟦" + REGLA.format(f"⟦{nombre}⟧" if conocido else nombre) + "⟧"


def test_las_reglas_se_escriben_en_el_idioma_del_proyecto(dos, monkeypatch, tmp_path):
    root = preparar(tmp_path / "p", "--lang", "zz", "--chat-language", "en")
    assert reglas(root)[1] == "⟦" + REGLA.format("⟦inglés⟧") + "⟧"
    monkeypatch.setenv("ENCORELAB_LANG", "es")                               # aunque quien instale hable otro idioma
    idioma.usar("es")
    (root / "CLAUDE.md").unlink()
    installer.install(root, cli.AGENTS_ROOT, ["claude-code"])
    assert reglas(root)[1] == "⟦" + REGLA.format("⟦inglés⟧") + "⟧" and idioma.activo() == "es"
    assert idioma.en_idioma("zz", lambda: idioma.texto("setup_wizard.ask_language.idioma")) == "⟦Idioma⟧"
    assert idioma.activo() == "es" and idioma.texto("setup_wizard.ask_language.idioma") == "Idioma"
    with pytest.raises(RuntimeError):                                        # y si algo falla adentro, el idioma vuelve
        idioma.en_idioma("zz", lambda: (_ for _ in ()).throw(RuntimeError()))
    assert idioma.activo() == "es"


def test_las_reglas_se_rehacen_si_cambia_el_idioma_en_que_responde(tmp_path, capsys):
    root = preparar(tmp_path / "p", "--secondary", "codex")
    claude = root / "CLAUDE.md"
    claude.write_bytes(b"# Mis reglas\r\n\r\n" + claude.read_bytes().replace(b"\n", b"\r\n") + b"\r\nAl final, lo mio.\r\n")
    capsys.readouterr()
    assert run_cli(root, "state", "set", "chat_language=pt") == 0
    assert "Las reglas de tu asistente ya dicen ese idioma: CLAUDE.md, AGENTS.md" in capsys.readouterr().out
    for archivo in ("CLAUDE.md", "AGENTS.md"):
        assert reglas(root, archivo)[1] == REGLA.format("portugués")
    crudo = claude.read_bytes()                                              # lo de la persona y sus fines de línea, intactos
    assert crudo.startswith(b"# Mis reglas\r\n\r\n") and crudo.endswith(b"\r\nAl final, lo mio.\r\n")
    assert b"\n" not in crudo.replace(b"\r\n", b"")
    # AGENTS.md era entero de EncoreLab: sigue siéndolo para el registro, y `update` no lo da por editado
    assert installer._matches(root / "AGENTS.md", anotado(root)["files"]["AGENTS.md"])
    assert run_cli(root, "state", "set", "doc_language=en") == 0             # otro campo no rehace nada
    assert "Las reglas de tu asistente" not in capsys.readouterr().out and installer.refresh_rules(root) == []
    assert run_cli(root, "state", "set", "chat_language=klingon") == 0       # cualquier otro idioma se muestra tal cual
    assert reglas(root)[1] == REGLA.format("klingon")
    # `init` con --chat-language sobre el proyecto ya preparado: también, con y sin asistente
    assert run_cli(root, "init", "--bare", "--force", "--chat-language", "en") == 0 and reglas(root)[1] == REGLA.format("inglés")
    assert run_cli(root, "init", "--force", "--yes", "--chat-language", "es") == 0
    assert reglas(root)[1] == REGLA.format("español") and reglas(root, "AGENTS.md")[1] == REGLA.format("español")
    assert estado(root)["lang"] == "es"                                      # el idioma del proyecto no es ese campo


def test_rehacer_las_reglas_no_crea_ni_toca_lo_que_no_es_suyo(tmp_path):
    assert installer.refresh_rules(tmp_path) == []                           # sin agentes instalados no hay reglas
    root = preparar(tmp_path / "p")
    (root / "CLAUDE.md").unlink()                                            # la persona lo borró: no vuelve solo
    proyecto_en(root, "es")
    sm = StateMachine(root)
    sm.state["chat_language"] = "pt"
    sm.save()
    assert installer.refresh_rules(root) == [] and not (root / "CLAUDE.md").exists()
    (root / "CLAUDE.md").write_text("# Solo lo mío, sin bloque de EncoreLab\n", encoding="utf-8")
    assert installer.refresh_rules(root) == []
    assert (root / "CLAUDE.md").read_text(encoding="utf-8") == "# Solo lo mío, sin bloque de EncoreLab\n"


def test_resume_muestra_la_misma_regla_del_idioma(dos, tmp_path, capsys):
    root = preparar(tmp_path / "p")
    capsys.readouterr()
    assert run_cli(root, "resume") == 0
    lineas = capsys.readouterr().out.splitlines()
    assert lineas[2] == REGLA.format("español") == reglas(root)[1] and lineas[3] == ""    # después de «Ruta:»
    assert run_cli(root, "state", "set", "chat_language=pt") == 0
    capsys.readouterr()
    assert run_cli(root, "resume") == 0
    assert capsys.readouterr().out.splitlines()[2] == REGLA.format("portugués") == reglas(root)[1]
    assert run_cli(root, "resume", "--json") == 0
    vista = json.loads(capsys.readouterr().out)
    assert (vista["lang"], vista["chat_language"]) == ("es", "pt")
    en_zz = preparar(tmp_path / "q", "--lang", "zz")
    capsys.readouterr()
    assert run_cli(en_zz, "resume") == 0
    assert capsys.readouterr().out.splitlines()[2] == "⟦" + REGLA.format("zz") + "⟧" == reglas(en_zz)[1]


def test_resume_de_una_ruta_a_la_medida_tambien_la_muestra(tmp_path, capsys):
    from encorelab import assisted
    from tests.test_medida17 import interview, start, sub
    root = sub(tmp_path, "proyecto")
    interview(root, "saber si mi sistema de ventas es seguro")
    assisted.do_propose(root, cli.AGENTS_ROOT)
    assisted.do_accept(root, cli.AGENTS_ROOT, by="human", via="asistente")
    start(root)
    assert run_cli(root, "state", "set", "chat_language=en") == 0
    capsys.readouterr()
    assert run_cli(root, "resume") == 0
    lineas = capsys.readouterr().out.splitlines()
    assert lineas[1].startswith("Ruta: a la medida") and lineas[2] == REGLA.format("inglés") and lineas[3] == ""


# ------------------------------------------------------------------ de quién es una carpeta de agente
def test_una_copia_del_paquete_en_otro_idioma_es_de_encorelab(zz_con_agentes, tmp_path):
    es, zz = cli.AGENTS_ROOT, zz_con_agentes
    origen = next(p.parent for p in sorted(es.rglob("SKILL.md")) if p.parent.name == "encorelab")
    gemela = zz / origen.relative_to(es)
    assert installer.other_languages(es, origen) == [gemela] and installer.other_languages(zz, gemela) == [origen]
    assert installer.other_languages(tmp_path, origen) == []                 # no sale de esa carpeta de agentes
    dest = tmp_path / ".claude" / "skills" / "encorelab"
    shutil.copytree(gemela, dest)                                            # lo que hay es la copia en «zz», sin registro
    assert installer._dir_state(tmp_path, dest, origen, {}) == "foreign"
    assert installer._dir_state(tmp_path, dest, origen, {}, es) == "owned"
    assert gs._state(dest, origen, {}) != "owned" and gs._state(dest, origen, {}, es) == "owned"
    with open(dest / "SKILL.md", "a", encoding="utf-8") as fh:
        fh.write("una nota de la persona\n")                                 # editada a mano: ya no es de EncoreLab
    assert installer._dir_state(tmp_path, dest, origen, {}, es) == "foreign" and gs._state(dest, origen, {}, es) != "owned"


def test_los_comandos_de_usuario_en_otro_idioma_no_se_toman_por_editados(zz_con_agentes):
    assert cli.main(["setup", "--engine", "claude", "--lang", "zz"]) == 0 and MARCA in _puerta_de_usuario()
    (casa() / ENCORE_DIR / "global.json").unlink()                           # se perdió el registro de lo instalado
    res = gs.install(cli.AGENTS_ROOT, ["claude"], lang="es")
    assert res["ok"] and res["targets"][0]["kept"] == [] and MARCA not in _puerta_de_usuario()
    assert guardado() == "zz\n"                                              # y sin `save_lang` el idioma guardado no cambia


# ------------------------------------------------------------------ 6 · encorelab upgrade
@pytest.fixture
def pypi(monkeypatch):
    """PyPI de mentira: ninguna prueba sale a internet ni corre pipx de verdad."""
    caja = {"version": __version__, "requires_python": ">=3.9", "calls": [], "after": "99.0.0", "doors": []}
    monkeypatch.setattr(up, "_fetch", lambda url: json.dumps({"info": caja}).encode())
    monkeypatch.setattr(up, "_run", lambda cmd: caja["calls"].append(cmd) or 0)
    monkeypatch.setattr(up, "installed_now", lambda: caja["after"])
    monkeypatch.setattr(up, "_refresh_doors", lambda: list(caja["doors"]))
    monkeypatch.setattr(up, "installer", lambda: {"name": "pipx", "auto": True, "command": ["pipx", "upgrade", "encorelab"],
                                                  "again": ["pipx", "install", "--force", "encorelab"]})
    fingir_sistema(monkeypatch, "posix")
    return caja


AVISO = "este computador sigue en español. Para cambiar de idioma: encorelab lang zz"


def test_upgrade_deja_el_computador_en_espanol_y_dice_como_cambiarlo(dos, pypi, tmp_path, capsys):
    assert gs.language_hint() == AVISO
    assert run_cli(tmp_path, "upgrade") == 0                                 # ya tiene la última versión
    assert f"  {AVISO}" in capsys.readouterr().out.splitlines() and guardado() is None      # no elige por nadie
    pypi["version"] = "99.0.0"                                               # hay una nueva y se instala
    assert run_cli(tmp_path, "upgrade") == 0
    out = capsys.readouterr().out
    assert out.count(AVISO) == 1 and guardado() is None
    pypi["doors"] = [f"{gs.NOTICE} comandos de usuario actualizados", f"{gs.NOTICE} {AVISO}"]   # ya lo dijo la versión nueva
    assert run_cli(tmp_path, "upgrade") == 0
    assert capsys.readouterr().out.count(AVISO) == 1
    assert run_cli(tmp_path, "upgrade", "--check") == 0                      # solo mirar si hay una nueva no dice nada
    assert AVISO not in capsys.readouterr().out
    idioma.guardar_computador("es")                                          # ya eligió: no se le repite
    pypi["version"], pypi["doors"] = __version__, []
    assert gs.language_hint() is None and run_cli(tmp_path, "upgrade") == 0
    assert "encorelab lang" not in capsys.readouterr().out


def test_con_un_solo_idioma_publicado_upgrade_no_dice_nada_del_idioma(idioma_falso, pypi, tmp_path, capsys):
    assert gs.language_hint() is None and run_cli(tmp_path, "upgrade") == 0
    assert "encorelab lang" not in capsys.readouterr().out
    assert up.run()["notes"] == []


def test_la_puesta_al_dia_automatica_tambien_lo_dice_una_vez(dos, tmp_path, capsys):
    gs.install(cli.AGENTS_ROOT, ["claude"])
    _envejecer(version="1.3.0")
    shutil.rmtree(casa() / ".claude" / "skills" / "encoreidea")              # la versión nueva trae algo que renovar
    capsys.readouterr()
    assert run_cli(tmp_path, "rutas") == 0
    err = capsys.readouterr().err.splitlines()
    assert f"{gs.NOTICE} {AVISO}" in err and all(l.startswith(gs.NOTICE) for l in err)    # así la reconoce `upgrade`
    assert run_cli(tmp_path, "rutas") == 0 and capsys.readouterr().err == ""               # ya está al día: no se repite


# ------------------------------------------------------------------ 7 · un idioma que no está publicado
@pytest.mark.parametrize("comando", [("setup", "--engine", "claude"), ("init", "--yes"), ("init", "--bare")])
@pytest.mark.parametrize("pedido", ["zz", "klingon", "pt"])
def test_un_idioma_sin_publicar_en_lang_es_un_error_que_muestra_los_que_hay(idioma_falso, tmp_path, capsys, comando, pedido):
    assert run_cli(tmp_path, *comando, "--lang", pedido) == 2                # «zz» existe, pero no está publicado
    salida = capsys.readouterr()
    assert salida.err == f"✗ no tengo el idioma «{pedido}». Los que hay: es (Español)\n" and salida.out == ""
    assert guardado() is None and not (tmp_path / ENCORE_DIR).exists() and not (casa() / ENCORE_DIR).exists()


def test_el_error_del_idioma_muestra_todos_los_publicados_y_se_aceptan_las_formas_comunes(tres, tmp_path, capsys):
    assert cli.main(["setup", "--engine", "claude", "--lang", "klingon"]) == 2
    assert capsys.readouterr().err == "✗ no tengo el idioma «klingon». Los que hay: en (English), es (Español), pt (Português)\n"
    for escrito, codigo in (("pt-BR", "pt"), ("português", "pt"), ("es-CL", "es"), ("english", "en"), ("EN", "en")):
        assert cli.main(["setup", "--engine", "claude", "--lang", escrito]) == 0 and guardado() == f"{codigo}\n", escrito
    root = tmp_path / "p"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--lang", "pt_BR.UTF-8") == 0 and estado(root)["lang"] == "pt"


# ------------------------------------------------------------------ lo que se entrega
def test_este_paso_se_entrega_con_un_solo_idioma_publicado_y_sin_idiomas_de_prueba():
    assert idioma.PUBLICADOS == ("es",) and idioma.disponibles() == ("es",) and idioma.opciones() == ("es",)
    assert {p.name for p in idioma._PAQUETE.iterdir() if p.is_dir()} <= {"es", "en", "pt"}   # ninguno inventado
    assert json.loads((idioma._PAQUETE.parent / "schemas" / "state.schema.json").read_text(encoding="utf-8"))["properties"]["lang"] == {"type": "string"}
    fresco = StateMachine.fresh(project="x")
    assert (fresco["lang"], fresco["chat_language"], fresco["doc_language"]) == ("es", "es", "es")
    assert list(fresco).index("lang") + 1 == list(fresco).index("chat_language")


def test_los_agentes_de_un_proyecto_en_otro_idioma_no_se_toman_por_editados(zz_con_agentes, tmp_path):
    root = preparar(tmp_path / "p", "--lang", "zz")
    puerta = root / ".claude" / "skills" / "encorelab" / "SKILL.md"
    assert MARCA in puerta.read_text(encoding="utf-8")
    (root / MANIFEST).unlink()                                               # se perdió el registro de lo instalado
    res = installer.install(root, cli.AGENTS_ROOT, ["claude-code"], refresh=True)      # y se copian los de otro idioma
    assert res["kept"] == [] and MARCA not in puerta.read_text(encoding="utf-8")
    with open(puerta, "a", encoding="utf-8") as fh:
        fh.write("una nota de la persona\n")                                 # lo que la persona editó sí se conserva
    (root / MANIFEST).unlink()
    res = installer.install(root, zz_con_agentes, ["claude-code"], refresh=True)
    assert res["kept"] == [".claude/skills/encorelab"] and "una nota de la persona" in puerta.read_text(encoding="utf-8")


# ------------------------------------------------------------------ 8 · un paquete que no trae los agentes en español
@pytest.fixture
def solo_zz(zz_con_agentes, monkeypatch):
    """Como queda un paquete exportado en «zz»: viajan los mensajes de los dos idiomas, pero solo los agentes de «zz»."""
    monkeypatch.setattr(idioma, "_PAQUETE", idioma.RAIZ)
    assert not (idioma.RAIZ / "es" / "skills").exists()
    return zz_con_agentes


def test_sin_los_agentes_en_espanol_la_referencia_es_el_catalogo_que_viaja(solo_zz):
    for codigo in ("es", "zz", None):                                        # para cualquier idioma vale el que hay
        assert idioma.carpeta_agentes(codigo) == solo_zz
    assert not idioma.carpeta_skills("es").exists()                          # la de un idioma sigue siendo la suya: lo usa `export`
    assert installer.other_languages(solo_zz, solo_zz / "core") == []        # no hay otra copia con que comparar
    shutil.rmtree(solo_zz)                                                   # el paquete para claude.ai: no viaja ninguno
    assert idioma.carpeta_agentes("zz") == idioma.carpeta_agentes("es") == idioma.RAIZ / "es" / "skills"


def test_los_comandos_de_usuario_se_renuevan_sin_los_agentes_en_espanol(solo_zz):
    gs.install(solo_zz, ["claude"], lang="es")
    _envejecer(version="1.3.0")
    shutil.rmtree(casa() / ".claude" / "skills" / "encoreidea")
    res = gs.refresh_if_stale()                                              # el computador está en español, que no viaja
    assert res and res["ok"] and _global()["version"] == __version__ and MARCA in _puerta_de_usuario()
    assert (casa() / ".claude" / "skills" / "encoreidea" / "SKILL.md").exists() and gs.refresh_if_stale() is None


def test_un_plugin_en_otro_idioma_no_deja_los_comandos_del_computador_mal_anotados(zz_con_agentes, monkeypatch):
    """El computador está en español y corre un plugin en «zz» más nuevo que los comandos instalados: los renueva con lo
    que trae y anota «zz», no español. Así el programa instalado los devuelve al español, y el plugin no insiste."""
    gs.install(cli.AGENTS_ROOT, ["claude"], lang="es")
    espanol = _puerta_de_usuario()
    _envejecer(version="1.3.0")
    with monkeypatch.context() as m:                                         # dentro del plugin: solo viaja «zz»
        m.setattr(idioma, "del_paquete", lambda: "zz")
        m.setattr(idioma, "carpeta_agentes", lambda codigo=None: zz_con_agentes)
        res = gs.refresh_if_stale()
        assert res and MARCA in _puerta_de_usuario() and _global()["lang"] == "zz"
        assert gs.refresh_notice(res) and gs.language_hint() is None         # no ofrece un idioma que no trae
    assert gs.language_hint()
    assert gs.refresh_if_stale()["ok"] and _puerta_de_usuario() == espanol and _global()["lang"] == "es"
    with monkeypatch.context() as m:
        m.setattr(idioma, "del_paquete", lambda: "zz")
        m.setattr(idioma, "carpeta_agentes", lambda codigo=None: zz_con_agentes)
        assert gs.refresh_if_stale() is None and _puerta_de_usuario() == espanol


@pytest.mark.parametrize("falla", [PermissionError(13, "sin permiso"), RuntimeError("sin carpeta de usuario")])
def test_si_el_idioma_del_computador_no_se_puede_guardar_init_igual_termina(tres, persona, monkeypatch, tmp_path, capsys, falla):
    """Antes el proyecto quedaba con su ``state.json`` y sin agentes, y repetir ``init`` decía «ya está preparado»."""
    def no_se_puede(_):
        raise falla
    monkeypatch.setattr(sw, "guardar_computador", no_se_puede)
    persona("3")
    assert run_cli(tmp_path, "init") == 0
    assert estado(tmp_path)["lang"] == "pt" and anotado(tmp_path)["agents"] and guardado() is None
    out = capsys.readouterr().out
    assert "no pude guardarlo para tu computador" in out and "encorelab lang pt" in out

@pytest.fixture
def exportado(tmp_path_factory):
    """El programa de verdad copiado a otra carpeta, como viaja en un plugin exportado en «zz»: sin los agentes en
    español. Devuelve una función que corre un comando ahí, en un proceso aparte."""
    lib = tmp_path_factory.mktemp("plugin") / "lib"
    paquete = lib / "encorelab"
    shutil.copytree(Path(idioma.__file__).parent, paquete, ignore=shutil.ignore_patterns("__pycache__", "locales"))
    idioma_de_prueba(paquete / "locales")
    shutil.copytree(idioma.carpeta_skills("es"), paquete / "locales" / "zz" / "skills")
    for skill in (paquete / "locales" / "zz" / "skills").rglob("SKILL.md"):
        with open(skill, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"\n{MARCA}\n")
    publicar_en(paquete, "zz")

    def correr(root: Path, *argv, lang="zz"):
        env = {**os.environ, "PYTHONPATH": str(lib), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        env["ENCORELAB_LANG"] = lang                                         # así lo deja el lanzador del paquete
        return subprocess.run([sys.executable, "-m", "encorelab", "--root", str(root), *argv], env=env, cwd=str(lib),
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    return correr


@pytest.mark.parametrize("lang", ["zz", "es"])
def test_un_paquete_exportado_sin_los_agentes_en_espanol_funciona_entero(exportado, tmp_path, lang):
    """``init`` fallaba aquí con «No encuentro la carpeta de agentes». También un proyecto en español tiene que andar.

    Lo que no hace con un proyecto en español es prepararlo ni ponerlo al día: le dejaría los agentes en otro idioma.
    """
    root = tmp_path / "p"
    root.mkdir()

    def bien(*argv):
        r = exportado(root, *argv, lang=lang)
        assert r.returncode == 0, (argv, r.stdout, r.stderr)
        return r.stdout
    if lang == "zz":
        bien("init", "--yes", "--primary", "claude", "--secondary", "none")
    else:
        preparar(root)                                                       # lo preparó el EncoreLab instalado
    puerta = root / ".claude" / "skills" / "encorelab" / "SKILL.md"
    assert (MARCA in puerta.read_text(encoding="utf-8")) is (lang == "zz")
    assert estado(root)["lang"] == lang == anotado(root)["lang"]
    hay = set(anotado(root)["agents"])
    if lang == "zz":
        bien("update")
    else:
        antes = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        r = exportado(root, "update", lang=lang)
        assert r.returncode == 1 and "encorelab lang zz --project-only" in r.stderr, (r.stdout, r.stderr)
        assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == antes
    assert set(anotado(root)["agents"]) == hay and {"encorelab", "encore-scout"} <= hay      # nada se dio por retirado
    dice = bien("agents", "show", "encorelab")                               # el instalado en el proyecto
    assert (MARCA in dice) is (lang == "zz") and "encore-scout" in bien("agents", "list")
    bien("agents", "doctor")
    assert json.loads(bien("rutas", "medida", "--json"))                     # la ruta a la medida se arma con ese catálogo
    assert "medida" in bien("rutas")
    bien("setup", "--engine", "claude")
    assert MARCA in _puerta_de_usuario()
    _envejecer(version="1.3.0")
    shutil.rmtree(casa() / ".claude" / "skills" / "encoreidea")
    bien("resume")                                                           # la puesta al día automática
    assert _global()["version"] == __version__ and (casa() / ".claude" / "skills" / "encoreidea").is_dir()


# ------------------------------------------------------------------ 9 y 10 · lo mismo que decide el bloqueo
def test_un_proyecto_preparado_manda_siempre_y_sin_anotar_idioma_es_espanol(tres, monkeypatch, tmp_path):
    """El bloqueo (``hooks/check_policy.py``) decide su idioma sin importar el paquete: los dos tienen que coincidir."""
    from encorelab.hooks import check_policy
    base = tmp_path / ".encorelab"
    base.mkdir()
    monkeypatch.setenv("ENCORELAB_LANG", "pt")                               # la variable y el computador dicen otro
    idioma.guardar_computador("en")
    for state, manifest, esperado, origen in (
            (None, None, "pt", "variable"),                                  # sin preparar: manda la variable
            (None, {"lang": "en"}, "pt", "variable"),                        # agentes sin estado: tampoco está preparado
            ({}, None, "es", "proyecto"), ({}, {"lang": "en"}, "es", "proyecto"),      # uno de la 1.7.0: español
            ({"lang": "klingon"}, None, "es", "proyecto"),
            ({"lang": "en"}, {"lang": "pt"}, "en", "proyecto"),
            ("dañado", {"lang": "en"}, "en", "proyecto"),                    # el registro de lo instalado, campo `lang`
            ("dañado", {}, "es", "proyecto"), ("dañado", None, "es", "proyecto")):
        for archivo, datos in (("state.json", state), ("manifest.json", manifest)):
            (base / archivo).unlink() if (base / archivo).exists() else None
            if datos is not None:
                (base / archivo).write_text("{ cortado" if datos == "dañado" else json.dumps(datos), encoding="utf-8")
        assert idioma.decidir("proyecto", tmp_path) == (esperado, origen), (state, manifest)
        if hasattr(check_policy, "hook_lang"):                               # llega con el área «exportar»
            assert check_policy.hook_lang(tmp_path) == esperado, (state, manifest)


def test_decidir_el_idioma_nunca_hace_caer_un_comando(monkeypatch, tmp_path, capsys):
    def sin_carpeta(*_):
        raise RuntimeError("Could not determine home directory.")
    with monkeypatch.context() as m:                                         # un contenedor: un usuario sin carpeta
        m.setattr(Path, "home", sin_carpeta)
        assert idioma.decidir("proyecto", tmp_path) == idioma.decidir("computador") == ("es", "defecto")
        assert run_cli(tmp_path, "rutas") == 0
    (tmp_path / ".encorelab").mkdir()
    (tmp_path / ".encorelab" / "state.json").write_text("[" * 200000, encoding="utf-8")      # dañado de la peor forma
    assert idioma.del_proyecto(tmp_path) == "es"
    monkeypatch.setattr(Path, "exists", lambda self, **k: (_ for _ in ()).throw(PermissionError(13, "sin permiso")))
    assert idioma.del_proyecto(tmp_path / "otra") is None                    # una carpeta que no se puede abrir


@pytest.mark.parametrize("comando", ["setup", "init"])
def test_lang_vacio_es_un_error_y_no_lo_mismo_que_no_pedirlo(tmp_path, capsys, comando):
    assert run_cli(tmp_path, comando, "--lang", "") == 2
    assert "Los que hay: es (Español)" in capsys.readouterr().err and not (casa() / ENCORE_DIR).exists()
