"""1.8, paso 1.5 (área «exportar»): `encorelab export --lang` y el bloqueo en tres idiomas.

Dos grupos. **Exportar:** el plugin de Claude Code y el paquete para claude.ai llevan un solo idioma (sus skills, sus
textos y el programa que viaja), el idioma queda anotado en los lanzadores y el proceso que exporta vuelve al idioma
que tenía. Un catálogo de agentes vacío o cortado no se exporta. **El bloqueo** (`hooks/check_policy.py`): corre suelto, lleva sus textos adentro en español, inglés y
portugués, decide el idioma por su cuenta y del proyecto solo lee claves.

El idioma de prueba es el «zz» de la fixture ``idioma_falso`` (los mensajes del español entre «⟦» y «⟧»). Aquí se le
dan skills propias, se publica y se le suman vecinos («yy», o un «en» de mentira para oír hablar al bloqueo).
"""
from __future__ import annotations

import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import encorelab
from encorelab import export, idioma
from encorelab.agents.registry import DOORS, CatalogueError, Registry
from encorelab.cli import AGENTS_ROOT
from encorelab.hooks import check_policy as cp
from encorelab.state.machine import StateMachine
from tests.conftest import publicar, publicar_en, run_cli
from tests.test_medida17 import accepted, project as proyecto_preparado, start
from tests.test_plataformas_hook15 import _fake_bin, _sh, posix_sh
from tests.test_state_handoff_render import _pass_preflight

PAQUETE = Path(encorelab.__file__).resolve().parent
HOOK = PAQUETE / "hooks" / "check_policy.py"
DATOS = Path(__file__).parent / "datos"
SIN_BASURA = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
# `lib/run.py` tal como lo escribía la 1.7.0: hoy solo gana la línea que anota el idioma.
RUN_1_7 = '''"""Lanzador del kernel EncoreLab sin instalar nada (sandbox de claude.ai o plugin de Claude Code)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from encorelab.cli import main
sys.exit(main())
'''


# ------------------------------------------------------------------ ayudas
def _marca(codigo: str) -> str:
    return f"\n<!-- skills de {codigo} -->\n"


def _con_skills(codigo: str) -> Path:
    """Le da skills propias a un idioma de prueba: las del español, con una marca al final de cada ``SKILL.md``."""
    destino = idioma.RAIZ / codigo / "skills"
    shutil.copytree(idioma._PAQUETE / idioma.BASE / "skills", destino, ignore=SIN_BASURA)
    for skill in destino.rglob("SKILL.md"):
        skill.write_bytes(skill.read_bytes() + _marca(codigo).encode("utf-8"))
    return destino


def _otro_idioma(codigo: str, skills: bool = False) -> None:
    """Suma otro idioma de prueba a la carpeta de ``idioma_falso``: los mismos mensajes y plantillas de «zz»."""
    for sub in ("mensajes", "plantillas"):
        shutil.copytree(idioma.RAIZ / "zz" / sub, idioma.RAIZ / codigo / sub)
    if skills:
        _con_skills(codigo)
    idioma.recargar()


