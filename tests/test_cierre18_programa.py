"""1.8, paso 1.7 (área «programa»): las partes de los pasos 1.5 y 1.6 funcionan juntas.

Dos grupos. **Lo que faltaba:** las fases, las etapas y los niveles se ven con su nombre y no con su clave, los
conteos dicen uno o varios, un paquete exportado no le cambia el idioma a un proyecto sin que se lo pidan, y un
computador que viene de la 1.7.0 tiene marcado Español. **El recorrido de punta a punta:** una copia del programa con
los tres idiomas publicados (el inglés y el portugués de verdad), una carpeta de usuario vacía y cada paso en un
proceso aparte, desde el instalador hasta el bloqueo de lo exportado. El portugués lleva ahí agentes propios, con una
marca, y el inglés usa los del español, que es como está hoy.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import encorelab
from encorelab import ENCORE_DIR, cli, export, global_setup as gs, idioma, routes, setup_wizard as sw
from encorelab.agents import installer
from encorelab.agents.installer import CatalogueError
from encorelab.agents.registry import Registry
from encorelab.hooks import check_policy as cp
from tests.conftest import run_cli
from tests.test_elegir18_cambiar import correr, foto, plugin  # noqa: F401
from tests.test_elegir18_instaladores import ASK, QUESTION, posix, smoke, tty
from tests.test_elegir18_kernel import (MARCA, anotado, casa, dos, estado, exportado, guardado, persona,  # noqa: F401
                                        preparar, reglas, solo_zz, tres, zz_con_agentes)
from tests.test_instaladores15 import World, stubs  # noqa: F401

PAQUETE = Path(encorelab.__file__).resolve().parent
TRES = ("es", "en", "pt")
MARCA_PT = "⟦agente em português⟧"
SIN_BASURA = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


# ------------------------------------------------------------------ 2 · valores que se ven con su nombre
@pytest.mark.parametrize("lang", TRES)
def test_el_bloqueo_nombra_las_etapas_y_las_fases_como_el_programa(lang):
    """El bloqueo corre suelto y lleva sus nombres adentro: tienen que ser los mismos de ``routes``."""
    idioma.usar(lang)
    assert {f: cp.phase_shown(lang, f) for f in routes.PHASE_NAME} == dict(routes.PHASE_NAME)
    assert {e: cp.stage_shown(lang, e) for e in routes.STAGE_NAME} == dict(routes.STAGE_NAME)
    assert cp.phase_shown(lang, "una_que_no_existe") == "una_que_no_existe"


def test_los_niveles_y_la_fase_se_muestran_con_su_nombre_y_se_guardan_con_su_clave(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(idioma, "PUBLICADOS", TRES)
    muestra = {"es": ("Nivel: ligero → detallado.", "(fase init)"), "en": ("Level: light → detailed.", '(phase "start")'),
               "pt": ("Nível: leve → detalhado.", "(fase “início”)")}
    for lang, (nivel, fase) in muestra.items():
        root = preparar(tmp_path / lang, "--level", "ligero", "--lang", lang)
        rc, out, _ = correr(capsys, root, "init", "--yes", "--force", "--level", "detallado")
        assert rc == 0 and nivel in out and fase in out, out
        assert json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8"))["level"] == "detallado"
        assert estado(root)["phase"] == "init"


def test_la_explicacion_de_un_nivel_no_repite_su_nombre():
    for lang in TRES:
        idioma.usar(lang)
        for clave, nivel in sw.LEVELS.items():
            assert not nivel["help"].lower().startswith(sw.level_name(clave)), (lang, nivel["help"])


def test_los_conteos_dicen_uno_o_varios():
    def cuenta(a, b, c):
        return cli._renewed({"updated": ["x"] * a, "created": ["x"] * b, "kept": ["x"] * c})
    esperado = {"es": ("1 actualizado · 1 archivo nuevo · 1 conservado", "0 actualizados · 2 archivos nuevos · 3 conservados"),
                "en": ("1 updated · 1 new file · 1 kept", "0 updated · 2 new files · 3 kept"),
                "pt": ("1 atualizado · 1 arquivo novo · 1 mantido", "0 atualizados · 2 arquivos novos · 3 mantidos")}
    for lang, (uno, varios) in esperado.items():
        idioma.usar(lang)
        assert (cuenta(1, 1, 1), cuenta(0, 2, 3)) == (uno, varios)


@pytest.mark.parametrize("lang, menu, resumen, avisos", [
    ("es", "1) ligero     rápido y barato", "completo", ("decía nivel detallado, pero el ciclo", "1 agente instalado.")),
    ("en", "1) light      fast and cheap", "full", ("level detailed, but the cycle", "1 agent installed.")),
    ("pt", "1) leve       rápido e barato", "completo", ("nível detalhado, mas o ciclo", "1 agente instalado."))])
def test_el_asistente_de_init_nombra_los_niveles_y_cuenta_uno(persona, monkeypatch, tmp_path, capsys, lang, menu, resumen,
                                                              avisos):
    """El menú, el resumen y los avisos usan el nombre; el comando que se sugiere, la clave, que es lo que se escribe."""
    monkeypatch.setattr(idioma, "PUBLICADOS", TRES)
    root = preparar(tmp_path / "p", "--lang", lang)
    ajustes = root / ENCORE_DIR / "setup.json"
    guardado_ = json.loads(ajustes.read_text(encoding="utf-8"))
    ajustes.write_text(json.dumps({**guardado_, "level": "detallado"}), encoding="utf-8")   # el ciclo va en `completo`
    de_verdad = installer.install
    monkeypatch.setattr(installer, "install", lambda *a, **k: {**de_verdad(*a, **k), "agents": 1})
    rc, out, _ = correr(capsys, root, "init", "--yes", "--force")
    assert rc == 0 and avisos[0] in out and avisos[1] in out and "--level detallado" in out, out
    ajustes.write_text(json.dumps({**guardado_, "level": "detallado"}), encoding="utf-8")
    persona(nadie=True)
    rc, out, _ = correr(capsys, root, "init", "--force")
    fila = next(x for x in out.splitlines() if re.match(r" │ (Nivel|Level|Nível) ", x))
    assert rc == 0 and menu in out and avisos[0] in out and fila.split()[2] == resumen, out


@pytest.mark.parametrize("lang, dice", [("es", "ya está cerrado (fase diseno)"), ("en", 'is already closed (phase "design")'),
                                        ("pt", "já está fechado (fase “banco de destino”)")])
def test_el_plan_cerrado_dice_la_fase_por_su_nombre(tmp_path, capsys, monkeypatch, lang, dice):
    monkeypatch.setattr(idioma, "PUBLICADOS", TRES)
    root = preparar(tmp_path / "p", "--lang", lang, "--route", "rebuild", "--objective", "uno")
    datos = {**estado(root), "phase": "datos-objetivo" if lang == "pt" else "diseno"}
    (root / ENCORE_DIR / "state.json").write_text(json.dumps(datos), encoding="utf-8")
    rc, out, _ = correr(capsys, root, "init", "--yes", "--force", "--objective", "dos")
    assert rc == 0 and dice in out, out


@pytest.mark.parametrize("lang, uno, dos", [("es", " · 1 retirado", " · 2 retirados"), ("en", " · 1 retired", " · 2 retired"),
                                            ("pt", " · 1 retirado", " · 2 retirados")])
def test_update_cuenta_un_retirado_en_singular(tmp_path, capsys, monkeypatch, lang, uno, dos):
    monkeypatch.setattr(idioma, "PUBLICADOS", TRES)
    root = preparar(tmp_path / "p", "--lang", lang)
    de_verdad = cli.update_project
    for quedan, dice in ((["a"], uno), (["a", "b"], dos)):
        monkeypatch.setattr(cli, "update_project", lambda *a, **k: {**de_verdad(*a, **k), "retired": quedan})
        rc, out, _ = correr(capsys, root, "update")
        assert rc == 0 and out.splitlines()[0].endswith(dice), out


@pytest.mark.parametrize("lang, dice", [("es", "Quitado 1 archivo · "), ("en", "Removed 1 file · "), ("pt", "Removido 1 arquivo · ")])
def test_quitar_un_solo_archivo_lo_dice_en_singular(tmp_path, capsys, monkeypatch, lang, dice):
    monkeypatch.setattr(idioma, "PUBLICADOS", TRES)
    idioma.guardar_computador(lang)
    gs.install(cli.AGENTS_ROOT, ["claude"])
    for sobra in ("encoreauto", "encoreidea"):
        shutil.rmtree(casa() / ".claude" / "skills" / sobra)
    resto = list((casa() / ".claude" / "skills" / "encorelab").rglob("*"))
    for archivo in resto:
        if archivo.is_file() and archivo.name != "SKILL.md":
            archivo.unlink()
    _, out, _ = correr(capsys, tmp_path, "setup", "--uninstall")
    assert dice in out


# ------------------------------------------------------------------ 3 · un paquete exportado en otro idioma
def test_un_paquete_en_otro_idioma_se_detiene_sin_tocar_nada_y_dice_las_dos_salidas(plugin, tmp_path):
    """``update`` volvía a copiar los agentes del paquete sobre un proyecto en español: le cambiaba el idioma callado."""
    root = preparar(tmp_path / "p")                                          # en español, con el EncoreLab instalado
    antes = foto(root, casa())
    for argv in (("update",), ("init", "--yes", "--force"), ("agents", "install", "--engine", "claude-code"),
                 ("agents", "install", "--engine", "codex")):
        r = plugin(root, *argv)
        assert r.returncode == 1 and "Traceback" not in r.stderr, (argv, r.stdout, r.stderr)
        assert "este proyecto está en Español" in r.stderr and "No cambié nada." in r.stderr
        assert "`encorelab lang zz --project-only`" in r.stderr and "usa el EncoreLab instalado en tu computador" in r.stderr
        assert foto(root, casa()) == antes, argv
    # la primera salida: el cambio se pide, y desde ahí el paquete lo pone al día
    assert plugin(root, "lang", "zz", "--project-only").returncode == 0
    assert estado(root)["lang"] == "zz" and MARCA in (root / ".claude/skills/encorelab/SKILL.md").read_text(encoding="utf-8")
    assert plugin(root, "update").returncode == 0


def test_la_otra_salida_es_el_encorelab_instalado(tmp_path, capsys):
    root = preparar(tmp_path / "p")
    rc, out, _ = correr(capsys, root, "update")
    assert rc == 0 and estado(root)["lang"] == "es"


def test_una_carpeta_de_agentes_elegida_a_mano_no_se_mira(solo_zz, tmp_path):
    """``--agents-root`` lo pasa la persona: ahí el paquete no decide nada."""
    root = tmp_path / "p"
    root.mkdir()
    suya = tmp_path / "agentes"
    shutil.copytree(solo_zz, suya)
    installer.install(root, suya, ["claude-code"], lang="zz")
    (root / ENCORE_DIR).mkdir(exist_ok=True)
    (root / ENCORE_DIR / "state.json").write_text(json.dumps({"lang": "es"}), encoding="utf-8")
    assert installer.catalogue_problem(root, suya) is None
    assert "está en Español" in installer.catalogue_problem(root, solo_zz)
    with pytest.raises(CatalogueError, match="está en Español"):
        installer.update(root, solo_zz)


def test_un_paquete_sabe_su_idioma_por_su_lanzador(solo_zz, monkeypatch, tmp_path):
    """Un idioma sin agentes propios se exporta con los del español: mirar la carpeta lo hacía pasar por español."""
    (tmp_path / "encorelab").mkdir()
    monkeypatch.setattr(idioma, "__file__", str(tmp_path / "encorelab" / "idioma.py"))
    lanzador = tmp_path / "run.py"
    idioma.usar("zz")
    lanzador.write_text(export.runner(), encoding="utf-8")
    assert idioma._del_lanzador() == "zz"
    solo_zz.rename(idioma.RAIZ / "es" / "skills")                            # solo viajan los del español
    assert idioma.del_paquete() == "zz" and idioma.no_viaja("es") and not idioma.no_viaja("zz")
    lanzador.write_text("import sys\n", encoding="utf-8")                     # un lanzador que no lo dice
    assert idioma._del_lanzador() is None and idioma.del_paquete() == "es"


# ------------------------------------------------------------------ 4 · la ayuda de init
def test_la_ayuda_de_init_ya_no_dice_que_el_chat_parte_en_espanol(capsys):
    for lang, dice in (("es", "el mismo del proyecto"), ("en", "the same as the project's"), ("pt", "o mesmo do projeto")):
        idioma.usar(lang)
        with pytest.raises(SystemExit):
            cli.build_parser().parse_args(["init", "--help"])
        ayuda = " ".join(capsys.readouterr().out.split())
        assert ayuda.count(dice) == 2 and not re.search(r"(nuevo|project|novo): es\)", ayuda), ayuda


# ------------------------------------------------------------------ 5 · un computador que viene de la 1.7.0
@pytest.mark.parametrize("argv", [("setup", "--engine", "claude"), ("init", "--primary", "claude", "--secondary", "none")])
def test_en_un_computador_de_la_1_7_la_marcada_es_espanol_y_enter_lo_deja_igual(tres, persona, monkeypatch, tmp_path, argv):
    gs.install(cli.AGENTS_ROOT, ["claude"])                                  # ya tiene los comandos y ningún idioma guardado
    assert guardado() is None
    preguntas = persona("")
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    assert idioma.sugerido() == "es"
    assert run_cli(tmp_path, *argv) == 0
    assert len(preguntas) == 1 and "[2]" in preguntas[0] and idioma.activo() == "es"
    assert guardado().strip() == "es"


def test_en_un_computador_nuevo_o_con_idioma_guardado_la_marcada_sigue_al_sistema(tres, monkeypatch):
    monkeypatch.setenv("LC_ALL", "pt_BR.UTF-8")
    assert idioma.sugerido() == "pt"
    gs.install(cli.AGENTS_ROOT, ["claude"])
    assert idioma.sugerido() == "es"
    idioma.guardar_computador("en")
    assert idioma.sugerido() == "pt"


@pytest.mark.parametrize("lang", ["en", "es", "pt"])
def test_setup_guarda_el_idioma_que_le_llega_del_instalador(tres, monkeypatch, tmp_path, lang):
    """El instalador no guarda nada: le pasa el idioma a ``setup`` en ``ENCORELAB_LANG``, y él lo deja en el computador."""
    monkeypatch.setenv("ENCORELAB_LANG", lang)
    assert run_cli(tmp_path, "setup", "--engine", "claude") == 0
    assert guardado().strip() == lang


# ------------------------------------------------------------------ 6 · una sola comparación
def test_export_compara_el_catalogo_y_lee_el_idioma_como_todos(zz_con_agentes, monkeypatch, capsys):
    monkeypatch.setattr(Registry, "missing", lambda self: ["encore-de-prueba"])
    with pytest.raises(CatalogueError, match="encore-de-prueba"):
        export.catalogo_revisado("zz")
    monkeypatch.setattr(idioma, "publicado", lambda valor: "zz" if valor == "lo que sea" else None)
    assert export.idioma_pedido("lo que sea") == "zz"
    for lang, dice in (("es", "--lang idioma"), ("en", "--lang language"), ("pt", "--lang idioma")):
        idioma.RAIZ = idioma._PAQUETE
        idioma.recargar()
        idioma.usar(lang)
        for comando in ("export", "setup", "init"):
            with pytest.raises(SystemExit):
                cli.build_parser().parse_args([comando, "--help"])
            assert dice in " ".join(capsys.readouterr().out.split()), (lang, comando)


# ------------------------------------------------------------------ 7 · de punta a punta
def _textos(lang: str) -> dict:
    return {f"{a.stem}.{k}": v for a in sorted((PAQUETE / "locales" / lang / "mensajes").glob("*.json"))
            for k, v in json.loads(a.read_text(encoding="utf-8")).items()}


def _trozos(lang: str) -> set:
    """Los pedazos fijos y largos de cada mensaje de un idioma, sin sus datos y con los espacios parejos."""
    return {" ".join(p.split()) for v in _textos(lang).values() for p in re.split(r"\{[^{}]*\}|\n", v)
            if len(" ".join(p.split())) >= 18 and " " in p.strip()}


@pytest.fixture(scope="module")
def ajenos():
    """Para cada idioma, lo que solo puede salir de otro: si aparece en la pantalla, algo quedó sin traducir."""
    trozos, todo = {x: _trozos(x) for x in TRES}, {x: "\n".join(" ".join(v.split()) for v in _textos(x).values()) for x in TRES}
    return {x: {t for y in TRES if y != x for t in trozos[y] if t not in todo[x]} for x in TRES}


@pytest.fixture(scope="module")
def programa(tmp_path_factory):
    """El programa de verdad, copiado a una carpeta temporal y con los tres idiomas publicados. Devuelve su lanzador."""
    base = tmp_path_factory.mktemp("programa")
    shutil.copytree(PAQUETE, base / "encorelab", ignore=SIN_BASURA)
    modulo = base / "encorelab" / "idioma.py"
    codigo = modulo.read_text(encoding="utf-8")
    assert 'PUBLICADOS = ("es",)' in codigo
    modulo.write_text(codigo.replace('PUBLICADOS = ("es",)', 'PUBLICADOS = ("es", "en", "pt")'), encoding="utf-8")
    propias = base / "encorelab" / "locales" / "pt" / "skills"
    shutil.copytree(base / "encorelab" / "locales" / "es" / "skills", propias, dirs_exist_ok=True)
    for skill in propias.rglob("SKILL.md"):
        with open(skill, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(f"\n{MARCA_PT}\n")
    (base / "correr.py").write_text("import sys\nfrom encorelab.cli import main\nsys.exit(main())\n", encoding="utf-8")
    return base / "correr.py"


@posix
def test_de_punta_a_punta_con_los_tres_idiomas(programa, ajenos, stubs, tmp_path):
    # --- el instalador: una persona elige English en un computador que está en español
    mios = tmp_path / "programas"
    shutil.copytree(stubs, mios)
    falso = mios / "encorelab-nuevo"
    falso.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{programa}" "$@"\n', encoding="utf-8")
    falso.chmod(0o755)
    world = World(tmp_path / "mundo", mios, "/bin/sh", "archivo")
    world.have("pipx")
    utf8 = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    rc, pantalla = tty(world, "1", env={**ASK, **utf8, "LANG": "es_CL.UTF-8"})
    home = world.home

    def habla(salida, lang):
        """Esa salida está entera en ese idioma: ni una clave suelta ni una frase de los otros dos."""
        junta = " ".join(salida.split())
        assert "Traceback" not in junta and not re.search(r"\[[a-z_0-9]+\.[a-z_0-9.]+\]", junta), salida
        otros = [t for t in ajenos[lang] if t in junta]
        assert not otros, (lang, otros, salida)

    def dice(lang, clave):
        return re.split(r"\{", _textos(lang)[clave])[0].strip()

    assert rc == 0 and pantalla.startswith(QUESTION), pantalla
    habla(pantalla.split("\n  > [2] 1\n", 1)[1], "en")
    assert "commands available in all your projects" in pantalla              # lo dijo `setup`, el de verdad
    assert (home / ".encorelab" / "lang").read_text(encoding="utf-8").strip() == "en"
    puerta_usuario = home / ".claude" / "skills" / "encorelab" / "SKILL.md"
    original = (Registry(cli.AGENTS_ROOT).agents["encorelab"].dir / "SKILL.md").read_bytes()
    assert puerta_usuario.read_bytes() == original                            # el inglés todavía no tiene agentes propios

    # --- el programa instalado, cada comando en su proceso y sin que nadie le diga el idioma
    entorno = {"PATH": os.environ["PATH"], "HOME": str(home), "NO_COLOR": "1", "LANG": "es_CL.UTF-8", **utf8}
    root = tmp_path / "proyecto"
    root.mkdir()
    puerta = root / ".claude" / "skills" / "encorelab" / "SKILL.md"

    def correr_en(argv, lang, rc=0, cwd=root, entrada="", **mas):
        r = subprocess.run([str(x) for x in argv], cwd=str(cwd), env={**entorno, **mas}, input=entrada, capture_output=True,
                           text=True, encoding="utf-8", timeout=120)
        assert r.returncode == rc, (argv, r.stdout, r.stderr)
        habla(r.stdout + r.stderr, lang)
        return r.stdout + r.stderr

    def encorelab_(lang, *argv, **k):
        return correr_en([sys.executable, programa, *argv], lang, **k)

    def motivo(salida):
        return json.loads(salida)["hookSpecificOutput"]["permissionDecisionReason"]
    escribir = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "src/a.js"}})

    assert dice("en", "setup_wizard.run_wizard.listo") in encorelab_("en", "init", "--yes", "--primary", "claude", "--secondary", "none")
    guarda = estado(root)
    assert (guarda["lang"], guarda["chat_language"], guarda["doc_language"], anotado(root)["lang"]) == ("en",) * 4
    assert puerta.read_bytes() == original and "answers the person in English" in reglas(root)[1]
    assert '(phase "start")' in encorelab_("en", "resume")
    assert "EncoreLab routes" in encorelab_("en", "rutas")
    assert "Computer: " in encorelab_("en", "doctor")
    assert "EncoreLab blocks writing `src/a.js`" in motivo(encorelab_("en", "hook", "policy", entrada=escribir))

    # --- cambiar de idioma: todo, también los agentes y los comandos del computador
    assert "✓ Este projeto agora está em Português." in encorelab_("pt", "lang", "pt")
    guarda = estado(root)
    assert (guarda["lang"], guarda["chat_language"], guarda["doc_language"], anotado(root)["lang"]) == ("pt",) * 4
    assert (home / ".encorelab" / "lang").read_text(encoding="utf-8").strip() == "pt"
    assert "responde à pessoa em português" in reglas(root)[1]
    for archivo in (puerta, puerta_usuario):
        assert MARCA_PT in archivo.read_text(encoding="utf-8")
    assert "0 atualizados · 0 arquivos novos · 0 mantidos" in encorelab_("pt", "update")
    assert MARCA_PT in puerta.read_text(encoding="utf-8")
    assert "(fase “início”)" in encorelab_("pt", "resume")
    encorelab_("pt", "doctor")
    assert "bloqueia a escrita em `src/a.js`" in motivo(encorelab_("pt", "hook", "policy", entrada=escribir))

    # --- exportar: cada paquete habla en el suyo, aunque quien exporta use otro
    salida = tmp_path / "salida"
    for lang in TRES:
        encorelab_("pt", "export", "plugin", "--lang", lang, "--dest", salida / lang)
        encorelab_("pt", "export", "claude-ai", "--lang", lang, "--dest", salida / lang)
    for lang in TRES:
        raiz = salida / lang / "encorelab-plugin"
        suelta = tmp_path / f"claude-ai-{lang}"
        with zipfile.ZipFile(salida / lang / "claude-ai" / "encorelab.zip") as z:
            z.extractall(suelta)
        marcada = MARCA_PT in (raiz / "skills" / "encorelab" / "SKILL.md").read_text(encoding="utf-8")
        assert marcada is (lang == "pt")
        vacia = tmp_path / f"vacia-{lang}"
        vacia.mkdir()
        otra_casa = tmp_path / f"casa-{lang}"                                # un computador donde nadie eligió idioma
        otra_casa.mkdir()
        for lanzador in (raiz / "lib" / "run.py", next(suelta.rglob("run.py"))):
            assert dice(lang, "routes.render_index.rutas_de_encorelab_elige_por") in correr_en(
                [sys.executable, "-I", lanzador, "rutas"], lang, cwd=vacia, HOME=str(otra_casa))
        # un proyecto nuevo con el plugin: nace, se pone al día y se retoma en el idioma del paquete
        plugin_ = [sys.executable, "-I", raiz / "lib" / "run.py"]
        for argv in (("init", "--yes", "--primary", "claude", "--secondary", "none"), ("update",), ("resume",), ("lang", lang)):
            correr_en([*plugin_, *argv], lang, cwd=vacia, HOME=str(otra_casa))
        assert estado(vacia)["lang"] == lang == anotado(vacia)["lang"]
        instalada = (vacia / ".claude" / "skills" / "encorelab" / "SKILL.md").read_text(encoding="utf-8")
        assert (MARCA_PT in instalada) is (lang == "pt")
        # su bloqueo también, y en un proyecto preparado manda el idioma del proyecto
        hook = ["/bin/sh", raiz / "scripts" / "policy-hook.sh"]
        sin_preparar = tmp_path / f"sin-preparar-{lang}"
        (sin_preparar / ENCORE_DIR).mkdir(parents=True)
        bloquea = {"es": "EncoreLab bloquea escribir", "en": "EncoreLab blocks writing", "pt": "O EncoreLab bloqueia a escrita"}
        assert bloquea[lang] in motivo(correr_en(hook, lang, cwd=sin_preparar, entrada=escribir, HOME=str(otra_casa)))
        assert bloquea["pt"] in motivo(correr_en(hook, "pt", entrada=escribir))
        # y sobre el proyecto en portugués, un paquete de otro idioma se detiene
        antes = foto(root)
        if lang != "pt":
            dicho = correr_en([*plugin_, "update"], "pt", rc=1)
            assert f"`encorelab lang {lang} --project-only`" in dicho and "Não mudei nada." in dicho
            assert foto(root) == antes
