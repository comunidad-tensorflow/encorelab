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

De dónde sale el idioma (sección 4 de ``i18n/PLAN.md``). Se guarda en dos lugares y hay dos órdenes para decidir:

- El **proyecto** lo guarda en ``.encorelab/state.json``, campo ``lang``. Sin el campo, el proyecto es español.
- El **computador** lo guarda en ``~/.encorelab/lang``: una línea con el código. Lo leen también los instaladores.
- ``decidir("computador")`` es el orden de ``encorelab setup``: ``--lang``, la variable ``ENCORELAB_LANG``, el
  guardado en el computador y, si nada lo dice, español. ``decidir("proyecto", carpeta)`` es el de todo lo demás: el
  del proyecto si ya está preparado, ``--lang``, la variable, el del computador y español. La pregunta va entre el
  último guardado y el español, y la hace quien llama: aquí no se le pregunta nada a nadie.
- Un idioma que tiene carpeta y no está en ``PUBLICADOS`` es, para todos esos orígenes, como si no existiera
  (``publicado()``). Lo guardado no se reescribe por eso: el día que se publique vuelve a valer.

Este módulo no importa nada del resto del paquete: cualquiera lo puede importar sin dar vueltas.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).resolve().parent / "locales"
BASE = "es"                       # el original: lo que se muestra si falta una traducción
PUBLICADOS = ("es",)              # los idiomas que se ofrecen al instalar; `existentes()` son los que tienen carpeta
NOMBRES = {"en": "English", "es": "Español", "pt": "Português"}
# Formas en que una persona escribe el idioma, en minúsculas. Cada forma va como se escribe: con tilde y sin tilde son
# dos claves, porque `normalizar` no quita las tildes. La tilde escrita como carácter aparte sí se junta con su letra.
# `hooks/check_policy.py` corre suelto y lleva una copia de esta tabla (`LANG_NAMES`): una prueba pide que sean iguales.
ALIAS = {
    "en": "en", "eng": "en", "english": "en", "ingles": "en", "inglés": "en", "inglês": "en",
    "es": "es", "esp": "es", "spa": "es", "espanol": "es", "español": "es", "spanish": "es", "castellano": "es",
    "espanhol": "es",
    "pt": "pt", "por": "pt", "ptbr": "pt", "portugues": "pt", "portugués": "pt", "português": "pt",
    "portuguese": "pt", "brasileiro": "pt", "brazilian": "pt",
}

VARIABLE = "ENCORELAB_LANG"       # el idioma por una variable del entorno: vale si está publicado
CARPETA_PROYECTO = ".encorelab"   # la carpeta del proyecto y la del usuario se llaman igual (`encorelab.ENCORE_DIR`)
ARCHIVO = "lang"                  # ~/.encorelab/lang: el idioma del computador
# De dónde puede salir el idioma, en palabras que no dependen del idioma. `pregunta` lo pone quien pregunta.
ORIGENES = ("proyecto", "opcion", "variable", "computador", "pregunta", "defecto")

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


def _escrito(valor) -> str:
    """Lo escrito, en minúsculas, sin espacios alrededor y con cada tilde junto a su letra («e» + tilde suelta es «é»)."""
    return unicodedata.normalize("NFC", str(valor or "")).strip().lower()


def normalizar(valor) -> str | None:
    """El código de idioma (`es`, `en`, `pt`) de lo que escribió la persona, o None si no es ninguno que exista.

    Acepta el código, el código con región (`pt-BR`, `es_CL`) y el nombre (`english`, `Português`). Mira si el idioma
    existe, no si está publicado: para un idioma que viene de afuera (un comando, una variable, un archivo) se usa
    ``publicado()``.
    """
    raw = _escrito(valor)
    if not raw:
        return None
    here = existentes()
    if raw in here:
        return raw
    head = re.split(r"[-_.@ ]", raw, maxsplit=1)[0]
    code = ALIAS.get(raw) or ALIAS.get(raw.replace("-", "").replace("_", "")) or (head if head in here else ALIAS.get(head))
    return code if code in here else None