def _archivos(carpeta: Path) -> dict:
    """Cada archivo de una carpeta con su contenido, sin lo que Python deja al correr."""
    return {p.relative_to(carpeta).as_posix(): p.read_bytes() for p in sorted(carpeta.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and p.name != ".DS_Store"}


def _lanzar(run_py: Path, *args, **entorno):
    """Corre el ``run.py`` de algo exportado, sin el paquete a mano y sin idioma elegido salvo el que se pase."""
    quitar = {"PYTHONPATH", "ENCORELAB_LANG", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in quitar}
    env.update(entorno)
    return subprocess.run([sys.executable, "-I", str(run_py), *args], stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env, cwd=str(run_py.parent))


def _suelto(script: Path, payload: dict, *args, **entorno):
    """El bloqueo como corre en un proyecto: el archivo solo, sin el paquete, con el evento por la entrada."""
    quitar = {"PYTHONPATH", "ENCORELAB_LANG", "ENCORELAB_HOME", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in quitar}
    env.update(entorno)
    return subprocess.run([sys.executable, "-I", str(script), *args], input=json.dumps(payload), capture_output=True,
                          text=True, encoding="utf-8", env=env, cwd=str(script.parent))


def _motivo(salida) -> str:
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


def _escribe(path="src/a.js"):
    return {"tool_name": "Write", "tool_input": {"file_path": str(path)}}


def _proyecto(root: Path, **estado) -> Path:
    (root / ".encorelab").mkdir(parents=True, exist_ok=True)
    (root / ".encorelab" / "state.json").write_text(json.dumps({"output_folder": "_encore_sdd", **estado}), encoding="utf-8")
    return root


def _sin_preparar(root: Path) -> Path:
    """Una carpeta con `.encorelab/` pero sin `state.json`: todavía no es un proyecto preparado."""
    (root / ".encorelab").mkdir(parents=True, exist_ok=True)
    return root


@pytest.fixture
def publicado(idioma_falso, monkeypatch):
    """«zz» publicado junto al español, como estarán el inglés y el portugués en la 1.8.0."""
    publicar(monkeypatch, idioma_falso)
    return idioma_falso


# ================================================================== exportar
# ------------------------------------------------------------------ 1. un solo idioma
def test_el_plugin_lleva_un_solo_idioma_sus_skills_sus_textos_y_su_carpeta_entera(tmp_path, publicado, capsys):
    _con_skills("zz")
    _otro_idioma("yy", skills=True)                                   # un tercer idioma, con sus propias skills
    assert run_cli(tmp_path, "export", "plugin", "--dest", str(tmp_path / "dist"), "--lang", "zz") == 0
    plugin = tmp_path / "dist" / "encorelab-plugin"
    assert capsys.readouterr().out.strip() == f"→ {plugin}"
    # las skills del plugin son las de ese idioma, todas
    skills = sorted((plugin / "skills").glob("*/SKILL.md"))
    assert len(skills) > 90 and all(s.read_text(encoding="utf-8").endswith(_marca("zz")) for s in skills)
    # sus textos: el README, la descripción, y el comentario y el aviso de cada lanzador
    assert (plugin / "README.md").read_text(encoding="utf-8").endswith("⟦zz⟧\n")
    assert json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["description"].startswith("⟦")
    tienda = json.loads((tmp_path / "dist" / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert tienda["metadata"]["description"] == "⟦Marketplace local de EncoreLab⟧"
    assert tienda["plugins"][0]["description"].startswith("⟦")
    for rel in ("bin/encorelab", "bin/encorelab.cmd", "scripts/policy-hook.sh"):
        texto = (plugin / rel).read_text(encoding="utf-8")
        assert texto.count("⟦") == 2 and "no encuentro Python" in texto, rel
    # dentro del programa que viaja: la carpeta de ese idioma completa...
    locales = plugin / "lib" / "encorelab" / "locales"
    assert _archivos(locales / "zz") == _archivos(idioma.RAIZ / "zz")
    assert (locales / "zz" / "skills" / "core" / "commands" / "encorelab" / "SKILL.md").is_file()
    # ...los mensajes, las plantillas y las tablas de lectura del español, que son el respaldo del motor...
    for sub in ("mensajes", "plantillas", "lectura"):
        assert _archivos(locales / "es" / sub) == _archivos(idioma._PAQUETE / "es" / sub) != {}, sub
    # ...y de los demás idiomas, todo menos las skills, que son lo que pesa
    assert [p.parent.name for p in locales.rglob("skills")] == ["zz"]
    assert _archivos(locales / "yy") == {k: v for k, v in _archivos(idioma.RAIZ / "yy").items() if not k.startswith("skills/")}
    assert idioma.activo() == "es"


def test_un_idioma_sin_skills_propias_exporta_las_del_espanol(tmp_path, publicado):
    """Es lo que pasa con el inglés y el portugués hasta la segunda entrega: los textos del idioma, las skills del español."""
    assert idioma.carpeta_skills("zz") == idioma._PAQUETE / "es" / "skills"
    plugin = export.export_plugin(tmp_path / "dist", lang="zz")
    de_verdad = idioma._PAQUETE / "es" / "skills" / "core" / "commands" / "encorelab" / "SKILL.md"
    assert (plugin / "skills" / "encorelab" / "SKILL.md").read_bytes() == de_verdad.read_bytes()
    assert (plugin / "README.md").read_text(encoding="utf-8").endswith("⟦zz⟧\n")
    # el programa que viaja necesita un catálogo: lleva el mismo que usa ese idioma, en la carpeta a la que pertenece
    locales = plugin / "lib" / "encorelab" / "locales"
    assert _archivos(locales / "es" / "skills") == _archivos(idioma._PAQUETE / "es" / "skills")
    assert _archivos(locales / "zz") == _archivos(idioma.RAIZ / "zz") and not (locales / "zz" / "skills").exists()


def test_el_paquete_para_claude_ai_lleva_un_solo_idioma(tmp_path, publicado):
    _con_skills("zz")
    assert run_cli(tmp_path, "export", "claude-ai", "--dest", str(tmp_path / "dist"), "--lang", "zz") == 0
    skill = tmp_path / "dist" / "claude-ai" / "encorelab"
    instrucciones = (skill / "SKILL.md").read_text(encoding="utf-8")
    assert instrucciones.endswith("⟦zz⟧\n")                                              # la plantilla de ese idioma
    assert "{skill_dir}/scripts/run.py" in instrucciones and "{{" not in instrucciones   # con sus llaves dobles resueltas
    referencias = sorted((skill / "references" / "agents").glob("*.md"))
    assert referencias and all(r.read_text(encoding="utf-8").endswith(_marca("zz")) for r in referencias
                               if not r.name.endswith("-ENCORELAB-NOTICE.md"))
    # este paquete no lleva catálogo, ni el del idioma ni el del español; sí los textos de los dos
    kernel = skill / "scripts" / "encorelab"
    assert not list(kernel.rglob("skills"))
    sin_skills = {k: v for k, v in _archivos(idioma.RAIZ / "zz").items() if not k.startswith("skills/")}
    assert _archivos(kernel / "locales" / "zz") == sin_skills
    for sub in ("mensajes", "plantillas", "lectura"):
        assert _archivos(kernel / "locales" / "es" / sub) == _archivos(idioma._PAQUETE / "es" / sub) != {}, sub
    # y el zip trae lo mismo que la carpeta
    with zipfile.ZipFile(tmp_path / "dist" / "claude-ai" / "encorelab.zip") as z:
        nombres = set(z.namelist())
        assert nombres == {"encorelab/" + rel for rel in _archivos(skill)}
        assert z.read("encorelab/SKILL.md") == (skill / "SKILL.md").read_bytes()
    assert "encorelab/scripts/encorelab/locales/zz/mensajes/cli.json" in nombres


def test_sin_lang_se_exporta_el_idioma_del_proceso(tmp_path, publicado, monkeypatch):
    # por la línea de comandos: el idioma del proceso viene de ENCORELAB_LANG
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    assert run_cli(tmp_path, "export", "claude-ai", "--dest", str(tmp_path / "a")) == 0
    skill = tmp_path / "a" / "claude-ai" / "encorelab"
    assert (skill / "SKILL.md").read_text(encoding="utf-8").endswith("⟦zz⟧\n")
    assert '"ENCORELAB_LANG") or "zz"' in (skill / "scripts" / "run.py").read_text(encoding="utf-8")
    # y llamando a la función: el idioma activo, sea cual sea
    monkeypatch.delenv("ENCORELAB_LANG")
    idioma.usar("zz")
    assert (export.export_plugin(tmp_path / "b") / "README.md").read_text(encoding="utf-8").endswith("⟦zz⟧\n")
    idioma.usar("es")
    plugin = export.export_plugin(tmp_path / "c")
    assert "⟦" not in (plugin / "README.md").read_text(encoding="utf-8")
    assert '"ENCORELAB_LANG") or "es"' in (plugin / "lib" / "run.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("escrito, codigo", [
    ("zz", "zz"), ("ZZ", "zz"), ("zz-ZZ", "zz"), ("zz_ZZ.UTF-8", "zz"), (" zz ", "zz"),
    ("es", "es"), ("es-CL", "es"), ("Español", "es"), ("espanol", "es"), ("spanish", "es"), ("castellano", "es")])
def test_lang_acepta_un_idioma_publicado_escrito_de_cualquier_forma(publicado, escrito, codigo):
    assert export.idioma_pedido(escrito) == codigo


def test_sin_valor_el_idioma_pedido_es_el_del_proceso(idioma_falso):
    assert export.idioma_pedido(None) == "es"
    idioma.usar("zz")                                                 # no está publicado: nadie lo pidió con --lang
    assert export.idioma_pedido(None) == "zz"


@pytest.mark.parametrize("escrito", ["klingon", "pt", "english", "yy", "", "  "])
def test_un_idioma_sin_publicar_da_un_error_que_muestra_los_que_hay(tmp_path, publicado, capsys, escrito):
    _otro_idioma("yy")                                                # existe en la carpeta, pero no está publicado
    with pytest.raises(export.IdiomaNoDisponible) as error:
        export.idioma_pedido(escrito)
    assert str(error.value) == (f"No puedo exportar en «{escrito}»: no es un idioma que EncoreLab tenga publicado. "
                                "Los que hay: es (Español), zz (zz).")
    for destino in ("plugin", "claude-ai"):
        assert run_cli(tmp_path, "export", destino, "--dest", str(tmp_path / "dist"), "--lang", escrito) != 0
        dicho = capsys.readouterr()
        assert dicho.out == "" and "es (Español)" in dicho.err and "zz (zz)" in dicho.err
    assert not (tmp_path / "dist").exists()                           # no dejó nada a medias
    assert idioma.activo() == "es"


def test_la_ayuda_de_export_muestra_lang_con_los_idiomas_publicados(publicado, capsys):
    with pytest.raises(SystemExit):
        run_cli(Path("."), "export", "--help")
    ayuda = " ".join(capsys.readouterr().out.split())
    assert "--lang idioma" in ayuda and "(es, zz)" in ayuda


# ------------------------------------------------------------------ 1b. un catálogo cortado no se exporta
def _cortar(skills: Path, caso: str) -> list:
    """Deja el catálogo de un idioma de prueba como en ``caso`` y devuelve los agentes que le quedaron faltando."""
    antes = {nombre: agente.dir for nombre, agente in Registry(skills).agents.items()}
    if caso == "vacio":
        quitar = sorted(antes)
    elif caso == "sin-puerta":
        quitar = ["encoreauto"]
    elif caso == "uno":
        quitar = ["encore-dba"]
    elif caso == "varios":
        quitar = ["encore-dba", "encore-scout", "encore-writer"]
    else:
        quitar = sorted(n for n in antes if n not in DOORS)[:40]
    for nombre in quitar:
        shutil.rmtree(antes[nombre])
    return sorted(quitar)


@pytest.mark.parametrize("caso", ["vacio", "sin-puerta", "uno", "varios", "muchos"])
def test_un_catalogo_vacio_o_al_que_le_faltan_agentes_no_se_exporta(tmp_path, publicado, capsys, caso):
    """Regla 8 de la sección 3 del plan. El programa que viaja lleva solo el catálogo de su idioma: si viajara cortado,
    los agentes que faltan se verían como retirados. No se exporta, no se toca lo que había y lo dice en una línea."""
    skills = _con_skills("zz")
    dist = tmp_path / "dist"
    plugin = export.export_plugin(dist, lang="zz")                    # con el catálogo entero, sí
    zip_ai = export.export_claude_ai(dist, lang="zz")
    antes = _archivos(dist)
    faltan = _cortar(skills, caso)
    for exportar in (export.export_plugin, export.export_claude_ai):
        with pytest.raises(CatalogueError) as error:
            exportar(dist, lang="zz")
        dicho = str(error.value)
        assert dicho.endswith("No exporté nada.") and "⟦" not in dicho      # en el idioma del proceso, no en el exportado
        assert str(skills) in dicho
        if caso == "vacio":
            assert dicho.startswith("La carpeta de agentes no trae ningún agente")
        elif caso == "sin-puerta":
            assert dicho.startswith("A la carpeta de agentes le faltan comandos de entrada (encoreauto)")
        elif caso == "uno":
            assert "en «zz»" in dicho and "no trae encore-dba, que en español sí existe" in dicho
        elif caso == "varios":
            assert "no trae 3 agentes que en español sí existen (encore-dba, encore-scout, encore-writer)" in dicho
        else:
            assert f"no trae 40 agentes que en español sí existen, entre ellos {', '.join(faltan[:5])}." in dicho
            assert faltan[5] not in dicho
        assert idioma.activo() == "es"
    # por la línea de comandos: una línea por stderr, código 1 y nada por stdout
    for destino in ("plugin", "claude-ai"):
        assert run_cli(tmp_path, "export", destino, "--dest", str(dist), "--lang", "zz") == 1
        salida = capsys.readouterr()
        assert salida.out == "" and salida.err.startswith("✗ ") and salida.err.count("\n") == 1
        assert "No exporté nada." in salida.err
    assert _archivos(dist) == antes and plugin.is_dir() and zip_ai.is_file()      # lo que había exportado sigue intacto
    # sin --lang, con el proceso en ese idioma, tampoco; y el motivo sale en el idioma del proceso
    idioma.usar("zz")
    with pytest.raises(CatalogueError, match="⟦"):
        export.export_plugin(tmp_path / "otro")
    assert not (tmp_path / "otro").exists() and idioma.activo() == "zz"
    idioma.usar("es")
    # el español, que tiene su catálogo entero, se exporta igual que siempre
    assert (export.export_plugin(tmp_path / "es") / "skills" / "encore-dba" / "SKILL.md").is_file()


def test_un_idioma_con_agentes_de_mas_o_sin_skills_propias_si_se_exporta(tmp_path, publicado):
    """Lo que se exige es que no falte ninguno de los del español. Uno propio de ese idioma no estorba, y un idioma
    sin skills propias usa el catálogo del español, que no se compara consigo mismo."""
    assert export.catalogo_revisado("zz").root == idioma._PAQUETE / "es" / "skills"      # sin skills propias
    skills = _con_skills("zz")
    propio = skills / "extended" / "solo-de-zz"
    shutil.copytree(Registry(skills).agents["encore-dba"].dir, propio)
    (propio / "SKILL.md").write_text((propio / "SKILL.md").read_text(encoding="utf-8").replace("name: encore-dba", "name: solo-de-zz"),
                                     encoding="utf-8")
    revisado = export.catalogo_revisado("zz")
    assert revisado.root == skills and "solo-de-zz" in revisado.agents
    assert (export.export_plugin(tmp_path / "dist", lang="zz") / "skills" / "solo-de-zz" / "SKILL.md").is_file()
    assert export.catalogo_revisado().root == idioma._PAQUETE / "es" / "skills" and idioma.activo() == "es"


def test_desde_algo_ya_exportado_vale_el_catalogo_que_viajo_y_no_se_inventa_el_que_no(tmp_path, publicado):
    """Dentro de un plugin en otro idioma no viaja el catálogo en español: no hay con qué comparar y vale el que
    viajó. Pedir desde ahí el español, que no trae sus agentes, es un error y no un plugin vacío."""
    _con_skills("zz")
    run = publicar_en(export.export_plugin(tmp_path / "dist", lang="zz") / "lib", "zz") / "run.py"
    assert not (run.parent / "encorelab" / "locales" / "es" / "skills").exists()
    otra = _lanzar(run, "export", "plugin", "--dest", str(tmp_path / "de nuevo"))       # sin --lang: el de lo exportado
    assert otra.returncode == 0, otra.stderr
    skills = sorted((tmp_path / "de nuevo" / "encorelab-plugin" / "skills").glob("*/SKILL.md"))
    assert len(skills) > 90 and all(s.read_text(encoding="utf-8").endswith(_marca("zz")) for s in skills)
    sin_catalogo = _lanzar(run, "export", "plugin", "--dest", str(tmp_path / "es"), "--lang", "es")
    assert sin_catalogo.returncode == 1 and sin_catalogo.stdout == ""
    assert "⟦No encuentro la carpeta de agentes" in sin_catalogo.stderr and "⟦No exporté nada.⟧" in sin_catalogo.stderr
    assert not (tmp_path / "es").exists()


# ------------------------------------------------------------------ 2. el idioma queda anotado adentro
def test_en_espanol_lo_exportado_solo_gana_la_linea_que_anota_el_idioma(tmp_path):
    plugin = export.export_plugin(tmp_path / "dist")
    lineas = (plugin / "lib" / "run.py").read_text(encoding="utf-8").splitlines(keepends=True)
    anota = [linea for linea in lineas if "ENCORELAB_LANG" in linea]
    # una línea de código y nada más: sin un comentario, que sería texto en español dentro de lo exportado en otro idioma
    assert anota == ['os.environ["ENCORELAB_LANG"] = os.environ.get("ENCORELAB_LANG") or "es"\n']
    assert "".join(linea for linea in lineas if linea not in anota) == RUN_1_7
    hook = (plugin / "scripts" / "policy-hook.sh").read_text(encoding="utf-8").splitlines()
    assert [linea for linea in hook if "ENCORELAB_LANG" in linea] == ['export ENCORELAB_LANG="${ENCORELAB_LANG:-es}"']
    assert hook.index('export ENCORELAB_LANG="${ENCORELAB_LANG:-es}"') < hook.index('D="${0%[/\\\\]*}"')
    # los dos lanzadores de `bin/` llaman a run.py, que es quien anota: no cambian
    for rel in ("bin/encorelab", "bin/encorelab.cmd"):
        texto = (plugin / rel).read_text(encoding="utf-8")
        assert "ENCORELAB_LANG" not in texto and "run.py" in texto
    # y el programa que viaja es el paquete tal cual, con su carpeta de idiomas entera
    assert _archivos(plugin / "lib" / "encorelab") == _archivos(PAQUETE)
    # el paquete para claude.ai: el mismo run.py, y el programa sin el catálogo de agentes
    export.export_claude_ai(tmp_path / "dist")
    skill = tmp_path / "dist" / "claude-ai" / "encorelab"
    assert (skill / "scripts" / "run.py").read_bytes() == (plugin / "lib" / "run.py").read_bytes()
    sin_catalogo = {k: v for k, v in _archivos(PAQUETE).items() if not k.startswith("locales/es/skills/")}
    assert _archivos(skill / "scripts" / "encorelab") == sin_catalogo


def test_el_programa_exportado_habla_en_el_idioma_de_sus_skills(tmp_path, publicado):
    _con_skills("zz")
    run = publicar_en(export.export_plugin(tmp_path / "dist", lang="zz") / "lib", "zz") / "run.py"
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    habla = _lanzar(run, "--root", str(vacio), "rutas")
    assert habla.returncode == 0, habla.stderr
    assert "⟦Rutas de EncoreLab" in habla.stdout                      # nadie eligió idioma: habla el de lo exportado
    assert _lanzar(run, "--root", str(vacio), "rutas", ENCORELAB_LANG="").stdout == habla.stdout   # vacía es «nadie la puso»
    elegido = _lanzar(run, "--root", str(vacio), "rutas", ENCORELAB_LANG="es")
    assert elegido.returncode == 0 and "⟦" not in elegido.stdout and "Rutas de EncoreLab" in elegido.stdout
    # el paquete para claude.ai lleva la misma anotación
    export.export_claude_ai(tmp_path / "dist", lang="zz")
    scripts = publicar_en(tmp_path / "dist" / "claude-ai" / "encorelab" / "scripts", "zz")
    habla = _lanzar(scripts / "run.py", "--root", str(vacio), "rutas")
    assert habla.returncode == 0 and "⟦Rutas de EncoreLab" in habla.stdout, habla.stderr
    # exportado en español, habla español aunque el idioma de prueba viaje adentro
    plano = publicar_en(export.export_plugin(tmp_path / "es", lang="es") / "lib", "zz")
    habla = _lanzar(plano / "run.py", "--root", str(vacio), "rutas")
    assert habla.returncode == 0 and "⟦" not in habla.stdout and "Rutas de EncoreLab" in habla.stdout
    assert "⟦" in _lanzar(plano / "run.py", "--root", str(vacio), "rutas", ENCORELAB_LANG="zz").stdout


@posix_sh
def test_el_bloqueo_del_plugin_habla_el_idioma_exportado_y_el_proyecto_manda(tmp_path, publicado, monkeypatch):
    """El lanzador del hook no pasa por run.py: anota el idioma él mismo. Se oye con un «en» de prueba, porque el
    bloqueo solo habla español, inglés y portugués."""
    _otro_idioma("en")
    publicar(monkeypatch, "en", "pt")
    plugin = export.export_plugin(tmp_path / "dist", lang="en")
    publicar_en(plugin / "lib", "en", "pt")
    hook = plugin / "scripts" / "policy-hook.sh"
    assert 'export ENCORELAB_LANG="${ENCORELAB_LANG:-en}"' in hook.read_text(encoding="utf-8").splitlines()
    python = _fake_bin(tmp_path / "bin", python3="real")

    def dice(root, **entorno):
        return _motivo(_sh(hook, python, _escribe(), CLAUDE_PROJECT_DIR=str(root), **entorno))

    def en(codigo):
        return cp.say(codigo, "no_config", shown="src/a.js", config=cp.CONFIG_REL)
    nueva = _sin_preparar(tmp_path / "nueva")                         # todavía sin idioma propio: habla el de lo exportado
    assert dice(nueva) == en("en") == dice(nueva, ENCORELAB_LANG="")  # vacía es «nadie la puso»
    assert dice(nueva, ENCORELAB_LANG="pt") == en("pt")               # si alguien eligió idioma antes, el lanzador no lo pisa
    # el idioma del proyecto manda sobre la anotación; y un proyecto de la 1.7.0, que no lo anota, es español
    assert dice(_proyecto(tmp_path / "p", lang="pt")) == en("pt")
    assert dice(_proyecto(tmp_path / "antiguo")) == en("es")


@posix_sh
def test_lo_exportado_corre_desde_una_ruta_con_espacios(tmp_path, publicado, monkeypatch):
    """La carpeta de destino, la del proyecto y la del usuario con espacios: los lanzadores citan cada ruta."""
    _otro_idioma("en")
    publicar(monkeypatch, "en", "pt")
    assert run_cli(tmp_path, "export", "plugin", "--dest", str(tmp_path / "mi carpeta de salida"), "--lang", "en") == 0
    plugin = tmp_path / "mi carpeta de salida" / "encorelab-plugin"
    publicar_en(plugin / "lib", "en", "pt")
    python = _fake_bin(tmp_path / "bin", python3="real")
    casa = tmp_path / "mi casa"
    casa.mkdir()
    _computador(casa, "pt\n")
    root = _sin_preparar(tmp_path / "mi proyecto")
    habla = _sh(plugin / "bin" / "encorelab", python, args=("--root", str(root), "rutas"), ENCORELAB_HOME=str(casa))
    assert habla.returncode == 0 and "⟦Rutas de EncoreLab" in habla.stdout, habla.stderr
    dice = _motivo(_sh(plugin / "scripts" / "policy-hook.sh", python, _escribe(), CLAUDE_PROJECT_DIR=str(root),
                       ENCORELAB_HOME=str(casa)))
    assert dice == cp.say("en", "no_config", shown="src/a.js", config=cp.CONFIG_REL)   # lo anotado gana al computador
    # el bloqueo suelto, sin lanzador que anote: ahí sí decide el idioma guardado en esa carpeta del usuario
    suelto = _suelto(plugin / "lib" / "encorelab" / "hooks" / "check_policy.py", {**_escribe(), "cwd": str(root)},
                     ENCORELAB_HOME=str(casa))
    assert _motivo(suelto) == cp.say("pt", "no_config", shown="src/a.js", config=cp.CONFIG_REL)


# ------------------------------------------------------------------ 3. el proceso vuelve al idioma que tenía
def _textos_de_export():
    return (export.DESCRIPTION, export.SHIM_SH, export.HOOK_SH, export.SHIM_CMD, export.PLUGIN_README, export.SKILL_AI)


def test_mientras_exporta_los_textos_van_en_el_idioma_pedido_y_al_terminar_vuelve(tmp_path, publicado, monkeypatch):
    antes = _textos_de_export()
    visto = {}
    copiar = export._copy_kernel

    def espia(dest, with_skills=True):
        visto.update(idioma=idioma.activo(), textos=_textos_de_export(), run=export.runner())
        return copiar(dest, with_skills)
    monkeypatch.setattr(export, "_copy_kernel", espia)
    export.export_plugin(tmp_path / "a", lang="zz")
    assert visto["idioma"] == "zz" and all("⟦" in t for t in visto["textos"]) and '"zz"' in visto["run"]
    assert idioma.activo() == "es" and _textos_de_export() == antes   # las constantes registradas volvieron
    # si falla a la mitad, también vuelve
    def falla(dest, with_skills=True):
        assert idioma.activo() == "zz"
        raise OSError("disco lleno")
    monkeypatch.setattr(export, "_copy_kernel", falla)
    for exportar in (export.export_plugin, export.export_claude_ai):
        with pytest.raises(OSError, match="disco lleno"):
            exportar(tmp_path / "b", lang="zz")
        assert idioma.activo() == "es" and _textos_de_export() == antes
    # vuelve al idioma que tenía el proceso, no al español
    monkeypatch.setattr(export, "_copy_kernel", copiar)
    idioma.usar("zz")
    en_zz = _textos_de_export()
    zip_es = export.export_claude_ai(tmp_path / "c", lang="es")
    assert idioma.activo() == "zz" and _textos_de_export() == en_zz
    assert "⟦" not in (zip_es.parent / "encorelab" / "SKILL.md").read_text(encoding="utf-8")


def test_un_idioma_que_no_existe_no_exporta_nada_ni_cambia_el_idioma(tmp_path, publicado):
    _otro_idioma("yy")                                                # existe en la carpeta, pero no está publicado
    for exportar in (export.export_plugin, export.export_claude_ai):
        for codigo in ("klingon", "yy"):
            with pytest.raises(export.IdiomaNoDisponible):
                exportar(tmp_path / "dist", lang=codigo)
    assert not (tmp_path / "dist").exists() and idioma.activo() == "es"
    with export.exportando_en() as mismo:                                 # sin idioma pedido, no cambia nada
        assert mismo == idioma.activo() == "es"
    with export.exportando_en("ZZ-zz") as otro:                           # escrito de cualquier forma
        assert otro == idioma.activo() == "zz"
    assert idioma.activo() == "es"


# ================================================================== el bloqueo
# ------------------------------------------------------------------ 4. sus textos, en los tres idiomas
_DATO = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_CODIGO = re.compile(r"`([^`]*)`")


def _comandos(texto: str) -> list:
    """Lo que un texto cita entre acentos graves, sin los huecos de ejemplo (`<archivo>`, `clave=valor`), que sí se traducen."""
    limpio = [re.sub(r"[^\W\d_]+=[^\W\d_]+", "k=v", re.sub(r"<[^>]*>", "<>", c)) for c in _CODIGO.findall(texto)]
    return sorted(limpio)


def test_los_tres_idiomas_del_bloqueo_traen_las_mismas_claves_y_los_mismos_datos():
    assert cp.LANGS == ("es", "en", "pt") == tuple(cp.TEXTS) and cp.LANG_DEFAULT == "es"
    claves = set(cp.TEXTS["es"])
    assert len(claves) == 21
    for codigo in cp.LANGS:
        tabla = cp.TEXTS[codigo]
        assert set(tabla) == claves, codigo
        assert all(isinstance(t, str) and t.strip() == t and t for t in tabla.values()), codigo
        assert not any(raya in t for t in tabla.values() for raya in ("\u2014", "\u2013")), codigo   # sin rayas largas
    for clave in sorted(claves):
        es, en, pt = (cp.TEXTS[codigo][clave] for codigo in cp.LANGS)
        assert sorted(_DATO.findall(es)) == sorted(_DATO.findall(en)) == sorted(_DATO.findall(pt)), clave
        # los comandos, las opciones y los nombres que se citan van iguales: no se traducen
        assert _comandos(es) == _comandos(en) == _comandos(pt), clave
        assert sorted(re.findall(r"--[a-z-]+", es)) == sorted(re.findall(r"--[a-z-]+", en)) == sorted(re.findall(r"--[a-z-]+", pt)), clave
        for fijo in ("encorelab decide add", "encorelab medida next", "/encorelab", "allowLegacyEdits", "allowedPaths",
                     "blocked", "partial", '{"version": 1, "allowLegacyEdits": true, "allowedPaths": ["<globs>"]}'):
            assert es.count(fijo) == en.count(fijo) == pt.count(fijo), (clave, fijo)
        assert en != es and pt != es and en != pt, clave              # y cada uno está de verdad en su idioma
    # el nombre visible de cada etapa: solo de etapas que existen, y el español se muestra con su clave
    assert set(cp.STAGE_SHOWN) == {"en", "pt"}
    assert all(set(nombres) <= set(cp.STAGES) for nombres in cp.STAGE_SHOWN.values())
    assert [cp.stage_shown("en", e) for e in cp.STAGES] == ["Preflight", "Idea", "Forge", "Shift", "Craft", "Build"]
    assert [cp.stage_shown("pt", e) for e in cp.STAGES] == ["Preflight", "Ideia", "Forja", "Guinada", "Ofício", "Obra"]
    assert [cp.stage_shown("es", e) for e in cp.STAGES] == list(cp.STAGES)


def test_las_etapas_se_llaman_igual_en_el_bloqueo_y_en_el_programa():
    """El bloqueo lleva los nombres de las etapas adentro y el programa los saca de ``mensajes/routes.json``: tienen
    que decir lo mismo en cada idioma, o la persona vería «Shift» en la tarjeta y otra palabra en el motivo.

    Compara los idiomas que el paquete trae de verdad. Hoy es solo el español; cuando lleguen el inglés y el
    portugués (segunda entrega), esta prueba los compara sola.
    """
    from encorelab import routes
    comparados = []
    for codigo in cp.LANGS:
        if not (idioma._PAQUETE / codigo / "mensajes" / "routes.json").is_file():
            continue
        assert idioma.usar(codigo) == codigo
        assert {e: cp.stage_shown(codigo, e) for e in cp.STAGES} == {e: routes.stage_name(e) for e in cp.STAGES}, codigo
        comparados.append(codigo)
    assert "es" in comparados


def test_las_constantes_del_bloqueo_siguen_siendo_el_texto_en_espanol():
    """Otros módulos y muchas pruebas las usan por su nombre: son el mismo texto que la tabla del español."""
    es = cp.TEXTS["es"]
    assert (es["ask_denied"], es["ask_denied_stage"], es["ask_denied_border"], es["ask_denied_route"]) == \
        (cp.ASK_DENIED, cp.ASK_DENIED_STAGE, cp.ASK_DENIED_BORDER, cp.ASK_DENIED_ROUTE)
    assert (es["stop_reason"], es["stop_stage"], es["stop_route"]) == (cp.STOP_REASON, cp.STOP_STAGE, cp.STOP_ROUTE)
    assert cp.say("es", "stop_reason", phase="datos") == cp.STOP_REASON.format(phase="datos")
    # un dato que no se entrega y unas llaves de ejemplo quedan como están; el valor de un dato no se vuelve a leer
    assert cp.say("en", "no_config", shown="{config}").count("{config}") == 3
    assert cp.say("xx", "ask_denied") == cp.ASK_DENIED                # un idioma que el bloqueo no tiene: español
    # lo que el programa importa del bloqueo sigue donde estaba
    from encorelab.hooks.check_policy import (ASSISTED_REL, ROUTE_BLOCKING, ROUTE_DRAFT, ROUTE_MODES, ROUTE_OPEN,  # noqa: F401
                                              ROUTE_SCHEMA, STAGES, command_of, cycle_running, cycle_started,
                                              decides_alone, effective_mode, route_governs, stage_closed, stage_of,
                                              work_mode)


def motivos_del_bloqueo(tmp: Path, lang=None) -> dict:
    """Cada motivo que el bloqueo sabe dar, con un proyecto armado para provocarlo. ``lang`` va al estado del proyecto.

    Con esta misma función, corrida sobre el `check_policy.py` de la 1.7.0, se sacó ``datos/bloqueo_es_1_7.json``.
    """
    extra = {"lang": lang} if lang else {}
    n = [0]

    def project(state=None, config=None, route=None):
        n[0] += 1
        root = _proyecto(tmp / f"p{n[0]}", **extra, **(state or {}))
        if config is not None:
            (root / cp.CONFIG_REL).write_text(config if isinstance(config, str) else json.dumps(config), encoding="utf-8")
        if route is not None:
            (root / cp.ASSISTED_REL).write_text(json.dumps(route), encoding="utf-8")
        return root

    ask = {"tool_name": "AskUserQuestion", "tool_input": {}}
    at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")
    advance = [{"at": at, "type": "advance", "from": "preflight", "to": "x"}]
    route = {"schema": cp.ROUTE_SCHEMA, "status": "en-curso", "mode": "seguidas",
             "stages": [{"n": 1, "status": "hecha"}, {"n": 2, "status": "en-curso", "started_at": at},
                        {"n": 3, "status": "pendiente"}]}
    out = {}
    root = project()
    for name, rel in (("config", cp.CONFIG_REL), ("hypotheses", cp.HYPOTHESES_REL), ("state", cp.STATE_REL),
                      ("security", cp.SECURITY_ACCEPTED_REL), ("db", cp.DB_ACCEPTED_REL), ("route", cp.ASSISTED_REL),
                      ("decisions", cp.DECISIONS_REL), ("answers", "_encore_sdd/" + cp.ANSWERS_NAME)):
        out["protected_" + name] = cp.decide(_escribe(rel), root, "linux")
    out["no_config"] = cp.decide(_escribe(), root, "linux")
    bad = cp.decide(_escribe(), project(config="{ no es json"), "linux")
    try:
        json.loads(b"{ no es json")
    except ValueError as e:
        out["bad_config"] = bad.replace(str(e), "<error>")
    out["not_allowed"] = cp.decide(_escribe(), project(config={"version": 1, "allowLegacyEdits": False}), "linux")
    out["bad_patterns"] = cp.decide(_escribe(), project(config={"allowLegacyEdits": True, "allowedPaths": ["/abs", "../x"]}), "linux")
    out["no_match"] = cp.decide(_escribe(), project(config={"allowLegacyEdits": True, "allowedPaths": ["target/**", "../x"]}), "linux")
    real = cp.Path.resolve

    def broken(self, *a, **k):
        if self.name == "roto.js":
            raise OSError("boom")
        return real(self, *a, **k)
    cp.Path.resolve = broken
    try:
        out["unresolved"] = cp.decide(_escribe("src/roto.js"), root, "linux")
    finally:
        cp.Path.resolve = real
    out["ask_denied"] = cp.decide(ask, project({"autopilot": True, "phase": "datos", "events": advance}))
    out["ask_denied_stage"] = cp.decide(ask, project({"answer_mode": "file", "phase": "excavacion",
                                                      "completed": ["reconocimiento"], "events": advance}))
    out["ask_denied_border"] = cp.decide(ask, project({"answer_mode": "file", "phase": "arquitectura",
                                                       "completed": ["ronda"], "events": advance}))
    out["ask_denied_route"] = cp.decide(ask, project(route=route))
    out["stop_reason"] = cp.stop_reason({}, project({"autopilot": True, "phase": "construccion", "events": advance}))
    out["stop_stage"] = cp.stop_reason({}, project({"answer_mode": "file", "phase": "excavacion",
                                                    "completed": ["reconocimiento"], "events": advance}))
    out["stop_route"] = cp.stop_reason({}, project(route=route))
    # el propio bloqueo falla al revisar: la escritura no pasa, y lo dice
    real_decide, real_stdin, real_environ = cp.decide, cp.sys.stdin, dict(cp.os.environ)

    def fails(*a, **k):
        raise RuntimeError("boom")
    cp.decide = fails
    cp.sys.stdin = io.StringIO(json.dumps({**_escribe(), "cwd": str(root)}))
    cp.os.environ.pop("CLAUDE_PROJECT_DIR", None)
    said = io.StringIO()
    try:
        with redirect_stdout(said):
            cp.main([])
    except SystemExit:
        pass
    finally:
        cp.decide, cp.sys.stdin = real_decide, real_stdin
        cp.os.environ.clear()
        cp.os.environ.update(real_environ)
    out["hook_failed"] = json.loads(said.getvalue())["hookSpecificOutput"]["permissionDecisionReason"]
    return out


def test_en_espanol_el_bloqueo_dice_letra_por_letra_lo_mismo_que_la_1_7(tmp_path):
    foto = json.loads((DATOS / "bloqueo_es_1_7.json").read_text(encoding="utf-8"))
    hoy = motivos_del_bloqueo(tmp_path)
    assert len(foto) == 22 and set(hoy) == set(foto)
    assert {k: v for k, v in hoy.items() if v != foto[k]} == {}
    # con el idioma del proyecto escrito, también
    assert motivos_del_bloqueo(tmp_path / "es", lang="es") == hoy


def _sale_de(plantilla: str, texto: str) -> bool:
    """¿Ese texto es esa plantilla con sus datos puestos?"""
    partes = [re.escape(p) for p in _DATO.split(plantilla)[::2]]
    return re.fullmatch("(?s)" + ".+?".join(partes), texto) is not None


@pytest.mark.parametrize("codigo", ["en", "pt"])
def test_en_ingles_y_portugues_el_bloqueo_decide_lo_mismo_y_lo_dice_en_ese_idioma(tmp_path, monkeypatch, codigo):
    publicar(monkeypatch, *cp.LANGS)
    en_espanol = motivos_del_bloqueo(tmp_path / "es")
    hoy = motivos_del_bloqueo(tmp_path / codigo, lang=codigo)
    assert set(hoy) == set(en_espanol) and all(hoy.values())          # bloquea en los mismos casos
    for caso, motivo in hoy.items():
        clave = "protected_accepted" if caso in ("protected_security", "protected_db") else caso
        assert _sale_de(cp.TEXTS[codigo][clave], motivo), (caso, motivo)
        assert motivo != en_espanol[caso] and not _sale_de(cp.TEXTS["es"][clave], motivo), caso
    # las etapas y las fases se muestran con el nombre de ese idioma, nunca con la clave en español
    etapa = {"en": ("the Forge stage has just closed", "next one is Shift, with /encoreshift", "the Forge stage is still open"),
             "pt": ("a etapa Forja acabou de ser encerrada", "a próxima é Guinada, com /encoreshift", "a etapa Forja continua aberta")}
    assert etapa[codigo][0] in hoy["ask_denied_border"] and etapa[codigo][1] in hoy["ask_denied_border"]
    assert etapa[codigo][2] in hoy["stop_stage"]
    fase = {"en": ('"excavation"', '"construction"'), "pt": ("“escavação”", "“construção”")}[codigo]
    assert fase[0] in hoy["stop_stage"] and fase[1] in hoy["stop_reason"]
    # lo que se permite, se permite igual
    libre = _proyecto(tmp_path / "libre", lang=codigo)
    (libre / cp.CONFIG_REL).write_text(json.dumps({"allowLegacyEdits": True, "allowedPaths": ["src/**"]}), encoding="utf-8")
    assert cp.decide(_escribe("src/a.js"), libre) is None and cp.decide(_escribe("_encore_sdd/x.md"), libre) is None
    assert cp.decide({"tool_name": "AskUserQuestion"}, libre) is None and cp.stop_reason({}, libre) is None


# ------------------------------------------------------------------ 4. decide el idioma por su cuenta
def _computador(home: Path, contenido) -> None:
    (home / ".encorelab").mkdir(exist_ok=True)
    if isinstance(contenido, bytes):
        (home / ".encorelab" / "lang").write_bytes(contenido)
    else:
        (home / ".encorelab" / "lang").write_text(contenido, encoding="utf-8")


SIN_PREPARAR = object()                          # la carpeta tiene `.encorelab/`, pero no `state.json`
SIN_CAMPO = object()                             # un proyecto preparado que no anota su idioma: uno de la 1.7.0


@pytest.mark.parametrize("del_proyecto, variable, del_computador, esperado", [
    # manda el proyecto, si ya está preparado...
    ("pt", None, None, "pt"),
    ("pt", "en", "es\n", "pt"),                  # ...sobre la variable y sobre el computador
    ("es", "en", "pt\n", "es"),
    ("PT-br", "en", None, "pt"),                 # con región o en mayúsculas, como lo entiende el programa
    (SIN_CAMPO, None, None, "es"),               # sin el campo, el proyecto es español: así sigue uno de la 1.7.0
    (SIN_CAMPO, "en", "pt\n", "es"),
    ("zz", "en", "pt\n", "es"),                  # un valor que no es en, es ni pt cuenta como que el campo no está
    ("klingon", None, "pt\n", "es"),
    ("", "pt", None, "es"),
    (7, "en", None, "es"),                       # un tipo inesperado, igual
    (["pt"], None, "en\n", "es"),
    # sin proyecto preparado: después la variable...
    (SIN_PREPARAR, "en", "pt\n", "en"),
    (SIN_PREPARAR, "pt_BR.UTF-8", None, "pt"),
    (SIN_PREPARAR, " EN ", None, "en"),
    (SIN_PREPARAR, "zz", "pt\n", "pt"),          # una variable que no es en, es ni pt cuenta como que no está
    (SIN_PREPARAR, "português", "en\n", "pt"),   # el nombre del idioma vale igual que el código, como en el programa
    (SIN_PREPARAR, "", "pt\n", "pt"),
    # ...después el computador...
    (SIN_PREPARAR, None, "pt\n", "pt"),
    (SIN_PREPARAR, None, "en", "en"),            # con o sin salto de línea
    (SIN_PREPARAR, None, "\ufeffpt\r\n", "pt"),  # como lo deja un editor de Windows
    (SIN_PREPARAR, None, "pt\n".encode("utf-16"), "pt"),       # o PowerShell 5.1
    # ...y si no, español
    (SIN_PREPARAR, None, None, "es"),
    (SIN_PREPARAR, None, "xx\n", "es"),          # un contenido que no es un idioma: sin idioma guardado
    (SIN_PREPARAR, None, "", "es"),
    (SIN_PREPARAR, None, b"\xff\xfe\x00\x00", "es"),
    (SIN_PREPARAR, "klingon", "xx\n", "es"),
])
def test_el_bloqueo_decide_su_idioma_proyecto_variable_computador_espanol(tmp_path, monkeypatch, _user_home, del_proyecto,
                                                                          variable, del_computador, esperado):
    publicar(monkeypatch, *cp.LANGS)
    if del_proyecto is SIN_PREPARAR:
        root = _sin_preparar(tmp_path / "p")
    else:
        root = _proyecto(tmp_path / "p", **({} if del_proyecto is SIN_CAMPO else {"lang": del_proyecto}))
    if variable is not None:
        monkeypatch.setenv("ENCORELAB_LANG", variable)
    if del_computador is not None:
        _computador(_user_home, del_computador)
    assert cp.hook_lang(root) == esperado
    assert cp.decide(_escribe(), root) == cp.say(esperado, "no_config", shown="src/a.js", config=cp.CONFIG_REL)


def test_el_idioma_del_computador_se_busca_en_encorelab_home_si_esta_puesta(tmp_path, monkeypatch, _user_home):
    publicar(monkeypatch, *cp.LANGS)
    root = _sin_preparar(tmp_path / "p")
    _computador(_user_home, "en\n")
    otra = tmp_path / "portatil"
    otra.mkdir()
    _computador(otra, "pt\n")
    assert cp.hook_lang(root) == "en"
    monkeypatch.setenv("ENCORELAB_HOME", str(otra))
    assert cp.hook_lang(root) == "pt"
    monkeypatch.setenv("ENCORELAB_HOME", str(tmp_path / "no-existe"))
    assert cp.hook_lang(root) == "es"                                 # no cae a la otra carpeta: sin idioma guardado
    monkeypatch.setenv("ENCORELAB_HOME", "")                          # vacía es «no está puesta», como en el programa
    assert cp.hook_lang(root) == "en"


def test_con_el_estado_danado_el_idioma_sale_del_registro_de_lo_instalado(tmp_path, monkeypatch):
    """Lo mismo que hace el programa: si `state.json` no se puede leer, vale el idioma que anotó `manifest.json`."""
    publicar(monkeypatch, *cp.LANGS)
    roto = _proyecto(tmp_path / "roto", lang="en")
    (roto / ".encorelab" / "state.json").write_text("{ no es json", encoding="utf-8")
    monkeypatch.setenv("ENCORELAB_LANG", "en")
    assert cp.hook_lang(roto) == "es"                                 # sigue siendo un proyecto preparado: no mira la variable
    (roto / ".encorelab" / "manifest.json").write_text(json.dumps({"version": "1.8.0", "lang": "pt"}), encoding="utf-8")
    assert cp.hook_lang(roto) == "pt"
    (roto / ".encorelab" / "manifest.json").write_text(json.dumps({"version": "1.7.0"}), encoding="utf-8")
    assert cp.hook_lang(roto) == "es"
    (roto / ".encorelab" / "state.json").write_text(json.dumps(["no", "es", "un", "objeto"]), encoding="utf-8")
    (roto / ".encorelab" / "manifest.json").write_text("tampoco", encoding="utf-8")
    assert cp.hook_lang(roto) == "es"


def test_el_idioma_del_bloqueo_nunca_lanza(tmp_path, monkeypatch):
    assert cp.hook_lang(tmp_path / "no-existe") == "es" and cp.hook_lang(None) == "es" and cp.hook_lang("a\0b") == "es"
    root = _sin_preparar(tmp_path / "p")
    monkeypatch.setattr(cp.Path, "home", classmethod(lambda cls: (_ for _ in ()).throw(RuntimeError("sin carpeta"))))
    assert cp.hook_lang(root) == "es"
    monkeypatch.setattr(cp, "_lang_code", lambda value: (_ for _ in ()).throw(RecursionError()))
    assert cp.hook_lang(root) == "es" and cp.hook_lang(_proyecto(tmp_path / "q", lang="pt")) == "es"


def test_el_bloqueo_corre_suelto_sin_el_paquete_y_habla_los_tres_idiomas(tmp_path, _user_home):
    """Se copia solo a una carpeta vacía, como queda en `.encorelab/hooks/`, y se corre con otro Python aislado."""
    for nodo in ast.walk(ast.parse(HOOK.read_text(encoding="utf-8"))):
        assert not (isinstance(nodo, ast.ImportFrom) and (nodo.level or (nodo.module or "").startswith("encorelab")))
        if isinstance(nodo, ast.Import):
            assert all(not a.name.startswith("encorelab") for a in nodo.names)
    suelto = tmp_path / "suelto" / "check_policy.py"
    suelto.parent.mkdir()
    shutil.copyfile(HOOK, suelto)
    publicar_en(suelto, *cp.LANGS)
    sin_idioma = _sin_preparar(tmp_path / "p")
    for codigo in cp.LANGS:
        esperado = cp.say(codigo, "no_config", shown="src/a.js", config=cp.CONFIG_REL)
        root = _proyecto(tmp_path / codigo, lang=codigo)
        assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(root)})) == esperado          # por el proyecto
        assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(sin_idioma)}, ENCORELAB_LANG=codigo)) == esperado
        _computador(_user_home, codigo + "\n")
        assert _motivo(_suelto(suelto, {**_escribe(), "cwd": str(sin_idioma)})) == esperado    # por el computador
    # el hook Stop también: piloto automático en un proyecto en portugués
    hace_una_hora = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")
    vuela = _proyecto(tmp_path / "vuela", lang="pt", autopilot=True, phase="datos",
                      events=[{"at": hace_una_hora, "type": "advance", "from": "preflight", "to": "datos"}])
    salida = _suelto(suelto, {"hook_event_name": "Stop", "cwd": str(vuela)}, "stop")
    assert json.loads(salida.stdout) == {"decision": "block", "reason": cp.say("pt", "stop_reason", phase="banco atual")}


