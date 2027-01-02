"""1.8, paso 1.5 (área «kernel»): ``encorelab lang`` muestra el idioma y lo cambia sin que se pierda nada.

Cada prueba cuida una regla de la sección 6 de ``i18n/PLAN.md`` o de las decisiones 7, 8 y 9 del encargo. Los idiomas son
los de mentira de ``test_elegir18_kernel.py``: «zz», publicado y con su propia carpeta de agentes (``zz_con_agentes``).
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, cli, global_setup as gs, idioma
from encorelab.agents import installer
from encorelab.agents.installer import MANIFEST
from encorelab.agents.registry import Registry
from encorelab.hooks.check_policy import ASSISTED_REL, ROUTE_SCHEMA
from tests.conftest import run_cli
from tests.test_elegir18_kernel import (MARCA, REGLA, anotado, casa, dos, estado, exportado, guardado,  # noqa: F401
                                        preparar, reglas, solo_zz, tres, zz_con_agentes)

PUERTA = Path(".claude") / "skills" / "encorelab" / "SKILL.md"
CONTEXTO = Path("_encore_sdd") / "inputs" / "contexto.md"


def leer(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def foto(*carpetas: Path) -> dict:
    """Cada archivo de esas carpetas con sus bytes: para comprobar que no cambió nada."""
    return {str(f): f.read_bytes() for c in carpetas if c.exists() for f in sorted(c.rglob("*")) if f.is_file()}


def poner(root: Path, archivo: str, **campos) -> None:
    path = root / ENCORE_DIR / archivo
    data = json.loads(leer(path))
    data.update(campos)
    path.write_text(json.dumps({k: v for k, v in data.items() if v is not None}), encoding="utf-8")


def correr(capsys, root: Path, *argv) -> tuple[int, str, str]:
    capsys.readouterr()
    rc = run_cli(root, *argv)
    salida = capsys.readouterr()
    return rc, salida.out, salida.err


@pytest.fixture
def listo(zz_con_agentes, tmp_path):
    """Un proyecto en español y un computador con los comandos instalados en español."""
    gs.install(cli.AGENTS_ROOT, ["claude"])
    return preparar(tmp_path / "p")


# ------------------------------------------------------------------ 1 · ver el idioma
def test_lang_muestra_los_dos_idiomas_de_donde_sale_cada_uno_y_como_cambiarlos(listo, capsys, tmp_path):
    antes = foto(listo, casa())
    rc, out, err = correr(capsys, listo, "lang")
    assert rc == 0 and err == "" and out.splitlines() == [
        "Este proyecto: Español (lo dice .encorelab/state.json)", "Este computador: Español (nadie ha elegido otro)",
        "Para cambiar los dos: encorelab lang zz", "Para cambiar solo el proyecto: encorelab lang zz --project-only"]
    idioma.guardar_computador("zz")
    _, out, _ = correr(capsys, listo, "lang")
    assert f"Este computador: zz (lo dice {idioma.archivo_computador()})" in out and "los dos: encorelab lang es|zz" in out
    idioma.borrar_computador()
    assert foto(listo, casa()) == antes                                      # mirar no cambia nada
    poner(listo, "state.json", lang=None)                                    # uno de la 1.7.0
    assert "Este proyecto: Español (no tiene otro anotado)" in correr(capsys, listo, "lang")[1]
    poner(listo, "manifest.json", lang="zz")
    (listo / ENCORE_DIR / "state.json").write_text("{ cortado", encoding="utf-8")
    assert "Este proyecto: zz (.encorelab/state.json está dañado; lo dice el registro" in correr(capsys, listo, "lang")[1]
    sub = listo / "sub"
    sub.mkdir()
    assert f"está dentro de {listo}" in correr(capsys, sub, "lang")[1]
    _, out, _ = correr(capsys, tmp_path, "lang")
    assert "esta carpeta todavía no tiene EncoreLab" in out and "Para cambiar el computador: encorelab lang zz" in out


def test_lang_json_da_lo_mismo_como_datos(listo, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("ENCORELAB_LANG", "zz")
    assert json.loads(correr(capsys, listo, "lang", "--json")[1]) == {
        "project": {"lang": "es", "source": "estado", "inside": None}, "computer": {"lang": "es", "source": "defecto"},
        "variable": "zz", "available": ["es", "zz"]}
    data = json.loads(correr(capsys, tmp_path, "lang", "--json")[1])
    assert data["project"] == {"lang": None, "source": None, "inside": None}


def test_con_un_solo_idioma_publicado_lang_lo_dice(tmp_path, capsys):
    rc, out, _ = correr(capsys, tmp_path, "lang")
    assert rc == 0 and out.splitlines()[-1] == "Este EncoreLab trae un solo idioma: Español."


# ------------------------------------------------------------------ 2 y 3 · cambiarlo: el recorrido completo
def test_ida_y_vuelta_cambia_mensajes_skills_reglas_y_comandos_del_computador(listo, capsys):
    de_usuario = casa() / PUERTA
    assert MARCA not in leer(listo / PUERTA) and MARCA not in leer(de_usuario)
    agentes, respuestas = anotado(listo)["agents"], leer(listo / ENCORE_DIR / "setup.json")
    rc, out, err = correr(capsys, listo, "lang", "zz")
    assert rc == 0 and err == ""
    assert "⟦✓ Este proyecto ahora está en zz.⟧" in out and "⟦✓ Este computador ahora está en zz." in out   # ya en el nuevo
    assert (estado(listo)["lang"], estado(listo)["chat_language"], estado(listo)["doc_language"]) == ("zz",) * 3
    assert anotado(listo)["lang"] == "zz" and anotado(listo)["agents"] == agentes and anotado(listo)["kept"] == []
    for archivo in (listo / ".claude" / "skills").rglob("SKILL.md"):
        assert MARCA in leer(archivo), archivo
    assert reglas(listo)[1].startswith("⟦") and "zz" in reglas(listo)[1]
    assert guardado() == "zz\n" and MARCA in leer(de_usuario) and gs.status()["lang"] == "zz"
    assert gs.refresh_if_stale() is None and gs.differs_from_project(listo) == []
    assert "⟦" in correr(capsys, listo, "resume")[1]                         # los mensajes que siguen
    assert installer.manifest_status(listo)["modified"] == []
    # y de vuelta
    rc, out, err = correr(capsys, listo, "lang", "Español")
    assert rc == 0 and err == "" and "✓ Este proyecto ahora está en Español." in out and "⟦" not in out
    assert (estado(listo)["lang"], estado(listo)["chat_language"], estado(listo)["doc_language"]) == ("es",) * 3
    assert all(MARCA not in leer(f) for f in (listo / ".claude" / "skills").rglob("SKILL.md"))
    assert reglas(listo)[1] == REGLA.format("español") and guardado() == "es\n" and MARCA not in leer(de_usuario)
    assert anotado(listo)["agents"] == agentes and leer(listo / ENCORE_DIR / "setup.json") == respuestas
    assert "⟦" not in correr(capsys, listo, "resume")[1] and run_cli(listo, "doctor") == 0


def test_con_project_only_el_computador_no_cambia(listo, capsys):
    antes = foto(casa())
    rc, out, _ = correr(capsys, listo, "lang", "zz", "--project-only")
    assert rc == 0 and foto(casa()) == antes and "computador" not in out
    assert estado(listo)["lang"] == "zz" and MARCA in leer(listo / PUERTA)


def test_fuera_de_un_proyecto_cambia_solo_el_computador_y_lo_dice(listo, tmp_path, capsys):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    rc, out, _ = correr(capsys, vacia, "lang", "zz")
    assert rc == 0 and "cambió solo el computador" in out and list(vacia.iterdir()) == []
    assert guardado() == "zz\n" and MARCA in leer(casa() / PUERTA) and estado(listo)["lang"] == "es"
    antes = foto(casa(), vacia)
    rc, out, err = correr(capsys, vacia, "lang", "es", "--project-only")     # sin proyecto no hay qué cambiar
    assert rc == 1 and out == "" and "no cambié nada" in err and foto(casa(), vacia) == antes
    sub = listo / "sub"
    sub.mkdir()
    rc, out, _ = correr(capsys, sub, "lang", "es")                           # dentro de un proyecto, pero no en su carpeta
    assert rc == 0 and f"dentro del proyecto {listo}, que no cambió" in out


def test_sin_comandos_instalados_lang_guarda_el_idioma_y_no_instala_nada(zz_con_agentes, tmp_path, capsys):
    rc, out, _ = correr(capsys, tmp_path, "lang", "zz")
    assert rc == 0 and guardado() == "zz\n" and [p.name for p in casa().iterdir()] == [ENCORE_DIR]
    assert "encorelab setup" in out
    assert cli.main(["setup", "--engine", "claude"]) == 0 and MARCA in leer(casa() / PUERTA)     # y `setup` ya sale en ese


@pytest.mark.parametrize("pedido", ["pt", "klingon", ""])
def test_lang_acepta_solo_idiomas_publicados(listo, capsys, pedido):
    antes = foto(listo, casa())
    rc, out, err = correr(capsys, listo, "lang", pedido)
    assert rc == 2 and out == "" and err == f"✗ no tengo el idioma «{pedido}». Los que hay: es (Español), zz (zz)\n"
    assert foto(listo, casa()) == antes
    rc, _, err = correr(capsys, listo, "lang", "--project-only")
    assert rc == 2 and "necesita el idioma nuevo" in err


def test_lang_acepta_las_formas_comunes_de_escribirlo(tres, tmp_path, capsys):
    root = preparar(tmp_path / "p")
    for escrito, codigo in (("pt-BR", "pt"), ("English", "en"), ("português", "pt"), ("es_CL", "es")):
        assert run_cli(root, "lang", escrito) == 0 and estado(root)["lang"] == codigo == guardado().strip(), escrito


def test_lang_json_dice_que_cambio(listo, capsys):
    rc, out, _ = correr(capsys, listo, "lang", "zz", "--json")
    data = json.loads(out)
    assert rc == 0 and data["ok"] and data["lang"] == "zz" and data["project"]["before"] == "es"
    assert data["project"]["fields"] == ["chat_language", "doc_language", "lang"] and data["computer"]["saved"]


# ------------------------------------------------------------------ 3 · lo que eligió o editó la persona
def test_una_skill_editada_a_mano_se_conserva_y_se_avisa(listo, capsys):
    with open(listo / PUERTA, "a", encoding="utf-8") as fh:
        fh.write("una nota mía\n")
    with open(casa() / PUERTA, "a", encoding="utf-8") as fh:
        fh.write("otra nota mía\n")
    suya, del_usuario = leer(listo / PUERTA), leer(casa() / PUERTA)
    rc, out, _ = correr(capsys, listo, "lang", "zz")
    assert rc == 0 and leer(listo / PUERTA) == suya and leer(casa() / PUERTA) == del_usuario
    assert ".claude/skills/encorelab: lo modificaste tú" in out and "No toqué encorelab en" in out
    assert MARCA in leer(listo / PUERTA.parents[1] / "encoreauto" / "SKILL.md")     # las demás sí cambiaron


def test_el_idioma_del_chat_y_el_de_los_documentos_cambian_solo_si_eran_el_anterior(tres, tmp_path, capsys):
    root = preparar(tmp_path / "p", "--chat-language", "en")
    rc, out, _ = correr(capsys, root, "lang", "pt")
    assert rc == 0 and (estado(root)["chat_language"], estado(root)["doc_language"]) == ("en", "pt")
    assert "encorelab state set chat_language=pt" in out and "state set doc_language" not in out
    assert "inglés" in reglas(root)[1]                                       # la regla sigue diciendo lo que eligió
    # escrito como nombre es el mismo idioma; con más detalle, lo eligió la persona
    poner(root, "state.json", chat_language="Português", doc_language="pt-PT")
    _, out, _ = correr(capsys, root, "lang", "es")
    assert (estado(root)["chat_language"], estado(root)["doc_language"]) == ("es", "pt-PT")
    assert "encorelab state set doc_language=es" in out and "state set chat_language" not in out


# ------------------------------------------------------------------ 4 · lo que no cambia
def test_los_documentos_ya_escritos_no_cambian_y_lo_dice(listo, capsys):
    (listo / "_encore_sdd" / "specs.md").write_text("# Lo que hace el sistema\n", encoding="utf-8")
    antes = {k: v for k, v in foto(listo / "_encore_sdd").items() if not k.endswith("contexto.md")}
    _, out, _ = correr(capsys, listo, "lang", "zz")
    assert {k: v for k, v in foto(listo / "_encore_sdd").items() if not k.endswith("contexto.md")} == antes
    assert "Los documentos que ya están escritos quedan en su idioma" in out


@pytest.mark.parametrize("fin", ["\n", "\r\n"])
def test_contexto_se_reescribe_solo_si_la_persona_no_lo_edito(listo, capsys, fin):
    path = listo / CONTEXTO
    original = path.read_bytes()
    path.write_bytes(original.replace(b"\n", fin.encode()))
    _, out, _ = correr(capsys, listo, "lang", "zz")
    nuevo = path.read_bytes()
    assert "⟦" in nuevo.decode("utf-8") and (b"\r\n" in nuevo) == (fin == "\r\n") and "contexto.md quedó en el idioma nuevo" in out
    assert run_cli(listo, "lang", "es") == 0 and path.read_bytes() == original.replace(b"\n", fin.encode())
    path.write_bytes(path.read_bytes() + "Mi nota.\n".encode("utf-8"))        # una línea suya y ya no se toca
    suyo = path.read_bytes()
    _, out, _ = correr(capsys, listo, "lang", "zz")
    assert path.read_bytes() == suyo and "porque tiene cambios tuyos" in out


def test_contexto_citado_por_los_agentes_no_se_mueve(listo, capsys):
    claims = listo / "_encore_sdd" / "claims"
    claims.mkdir(parents=True, exist_ok=True)
    (claims / "x.jsonl").write_text('{"path": "_encore_sdd/inputs/contexto.md"}\n', encoding="utf-8")
    antes = (listo / CONTEXTO).read_bytes()
    _, out, _ = correr(capsys, listo, "lang", "zz")
    assert (listo / CONTEXTO).read_bytes() == antes and "los agentes ya lo citan" in out


def test_con_una_ruta_a_la_medida_abierta_sus_textos_no_cambian_y_lo_dice(listo, capsys):
    from encorelab.assisted import CONTEXT_BEGIN, CONTEXT_END
    bloque = f"\n{CONTEXT_BEGIN}\nObjetivo: lo mío\n{CONTEXT_END}\n"
    with open(listo / CONTEXTO, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(bloque)
    ruta = listo / ASSISTED_REL
    ruta.write_text(json.dumps({"schema": ROUTE_SCHEMA, "status": "en-curso", "stages": [{"alias": "mirar"}]}), encoding="utf-8")
    antes = ruta.read_bytes()
    _, out, _ = correr(capsys, listo, "lang", "zz")
    assert ruta.read_bytes() == antes and "ruta a la medida abierta" in out
    contexto = leer(listo / CONTEXTO)
    assert contexto.startswith("⟦") or "⟦" in contexto.split(CONTEXT_BEGIN)[0]
    assert contexto.endswith(bloque)                                         # el bloque de la ruta queda igual
    poner(listo, ruta.name, status="terminada")
    assert "ruta a la medida abierta" not in correr(capsys, listo, "lang", "es")[1]


# ------------------------------------------------------------------ 5 · que no se pierda nada si se corta
def test_un_proyecto_de_una_version_mas_nueva_no_cambia_nada(listo, capsys):
    poner(listo, "manifest.json", version="99.0.0")
    antes = foto(listo, casa())
    rc, out, err = correr(capsys, listo, "lang", "zz")
    assert rc == 1 and out == "" and "es de la versión 99.0.0" in err and foto(listo, casa()) == antes
    poner(listo, "manifest.json", version=__version__)
    data = json.loads(leer(gs.manifest_path()))                              # lo mismo con los comandos del computador
    gs.manifest_path().write_text(json.dumps({**data, "version": "99.0.0"}), encoding="utf-8")
    antes = foto(listo, casa())
    rc, out, err = correr(capsys, listo, "lang", "zz")
    assert rc == 1 and out == "" and "99.0.0" in err and foto(listo, casa()) == antes
    assert run_cli(listo, "lang", "zz", "--project-only") == 0               # el proyecto solo sí se puede


def test_un_proyecto_sin_agentes_de_una_version_mas_nueva_tampoco_cambia(dos, tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "lang", "zz") == 0 and estado(tmp_path)["lang"] == "zz"
    poner(tmp_path, "state.json", version="99.0.0")
    assert run_cli(tmp_path, "lang", "es") == 1 and estado(tmp_path)["lang"] == "zz"


@pytest.mark.parametrize("corte", [OSError(28, "no queda espacio"), KeyboardInterrupt()])
def test_si_la_copia_se_corta_repetir_el_comando_la_termina(listo, capsys, monkeypatch, corte):
    de_verdad, hechas = installer._put_skill, []

    def cortada(src, dest):
        if len(hechas) == 5:
            raise corte
        hechas.append(dest)
        de_verdad(src, dest)
    with monkeypatch.context() as m:
        m.setattr(installer, "_put_skill", cortada)
        rc, out, err = correr(capsys, listo, "lang", "zz")
    assert rc == (1 if isinstance(corte, OSError) else 130) and estado(listo)["lang"] == "zz"    # el idioma ya quedó guardado
    if rc == 1:
        assert "Repite el comando para terminar" in err and guardado() == "zz\n"
    marcas = [MARCA in leer(f) for f in (listo / ".claude" / "skills").rglob("SKILL.md")]
    assert any(marcas) and not all(marcas) and anotado(listo)["lang"] == "es"
    rc, out, _ = correr(capsys, listo, "doctor")                             # a medias no es «proyecto: ✓»
    assert rc == 1 and "un cambio de idioma no terminó" in out and "`encorelab lang zz --project-only`" in out
    rc, out, _ = correr(capsys, listo, "lang", "zz")
    assert rc == 0 and "ya estaba en zz" in out and anotado(listo)["kept"] == [] and anotado(listo)["lang"] == "zz"
    assert all(MARCA in leer(f) for f in (listo / ".claude" / "skills").rglob("SKILL.md"))
    assert estado(listo)["chat_language"] == "zz" and guardado() == "zz\n" and MARCA in leer(casa() / PUERTA)
    assert "no terminó" not in correr(capsys, listo, "doctor")[1]


def test_si_el_estado_no_se_puede_guardar_no_cambia_nada(listo, capsys, monkeypatch):
    def sin_permiso(path, data):
        raise PermissionError(13, "sin permiso", str(path))
    antes = foto(listo, casa())
    monkeypatch.setattr(installer, "_write_json", sin_permiso)
    rc, out, err = correr(capsys, listo, "lang", "zz")
    assert rc == 1 and out == "" and "No cambié nada" in err and foto(listo, casa()) == antes


def test_si_el_computador_no_se_puede_guardar_el_proyecto_cambia_y_lo_dice(listo, tmp_path, capsys, monkeypatch):
    def sin_permiso(*_):
        raise PermissionError(13, "sin permiso")
    with monkeypatch.context() as m:
        m.setattr(idioma, "guardar_computador", sin_permiso)
        rc, _, err = correr(capsys, listo, "lang", "zz")
    assert rc == 1 and "No pude guardar el idioma de este computador" in err and MARCA in leer(listo / PUERTA)
    with monkeypatch.context() as m:                                         # fuera de un proyecto: no cambió nada
        m.setattr(idioma, "guardar_computador", sin_permiso)
        rc, out, _ = correr(capsys, tmp_path, "lang", "zz")
    assert rc == 1 and out == ""
    with monkeypatch.context() as m:                                         # otro comando está instalando los comandos
        m.setattr(gs, "install", lambda *a, **k: (_ for _ in ()).throw(gs.Busy("ocupado")))
        rc, _, err = correr(capsys, listo, "lang", "zz")
    assert rc == 1 and "ocupado" in err and "Repite el comando" in err and guardado() == "zz\n"
    assert run_cli(listo, "lang", "zz") == 0 and MARCA in leer(casa() / PUERTA)


def test_con_el_estado_danado_lang_no_cambia_nada_y_el_idioma_se_recupera(listo, capsys):
    assert run_cli(listo, "lang", "zz") == 0
    (listo / ENCORE_DIR / "state.json").write_text("{ cortado", encoding="utf-8")
    antes = foto(listo, casa())
    rc, out, err = correr(capsys, listo, "lang", "es")
    assert rc == 1 and out == "" and "encorelab init --force" in err and foto(listo, casa()) == antes
    assert run_cli(listo, "init", "--force", "--yes") == 0                   # el arreglo que dice el mensaje
    assert estado(listo)["lang"] == estado(listo)["chat_language"] == "zz" and MARCA in leer(listo / PUERTA)


# ------------------------------------------------------------------ 6 y 10 · la variable
def test_la_variable_con_otro_idioma_se_avisa_y_se_dice_como_quitarla(listo, capsys, monkeypatch):
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    _, out, _ = correr(capsys, listo, "lang", "zz")
    quitar = "Remove-Item Env:ENCORELAB_LANG" if os.name == "nt" else "unset ENCORELAB_LANG"
    assert "La variable ENCORELAB_LANG dice Español" in out and quitar in out
    for valor in ("zz", "klingon", ""):                                      # dice el que se pidió, o nada que exista
        monkeypatch.setenv("ENCORELAB_LANG", valor)
        assert "ENCORELAB_LANG" not in correr(capsys, listo, "lang", "zz")[1], valor
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    assert "La variable ENCORELAB_LANG dice Español" in correr(capsys, listo, "lang")[1]


# ------------------------------------------------------------------ 7 · un idioma al que le faltan agentes
@pytest.mark.parametrize("sacar", [1, 3, 20])
def test_un_catalogo_cortado_que_trae_las_puertas_detiene_todo_sin_tocar_nada(listo, zz_con_agentes, tmp_path, capsys, sacar):
    assert run_cli(listo, "lang", "zz") == 0
    otro = preparar(tmp_path / "otro")
    nuevo = tmp_path / "nuevo"
    nuevo.mkdir()
    idioma.usar("es")
    fuera = [a for a in Registry(zz_con_agentes).installable() if a.name.startswith("encore-")][:sacar]
    for a in fuera:
        shutil.rmtree(a.dir)
    reg = Registry(zz_con_agentes)
    assert reg.flaw() is None and reg.missing() == sorted(a.name for a in fuera)       # las puertas están: antes pasaba
    antes = foto(listo, otro, nuevo, casa())
    for root, argv in ((listo, ("update",)), (otro, ("lang", "zz")), (nuevo, ("lang", "zz")), (nuevo, ("init", "--yes", "--lang", "zz")),
                       (listo, ("agents", "install"))):
        rc, out, err = correr(capsys, root, *argv)
        assert rc == 1 and "que en español sí está" in err and "No cambié nada" in err, (argv, out, err)
        assert foto(listo, otro, nuevo, casa()) == antes, argv
    assert run_cli(listo, "lang", "es") == 0                                 # al idioma que está completo sí se puede ir


def test_lo_que_se_retira_se_calcula_contra_el_espanol(listo, zz_con_agentes):
    assert Registry(zz_con_agentes).original().root == cli.AGENTS_ROOT
    assert Registry(cli.AGENTS_ROOT).original().root == cli.AGENTS_ROOT and Registry(cli.AGENTS_ROOT).missing() == []
    movido = next(a for a in Registry(zz_con_agentes).installable(("core",)) if a.name == "encore-scout")
    destino = zz_con_agentes / "incubating" / "encore-scout"                 # está, pero donde ya no se instala
    destino.parent.mkdir(exist_ok=True)
    shutil.move(str(movido.dir), str(destino))
    assert Registry(zz_con_agentes).problem() is None
    res = installer.update(listo, zz_con_agentes)
    assert res["retired"] == [] and (listo / ".claude" / "skills" / "encore-scout" / "SKILL.md").is_file()


def test_un_idioma_sin_carpeta_de_agentes_usa_la_del_espanol_y_no_es_un_error(dos, tmp_path, capsys):
    root = preparar(tmp_path / "p")
    antes = foto(root / ".claude" / "skills")
    assert run_cli(root, "lang", "zz") == 0 and foto(root / ".claude" / "skills") == antes and reglas(root)[1].startswith("⟦")


# ------------------------------------------------------------------ 8 · doctor
def test_doctor_distingue_otro_idioma_de_otra_version(listo, capsys):
    assert run_cli(listo, "lang", "zz", "--project-only") == 0
    idioma.usar("es")
    aviso, = gs.differs_from_project(listo)
    assert "están en otro idioma" in aviso and "está en Español" in aviso and "en zz;" in aviso
    assert "`encorelab lang zz`" in aviso and "`encorelab lang es --project-only`" in aviso and "versión" not in aviso
    rc, out, _ = correr(capsys, listo, "doctor")
    assert rc == 0 and "están en otro idioma" in out                         # es un aviso, no una falla
    assert run_cli(listo, "lang", "zz") == 0 and gs.differs_from_project(listo) == []      # lo que dice que hagas lo arregla
    idioma.usar("es")


@pytest.mark.parametrize("del_computador, del_proyecto, hacer", [
    (__version__, "1.5.0", "`encorelab update`"), ("1.5.0", __version__, "`encorelab setup`"),
    ("1.5.0", "1.6.0", "`encorelab setup` y, en este proyecto, `encorelab update`"), ("99.0.0", __version__, "`encorelab upgrade`")])
def test_doctor_dice_que_hacer_con_cada_version(listo, del_computador, del_proyecto, hacer):
    with open(listo / PUERTA, "a", encoding="utf-8") as fh:
        fh.write("la de otra versión\n")
    poner(listo, "manifest.json", version=del_proyecto)
    data = json.loads(leer(gs.manifest_path()))
    gs.manifest_path().write_text(json.dumps({**data, "version": del_computador}), encoding="utf-8")
    aviso, = gs.differs_from_project(listo)
    assert "son de otra versión" in aviso and aviso.endswith(hacer) and "idioma" not in aviso


# ------------------------------------------------------------------ 9 y 10 · dentro de un paquete exportado
@pytest.fixture
def plugin(exportado, tmp_path_factory):
    """En el programa copiado, «zz» cuenta como publicado: se agrega a la lista que trae su ``idioma.py``."""
    for path in tmp_path_factory.getbasetemp().rglob("lib/encorelab/idioma.py"):
        path.write_text(leer(path).replace('PUBLICADOS = ("es",)', 'PUBLICADOS = ("es", "zz")'), encoding="utf-8")
    return exportado


def test_en_un_plugin_pedir_otro_idioma_lo_dice_y_no_cambia_nada(plugin, tmp_path):
    root, nuevo = tmp_path / "p", tmp_path / "nuevo"
    root.mkdir(), nuevo.mkdir()
    assert plugin(root, "init", "--yes", "--primary", "claude", "--secondary", "none").returncode == 0
    antes = foto(root, nuevo, casa())
    for carpeta, argv in ((root, ("lang", "es")), (nuevo, ("lang", "es")), (nuevo, ("init", "--yes", "--lang", "es")),
                          (nuevo, ("setup", "--lang", "es"))):
        r = plugin(carpeta, *argv)
        assert r.returncode == 2 and "trae los agentes solo en zz, no en Español" in r.stderr and r.stdout == "", (argv, r)
        assert "Traceback" not in r.stderr and foto(root, nuevo, casa()) == antes
    # la variable la puso el lanzador: no se avisa, ni al mirar ni al cambiar al idioma del paquete
    for argv in (("lang",), ("lang", "zz")):
        r = plugin(root, *argv)
        assert r.returncode == 0 and "ENCORELAB_LANG" not in r.stdout, (argv, r)


def test_cuando_viaja_un_idioma(solo_zz, monkeypatch):
    assert idioma.del_paquete() == "zz" and idioma.no_viaja("es") and not idioma.no_viaja("zz")
    monkeypatch.setattr(idioma, "_exportado", lambda: True)                  # un paquete de claude.ai: no viaja ninguna skill
    shutil.rmtree(solo_zz)
    monkeypatch.setenv("ENCORELAB_LANG", "zz")                               # lo dice la variable que pone su lanzador
    assert idioma.del_paquete() == "zz" and idioma.no_viaja("es") and not idioma.no_viaja("zz")


def test_un_plugin_en_espanol_no_cambia_a_un_idioma_que_usaria_sus_skills(dos, monkeypatch):
    assert idioma.del_paquete() is None and not idioma.no_viaja("zz")        # instalado: «zz» usa las del español
    monkeypatch.setattr(idioma, "_PAQUETE", idioma.RAIZ)
    (idioma.RAIZ / "es" / "skills").mkdir()
    monkeypatch.setattr(idioma, "_exportado", lambda: True)
    assert idioma.del_paquete() == "es" and idioma.no_viaja("zz") and not idioma.no_viaja("es")