def conocido(valor) -> str | None:
    """`es`, `en` o `pt` si lo escrito nombra uno de los tres, tenga o no su carpeta en este paquete. None si no.

    Para nombrar un idioma que el programa no habla todavía: el `chat_language` de un proyecto puede ser `pt` aunque
    los mensajes en portugués no estén.
    """
    raw = _escrito(valor)
    head = re.split(r"[-_.@ ]", raw, maxsplit=1)[0]
    return ALIAS.get(raw) or ALIAS.get(raw.replace("-", "").replace("_", "")) or ALIAS.get(head)


def publicado(valor) -> str | None:
    """El código de lo escrito si es un idioma de los que se ofrecen (`disponibles()`). None si no lo es.

    Es lo que vale para todo lo que viene de afuera: `--lang`, `encorelab lang <idioma>`, la respuesta a la pregunta,
    la variable ``ENCORELAB_LANG``, el idioma guardado en el computador y el anotado en un proyecto.
    """
    code = normalizar(valor)
    return code if code in disponibles() else None


def opciones() -> tuple[str, ...]:
    """Los idiomas que se ofrecen, en el orden de la pregunta: por código (English, Español, Português)."""
    return tuple(sorted(disponibles()))


def nombre(idioma: str) -> str:
    """Cómo se llama un idioma en ese mismo idioma (`Português`). De uno sin nombre anotado, su código."""
    return NOMBRES.get(idioma, idioma)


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


def en_idioma(idioma: str, armar: Callable):
    """Lo que devuelve ``armar()`` con los textos de ese idioma, sin cambiar el idioma del proceso.

    Para escribir algo en un idioma que no es el activo: una palabra de la pregunta del idioma en cada uno de los
    que se ofrecen, o las reglas de un proyecto que está en otro idioma. Dentro de ``armar`` los textos se piden con
    ``texto()`` y ``plantilla()``. Las constantes registradas no se tocan: siguen en el idioma activo.
    """
    global _activo
    antes = _activo
    try:
        _activo = normalizar(idioma) or BASE
        return armar()
    finally:
        _activo = antes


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


def medida(x) -> str:
    """Una medida con decimales (la complejidad, un índice, cuánto cambió) con el signo decimal del idioma activo.

    En español lleva punto, como siempre se mostró, y los tokens llevan coma: por eso es otra entrada de la tabla
    (``lectura/cards.json`` → ``numeros``). Lo que no es un número (``None``) sale como lo escribe Python.
    """
    marca = lectura("cards.numeros.decimal_medidas")
    return str(x).replace(".", marca) if isinstance(marca, str) and marca else str(x)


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
    """La carpeta de skills del idioma pedido (o del activo). Si ese idioma no trae skills, la del español.

    La del español puede no estar: un paquete exportado en otro idioma lleva solo las suyas. Para instalar, poner al
    día o saber qué agentes existen se usa ``carpeta_agentes``, que ahí da la que sí viaja.
    """
    pedido = (normalizar(idioma) or BASE) if idioma else _activo
    for path in (RAIZ / pedido / "skills", RAIZ / BASE / "skills"):
        if path.is_dir():
            return path
    return _PAQUETE / BASE / "skills"


def carpeta_agentes(idioma: str | None = None) -> Path:
    """De dónde se copian los agentes para ese idioma (o el activo): ``carpeta_skills`` o, si no está, la que viaja.

    Un paquete exportado lleva las skills de un solo idioma (``encorelab export --lang``). Ahí no hay otras: valen para
    cualquier proyecto, esté en el idioma que esté. Si no viaja ninguna (el paquete para claude.ai), devuelve la ruta
    donde irían las del español, que no existe. ``export`` no usa esta función: pedirle un idioma cuyos agentes no
    están es un error, no un paquete con los de otro.
    """
    suya = carpeta_skills(idioma)
    if not suya.is_dir():
        for code in existentes():
            if (RAIZ / code / "skills").is_dir():
                return RAIZ / code / "skills"
    return suya


def _exportado() -> bool:
    """¿Este programa viaja dentro de un plugin o del paquete de claude.ai? Ahí va junto a su lanzador, ``run.py``."""
    return (Path(__file__).resolve().parent.parent / "run.py").is_file()


def _del_lanzador() -> str | None:
    """El idioma que ``encorelab export`` dejó anotado en el lanzador (``run.py``) de este paquete. None si no lo dice."""
    try:
        codigo = (Path(__file__).resolve().parent.parent / "run.py").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    dice = re.search(rf'\["{VARIABLE}"\] = .* or "([^"]+)"', codigo)
    return publicado(dice.group(1)) if dice else None


