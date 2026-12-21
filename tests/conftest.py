import shutil
import sys
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "legacy-shop"

# Variables que cambian dónde busca el kernel la carpeta del usuario o qué proyecto vigila el hook.
# Si quien corre la suite las tiene puestas (por ejemplo, dentro de Claude Code), las pruebas no deben heredarlas.
_AMBIENT = ("ENCORELAB_HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN")


def pytest_configure(config):
    """Abrir texto sin ``encoding=`` es un error en las pruebas y en el kernel, cuando Python lo puede avisar.

    En Windows con Python 3.9 a 3.14 el texto sin ``encoding=`` se lee y se escribe en cp1252, no en UTF-8. Python
    3.10+ lo avisa (``EncodingWarning``) si se corre con ``PYTHONWARNDEFAULTENCODING=1`` o ``-X warn_default_encoding``;
    sin eso, este filtro no hace nada. Solo mira el código propio, no el de pytest ni el de otros paquetes.
    """
    if sys.version_info >= (3, 10):
        for pkg in ("tests", "encorelab"):
            config.addinivalue_line("filterwarnings", "error::EncodingWarning:" + pkg + r"(\..*)?")


@pytest.fixture(autouse=True)
def _user_home(tmp_path_factory, monkeypatch):
    """Cada prueba corre con una carpeta de usuario propia y vacía.

    Casi todos los comandos del kernel miran la carpeta del usuario (``~/.encorelab/global.json``, ``~/.claude/``) y
    ``refresh_if_stale`` puede reescribirla: sin esto, la suite leería y tocaría la instalación real de quien la corre.
    Python busca esa carpeta en ``HOME`` en macOS y Linux, y en ``USERPROFILE`` en Windows (ahí ignora ``HOME``), así
    que se fijan las dos; los procesos que lanza una prueba las heredan. Queda fuera de ``tmp_path`` porque varias
    pruebas escanean ``tmp_path`` como si fuera el proyecto. Una prueba que necesite otra carpeta la pone encima
    con ``monkeypatch`` (por ejemplo ``ENCORELAB_HOME``).
    """
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    for var in _AMBIENT:
        monkeypatch.delenv(var, raising=False)
    return home


class _NoTerminal:
    """La entrada estándar de siempre, pero que no se declara terminal. Todo lo demás se delega."""

    def __init__(self, stream):
        self._stream = stream

    def isatty(self):
        return False

    def __iter__(self):
        return iter(self._stream)

    def __getattr__(self, name):
        return getattr(self._stream, name)


@pytest.fixture(autouse=True)
def _no_terminal(monkeypatch):
    """Cada prueba corre sin terminal, se lance como se lance la suite.

    El kernel mira ``sys.stdin.isatty()`` para saber si hay una persona delante (el asistente de ``init``, quién firma
    en piloto automático). pytest ya reemplaza la entrada cuando captura la salida, pero con ``pytest -s`` desde una
    terminal es la real y las mismas pruebas darían otro resultado. Una prueba que necesite terminal la pone encima
    con ``monkeypatch``. Los procesos que lanza una prueba no cambian: heredan la entrada real del sistema.
    """
    monkeypatch.setattr(sys, "stdin", _NoTerminal(sys.stdin))


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """Copia del repositorio legado de prueba en un directorio temporal."""
    dst = tmp_path / "legacy-shop"
    shutil.copytree(FIXTURE, dst)
    return dst


def run_cli(root: Path, *args: str) -> int:
    from encorelab.cli import main
    return main(["--root", str(root), *args])
