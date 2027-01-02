"""1.5: los instaladores de una línea, install.sh (macOS y Linux) e install.ps1 (Windows).

install.sh se ejecuta de verdad, con sh y con dash, como archivo y por tubería (la forma documentada), pero en un
mundo cerrado: el PATH solo tiene enlaces a las pocas herramientas del sistema que hacen falta y programas de
mentira (pipx, uv, curl, wget, encorelab). Así ninguna prueba puede llegar a un pipx, uv, curl o wget reales, ni a
la red, ni a la carpeta real de quien corre la suite. install.ps1 no se puede ejecutar fuera de Windows: aquí solo
se revisa su texto, y la integración continua lo corre de verdad.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="install.sh es el instalador de macOS y Linux")

REPO = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO / "install.sh"
INSTALL_PS1 = REPO / "install.ps1"

# Lo único del sistema que ven el instalador y los programas de mentira. Nada de pipx, uv, curl ni wget; tampoco
# `id`, que es de mentira para que la suite dé lo mismo cuando la corre root (un contenedor). `ps` solo hace falta
# para una prueba y hay sistemas mínimos que no lo traen. `tr` lo usa el instalador solo cuando hay un idioma que leer.
SYSTEM_TOOLS = ("uname", "grep", "cat", "mkdir", "ln", "touch", "tr")
OPTIONAL_TOOLS = ("ps",)
SYSTEM_PATH = os.pathsep.join(("/usr/bin", "/bin", "/usr/sbin", "/sbin"))
NEVER_REAL = ("pipx", "uv", "curl", "wget", "encorelab")
SHELL_NAMES = {"bash", "fish", "sh", "xonsh", "zsh"}        # los nombres que userpath (pipx) toma por una shell

NEW_TERMINAL = "Abre una terminal nueva para que el comando encorelab quede disponible."
CLOSING = "En Claude Code y Gemini CLI escribe /encorelab; en Codex, $encorelab."
UV_URL = "https://astral.sh/uv/install.sh"


def _write(path, text, mode=None):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:     # Path.write_text(newline=) no existe en Python 3.9
        fh.write(text)
    if mode is not None:
        os.chmod(path, mode)


def _read(path):
    return Path(path).read_text(encoding="utf-8")


# Los programas de mentira se escriben una sola vez por sesión y cada prueba los enlaza: en macOS la primera
# ejecución de un archivo nuevo tarda unos 200 ms (lo revisa el sistema) y con cientos de copias la suite se
# iría a minutos. Por eso no llevan rutas dentro: leen del entorno dónde anotar (FAKE_LOG) y dónde está el
# estado que les pone cada prueba (FAKE_STATE). El entorno les llega a través del instalador.
_PRELUDE = """#!/bin/sh
log() { printf '%s' "$1" >> "$FAKE_LOG"; shift; for a in "$@"; do printf '\\t%s' "$a" >> "$FAKE_LOG"; done; printf '\\n' >> "$FAKE_LOG"; }
rc() { if [ -f "$FAKE_STATE/$1" ]; then cat "$FAKE_STATE/$1"; else echo 0; fi; }
# Lo que «instalan» pipx y uv: un enlace al encorelab que el índice entrega hoy (nuevo, viejo o roto).
put() { mkdir -p "$1" && ln -sf "$FAKE_STUBS/encorelab-$(cat "$FAKE_STATE/paquete")" "$1/encorelab"; }
"""

_ENCORELAB = _PRELUDE + """log 'encorelab-@VER@' "$@"
case "${1:-}" in
  --version) echo 'encorelab @VER@'; exit 0 ;;
  setup)
    @SETUP@
    ;;
esac
exit 0
"""
# `setup` anota con qué idioma lo llamaron: el instalador se lo pasa en la variable ENCORELAB_LANG, nunca con --lang.
_WITH_SETUP = ('[ "${2:-}" = "--help" ] && exit 0; '
               'printf \'%s\' "${ENCORELAB_LANG-sin variable}" > "$FAKE_STATE/idioma_en_setup"; exit "$(rc setup_rc)"')
_WITHOUT_SETUP = "echo \"encorelab: error: argument cmd: invalid choice: 'setup'\" >&2; exit 2"

# pipx de mentira. Como el real: `install` sin --force no toca lo ya instalado y sale bien; `list --short` y
# `environment` no existen en un pipx antiguo; `ensurepath` anota quién es su proceso padre.
_PIPX = _PRELUDE + """log pipx "$@"
dest="${PIPX_BIN_DIR:-$HOME/.local/bin}"
case "${1:-}" in
  list)
    if [ -f "$FAKE_STATE/pipx_antiguo" ]; then echo "pipx: error: unrecognized arguments: --short" >&2; exit 2; fi
    if [ -f "$FAKE_STATE/pipx_list" ]; then cat "$FAKE_STATE/pipx_list"; fi
    exit 0 ;;
  environment)
    if [ -f "$FAKE_STATE/pipx_antiguo" ]; then echo "pipx: error: invalid choice: 'environment'" >&2; exit 2; fi
    echo "$dest"; exit 0 ;;
  install)
    r="$(rc pipx_install_rc)"; [ "$r" = "0" ] || exit "$r"
    if [ "${2:-}" != "--force" ] && [ -e "$dest/encorelab" ]; then
      echo "'encorelab' already seems to be installed. Not modifying existing installation."; exit 0
    fi
    [ -f "$FAKE_STATE/pipx_no_instala" ] || put "$dest"
    exit 0 ;;
  upgrade|reinstall)
    r="$(rc "pipx_${1}_rc")"; [ "$r" = "0" ] || exit "$r"
    [ -f "$FAKE_STATE/pipx_no_instala" ] || put "$dest"
    exit 0 ;;
  ensurepath)
    ps -o args= "$PPID" > "$FAKE_STATE/padre_de_pipx" 2>/dev/null
    exit "$(rc pipx_ensurepath_rc)" ;;
esac
exit 0
"""

_UV = _PRELUDE + """log uv "$@"
case "${1:-} ${2:-}" in
  "tool list") if [ -f "$FAKE_STATE/uv_list" ]; then cat "$FAKE_STATE/uv_list"; fi; exit 0 ;;
  "tool install")
    r="$(rc uv_install_rc)"; [ "$r" = "0" ] || exit "$r"
    put "$HOME/.local/bin"; exit 0 ;;
  "tool dir") echo "$HOME/.local/bin"; exit 0 ;;
  "tool update-shell") exit "$(rc uv_update_shell_rc)" ;;