def del_paquete() -> str | None:
    """El idioma en que se exportó este paquete. None en una instalación normal, que trae las skills de todos.

    Lo dice su lanzador. No basta con mirar qué skills viajan: un idioma que todavía no tiene las suyas se exporta
    con las del español, y el paquete para claude.ai no lleva ninguna. Si el lanzador no lo dice (un paquete de
    antes), es el de la carpeta de skills que viaja o, sin ninguna, el de la variable ``ENCORELAB_LANG``.
    """
    traen = [x for x in existentes() if (RAIZ / x / "skills").is_dir()]
    if _exportado():
        return _del_lanzador() or (traen[0] if traen else publicado(os.environ.get(VARIABLE)) or BASE)
    return traen[0] if traen and not carpeta_skills(BASE).is_dir() else None


def no_viaja(idioma: str) -> bool:
    """¿Se pide un idioma cuyas skills no vienen en este paquete exportado?

    En una instalación normal nunca: un idioma que todavía no tiene skills propias usa las del español.
    """
    suyo = del_paquete()
    return suyo is not None and idioma != suyo


def variable_distinta(idioma: str) -> str | None:
    """El idioma que dice ``ENCORELAB_LANG`` si no es ``idioma``. None si no está puesta, dice lo mismo o no vale."""
    puesta = publicado(os.environ.get(VARIABLE))
    return puesta if puesta != idioma else None


# ------------------------------------------------------------------ de dónde sale el idioma
def carpeta_usuario() -> Path:
    """La carpeta del usuario: la misma de ``global_setup.home()``. ``ENCORELAB_HOME`` la reemplaza."""
    return Path(os.environ.get("ENCORELAB_HOME") or Path.home()).expanduser()


def archivo_computador() -> Path:
    """``~/.encorelab/lang``: donde queda el idioma del computador."""
    return carpeta_usuario() / CARPETA_PROYECTO / ARCHIVO


