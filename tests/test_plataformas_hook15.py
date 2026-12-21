"""1.5 multiplataforma: el bloqueo de política compara las rutas como las compara el disco de cada sistema, y el
plugin exportado trae lanzadores que sirven en macOS, Linux y Windows.

Las ramas de Windows y de Linux se prueban desde cualquier equipo: las funciones del hook reciben la plataforma
(``sys.platform``) como parámetro. Donde la respuesta depende del disco real (¿distingue mayúsculas?), la prueba
mira primero cómo es el disco donde corre.
"""
import codecs
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab import __version__
from encorelab.export import export_plugin
from encorelab.hooks import check_policy as cp
from encorelab.hooks.check_policy import decide

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "encorelab" / "hooks" / "check_policy.py"
FOLDING = ("darwin", "win32")                      # discos que no distinguen mayúsculas
EVERYWHERE = ("linux", "darwin", "win32")
OPEN = {"version": 1, "allowLegacyEdits": True}    # liberación total: solo siguen cerrados los archivos del kernel
MATCHER = "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion"


def _write(path, tool="Write"):
    return {"tool_name": tool, "tool_input": {"file_path": str(path)}}


def _project(root, state=None, config=None):
    enc = root / ".encorelab"
    enc.mkdir(parents=True, exist_ok=True)
    (enc / "state.json").write_text(json.dumps(state or {"output_folder": "_encore_sdd"}), encoding="utf-8")
    if config is not None:
        (enc / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return root


def _blocked(reason, text):
    """Bloqueado y, salvo en un Windows real, con el motivo esperado.

    En un Windows real es el propio sistema el que resuelve los nombres raros (puntos finales, flujos de NTFS) antes
    de que el hook los compare, y puede responder con otro de los motivos de bloqueo.
    """
    assert reason, "debía bloquearse"
    if os.name != "nt":
        assert text in reason, reason


# ------------------------------------------------------------------ mayúsculas: macOS y Windows no, Linux sí
def test_only_macos_and_windows_fold_case():
    assert cp.ignores_case("darwin") and cp.ignores_case("win32") and not cp.ignores_case("linux")
    assert cp.is_windows("win32") and not cp.is_windows("darwin") and not cp.is_windows("linux")
    assert cp.fold("SRC/Año.JS", "linux") == "SRC/Año.JS"
    for platform in FOLDING:
        assert cp.fold("SRC/Año.JS", platform) == cp.fold("src/año.js", platform)
    # macOS tampoco distingue la ñ compuesta de la n seguida de su tilde; Windows y Linux sí
    whole, split = "a\u00f1o", "an\u0303o"
    assert cp.fold(whole, "darwin") == cp.fold(split, "darwin")
    assert cp.fold(whole, "win32") != cp.fold(split, "win32")
    assert cp.fold(whole, "linux") != cp.fold(split, "linux")


@pytest.mark.parametrize("rel, protected", [
    (".encorelab/CONFIG.JSON", cp.CONFIG_REL),
    (".ENCORELAB/config.json", cp.CONFIG_REL),
    (".Encorelab/Config.Json", cp.CONFIG_REL),
    (".encorelab/Decisions.json", cp.DECISIONS_REL),
    (".encorelab/HYPOTHESES.json", cp.HYPOTHESES_REL),
    (".encorelab/dec\u0131s\u0131ons.json", cp.DECISIONS_REL),     # i sin punto: en mayúsculas es una I corriente
    (".encorelab/deci\u017fions.json", cp.DECISIONS_REL),          # s larga
])
def test_case_variants_name_the_same_kernel_file(rel, protected):
    for platform in FOLDING:
        assert cp.protected_hit(rel, platform) == protected
    assert cp.protected_hit(rel, "linux") is None                   # en Linux es otro archivo
    for platform in EVERYWHERE:
        assert cp.protected_hit(protected, platform) == protected   # el nombre exacto se protege en todas partes
        assert cp.protected_hit(".encorelab/state.json", platform) is None


@pytest.mark.parametrize("platform", FOLDING)
def test_case_variants_of_kernel_files_are_blocked(tmp_path, platform):
    root = _project(tmp_path, config=OPEN)
    assert decide(_write("src/app.js"), root, platform) is None      # la liberación total del usuario sigue valiendo
    assert "solo el usuario" in decide(_write(".encorelab/CONFIG.JSON"), root, platform)
    assert "solo el usuario" in decide(_write(root / ".ENCORELAB" / "Config.json"), root, platform)
    assert "encorelab decide add" in decide(_write(".encorelab/Decisions.json"), root, platform)   # aún no existe
    assert "encorelab hypothesis" in decide(_write(".Encorelab/HYPOTHESES.JSON", "Edit"), root, platform)
    assert decide(_write(".encorelab/STATE.json"), root, platform) is None   # el resto de .encorelab sigue abierto
    # las carpetas de EncoreLab y los globs del usuario valen con cualquier combinación de mayúsculas
    (root / ".encorelab" / "config.json").write_text(json.dumps({**OPEN, "allowedPaths": ["Src/**"]}), encoding="utf-8")
    assert decide(_write("_ENCORE_NEXT/app.py"), root, platform) is None
    assert decide(_write("src/a.js"), root, platform) is None
    assert "allowedPaths" in decide(_write("lib/a.js"), root, platform)


def test_linux_stays_case_sensitive(tmp_path):
    assert cp.rel_inside("/home/ana/proj/src/a.js", "/home/ana/proj", "linux") == "src/a.js"
    assert cp.rel_inside("/home/ana/PROJ/src/a.js", "/home/ana/proj", "linux") is None
    root = _project(tmp_path)                                        # sin config.json: solo las carpetas de EncoreLab
    assert decide(_write("_encore_next/app.py"), root, "linux") is None
    assert "no existe" in decide(_write("_ENCORE_NEXT/app.py"), root, "linux")    # en Linux es otra carpeta
    cfg = root / ".encorelab" / "config.json"
    cfg.write_text(json.dumps({**OPEN, "allowedPaths": ["Src/**"]}), encoding="utf-8")
    assert decide(_write("Src/a.js"), root, "linux") is None
    assert "allowedPaths" in decide(_write("src/a.js"), root, "linux")
    # Con Python de Linux manda el disco real: en uno que distingue mayúsculas CONFIG.JSON es otro archivo y queda
    # dentro de .encorelab/; en uno que no las distingue (un disco de Windows visto desde WSL) es config.json.
    cfg.write_text(json.dumps(OPEN), encoding="utf-8")
    verdict = decide(_write(".encorelab/CONFIG.JSON"), root, "linux")
    pending = decide(_write(".encorelab/DECISIONS.JSON"), root, "linux")            # protegido que aún no existe
    if cp.disk_ignores_case(root / ".encorelab"):
        assert "solo el usuario" in verdict and "encorelab decide add" in pending
    else:
        assert verdict is None and pending is None


def test_other_spellings_of_the_project_folder_are_still_the_project(tmp_path):
    assert cp.rel_inside("/Users/ana/PROYECTO/src/a.js", "/Users/ana/Proyecto", "darwin") == "src/a.js"
    assert cp.rel_inside("/Users/ana/Proyecto", "/Users/ana/Proyecto", "darwin") == "."
    assert cp.rel_inside("/Users/ana/Otro/src/a.js", "/Users/ana/Proyecto", "darwin") is None
    root = _project(tmp_path / "Proyecto")
    other = root.with_name("PROYECTO")
    if not other.exists():       # disco que distingue mayúsculas: PROYECTO es otra carpeta, fuera de la jurisdicción
        assert decide(_write(other / "src" / "a.js"), root, "linux") is None
        return
    for platform in EVERYWHERE:  # el disco dice que es el mismo proyecto, se escriba como se escriba
        assert "no existe" in decide(_write(other / "src" / "a.js"), root, platform)
        assert "solo el usuario" in decide(_write(other / ".encorelab" / "config.json"), root, platform)
        assert decide(_write(other / "_encore_next" / "a.py"), root, platform) is None


def test_another_link_to_a_kernel_file_is_blocked(tmp_path):
    root = _project(tmp_path, config=OPEN)
    try:
        os.link(root / ".encorelab" / "config.json", root / "copia.json")
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("este disco no deja crear enlaces duros")
    for platform in EVERYWHERE:
        assert "solo el usuario" in decide(_write("copia.json"), root, platform)
        assert decide(_write("otra.json"), root, platform) is None


# ------------------------------------------------------------------ Windows: nombres que el disco entiende distinto
def test_windows_ignores_trailing_dots_spaces_and_streams():
    variants = cp.rel_variants
    for odd in ("config.json.", "config.json ", "config.json. .", "config.json::$DATA", "config.json:nota"):
        assert ".encorelab/config.json" in variants(".encorelab/" + odd, "win32"), odd
        assert variants(".encorelab/" + odd, "win32")[0] == ".encorelab/" + odd     # la lectura literal no se pierde
        for platform in ("linux", "darwin"):                                          # ahí son nombres normales
            assert variants(".encorelab/" + odd, platform) == [".encorelab/" + odd]
    assert ".encorelab/decisions.json" in variants(".encorelab./decisions.json", "win32")
    assert ".encorelab/decisions.json" in variants(".encorelab::$INDEX_ALLOCATION/decisions.json", "win32")
    assert variants("src/a.js", "win32") == ["src/a.js"] and variants(".", "win32") == ["."]


def test_windows_spellings_of_kernel_files_are_blocked(tmp_path):
    root = _project(tmp_path, config=OPEN)
    for odd in ("config.json.", "config.json ", "config.json::$DATA", "CONFIG.JSON:nota"):
        _blocked(decide(_write(".encorelab/" + odd), root, "win32"), "solo el usuario")
    _blocked(decide(_write(".encorelab./decisions.json"), root, "win32"), "encorelab decide add")
    # lo que no es del kernel se juzga por el archivo que el disco va a escribir de verdad
    (root / ".encorelab" / "config.json").write_text(json.dumps({**OPEN, "allowedPaths": ["docs/*.md"]}), encoding="utf-8")
    assert decide(_write("docs/notas.md"), root, "win32") is None
    _blocked(decide(_write("docs/app.js:notas.md"), root, "win32"), "allowedPaths")   # escribe en docs/app.js


def test_git_bash_and_long_path_forms_point_inside_the_project_on_windows(tmp_path):
    spell = cp.target_spellings
    bash = "/c/Users/ana/proj/src/a.js"
    assert spell(bash, "win32")[0] == bash                                           # la lectura literal no se pierde
    assert "C:/Users/ana/proj/src/a.js" in spell(bash, "win32")
    assert "C:/Users/ana/proj/src/a.js" in spell("/mnt/c/Users/ana/proj/src/a.js", "win32")
    assert "D:/proj/a.js" in spell("/cygdrive/d/proj/a.js", "win32")
    assert "C:/" in spell("/c", "win32")
    assert "C:\\proj\\src\\a.js" in spell("\\\\?\\C:\\proj\\src\\a.js", "win32")
    assert "\\\\srv\\rec\\proj\\a.js" in spell("\\\\?\\UNC\\srv\\rec\\proj\\a.js", "win32")
    for platform in ("linux", "darwin"):                                             # fuera de Windows /c es una carpeta más
        assert spell(bash, platform) == [bash]
        assert spell("C:\\proj\\a.js", platform) == ["C:\\proj\\a.js"]
    # un Python de Cygwin o MSYS recibe la ruta de Windows y la lee también como la entiende él (solo sirve para bloquear)
    for platform in ("cygwin", "msys"):
        assert spell("C:\\Users\\Ana\\Proj\\.encorelab\\config.json", platform) == [
            "C:\\Users\\Ana\\Proj\\.encorelab\\config.json", "/cygdrive/c/Users/Ana/Proj/.encorelab/config.json",
            "/c/Users/Ana/Proj/.encorelab/config.json"]
        assert spell(bash, platform) == [bash]
    assert cp.rel_inside("/c/Users/Ana/Proj/.encorelab/config.json", "/c/users/ana/proj", "cygwin") == cp.CONFIG_REL
    # Con la carpeta del proyecto como la entrega Claude Code en Windows, todas las formas caen dentro de ella
    root_win = "C:\\Users\\Ana\\Proj"
    for target in (bash, "/mnt/c/users/ana/proj/src/a.js", "c:\\users\\ana\\proj\\src\\a.js", "C:/Users/Ana/Proj/src/a.js",
                   "\\\\?\\C:\\Users\\Ana\\Proj\\src\\a.js"):
        rels = [cp.rel_inside(s, root_win, "win32") for s in spell(target, "win32")]
        assert "src/a.js" in rels, target
    assert cp.rel_inside("C:\\Users\\Ana\\Otro\\a.js", root_win, "win32") is None
    assert cp.rel_inside("D:\\Users\\Ana\\Proj\\a.js", root_win, "win32") is None
    assert cp.rel_inside("\\\\?\\C:\\Users\\Ana\\Proj\\a.js", "\\\\?\\c:\\users\\ana\\proj", "win32") == "a.js"
    # y esa ruta relativa se juzga con las reglas de siempre
    root = _project(tmp_path)
    assert "no existe" in cp.decide_rel("src/a.js", root, "win32")
    assert "solo el usuario" in cp.decide_rel(".encorelab/CONFIG.JSON", root, "win32")
    assert cp.decide_rel("_encore_next/a.py", root, "win32") is None


@pytest.mark.skipif(sys.platform != "win32", reason="necesita rutas reales con letra de unidad")
def test_git_bash_path_is_blocked_on_a_real_windows(tmp_path):
    root = _project(tmp_path)
    real = (root / "src" / "a.js").resolve()
    if len(real.drive) != 2:
        pytest.skip("la carpeta temporal no está en una unidad con letra")
    letter, rest = real.drive[0].lower(), real.as_posix()[2:]        # c  y  /Users/.../src/a.js
    assert "no existe" in decide(_write(f"/{letter}{rest}"), root)
    assert "no existe" in decide(_write(f"/mnt/{letter}{rest}"), root)
    assert decide(_write("\\\\?\\" + str(real)), root)               # con prefijo de ruta larga: bloqueada igual
    assert "solo el usuario" in decide(_write(f"/{letter}{rest}".replace("src/a.js", ".encorelab/CONFIG.JSON")), root)
    assert decide(_write(f"/{letter}{rest}".replace("src/a.js", "_encore_next/a.py")), root) is None


# ------------------------------------------------------------------ globs y carpetas escritos con \
def test_backslash_globs_and_folders_match_on_every_platform(tmp_path):
    assert cp.norm_pattern("src\\legacy\\**", "linux") == "src/legacy/**"
    assert cp.norm_pattern(".\\Docs\\*.md", "win32") == "docs/*.md"
    assert cp.norm_pattern("./Docs/*.md", "linux") == "Docs/*.md"
    assert cp.valid_pattern("src\\legacy\\**") and cp.valid_pattern("src/legacy/**")
    for bad in ("..\\fuera", "src\\..\\..\\x", "\\abs", "\\\\srv\\rec\\x", "C:\\x", "c:x", "/abs", "../x", "", None, 5):
        assert not cp.valid_pattern(bad), bad
    root = _project(tmp_path, state={"next_folder": "apps\\nueva"},
                    config={**OPEN, "allowedPaths": ["src\\legacy\\**", ".\\docs\\*.md", "..\\fuera"]})
    for platform in EVERYWHERE:
        assert decide(_write("src/legacy/a/b.js"), root, platform) is None
        assert decide(_write("docs/leeme.md"), root, platform) is None
        assert decide(_write("apps/nueva/main.py"), root, platform) is None           # la carpeta del brief, escrita con \
        assert "allowedPaths" in decide(_write("src/otro/b.js"), root, platform)
        assert "allowedPaths" in decide(_write("docs/sub/leeme.md"), root, platform)
    # si todos los globs son inválidos se sigue fallando cerrado
    (root / ".encorelab" / "config.json").write_text(json.dumps({**OPEN, "allowedPaths": ["..\\fuera", "C:\\x"]}),
                                                     encoding="utf-8")
    assert "inválidos" in decide(_write("src/legacy/a.js"), root)


# ------------------------------------------------------------------ archivos guardados desde Windows
def test_config_saved_with_bom_or_utf16_is_read(tmp_path):
    root = _project(tmp_path)
    cfg = root / ".encorelab" / "config.json"
    body = json.dumps({**OPEN, "allowedPaths": ["diseño/**"]}, ensure_ascii=False)
    for raw in (codecs.BOM_UTF8 + body.encode("utf-8"), body.encode("utf-16"), body.encode("utf-8")):
        cfg.write_bytes(raw)
        assert decide(_write("diseño/pantalla.md"), root) is None
        assert "allowedPaths" in decide(_write("src/a.js"), root)
    cfg.write_bytes(body.encode("cp1252"))          # ni UTF-8 ni UTF-16: falla cerrado y dice por qué
    assert "inválido" in decide(_write("diseño/pantalla.md"), root)
    # state.json con BOM (lo editó una persona): el piloto y la carpeta del brief se siguen leyendo
    cfg.unlink()
    state = {"autopilot": True, "phase": "datos", "next_folder": "apps/nueva"}
    (root / ".encorelab" / "state.json").write_bytes(codecs.BOM_UTF8 + json.dumps(state).encode("utf-8"))
    assert decide({"tool_name": "AskUserQuestion", "tool_input": {}}, root) == cp.ASK_DENIED
    assert decide(_write("apps/nueva/main.py"), root) is None
    assert "no existe" in decide(_write("apps/vieja/main.py"), root)


def test_broken_state_or_input_never_crashes_the_hook(tmp_path):
    root = _project(tmp_path)
    for junk in ('["no", "es", "un", "objeto"]', '{"output_folder": 5, "next_folder": ["x"]}', "{ roto"):
        (root / ".encorelab" / "state.json").write_text(junk, encoding="utf-8")
        assert decide(_write("_encore_sdd/claims/x.jsonl"), root) is None      # valen las carpetas por defecto
        assert "no existe" in decide(_write("src/a.js"), root)
    assert decide({"tool_name": "Write", "tool_input": "src/a.js"}, root) is None   # sin ruta que revisar
    assert decide(_write("src/a\x00.js"), root)                                 # ruta imposible: no pasa


# ------------------------------------------------------------------ el script, como lo llama Claude Code
def _run_hook(payload, *args, **env_extra):
    """El hook suelto, sin el paquete a mano y sin las variables que cambian lo que decide."""
    drop = {"CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN", "PYTHONPATH"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    env.update(env_extra)
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run([sys.executable, str(HOOK), *args], input=text, capture_output=True, text=True,
                          encoding="utf-8", env=env)


def test_plugin_mode_only_watches_encorelab_projects(tmp_path):
    bare = tmp_path / "sin-encorelab"
    bare.mkdir()
    project = _project(tmp_path / "con-encorelab")
    write = {"tool_name": "Write", "tool_input": {"file_path": "src/server.js"}}
    for plugin in (("--plugin",), ()):
        env = {} if plugin else {"ENCORELAB_PLUGIN": "1"}       # la variable es la forma del plugin de la 1.4
        out = _run_hook({**write, "cwd": str(bare)}, *plugin, **env)
        assert out.returncode == 0 and out.stdout == "", out.stderr
        out = _run_hook({**write, "cwd": str(project)}, *plugin, **env)
        assert out.returncode == 0, out.stderr
        assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    # sin modo plugin (hook del proyecto), una carpeta sin .encorelab/ no tiene config.json: bloquea
    out = _run_hook({**write, "cwd": str(bare)})
    assert "no existe" in json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"]


def test_hook_output_keeps_the_claude_code_contract(tmp_path):
    project = _project(tmp_path)
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(project / "src" / "año.js")}, "cwd": str(project)}
    out = _run_hook("\ufeff" + json.dumps(payload))             # ni un BOM en la entrada lo deja pasar sin revisar
    assert out.returncode == 0, out.stderr
    out.stdout.encode("ascii")                                  # solo ASCII: lo lee igual cualquier consola de Windows
    data = json.loads(out.stdout)
    assert set(data) == {"hookSpecificOutput"}
    decision = data["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse" and decision["permissionDecision"] == "deny"
    assert "año.js" in decision["permissionDecisionReason"]
    allowed = _run_hook({"tool_name": "Write", "tool_input": {"file_path": "_encore_sdd/x.md"}, "cwd": str(project)})
    assert allowed.returncode == 0 and allowed.stdout == ""


def test_internal_error_blocks_writes_but_not_questions(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path)

    def boom(*args, **kwargs):
        raise RuntimeError("fallo de prueba")

    monkeypatch.setattr(cp, "decide", boom)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    for tool, blocked in (("Write", True), ("AskUserQuestion", False)):
        raw = json.dumps({"tool_name": tool, "tool_input": {"file_path": "src/a.js"}}).encode("utf-8")
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8"))
        with pytest.raises(SystemExit) as stop:
            cp.main([])
        assert stop.value.code == 0
        out = capsys.readouterr().out
        if blocked:
            decision = json.loads(out)["hookSpecificOutput"]
            assert decision["permissionDecision"] == "deny" and "fallo de prueba" in decision["permissionDecisionReason"]
        else:
            assert out == ""


# ------------------------------------------------------------------ plugin exportado
@pytest.fixture(scope="module")
def plugin(tmp_path_factory):
    return export_plugin(tmp_path_factory.mktemp("dist"))


def test_plugin_launchers_have_the_line_endings_each_shell_needs(plugin):
    for rel in ("bin/encorelab", "scripts/policy-hook.sh"):
        raw = (plugin / rel).read_bytes()
        assert raw.startswith(b"#!/bin/sh\n") and b"\r" not in raw, rel       # con CRLF el #!/bin/sh deja de servir
        if os.name == "posix":
            assert os.access(plugin / rel, os.X_OK), rel
    cmd = (plugin / "bin" / "encorelab.cmd").read_bytes()
    assert cmd.startswith(b"@echo off\r\n")
    assert cmd.count(b"\n") == cmd.count(b"\r\n") > 10                        # todas las líneas terminan en CRLF
    cmd.decode("ascii")                                                       # cmd lo lee con la página de la consola
    assert b"%*" in cmd and b"..\\lib\\run.py" in cmd and b"py -3" in cmd
    assert (plugin / "lib" / "run.py").is_file()
    assert (plugin / "lib" / "encorelab" / "hooks" / "check_policy.py").is_file()
    attrs = (plugin / ".gitattributes").read_bytes()
    assert b"bin/encorelab text eol=lf" in attrs and b"*.cmd text eol=crlf" in attrs and b"\r" not in attrs


def test_plugin_hooks_json_is_valid_and_has_no_posix_only_syntax(plugin):
    data = json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    (entry,) = data["hooks"]["PreToolUse"]
    assert entry["matcher"] == MATCHER
    (hook,) = entry["hooks"]
    assert hook["type"] == "command"
    command = hook["command"]
    assert command == 'sh "${CLAUDE_PLUGIN_ROOT}/scripts/policy-hook.sh"'
    assert "ENCORELAB_PLUGIN=" not in command and "python" not in command     # ni prefijo VAR=valor ni nombre de intérprete
    script = (plugin / "scripts" / "policy-hook.sh").read_text(encoding="utf-8")
    assert "check_policy.py" in script and "--plugin" in script
    manifest = json.loads((plugin / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "encorelab" and manifest["version"] == __version__


def test_plugin_readme_states_what_windows_needs(plugin):
    readme = (plugin / "README.md").read_text(encoding="utf-8")
    assert "Git Bash" in readme and "PowerShell" in readme and "encorelab.cmd" in readme
    assert "encorelab hook policy" in readme                                  # la salida para Windows sin Git Bash
    assert "\u2014" not in readme                                             # sin rayas


# Los lanzadores de sh se ejecutan de verdad donde hay un sh de POSIX. El intérprete es el de la suite, nunca el
# `python3` que aparezca primero en el PATH: se pone delante una carpeta con lanzadores de mentira.
posix_sh = pytest.mark.skipif(os.name != "posix" or shutil.which("sh") is None or shutil.which("cat") is None,
                              reason="necesita sh y cat de POSIX")
STORE_ALIAS = '#!/bin/sh\necho "Python was not found" >&2\nexit 49\n'           # el acceso directo de la Tienda de Windows


def _fake_bin(folder, **commands):
    """Carpeta con comandos de mentira: ``real`` llama al intérprete de la suite, otro texto es el script tal cual."""
    folder.mkdir()
    for name, body in commands.items():
        if body == "real":                       # `py -3 ...` llega con un `-3` que python no entiende
            body = f'#!/bin/sh\n[ "$1" = "-3" ] && shift\nexec "{sys.executable}" "$@"\n'
        (folder / name).write_bytes(body.encode("utf-8"))
        (folder / name).chmod(0o755)
    return folder


def _sh(script, fake, payload=None, args=(), only_fake=False, **env_extra):
    drop = {"CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN", "PYTHONPATH", "OS"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    tools = os.pathsep.join(dict.fromkeys(os.path.dirname(shutil.which(t)) for t in ("sh", "cat")))
    env["PATH"] = str(fake) + os.pathsep + (tools if only_fake else env.get("PATH", tools))
    env.update(env_extra)
    return subprocess.run([shutil.which("sh"), str(script), *args], input=json.dumps(payload) if payload else "",
                          capture_output=True, text=True, encoding="utf-8", env=env)


@posix_sh
def test_plugin_sh_launchers_run_the_kernel_and_the_hook(plugin, tmp_path):
    fake = _fake_bin(tmp_path / "bin", python3="real")
    out = _sh(plugin / "bin" / "encorelab", fake, args=("--version",))
    assert out.returncode == 0 and __version__ in out.stdout, out.stderr
    project = _project(tmp_path / "proyecto")
    bare = tmp_path / "otro"
    bare.mkdir()
    write = {"tool_name": "Write", "tool_input": {"file_path": "src/a.js"}}
    out = _sh(plugin / "scripts" / "policy-hook.sh", fake, write, CLAUDE_PROJECT_DIR=str(project))
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    out = _sh(plugin / "scripts" / "policy-hook.sh", fake, write, CLAUDE_PROJECT_DIR=str(bare))
    assert out.returncode == 0 and out.stdout == "", out.stderr               # fuera de EncoreLab no dice nada


@posix_sh
def test_plugin_sh_launchers_skip_the_windows_store_alias(plugin, tmp_path):
    # Windows clásico visto desde Git Bash: `python` responde, `python3` es el acceso directo de la Tienda
    fake = _fake_bin(tmp_path / "bin", python="real", python3=STORE_ALIAS)
    project = _project(tmp_path / "proyecto")
    write = {"tool_name": "Write", "tool_input": {"file_path": "src/a.js"}}
    out = _sh(plugin / "scripts" / "policy-hook.sh", fake, write, only_fake=True, OS="Windows_NT",
              CLAUDE_PROJECT_DIR=str(project))
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    out = _sh(plugin / "bin" / "encorelab", fake, args=("--version",), only_fake=True, OS="Windows_NT")
    assert out.returncode == 0 and __version__ in out.stdout, out.stderr
    # solo el lanzador `py` de python.org
    only_py = _fake_bin(tmp_path / "bin2", python=STORE_ALIAS, python3=STORE_ALIAS, py="real")
    out = _sh(plugin / "bin" / "encorelab", only_py, args=("--version",), only_fake=True, OS="Windows_NT")
    assert out.returncode == 0 and __version__ in out.stdout, out.stderr


@posix_sh
def test_plugin_hook_without_python_fails_closed_only_in_encorelab_projects(plugin, tmp_path):
    fake = _fake_bin(tmp_path / "bin", python=STORE_ALIAS, python3=STORE_ALIAS, py=STORE_ALIAS)
    project = _project(tmp_path / "proyecto")
    bare = tmp_path / "otro"
    bare.mkdir()
    hook = plugin / "scripts" / "policy-hook.sh"
    write = {"tool_name": "Write", "tool_input": {"file_path": "src/a.js", "content": '"tool_name":"AskUserQuestion"'}}
    out = _sh(hook, fake, write, only_fake=True, OS="Windows_NT", CLAUDE_PROJECT_DIR=str(project))
    assert out.returncode == 2 and out.stdout == "" and "Python 3.9" in out.stderr    # código 2: Claude Code bloquea
    ask = {"tool_name": "AskUserQuestion", "tool_input": {"questions": []}}
    out = _sh(hook, fake, ask, only_fake=True, OS="Windows_NT", CLAUDE_PROJECT_DIR=str(project))
    assert out.returncode == 0 and out.stdout == ""                           # ante la duda no se bloquean preguntas
    out = _sh(hook, fake, write, only_fake=True, OS="Windows_NT", CLAUDE_PROJECT_DIR=str(bare))
    assert out.returncode == 0 and out.stdout == ""
    out = _sh(plugin / "bin" / "encorelab", fake, args=("--version",), only_fake=True, OS="Windows_NT")
    assert out.returncode == 127 and "Python 3.9" in out.stderr


# Estas dos solo corren en Windows. Se escribieron sin un Windows a mano: si fallan ahí, o el lanzador tiene un
# defecto real o la prueba supone algo del equipo que no se cumple (por ejemplo, que `python` responda en el PATH).
@pytest.mark.skipif(sys.platform != "win32", reason="cmd solo existe en Windows")
def test_plugin_cmd_launcher_runs_the_kernel_on_windows(plugin):
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    out = subprocess.run(["cmd", "/d", "/c", str(plugin / "bin" / "encorelab.cmd"), "--version"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, out.stderr
    assert __version__ in out.stdout


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("sh") is None, reason="necesita Git Bash en Windows")
def test_plugin_hook_runs_under_git_bash_on_windows(plugin, tmp_path):
    project = _project(tmp_path / "proyecto")
    drop = {"CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN", "PYTHONPATH"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    env["CLAUDE_PROJECT_DIR"] = str(project)
    payload = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(project / "src" / "a.js")}})
    out = subprocess.run([shutil.which("sh"), (plugin / "scripts" / "policy-hook.sh").as_posix()], input=payload,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
