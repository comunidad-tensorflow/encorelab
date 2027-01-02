"""1.8, paso 1.5: los instaladores eligen el idioma (sección 5 de ``i18n/PLAN.md``).

install.sh se ejecuta de verdad en el mundo cerrado de ``test_instaladores15.py``: sin red, con programas de mentira
y una carpeta de usuario vacía. Cuando hace falta una persona, la terminal también es de verdad (un pty), y lo que
teclea se escribe ahí: es lo único que distingue «hay alguien» de «lo corre un programa». install.ps1 no se puede
ejecutar fuera de Windows: aquí se lee, y sus mismas expresiones se aplican a los mismos casos. La integración
continua corre los dos con ``.github/scripts/probar_idioma.py``, que también se prueba aquí.

El idioma está apagado en los dos instaladores hasta que la 1.8.0 esté en PyPI: no preguntan y hablan siempre español,
aunque se les pida otro idioma. Las pruebas lo encienden con ``ENCORELAB_ASK_LANG=1``, sin tocar el archivo.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import pytest

from tests.test_instaladores15 import (CLOSINGS, INSTALL_PS1, INSTALL_SH, LANGS, NEW_TERMINALS, REPO, World, _combos,
                                       _fails, _ok, _read, _write, ps_texts, sh_texts)
from tests.test_instaladores15 import every_world, stubs, world  # noqa: F401  (son fixtures)

posix = pytest.mark.skipif(sys.platform == "win32", reason="install.sh es el instalador de macOS y Linux")

INSTALL_1_7 = REPO / "tests" / "datos" / "install_1_7.sh"       # el instalador de la 1.7.0, tal cual: lo que pasa «hoy»
SMOKE = REPO / ".github" / "scripts" / "probar_idioma.py"
VERIFY = REPO / ".github" / "workflows" / "verify.yml"
ASK = {"ENCORELAB_ASK_LANG": "1"}
DRY = {"ENCORELAB_ASK_LANG": "1", "ENCORELAB_DRY_RUN": "1"}
QUESTION = "Language / Idioma / Idioma:"
NAMES = "  [1] English   [2] Espanol   [3] Portugues"            # sin tildes: el mundo de mentira no dice que es UTF-8
SWITCH = "# La pregunta de idioma esta apagada. Se enciende (0 -> 1) cuando la 1.8.0 este en PyPI: paso 2.9 de i18n/PLAN.md."
SYSTEM = {"Darwin": "macOS"}.get(os.uname().sysname, os.uname().sysname) if hasattr(os, "uname") else "Windows"


def _smoke():
    spec = importlib.util.spec_from_file_location("probar_idioma", SMOKE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


smoke = _smoke()


def tty(world, *typed, env=None, args=(), script=INSTALL_SH, on_path=True, session=True, no_input=False):
    """Corre el instalador con una persona en una terminal de verdad, que teclea `typed`. Devuelve (código, pantalla).

    Si el instalador se queda esperando algo que nadie teclea, al minuto la prueba falla: nunca se cuelga.
    Con `no_input`, la entrada del instalador no es la terminal ni siquiera al arrancar: nace cerrada.
    """
    full = world.environ(env, on_path)
    argv, piped = world.command(args, script)
    piped = piped.encode("ascii") if piped is not None else b"" if no_input else None
    rc, out = smoke.terminal(argv, env=full, respuestas=typed, entrada=piped,
                             espera=60, executable=str(world.sys / "sh"), de_sesion=session)
    return rc, smoke.limpio(out)


def asked(marked=2, names=NAMES):
    """La pregunta, tal como se ve en la pantalla hasta donde espera la respuesta."""
    return f"{QUESTION}\n{names}\n  > [{marked}] "


def save(home, text):
    """Deja un idioma guardado en el computador, como lo hace `encorelab setup`. Devuelve el archivo."""
    path = Path(home) / ".encorelab" / "lang"
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, text)
    return path


def said(lang, key, *data):
    """Lo que install.sh dice con esa clave en ese idioma."""
    return sh_texts()[lang][key].format(*data)


# ---------------------------------------------------------------- 1. la primera pregunta
@posix
@pytest.mark.parametrize("answer, lang", [("1", "en"), ("2", "es"), ("3", "pt")])
def test_the_question_comes_first_and_1_2_3_choose(every_world, answer, lang):
    world = every_world
    world.have("pipx")
    rc, screen = tty(world, answer, env=ASK)
    assert rc == 0, screen
    # Lo primero que sale, antes de cualquier otro mensaje, y una sola vez. Después todo sigue en ese idioma.
    assert screen.startswith(asked() + answer + "\n\n" + said(lang, "header", SYSTEM) + "\n\n"), screen
    assert screen.count(QUESTION) == 1
    for key in ("setup_step", "ready", "next", "check_anytime"):
        assert said(lang, key) in screen, key
    assert CLOSINGS[lang] in screen and said(lang, "installing", "encorelab", "pipx") in screen
    # El idioma viaja a `encorelab setup` en la variable, nunca como opción, y el instalador no lo guarda.
    assert world.setup_lang() == lang
    assert ["encorelab-1.5.0", "setup"] in world.argv() and not any("--lang" in " ".join(call) for call in world.argv())
    assert not (world.home / ".encorelab").exists()


@posix
@pytest.mark.parametrize("system, marked, lang", [
    ({"LANG": "pt_BR.UTF-8"}, 3, "pt"),
    ({"LANG": "en_US.UTF-8"}, 1, "en"),
    ({"LANG": "es_CL.UTF-8"}, 2, "es"),
    ({"LANG": "de_DE.UTF-8"}, 2, "es"),                  # un idioma que EncoreLab no tiene: Español
    ({"LANG": "C"}, 2, "es"),
    ({}, 2, "es"),                                       # el sistema no dice nada: Español
    ({"LANG": "en_US.UTF-8", "LC_MESSAGES": "pt_BR.UTF-8"}, 3, "pt"),
    ({"LANG": "en_US.UTF-8", "LC_MESSAGES": "es_CL.UTF-8", "LC_ALL": "pt_BR.UTF-8"}, 3, "pt"),
])
def test_enter_takes_the_marked_option_and_the_system_language_only_suggests(world, system, marked, lang):
    world.have("pipx")
    rc, screen = tty(world, "", env={**ASK, **system})
    assert rc == 0, screen
    assert screen.count(QUESTION) == 1 and f"\n  > [{marked}] \n" in screen
    assert said(lang, "ready") in screen and world.setup_lang() == lang
    # El idioma del sistema nunca decide en silencio: sin la pregunta (apagada, o sin persona) todo sigue en español.
    for env in (system, {**ASK, **system}):
        (world.user_bin / "encorelab").unlink()
        r = _ok(world.run(env=env))
        assert said("es", "ready") in r.stdout and QUESTION not in r.stdout
        assert world.setup_lang() == "sin variable"


@posix
def test_a_computer_that_comes_from_1_7_gets_spanish_marked_so_enter_changes_nothing(world):
    """Sección 4 del plan: ya tenía EncoreLab y ningún idioma guardado. Aunque el sistema esté en inglés, Enter es español."""
    world.have("pipx")
    english = {**ASK, "LANG": "en_US.UTF-8"}
    registry = world.home / ".encorelab" / "global.json"
    registry.parent.mkdir()
    _write(registry, '{"version": "1.7.0"}\n')
    rc, screen = tty(world, "", env=english)
    assert rc == 0 and "\n  > [2] \n" in screen and said("es", "ready") in screen, screen
    assert world.setup_lang() == "es"
    # Elegir otro sigue siendo posible, y en la carpeta de ENCORELAB_HOME, que es nueva, sugiere el sistema.
    (world.user_bin / "encorelab").unlink()
    rc, screen = tty(world, "1", env=english)
    assert rc == 0 and said("en", "ready") in screen and world.setup_lang() == "en", screen
    rc, screen = tty(world, "", env={**english, **DRY, "ENCORELAB_HOME": str(world.root / "casa nueva")})
    assert rc == 0 and "\n  > [1] \n" in screen and said("en", "dry_done") in screen, screen


@posix
def test_without_a_home_folder_it_says_what_the_1_7_installer_said(world):
    """Sin la variable HOME (un contenedor, un servicio), buscar el idioma guardado no agrega un error de la shell.

    Es una simulación a propósito: sin HOME, los programas de mentira escribirían en la raíz del disco.
    """
    world.have("pipx")

    def run(script):
        env = {k: v for k, v in world.environ({"ENCORELAB_DRY_RUN": "1"}).items() if k != "HOME"}
        argv, piped = world.command(script=script)
        r = subprocess.run(argv, executable=str(world.sys / "sh"), env=env, input=piped or "", capture_output=True, text=True,
                           encoding="utf-8", timeout=60)
        return r.returncode, r.stdout, r.stderr
    assert run(INSTALL_SH) == run(INSTALL_1_7) and run(INSTALL_SH)[0] == 0 and run(INSTALL_SH)[2] == ""


@posix
def test_the_names_carry_their_accents_only_when_the_terminal_says_utf8(world):
    accents = "  [1] English   [2] Español   [3] Português"
    for system in ({"LANG": "es_CL.UTF-8"}, {"LANG": "C", "LC_CTYPE": "en_US.utf8"}, {"LC_ALL": "C.UTF-8"}):
        rc, screen = tty(world, "2", env={**DRY, **system})
        assert rc == 0 and f"{QUESTION}\n{accents}\n" in screen, screen
    for system in ({}, {"LANG": "es_CL.ISO8859-1"}, {"LANG": "es_CL.UTF-8", "LC_ALL": "C"}):
        rc, screen = tty(world, "2", env={**DRY, **system})
        assert rc == 0 and f"{QUESTION}\n{NAMES}\n" in screen, screen
    # En el archivo las tildes van por su código: sigue siendo ASCII.
    assert "Espa\\303\\261ol" in _read(INSTALL_SH) and "Portugu\\303\\252s" in _read(INSTALL_SH)
    ps = _read(INSTALL_PS1)
    assert '"[1] English   [2] Espa" + [char]0xF1 + "ol   [3] Portugu" + [char]0xEA + "s"' in ps


@posix
@pytest.mark.parametrize("typed, lang", [("en", "en"), ("es", "es"), ("pt", "pt"), ("PT", "pt"), ("pt-BR", "pt"),
                                         ("English", "en"), ("português", "pt"), ("espanol", "es"), ("  3  ", "pt")])
def test_the_language_can_also_be_typed(world, typed, lang):
    rc, screen = tty(world, typed, env=DRY)
    assert rc == 0 and screen.count(QUESTION) == 1, screen
    assert said(lang, "dry_done") in screen


@posix
def test_an_answer_that_is_not_a_language_asks_again_and_then_takes_the_marked_one(world):
    rc, screen = tty(world, "x", "4", "pt", env=DRY)
    assert rc == 0 and screen.count(QUESTION) == 3 and said("pt", "dry_done") in screen, screen
    rc, screen = tty(world, "0", "", env=DRY)                     # a la segunda, Enter: la marcada
    assert rc == 0 and screen.count(QUESTION) == 2 and said("es", "dry_done") in screen, screen
    rc, screen = tty(world, "x", "y", "z", env={**DRY, "LANG": "en_US.UTF-8"})
    assert rc == 0 and screen.count(QUESTION) == 3, screen        # tres que no se entienden: no pregunta una cuarta
    assert said("en", "dry_done") in screen


@posix
def test_without_a_person_at_a_real_terminal_it_never_asks_nor_waits(every_world):
    world = every_world
    world.have("pipx")
    # Entrada y salida por tubería, como en CI o cuando lo lanza otro programa. `run` falla si pasa de 120 segundos.
    r = _ok(world.run(env=ASK))
    assert QUESTION not in r.stdout + r.stderr and said("es", "ready") in r.stdout and r.stderr == ""
    assert world.setup_lang() == "sin variable"
    # Hay terminal, pero quien instala es un programa: CI o un asistente que se reconoce.
    for who in ({"CI": "true"}, {"CI": "1"}, {"CLAUDECODE": "1"}, {"GEMINI_CLI": "1"}):
        (world.user_bin / "encorelab").unlink()
        rc, screen = tty(world, env={**ASK, **who})
        assert rc == 0 and QUESTION not in screen and said("es", "ready") in screen, (who, screen)
        assert world.setup_lang() == "sin variable"
    # La salida es una terminal, pero no hay de dónde leer la respuesta. La entrada nace cerrada: si naciera en la
    # terminal, una shell como bash (el `sh` de macOS) la tomaría como terminal de la sesión y /dev/tty se podría leer.
    (world.user_bin / "encorelab").unlink()
    rc, screen = tty(world, env=ASK, session=False, no_input=True)
    assert rc == 0 and QUESTION not in screen and said("es", "ready") in screen, screen
    # Esas variables apagadas (vacía, 0, false) no cuentan: con una persona delante, pregunta.
    rc, screen = tty(world, "3", env={**DRY, "CI": "false", "CLAUDECODE": "0", "GEMINI_CLI": ""})
    assert rc == 0 and screen.startswith(asked() + "3\n"), screen


@posix
def test_an_output_that_is_not_a_terminal_does_not_ask_even_with_a_person(world):
    """`curl ... | sh | tee registro`: la persona está, pero la pregunta no se vería completa. Sigue en español."""
    import fcntl
    import pty
    import termios
    world.have("pipx")
    master, slave = pty.openpty()
    try:
        argv, piped = world.command()
        proc = subprocess.Popen(argv, executable=str(world.sys / "sh"), env=world.environ(ASK),
                                stdin=slave if piped is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True, preexec_fn=lambda: fcntl.ioctl(slave, termios.TIOCSCTTY, 0))
        out, err = proc.communicate(None if piped is None else piped.encode("ascii"), timeout=30)
    finally:
        os.close(master)
        os.close(slave)
    assert proc.returncode == 0 and QUESTION not in (out + err).decode("utf-8")
    assert said("es", "ready") in out.decode("utf-8") and world.setup_lang() == "sin variable"


def test_install_ps1_asks_and_decides_like_install_sh():
    """install.ps1 no se puede ejecutar fuera de Windows: aquí se lee. En CI lo corre el trabajo `idioma`."""
    ps = INSTALL_PS1.read_text(encoding="ascii")
    main = ps[ps.index("    $languageOn = "):]
    # La decisión va antes de cualquier mensaje: la pregunta es lo primero que sale.
    first_output = min(main.index(word) for word in ("Say ", "Step ", "Note ", "Warn ", "Write-Host "))
    assert main.index("$answered = Read-Language") < first_output
    assert first_output == main.index('Say (Msg "not_windows")')
    # El orden: lo pedido con la variable, lo guardado, la pregunta (encendida y con una persona), español.
    order = ["if ($env:ENCORELAB_LANG) {", "$wanted = Get-LangCode $env:ENCORELAB_LANG", "if ($languageOn) {", "$lang = $wanted",
             "elseif ($languageOn) {", "$saved = Get-SavedLanguage", "if ($saved) {",
             "elseif (Test-Person) {", "$answered = Read-Language", "if ($answered) {", "$lang = $answered"]
    places = [main.index(line) for line in order]
    assert places == sorted(places) and ps.count("Read-Language") == 2 and ps.index('$lang = "es"') < ps.index("$languageOn = ")
    # Ya tiene idioma: lo dice en una línea, justo bajo el título, como install.sh.
    assert '    Say (Msg "header" "Windows")\n    if ($savedLanguage) { Note (Msg "saved_language") }\n    Say ""\n' in ps
    assert '  say "$(msg header "$SYSTEM")"\n  [ "$SAVED_LANGUAGE" = "si" ] && note "$(msg saved_language)"\n  say ""\n' in _read(INSTALL_SH)
    # Una persona en una terminal de verdad: ni CI, ni un asistente que se reconoce, ni entrada o salida desviadas.
    assert [line.strip() for line in _ps_function("Test-Person").splitlines()] == [
        "if (Test-Flag $env:CI) { return $false }",
        'if ("$env:CLAUDECODE".Trim() -eq "1" -or "$env:GEMINI_CLI".Trim() -eq "1") { return $false }',
        "if (@([Environment]::GetCommandLineArgs()) -match '^[-/]noni[a-z]*$') { return $false }",
        "try { return (-not ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected)) } catch { return $false }"]
    sh = _read(INSTALL_SH)
    for rule in ('flag "${CI:-}" && return 1', '[ "${CLAUDECODE:-}" = "1" ] && return 1', '[ "${GEMINI_CLI:-}" = "1" ] && return 1',
                 "[ -t 1 ] || return 1", "[ -t 0 ] && return 0", "( : < /dev/tty ) 2>/dev/null"):
        assert f"\n  {rule}\n" in sh, rule
    # La pregunta: el mismo texto, la opción marcada sale del idioma del sistema y si no se reconoce es Español;
    # Enter la acepta; valen 1, 2, 3 y el idioma escrito; a la tercera respuesta que no se entiende, vale la marcada.
    ask = _ps_function("Read-Language")
    for line in ("try { $marked = Get-LangCode (Get-UICulture).Name } catch { }", 'if (-not $marked -or [System.IO.File]::Exists((Get-UserFile "global.json"))) { $marked = "es" }',
                 '$numbers = @{ en = "1"; es = "2"; pt = "3" }', '$options = @{ "1" = "en"; "2" = "es"; "3" = "pt" }',
                 "for ($attempt = 0; $attempt -lt 3; $attempt++) {", f'Write-Host "{QUESTION}"', 'Write-Host "  $names"',
                 'Write-Host "  > [$($numbers[$marked])] " -NoNewline', 'try { $answer = "$(Read-Host)".Trim() } catch { Write-Host ""; return "" }',
                 "if (-not $answer) { return $marked }", "if ($options.ContainsKey($answer)) { return $options[$answer] }",
                 "$code = Get-LangCode $answer", "if ($code) { return $code }"):
        assert line in ask, line
    assert ask.rstrip().endswith("return $marked   # tres respuestas que no se entienden: vale la marcada")
    assert f"""printf '%s\\n  %s\\n  > [%s] ' "{QUESTION}" "$names" "$marked"\n""" in sh
    assert '[ "$tries" -lt 3 ]' in sh and '[ -n "$chosen" ] || chosen="$marked_code"' in sh


# ---------------------------------------------------------------- 2. la pregunta queda apagada
def test_the_switch_is_one_line_at_the_top_the_same_in_both_and_off():
    sh, ps = INSTALL_SH.read_text(encoding="ascii"), INSTALL_PS1.read_text(encoding="ascii")
    assert "1.8.0" in SWITCH and "PyPI" in SWITCH and "2.9" in SWITCH
    assert f"\n{SWITCH}\nASK_LANGUAGE=0\n" in sh
    assert f"\nfunction Install-EncoreLab {{\n    {SWITCH}\n    $ASK_LANGUAGE = 0\n" in ps     # lo primero de la función
    assert sh.index("ASK_LANGUAGE=0") < sh.index("() {")                                       # antes de cualquier función
    assert len(re.findall(r"^\s*ASK_LANGUAGE=", sh, re.M)) == 1 and len(re.findall(r"\$ASK_LANGUAGE\s*=", ps)) == 1
    assert '\nlanguage_on() {\n  [ "$ASK_LANGUAGE" = "1" ] || flag "${ENCORELAB_ASK_LANG:-}" || return 1\n' in sh
    assert "\n    $languageOn = (($ASK_LANGUAGE -eq 1) -or (Test-Flag $env:ENCORELAB_ASK_LANG))\n" in ps
    # Con una versión anterior a la 1.8 es el mismo interruptor: no hay otra regla que diga si se pregunta.
    assert len(re.findall(r"\$languageOn = ", ps)) == 2 and "{ $languageOn = $false }\n" in ps
    for text in (sh, ps):
        assert "\n# Con una version anterior a la 1.8 (ENCORELAB_VERSION), que solo trae espanol, hace lo mismo aunque este encendido.\n" in text
    # La cabecera no ofrece un idioma que todavía no se habla: dice que está apagado, y dónde.
    for text in (sh, ps):
        assert "\n# Mientras el idioma este apagado (ASK_LANGUAGE en 0, aqui abajo), este instalador habla siempre espanol:" in text
        assert re.search(r"^#\s+\S*ENCORELAB_LANG ?= ?\S+\s+el idioma, si esta encendido \(ver abajo\)", text, re.M)
    # La variable que la enciende sin editar el archivo está documentada como de prueba, igual que ENCORELAB_SOURCE.
    for name in ("ENCORELAB_ASK_LANG", "ENCORELAB_SOURCE"):
        assert re.search(r"^#\s+%s=\S+\s.*\(para pruebas\)$" % name, sh, re.M), name
        assert re.search(r'^#\s+\$env:%s = "\S+"\s.*\(para pruebas\)$' % name, ps, re.M), name


def _scenarios():
    """Situaciones que, entre todas, hacen decir a install.sh cada uno de sus textos.

    Cada una prepara su mundo y devuelve cómo correrlo (lo que recibe ``World.run``). Las que llevan «idioma» en el
    nombre no existían en la 1.7.0.
    """
    def nada(w):
        return {}

    def simulacion(w):
        return {"env": {"ENCORELAB_DRY_RUN": "1"}}

    def pipx(w):
        w.have("pipx")
        return {}

    def pipx_fuera_del_path(w):
        w.have("pipx")
        return {"on_path": False}

    def pipx_con_fish(w):
        w.have("pipx")
        return {"on_path": False, "env": {"SHELL": "/usr/bin/fish"}}

    def pipx_no_ajusta_el_path(w):
        w.have("pipx")
        w.set("pipx_ensurepath_rc", 1)
        return {"on_path": False}

    def pipx_ya_instalado(w):
        w.have("pipx")
        w.installed("viejo")
        w.set("pipx_list", "encorelab 1.4.0\n")
        return {}

    def pipx_reinstala(w):
        w.set("pipx_upgrade_rc", 1)
        return pipx_ya_instalado(w)

    def pipx_no_actualiza(w):
        w.set("pipx_reinstall_rc", 1)
        return pipx_reinstala(w)

    def pipx_no_instala(w):
        w.have("pipx")
        w.set("pipx_install_rc", 1)
        return {}

    def pipx_simulado(w):
        w.have("pipx", "curl")
        w.set("pipx_list", "encorelab 1.4.0\n")
        return {"env": {"ENCORELAB_DRY_RUN": "1"}}

    def version_fijada(w):                              # una que habla los tres idiomas; las de antes van más abajo
        w.have("pipx")
        return {"env": {"ENCORELAB_VERSION": "1.8.0"}}

    def version_fijada_que_falla(w):
        w.set("pipx_install_rc", 1)
        return version_fijada(w)

    def sin_setup(w):
        w.have("pipx")
        return {"env": {"ENCORELAB_NO_SETUP": "1"}}

    def setup_no_deja_todo(w):
        w.have("pipx")
        w.set("setup_rc", 3)
        return {"on_path": False}

    def otro_encorelab_antes(w):
        w.have("pipx", "encorelab-viejo")
        return {}

    def otro_encorelab_que_no_responde(w):
        w.have("pipx", "encorelab-roto")
        return {}

    def el_comando_no_aparece(w):
        w.have("pipx")
        w.set("pipx_no_instala")
        return {}

    def el_comando_no_responde(w):
        w.have("pipx")
        w.package("roto")
        return {}

    def version_vieja_fijada(w):
        w.have("pipx")
        w.package("viejo")
        return {"env": {"ENCORELAB_VERSION": "1.8.0"}}

    def version_vieja_del_indice(w):
        w.have("pipx")
        w.package("viejo")
        w.set("pipx_list", "encorelab 1.4.0\n")
        return {}

    def un_viejo_tapa_al_nuevo(w):
        w.have("pipx")
        w.installed("viejo")
        w.set("pipx_no_instala")
        w.set("pipx_list", "encorelab 1.5.0\n")
        return {}

    def uv(w):
        w.have("uv")
        return {}

    def uv_ya_instalado(w):
        w.have("uv")
        w.set("uv_list", "encorelab v1.4.0\n- encorelab\n")
        return {}

    def uv_falla(w):
        w.have("uv")
        w.set("uv_install_rc", 2)
        return {}

    def uv_fijado_que_falla(w):
        w.have("uv")
        w.set("uv_install_rc", 2)
        return {"env": {"ENCORELAB_VERSION": "1.8.0"}}

    def uv_no_toca_la_shell(w):
        w.have("uv")
        w.set("uv_update_shell_rc", 2)
        return {"on_path": False}

    def uv_que_ya_estaba_en_la_carpeta(w):
        w.user_bin.mkdir(parents=True)
        os.symlink(w.stubs / "uv", w.user_bin / "uv")
        return {"on_path": False}

    def se_trae_uv(w):
        w.have("curl")
        return {}

    def se_trae_uv_habiendo_pipx(w):
        w.have("wget", "pipx")
        return {"env": {"ENCORELAB_INSTALLER": "uv"}}

    def la_descarga_falla(w):
        w.have("curl")
        w.set("descarga_rc", 18)
        return {}

    def el_instalador_de_uv_falla(w):
        w.have("curl")
        w.set("descarga", "exit 1\n")
        return {}

    def el_instalador_de_uv_no_deja_nada(w):
        w.have("curl")
        w.set("descarga", "echo 'instalado en otra parte'\n")
        return {}

    def herramienta_que_no_existe(w):
        w.have("pipx", "uv")
        return {"env": {"ENCORELAB_INSTALLER": "conda"}}

    def se_pide_pipx_y_no_esta(w):
        return {"env": {"ENCORELAB_INSTALLER": "pipx"}}

    def root_de_verdad(w):
        w.have("pipx", "id-root")
        return {}

    def root_con_sudo(w):
        w.have("pipx", "id-root")
        return {"env": {"SUDO_USER": "ana", "SUDO_UID": "501"}}

    def en_windows(w):
        w.have("pipx", "uname-windows")
        return {}

    def en_otro_sistema(w):
        w.have("pipx", "uname-otro")
        return {}

    def idioma_que_no_existe(w):
        w.have("pipx")
        return {"env": {"ENCORELAB_LANG": "klingon"}}

    def idioma_ya_guardado(w):
        w.have("pipx")
        return {"env": dict(ASK), "saved": True}

    return {fn.__name__: fn for fn in locals().values() if callable(fn)}


SCENARIOS = _scenarios()
TODAY = sorted(name for name in SCENARIOS if not name.startswith("idioma"))


def _play(root, stubs, combo, name, lang=None, script=INSTALL_SH, env=None, args=(), saved=None):
    """Corre una situación en un mundo nuevo. `lang` es el idioma pedido con ENCORELAB_LANG (None: nadie pide)."""
    if Path(root).exists():
        shutil.rmtree(root)
    w = World(root, stubs, *combo)
    how = SCENARIOS[name](w)
    extra = dict(how.pop("env", {}))
    if how.pop("saved", False):
        save(w.home, (lang or "es") + "\n")
    elif lang and "ENCORELAB_LANG" not in extra:
        extra["ENCORELAB_LANG"] = lang
    extra.update(env or {})
    if saved:
        save(w.home, saved)
    r = w.run(env=extra, script=script, args=args, **how)
    return r, w


@posix
@pytest.mark.parametrize("combo", _combos(("sh", "tuberia"), ("dash", "archivo")))
def test_switched_off_and_with_nobody_asking_it_does_exactly_what_the_1_7_installer_does(tmp_path, stubs, combo):
    """Letra por letra: la misma salida, los mismos errores, el mismo código y las mismas llamadas, en cada situación."""
    assert len(TODAY) >= 35
    for name in TODAY:
        before, w = _play(tmp_path / "mundo", stubs, combo, name, script=INSTALL_1_7)
        calls_before = w.calls()
        now, w = _play(tmp_path / "mundo", stubs, combo, name)
        assert (now.returncode, now.stdout, now.stderr) == (before.returncode, before.stdout, before.stderr), name
        assert w.calls() == calls_before, name
        assert w.setup_lang() in (None, "sin variable"), name            # a setup no le llega ningún idioma
        assert not (w.home / ".encorelab").exists(), name


@posix
def test_switched_off_a_person_at_the_terminal_sees_what_they_saw_with_the_1_7_installer(every_world):
    world = every_world
    world.have("pipx")
    rc_before, before = tty(world, script=INSTALL_1_7)
    (world.user_bin / "encorelab").unlink()
    rc, screen = tty(world)
    assert (rc, screen) == (rc_before, before) and rc == 0
    assert QUESTION not in screen and said("es", "ready") in screen and world.setup_lang() == "sin variable"
    # Tampoco con la variable de prueba apagada.
    for value in ("", "0", "false", "no"):
        (world.user_bin / "encorelab").unlink()
        assert tty(world, env={"ENCORELAB_ASK_LANG": value}) == (rc_before, before)


# Las maneras de pedir un idioma, y de tenerlo ya guardado. `LANG` y las demás del sistema solo sugieren.
WAYS = {"opcion": {"args": ("--lang", "pt")}, "opcion pegada": {"args": ("--lang=English",)},
        "variable": {"env": {"ENCORELAB_LANG": "en"}}, "variable con region": {"env": {"ENCORELAB_LANG": "pt-BR"}},
        "variable en espanol": {"env": {"ENCORELAB_LANG": "es-CL"}},
        "las dos": {"args": ("--lang", "en"), "env": {"ENCORELAB_LANG": "pt"}},
        "guardado": {"saved": "pt\n"}, "guardado y opcion": {"saved": "en\n", "args": ("--lang", "pt")},
        "sistema": {"env": {"LANG": "pt_BR.UTF-8", "LC_ALL": "pt_BR.UTF-8"}}}


@posix
@pytest.mark.parametrize("combo", _combos(("sh", "tuberia"), ("dash", "archivo")))
@pytest.mark.parametrize("way", sorted(WAYS))
def test_switched_off_it_always_speaks_spanish_whatever_language_is_asked_or_saved(tmp_path, stubs, combo, way):
    """Apagado no es solo no preguntar: instala la 1.7.0, que contesta en español, y el instalador hace lo mismo que el suyo.

    Un idioma pedido se acepta sin error ni aviso. Lo que recibe `setup` tampoco cambia: la variable, si venía, como venía.
    """
    how = WAYS[way]
    for name in ("pipx", "version_fijada", "se_trae_uv", "pipx_fuera_del_path", "simulacion", "setup_no_deja_todo"):
        before, w = _play(tmp_path / "mundo", stubs, combo, name, script=INSTALL_1_7, **how)
        calls_before, lang_before = w.calls(), w.setup_lang()
        now, w = _play(tmp_path / "mundo", stubs, combo, name, **how)
        assert (now.returncode, now.stdout, now.stderr) == (before.returncode, before.stdout, before.stderr), name
        assert (w.calls(), w.setup_lang()) == (calls_before, lang_before), name
        assert not any("--lang" in " ".join(call) for call in w.argv()), name
        lang_file = w.home / ".encorelab" / "lang"
        assert (_read(lang_file) if lang_file.exists() else None) == how.get("saved"), name
    # Encendido, con lo mismo pedido, sí habla el otro idioma: la prueba de arriba no pasa por casualidad.
    on, w = _play(tmp_path / "mundo", stubs, combo, "pipx", **{**how, "env": {**how.get("env", {}), **ASK}})
    assert (said("es", "ready") in on.stdout) is (way in ("variable en espanol", "sistema"))


@posix
def test_switched_off_a_person_who_asks_for_a_language_sees_the_1_7_installer(every_world):
    """Con una persona en la terminal: ni pregunta, ni cambia de idioma, también con la variable de prueba apagada."""
    world = every_world
    world.have("pipx")
    save(world.home, "en\n")
    how = {"args": ("--lang", "pt"), "env": {"ENCORELAB_LANG": "en", "ENCORELAB_VERSION": "1.7.0"}}
    expected = tty(world, script=INSTALL_1_7, **how)
    for value in (None, "", "0", "false", "no"):
        (world.user_bin / "encorelab").unlink()
        env = how["env"] if value is None else {**how["env"], "ENCORELAB_ASK_LANG": value}
        assert tty(world, args=how["args"], env=env) == expected
        assert world.setup_lang() == "en"                         # la variable que traía, tal cual
    assert expected[0] == 0 and said("es", "ready") in expected[1]


def test_switched_off_install_ps1_only_checks_that_it_is_a_language():
    """La misma regla en install.ps1, línea por línea: cada cambio de idioma está dentro de `if ($languageOn)`."""
    ps = INSTALL_PS1.read_text(encoding="ascii")
    block = ps[ps.index("    if ($env:ENCORELAB_LANG) {\n"):ps.index('    if ($env:OS -ne "Windows_NT") {\n')]
    assert block == '''    if ($env:ENCORELAB_LANG) {
        $wanted = Get-LangCode $env:ENCORELAB_LANG
        if (-not $wanted) {
            # Un idioma que no existe: se dice en los tres, porque no se sabe cual lee la persona.
            $badLanguage = @()
            foreach ($lang in @("en", "es", "pt")) { $badLanguage += (Msg "bad_language" "ENCORELAB_LANG" $env:ENCORELAB_LANG) }
            throw ($badLanguage -join [Environment]::NewLine)
        }
        if ($languageOn) {
            $lang = $wanted
            $langChosen = $true
        }
    }
    elseif ($languageOn) {
        $saved = Get-SavedLanguage
        if ($saved) {
            $lang = $saved
            $savedLanguage = $true
        }
        elseif (Test-Person) {
            $answered = Read-Language
            if ($answered) {
                $lang = $answered
                $langChosen = $true
            }
        }
    }

'''
    # Fuera de ahí el idioma no cambia: parte en español, y la variable solo se pone si la persona eligió.
    rest = ps.replace(block, "")
    assert re.findall(r"^\s*(\$lang = .*)$", rest, re.M) == ['$lang = "es"'] and rest.count("$langChosen = ") == 1
    assert re.findall(r"^.*\$env:ENCORELAB_LANG = (?!\").*$", rest, re.M) == [
        "        if ($langChosen) { $env:ENCORELAB_LANG = $lang }", "        $env:ENCORELAB_LANG = $langBefore"]


@posix
def test_turning_it_on_is_a_change_of_that_one_line(world):
    world.have("pipx")
    on = world.root / "install-encendido.sh"
    text = _read(INSTALL_SH)
    assert text.count("\nASK_LANGUAGE=0\n") == 1
    _write(on, text.replace("\nASK_LANGUAGE=0\n", "\nASK_LANGUAGE=1\n"))
    rc, screen = tty(world, "3", script=on)                       # sin la variable de prueba
    assert rc == 0 and screen.startswith(asked() + "3\n") and said("pt", "ready") in screen, screen
    assert world.setup_lang() == "pt"
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(script=on))                                 # encendida, sin persona: no pregunta
    assert QUESTION not in r.stdout and said("es", "ready") in r.stdout
    # Y con esa línea vuelven también los idiomas pedidos sin preguntas y el guardado.
    for how in ({"args": ("--lang", "pt")}, {"env": {"ENCORELAB_LANG": "pt"}}):
        (world.user_bin / "encorelab").unlink()
        r = _ok(world.run(script=on, **how))
        assert said("pt", "ready") in r.stdout and world.setup_lang() == "pt"
    save(world.home, "pt\n")
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(script=on))
    assert said("pt", "ready") in r.stdout and said("pt", "saved_language") in r.stdout


# ---------------------------------------------------------------- 3. sin preguntas: --lang y ENCORELAB_LANG
@posix
@pytest.mark.parametrize("args", [("--lang", "pt"), ("--lang=pt",), ("--lang", "pt-BR"), ("--lang", "Portugues")])
def test_the_lang_option_answers_without_questions(every_world, args):
    world = every_world
    world.have("pipx")
    r = _ok(world.run(env=ASK, args=args))                        # encendida, sin persona
    assert QUESTION not in r.stdout and r.stderr == ""
    for key in ("setup_step", "ready", "next"):
        assert said("pt", key) in r.stdout
    assert world.setup_lang() == "pt"
    assert ["encorelab-1.5.0", "setup"] in world.argv() and not any("--lang" in " ".join(call) for call in world.argv())
    (world.user_bin / "encorelab").unlink()
    rc, screen = tty(world, env=ASK, args=args)                   # y con una persona delante: tampoco pregunta
    assert rc == 0 and QUESTION not in screen and said("pt", "ready") in screen, screen
    assert world.setup_lang() == "pt" and not (world.home / ".encorelab").exists()


@posix
@pytest.mark.parametrize("value, lang", [("pt", "pt"), ("en", "en"), ("es", "es"), ("pt-BR", "pt"), ("es-CL", "es"),
                                         ("english", "en"), ("português", "pt"), ("EN", "en"), ("pt_BR.UTF-8", "pt")])
def test_the_lang_variable_answers_without_questions(world, value, lang):
    world.have("pipx")
    r = _ok(world.run(env={**ASK, "ENCORELAB_LANG": value}))      # encendida, sin persona
    assert QUESTION not in r.stdout and said(lang, "ready") in r.stdout and said(lang, "setup_step") in r.stdout
    assert world.setup_lang() == lang                             # a setup le llega el código, no «pt-BR»
    (world.user_bin / "encorelab").unlink()
    rc, screen = tty(world, env={**ASK, "ENCORELAB_LANG": value})
    assert rc == 0 and QUESTION not in screen and said(lang, "ready") in screen, screen


@posix
def test_the_option_wins_over_the_variable_and_an_empty_variable_is_no_variable(world):
    world.have("pipx")
    r = _ok(world.run(args=("--lang", "en"), env={**ASK, "ENCORELAB_LANG": "pt"}))
    assert said("en", "ready") in r.stdout and world.setup_lang() == "en"
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(env={**ASK, "ENCORELAB_LANG": ""}))
    assert said("es", "ready") in r.stdout and world.setup_lang() == ""        # vacía venía, vacía sigue
    # Lo que no es una opción de idioma se ignora, como siempre.
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(env=ASK, args=("--otra", "cosa")))
    assert said("es", "ready") in r.stdout and world.setup_lang() == "sin variable"


def _ps_function(name):
    ps = INSTALL_PS1.read_text(encoding="ascii")
    body = re.search(r"^    function %s(?:\([^)]*\))? \{\n(.*?)\n    \}$" % re.escape(name), ps, re.S | re.M)
    assert body, f"falta la función {name} en install.ps1"
    return body.group(1)


def ps_lang_code(value):
    """Lo que responde Get-LangCode de install.ps1: sus mismas expresiones, leídas del archivo y aplicadas aquí."""
    body = _ps_function("Get-LangCode")
    lines = [line.strip() for line in body.splitlines()]
    assert lines[:2] == ['$raw = "$value".Trim().ToLowerInvariant()', "$raw = @($raw -split '[-_.@\\s]')[0]"]
    raw = re.split(r"[-_.@\s]", value.strip().lower())[0]
    rules = [re.fullmatch(r"if \(\$raw -match '(\^\(.*\)\$)'\) \{ return \"(\w\w)\" \}", line) for line in lines[2:-1]]
    assert all(rules) and [rule.group(2) for rule in rules] == ["en", "es", "pt"] and lines[-1] == 'return ""'
    for rule in rules:
        if re.search(rule.group(1), raw):
            return rule.group(2)
    return ""


def test_both_installers_read_a_language_the_same_way():
    sh = INSTALL_SH.read_text(encoding="ascii")
    arms = re.findall(r"^    ([a-z*|]+)\) printf '(\w\w)' ;;$", sh, re.M)
    assert [code for _, code in arms] == ["en", "es", "pt"]
    assert """raw="$(printf '%s' "$1" | LC_ALL=C tr -s '[:space:]' ' ' | LC_ALL=C tr '[:upper:]' '[:lower:]')"\n""" in sh
    assert 'case "${raw%%[-_.@ ]*}" in' in sh
    body = _ps_function("Get-LangCode")
    for glob, code in arms:                                       # las mismas formas, escritas en la lengua de cada uno
        assert "if ($raw -match '^(%s)$') { return \"%s\" }" % (glob.replace("*", ".*"), code) in body
    assert ps_lang_code("pt-BR") == "pt" and ps_lang_code(" English ") == "en" and ps_lang_code("klingon") == ""


@posix
def test_the_installers_understand_the_same_forms_as_the_program(world, monkeypatch):
    """`pt-BR`, `es-CL`, `english`, `português`: lo que entiende `encorelab setup --lang` lo entienden los instaladores."""
    from encorelab import idioma
    monkeypatch.setattr(idioma, "existentes", lambda: ("es", "en", "pt"))
    forms = sorted(set(idioma.ALIAS) | {"pt-BR", "pt_BR", "pt-br", "es-CL", "es_CL.UTF-8", "es-419", "en-US", "en_GB.UTF-8@euro",
                                        "EN", "English", "PORTUGUÊS", "Español", " pt ", "Portuguese (Brazil)", "English (US)", "es CL", "pt BR"})
    assert len(forms) > 30
    for form in forms:
        expected = idioma.normalizar(form)
        assert expected in LANGS, form
        r = _ok(world.run(env={**DRY, "ENCORELAB_LANG": form}))
        assert said(expected, "dry_done") in r.stdout, form
        assert ps_lang_code(form) == expected, form
    for form in ("inglés", "inglês", "Español", "português", "Portugués"):          # la tilde como carácter aparte (macOS)
        apart = unicodedata.normalize("NFD", form)
        assert apart != form and idioma.normalizar(apart) == ps_lang_code(apart), form
        r = _ok(world.run(env={**DRY, "ENCORELAB_LANG": apart}))
        assert said(idioma.normalizar(form), "dry_done") in r.stdout, form
    for form in ("xx", "de", "german", "e", "p", "1", "ens", "ptx", "esperanto", "-", "français", "e n", "xx pt"):
        assert idioma.normalizar(form) is None, form
        _fails(world.run(env={**DRY, "ENCORELAB_LANG": form}), "en, es o pt")
        assert ps_lang_code(form) == "", form


@posix
@pytest.mark.parametrize("how, origin, value", [
    ({"args": ("--lang", "klingon")}, "--lang", "klingon"),
    ({"args": ("--lang=xx",)}, "--lang", "xx"),
    ({"args": ("--lang",)}, "--lang", ""),                        # la opción sin idioma
    ({"env": {"ENCORELAB_LANG": "klingon"}}, "ENCORELAB_LANG", "klingon"),
    ({"env": {"ENCORELAB_LANG": "zz"}}, "ENCORELAB_LANG", "zz"),  # un idioma de prueba del programa: aquí no vale
])
def test_a_language_that_does_not_exist_is_an_error_that_shows_the_three(every_world, how, origin, value):
    world = every_world
    world.have("pipx")
    for extra in ({}, ASK):                                       # con la pregunta apagada y encendida
        how = {**how, "env": {**how.get("env", {}), **extra}}
        r = _fails(world.run(**how))
        # Se dice en los tres idiomas, porque no se sabe cuál lee la persona, y cada línea muestra los tres que hay.
        assert r.stderr.splitlines() == [f"  x {said(lang, 'bad_language', origin, value)}" for lang in ("en", "es", "pt")]
        assert all(re.search(r"\ben, es (?:or|o|ou) pt\b", line) for line in r.stderr.splitlines())
        assert r.stdout == "" and world.calls() == []             # no instala nada ni llega a preguntar
    ps = INSTALL_PS1.read_text(encoding="ascii")
    assert 'foreach ($lang in @("en", "es", "pt")) { $badLanguage += (Msg "bad_language" "ENCORELAB_LANG" $env:ENCORELAB_LANG) }' in ps
    assert "throw ($badLanguage -join [Environment]::NewLine)" in ps


# ---------------------------------------------------------------- 4. el computador ya tiene idioma
@posix
@pytest.mark.parametrize("lang", ["en", "es", "pt"])
def test_a_computer_that_already_has_a_language_is_not_asked_again(every_world, lang):
    world = every_world
    world.have("pipx")
    saved = save(world.home, lang + "\n")
    rc, screen = tty(world, env=ASK)
    assert rc == 0 and QUESTION not in screen, screen
    # Lo dice en una línea, bajo el título, con el comando para cambiarlo. Y sigue en ese idioma.
    line = said(lang, "saved_language")
    assert "encorelab lang " in line and len(line) < 125
    assert screen.startswith("\n" + said(lang, "header", SYSTEM) + "\n    " + line + "\n\n"), screen
    assert said(lang, "ready") in screen
    # `setup` lee su propio archivo: el instalador no le pasa nada, ni toca el archivo.
    assert world.setup_lang() == "sin variable" and _read(saved) == lang + "\n"
    assert sorted(p.name for p in saved.parent.iterdir()) == ["lang"]
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(env=ASK))                                   # sin persona también lo dice
    assert line in r.stdout and QUESTION not in r.stdout
    # Lo pedido a mano manda sobre lo guardado, y entonces no hay nada que avisar.
    other = {"en": "pt", "es": "en", "pt": "es"}[lang]
    (world.user_bin / "encorelab").unlink()
    r = _ok(world.run(env={**ASK, "ENCORELAB_LANG": other}))
    assert said(other, "ready") in r.stdout and line not in r.stdout and world.setup_lang() == other
    assert _read(saved) == lang + "\n"


@posix
def test_the_saved_language_is_read_from_the_encorelab_home_when_it_is_set(world):
    world.have("pipx")
    save(world.home, "pt\n")
    elsewhere = world.root / "otra casa"
    save(elsewhere, "en\n")
    rc, screen = tty(world, env={**ASK, "ENCORELAB_HOME": str(elsewhere)})
    assert rc == 0 and QUESTION not in screen and said("en", "saved_language") in screen, screen
    empty = world.root / "casa vacia"
    empty.mkdir()
    rc, screen = tty(world, "2", env={**DRY, "ENCORELAB_HOME": str(empty)})       # ahí no hay idioma: pregunta
    assert rc == 0 and screen.startswith(asked() + "2\n"), screen
    ps = INSTALL_PS1.read_text(encoding="ascii")
    (elsewhere / "pt").mkdir()
    save(elsewhere / "pt", "pt\n")
    rc, screen = tty(world, env={**DRY, "HOME": str(elsewhere), "ENCORELAB_HOME": "~/pt"})    # el programa también entiende ~
    assert rc == 0 and QUESTION not in screen and said("pt", "saved_language") in screen, screen
    body = _ps_function("Get-UserFile")
    assert "$userHome = $env:ENCORELAB_HOME" in body and "if (-not $userHome) { $userHome = $env:USERPROFILE }" in body
    assert '[System.IO.Path]::Combine($here, $userHome, ".encorelab", $name)' in body and "$saved = Get-SavedLanguage" in ps
    assert '$langFile = Get-UserFile "lang"' in _ps_function("Get-SavedLanguage")


@posix
@pytest.mark.parametrize("content, lang", [("zz\n", None), ("", None), ("\n", None), ("klingon\n", None), ("xx pt\n", None),
                                           ("pt", "pt"), ("PT\n", "pt"), ("pt\r\n", "pt"), ("en\nsobra\n", "en"),
                                           # lo que el programa también lee: una línea vacía antes, la marca de un editor
                                           ("\n  en\n", "en"), ("\ufeffpt\r\n", "pt"), ("es pt\n", "es")])
def test_a_saved_file_that_is_not_a_language_counts_as_no_saved_language(world, content, lang):
    saved = save(world.home, content)
    if lang:
        rc, screen = tty(world, env=DRY)
        assert rc == 0 and QUESTION not in screen and said(lang, "saved_language") in screen, screen
    else:
        rc, screen = tty(world, "3", env=DRY)
        assert rc == 0 and screen.startswith(asked() + "3\n") and said("pt", "dry_done") in screen, screen
    assert saved.read_bytes() == content.encode("utf-8")          # se lee, nunca se escribe ni se corrige


@posix
def test_switched_off_the_saved_language_is_not_used_nor_said(world, tmp_path, stubs):
    world.have("pipx")
    saved = save(world.home, "en\n")
    r = _ok(world.run())
    assert said("es", "ready") in r.stdout
    assert all(said(lang, "saved_language") not in r.stdout for lang in LANGS)
    assert world.setup_lang() == "sin variable" and _read(saved) == "en\n"           # queda para cuando se encienda
    # Guardado en español, es lo de la 1.7.0 letra por letra.
    for name in ("pipx", "se_trae_uv", "pipx_fuera_del_path"):
        before, _ = _play(tmp_path / "otro", stubs, (world.shell, world.mode), name, script=INSTALL_1_7)
        shutil.rmtree(tmp_path / "otro")
        w = World(tmp_path / "otro", stubs, world.shell, world.mode)
        save(w.home, "es\n")
        now = w.run(**SCENARIOS[name](w))
        assert (now.returncode, now.stdout, now.stderr) == (before.returncode, before.stdout, before.stderr), name


@posix
@pytest.mark.parametrize("version, asks", [("1.7.0", False), ("1.5.1", False), ("1.7", False), ("1.7.0rc1", False),
                                           ("0.9.0", False), ("v1.7.0", False), ("1", False), ("0", False), ("v1.8.0", True), ("1.8.0", True), ("1.8.0rc1", True), ("1.10.0", True),
                                           ("1.70.0", True), ("2.0.0", True)])
def test_an_older_version_is_not_asked(world, version, asks):
    world.have("pipx")
    rc, screen = tty(world, *(["3"] if asks else []), env={**DRY, "ENCORELAB_VERSION": version})
    assert rc == 0 and (QUESTION in screen) is asks, screen
    assert said("pt" if asks else "es", "dry_run", f"pipx install --force encorelab=={version}") in screen
    # Con un idioma ya guardado tampoco se avisa ni se habla: en esa versión `encorelab lang` no existe.
    save(world.home, "pt\n")
    rc, screen = tty(world, env={**DRY, "ENCORELAB_VERSION": version})
    assert rc == 0 and QUESTION not in screen and (said("pt", "saved_language") in screen) is asks, screen
    assert said("pt" if asks else "es", "dry_done") in screen, screen
    # install.ps1 decide con la misma regla.
    ps = INSTALL_PS1.read_text(encoding="ascii")
    rule = re.search(r'if \(-not \$env:ENCORELAB_SOURCE -and "\$env:ENCORELAB_VERSION" -match \'([^\']+)\'\) \{ \$languageOn = \$false \}', ps)
    assert rule and bool(re.search(rule.group(1), version)) is (not asks)


@posix
def test_a_local_source_is_asked_whatever_the_version_says(world):
    world.have("pipx")
    wheel = world.root / "encorelab-1.8.0-py3-none-any.whl"
    wheel.write_bytes(b"")
    rc, screen = tty(world, "1", env={**DRY, "ENCORELAB_SOURCE": str(wheel), "ENCORELAB_VERSION": "1.7.0"})
    assert rc == 0 and screen.startswith(asked() + "1\n"), screen             # la ruta manda sobre la versión
    r = _ok(world.run(env={**DRY, "ENCORELAB_SOURCE": str(wheel), "ENCORELAB_VERSION": "1.7.0", "ENCORELAB_LANG": "pt"}))
    assert said("pt", "dry_done") in r.stdout


@posix
@pytest.mark.parametrize("combo", _combos(("sh", "tuberia"), ("dash", "archivo")))
@pytest.mark.parametrize("version", ["1.7.0", "v1.5.0"])
def test_switched_on_an_older_version_behaves_as_switched_off(tmp_path, stubs, combo, version):
    """Encendido y con una versión anterior a la 1.8, que solo trae español: lo mismo que el instalador de la 1.7.0, letra
    por letra. Antes hablaba el idioma pedido o guardado, y `setup` contestaba en español."""
    for way, how in sorted(WAYS.items()):
        for name in ("pipx", "se_trae_uv", "simulacion", "setup_no_deja_todo"):
            pinned = {**how, "env": {**how.get("env", {}), "ENCORELAB_VERSION": version}}
            before, w = _play(tmp_path / "mundo", stubs, combo, name, script=INSTALL_1_7, **pinned)
            calls_before, lang_before = w.calls(), w.setup_lang()
            now, w = _play(tmp_path / "mundo", stubs, combo, name, **{**pinned, "env": {**pinned["env"], **ASK}})
            assert (now.returncode, now.stdout, now.stderr) == (before.returncode, before.stdout, before.stderr), (way, name)
            assert (w.calls(), w.setup_lang()) == (calls_before, lang_before), (way, name)
    # Lo que no es un idioma se sigue diciendo, como apagado.
    r, _ = _play(tmp_path / "mundo", stubs, combo, "pipx", env={**ASK, "ENCORELAB_VERSION": version, "ENCORELAB_LANG": "klingon"})
    _fails(r, "en, es o pt")


@posix
def test_switched_on_a_person_who_pins_an_older_version_sees_the_1_7_installer(every_world):
    world = every_world
    world.have("pipx")
    save(world.home, "en\n")
    for how in ({"env": {"ENCORELAB_VERSION": "1.7.0"}}, {"args": ("--lang", "pt"), "env": {"ENCORELAB_VERSION": "1.7.0"}}):
        expected = tty(world, script=INSTALL_1_7, **how)
        (world.user_bin / "encorelab").unlink()
        assert tty(world, **{**how, "env": {**how["env"], **ASK}}) == expected and expected[0] == 0
        assert QUESTION not in expected[1] and world.setup_lang() == "sin variable"
        (world.user_bin / "encorelab").unlink()


# ---------------------------------------------------------------- 5. el idioma viaja en la variable
def test_the_language_travels_in_the_variable_and_only_setup_writes_the_file():
    sh, ps = INSTALL_SH.read_text(encoding="ascii"), INSTALL_PS1.read_text(encoding="ascii")
    # install.sh: la variable queda en el entorno del instalador, y `setup` se llama sin opciones.
    assert '  ENCORELAB_LANG="$chosen"\n  export ENCORELAB_LANG\n' in sh
    assert '    "$ENCORELAB_BIN" setup || SETUP_RC=$?\n' in sh and "setup --lang" not in sh
    # install.ps1: se pone justo antes de `setup` y después vuelve a como estaba (con `irm | iex` es la terminal de la persona).
    before, call, after = "if ($langChosen) { $env:ENCORELAB_LANG = $lang }", "& $exe setup\n", "$env:ENCORELAB_LANG = $langBefore"
    assert ps.index("$langBefore = $env:ENCORELAB_LANG") < ps.index(before) < ps.index(call) < ps.index(after)
    assert "setup --lang" not in ps and ps.count("$langChosen = $true") == 2          # pedido o respondido, no el guardado
    assert "$lang = $saved\n            $savedLanguage = $true" in ps
    # Ninguno escribe el idioma del computador: lo leen.
    assert sh.count("lang_file") == 3 and '< "$lang_file"; } 2>/dev/null' in sh
    assert not re.search(r">+\s*\"?\$\{?(lang_file|ENCORELAB_HOME|HOME)", sh)
    assert ps.count("$langFile") == 3 and not re.search(r"Set-Content|Add-Content|Out-File|WriteAll|New-Item|\bmkdir\b", ps)


# ---------------------------------------------------------------- 6. los mensajes, en los tres idiomas
@posix
@pytest.mark.parametrize("lang", LANGS)
def test_install_sh_says_every_text_in_the_chosen_language(tmp_path, stubs, lang):
    """Cada texto de la tabla sale de verdad, con sus datos, en el idioma pedido: ninguno quedó pegado al español."""
    combo = _combos(("sh", "tuberia"))[0].values[0]
    shown = []
    for name in sorted(SCENARIOS):
        r, w = _play(tmp_path / "mundo", stubs, combo, name, lang=lang, env=ASK)
        assert r.returncode in (0, 1), (name, r.stderr)
        for slip in ("parameter not set", "unbound variable", "bad substitution", "syntax error"):   # la shell, no el instalador
            assert slip not in r.stderr.lower(), (name, r.stderr)
        shown.append(r.stdout + r.stderr)
    shown = "\n".join(shown)
    texts = sh_texts()
    for key, text in texts[lang].items():
        pattern = re.sub(r"\\\{\d\\\}", ".+?", re.escape(text))
        assert re.search(pattern, shown), f"{lang}: ninguna situación mostró «{key}»"
    # Y nada del español se cuela cuando el idioma es otro (salvo las frases que las dos lenguas escriben igual).
    if lang != "es":
        for key, text in texts["es"].items():
            if text not in (texts[lang][key], texts["en"][key], texts["pt"][key]) and "{" not in text:
                assert text not in shown.replace(said("es", "bad_language", "ENCORELAB_LANG", "klingon"), ""), key
    for other in LANGS:
        assert (CLOSINGS[other] in shown) is (other == lang) and (NEW_TERMINALS[other] in shown) is (other == lang)


# ---------------------------------------------------------------- 7. el trabajo de CI
def _job(text, name):
    body = re.search(r"^  %s:\n(.*?)(?=^  [\w-]+:\n|\Z)" % re.escape(name), text, re.S | re.M)
    assert body, f"falta el trabajo {name} en verify.yml"
    return body.group(1)


def test_verify_yml_runs_the_language_job_on_the_three_systems_and_keeps_the_required_checks():
    text = VERIFY.read_text(encoding="utf-8")
    # Las tres comprobaciones obligatorias de main: el mismo nombre y la misma matriz.
    assert _job(text, "test").startswith('    runs-on: ubuntu-24.04\n    strategy:\n      matrix:\n'
                                         '        python: ["3.9", "3.11", "3.13"]\n    steps:\n')
    jobs = text[text.index("\njobs:\n"):]
    assert re.findall(r"^  ([\w-]+):\n", jobs, re.M) == ["test", "plataformas", "paquete", "instalacion", "idioma"]
    job = _job(text, "idioma")
    assert "os: [ubuntu-26.04, macos-26, windows-2025]" in job and "needs: paquete" in job and "fail-fast: false" in job
    assert "python .github/scripts/probar_idioma.py dist" in job
    assert re.search(r"pip install pywinpty==\d+\.\d+\.\d+\n", job) and "runner.os == 'Windows'" in job          # la consola de verdad de Windows
    # Cada acción va fijada a su huella, con la versión al lado, y el trabajo nuevo usa las mismas que el resto.
    uses = re.findall(r"uses: (\S+)(.*)", text)
    assert len(uses) >= 12
    for action, comment in uses:
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", action) and re.fullmatch(r" # v\d+\.\d+\.\d+", comment), action
    elsewhere = set(re.findall(r"uses: (\S+)", text.replace(job, "")))
    assert set(re.findall(r"uses: (\S+)", job)) <= elsewhere and len(re.findall(r"uses: ", job)) == 3
    # La pregunta se enciende en la prueba, no en el flujo ni en los instaladores.
    assert "ENCORELAB_ASK_LANG" not in text and 'ENCORELAB_ASK_LANG="1"' in SMOKE.read_text(encoding="utf-8")


def test_the_smoke_script_reads_a_screen_like_a_person():
    raw = "\x1b]0;C:\\Windows\\System32\\powershell.exe\x07\x1b[?25l\x1b[2J\x1b[m\x1b[HLanguage / Idioma / Idioma:\r\n" \
          "\x1b[32m==>\x1b[0m Listo.\x1b[K\r\n\x1b[?25h"
    assert smoke.limpio(raw) == "Language / Idioma / Idioma:\n==> Listo.\n"
    assert smoke.junto(raw) == "Language/Idioma/Idioma:==>Listo."
    assert smoke.junto(raw).startswith(smoke.junto(smoke.PREGUNTA))
    assert len(smoke._PIDE.findall("  > [2] x\n  > [1] \n [3] Portugues\n")) == 2
    # Lo que el script espera ver es lo que los instaladores dicen de verdad.
    for name, texts in (("install.sh", sh_texts()), ("install.ps1", ps_texts())):
        for lang in LANGS:
            assert texts[lang]["setup_step"] == smoke.PASO[lang], (name, lang)
            assert texts[lang]["dry_run"] == smoke.SIMULA[lang] + " {0}", (name, lang)
            assert texts[lang]["saved_language"].startswith(smoke.YA_TIENE[lang]), (name, lang)
    assert smoke.PREGUNTA == QUESTION and QUESTION in _read(INSTALL_SH) and QUESTION in _read(INSTALL_PS1)
    assert smoke.OPCIONES == {"1": "en", "2": "es", "3": "pt"}


def test_the_windows_console_gets_its_answers_and_the_person_types_once(monkeypatch):
    """La parte de Windows, con un pywinpty de mentira: lo que la consola consulta se responde, y lo demás se teclea."""
    import types

    class Console:
        exitstatus = 0

        def __init__(self, argv):
            self.argv, self.typed, self.read_ = argv, [], 0

        @classmethod
        def spawn(cls, argv, cwd=None, env=None, dimensions=None):
            cls.last = cls(argv)
            return cls.last

        def _steps(self):                                         # cada trozo espera a que se responda lo anterior
            return [(0, "\x1b[6n\x1b[c"), (2, "\x1b[2J" + QUESTION + "\r\n  > [2] "), (3, "3\r\nPronto.0011Ignore\r\n")]

        def read(self, size):
            while self.read_ < 3:
                needs, text = self._steps()[self.read_]
                if len(self.typed) >= needs:
                    self.read_ += 1
                    return text
                time.sleep(0.01)
            raise EOFError

        def isalive(self):
            return self.read_ < 3

        def write(self, text):
            self.typed.append(text)

        def terminate(self, force=False):
            self.read_ = 3

    monkeypatch.setitem(sys.modules, "winpty", types.SimpleNamespace(PtyProcess=Console))
    rc, screen = smoke._terminal_windows(["powershell"], {}, None, ["3"], 20)
    assert rc == 0 and Console.last.typed == ["\x1b[1;1R", "\x1b[?1;0c", "3\r"]
    assert smoke.limpio(screen) == f"{QUESTION}\n  > [2] 3\nPronto.\n"
    with pytest.raises(TimeoutError, match="se quedo esperando"):  # nadie contesta: se detiene, no se cuelga
        smoke._terminal_windows(["powershell"], {}, None, [], 1)


_PYTHON_ENCORELAB = """#!{python}
# Un encorelab de mentira que corre con Python, como el de verdad: asi el testigo de probar_idioma.py lo ve.
# Como el paquete de hoy, solo trae espanol: guarda ese idioma si le llega en la variable, e ignora los demas.
import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as fh:
    fh.write("\\t".join(["encorelab-python"] + args) + "\\n")