def test_encorelab_hook_habla_el_idioma_del_proyecto_aunque_el_programa_este_en_otro(tmp_path):
    """`encorelab hook policy` corre este mismo módulo dentro del programa: el idioma lo sigue decidiendo el bloqueo."""
    shutil.copytree(PAQUETE, tmp_path / "lib" / "encorelab", ignore=SIN_BASURA)
    publicar_en(tmp_path / "lib", *cp.LANGS)
    root = _proyecto(tmp_path / "p", lang="pt")
    quitar = {"PYTHONPATH", "ENCORELAB_LANG", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in quitar}
    env.update(PYTHONPATH=str(tmp_path / "lib"), PYTHONIOENCODING="utf-8", CLAUDE_PROJECT_DIR=str(root), ENCORELAB_LANG="es")
    salida = subprocess.run([sys.executable, "-m", "encorelab", "hook", "policy"], input=json.dumps(_escribe()),
                            capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(root))
    assert _motivo(salida) == cp.say("pt", "no_config", shown="src/a.js", config=cp.CONFIG_REL)


def test_la_copia_del_bloqueo_que_queda_en_el_proyecto_es_la_del_paquete(tmp_path):
    """Los tres idiomas viajan dentro del archivo: lo que se instala en el proyecto es el mismo archivo, byte a byte."""
    from encorelab.agents.installer import HOOK_REL, HOOK_SRC, install
    install(tmp_path, AGENTS_ROOT, ["claude-code"], buckets=("core",), claude_hook=True)
    assert HOOK_SRC == HOOK and (tmp_path / HOOK_REL).read_bytes() == HOOK.read_bytes()
    assert b'"en": {' in HOOK.read_bytes() and b'"pt": {' in HOOK.read_bytes()