esac
exit 0
"""

# curl y wget de mentira: escriben lo que haya en el archivo de estado (el «instalador de uv») y salen con el código pedido.
_DOWNLOADER = _PRELUDE + """log @NAME@ "$@"
if [ -f "$FAKE_STATE/descarga" ]; then cat "$FAKE_STATE/descarga"; fi
exit "$(rc descarga_rc)"
"""

# El «instalador de uv» que entrega curl por defecto: deja uv en la carpeta de usuario, como el de verdad.
_UV_INSTALLER = ('mkdir -p "$HOME/.local/bin" && ln -sf "$FAKE_STUBS/uv" "$HOME/.local/bin/uv" '
                 "&& echo 'uv instalado (de mentira)'\n")

_STUBS = {
    "encorelab-nuevo": _ENCORELAB.replace("@VER@", "1.5.0").replace("@SETUP@", _WITH_SETUP),
    "encorelab-viejo": _ENCORELAB.replace("@VER@", "1.4.0").replace("@SETUP@", _WITHOUT_SETUP),     # sin `setup`, como la 1.4
    "encorelab-roto": "#!/no/existe/python\n",                 # el Python de su entorno ya no existe
    "pipx": _PIPX,
    "uv": _UV,
    "curl": _DOWNLOADER.replace("@NAME@", "curl"),
    "wget": _DOWNLOADER.replace("@NAME@", "wget"),
    "id-persona": '#!/bin/sh\n[ "${1:-}" = "-u" ] && echo 501\nexit 0\n',
    "id-root": '#!/bin/sh\n[ "${1:-}" = "-u" ] && echo 0\nexit 0\n',
    "uname-windows": "#!/bin/sh\necho MINGW64_NT-10.0-26100\n",
    "uname-otro": "#!/bin/sh\necho FreeBSD\n",
}


@pytest.fixture(scope="session")
def stubs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("programas-de-mentira")
    for name, text in _STUBS.items():
        _write(folder / name, text, 0o755)
    return folder


class World:
    """Una máquina de mentira: carpeta de usuario vacía, PATH cerrado y programas falsos que anotan cada llamada."""

    def __init__(self, root, stubs, shell, mode):
        self.root, self.stubs, self.shell, self.mode = Path(root), Path(stubs), shell, mode
        self.bin = self.root / "bin"                    # lo que «tiene instalado» la persona: va primero en el PATH
        self.sys = self.root / "sys"                    # enlaces a las herramientas del sistema
        self.home = self.root / "home"
        self.state = self.root / "estado"               # lo que cada prueba les pide a los programas de mentira
        self.log = self.root / "llamadas.log"
        self.user_bin = self.home / ".local" / "bin"
        for d in (self.bin, self.sys, self.home, self.state):
            d.mkdir(parents=True)
        os.symlink(shell, self.sys / "sh")              # el `sh` que encuentra el instalador es la shell que se prueba
        for name in SYSTEM_TOOLS + OPTIONAL_TOOLS:
            real = shutil.which(name, path=SYSTEM_PATH)
            if real:
                os.symlink(real, self.sys / name)
            elif name in SYSTEM_TOOLS:
                pytest.skip(f"falta {name} en el sistema")
        self.have("id-persona")
        self.package("nuevo")
        self.set("descarga", _UV_INSTALLER)

    def have(self, *names):
        """Pone programas en el PATH de la persona: pipx, uv, curl, wget, encorelab-viejo, id-root, uname-windows..."""
        for name in names:
            link = self.bin / name.split("-")[0]
            if link.is_symlink():
                link.unlink()
            os.symlink(self.stubs / name, link)
        return self

    def set(self, name, value=""):
        _write(self.state / name, str(value))

    def package(self, which):
        """Qué entrega el «índice» cuando pipx o uv instalan: nuevo (1.5.0), viejo (1.4.0, sin setup) o roto."""
        self.set("paquete", which)

    def installed(self, which, where=None):
        """Deja un encorelab ya instalado en la carpeta de usuario (o en otra)."""
        where = Path(where) if where else self.user_bin
        where.mkdir(parents=True, exist_ok=True)
        if (where / "encorelab").is_symlink():
            (where / "encorelab").unlink()
        os.symlink(self.stubs / f"encorelab-{which}", where / "encorelab")

    def environ(self, env=None, on_path=True, path=None):
        """El entorno cerrado con que corre el instalador: nada de quien lanza la suite llega hasta él."""
        for name in (self.log, self.state / "idioma_en_setup"):
            if name.exists():
                name.unlink()
        if path is None:
            path = [self.bin, self.sys] + ([self.user_bin] if on_path else [])
        full = {"PATH": os.pathsep.join(str(p) for p in path), "HOME": str(self.home), "NO_COLOR": "1", "SHELL": "/bin/zsh",
                "FAKE_LOG": str(self.log), "FAKE_STATE": str(self.state), "FAKE_STUBS": str(self.stubs)}
        full.update(env or {})
        return full

    def command(self, args=(), script=INSTALL_SH):
        """Cómo se lanza el instalador: (argv, lo que le llega por la entrada). `args` son opciones como --lang pt."""
        if self.mode == "archivo":
            return ["sh", str(script), *args], None
        # Por tubería, como `curl ... | sh`: el proceso se llama `sh` a secas y lee el instalador de su entrada.
        return ["sh"] + (["-s", "--", *args] if args else []), _read(script)

    def run(self, env=None, on_path=True, path=None, args=(), script=INSTALL_SH):
        """Corre install.sh. `on_path`: si ~/.local/bin ya estaba en el PATH con el que empieza la persona."""
        full = self.environ(env, on_path, path)
        argv, piped = self.command(args, script)
        if piped is None:
            return subprocess.run(argv, executable=str(self.sys / "sh"), env=full, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, encoding="utf-8", timeout=120)
        return subprocess.run(argv, executable=str(self.sys / "sh"), env=full, input=piped,
                              capture_output=True, text=True, encoding="utf-8", timeout=120)

    def setup_lang(self):
        """El idioma que recibió `encorelab setup` en ENCORELAB_LANG: None si no se llamó, «sin variable» si no venía."""
        noted = self.state / "idioma_en_setup"
        return _read(noted) if noted.exists() else None

    def argv(self):
        if not self.log.exists():
            return []
        return [line.split("\t") for line in _read(self.log).splitlines()]

    def calls(self):
        return [" ".join(a) for a in self.argv()]


_DASH = shutil.which("dash", path=SYSTEM_PATH)


def _combos(*pairs):
    out = []
    for shell, mode in pairs:
        marks = [pytest.mark.skipif(not _DASH, reason="dash no está instalado")] if shell == "dash" else []
        out.append(pytest.param(("/bin/sh" if shell == "sh" else _DASH or "dash", mode), id=f"{shell}-{mode}", marks=marks))
    return out


@pytest.fixture(params=_combos(("sh", "tuberia"), ("dash", "archivo")))
def world(request, stubs, tmp_path):
    """Cada escenario, con las dos shells y de las dos maneras: sh por tubería (lo documentado) y dash como archivo."""
    return World(tmp_path / "mundo", stubs, *request.param)


@pytest.fixture(params=_combos(("sh", "archivo"), ("sh", "tuberia"), ("dash", "archivo"), ("dash", "tuberia")))
def every_world(request, stubs, tmp_path):
    """Los caminos principales, con todas las combinaciones de shell y manera de correrlo."""
    return World(tmp_path / "mundo", stubs, *request.param)


def _ok(r):
    assert r.returncode == 0, r.stdout + r.stderr
    return r


def _fails(r, *texts):
    assert r.returncode == 1, r.stdout + r.stderr
    for text in texts:
        assert text in r.stderr, r.stderr
    return r


# ---------------------------------------------------------------- el mundo cerrado
def test_the_test_world_cannot_reach_real_tools_or_the_network(world):
    for folder in (world.bin, world.sys):
        for name in NEVER_REAL:
            assert not (folder / name).exists()
    assert {p.name for p in world.sys.iterdir()} <= set(SYSTEM_TOOLS + OPTIONAL_TOOLS + ("sh",))
    assert [p.name for p in world.bin.iterdir()] == ["id"] and os.path.realpath(world.bin / "id").startswith(str(world.stubs))
    r = world.run()                                   # sin pipx, sin uv y sin con qué descargar: no hay nada que hacer
    _fails(r, "Necesito curl o wget")
    assert world.calls() == []


# ---------------------------------------------------------------- pipx
def test_pipx_fresh_install_then_setup(every_world):
    world = every_world
    world.have("pipx")
    r = _ok(world.run())
    calls = world.calls()
    assert "pipx install encorelab" in calls and "encorelab-1.5.0 setup" in calls
    # Tras instalar, la puesta al día de siempre: no cambia nada recién instalado y rescata un pipx que no detecta.
    assert calls.index("pipx install encorelab") < calls.index("pipx upgrade encorelab") < calls.index("encorelab-1.5.0 setup")
    assert "pipx reinstall encorelab" not in calls and "pipx ensurepath" not in calls
    assert "Instalando encorelab con pipx" in r.stdout and "Listo." in r.stdout
    assert f"encorelab 1.5.0 en {world.user_bin}/encorelab" in r.stdout
    assert NEW_TERMINAL not in r.stdout                                  # la carpeta ya estaba en el PATH
    assert "Despues entra a la carpeta de tu proyecto y abre tu asistente." in r.stdout and CLOSING in r.stdout
    assert "Para revisar la instalacion cuando quieras: encorelab doctor" in r.stdout
    assert r.stderr == ""


def test_pipx_detected_upgrades_and_falls_back_to_reinstall(world):
    world.have("pipx")
    world.installed("viejo")
    world.set("pipx_list", "encorelab 1.4.0\n")
    r = _ok(world.run())
    calls = world.calls()
    assert "EncoreLab ya estaba instalado con pipx: lo actualizo" in r.stdout
    assert "pipx upgrade encorelab" in calls and "pipx install encorelab" not in calls
    assert "pipx reinstall encorelab" not in calls
    assert "encorelab-1.5.0 setup" in calls and "encorelab 1.5.0 en" in r.stdout

    world.installed("viejo")                          # el entorno está roto: upgrade falla y reinstall lo rehace
    world.set("pipx_upgrade_rc", 1)
    r = _ok(world.run())
    calls = world.calls()
    assert calls.index("pipx upgrade encorelab") < calls.index("pipx reinstall encorelab") < calls.index("encorelab-1.5.0 setup")
    assert "pipx upgrade fallo: reinstalo encorelab." in r.stderr

    world.set("pipx_reinstall_rc", 1)                 # ni lo uno ni lo otro: se dice y se sale con error
    r = _fails(world.run(), "pipx no pudo actualizar encorelab.", "ENCORELAB_INSTALLER=uv")
    assert not any(c.startswith("encorelab-") for c in world.calls())


def test_pipx_that_cannot_list_still_ends_up_with_the_new_version(world):
    """pipx 1.0 no tiene `list --short` ni `environment`, y con un entorno roto pipx no lista el paquete: en los dos
    casos `pipx install` no hace nada y sale bien. El instalador no puede quedarse con la versión vieja."""
    world.have("pipx")
    world.set("pipx_antiguo")
    world.installed("viejo")
    r = _ok(world.run())
    calls = world.calls()
    assert "Instalando encorelab con pipx" in r.stdout
    assert calls.index("pipx install encorelab") < calls.index("pipx upgrade encorelab")
    assert "encorelab-1.5.0 setup" in calls and "encorelab-1.4.0 setup" not in calls
    assert "encorelab 1.5.0 en" in r.stdout

    world.installed("viejo")                          # además el entorno está roto: reinstall
    world.set("pipx_upgrade_rc", 1)
    _ok(world.run())
    calls = world.calls()
    assert "pipx reinstall encorelab" in calls and "encorelab-1.5.0 setup" in calls


def test_pipx_in_its_own_bin_folder_is_found_there(world):
    world.have("pipx")
    own = world.root / "pipx bin"
    r = _ok(world.run(env={"PIPX_BIN_DIR": str(own)}))
    assert (own / "encorelab").is_file()
    assert f"encorelab 1.5.0 en {own}/encorelab" in r.stdout
    assert NEW_TERMINAL in r.stdout and "pipx ensurepath" in world.calls()
    assert f'(en esta: "{own}/encorelab" doctor)' in r.stdout          # con comillas, por el espacio de la ruta

    world.set("pipx_antiguo")                         # un pipx sin `environment`: vale la variable PIPX_BIN_DIR
    r = _ok(world.run(env={"PIPX_BIN_DIR": str(own)}))
    assert f"encorelab 1.5.0 en {own}/encorelab" in r.stdout


# ---------------------------------------------------------------- uv
def test_uv_installs_and_updates_with_the_same_command(every_world):
    world = every_world
    world.have("uv")
    r = _ok(world.run())
    calls = world.calls()
    assert "Instalando encorelab con uv" in r.stdout
    assert "uv tool install --upgrade encorelab" in calls and "encorelab-1.5.0 setup" in calls
    assert not any(c.startswith(("uv tool upgrade", "curl", "wget")) for c in calls)
    assert NEW_TERMINAL not in r.stdout

    world.set("uv_list", "encorelab v1.4.0\n- encorelab\n")      # ya instalado, quizá con una versión fijada antes
    r = _ok(world.run())
    calls = world.calls()
    assert "EncoreLab ya estaba instalado con uv: lo actualizo" in r.stdout
    assert "uv tool install --upgrade encorelab" in calls           # `uv tool upgrade` respetaría la versión fijada
    assert not any(c.startswith("uv tool upgrade") for c in calls)

    world.set("uv_install_rc", 2)
    r = _fails(world.run(), "uv no pudo instalar ni actualizar encorelab.")
    assert not any(c.startswith("encorelab-") for c in world.calls())


@pytest.mark.parametrize("tool, expected", [
    ("pipx", ["pipx", "install", "--force", "encorelab==1.5.0"]),
    ("uv", ["uv", "tool", "install", "--force", "encorelab==1.5.0"]),
])
def test_pinned_version_forces_that_version(world, tool, expected):
    world.have(tool)
    r = _ok(world.run(env={"ENCORELAB_VERSION": "1.5.0"}))
    assert expected in world.argv()
    assert f"Instalando encorelab==1.5.0 con {tool}" in r.stdout
    assert not any(c.startswith(("pipx upgrade", "pipx reinstall", "uv tool install --upgrade")) for c in world.calls())


@pytest.mark.parametrize("tool", ["pipx", "uv"])
def test_source_with_spaces_is_one_argument(world, tool):
    world.have(tool)
    wheel = world.root / "mis descargas" / "encorelab-1.5.0-py3-none-any.whl"
    wheel.parent.mkdir()
    wheel.write_bytes(b"")
    r = _ok(world.run(env={"ENCORELAB_SOURCE": str(wheel), "ENCORELAB_VERSION": "9.9.9"}))    # la ruta manda
    install = [a for a in world.argv() if a[0] == tool and "install" in a]
    assert install == [([tool] if tool == "pipx" else [tool, "tool"]) + ["install", "--force", str(wheel)]]
    assert f"Instalando {wheel} con {tool}" in r.stdout


def test_both_tools_present_uses_the_one_that_already_has_it(world):
    world.have("pipx", "uv")
    world.set("uv_list", "encorelab v1.4.0\n- encorelab\n")
    _ok(world.run())
    calls = world.calls()
    assert "uv tool install --upgrade encorelab" in calls
    assert not any(c.startswith(("pipx install", "pipx upgrade")) for c in calls)

    world.set("pipx_list", "encorelab 1.4.0\n")                    # en los dos: gana pipx
    _ok(world.run())
    calls = world.calls()
    assert "pipx upgrade encorelab" in calls and not any(c.startswith("uv tool install") for c in calls)

    (world.state / "pipx_list").unlink()                           # en ninguno: pipx, que ya está
    (world.state / "uv_list").unlink()
    (world.user_bin / "encorelab").unlink()
    _ok(world.run())
    assert "pipx install encorelab" in world.calls()


def test_installer_choice_is_validated(world):
    world.have("pipx", "uv")
    r = _fails(world.run(env={"ENCORELAB_INSTALLER": "conda"}), "ENCORELAB_INSTALLER debe ser pipx o uv (recibi: conda).")
    assert world.calls() == []
    _ok(world.run(env={"ENCORELAB_INSTALLER": "uv"}))             # se respeta aunque haya pipx
    calls = world.calls()
    assert "uv tool install --upgrade encorelab" in calls and not any(c.startswith("pipx") for c in calls)

    (world.bin / "pipx").unlink()
    r = _fails(world.run(env={"ENCORELAB_INSTALLER": "pipx"}), "Pediste ENCORELAB_INSTALLER=pipx pero no encuentro pipx.")
    assert world.calls() == []


# ---------------------------------------------------------------- sin pipx ni uv: se instala uv
def test_uv_is_bootstrapped_and_a_new_terminal_is_requested(every_world):
    world = every_world
    world.have("curl")
    r = _ok(world.run())                              # ~/.local/bin ya estaba en el PATH: aun así, terminal nueva
    calls = world.calls()
    assert ["curl", "-LsSf", UV_URL] in world.argv()
    assert calls.index(f"curl -LsSf {UV_URL}") < calls.index("uv tool install --upgrade encorelab") < calls.index("encorelab-1.5.0 setup")
    assert "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin sudo)" in r.stdout
    assert "uv instalado (de mentira)" in r.stdout and (world.user_bin / "uv").is_file()
    assert NEW_TERMINAL in r.stdout and "Listo." in r.stdout


def test_bootstrap_when_the_user_folder_was_not_on_path(every_world):
    world = every_world
    world.have("curl")
    r = _ok(world.run(on_path=False))
    calls = world.calls()
    assert "uv tool update-shell" in calls and "encorelab-1.5.0 setup" in calls
    assert "Agregando la carpeta de EncoreLab al PATH de tu terminal" in r.stdout and NEW_TERMINAL in r.stdout
    assert f'export PATH="{world.user_bin}:$PATH"' in r.stdout and "~/.zshrc" in r.stdout
    assert f"Para revisar la instalacion, en la terminal nueva: encorelab doctor (en esta: {world.user_bin}/encorelab doctor)" in r.stdout

    # Otra vez en la misma terminal: uv ya está en la carpeta de usuario. No se descarga de nuevo ni se dice que falta.
    r = _ok(world.run(on_path=False))
    calls = world.calls()
    assert not any(c.startswith("curl") for c in calls) and "No encuentro" not in r.stdout
    assert f"Uso el uv que ya tienes en {world.user_bin}" in r.stdout
    assert "uv tool install --upgrade encorelab" in calls and NEW_TERMINAL in r.stdout


def test_bootstrap_finds_uv_when_xdg_data_home_is_a_link(every_world):
    # uv deja su comando en "$XDG_DATA_HOME/../bin", y el sistema resuelve ese ".." después de seguir el enlace.
    world = every_world
    world.have("curl")
    real = world.root / "disco" / "datos" / "share"
    real.mkdir(parents=True)
    (world.home / ".local").mkdir(parents=True, exist_ok=True)
    os.symlink(real, world.home / ".local" / "share")
    world.set("descarga", 'mkdir -p "$XDG_DATA_HOME/../bin" && ln -sf "$FAKE_STUBS/uv" "$XDG_DATA_HOME/../bin/uv" '
                          "&& echo 'uv instalado (de mentira)'\n")
    env = {"XDG_DATA_HOME": str(world.home / ".local" / "share")}
    r = _ok(world.run(env=env))
    assert (real.parent / "bin" / "uv").exists() and not (world.user_bin / "uv").exists()   # quedó en la carpeta real
    assert "no encuentro uv" not in r.stderr and "uv tool install --upgrade encorelab" in world.calls()
    r = _ok(world.run(env=env))                       # y al repetir lo encuentra ahí, sin descargarlo otra vez
    assert not any(c.startswith("curl") for c in world.calls())
    assert f"Uso el uv que ya tienes en {os.path.realpath(real.parent / 'bin')}" in r.stdout


def test_bootstrap_with_wget_and_the_message_when_pipx_exists(world):
    world.have("wget")
    r = _ok(world.run())
    assert ["wget", "-qO-", UV_URL] in world.argv() and "uv tool install --upgrade encorelab" in world.calls()
    assert NEW_TERMINAL in r.stdout

    (world.user_bin / "uv").unlink()
    world.have("pipx")                                # se pidió uv aunque hay pipx: el aviso no dice que falta pipx
    r = _ok(world.run(env={"ENCORELAB_INSTALLER": "uv"}))
    assert "No encuentro uv: lo instalo en tu carpeta de usuario (sin sudo)" in r.stdout
    assert "No encuentro pipx ni uv" not in r.stdout
    assert not any(c.startswith("pipx") for c in world.calls())


def test_failed_download_runs_nothing_and_says_why(every_world):
    world = every_world
    world.have("curl")
    world.set("descarga", 'touch "$HOME/NO-DEBIA-EJECUTARSE"\n')    # llegó un trozo y la descarga falló
    world.set("descarga_rc", 18)
    r = _fails(world.run(), f"No pude descargar el instalador de uv ({UV_URL}).", "Revisa tu conexion o el proxy",
               "instala pipx o uv a mano")
    assert world.calls() == [f"curl -LsSf {UV_URL}"]
    assert not (world.home / "NO-DEBIA-EJECUTARSE").exists()
    assert "Listo." not in r.stdout and "terminal nueva" not in r.stdout + r.stderr

    world.set("descarga", "")                         # la descarga «sale bien» pero llega vacía (un proxy)
    world.set("descarga_rc", 0)
    _fails(world.run(), "No pude descargar el instalador de uv")
    assert world.calls() == [f"curl -LsSf {UV_URL}"]


def test_uv_installer_that_fails_or_installs_nothing(world):
    world.have("curl")
    world.set("descarga", "echo 'no hay espacio en disco' >&2; exit 1\n")
    r = _fails(world.run(), "El instalador de uv fallo.", "instala pipx")
    assert "no hay espacio en disco" in r.stderr and world.calls() == [f"curl -LsSf {UV_URL}"]

    world.set("descarga", "echo 'instalado en otra parte'\n")
    r = _fails(world.run(), f"El instalador de uv termino pero no encuentro uv en {world.user_bin}.")
    assert "Abre una terminal nueva y vuelve a correr" not in r.stderr          # eso mandaba a la persona a un bucle


def test_dry_run_changes_nothing(world):
    r = _ok(world.run(env={"ENCORELAB_DRY_RUN": "1"}))             # ni siquiera hace falta curl
    assert world.calls() == []
    assert f"(simulacion) descargar {UV_URL} y ejecutarlo con sh" in r.stdout
    assert "(simulacion) uv tool install --upgrade encorelab" in r.stdout
    assert "(simulacion) encorelab setup" in r.stdout and "Simulacion terminada: no se cambio nada." in r.stdout
    assert "Listo." not in r.stdout and not world.user_bin.exists()

    world.have("pipx", "curl")
    world.set("pipx_list", "encorelab 1.4.0\n")
    r = _ok(world.run(env={"ENCORELAB_DRY_RUN": "1"}))
    assert all(c == "pipx list --short" for c in world.calls()) and world.calls()
    assert "EncoreLab ya estaba instalado con pipx: lo actualizo" in r.stdout
    assert "(simulacion) pipx upgrade encorelab" in r.stdout and "reinstall" not in r.stdout


# ---------------------------------------------------------------- cuál encorelab se usa
def test_an_older_encorelab_first_on_path_is_not_the_one_used(every_world):
    world = every_world
    world.have("pipx", "encorelab-viejo")             # como el de un entorno virtual activo o un pip --user
    r = _ok(world.run())
    calls = world.calls()
    assert "encorelab-1.5.0 setup" in calls and "encorelab-1.4.0 setup" not in calls
    assert f"encorelab 1.5.0 en {world.user_bin}/encorelab" in r.stdout
    assert f"Hay otro encorelab antes en tu PATH: {world.bin}/encorelab (encorelab 1.4.0)." in r.stderr
    assert "pip uninstall encorelab" in r.stderr and f"pon {world.user_bin} antes en tu PATH" in r.stderr
    assert NEW_TERMINAL not in r.stdout                                  # la carpeta sí estaba en el PATH
    assert f"Para revisar la instalacion: {world.user_bin}/encorelab doctor" in r.stdout    # `encorelab` a secas sería el viejo

    world.set("setup_rc", 3)                          # y si setup falla, el consejo nombra el binario por su ruta
    r = _fails(world.run(), "encorelab setup no dejo todo en su lugar")
    assert f"Para revisar la instalacion: {world.user_bin}/encorelab doctor" in r.stdout
    assert f"{world.user_bin}/encorelab setup --force" in r.stdout


@pytest.mark.parametrize("tool", ["pipx", "uv"])
def test_installed_version_without_setup_stops_with_the_real_cause(world, tool):
    world.have(tool)
    world.package("viejo")                            # el índice todavía entrega la versión anterior
    world.set("pipx_list", "encorelab 1.4.0\n")       # y la herramienta dice haber instalado esa misma
    world.set("uv_list", "encorelab v1.4.0\n- encorelab\n")
    r = _fails(world.run(), f"Quedo instalado encorelab 1.4.0 ({world.user_bin}/encorelab)",
               "este instalador necesita la 1.5 o superior", "PyPI todavia este entregando la version anterior",
               "vuelve a intentarlo mas tarde", "ENCORELAB_VERSION=1.5.1")
    calls = world.calls()
    assert "encorelab-1.4.0 setup --help" in calls and "encorelab-1.4.0 setup" not in calls
    assert "invalid choice" not in r.stderr and "doctor" not in r.stderr and "tapa al nuevo" not in r.stderr
    assert "Listo." not in r.stdout

    r = _fails(world.run(env={"ENCORELAB_VERSION": "1.4.0"}), "que no tiene el comando setup", "ENCORELAB_NO_SETUP=1")
    assert "PyPI" not in r.stderr                     # la persona pidió esa versión: no es cosa del índice

    r = _ok(world.run(env={"ENCORELAB_VERSION": "1.4.0", "ENCORELAB_NO_SETUP": "1"}))
    assert not any(c.startswith("encorelab-1.4.0 setup") for c in world.calls())
    assert "Falta un paso: corre encorelab setup para que /encorelab aparezca en tu asistente." in r.stdout


def test_a_command_that_does_not_answer_is_reported(world):
    world.have("pipx")
    world.package("roto")                             # el Python de ese entorno ya no existe
    r = _fails(world.run(), f"El comando recien instalado no responde: {world.user_bin}/encorelab.", "ENCORELAB_INSTALLER=uv")
    assert "Listo." not in r.stdout


# ---------------------------------------------------------------- el PATH con el que empezó la persona
def test_folder_not_on_the_starting_path_asks_for_a_new_terminal(every_world):
    world = every_world
    world.have("pipx")
    r = _ok(world.run(on_path=False))
    calls = world.calls()
    assert "pipx ensurepath" in calls and calls.index("encorelab-1.5.0 setup") < calls.index("pipx ensurepath")
    out = r.stdout
    assert "Agregando la carpeta de EncoreLab al PATH de tu terminal" in out
    assert out.index("Listo.") < out.index(NEW_TERMINAL) < out.index("Si en la terminal nueva sigue sin aparecer") < out.index(CLOSING)
    assert "agrega esta linea al final de ~/.zshrc:" in out and f'export PATH="{world.user_bin}:$PATH"' in out
    assert f"(en esta: {world.user_bin}/encorelab doctor)" in out
    assert r.stderr == ""

    world.set("pipx_ensurepath_rc", 1)                # pipx no pudo: se avisa, y la línea para hacerlo a mano sigue ahí
    r = _ok(world.run(on_path=False))
    assert "pipx no pudo ajustar el PATH" in r.stderr and NEW_TERMINAL in r.stdout
    assert f'export PATH="{world.user_bin}:$PATH"' in r.stdout


@pytest.mark.parametrize("tool, fix", [("pipx", "pipx ensurepath"), ("uv", "uv tool update-shell")])
def test_setup_that_keeps_something_still_fixes_the_path_and_says_so(world, tool, fix):
    # `encorelab setup` sale con 1 cuando conserva un comando que la persona editó: el paquete igual quedó instalado.
    world.have(tool)
    world.set("setup_rc", 1)
    r = _fails(world.run(on_path=False), "El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar")
    calls = world.calls()
    assert fix in calls and calls.index("encorelab-1.5.0 setup") < calls.index(fix)          # el PATH se ajusta igual
    assert NEW_TERMINAL in r.stdout and f'export PATH="{world.user_bin}:$PATH"' in r.stdout
    assert f"{world.user_bin}/encorelab setup --force" in r.stdout and "Listo." not in r.stdout
    assert CLOSING not in r.stdout                                                           # todavía no está listo


@pytest.mark.parametrize("tool", ["pipx", "uv"])
def test_an_old_command_the_tool_did_not_install_is_named_as_the_cause(world, tool):
    # Un encorelab 1.4 de `pip install --user` en la misma carpeta: la herramienta instala la 1.5 pero no lo reemplaza.
    world.have(tool)
    world.installed("viejo")
    world.set("pipx_no_instala")
    world.set("pipx_list", "encorelab 1.5.0\n")
    world.set("uv_list", "encorelab v1.5.0\n- encorelab\n")
    if tool == "uv":
        # El uv de verdad se niega antes («Executable already exists») y el instalador termina con «uv no pudo instalar»:
        # ver la prueba siguiente. Aquí el uv de mentira deja el comando viejo aunque su lista diga v1.5.0, y lo que se
        # comprueba es que la lista de uv («encorelab v1.5.0» y la línea «- encorelab») se lee bien.
        world.set("paquete", "viejo")
    r = _fails(world.run(), f"En {world.user_bin} hay un encorelab 1.4.0 que no instalo {tool} y tapa al nuevo (1.5.0).",
               "pip uninstall encorelab", "repite el instalador")
    assert "PyPI" not in r.stderr and "ENCORELAB_VERSION" not in r.stderr


def test_uv_refusing_to_replace_a_foreign_command_stops_with_its_own_message(world):
    world.have("uv")
    world.installed("viejo")                          # un encorelab que uv no instaló ocupa su carpeta
    world.set("uv_install_rc", 2)                     # uv: «Executable already exists: encorelab (use --force to overwrite)»
    r = _fails(world.run(), "uv no pudo instalar ni actualizar encorelab.")
    assert "encorelab-1.4.0 setup" not in world.calls() and "Listo." not in r.stdout


@pytest.mark.parametrize("login_shell, expected", [
    ("/bin/bash", {"Darwin": "~/.bash_profile"}.get(os.uname().sysname if hasattr(os, "uname") else "", "~/.bashrc")),
    ("/usr/bin/fish", "fish_add_path"),
    ("/bin/ksh", "~/.profile"),
    ("", "~/.profile"),
])
def test_manual_path_line_matches_the_login_shell(world, login_shell, expected):
    world.have("pipx")
    r = _ok(world.run(on_path=False, env={"SHELL": login_shell}))
    assert expected in r.stdout and str(world.user_bin) in r.stdout
    if "fish" in login_shell:
        assert f'fish_add_path "{world.user_bin}"' in r.stdout and "export PATH" not in r.stdout


def test_pipx_ensurepath_never_has_a_bare_shell_as_parent(every_world):
    world = every_world
    """pipx (userpath) toma el proceso padre por la shell de la persona si su línea de comando es solo un nombre de
    shell. Por tubería el instalador es un `sh` a secas: sin envoltorio, pipx configuraría sh y no zsh."""
    if not (world.sys / "ps").exists():
        pytest.skip("este sistema no tiene ps")
    world.have("pipx")
    _ok(world.run(on_path=False))
    parent = _read(world.state / "padre_de_pipx").strip().lstrip("-")
    assert parent, "ps no dijo quién es el proceso padre"
    assert parent.lower() not in SHELL_NAMES, parent
    assert "pipx ensurepath" in parent and parent.rstrip().endswith("exit $?")


def test_uv_update_shell_failure_is_not_a_false_alarm(world):
    world.have("uv")
    world.set("uv_update_shell_rc", 2)                # uv sale con error si los archivos ya estaban configurados
    r = _ok(world.run(on_path=False))
    assert "uv tool update-shell" in world.calls()
    assert r.stderr == "" and "No pude ajustar el PATH" not in r.stdout + r.stderr
    assert "uv no cambio los archivos de tu shell" in r.stdout and NEW_TERMINAL in r.stdout
    assert f'export PATH="{world.user_bin}:$PATH"' in r.stdout


def test_a_trailing_slash_in_path_still_counts(world):
    world.have("pipx")
    r = _ok(world.run(path=[world.bin, world.sys, str(world.user_bin) + "/"]))
    assert NEW_TERMINAL not in r.stdout and "pipx ensurepath" not in world.calls()
    assert "Para revisar la instalacion cuando quieras: encorelab doctor" in r.stdout


@pytest.mark.parametrize("combo", _combos(("sh", "tuberia"), ("dash", "tuberia")))
def test_home_with_spaces(tmp_path, stubs, combo):
    world = World(tmp_path / "casa de ana", stubs, *combo)
    world.have("pipx")
    r = _ok(world.run(on_path=False))
    assert f"encorelab 1.5.0 en {world.user_bin}/encorelab" in r.stdout
    assert f'export PATH="{world.user_bin}:$PATH"' in r.stdout
    assert f'(en esta: "{world.user_bin}/encorelab" doctor)' in r.stdout
    assert "encorelab-1.5.0 setup" in world.calls()
    world.have("curl")
    (world.bin / "pipx").unlink()
    (world.user_bin / "encorelab").unlink()
    _ok(world.run(on_path=False))                     # y la ruta de uv, con su instalador por tubería
    assert "uv tool install --upgrade encorelab" in world.calls() and "encorelab-1.5.0 setup" in world.calls()


# ---------------------------------------------------------------- variables de encendido
@pytest.mark.parametrize("value", ["", "0", "false", "no", "FALSE", "No"])
def test_switches_are_off_with_empty_zero_false_and_no(world, value):
    world.have("pipx")
    r = _ok(world.run(env={"ENCORELAB_DRY_RUN": value, "ENCORELAB_NO_SETUP": value}))
    calls = world.calls()
    assert "pipx install encorelab" in calls and "encorelab-1.5.0 setup" in calls
    assert "simulacion" not in r.stdout.lower() and "Falta un paso" not in r.stdout and CLOSING in r.stdout


@pytest.mark.parametrize("value", ["1", "true", "si", "yes"])
def test_switches_are_on_with_anything_else(world, value):
    world.have("pipx")
    r = _ok(world.run(env={"ENCORELAB_NO_SETUP": value}))
    calls = world.calls()
    assert "pipx install encorelab" in calls and not any(c.startswith("encorelab-1.5.0 setup") for c in calls)
    assert "Falta un paso: corre encorelab setup para que /encorelab aparezca en tu asistente." in r.stdout
    assert CLOSING not in r.stdout and "Dejando /encorelab disponible" not in r.stdout     # las puertas no se instalaron
    r = _ok(world.run(env={"ENCORELAB_DRY_RUN": value}))
    assert "Simulacion terminada" in r.stdout and all(c == "pipx list --short" for c in world.calls())


def test_no_setup_names_the_binary_by_path_when_it_is_not_on_path(world):
    world.have("pipx")
    r = _ok(world.run(on_path=False, env={"ENCORELAB_NO_SETUP": "1"}))
    assert f"Falta un paso: corre {world.user_bin}/encorelab setup para que /encorelab aparezca en tu asistente." in r.stdout
    assert NEW_TERMINAL in r.stdout


# ---------------------------------------------------------------- root, sistema y códigos de salida
def test_root_is_refused_only_under_sudo(world):
    world.have("pipx")
    world.have("id-root")
    r = _ok(world.run())                              # root de verdad (un contenedor): avisa y sigue
    assert "Estas trabajando como root" in r.stderr and str(world.home) in r.stderr
    assert "encorelab-1.5.0 setup" in world.calls() and "Listo." in r.stdout

    for sudo in ({"SUDO_USER": "ana"}, {"SUDO_UID": "501"}, {"SUDO_USER": "ana", "SUDO_UID": "501"}):
        r = _fails(world.run(env=sudo), "Repite el comando sin sudo", "ENCORELAB_ALLOW_ROOT=1")
        assert world.calls() == [] and "Listo." not in r.stdout
        assert _fails(world.run(env={**sudo, "ENCORELAB_ALLOW_ROOT": "0"}), "sin sudo")     # 0 es apagado
        _ok(world.run(env={**sudo, "ENCORELAB_ALLOW_ROOT": "1"}))
        assert "encorelab-1.5.0 setup" in world.calls()

    r = _ok(world.run(env={"SUDO_USER": "root", "SUDO_UID": "0"}))       # root que usa sudo sigue siendo root de verdad
    assert "Estas trabajando como root" in r.stderr


def test_other_systems(world):
    world.have("pipx")
    world.have("uname-windows")
    r = world.run()
    assert r.returncode == 1 and world.calls() == []
    assert "En Windows abre PowerShell" in r.stdout and "install.ps1 | iex" in r.stdout

    world.have("uname-otro")
    r = _ok(world.run())
    assert "Sistema no probado (FreeBSD)" in r.stderr and "instalador para FreeBSD" in r.stdout


def test_exit_codes_when_something_fails(world):
    world.have("pipx")
    world.set("pipx_install_rc", 1)
    _fails(world.run(), "pipx no pudo instalar encorelab.", "ENCORELAB_INSTALLER=uv")
    assert world.calls()[-1] == "pipx install encorelab"

    _fails(world.run(env={"ENCORELAB_VERSION": "1.5.0"}), "pipx no pudo instalar encorelab==1.5.0.")

    world.set("pipx_install_rc", 0)
    world.set("pipx_no_instala")                      # la herramienta dice que sí, pero el comando no aparece
    _fails(world.run(), "El paquete quedo instalado, pero no encuentro el comando encorelab.")

    (world.state / "pipx_no_instala").unlink()
    world.set("setup_rc", 4)
    r = _fails(world.run(), "El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar")
    assert "Listo." not in r.stdout and CLOSING not in r.stdout
    assert "corre: encorelab setup (para reemplazar lo que ya existia, guardando una copia: encorelab setup --force)" in r.stdout
    assert "Para revisar la instalacion: encorelab doctor" in r.stdout


# ---------------------------------------------------------------- la prueba de humo que corre CI
def test_smoke_script_never_takes_the_wsl_launcher_for_git_bash(tmp_path, monkeypatch):
    """En Windows, `bash` a secas es C:\\Windows\\System32\\bash.exe (el lanzador de WSL), no Git Bash."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("probar_instalacion", REPO / ".github" / "scripts" / "probar_instalacion.py")
    smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)

    def make(*parts):
        path = tmp_path.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        return path

    wsl = make("Windows", "System32", "bash.exe")
    store = make("Usuarios", "ana", "AppData", "Local", "Microsoft", "WindowsApps", "bash.exe")
    git = make("Program Files", "Git", "cmd", "git.exe")
    found = {"git": str(git), "bash": str(wsl)}
    monkeypatch.setattr(smoke.shutil, "which", lambda name, **kw: found.get(name))
    monkeypatch.setenv("SystemRoot", str(tmp_path / "Windows"))
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LocalAppData"):
        monkeypatch.delenv(var, raising=False)

    assert smoke.git_bash() is None                    # solo hay lanzadores de WSL: no vale ninguno
    found["bash"] = str(store)
    assert smoke.git_bash() is None
    real = make("Program Files", "Git", "bin", "bash.exe")
    assert smoke.git_bash() == str(real)               # junto a git, aunque `bash` del PATH sea otro
    found["git"] = str(make("Program Files", "Git", "mingw64", "bin", "git.exe"))
    assert smoke.git_bash() == str(real)
    found["git"] = None
    assert smoke.git_bash() is None
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "Program Files"))      # sin git en el PATH: el sitio de siempre
    assert smoke.git_bash() == str(real)
    text = _read(REPO / ".github" / "scripts" / "probar_instalacion.py")
    assert '["bash", "-c"' not in text                 # nunca por nombre: Windows buscaría antes en System32
    assert 'os.environ.get("CI")' in text and 'reconfigure(encoding="utf-8", errors="replace")' in text


