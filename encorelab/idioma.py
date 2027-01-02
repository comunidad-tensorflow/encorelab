"""El idioma de EncoreLab: cuál está activo, los textos que se muestran y lo que el programa entiende al leer.

Un solo programa y una carpeta de textos por idioma, todas con la misma estructura::

    encorelab/locales/<idioma>/
        mensajes/<módulo>.json   lo que el programa escribe: una clave plana y su texto
        lectura/<módulo>.json    lo que el programa entiende: sí, no, «no sé», rótulos, gramática
        plantillas/              textos largos del programa (reglas del asistente, Los Fiscales, tareas)
        skills/                  los agentes y comandos, con sus referencias y plantillas

Reglas (sección 3 de ``i18n/PLAN.md``):

- Los textos se piden con ``texto("módulo.clave", dato=valor)``. Los datos llevan nombre (``{dato}``), se reemplazan
  de una sola pasada y solo los que se entregan: una llave suelta en un ejemplo no rompe nada.
- Si falta un texto en el idioma activo, sale en español. El programa no se cae por una traducción que falta.
- Las constantes de texto de un módulo conservan su nombre. Cada una se registra con ``constantes()`` y ``usar()``
  la vuelve a armar en el idioma nuevo: el código y las pruebas las siguen usando por su nombre.
- Lo que se **lee** (rótulos de un archivo, un sí, un no) se entiende en todos los idiomas a la vez:
  ``en_todos()`` y ``lectura_todos()``; un texto armado con varios, ``en_cada_idioma()``. Lo que depende de la
  gramática de un idioma, solo en ese: ``lectura()``.

Este módulo no importa nada del resto del paquete: cualquiera lo puede importar sin dar vueltas.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).resolve().parent / "locales"
BASE = "es"                       # el original: lo que se muestra si falta una traducción
PUBLICADOS = ("es",)              # los idiomas que se ofrecen al instalar; `existentes()` son los que tienen carpeta
NOMBRES = {"en": "English", "es": "Español", "pt": "Português"}
# Formas en que una persona escribe el idioma. Las claves van sin tildes y en minúsculas.
ALIAS = {
    "en": "en", "eng": "en", "english": "en", "ingles": "en", "inglês": "en",
    "es": "es", "esp": "es", "spa": "es", "espanol": "es", "español": "es", "spanish": "es", "castellano": "es",
    "espanhol": "es",
    "pt": "pt", "por": "pt", "ptbr": "pt", "portugues": "pt", "português": "pt", "portuguese": "pt",
    "brasileiro": "pt", "brazilian": "pt",
}

_PAQUETE = RAIZ                   # donde vienen los textos con el programa; `RAIZ` se puede cambiar en una prueba
_activo = BASE
_leido_de = RAIZ
_mensajes: dict[tuple[str, str], dict] = {}
_lecturas: dict[tuple, dict] = {}
_plantillas: dict[tuple[str, str], str | None] = {}
_constantes: list[tuple[dict, str, Callable]] = []
_vuelta = 0                       # sube cada vez que se olvida lo leído: lo que se armó con eso ya no vale
_DATO = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


# ------------------------------------------------------------------ qué idiomas hay y cuál está activo
def existentes() -> tuple[str, ...]:
    """Los idiomas que tienen carpeta de mensajes, con el español primero."""
    try:
        found = sorted(p.name for p in RAIZ.iterdir() if (p / "mensajes").is_dir())
    except OSError:
        found = []
    return tuple([BASE] * (BASE in found) + [x for x in found if x != BASE])


def disponibles() -> tuple[str, ...]:
    """Los idiomas que se ofrecen: están publicados y tienen su carpeta."""
    here = existentes()
    return tuple(x for x in PUBLICADOS if x in here)


def normalizar(valor) -> str | None:
    """El código de idioma (`es`, `en`, `pt`) de lo que escribió la persona, o None si no es ninguno que exista.

    Acepta el código, el código con región (`pt-BR`, `es_CL`) y el nombre (`english`, `Português`).
    """
    raw = str(valor or "").strip().lower()
    if not raw:
        return None
    here = existentes()
    if raw in here:
        return raw
    head = re.split(r"[-_.@ ]", raw, maxsplit=1)[0]
    code = ALIAS.get(raw) or ALIAS.get(raw.replace("-", "").replace("_", "")) or (head if head in here else ALIAS.get(head))
    return code if code in here else None


def activo() -> str:
    return _activo


def usar(idioma: str) -> str:
    """Fija el idioma del proceso y vuelve a armar las constantes de texto. Devuelve el que quedó.

    Un idioma que no existe deja el español. Si el idioma no cambia, no toca nada.
    """
    global _activo
    nuevo = normalizar(idioma) or BASE
    if nuevo != _activo:
        _activo = nuevo
        rearmar()
    return _activo


def rearmar() -> None:
    """Vuelve a armar todas las constantes registradas, en el orden en que se registraron."""
    for espacio, nombre, armar in _constantes:
        espacio[nombre] = armar()


def recargar() -> None:
    """Olvida lo leído del disco y rearma las constantes. Para las pruebas que cambian la carpeta de idiomas."""
    _olvidar()
    rearmar()


def _olvidar() -> None:
    global _leido_de, _vuelta
    _mensajes.clear()
    _lecturas.clear()
    _plantillas.clear()
    _leido_de = RAIZ
    _vuelta += 1


def _al_dia() -> None:
    """Si cambió la carpeta de idiomas, lo leído de la anterior ya no vale."""
    if _leido_de != RAIZ:
        _olvidar()


# ------------------------------------------------------------------ lo que se muestra
def _leer(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _catalogo(idioma: str, modulo: str) -> dict:
    _al_dia()
    key = (idioma, modulo)
    if key not in _mensajes:
        _mensajes[key] = _leer(RAIZ / idioma / "mensajes" / f"{modulo}.json")
    return _mensajes[key]


def _llenar(valor: str, datos: dict) -> str:
    return _DATO.sub(lambda m: str(datos[m.group(1)]) if m.group(1) in datos else m.group(0), valor)


def _buscar(clave: str, idioma: str) -> str | None:
    modulo, _, nombre = clave.partition(".")
    valor = _catalogo(idioma, modulo).get(nombre)
    return valor if isinstance(valor, str) else None


def texto(clave: str, /, **datos) -> str:
    """El texto de esa clave en el idioma activo, con sus datos. Si falta, en español."""
    valor = _buscar(clave, _activo)
    if valor is None and _activo != BASE:
        valor = _buscar(clave, BASE)
    if valor is None:
        return f"[{clave}]"                      # no debería pasar: una prueba revisa que toda clave usada exista
    return _llenar(valor, datos) if datos else valor


def hay(clave: str) -> bool:
    return _buscar(clave, BASE) is not None


def en_todos(clave: str, /, **datos) -> tuple[str, ...]:
    """El mismo texto en cada idioma que existe, sin repetir y con el español primero. Sirve para leer."""
    out: list[str] = []
    for idioma in existentes():
        valor = _buscar(clave, idioma)
        if valor is not None:
            valor = _llenar(valor, datos) if datos else valor
            if valor not in out:
                out.append(valor)
    return tuple(out)


def en_cada_idioma(armar: Callable) -> tuple:
    """Lo que devuelve ``armar()`` con los textos de cada idioma que existe, sin repetir y con el español primero.

    Para reconocer un texto compuesto (varios ``texto()`` juntos) que el programa escribió antes, sin saber en qué
    idioma: la cabecera de un archivo, por ejemplo. Dentro de ``armar`` los textos se piden con ``texto()``. Las
    constantes registradas no se tocan: siguen en el idioma activo, que al salir es el mismo de antes.
    """
    global _activo
    antes, out = _activo, []
    try:
        for idioma in existentes():
            _activo = idioma
            valor = armar()
            if valor not in out:
                out.append(valor)
    finally:
        _activo = antes
    return tuple(out)


def plantilla(nombre: str, /, **datos) -> str:
    """Un texto largo de ``plantillas/`` (con su extensión: ``reglas.md``) en el idioma activo; si falta, en español."""
    _al_dia()
    for idioma in dict.fromkeys((_activo, BASE)):
        key = (idioma, nombre)
        if key not in _plantillas:
            try:
                _plantillas[key] = (RAIZ / idioma / "plantillas" / nombre).read_text(encoding="utf-8")
            except OSError:
                _plantillas[key] = None
        if _plantillas[key] is not None:
            return _llenar(_plantillas[key], datos) if datos else _plantillas[key]
    return f"[{nombre}]"


def count(n, one: str, many: str) -> str:
    """Una cantidad con su nombre: con una, el primer texto («una etapa»); con otra cantidad, el segundo («2 etapas»).

    Los dos textos llegan enteros, el segundo ya con su número: cada idioma pone el número donde va."""
    return one if n == 1 else many


def constantes(espacio: dict, modulo: str) -> Callable:
    """Registro de las constantes de texto de un módulo. Uso, una vez por módulo::

        _K = constantes(globals(), "cards")
        SHOW = _K("SHOW")                                   # el texto `cards.show`
        MODE_LABEL = _K("MODE_LABEL", lambda: {"paso": texto("cards.mode_label.paso"), ...})

    La constante queda con su valor en el idioma activo y ``usar()`` la vuelve a armar cuando el idioma cambia.
    Una constante que se arma a partir de otra registrada también se registra, después de ella.
    """
    def constante(nombre: str, armar: Callable | None = None):
        if armar is None:
            clave = f"{modulo}.{nombre.lstrip('_').lower()}"
            armar = lambda: texto(clave)                                     # noqa: E731
        _constantes.append((espacio, nombre, armar))
        return armar()
    return constante


# ------------------------------------------------------------------ lo que se lee
def _en(idioma: str, clave: str):
    """El valor de ``módulo.nombre[.sub]`` en ``lectura/<módulo>.json`` de ese idioma. None si no está."""
    _al_dia()
    modulo, _, resto = clave.partition(".")
    if (idioma, modulo) not in _lecturas:
        _lecturas[(idioma, modulo)] = _leer(RAIZ / idioma / "lectura" / f"{modulo}.json")
    nodo = _lecturas[(idioma, modulo)]
    for parte in resto.split("."):
        if not isinstance(nodo, dict) or parte not in nodo:
            return None
        nodo = nodo[parte]
    return nodo


def lectura(clave: str, idioma: str | None = None):
    """Una tabla de ``lectura/<módulo>.json`` del idioma activo (o del pedido); si falta, la del español.

    La clave es ``módulo.nombre``, como en ``texto()``. Para lo que depende de la gramática de un idioma: artículos,
    «y» y «o», las palabras del objetivo.
    """
    idioma = idioma or _activo
    valor = _en(idioma, clave)
    return _en(BASE, clave) if valor is None and idioma != BASE else valor


def lectura_todos(clave: str) -> tuple:
    """La unión de esa lista en todos los idiomas que existen, sin repetir y con el español primero.

    Para lo que la persona puede contestar en cualquier idioma: sí, no, «no sé», un rótulo de archivo.
    Un valor que no es lista cuenta como una lista de un elemento.
    """
    out: list = []
    for idioma in existentes():
        valor = _en(idioma, clave)
        if valor is None:
            continue
        for item in (valor if isinstance(valor, list) else [valor]):
            if item not in out:
                out.append(item)
    return tuple(out)


def armado(armar: Callable) -> Callable:
    """Guarda lo que un módulo arma con lo leído (un conjunto de palabras, una expresión regular). Uso::

        @armado
        def _lee():
            return {"si": frozenset(lectura_todos("decisions.si")), "rotulo": en_todos("decisions.render.detalle")}

    ``_lee()`` devuelve lo mismo, sin volver a armarlo, mientras no cambie el idioma activo ni lo leído del disco
    (``recargar()``, otra carpeta de idiomas). No es una constante de texto: no se registra y nadie la rearma; se
    pone al día sola la próxima vez que se pide. Sirve para lo que se lee en todos los idiomas a la vez, que no
    cambia con el idioma activo y por eso no puede ir en ``constantes()``.
    """
    guardado: dict = {}

    def pedir():
        _al_dia()
        clave = (_vuelta, _activo)
        if guardado.get("clave") != clave:
            guardado["valor"] = armar()
            guardado["clave"] = clave
        return guardado["valor"]
    return pedir


# ------------------------------------------------------------------ los agentes de cada idioma
def carpeta_skills(idioma: str | None = None) -> Path:
    """La carpeta de skills del idioma pedido (o del activo). Si ese idioma no trae skills, la del español."""
    pedido = (normalizar(idioma) or BASE) if idioma else _activo
    for path in (RAIZ / pedido / "skills", RAIZ / BASE / "skills"):
        if path.is_dir():
            return path
    return _PAQUETE / BASE / "skills"