if args == ["--version"]:
    print("encorelab 1.8.0")
elif args == ["setup"] and os.environ.get("ENCORELAB_LANG") == "es":
    home = os.path.join(os.environ.get("ENCORELAB_HOME") or os.path.expanduser("~"), ".encorelab")
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "lang"), "w", encoding="utf-8", newline="\\n") as fh:
        fh.write("es\\n")
"""


def _smoke_world(tmp_path, stubs, script=SMOKE):
    """Corre probar_idioma.py entero contra el mundo de mentira, con un pipx falso que «instala» un encorelab en Python."""
    world = World(tmp_path / "mundo", stubs, "/bin/sh", "tuberia")
    world.have("pipx")
    if not (Path(stubs) / "encorelab-python").exists():
        _write(Path(stubs) / "encorelab-python", _PYTHON_ENCORELAB.format(python=sys.executable), 0o755)
    world.package("python")
    wheel = tmp_path / "dist" / "encorelab-1.8.0-py3-none-any.whl"
    wheel.parent.mkdir()
    wheel.write_bytes(b"")
    env = world.environ({"CI": "true", "CLAUDECODE": "1", "TMPDIR": str(tmp_path)})       # como en CI: el script los quita
    return subprocess.run([sys.executable, str(script), str(wheel.parent), "pipx"], env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)


@posix
def test_the_smoke_script_that_ci_runs_passes_against_install_sh(tmp_path, stubs):
    r = _smoke_world(tmp_path, stubs)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    assert "OK: la pregunta de idioma, verificada en" in r.stdout
    for name in ("con terminal, responde 1", "con terminal, responde 2", "con terminal, responde 3", "con terminal, Enter",
                 "con terminal, Enter, viniendo de la 1.7.0",
                 "sin terminal", "con terminal y CI", "con terminal y CLAUDECODE", "con terminal y GEMINI_CLI",
                 "con terminal y un idioma ya guardado", "con terminal y ENCORELAB_LANG=pt-BR", "con terminal y --lang en",
                 "con terminal y ENCORELAB_VERSION=1.7.0", "con terminal y ENCORELAB_VERSION=1.7.0 y ENCORELAB_LANG=pt-BR",
                 "con terminal y ENCORELAB_VERSION=1.7.0 y un idioma ya guardado", "apagada, con terminal",
                 "apagada, con terminal y ENCORELAB_LANG=pt-BR", "apagada, con terminal y un idioma ya guardado",
                 "apagada, con terminal y --lang en"):
        assert f"=== {name}\n" in r.stdout, name


@posix
def test_the_smoke_script_fails_when_the_installer_does_not_ask(tmp_path, stubs):
    """Contra el instalador de la 1.7.0, que no pregunta, el script de CI tiene que fallar y decir por qué."""
    copy = tmp_path / "repo"
    (copy / ".github" / "scripts").mkdir(parents=True)
    shutil.copy(SMOKE, copy / ".github" / "scripts" / "probar_idioma.py")
    shutil.copy(INSTALL_1_7, copy / "install.sh")
    r = _smoke_world(tmp_path, stubs, script=copy / ".github" / "scripts" / "probar_idioma.py")
    assert r.returncode != 0 and "FALLA: con terminal, responde 1: la pregunta no es lo primero que sale" in r.stdout + r.stderr


def _smoke_against(tmp_path, stubs, there, instead):
    """Corre probar_idioma.py contra una copia de install.sh con un cambio: `there` por `instead`."""
    text = _read(INSTALL_SH)
    assert text.count(there) == 1
    copy = tmp_path / "repo"
    (copy / ".github" / "scripts").mkdir(parents=True)
    shutil.copy(SMOKE, copy / ".github" / "scripts" / "probar_idioma.py")
    _write(copy / "install.sh", text.replace(there, instead))
    return _smoke_world(tmp_path, stubs, script=copy / ".github" / "scripts" / "probar_idioma.py")


# Instaladores que, apagados o con una versión anterior a la 1.8, dejarían pasar un idioma, cada uno por un solo camino:
# (la línea de `choose_language` que lo impide, por cuál se cambia, el caso del script de CI que tiene que notarlo).
def _leaks():
    asked = ('    language_on || return 0\n  else\n', '    { [ "$from" = "%s" ] && %s; } || language_on || return 0\n  else\n')
    kept = ('  else\n    language_on || return 0\n    chosen="$(saved_language)"\n',
            '  else\n    chosen="$(saved_language)"\n    { [ -n "$chosen" ] && %s; } || language_on || return 0\n')
    off, old = '[ -z "${ENCORELAB_ASK_LANG:-}" ]', '[ "${ENCORELAB_ASK_LANG:-}" = 1 ]'
    return {
        "la variable": (asked[0], asked[1] % ("ENCORELAB_LANG", off), "apagada, con terminal y ENCORELAB_LANG=pt-BR"),
        "lo guardado": (kept[0], kept[1] % off, "apagada, con terminal y un idioma ya guardado"),
        "la opcion": (asked[0], asked[1] % ("--lang", off), "apagada, con terminal y --lang en"),
        "la variable, con la 1.7.0": (asked[0], asked[1] % ("ENCORELAB_LANG", old),
                                      "con terminal y ENCORELAB_VERSION=1.7.0 y ENCORELAB_LANG=pt-BR"),
        "lo guardado, con la 1.7.0": (kept[0], kept[1] % old, "con terminal y ENCORELAB_VERSION=1.7.0 y un idioma ya guardado"),
    }


_OFF_LEAKS = _leaks()


@posix
@pytest.mark.parametrize("leak", sorted(_OFF_LEAKS))
def test_the_smoke_script_fails_when_a_switched_off_installer_speaks_another_language(tmp_path, stubs, leak):
    """Cada caso «apagada» del script de CI nota lo suyo. Solo ese script ejecuta install.ps1 apagado y con un idioma pedido."""
    guard, without, case = _OFF_LEAKS[leak]
    r = _smoke_against(tmp_path, stubs, guard, without)
    assert r.returncode != 0 and f"FALLA: {case}: el instalador no hablo en es" in r.stdout + r.stderr
    # Todo lo anterior pasó, con ese mismo instalador: ese caso es el primero que falla, y no por otra cosa.
    assert re.findall(r"^=== (.*)$", r.stdout, re.M)[-1] == case and (r.stdout + r.stderr).count("FALLA:") == 1


# Cuatro instaladores encendidos que hablan el idioma correcto y le pasan otra cosa a `encorelab setup`. Ninguno se veía
# cuando estos casos eran una simulación: (lo que hay en install.sh, por qué se cambia, el caso que lo nota, qué dice).
_ON_LEAKS = {
    "la opcion no llega": ('  ENCORELAB_LANG="$chosen"\n  export ENCORELAB_LANG\n',
                           '  [ "$from" = "--lang" ] && return 0\n  ENCORELAB_LANG="$chosen"\n  export ENCORELAB_LANG\n',
                           "con terminal y --lang en", "a setup le llego ENCORELAB_LANG=None, esperaba 'en'"),
    "la variable no llega": ('  ENCORELAB_LANG="$chosen"\n  export ENCORELAB_LANG\n',
                             '  [ "$from" = "ENCORELAB_LANG" ] && { unset ENCORELAB_LANG; return 0; }\n'
                             '  ENCORELAB_LANG="$chosen"\n  export ENCORELAB_LANG\n',
                             "con terminal y ENCORELAB_LANG=pt-BR", "a setup le llego ENCORELAB_LANG=None, esperaba 'pt'"),
    "con uno guardado viaja otro": ('      SAVED_LANGUAGE="si"\n      return 0\n',
                                    '      SAVED_LANGUAGE="si"\n      ENCORELAB_LANG="en"; export ENCORELAB_LANG\n      return 0\n',
                                    "con terminal y un idioma ya guardado", "a setup le llego ENCORELAB_LANG='en', esperaba None"),
}


@posix
@pytest.mark.parametrize("leak", sorted(_ON_LEAKS))
def test_the_smoke_script_notices_what_reaches_setup(tmp_path, stubs, leak):
    """Con `--lang`, con la variable y con un idioma guardado el script instala de verdad y mira qué le llegó a `setup`."""
    there, instead, case, says = _ON_LEAKS[leak]
    r = _smoke_against(tmp_path, stubs, there, instead)
    assert r.returncode != 0 and f"FALLA: {case}: {says}" in r.stdout + r.stderr, r.stdout[-2000:] + r.stderr[-2000:]
    assert re.findall(r"^=== (.*)$", r.stdout, re.M)[-1] == case and (r.stdout + r.stderr).count("FALLA:") == 1


@posix
def test_the_smoke_script_notices_a_dry_run_that_calls_encorelab(tmp_path, stubs):
    """Una simulación que corre `encorelab setup` de verdad le cambia el computador a quien solo quería mirar."""
    there = '    note "$(msg dry_run "encorelab setup")"\n'
    r = _smoke_against(tmp_path, stubs, there, there + '    "$HOME/.local/bin/encorelab" setup >/dev/null 2>&1\n')
    said_ = r.stdout + r.stderr
    assert r.returncode != 0 and "la simulacion llamo a encorelab: [{" in said_ and said_.count("FALLA:") == 1, said_[-2000:]


def test_the_witness_notes_how_each_python_was_called(tmp_path):
    log = smoke.poner_testigo(tmp_path / "testigo")
    fake = tmp_path / "bin" / "encorelab"
    fake.parent.mkdir()
    fake.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    other = tmp_path / "bin" / "pipx"
    other.write_text("pass\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "ENCORELAB_LANG"}
    env.update(PYTHONPATH=str(tmp_path / "testigo"), ENCORELAB_TESTIGO=str(log))
    subprocess.run([sys.executable, str(fake), "--version"], env=env, check=True, timeout=60)
    subprocess.run([sys.executable, str(fake), "setup"], env={**env, "ENCORELAB_LANG": "pt"}, check=True, timeout=60)
    subprocess.run([sys.executable, str(other), "install", "encorelab"], env=env, check=True, timeout=60)
    assert [(x["argv"][1:], x["lang"]) for x in smoke.llamadas(log)] == [(["--version"], None), (["setup"], "pt")]
    assert smoke.llamadas(tmp_path / "no-existe.jsonl") == []
    # El testigo se llama `sitecustomize`, y algunos Python traen el suyo (Homebrew, Debian): ese se sigue corriendo.
    theirs = tmp_path / "del-sistema"
    theirs.mkdir()
    (theirs / "sitecustomize.py").write_text("import os\nopen(os.environ['MARCA'], 'ab').close()\n", encoding="utf-8")
    log.unlink()
    both = dict(env, PYTHONPATH=os.pathsep.join([str(tmp_path / "testigo"), str(theirs)]), MARCA=str(tmp_path / "marca"))
    subprocess.run([sys.executable, str(fake), "setup"], env=both, check=True, timeout=60)
    assert (tmp_path / "marca").exists() and [x["argv"][1:] for x in smoke.llamadas(log)] == [["setup"]]
    # Sin la variable del testigo, el archivo que va en PYTHONPATH no hace nada.
    log.unlink()
    env.pop("ENCORELAB_TESTIGO")
    subprocess.run([sys.executable, str(fake), "setup"], env=env, check=True, timeout=60)
    assert not log.exists()


def _little_wheel(path):
    """Un wheel mínimo: un módulo y su `dist-info`, con `RECORD` al día."""
    import zipfile

    info = "encorelab-9.9.9.dist-info"
    files = {"encorelab_de_mentira.py": "X = 1\n",
             f"{info}/METADATA": "Metadata-Version: 2.1\nName: encorelab\nVersion: 9.9.9\n",
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: prueba\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    record = "".join(f"{name},,\n" for name in files) + f"{info}/RECORD,,"        # sin salto de línea al final, a propósito
    with zipfile.ZipFile(path, "w") as z:
        for name, text in {**files, f"{info}/RECORD": record}.items():
            z.writestr(name, text)
    return path


def test_the_wheel_copy_carries_the_witness_and_says_so_in_its_record(tmp_path):
    import base64
    import hashlib
    import zipfile

    (tmp_path / "dist").mkdir()
    wheel = _little_wheel(tmp_path / "dist" / "encorelab-9.9.9-py3-none-any.whl")
    copy = smoke.con_testigo(wheel, tmp_path / "rueda")
    assert copy != wheel and copy.name == wheel.name and copy.parent == tmp_path / "rueda"
    with zipfile.ZipFile(wheel) as before, zipfile.ZipFile(copy) as after:
        added = sorted(set(after.namelist()) - set(before.namelist()))
        assert added == ["encorelab_testigo.pth", "encorelab_testigo.py"] and after.testzip() is None
        for name in before.namelist():                                            # lo demás viaja igual, salvo RECORD
            if not name.endswith("RECORD"):
                assert after.read(name) == before.read(name), name
        assert after.read("encorelab_testigo.pth") == b"import encorelab_testigo\n"
        record = after.read("encorelab-9.9.9.dist-info/RECORD").decode("utf-8")
        assert record.startswith(before.read("encorelab-9.9.9.dist-info/RECORD").decode("utf-8") + "\n")
        for name in added:
            data = after.read(name)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            assert f"{name},sha256={digest},{len(data)}\n" in record
    # Lo que no es un wheel se devuelve tal cual: el archivo vacío de las pruebas, una carpeta con el código, nada.
    empty = tmp_path / "vacio.whl"
    empty.write_bytes(b"")
    for other in (empty, tmp_path, tmp_path / "no-existe.whl"):
        assert smoke.con_testigo(other, tmp_path / "otra") == other
    assert not (tmp_path / "otra").exists()


def test_the_witness_sees_a_python_that_ignores_the_environment(tmp_path):
    """pipx deja el comando con `python -E`, que no mira PYTHONPATH: ahí el testigo entra por el wheel instalado."""
    import zipfile

    (tmp_path / "dist").mkdir()
    copy = smoke.con_testigo(_little_wheel(tmp_path / "dist" / "encorelab-9.9.9-py3-none-any.whl"), tmp_path / "rueda")
    venv = tmp_path / "venv"
    made = subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)
    if made.returncode != 0:
        pytest.skip("este Python no puede crear un ambiente: " + made.stderr[-300:])
    python = venv / ("Scripts" if sys.platform == "win32" else "bin") / ("python.exe" if sys.platform == "win32" else "python")
    site = subprocess.run([str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", check=True, timeout=120).stdout.strip()
    with zipfile.ZipFile(copy) as z:                                               # instalar un wheel así es descomprimirlo ahí
        z.extractall(site)
    fake = tmp_path / "bin" / "encorelab"
    fake.parent.mkdir()
    fake.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    log = smoke.poner_testigo(tmp_path / "testigo")
    env = {k: v for k, v in os.environ.items() if k not in ("ENCORELAB_LANG", "PYTHONPATH")}
    env.update(ENCORELAB_TESTIGO=str(log), ENCORELAB_LANG="pt")

    def seen():
        return [(x["argv"][1:], x["lang"]) for x in smoke.llamadas(log)]

    # Con -E y la carpeta en PYTHONPATH: el primer camino no se mira, y el testigo anota igual, una sola vez.
    subprocess.run([str(python), "-E", str(fake), "setup"], env={**env, "PYTHONPATH": str(tmp_path / "testigo")}, check=True, timeout=120)
    assert seen() == [(["setup"], "pt")]
    # Sin -E llegan los dos caminos: sigue siendo una sola anotación por llamada.
    subprocess.run([str(python), str(fake), "--version"], env={**env, "PYTHONPATH": str(tmp_path / "testigo")}, check=True, timeout=120)
    assert seen() == [(["setup"], "pt"), (["--version"], "pt")]
    # Un Python que no tiene el wheel instalado y arranca con -E no anota nada: por eso hacía falta el segundo camino.
    subprocess.run([sys.executable, "-E", str(fake), "doctor"], env={**env, "PYTHONPATH": str(tmp_path / "testigo")}, check=True, timeout=120)
    assert seen() == [(["setup"], "pt"), (["--version"], "pt")]