# ---------------------------------------------------------------- texto de los dos instaladores
LANGS = ("es", "en", "pt")
CLOSINGS = {"es": CLOSING,
            "en": "In Claude Code and Gemini CLI type /encorelab; in Codex, $encorelab.",
            "pt": "No Claude Code e no Gemini CLI digite /encorelab; no Codex, $encorelab."}
NEW_TERMINALS = {"es": NEW_TERMINAL,
                 "en": "Open a new terminal so the encorelab command becomes available.",
                 "pt": "Abra um terminal novo para que o comando encorelab fique disponivel."}
# Lo que cada instalador dice a su manera, porque nombra algo de su sistema: sudo, $env:, el PATH del usuario.
PLATFORM_TEXTS = {"uv_missing", "tools_missing", "dry_download", "old_pipx", "no_answer", "no_setup_pinned", "too_old",
                  "path_step"}
ONLY_SH = {"windows_here", "untested_system", "not_for_root", "as_root", "need_downloader", "pipx_path_failed",
           "uv_path_unchanged", "path_fish", "path_profile"}
ONLY_PS = {"not_windows", "wrong_system", "old_powershell", "path_failed", "setup_failed"}
# El español de install.ps1 que no se puede comparar con install.sh, tal como lo decía la 1.7.0. No se puede
# ejecutar aquí: esta copia es lo que avisa si una de esas frases cambia.
PS_SPANISH_1_7 = {
    "not_windows": "Este instalador es para Windows. En macOS y Linux corre:",
    "wrong_system": "Sistema no compatible con install.ps1.",
    "old_powershell": "Necesito PowerShell 5.1 o superior. Tienes {0}.",
    "uv_missing": "No encuentro uv: lo instalo en tu carpeta de usuario (sin permisos de administrador)",
    "tools_missing": "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin permisos de administrador)",
    "dry_download": "(simulacion) descargar {0} y ejecutarlo",
    "old_pipx": 'Si pipx es muy antiguo, prueba con uv: pon $env:ENCORELAB_INSTALLER = "uv" y vuelve a correr el instalador.',
    "no_answer": ("El comando recien instalado no responde: {0}. Repite el instalador con la otra herramienta: pon "
                  '$env:ENCORELAB_INSTALLER en "uv" o en "pipx".'),
    "no_setup_pinned": ("Quedo instalado {0} ({1}), que no tiene el comando setup: este instalador necesita la 1.5 o superior. "
                        'Elige una version 1.5 o superior, o pon $env:ENCORELAB_NO_SETUP = "1" si solo quieres el paquete.'),
    "too_old": ("Quedo instalado {0} ({1}) y este instalador necesita la 1.5 o superior. Puede que PyPI todavia este entregando "
                'la version anterior: vuelve a intentarlo mas tarde, o fija la version con $env:ENCORELAB_VERSION = "1.5.1".'),
    "path_step": "Agregando la carpeta de EncoreLab al PATH de tu usuario",
    "path_failed": "No pude ajustar el PATH solo. Agrega esta carpeta a la variable Path de tu usuario: {0}",
    "setup_failed": "encorelab setup no dejo todo instalado. Para revisar la instalacion: {0} doctor",
}