# ------------------------------------------------------------------ 5. del proyecto lee claves, no textos
FASES = {fase for _, fases in cp.STAGES.values() for fase in fases} | {"concluido"}


def _lo_que_lee(root: Path) -> dict:
    """Lo que el bloqueo mira del estado del proyecto, tal como está en disco."""
    estado = json.loads((root / ".encorelab" / "state.json").read_text(encoding="utf-8"))
    return {"phase": estado.get("phase"), "completed": estado.get("completed"), "autopilot": estado.get("autopilot"),
            "answer_mode": estado.get("answer_mode"), "output_folder": estado.get("output_folder"),
            "events": [(e.get("type"), e.get("own")) for e in estado.get("events", [])]}


def _ciclo_con_el_programa(root: Path, monkeypatch, codigo: str) -> dict:
    """Un ciclo llevado por el programa de verdad, hablando en ``codigo``: preparar, cerrar el brief y anotar un avance."""
    monkeypatch.setenv("ENCORELAB_LANG", codigo)
    assert idioma.usar(codigo) == codigo
    shutil.copytree(Path(__file__).parent / "fixtures" / "legacy-shop", root)
    assert run_cli(root, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(root)
    sm.set_mode("etapa")
    sm.advance()
    _pass_preflight(root, sm, route="forge")
    sm.save()
    assert run_cli(root, "state", "checkpoint", "encore-scout", "progress=3/7") == 0
    estado = json.loads((root / ".encorelab" / "state.json").read_text(encoding="utf-8"))
    return {"lee": _lo_que_lee(root), "modo": cp.work_mode(estado), "abierta": cp.stage_open(estado),
            "cerrada": cp.stage_closed(estado), "pregunta": cp.decide({"tool_name": "AskUserQuestion"}, root),
            "termina": cp.stop_reason({}, root), "escribe": cp.decide(_escribe("src/server.js"), root)}


def test_del_ciclo_el_bloqueo_lee_claves_escritas_igual_en_cualquier_idioma(tmp_path, monkeypatch, capsys, idioma_falso):
    publicar(monkeypatch, idioma_falso, *cp.LANGS)
    en_zz = _ciclo_con_el_programa(tmp_path / "zz", monkeypatch, idioma_falso)
    assert "⟦" in capsys.readouterr().out                             # el programa habló de verdad en el otro idioma
    en_es = _ciclo_con_el_programa(tmp_path / "es", monkeypatch, "es")
    assert en_zz == en_es
    lee = en_zz["lee"]
    assert lee["phase"] == "reconocimiento" and set(lee["completed"]) <= FASES | {"init", "preflight"}
    assert lee["answer_mode"] == "file" and lee["autopilot"] is False
    tipos = [tipo for tipo, _ in lee["events"]]                       # los eventos se reconocen por su tipo, que es una clave
    assert {"advance", "checkpoint"} <= set(tipos) and all(re.fullmatch(r"[a-z][a-z_-]*", tipo) for tipo in tipos)
    assert (en_zz["modo"], en_zz["abierta"], en_zz["cerrada"]) == ("etapa", "Forja", None)
    assert en_zz["pregunta"] == cp.ASK_DENIED_STAGE and en_zz["termina"] == cp.STOP_STAGE.format(stage="Forja", phase="reconocimiento")
    # con el idioma del proyecto anotado, decide lo mismo y lo dice en ese idioma
    estado = tmp_path / "zz" / ".encorelab" / "state.json"
    estado.write_text(json.dumps({**json.loads(estado.read_text(encoding="utf-8")), "lang": "en"}), encoding="utf-8")
    assert cp.decide({"tool_name": "AskUserQuestion"}, tmp_path / "zz") == cp.TEXTS["en"]["ask_denied_stage"]
    assert cp.stop_reason({}, tmp_path / "zz") == cp.say("en", "stop_stage", stage="Forge", phase="recon")


def _ruta_con_el_programa(root: Path, monkeypatch, codigo: str) -> dict:
    """Una ruta a la medida llevada por el programa de verdad, hablando en ``codigo``, hasta su primera etapa en curso."""
    monkeypatch.setenv("ENCORELAB_LANG", codigo)
    assert idioma.usar(codigo) == codigo
    root.mkdir()
    proyecto_preparado(root)
    pasos = {}
    accepted(root, "quiero entender qué hace mi sistema", limites="nada", modo="seguidas")
    pasos["aceptada"] = cp.route_state(root)
    start(root)
    pasos["en-curso"] = dict(cp.route_state(root), since=None)        # la hora de inicio es de cada corrida
    estado = json.loads((root / ".encorelab" / "state.json").read_text(encoding="utf-8"))
    pasos["manda"] = dict(cp.route_governs(root, estado), since=None)
    pasos["modo"] = cp.effective_mode(root, estado)
    pasos["pregunta"] = cp.decide({"tool_name": "AskUserQuestion"}, root)
    pasos["termina"] = cp.stop_reason({}, root)
    pasos["escribe"] = cp.decide(_escribe(cp.ASSISTED_REL), root)
    ruta = json.loads((root / cp.ASSISTED_REL).read_text(encoding="utf-8"))
    pasos["claves"] = (ruta["schema"], ruta["status"], ruta["mode"], [s["status"] for s in ruta["stages"]])
    return pasos


def test_de_la_ruta_a_la_medida_el_bloqueo_lee_claves_escritas_igual_en_cualquier_idioma(tmp_path, monkeypatch, idioma_falso):
    publicar(monkeypatch, idioma_falso, *cp.LANGS)
    en_zz = _ruta_con_el_programa(tmp_path / "zz", monkeypatch, idioma_falso)
    en_es = _ruta_con_el_programa(tmp_path / "es", monkeypatch, "es")
    assert en_zz == en_es
    esquema, estado, modo, etapas = en_zz["claves"]
    assert esquema == cp.ROUTE_SCHEMA and estado == "en-curso" and estado in cp.ROUTE_STATUSES and modo in cp.ROUTE_MODES
    assert etapas[0] == "en-curso" and set(etapas) <= {"pendiente", "en-curso", "hecha"}
    assert en_zz["aceptada"]["status"] == "aceptada" and en_zz["en-curso"]["running"] and en_zz["modo"] == "etapa"
    assert en_zz["pregunta"] == cp.ASK_DENIED_ROUTE
    assert en_zz["termina"] == cp.STOP_ROUTE.format(n=1, total=en_zz["en-curso"]["total"])
    # el archivo de ruta que escribió el programa en otro idioma, con el proyecto en portugués: lo mismo, en portugués
    estado = tmp_path / "zz" / ".encorelab" / "state.json"
    estado.write_text(json.dumps({**json.loads(estado.read_text(encoding="utf-8")), "lang": "pt"}), encoding="utf-8")
    assert cp.decide({"tool_name": "AskUserQuestion"}, tmp_path / "zz") == cp.TEXTS["pt"]["ask_denied_route"]
    assert cp.stop_reason({}, tmp_path / "zz") == cp.say("pt", "stop_route", n=1, total=en_zz["en-curso"]["total"])
    assert cp.decide(_escribe(cp.ASSISTED_REL), tmp_path / "zz") == cp.say("pt", "protected_route", file=cp.ASSISTED_REL)