def _texto_de(datos: bytes) -> str:
    """El texto de un archivo corto, lo haya guardado quien lo haya guardado (PowerShell 5.1 escribe UTF-16)."""
    if datos[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return datos.decode("utf-16", errors="replace")
    return datos.decode("utf-8-sig", errors="replace")


def del_computador() -> str | None:
    """El idioma guardado en el computador. None si no hay archivo o si lo que dice no es un idioma publicado."""
    try:
        lineas = _texto_de(archivo_computador().read_bytes()).split()
    except (OSError, RuntimeError):                # RuntimeError: este usuario no tiene carpeta (un contenedor)
        return None
    return publicado(lineas[0]) if lineas else None


def guardar_computador(idioma: str) -> Path:
    """Deja ``idioma`` como el del computador: una línea con el código y un salto de línea. Devuelve el archivo.

    Se escribe de una vez (archivo temporal y cambio de nombre): un comando cortado no lo deja a medias. Con un
    idioma que no está publicado lanza ``ValueError`` y no escribe nada.
    """
    code = publicado(idioma)
    if not code:
        raise ValueError(str(idioma))
    path = archivo_computador()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp-{os.getpid()}")
    try:
        tmp.write_bytes(f"{code}\n".encode("ascii"))
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return path


def borrar_computador() -> bool:
    """Quita el idioma guardado en el computador. True si había un archivo y se borró."""
    try:
        archivo_computador().unlink()
    except OSError:
        return False
    return True


def _json_de(path: Path):
    """El objeto JSON de un archivo. None si no se puede leer o no es un objeto."""
    try:
        data = json.loads(path.read_bytes())       # desde bytes: vale con BOM y en UTF-16
    except (OSError, ValueError, RecursionError):  # ValueError: no es JSON o no es texto
        return None
    return data if isinstance(data, dict) else None


def del_proyecto(raiz) -> str | None:
    """El idioma del proyecto de esa carpeta. None si la carpeta no está preparada (no tiene ``state.json``).

    Lo dice el campo ``lang`` de ``.encorelab/state.json``. Sin el campo, o con un idioma que no está publicado,
    el proyecto es español: así sigue uno de la 1.7.0, sin que nadie haga nada. Si ``state.json`` está dañado, el
    idioma se recupera del registro de lo instalado (``.encorelab/manifest.json``), que también lo anota.
    """
    return anotado_en(raiz)[0]


def anotado_en(raiz) -> tuple[str | None, str | None]:
    """El idioma del proyecto y qué archivo lo dice: ``(código, origen)``. Es ``del_proyecto`` con su explicación.

    Origen: ``estado`` (``state.json``), ``registro`` (``state.json`` está dañado y lo dice ``manifest.json``),
    ``danado`` (está dañado y nadie más lo dice: español), ``sin_anotar`` (no dice un idioma publicado: español) o
    None, con código None, si la carpeta no está preparada.
    """
    base = Path(raiz) / CARPETA_PROYECTO
    if not os.path.exists(base / "state.json"):    # `Path.exists` lanza si la carpeta no se puede abrir
        return None, None
    estado = _json_de(base / "state.json")
    if estado is None:
        code = publicado((_json_de(base / "manifest.json") or {}).get("lang"))
        return (code, "registro") if code else (BASE, "danado")
    code = publicado(estado.get("lang"))
    return (code, "estado") if code else (BASE, "sin_anotar")


def decidir(ambito: str = "proyecto", raiz=None, pedido=None) -> tuple[str, str]:
    """En qué idioma habla este comando y de dónde salió: ``(código, origen)``. No pregunta ni escribe nada.

    ``ambito``: ``"computador"`` para ``encorelab setup`` y ``"proyecto"`` para todo lo demás, con ``raiz`` = la
    carpeta del proyecto. ``pedido`` es lo que vino en ``--lang``. Solo valen los idiomas publicados, vengan de donde
    vengan: otro se ignora aquí, y si vino en ``--lang``, quien llama da el error (``publicado(pedido)`` es None).

    El origen es uno de ``ORIGENES``: ``proyecto`` (el proyecto ya está preparado), ``opcion`` (``--lang``),
    ``variable`` (``ENCORELAB_LANG``), ``computador`` (el guardado) o ``defecto`` (nadie eligió: español). Con
    ``defecto``, quien puede preguntar pregunta y pone ``pregunta``.
    El computador nunca mira el proyecto.
    """
    if ambito != "computador" and raiz is not None:
        suyo = del_proyecto(raiz)
        if suyo:
            return suyo, "proyecto"
    for valor, origen in ((publicado(pedido), "opcion"), (publicado(os.environ.get(VARIABLE)), "variable"),
                          (del_computador(), "computador")):
        if valor:
            return valor, origen
    return BASE, "defecto"


# Idioma principal de Windows (los diez bits bajos de su número de idioma) → código.
_WINDOWS = {0x09: "en", 0x0A: "es", 0x16: "pt"}


def _de_windows() -> str:
    """El idioma de las pantallas de Windows, como código. Vacío fuera de Windows, o si no es uno de los tres."""
    if os.name != "nt":
        return ""
    try:
        import ctypes
        return _WINDOWS.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "")
    except Exception:
        return ""


def _del_sistema() -> str:
    """Lo que el sistema operativo dice de su idioma: la primera de ``LC_ALL``, ``LC_MESSAGES`` y ``LANG`` que tenga
    algo (el mismo orden que miran los instaladores) y, en Windows sin ninguna, el idioma de sus pantallas."""
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(variable):
            return os.environ[variable]
    return _de_windows()


def _viene_de_antes() -> bool:
    """¿Este computador ya tiene EncoreLab (``~/.encorelab/global.json``) y nadie eligió nunca su idioma?"""
    try:
        return archivo_computador().with_name("global.json").is_file() and del_computador() is None
    except (OSError, RuntimeError):                # RuntimeError: este usuario no tiene carpeta
        return False


def sugerido() -> str:
    """La opción que la pregunta del idioma muestra marcada: el idioma del sistema si es uno de los que se ofrecen.

    Solo sugiere, nunca decide: donde no se pregunta, el idioma es español. Si el del sistema no se reconoce o no
    se ofrece, la marcada es Español. También lo es en un computador que viene de la 1.7.0 (ya tiene los comandos de
    usuario y ningún idioma guardado): ahí EncoreLab habla español, y un Enter deja todo igual. Los instaladores
    marcan la misma.
    """
    return BASE if _viene_de_antes() else publicado(_del_sistema()) or BASE