def _options(text):
    return set(re.findall(r"ENCORELAB_[A-Z_]+", text)) - {"ENCORELAB_BIN"}       # esa es una variable interna de install.sh


def _code_lines(path):
    """Las líneas de un instalador sin los comentarios de línea completa."""
    return [line for line in path.read_text(encoding="ascii").splitlines() if not line.lstrip().startswith("#")]


def sh_texts():
    """Los textos que install.sh lleva adentro: {idioma: {clave: texto}}. Los datos ($1, $2) salen como {0}, {1}."""
    sh = INSTALL_SH.read_text(encoding="ascii")
    out = {}
    for lang in LANGS:
        body = re.search(r'^msg_%s\(\) \{\n  case "\$key" in\n(.*?)\n  esac\n\}$' % lang, sh, re.S | re.M)
        assert body, f"falta msg_{lang} en install.sh"
        table = {}
        for line in body.group(1).splitlines():
            m = re.fullmatch(r"""    (\w+)\) M=("(?:[^"\\]|\\.)*"|'[^']*') ;;""", line)
            assert m, f"install.sh, msg_{lang}: no es una línea `clave) M=\"texto\" ;;`: {line}"
            key, literal = m.groups()
            assert key not in table, f"install.sh, msg_{lang}: {key} está dos veces"
            if literal.startswith("'"):                          # entre comillas simples la shell no toca nada
                table[key] = literal[1:-1]
                continue
            inner = literal[1:-1]
            # Entre comillas dobles solo hay datos ($1...) y comillas o pesos escapados: nada que la shell ejecute.
            assert not re.search(r"`|(?<!\\)\$(?!\d)", inner), f"install.sh, msg_{lang}: {key} expande algo que no es un dato"
            table[key] = re.sub(r"\\(.)|\$(\d)", lambda x: x.group(1) or "{%d}" % (int(x.group(2)) - 1), inner)
        out[lang] = table
    return out


