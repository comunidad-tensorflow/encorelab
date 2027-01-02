import os
import shutil
import sys
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "legacy-shop"

# Variables que cambian dónde busca el kernel la carpeta del usuario o qué proyecto vigila el hook.
# Si quien corre la suite las tiene puestas (por ejemplo, dentro de Claude Code), las pruebas no deben heredarlas.
# Tampoco `CI`: GitHub la trae encendida, y con ella el programa no pregunta el idioma.
_AMBIENT = ("ENCORELAB_HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "ENCORELAB_PLUGIN", "ENCORELAB_LANG", "CI")
# Las pruebas que muestran y leen en los tres idiomas de verdad y en el inventado («zz»): corren con todos publicados.
_EN_TODOS = ("test_lectura18_", "test_valores18")
TODOS = ("en", "pt", "zz")
# Salvo esta, que compara los avisos de un programa con un solo idioma: con más, se suma el que ofrece cambiarlo.
_UNO_SOLO = ("test_upgrade_recoge_los_avisos_de_la_version_nueva_en_cualquier_idioma",)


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


@pytest.fixture(autouse=True)
def _sin_idioma_de_windows(monkeypatch):
    """Las pruebas no heredan el idioma de las pantallas de Windows, igual que no heredan ``ENCORELAB_LANG``.

    En macOS y Linux el idioma del sistema sale de variables que cada prueba pone o quita. En Windows, sin esas
    variables, sale del sistema: con uno en inglés, la opción marcada de la pregunta sería otra que en Linux.
    """
    from encorelab import idioma
    monkeypatch.setattr(idioma, "_de_windows", lambda: "")


class _OtroSistema:
    """El módulo ``os`` de verdad, salvo ``name``."""

    def __init__(self, nombre: str):
        self.name = nombre

    def __getattr__(self, atributo):
        return getattr(os, atributo)


def fingir_sistema(monkeypatch, nombre: str) -> None:
    """``encorelab upgrade`` y la línea de comandos ven ``os.name == nombre`` (``posix`` o ``nt``).

    El ``os`` de verdad no cambia. Cambiárselo a todos rompe ``pathlib`` en el sistema contrario (no deja armar una
    ruta), y desde que cada comando decide su idioma, cada comando arma rutas.
    """
    from encorelab import cli, upgrade
    otro = _OtroSistema(nombre)
    for modulo in (upgrade, cli):
        monkeypatch.setattr(modulo, "os", otro)


@pytest.fixture(autouse=True)
def _en_espanol():
    """Cada prueba parte y termina en español, aunque la anterior haya cambiado el idioma del proceso."""
    from encorelab import idioma
    if idioma.activo() != idioma.BASE:
        idioma.usar(idioma.BASE)
    yield
    if idioma.activo() != idioma.BASE:
        idioma.usar(idioma.BASE)


def publicar(monkeypatch, *codigos: str) -> None:
    """Publica esos idiomas junto al español mientras dura la prueba. Es el único lugar donde las pruebas lo hacen.

    El programa que se entrega tiene publicado solo el español y no hay variable que lo cambie: un idioma sin publicar
    no existe para ``--lang``, ``ENCORELAB_LANG``, ``~/.encorelab/lang``, ``state.json`` ni el bloqueo. Publica también
    en el bloqueo, que tiene su propia lista. Vale en este proceso; para un programa o un bloqueo que corre en otro,
    ``publicar_en``. Uno que no tiene carpeta no se ofrece aunque esté aquí (``idioma.disponibles``).
    """
    from encorelab import idioma
    from encorelab.hooks import check_policy
    todos = tuple(dict.fromkeys((idioma.BASE, *codigos)))
    monkeypatch.setattr(idioma, "PUBLICADOS", todos)
    monkeypatch.setattr(check_policy, "PUBLISHED", tuple(x for x in todos if x in check_policy.LANGS))


def publicar_en(copia: Path, *codigos: str) -> Path:
    """Lo mismo en una copia del programa, de algo exportado o del bloqueo suelto: cambia la línea en sus archivos.

    ``copia`` es un archivo (``check_policy.py``) o una carpeta, donde se buscan. Falla si no hay nada que cambiar.
    """
    from encorelab import idioma
    from encorelab.hooks import check_policy
    todos = tuple(dict.fromkeys((idioma.BASE, *codigos)))
    listas = {"idioma.py": ("PUBLICADOS", todos),
              "check_policy.py": ("PUBLISHED", tuple(x for x in todos if x in check_policy.LANGS))}
    archivos = [copia] if copia.is_file() else [p for nombre in listas for p in sorted(copia.rglob(nombre))]
    assert archivos, copia
    for archivo in archivos:
        lista, valor = listas[archivo.name]
        codigo = archivo.read_bytes().decode("utf-8")
        linea = f'\n{lista} = ("es",)'
        assert codigo.count(linea) == 1, archivo
        archivo.write_bytes(codigo.replace(linea, f"\n{lista} = {valor!r}").encode("utf-8"))
    return copia


@pytest.fixture(autouse=True)
def _todos_publicados(request, monkeypatch):
    """En los archivos de ``_EN_TODOS``, los idiomas de verdad y el inventado están publicados."""
    if request.module.__name__.rpartition(".")[2].startswith(_EN_TODOS) and request.node.name not in _UNO_SOLO:
        publicar(monkeypatch, *TODOS)


def codigo_y_textos(modulo: str) -> str:
    """El código de un módulo de ``encorelab`` más sus textos en español, que viven en ``locales/es/mensajes``.

    Para las pruebas que revisan cómo está escrito todo lo que un módulo le muestra a la persona.
    """
    import json
    from encorelab import idioma
    paquete = Path(idioma.__file__).resolve().parent
    mensajes = idioma._PAQUETE / idioma.BASE / "mensajes" / (modulo.replace("/", "_") + ".json")
    textos = json.loads(mensajes.read_text(encoding="utf-8")) if mensajes.is_file() else {}
    return (paquete / (modulo + ".py")).read_text(encoding="utf-8") + "\n" + "\n".join(textos.values())


def idioma_de_prueba(dest: Path, codigo: str = "zz", cambiar=None) -> Path:
    """Arma en ``dest`` una carpeta de idiomas con el español de verdad y un idioma inventado, y la devuelve.

    El idioma inventado trae los mismos mensajes del español, cada uno pasado por ``cambiar`` (por defecto, entre
    «⟦» y «⟧», con los espacios de los bordes afuera). Sirve para comprobar que un texto sale de los archivos de
    mensajes y no del código: si después de ``idioma.usar("zz")`` algo se ve sin marcas, quedó pegado al español.
    Las plantillas (los textos largos) van iguales, con una línea «⟦zz⟧» al final: así no se rompe un encabezado.
    """
    import json
    import re
    from encorelab import idioma

    def marcar(texto: str) -> str:
        borde = re.match(r"^(\s*)(.*?)(\s*)$", texto, re.S)
        return f"{borde.group(1)}⟦{borde.group(2)}⟧{borde.group(3)}" if borde.group(2) else texto

    cambiar = cambiar or marcar
    origen = idioma._PAQUETE / idioma.BASE
    for sub in ("mensajes", "plantillas", "lectura"):
        if (origen / sub).is_dir():
            shutil.copytree(origen / sub, dest / idioma.BASE / sub)
    (dest / codigo / "mensajes").mkdir(parents=True)
    for archivo in sorted((origen / "mensajes").glob("*.json")):
        textos = json.loads(archivo.read_text(encoding="utf-8"))
        (dest / codigo / "mensajes" / archivo.name).write_text(
            json.dumps({k: cambiar(v) for k, v in textos.items()}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if (origen / "plantillas").is_dir():
        (dest / codigo / "plantillas").mkdir()
        for archivo in sorted((origen / "plantillas").iterdir()):
            (dest / codigo / "plantillas" / archivo.name).write_bytes(archivo.read_bytes() + f"⟦{codigo}⟧\n".encode("utf-8"))
    return dest


def proyecto_en(root: Path, codigo: str) -> None:
    """Deja el proyecto de ``root`` en ese idioma: el campo ``lang`` de ``.encorelab/state.json``.

    Un proyecto ya preparado habla en su idioma, no en el de ``ENCORELAB_LANG`` (sección 4 de ``i18n/PLAN.md``): la
    variable vale donde todavía no hay proyecto. Esto es la parte del estado de lo que hace ``encorelab lang``; no
    vuelve a copiar agentes ni reglas. Sirve para probar que algo escrito en un idioma se lee bien en otro. El idioma
    tiene que estar publicado (``publicar``): si no, el proyecto hablaría español y la prueba no probaría nada.
    """
    import json
    from encorelab import idioma
    assert idioma.publicado(codigo), f"«{codigo}» no está publicado en esta prueba"
    path = Path(root) / ".encorelab" / "state.json"
    state = json.loads(path.read_text(encoding="utf-8"))
    state["lang"] = codigo
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


@pytest.fixture
def idioma_falso(tmp_path_factory):
    """Un idioma inventado, «zz», que existe mientras dura la prueba. No lo activa (``idioma.usar("zz")``) ni lo publica
    (``publicar(monkeypatch, "zz")``)."""
    from encorelab import idioma
    antes = idioma.RAIZ
    idioma.RAIZ = idioma_de_prueba(tmp_path_factory.mktemp("locales"))
    idioma.recargar()
    yield "zz"
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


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