def ps_texts():
    """Los textos que install.ps1 lleva adentro: {idioma: {clave: texto}}, con los datos como {0}, {1}."""
    ps = INSTALL_PS1.read_text(encoding="ascii")
    block = re.search(r"^    \$texts = @\{\n(.*?)\n    \}$", ps, re.S | re.M)
    assert block, "falta la tabla $texts en install.ps1"
    out = {}
    for lang in LANGS:
        body = re.search(r"^        %s = @\{\n(.*?)\n        \}$" % lang, block.group(1), re.S | re.M)
        assert body, f"falta el idioma {lang} en la tabla de install.ps1"
        table = {}
        for line in body.group(1).splitlines():
            m = re.fullmatch(r"            (\w+) = '((?:[^']|'')*)'", line)       # comillas simples: PowerShell no expande nada
            assert m, f"install.ps1, {lang}: no es una línea `clave = 'texto'`: {line}"
            assert m.group(1) not in table, f"install.ps1, {lang}: {m.group(1)} está dos veces"
            table[m.group(1)] = m.group(2).replace("''", "'")
        out[lang] = table
    return out


def _data(text):
    return sorted(set(re.findall(r"\{(\d)\}", text)))


def test_installer_scripts_are_plain_ascii_with_unix_endings():
    for path in (INSTALL_SH, INSTALL_PS1):
        raw = path.read_bytes()
        assert all(b < 128 for b in raw), f"{path.name}: PowerShell 5.1 y terminales sin UTF-8 rompen las tildes"
        assert b"\r" not in raw and b"\t" not in raw, path.name
        assert raw.endswith(b"\n")
    sh = INSTALL_SH.read_text(encoding="ascii")
    ps = INSTALL_PS1.read_text(encoding="ascii")
    # Nunca se llama a sudo: solo se nombra para decir que no se usa, en los tres idiomas.
    named = ("sin sudo", "ni con sudo", "usa sudo", "without sudo", "sem sudo")
    assert "sudo" not in re.sub("|".join(named), "", sh)
    assert "sudo" not in ps.lower() and "runas" not in ps.lower()
    assert sh.startswith("#!/bin/sh\n") and sh.rstrip().endswith('main "$@" || exit 1')    # descarga cortada: no ejecuta nada
    assert ps.rstrip().endswith("Install-EncoreLab")
    assert not any(line.strip().startswith("exit") for line in ps.splitlines())             # `irm | iex` no debe cerrar la terminal


def test_both_installers_offer_the_same_options_and_closing_lines():
    sh = INSTALL_SH.read_text(encoding="ascii")
    ps = INSTALL_PS1.read_text(encoding="ascii")
    common = {"ENCORELAB_VERSION", "ENCORELAB_INSTALLER", "ENCORELAB_SOURCE", "ENCORELAB_NO_SETUP", "ENCORELAB_DRY_RUN",
              "ENCORELAB_LANG", "ENCORELAB_HOME", "ENCORELAB_ASK_LANG"}       # las tres últimas llegaron con los idiomas
    assert _options(ps) == common
    assert _options(sh) == common | {"ENCORELAB_ALLOW_ROOT"}             # root solo existe en macOS y Linux
    for name in sorted(_options(sh)):
        assert re.search(r"^#\s+" + name + "=", sh, re.M), f"{name} no está en la cabecera de install.sh"
    for name in sorted(_options(ps)):
        assert re.search(r"^#\s+\$env:" + name + " = ", ps, re.M), f"{name} no está en la cabecera de install.ps1"
    # La opción --lang es de install.sh (`curl ... | sh -s -- --lang pt`): con `irm | iex` no hay cómo pasar opciones.
    assert re.search(r"^#\s+ENCORELAB_LANG=.*sh -s -- --lang pt", sh, re.M) and "--lang" not in ps.replace("nunca con --lang", "")
    for text in (sh, ps):
        for lang in LANGS:
            assert "'" + CLOSINGS[lang] + "'" in text     # entre comillas simples: $encorelab no se expande en ninguna shell
            assert NEW_TERMINALS[lang] in text
        assert "claude o codex" not in text           # en Codex no existe /encorelab
        assert "uv tool install --upgrade" in text or '"tool", "install", "--upgrade"' in text
        assert "uv tool upgrade" not in text.replace("(`uv tool upgrade`", "")       # solo se nombra en un comentario
    assert 'flag "${ENCORELAB_DRY_RUN:-}"' in sh and 'flag "${ENCORELAB_NO_SETUP:-}"' in sh and 'flag "${ENCORELAB_ALLOW_ROOT:-}"' in sh
    assert 'flag "${ENCORELAB_ASK_LANG:-}"' in sh
    assert "Test-Flag $env:ENCORELAB_DRY_RUN" in ps and "Test-Flag $env:ENCORELAB_NO_SETUP" in ps
    assert "Test-Flag $env:ENCORELAB_ASK_LANG" in ps


def test_both_installers_say_the_same_in_the_three_languages():
    """Cada instalador lleva sus textos adentro, en español, inglés y portugués, y los dos dicen lo mismo."""
    sh, ps = sh_texts(), ps_texts()
    for name, texts in (("install.sh", sh), ("install.ps1", ps)):
        for lang in ("en", "pt"):
            assert list(texts[lang]) == list(texts["es"]), f"{name}: {lang} no trae las mismas claves, en el mismo orden"
        for key, spanish in texts["es"].items():
            for lang in LANGS:
                text = texts[lang][key]
                assert text.strip() == text and text, f"{name}, {lang}, {key}: vacío o con espacios en los bordes"
                assert _data(text) == _data(spanish), f"{name}, {lang}, {key}: no usa los mismos datos que el español"
                assert "{" not in re.sub(r"\{\d\}", "", text) and "}" not in re.sub(r"\{\d\}", "", text), (name, lang, key)
                assert not re.search(r"\$(?!encorelab\b|env:ENCORELAB_[A-Z_]+ )", text), f"{name}, {lang}, {key}: un $ suelto"
                assert "--" not in text.replace("setup --force", ""), f"{name}, {lang}, {key}: raya o guion doble"
            # El inglés y el portugués son otra frase, salvo donde las dos lenguas escriben igual.
            assert texts["en"][key] != spanish, f"{name}, {key}: el inglés quedó en español"
            if key not in ("header", "dry_run"):
                assert texts["pt"][key] != spanish, f"{name}, {key}: el portugués quedó en español"
    assert set(sh["es"]) - set(ps["es"]) == ONLY_SH and set(ps["es"]) - set(sh["es"]) == ONLY_PS
    assert PLATFORM_TEXTS <= set(sh["es"]) & set(ps["es"])
    for key in set(sh["es"]) & set(ps["es"]):
        for lang in LANGS:
            if key in PLATFORM_TEXTS:
                assert sh[lang][key] != ps[lang][key], f"{key} ya dice lo mismo en los dos: sácalo de PLATFORM_TEXTS"
                assert _data(sh[lang][key]) == _data(ps[lang][key]), key
            else:
                assert sh[lang][key] == ps[lang][key], f"{lang}, {key}: install.sh e install.ps1 dicen cosas distintas"
    # Lo que solo cambia por el sistema dice lo mismo en lo demás: sudo o administrador, sh o nada.
    for lang, (sudo, admin) in {"es": ("sin sudo", "sin permisos de administrador"), "en": ("without sudo", "without administrator rights"),
                                "pt": ("sem sudo", "sem permissoes de administrador")}.items():
        for key in ("uv_missing", "tools_missing"):
            assert sh[lang][key].replace(sudo, admin) == ps[lang][key], (lang, key)
    for lang, user in {"es": ("tu terminal", "tu usuario"), "en": ("your terminal", "your user"), "pt": ("seu terminal", "seu usuario")}.items():
        assert sh[lang]["path_step"].replace(*user) == ps[lang]["path_step"], lang
    for lang, with_sh in {"es": " con sh", "en": " with sh", "pt": " com sh"}.items():
        assert sh[lang]["dry_download"] == ps[lang]["dry_download"] + with_sh, lang
    # El español de PowerShell que no tiene pareja en install.sh no cambió.
    assert set(PS_SPANISH_1_7) == ONLY_PS | PLATFORM_TEXTS
    for key, text in PS_SPANISH_1_7.items():
        assert ps["es"][key] == text, key


def _sh_end(code, i, stops):
    """Dónde termina, desde `i`, un trozo de shell: salta comillas y `$( )` anidados hasta uno de `stops`."""
    while code[i] not in stops:
        if code[i] == "\\":
            i += 2
        elif code[i] == '"':
            i = _sh_end(code, i + 1, '"') + 1
        elif code[i] == "'":
            i = code.index("'", i + 1) + 1
        elif code.startswith("$(", i):
            i = _sh_end(code, i + 2, ")") + 1
        else:
            i += 1
    return i


def _sh_calls():
    """Cada `msg clave datos...` de install.sh: [(clave, cuántos datos)]."""
    code = "\n".join(_code_lines(INSTALL_SH))
    calls = []
    for m in re.finditer(r"(?<![\w.])msg (\w+)", code):
        i, count = m.end(), 0
        while True:
            while code[i] == " ":
                i += 1
            if code[i] in ")\n":
                break
            i = _sh_end(code, i, " )\n")
            count += 1
        calls.append((m.group(1), count))
    return calls


def _ps_calls():
    """Cada `Msg "clave" datos...` de install.ps1: [(clave, cuántos datos)]."""
    code = "\n".join(_code_lines(INSTALL_PS1))
    calls = []
    for m in re.finditer(r'\bMsg "(\w+)"', code):
        i, count = m.end(), 0
        while True:
            while code[i] == " ":
                i += 1
            if code[i] in ")\n}":
                break
            depth = 0
            while depth > 0 or code[i] not in " )\n":
                if code[i] in "\"'":
                    i = code.index(code[i], i + 1)
                elif code[i] == "(":
                    depth += 1
                elif code[i] == ")":
                    depth -= 1
                i += 1
            count += 1
        calls.append((m.group(1), count))
    return calls


@pytest.mark.parametrize("name, texts, calls", [("install.sh", sh_texts, _sh_calls), ("install.ps1", ps_texts, _ps_calls)])
def test_every_text_is_used_and_gets_the_data_it_needs(name, texts, calls):
    spanish = texts()["es"]
    used = calls()
    assert {key for key, _ in used} == set(spanish), f"{name}: textos sin usar o claves que no existen"
    for key, count in used:
        assert count == len(_data(spanish[key])), f"{name}: {key} recibe {count} datos y su texto usa {len(_data(spanish[key]))}"
        assert _data(spanish[key]) == [str(n) for n in range(count)], f"{name}: {key} salta un dato"


def _ps_code_lines():
    """Las líneas de install.ps1 sin comentarios de línea completa."""
    return _code_lines(INSTALL_PS1)


def test_install_ps1_keeps_to_windows_powershell_5_1():
    """No hay PowerShell en macOS ni Linux para ejecutarlo: se vigilan a mano las trampas conocidas de la 5.1."""
    ps = INSTALL_PS1.read_text(encoding="ascii")
    code = "\n".join(_ps_code_lines())
    bare = re.sub(r"'(?:[^'\n]|'')*'|\"[^\"\n]*\"", "''", code)       # el código sin el contenido de las cadenas
    assert "&&" not in bare and "||" not in bare                       # no existen en la 5.1
    assert "?" not in bare                                             # ni el operador ternario, ni ??, ni ?.
    assert "-parallel" not in bare.lower() and "$IsWindows" not in bare
    assert code.count('$ErrorActionPreference = "Continue"') == 1 and "ErrorActionPreference = \"Stop\"" not in code
    # Dentro de comillas dobles PowerShell expandiría $encorelab a nada.
    for line in _ps_code_lines():
        for chunk in re.findall(r'"[^"\n]*"', re.sub(r"'[^'\n]*'", "''", line)):
            assert not re.search(r"\$encorelab\b", chunk, re.I), line
    # "$variable:" se leería como una unidad (como $env:): solo se aceptan los ámbitos de verdad.
    assert set(re.findall(r"\$(\w+):", ps)) <= {"env", "global"}
    # $LASTEXITCODE es global: asignarlo sin el ámbito crearía una variable local que tapa a la de verdad.
    assert not re.search(r"(?<!global:)LASTEXITCODE\s*=[^=]", code)
    # Un programa externo que sale con error no lanza excepción: cada llamada mira su código de salida.
    assert len(re.findall(r"\$LASTEXITCODE -(?:ne|eq) \d", code)) >= 6
    assert re.search(r"\$global:LASTEXITCODE = 0\n\}\n+Install-EncoreLab$", code.rstrip())   # quien lo llama no hereda un aviso
    for a, b in ("{}", "()", "[]"):
        assert bare.count(a) == bare.count(b), f"{a}{b} sin emparejar"
    # Las variables que PowerShell maneja sola no se asignan ($home es de solo lectura, $args y $input son del llamado).
    reserved = "home|host|input|args|error|matches|pid|pwd|profile|null|true|false|this|psitem|_|event|sender|foreach|switch"
    assert not re.search(r"\$(?:%s)\s*\+?=[^=]" % reserved, bare, re.I)
    # Las comillas dobles no se anidan dentro de $( ): es legal, pero confunde a quien lee y a esta misma prueba.
    for line in _ps_code_lines():
        assert line.count('"') % 2 == 0, line
        assert not re.search(r'"[^"\n]*\$\([^)"\n]*"', line), line
    # Los textos van entre comillas simples y sus datos son {0}, {1}: nada de $variables dentro de la tabla.
    assert "function Msg([string]$key)" in code and "$text -f $args" in code
    # Lo que pregunta por la consola va dentro de try: en PowerShell sin consola eso falla, y el instalador sigue.
    for call in ("[Console]::IsInputRedirected", "Read-Host", "Get-UICulture", "[System.IO.File]::ReadAllLines"):
        assert [line for line in _ps_code_lines() if call in line], call
        assert all(re.search(r"\btry \{.*" + re.escape(call), line) for line in _ps_code_lines() if call in line), call


def test_install_ps1_follows_the_same_decisions_as_install_sh():
    ps = INSTALL_PS1.read_text(encoding="ascii")
    assert ps.index('$pathAtStart = "$env:Path"') < ps.index("function Say")           # el PATH se guarda antes de tocar nada
    assert "$startDirs -contains $exeDir" in ps
    assert '@("tool", "install", "--upgrade", $package)' in ps and '@("tool", "install", "--force", $target)' in ps
    assert '@("install", "--force", $target)' in ps and "& pipx upgrade $package" in ps and '@("reinstall", $package)' in ps
    assert ps.index("& pipx upgrade $package") < ps.index('@("reinstall", $package)')
    assert "pipx environment --value PIPX_BIN_DIR" in ps and "uv tool dir --bin" in ps
    assert ps.index("pipx environment --value PIPX_BIN_DIR") < ps.index("$startDirs = ")   # primero la carpeta de la herramienta
    assert "& $exe setup --help" in ps and ps.index("& $exe setup --help") < ps.index("& $exe setup\n")
    assert ps.index("$setupFailed = $true") < ps.index('Step (Msg "path_step")') \
        < ps.index('throw (Msg "setup_failed" $cmd)')                        # el PATH se ajusta aunque setup no deje todo
    assert ps.count('Write-Host (Msg "ready")') == 1 and "if ($setupFailed) { Warn" in ps and "$toolVersion -ne $exeVersion" in ps
    for text in ("tapa al nuevo", "encorelab setup no dejo todo en su lugar", "if ($LASTEXITCODE -ne 0) { $setupFailed = $true }",
                 "necesita la 1.5 o superior", "PyPI todavia este entregando la version anterior",
                 "vuelve a intentarlo mas tarde", "Hay otro encorelab antes en tu PATH",
                 "No pude descargar el instalador de uv", "Revisa tu conexion o el proxy", "instala pipx o uv a mano",
                 "Uso el uv que ya tienes en", "No encuentro uv: lo instalo", "Falta un paso: corre {0} setup",
                 "$state.UvBootstrapped = $true", "if ($state.UvBootstrapped) { $newTerminal = $true }"):
        assert text in ps, text
    sh = INSTALL_SH.read_text(encoding="ascii")
    for text in ("necesita la 1.5 o superior", "PyPI todavia este entregando la version anterior",
                 "Hay otro encorelab antes en tu PATH", "Revisa tu conexion o el proxy"):
        assert text in sh, text
    # Cada aviso sale por el mismo camino en los dos: paso, nota, aviso o error.
    for key, sh_way, ps_way in (("setup_step", "step", "Step"), ("path_step", "step", "Step"), ("uv_found", "note", "Note"),
                                ("other_first", "warn", "Warn"), ("other_fix", "warn", "Warn"), ("setup_incomplete", "warn", "Warn"),
                                ("pipx_upgrade_failed", "warn", "Warn"), ("command_not_found", "die", "throw"),
                                ("too_old", "die", "throw"), ("shadowed", "die", "throw"), ("no_answer", "die", "throw")):
        assert re.search(r'\b%s "\$\(msg %s\b' % (sh_way, key), sh), key
        assert re.search(r'\b%s \(Msg "%s"' % (ps_way, key), ps), key


@pytest.mark.parametrize("checker", ["sh", "dash", "bash"])
def test_install_sh_parses_in_every_posix_shell_at_hand(checker):
    real = shutil.which(checker, path=SYSTEM_PATH)
    if not real:
        pytest.skip(f"{checker} no está instalado")
    args = [real, "-n", str(INSTALL_SH)] if checker != "bash" else [real, "--posix", "-n", str(INSTALL_SH)]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    sh = INSTALL_SH.read_text(encoding="ascii")
    assert "[[" not in sh and "<<<" not in sh and not re.search(r"^\s*(local|function|declare|source)\s", sh, re.M)   # nada de bash
