"""Decisiones tomadas sin preguntar: el agente decide, el kernel lo deja escrito y la persona responde después.

En piloto automático y en etapa autónoma ningún agente pregunta ni espera una respuesta; en paso a paso pregunta solo
lo decisivo. Cada vez que en vez de preguntar algo lo resuelve por su cuenta, el agente elige **la opción que mejor sirve al objetivo del brief** (la que da el mejor
análisis o el mejor resultado), la registra con ``encorelab decide add`` y sigue::

    D-003 · datos · encore-dba · impacto alto
            pregunta: ¿Cuánto pesa la tabla pedidos y cuánto crece?
            decisión: diseñar para más de 10 millones de filas, con particionado por fecha
            por qué:  es el supuesto que no deja corta la base nueva; si pesa menos, el costo extra es bajo

- ``.encorelab/decisions.json``                 lo que lee la máquina (solo se escribe con ``encorelab decide``).
- ``.encorelab/decisions.json.bak``             copia de la última versión buena, por si el archivo se daña.
- ``<output>/memoria/decisiones-piloto.md``     lo que lee la persona: cada decisión, sus opciones y su porqué, con un
  campo «Tu respuesta» que ella llena ahí mismo. El kernel lo conserva cada vez que vuelve a escribir el archivo.

Si la decisión resuelve un 🔴 cacho (``--claim``), el kernel lo pasa a 🟡 «al ojímetro» con el supuesto anotado: nunca
queda 🟢 sin evidencia. La persona revisa cuando quiera::

    encorelab decide review --from-file                     # aplica lo que respondió en el archivo
    encorelab decide review D-003 --ok
    encorelab decide review D-001 D-002 D-005 --ok          # varias a la vez
    encorelab decide review --ok --pending --impact bajo    # todas las de bajo impacto que falten
    encorelab decide review D-003 --change "pesa 200 mil filas y no crece" --note "dato del DBA"

Una decisión cambiada queda «por aplicar» hasta que el agente deja constancia de que la aplicó::

    encorelab decide applied D-003 --note "tabla sin particiones; ajusté el modelo y la migración"

Por etapas (paso a paso o etapa autónoma) se aplica en el ciclo en curso: la persona responde entre etapas y la
siguiente parte de lo que indicó. En piloto automático, o con el ciclo concluido, entra en el siguiente encore
(``/encoreloop evolve``): el vuelo no se rehace. El ciclo no concluye con cambios sin esa constancia, y si la compuerta
se fuerza, lo que falte pasa al siguiente. El kernel nunca da por aplicado lo que nadie dijo que aplicó.

El registro no se pierde. Cada escritura es completa o no ocurre (archivo temporal y reemplazo), un candado evita que
dos procesos escriban a la vez, un archivo que no se puede leer nunca se sobrescribe y los ids no se reutilizan
aunque las decisiones confirmadas pasen al archivo del ciclo (``.encorelab/cycles/NN/decisions.json``).
"""
from __future__ import annotations

import contextlib
import json
import os
import random
import re
import stat
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR
from .hooks.check_policy import cycle_running
from .routes import phase_name
from .state.machine import work_mode
from .idioma import armado, constantes, en_todos, lectura_todos, texto

_K = constantes(globals(), "decisions")

FILE = f"{ENCORE_DIR}/decisions.json"
BACKUP = FILE + ".bak"
LOCK = f"{ENCORE_DIR}/decisions.lock"
LOCK_WAIT = 20.0        # segundos que un comando espera su turno antes de avisar
LOCK_STALE = 30.0       # un candado más viejo que esto es de un proceso que murió: se retira
REPORT = "decisiones-piloto.md"
IMPACTS = ("alto", "medio", "bajo")
STATUSES = ("pendiente", "confirmada", "cambiada")
ICON = {"pendiente": "○", "confirmada": "🟢", "cambiada": "🟡"}
LABEL = _K("LABEL", lambda: {"pendiente": texto("decisions.label.pendiente"),
    "confirmada": texto("decisions.label.confirmada"), "cambiada": texto("decisions.label.cambiada")})
# Cómo se muestra el impacto. La clave (`alto`) es lo que se guarda y lo que se escribe en `--impact`.
IMPACT_NAME = _K("IMPACT_NAME", lambda: {"alto": texto("decisions.impact_name.alto"),
    "medio": texto("decisions.impact_name.medio"), "bajo": texto("decisions.impact_name.bajo")})
ID_RE = re.compile(r"D-\d{3,}")
CRITERION = _K("CRITERION")
NEXT_ENCORE = "/encoreloop evolve"


def impact_name(impact):
    """Cómo se muestra un impacto. Uno que no se conoce (o ninguno) sale tal cual."""
    return IMPACT_NAME.get(impact, impact) if isinstance(impact, str) else impact


class DamagedLog(ValueError):
    """El registro de decisiones existe pero no se puede leer, o desapareció dejando un respaldo: no se sobrescribe."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_bytes())      # desde bytes: vale con BOM y en UTF-16 (lo que guarda PowerShell 5.1)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _state(root: Path) -> dict:
    st = _read_json(Path(root) / ENCORE_DIR / "state.json")
    return st if isinstance(st, dict) else {}


# ------------------------------------------------------------------ leer sin perder nada
def _parse(p: Path) -> list[dict] | None:
    """Las decisiones de un archivo, o None si no se puede leer como registro de decisiones."""
    data = _read_json(p)
    items = data.get("decisions") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return None
    for d in items:
        if not (isinstance(d, dict) and ID_RE.fullmatch(str(d.get("id", ""))) and isinstance(d.get("question"), str)
                and isinstance(d.get("chosen"), str)):
            return None
    return items


def _inspect(root: Path) -> tuple[list[dict], str | None]:
    """(decisiones, problema). Distingue «todavía no hay registro» de «el registro está dañado o lo borraron»."""
    p, bak = Path(root) / FILE, Path(root) / BACKUP
    saved = _parse(bak) if bak.exists() else None
    if not p.exists():
        if saved:
            return [], (texto("decisions.inspect.falta_pero_guarda_decision_es",
                  file=FILE, backup=BACKUP, n_saved=len(saved)))
        return [], None
    items = _parse(p)
    if items is None:
        how = (texto("decisions.inspect.restaura_el_respaldo_copia_sobre", backup=BACKUP,
            file=FILE) if saved is not None else
               texto("decisions.inspect.no_hay_respaldo_revisa_el"))
        return [], texto("decisions.inspect.esta_danado_y_no_lo", file=FILE, how=how)
    return items, None


def load(root: Path) -> list[dict]:
    """Las decisiones vivas. Si el registro está dañado devuelve una lista vacía: mira ``problem`` antes de escribir."""
    return _inspect(Path(root))[0]


def problem(root: Path) -> str | None:
    """Por qué no se puede confiar en el registro (dañado o borrado con respaldo), o None si está bien."""
    return _inspect(Path(root))[1]


def _load_for_write(root: Path) -> list[dict]:
    items, bad = _inspect(root)
    if bad:
        raise DamagedLog(bad)
    return items


def _archives(root: Path) -> list[tuple[str, list[dict]]]:
    """Decisiones archivadas al cerrar cada ciclo: [(«01», [...]), …]."""
    out = []
    try:
        files = sorted((Path(root) / ENCORE_DIR / "cycles").glob("*/decisions.json"))
    except OSError:
        files = []
    for f in files:
        out.append((f.parent.name, _parse(f) or []))
    return out


def _next_id(root: Path, items: list[dict]) -> str:
    """El id siguiente al mayor que haya existido: cuenta el registro vivo y los archivos de los ciclos."""
    seen = [d for _, arch in _archives(root) for d in arch] + list(items)
    nums = [int(str(d["id"])[2:]) for d in seen if ID_RE.fullmatch(str(d.get("id", "")))]
    # y el informe: si el registro se borró (`agents uninstall` conserva los documentos), una respuesta escrita para
    # la D-001 anterior no puede terminar firmando otra decisión con el mismo número
    lines = _report_text(root).splitlines()
    nums += [int(did[2:]) for did in (_decision_head(lines, i) for i in range(len(lines))) if did]
    return f"D-{(max(nums) + 1) if nums else 1:03d}"


# ------------------------------------------------------------------ escribir sin pisarse
def _atomic_write(path: Path, text: str) -> None:
    """Escribe el archivo completo o no lo toca: temporal en la misma carpeta y ``os.replace``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError:
        mode = 0o644
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            with contextlib.suppress(OSError):
                os.fsync(fh.fileno())
        with contextlib.suppress(OSError):
            os.chmod(tmp, mode)
        for attempt in range(60):          # en Windows el reemplazo falla mientras otro proceso lee el destino
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 59:
                    raise
                time.sleep(0.05)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


@contextlib.contextmanager
def _locked(root: Path):
    """Un solo proceso a la vez lee, cambia y escribe el registro.

    El candado es un archivo creado en exclusiva. Quien lo encuentra espera su turno; si el candado es de un proceso
    que murió (lleva más de ``LOCK_STALE`` segundos) lo retira y sigue.
    """
    lock = Path(root) / LOCK
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            pass
        except PermissionError:                         # en Windows, mientras otro proceso lo está borrando
            if not lock.exists() and not os.access(str(lock.parent), os.W_OK):
                # no hay candado y la carpeta no deja escribir: esperar no lo arregla
                raise ValueError(texto("decisions.locked.no_puedo_escribir_en_sin", parent=lock.parent)) from None
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE:
                lock.unlink()
                continue
        except OSError:
            pass                                        # desapareció entre medio: se intenta de nuevo
        if time.monotonic() > deadline:
            raise ValueError(texto("decisions.locked.otro_proceso_esta_escribiendo_las"))
        time.sleep(0.01 + 0.04 * random.random())
    try:
        with contextlib.suppress(OSError):
            os.write(fd, f"{os.getpid()} {_now()}\n".encode("utf-8"))
        os.close(fd)
        yield
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


def _dump(items: list[dict]) -> str:
    return json.dumps({"schema": "encorelab.decisions/1", "decisions": items}, indent=2, ensure_ascii=False) + "\n"


def _save(root: Path, items: list[dict], answered: tuple[str, ...] | list[str] = ()) -> None:
    """Guarda el registro y su respaldo. Se llama con el candado tomado y después de ``_load_for_write``.

    ``answered``: decisiones cuya respuesta escrita en el archivo ya se aplicó; las demás respuestas se conservan.
    """
    text = _dump(items)
    _atomic_write(Path(root) / FILE, text)
    with contextlib.suppress(OSError):                  # el respaldo es la última versión buena
        _atomic_write(Path(root) / BACKUP, text)
    _render(Path(root), items, answered)


# ------------------------------------------------------------------ lo que la persona responde en el archivo
# El informe se escribe en el idioma activo y se lee en todos: cada rótulo que el kernel escribe y después busca sale
# del mismo texto con que lo escribió (``en_todos``), y lo que la persona contesta (sí, no, «no sé») se entiende con
# las listas de ``locales/<idioma>/lectura/decisions.json`` de todos los idiomas juntas (``lectura_todos``). Aquí queda
# solo la estructura. En ese archivo, lo que está bajo «expresiones» son alternativas de expresión regular y se usan
# tal cual ({fin}: ahí termina la idea; {despues}: sigue un «después»); lo demás son palabras o frases literales.
# Dos reglas para quien escribe ese archivo en otro idioma: en «ok», «dato», «si», «no», «rechazo» y «relleno» cada
# entrada es una sola palabra (la respuesta se compara palabra por palabra; un visto bueno de varias palabras va en
# «expresiones.visto_bueno»), y una expresión no trae grupos con número o nombre ni marcas para toda la expresión
# (va «(?:…)» y «(?i:…)»): ver ``_expr``.
#
# Una respuesta termina solo donde el kernel escribe lo que sigue: el encabezado de otra decisión, una de sus secciones
# o la línea «Revisión». Cualquier otro título, lista o negrita es texto de la persona y se conserva.
_DATO = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_NUNCA = r"(?!)"                                         # una lista vacía no calza con nada (nunca con todo)
_SIN_MARCAS = re.compile("").flags                       # las marcas de una expresión que no pide ninguna
# el encabezado de una decisión con una marca de la persona («### ✅ D-001», «### D-001 (lista) · …»): ver ``find_head``
_MARKED_HEAD_RE = re.compile(r"^#{1,6}\s.*?\b(D-\d{3,})\b")
# cualquier título que nombre una decisión, esté en el idioma que esté: ver ``_foreign``
_ANY_HEAD_RE = re.compile(r"^\W*#{1,6}\s.*?\bD-\d{3,}\b")
_END = r"(?=$|\s*[,.;:(])"
_OK, _YES, _NO = "ok", "sí", "no"                        # marcas internas: no son texto y no cambian con el idioma


def _alt(words) -> str:
    """Alternativas literales para una expresión, la más larga primero."""
    words = sorted({str(w) for w in words if str(w).strip()}, key=lambda w: (-len(w), w))
    return "|".join(re.escape(w) for w in words) if words else _NUNCA


def _expr(items, **parts) -> str:
    """Alternativas que ya son expresiones (lectura «expresiones»), en su orden. Una que no compila se deja fuera:
    el programa no se cae por una tabla de lectura mal escrita. Tampoco entra una que compila sola pero rompe o cambia
    a las demás cuando se juntan: la que trae un grupo con número o con nombre («(…)», «(?P<n>…)»; va «(?:…)») o una
    marca para toda la expresión («(?i)», «(?x)»; va «(?i:…)»)."""
    good = []
    for item in items:
        item = str(item)
        for name, value in parts.items():
            item = item.replace("{" + name + "}", value)
        try:
            rx = re.compile(item)
        except re.error:
            continue
        if not rx.groups and rx.flags == _SIN_MARCAS:
            good.append(f"(?:{item})")
    return "|".join(good) if good else _NUNCA


def before_data(template: str) -> str:
    """Lo que un texto trae antes de su primer dato, sin espacios al final: «- **Tu respuesta:**»."""
    return _DATO.split(template, maxsplit=1)[0].rstrip()


def _bare(label: str) -> str:
    """El rótulo sin la viñeta ni la negrita: de «- **Tu respuesta:**», «Tu respuesta»."""
    return re.sub(r"[\s*_:]+$", "", re.sub(r"^[\s\-*+_]+", "", label))


# Un rótulo que en algún idioma quedó vacío, o sin texto propio antes de su dato, no sirve para reconocer nada: se
# deja fuera (None). Si entrara, calzaría con cualquier línea y cortaría las respuestas escritas en los demás idiomas.
def _head_rx(template: str) -> str | None:
    """La expresión del encabezado de una decisión, a partir del texto con que se escribe en un idioma."""
    parts = _DATO.split(template)                        # texto, dato, texto, dato…
    if len(parts) < 3 or parts[1] != "id" or not parts[0].strip() or not parts[2].strip():
        return None
    gap = r"\s+" if parts[2][:1].isspace() else r"\s*"   # «### {id} · …» o «### {id}: …»
    return re.escape(parts[0].rstrip()) + r"\s+(D-\d{3,})(?:" + gap + re.escape(parts[2].strip()) + r".*|\s*)"


def _section_rx(title: str) -> str | None:
    m = re.match(r"(#+)\s+(.+)$", title.strip())
    return re.escape(m.group(1)) + r"\s+" + re.escape(m.group(2)) if m else re.escape(title.strip()) or None


def _review_rx(template: str) -> str | None:
    parts = _DATO.split(template.rstrip())
    if not parts[0].strip():
        return None
    return re.escape(parts[0]) + ("".join(r"[^)]*" + re.escape(x) for x in parts[2::2]) if len(parts) > 1 else "")


def _answer_rx(template: str) -> tuple[re.Pattern, str] | None:
    """(expresión que lee la línea donde empieza la respuesta, lo que el texto trae después del dato)."""
    parts = _DATO.split(template, maxsplit=1)
    if not _bare(parts[0]):
        return None
    rx = re.compile(r"^\s*(?:[-*+]\s+)?[*_]*\s*" + re.escape(_bare(parts[0])) + r"\s*[*_]*\s*:\s*[*_]*\s?(.*)$", re.IGNORECASE)
    return rx, (parts[2].strip() if len(parts) > 2 else "")


class _Labels:
    """Los rótulos de ``decisiones-piloto.md`` en todos los idiomas que existen: con qué se reconoce cada parte del informe.

    Van aparte de ``_Reading`` porque ``encorelab resume`` lee el informe cada vez, casi siempre sin respuestas, y armar
    el vocabulario de todos los idiomas cuesta más que todo lo demás: eso se hace solo si hay una respuesta que entender.
    """

    def __init__(self):
        heads = [r"###\s+(D-\d{3,})\s*"] + [rx for t in en_todos("decisions.render.impacto") if (rx := _head_rx(t))]
        self.head = re.compile("^(?:" + "|".join(dict.fromkeys(heads)) + ")$")
        asked = en_todos("decisions.render.lo_que_habria_preguntado")
        answer = (*en_todos("decisions.render.tu_respuesta"), *en_todos("decisions.render.tu_respuesta_2"))
        self.fields = re.compile("^(?:" + _alt(before_data(t) for t in (*asked, *answer)) + ")")
        titles = (*en_todos("decisions.render.detalle"), *en_todos("decisions.render.respuestas_sin_aplicar"),
                  *en_todos("decisions.render.ciclos_anteriores"))
        some = lambda found: "|".join(dict.fromkeys(rx for rx in found if rx)) or _NUNCA
        self.section = re.compile("^(?:" + some(_section_rx(t) for t in titles) + r")\s*$")
        self.review = re.compile("^(?:" + some(_review_rx(t) for t in en_todos("decisions.render.revision")) + ")")
        self.answers = list({(a[0].pattern, a[1]): a for a in map(_answer_rx, answer) if a}.values())


class _Reading:
    """Lo que el kernel entiende en una respuesta (cómo empieza y qué quiere decir), con todos los idiomas que existen."""

    def __init__(self):
        later = "(?:" + _alt(lectura_todos("decisions.despues")) + r")\b"
        self.approves = re.compile(r"\b(?:" + _expr(lectura_todos("decisions.expresiones.visto_bueno")) + r")\b(?! (?:"
                                   + _alt(lectura_todos("decisions.no_es_visto_bueno_antes_de")) + r")\b)")
        self.phrases = (
            (re.compile(r"[✓✔✅👍👌]"), f" {_OK} "), (self.approves, f" {_OK} "),
            (re.compile(r"\b(?:" + _expr(lectura_todos("decisions.expresiones.si_con_enfasis")) + r")\b"), f" {_YES} "),
            (re.compile(r"\b(?:" + _alt(lectura_todos("decisions.cortesia")) + r")\b"), " "))
        # las listas pasan por lo mismo que la respuesta: así «I don't know» se escribe tal cual en su archivo
        words = lambda key_words: frozenset(" ".join(self.tokens(_plain(w))) for w in key_words) - {""}
        self.ok = words(lectura_todos("decisions.ok")) | {_OK}
        # …que además son datos corrientes: si la pregunta o una opción que no se eligió los nombra, no confirman
        self.data = words(lectura_todos("decisions.dato"))
        self.yes = words(lectura_todos("decisions.si")) | {_YES}
        self.no = words(lectura_todos("decisions.no")) | {_NO}
        self.reject = words(lectura_todos("decisions.rechazo"))
        self.filler = words(lectura_todos("decisions.relleno"))
        # Suenan a visto bueno, pero también pueden ser el dato («claro» es un tema visual y «ya» es una fecha): se pregunta
        self.vague = words(lectura_todos("decisions.vago"))
        self.unsure = words(lectura_todos("decisions.sin_respuesta"))
        # Las mismas dudas dichas de otra forma. «no se» sin tilde solo cuenta si ahí termina la idea: «no se migra» es un dato
        self.doubt = re.compile(r"^(?:(?:" + _expr(lectura_todos("decisions.expresiones.duda_antes")) + r")\s*,?\s+)*(?:"
                                + _expr(lectura_todos("decisions.expresiones.duda"), fin=_END, despues=later) + ")")
        # …salvo que además traigan un dato: «no estoy seguro, pero usa 30 días»
        self.has_value = re.compile(r"\d|\b(?:" + _expr(lectura_todos("decisions.expresiones.trae_dato")) + r")\b")
        # «¿Qué motor conviene?» no se responde con sí o no; «¿Hay base de datos?», sí. Ver ``_asks_for_data``
        sure, maybe = lectura_todos("decisions.pregunta.segura"), lectura_todos("decisions.pregunta.dudosa")
        self.sure_question = frozenset(str(w).lower() for w in sure)
        self.open_question = re.compile(r"^[¿\s]*(?:(?:" + _alt(lectura_todos("decisions.pregunta.antes")) + r")\s+)?("
                                        + _alt((*sure, *maybe)) + r")\b", re.IGNORECASE)
        # «¿seguimos adelante o esperamos?»: la palabra que separa dos alternativas, nunca la primera («O prazo está bom?»)
        self.either = re.compile(r"(?<=\w)\W+(?:" + _alt(lectura_todos("decisions.pregunta.alternativa")) + r")\s+(?=\w)")
        # con qué empieza lo decidido: una letra sola («s», «n») no cuenta al principio de una frase
        starts = [w for w in self.yes | self.no if len(w) > 1 and " " not in w]
        self.polarity = re.compile("(" + _alt(starts) + r")(?=\s*(?:$|[,.;:(])|\s+[-–—]\s)")

    def tokens(self, plain: str) -> list[str]:
        """Las palabras de un texto, con los vistos buenos («👍», «me parece bien») escritos como la marca ``ok``."""
        for pattern, new in self.phrases:
            plain = pattern.sub(new, plain)
        return re.findall(r"[^\W_]+", plain)


_rotulos, _lee = armado(_Labels), armado(_Reading)


def find_head(lines: list[str], i: int, exact: re.Pattern, marked: re.Pattern, fields: re.Pattern) -> str | None:
    """Id que abre el encabezado de la línea ``i``; None si no es uno del kernel.

    La persona puede marcarlo («✅», «respondida») y sigue siendo ese encabezado: se reconoce porque lo que viene
    debajo es un campo del kernel. Un título suyo que nombra otro id dentro de una respuesta no lo es.
    """
    m = exact.match(lines[i])
    if not m and (m := marked.match(lines[i])):
        below = next((x for x in lines[i + 1:] if x.strip()), "")
        m = m if fields.match(below) else None
    return next((g for g in m.groups() if g), None) if m else None      # ``exact`` trae un grupo por idioma


def _decision_head(lines: list[str], i: int) -> str | None:
    return find_head(lines, i, _rotulos().head, _MARKED_HEAD_RE, _rotulos().fields)


def _answer_start(line: str) -> tuple[str, str] | None:
    """Si en esa línea empieza una respuesta: (lo escrito ahí, lo que el rótulo de ese idioma trae después del dato)."""
    for rx, tail in _rotulos().answers:
        m = rx.match(line)
        if m:
            return m.group(1).strip(), tail
    return None


def _parse_answers(text: str) -> dict[str, str]:
    """``{id: respuesta}`` tal como la persona la escribió después de «Tu respuesta:», con sus líneas. Vacías no figuran."""
    out: dict[str, list[str]] = {}
    tails: dict[str, str] = {}
    did, open_ = None, False
    lines = text.splitlines()
    labels = _rotulos()
    for i, line in enumerate(lines):
        head = _decision_head(lines, i)
        if head or labels.section.match(line):
            did, open_ = head, False
            continue
        if did is None:
            continue
        start = None if open_ else _answer_start(line)
        if start:
            open_ = True
            out.setdefault(did, []).append(start[0])
            tails[did] = start[1]
        elif open_ and labels.review.match(line):
            open_ = False
        elif open_:                                     # la respuesta puede seguir en las líneas de abajo
            out[did].append(line.rstrip())
    joined = {k: "\n".join(v).rstrip() for k, v in out.items()}
    for k, tail in tails.items():                       # un idioma cuyo rótulo sigue después de la respuesta
        if tail and joined[k].endswith(tail):
            joined[k] = joined[k][:-len(tail)].rstrip()
    return {k: v for k, v in joined.items() if v.strip()}


def _foreign(text: str) -> bool:
    """¿El informe trae decisiones y ningún rótulo que este programa reconozca? Lo escribió un idioma que aquí no está:
    reescribirlo borraría lo que la persona respondió ahí, porque no se puede leer."""
    lines = text.splitlines()
    return (any(_ANY_HEAD_RE.match(x) for x in lines)
            and not any(_rotulos().fields.match(x) or _answer_start(x) for x in lines))


def read_text(path: Path) -> str | None:
    """Un archivo que pudo guardar una persona con cualquier editor: UTF-8 con o sin BOM, UTF-16 o el de Windows.

    ``None`` si no se puede leer: quien lo iba a reescribir tiene que saberlo para no borrar lo que trae.
    """
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    for enc in (("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252", "latin-1")):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def _report_text(root: Path) -> str:
    return read_text(report_path(root)) or ""


def unreadable(path: Path) -> bool:
    """¿El archivo está y no se puede leer? Entonces no se reescribe: puede traer respuestas de la persona."""
    return Path(path).exists() and read_text(path) is None


def _flat(text) -> str:
    """En una sola línea: un salto de línea en un campo no puede abrir otro campo del informe."""
    return " ".join(str(text or "").split())


def file_answers(root: Path) -> dict[str, str]:
    """Respuestas que la persona dejó escritas en ``decisiones-piloto.md`` y todavía no se aplican, en una línea."""
    return {k: _flat(v) for k, v in _parse_answers(_report_text(root)).items()}


_CURLY = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})      # el apóstrofo que pone el teléfono es el mismo apóstrofo


def _plain(text) -> str:
    text = unicodedata.normalize("NFC", str(text or "")).lower().translate(_CURLY)
    return " ".join(text.strip(" .,;:!¡*_`\"'«»“”„").split())


def _words(plain: str) -> list[str]:
    """Las palabras de una respuesta, con los vistos buenos («👍», «me parece bien») escritos como ``ok``."""
    return _lee().tokens(plain)


def _polarity(text) -> str | None:
    """``sí`` o ``no`` si el texto empieza respondiendo eso: «No, son archivos» sí, «No migrarlo» o «Si pasan 30 días» no."""
    m = _lee().polarity.match(_plain(text))
    return None if not m else _NO if m.group(1) in _lee().no else _YES


def is_doubt(answer: str) -> bool:
    """¿Dice que todavía no sabe, o devuelve una pregunta? Eso no responde nada: sigue pendiente y se puede suponer."""
    reading = _lee()
    plain = _plain(answer)
    words = " ".join(_words(plain))
    return (not words or words in reading.unsure or plain.endswith("?")
            or bool(reading.doubt.match(plain) and not reading.has_value.search(plain)))


def yes_no(text, yes=(), no=()) -> bool | None:
    """Lo que contestó la persona a una pregunta de sí o no: True, False, o None si no se entiende.

    Lee con el mismo vocabulario que las respuestas de ``decisiones-piloto.md``, en todos los idiomas a la vez: «ok»,
    «vale», «no, gracias» o «não» se entienden con cualquiera activo. ``yes`` y ``no`` son
    otras palabras que en esa pregunta son un sí o un no. Los de ``no`` («cancelar») valen solos: junto a otra palabra
    pueden decir lo contrario («don't stop»). Una duda, una pregunta de vuelta, un sí junto a un no («no está mal») o una
    palabra que no está en las listas no se adivinan: quien pregunta vuelve a preguntar.
    """
    reading = _lee()
    if is_doubt(text):
        return None
    words = _words(_plain(text))
    also, also_no = ({" ".join(_words(_plain(w))) for w in extra} - {""} for extra in (yes, no))
    if " ".join(words) in also | also_no:
        return " ".join(words) in also
    core = set(words) - reading.filler
    said, no, reject = core & (reading.ok | reading.yes | also), core & reading.no, core & reading.reject
    if not core or not core <= said | no | reject or sum(map(bool, (said, no, reject))) > 1:
        return None
    return bool(said)


def _asks_for_data(question) -> bool:
    """¿La pregunta pide un dato («¿Qué motor conviene?») y no un sí o un no («¿Hay base de datos?»)?

    Cuenta lo que se pregunta, no cómo parte la frase: en «Cuando se cancela un pedido, ¿se reembolsa?» la pregunta
    es «¿se reembolsa?». Si el texto parte preguntando, decide esa primera pregunta. Si antes hay texto (una
    condición, una explicación, una pregunta citada), el «sí» puede responder cualquiera de las que vengan: tienen
    que pedir un dato todas, y con tilde («El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?» es de sí o no).
    Donde no hay «¿» que diga dónde empieza («The old system does not refund. What do we do?»), la pregunta es lo que
    viene después del último punto, y vale la misma regla (y ahí un «sí» a secas no confirma: `_after_plain_text`).
    Ante la duda es de sí o no: ahí un «sí» se compara con lo decidido en vez de confirmarlo.
    """
    question = unicodedata.normalize("NFC", str(question or ""))
    parts = question.split("?")
    if len(parts) > 1 and "¿" not in parts[-1]:
        parts.pop()                                          # lo que queda después de la última pregunta
    asked = [q[max(q.find("¿"), 0):] for q in parts]
    if not parts[0][:max(parts[0].find("¿"), 0)].strip():
        if _one_asks_for_data(asked[0]) or "¿" in question or "?" not in question:
            return _one_asks_for_data(asked[0])
        asked = [re.split(r"(?<=[.!;:])\s+", q.strip())[-1] for q in parts]
    return all(_one_asks_for_data(q, sure=True) for q in asked if q.strip())


def _after_plain_text(question) -> bool:
    """De una pregunta que pide un dato: ¿viene después de un texto y sin el «¿» que dice dónde empieza? Ahí no se sabe
    si el «sí» contesta la pregunta o lo que se dijo antes, así que por sí solo no confirma."""
    question = unicodedata.normalize("NFC", str(question or ""))
    return "¿" not in question and not _one_asks_for_data(question.split("?")[0])


def _one_asks_for_data(asked: str, sure: bool = False) -> bool:
    """Lo mismo para una sola pregunta, desde su «¿» y sin el «?».

    Con tilde, «qué», «cuándo» o «cómo» siempre preguntan. Sin tilde también abren una condición o una comparación
    («cuando se cancela», «como máximo»): con ``sure`` no cuentan; sin él cuentan, como antes, salvo que después
    venga una coma, y ahí decide lo que sigue a la última («Cuando se cancela un pedido, se reembolsa» es de sí o no).
    """
    reading = _lee()
    m = reading.open_question.match(asked)
    if not m:
        return False
    if m.group(1).lower() in reading.sure_question:
        return True
    parts = re.split(r",\s+", asked)
    return not sure and (len(parts) == 1 or bool(reading.open_question.match(parts[-1])))


def _same_word(a: str, b: str) -> bool:
    """¿Son la misma palabra, aunque una venga conjugada de otra forma («aprobado» y «aprueba», «approved» y «approve»)?
    Empiezan con la misma letra, comparten tres consonantes o más desde el comienzo y difieren a lo más en las dos del
    final. Una palabra corta tiene que ser igual."""
    if a == b or a[0] != b[0]:
        return a == b
    a, b = (re.sub(r"[aeiou\W]", "", unicodedata.normalize("NFD", w)) for w in (a, b))
    both = len(os.path.commonprefix((a, b)))
    return both >= 3 and max(len(a), len(b)) - both <= 2


def _offered(plain: str, d: dict) -> bool:
    """¿Ese visto bueno es la otra alternativa? En «¿Seguimos adelante o esperamos?», con «esperamos» decidido, «adelante»
    responde la pregunta: dice lo contrario de lo decidido y no lo confirma.

    Cuentan la respuesta entera, sus palabras de visto bueno y, de cada frase hecha («let's go ahead»), su última palabra
    propia y las dos del final, si están en la pregunta que ofrece alternativas o en una opción que no se eligió. Si lo
    decidido también las dice, confirman, salvo que las niegue («no seguir adelante») o que antes nombre la otra
    («esperar antes de seguir adelante»). Un «sí» o un «no» a secas se comparan después con lo decidido: aquí cuentan
    solo si eso no es ni un sí ni un no (la talla «S», la opción «Y»).
    """
    reading = _lee()
    raw = lambda text: re.findall(r"[^\W_]+", _plain(text))
    question, chosen, answer = _plain(d.get("question")), raw(d.get("chosen")), raw(plain)
    offers = [raw(o) for o in d.get("options") or [] if raw(o) != chosen]
    if reading.either.search(question):
        offers.append(raw(question))
    said = {w for w in answer if w in reading.ok}
    if not _polarity(d.get("chosen")):
        said |= {w for w in answer if w in reading.yes | reading.no} | {" ".join(answer)}
    for m in reading.approves.finditer(plain):
        words = raw(m.group())
        said |= {" ".join(words[-2:]), *[w for w in words if len(w) > 1 and w not in reading.filler][-1:]}

    def where(words: list[str], x: str) -> int | None:       # en qué palabra empieza; None si no está
        n = len(x.split())
        return next((i for i, w in enumerate(words) if (_same_word(x, w) if n == 1 else " ".join(words[i:i + n]) == x)), None)

    def backs(x: str) -> bool:                               # ¿lo decidido es eso, y no la otra alternativa?
        at = where(chosen, x)
        if at is None or not reading.no.isdisjoint(chosen):
            return False
        sides = [raw(side) for side in reading.either.split(question)]
        mine = [w for side in sides if where(side, x) is not None for w in side]
        other = [w for side in sides if where(side, x) is None for w in side
                 if len(w) > 3 and w not in reading.filler and where(mine, w) is None]
        return not any(where(other, w) is not None for w in chosen[:at])
    return any(where(offer, x) is not None for x in said - {""} if not backs(x) for offer in offers)


def _kind(answer: str, d: dict) -> str:
    """Qué quiso decir la persona: ``ok`` (confirma), ``change`` (dice lo que corresponde) o ``unclear``.

    Un «sí» o un «no» a secas puede responder la pregunta o la decisión. Si la pregunta no se podía responder con sí o
    no, el «sí» confirma y el «no» no dice qué corresponde. Si se podía y lo decidido también es un sí o un no, se
    comparan; si no lo es, no se sabe a qué contesta. «ok, gracias» confirma,
    «ok, pero 4 horas» es un cambio, y «no sé», «pendiente» o una pregunta de vuelta no dicen qué hacer. Ante la duda,
    no se aplica nada: confirmar lo contrario de lo que quiso decir sería peor que volver a preguntar.
    """
    OK, YES, NO, REJECT, FILLER = _lee().ok, _lee().yes, _lee().no, _lee().reject, _lee().filler
    plain = _plain(answer)
    if plain == _plain(d.get("chosen")):
        return "ok"
    if plain in {_plain(o) for o in d.get("options") or []} and plain not in YES | NO:
        return "change"                                      # eligió otra de las opciones, con sus palabras exactas
    words = _words(plain)
    if is_doubt(answer) or " ".join(words) in _lee().vague:
        return "unclear"
    core = set(words) - FILLER
    if not core:
        return "unclear"
    if not core <= OK | YES | NO | REJECT:       # trae contenido propio: es lo que corresponde
        return "unclear" if len(plain) < 2 and not plain.isdigit() else "change"
    rest = [d.get("question"), *(o for o in d.get("options") or [] if _plain(o) != _plain(d.get("chosen")))]
    if core & _lee().data & {w for text in rest for w in _words(_plain(text))}:      # «¿exacto o con tolerancia?» · «exacto»: es el dato
        return "unclear"
    if _offered(plain, d):                                   # «¿seguimos adelante o esperamos?» · «adelante»: la que no se eligió
        return "unclear"
    ok, yes, no = core & OK, core & YES, core & NO
    if core & REJECT or (no and (ok or yes)):                # la rechaza, pero no dice qué corresponde
        return "unclear"
    question, chose = d.get("question"), _polarity(d.get("chosen"))
    asks = _asks_for_data(question)
    if asks and (no or not _after_plain_text(question)):
        return "unclear" if no else "ok"
    if ok:
        return "unclear" if yes and chose == _NO else "ok"
    if asks and chose != _YES:                               # «El legado no reembolsa. Qué hacemos?» · «sí»: se pregunta
        return "unclear"
    if chose:
        return "ok" if (_YES if yes else _NO) == chose else "change"
    return "unclear"


def review_file(root: Path, by: str = "human") -> dict:
    """Aplica de una vez lo que la persona respondió en el archivo.

    ``ok`` confirma; otro texto es lo que corresponde; lo que no se entiende (ver ``_kind``) queda en el archivo, igual
    que las respuestas de decisiones que ya no están en el ciclo. Devuelve lo confirmado, lo cambiado y lo que quedó sin
    aplicar con su motivo. Ninguna respuesta se borra sin aplicarse.
    """
    root = Path(root)
    if by != "human":
        raise ValueError(texto("decisions.review_file.una_decision_la_revisa_una"))
    out: dict = {"confirmed": [], "changed": [], "skipped": []}
    if unreadable(report_path(root)):
        raise ValueError(texto("decisions.review_file.no_pude_leer_revisa_sus", name=report_path(root).name))
    with _locked(root):
        items = _load_for_write(root)
        known = {d.get("id"): d for d in items}
        other = _said_in_questions(root, items)
        done = []
        for did, answer in sorted(file_answers(root).items()):
            d = known.get(did)
            kind = _kind(answer, d) if d else None
            if d is None:
                out["skipped"].append((did, texto("decisions.review_file.esa_decision_ya_no_esta")))
            elif kind == "unclear":
                out["skipped"].append((did, texto("decisions.review_file.no_se_si_confirma_o",
                      answer=answer[:120], flat=_flat(d.get('chosen'))[:80])))
            elif did in other and _plain(other[did]) != _plain(answer):
                out["skipped"].append((did, texto("decisions.review_file.la_persona_respondio_dos_cosas",
                      answer=answer[:120], other=other[did][:120], claim=d['claim'])))
            else:
                result = _apply_review(d, kind, answer if kind == "change" else "", "", by, _state(root))
                d["review"]["via"] = "archivo"
                done.append((d, result))
                out["confirmed" if result == "ok" else "changed"].append(d)
        if done:
            _save(root, items, [d["id"] for d, _ in done])
        elif any(d.get("status") == "pendiente" for d in items) and not _has_field(root):
            _render(root, items)             # informe de una versión anterior: aún no tenía dónde responder
    for d, kind in done:
        _after_review(root, d, kind)
    return out


# ------------------------------------------------------------------ resumen
def _has_field(root: Path) -> bool:
    """¿El informe trae al menos un «Tu respuesta» donde escribir? Los que generó la 1.5.0 no lo traen."""
    return any(_answer_start(line) for line in _report_text(root).splitlines())


def refresh_report(root: Path) -> bool:
    """Vuelve a generar el informe si hay decisiones por revisar y todavía no trae dónde responderlas."""
    root = Path(root)
    items, bad = _inspect(root)
    if bad or _has_field(root) or not any(d.get("status") == "pendiente" for d in items):
        return False
    with _locked(root):
        return _render(root, _load_for_write(root))


def _target(d: dict) -> int:
    """Ciclo en el que toca aplicar un cambio de la persona; 0 si todavía no se abre."""
    try:
        return int(d.get("applied_cycle") or 0)
    except (TypeError, ValueError):
        return 0


def _to_apply(d: dict, st: dict) -> bool:
    """¿Sigue por aplicar lo que la persona cambió? Sí, hasta que un agente deja constancia (``encorelab decide applied``).

    Un registro anterior a la 1.5.1 no trae ``applied_at``: ahí vale la regla de entonces, hasta que concluye su ciclo.
    """
    if d.get("status") != "cambiada" or d.get("applied_at"):
        return False
    if "applied_at" in d or not _target(d):
        return True
    cycle = int(st.get("cycle") or 1)
    return _target(d) > cycle or (_target(d) == cycle and st.get("phase") != "concluido")


def _apply_now(d: dict, st: dict) -> bool:
    """De las que siguen por aplicar, las que tocan en el ciclo en curso (las demás esperan al siguiente encore)."""
    return _to_apply(d, st) and 0 < _target(d) <= int(st.get("cycle") or 1) and st.get("phase") != "concluido"


def summary(root: Path) -> dict:
    """Conteo para ``encorelab resume``: cuántas hay por revisar y cuáles cambió la persona y siguen por aplicar."""
    root = Path(root)
    items, bad = _inspect(root)
    st = _state(root)
    by = {s: [d for d in items if d.get("status") == s] for s in STATUSES}
    return {"total": len(items), "pending": [d["id"] for d in by["pendiente"]],
            "confirmed": len(by["confirmada"]),
            "to_apply": [d["id"] for d in by["cambiada"] if _to_apply(d, st)],
            # de esas, las que tocan en este ciclo: el encore que las aplica está abierto (las demás esperan a /encoreloop)
            "to_apply_now": [d["id"] for d in by["cambiada"] if _apply_now(d, st)],
            # respuestas escritas en el archivo que se pueden aplicar, y las que no dicen con claridad qué hacer
            **_answers_view(root, items, bad), "damaged": bad}


def _answers_view(root: Path, items: list[dict], bad: str | None) -> dict:
    known = {d.get("id"): d for d in items}
    said = {} if bad else {k: v for k, v in file_answers(root).items() if k in known}
    written = {k: _kind(v, known[k]) for k, v in said.items()}
    other = _said_in_questions(root, [known[k] for k, kind in written.items() if kind != "unclear"])
    clash = {k: known[k]["claim"] for k, v in other.items() if _plain(v) != _plain(said[k])}
    return {"answers": sorted(k for k, kind in written.items() if kind != "unclear" and k not in clash),
            "unclear": sorted(k for k, kind in written.items() if kind == "unclear"),
            # respondió algo distinto en cada archivo: {decisión: claim}
            "clash": clash}


def gate_reasons(root: Path) -> list[str]:
    """Compuerta de la última fase: el ciclo no concluye con cambios de la persona que nadie dijo haber aplicado."""
    now = summary(root)["to_apply_now"]
    if not now:
        return []
    return [texto("decisions.gate_reasons.la_persona_cambio_y_no", now=', '.join(now), now2=now[0])]


def pending_ids(root: Path, impacts: tuple[str, ...] | list[str] | None = None) -> list[str]:
    """Ids por revisar, opcionalmente solo los de ciertos impactos (para confirmar en bloque)."""
    return [d["id"] for d in load(root) if d.get("status") == "pendiente" and (not impacts or d.get("impact") in impacts)]


# ------------------------------------------------------------------ registrar
def add(root: Path, question: str, chosen: str, why: str, options: list[str] | None = None, agent: str | None = None,
        impact: str = "medio", claim: str | None = None, did: str | None = None) -> dict:
    """Registra una decisión tomada por un agente en lugar de preguntar."""
    root = Path(root)
    question, chosen, why = _flat(question), _flat(chosen), _flat(why)
    if len(question) < 8:
        raise ValueError(texto("decisions.add.falta_question_lo_que_habrias"))
    if not chosen:
        raise ValueError(texto("decisions.add.falta_chosen_la_opcion_que"))
    if len(why) < 12:
        raise ValueError(texto("decisions.add.falta_why_por_que_es", criterion=CRITERION))
    if impact not in IMPACTS:
        raise ValueError(texto("decisions.add.impacto_invalido_usa", impact=impact, impacts=', '.join(IMPACTS)))
    if claim:
        _refuse_answered_claim(root, claim)
    st = _state(root)
    if not st:
        raise ValueError(texto("decisions.add.este_proyecto_no_tiene_state", encore_dir=ENCORE_DIR))
    if did is not None and not ID_RE.fullmatch(did):
        raise ValueError(texto("decisions.add.el_id_debe_tener_la"))
    opts = [_flat(o) for o in (options or []) if o and o.strip()]
    if chosen not in opts:
        opts.append(chosen)
    if not agent:
        from .state.machine import PHASES
        agent = (PHASES.get(st.get("phase", ""), {}) or {}).get("agent") or "encorelab"
    with _locked(root):
        items = _load_for_write(root)
        if did is None:
            did = _next_id(root, items)
        elif any(d.get("id") == did for d in items) or any(d.get("id") == did for _, arch in _archives(root) for d in arch):
            raise ValueError(texto("decisions.add.ya_existe", did=did))
        d = {"id": did, "at": _now(), "cycle": st.get("cycle", 1), "phase": st.get("phase"), "agent": agent,
             "mode": work_mode(st), "question": question, "options": opts,
             "chosen": chosen, "why": why, "impact": impact, "claim": None, "status": "pendiente", "review": None}
        if claim:
            d["claim"] = _assume_claim(root, st, claim, did, chosen)
        items.append(d)
        _save(root, items)
    _log(root, texto("decisions.add.decision_impacto",
          did=did, agent=agent, impact=impact_name(impact), question=question[:90], chosen=chosen[:90]))
    return d


def _refuse_answered_claim(root: Path, claim: str) -> None:
    """Un supuesto no pisa lo que la persona ya contestó en ``questions.md``: primero se aplica su respuesta."""
    from .claims.store import ClaimStore
    from .render.markdown import unapplied_answers
    out = _output(root)
    said = unapplied_answers(out, ClaimStore(out).load_all()).get(claim)
    if said:
        raise ValueError(texto("decisions.refuse_answered_claim.la_persona_ya_respondio_en",
              claim=claim, flat=_flat(said)[:200]))


SEEN = "en questions.md decía: "         # así queda en la claim lo que la persona tenía escrito ahí cuando se aplicó su respuesta


def _assumed(c, d: dict) -> bool:
    """¿Fue esta decisión la que resolvió el cacho por supuesto? Otra puede citar la misma claim y preguntar algo distinto."""
    return any(f"({d.get('id')})" in str(h.get("reason")) for h in c.history if h.get("by") == "piloto")


def _fits(c, d: dict, said: str) -> bool:
    """¿La respuesta a la claim responde también la decisión? Un «sí» o un «no» a secas, solo si las dos hacen la misma
    pregunta: ante la pregunta contraria diría lo opuesto de lo que quiso decir la persona."""
    bare = set(_words(_plain(said))) - _lee().filler <= _lee().ok | _lee().yes | _lee().no | _lee().reject
    ask = lambda q: _plain(q).strip("¿? ")
    return not bare or ask(c.question or c.statement) == ask(d.get("question"))


def _said_in_questions(root: Path, items: list[dict]) -> dict[str, str]:
    """``{D-001: respuesta}``: supuestos cuyo cacho tiene en ``questions.md`` otra respuesta de la persona, sin aplicar."""
    linked = [d for d in items if d.get("claim")]
    if not linked:
        return {}
    from .claims.store import ClaimStore
    from .render.markdown import unapplied_answers
    out = _output(root)
    try:
        claims = ClaimStore(out).load_all()
        said = {k: _flat(v) for k, v in unapplied_answers(out, claims).items()}
    except Exception:                                    # claims mal formadas: lo dice `encorelab claims lint`, no esto
        return {}
    known = {c.id: c for c in claims}
    return {d["id"]: said[c.id] for d in linked if (c := known.get(d["claim"])) and c.id in said and _assumed(c, d)
            and (_kind(said[c.id], d) != "ok" or not _fits(c, d, said[c.id]))}


def _other_answer(d: dict, said: str) -> str:
    return (texto("decisions.other_answer.en_questions_md_la_persona", claim=d['claim'], said=said[:120]))


def answered_claim(root: Path, claim: str, text: str) -> list[dict]:
    """La persona respondió un cacho que ya se había resuelto por supuesto: su decisión queda revisada con lo mismo.

    Así lo construido con el supuesto entra en «por aplicar», igual que si hubiera respondido en el archivo de decisiones.
    La claim ya la dejó al día ``claims answer``. Devuelve las decisiones que cambiaron de estado.
    """
    root = Path(root)
    if not _flat(text) or not any(d.get("claim") == claim for d in load(root)):
        return []
    from .claims.store import ClaimStore
    c = next((x for x in ClaimStore(_output(root)).load_all() if x.id == claim), None)
    done: list[tuple[dict, str]] = []
    with _locked(root):
        items, st, written = _load_for_write(root), _state(root), file_answers(root)
        for d in items:
            if d.get("claim") != claim or c is None or not _assumed(c, d) or not _fits(c, d, text):
                continue
            kind, now = _kind(text, d), (d.get("review") or {}).get("value")
            if kind == "unclear" or (d.get("status") == "confirmada" and kind == "ok") or \
                    (d.get("status") == "cambiada" and _plain(now) == _plain(text)):
                continue
            said = written.get(d["id"], "")
            note = texto("decisions.answered_claim.en_este_archivo_decia",
                said=said) if said and _plain(said) != _plain(text) else ""
            result = _apply_review(d, kind, _flat(text) if kind == "change" else "", note, "human", st)
            d["review"]["via"] = "questions.md"
            done.append((d, result))
        if done:
            _save(root, items, [d["id"] for d, _ in done])
    for d, result in done:
        _log(root, texto("decisions.answered_claim.decision_por_la_respuesta_a",
              id=d['id'], label=LABEL[d['status']], claim=claim)
                   + (f": {_flat(text)[:120]}" if result == "change" else ""))
    return [d for d, _ in done]


def _assume_claim(root: Path, st: dict, claim_id: str, did: str, chosen: str) -> str:
    """Un 🔴 cacho resuelto por supuesto pasa a 🟡 al ojímetro, con el supuesto anotado. Nunca a 🟢."""
    from .claims.model import Evidence
    from .claims.store import ClaimStore
    store = ClaimStore(root / (st.get("output_folder") or DEFAULT_OUTPUT))
    for f in store.files():
        cs = store.load(f.stem)
        for c in cs:
            if c.id == claim_id:
                if c.confidence == "gap":
                    who = texto("decisions.assume_claim.supuesto_del_piloto_automatico") if work_mode(st) == "piloto" else texto("decisions.assume_claim.supuesto_anotado_sin_preguntar")
                    c.reclassify("inferred", f"{who} ({did}): {chosen}", by="piloto")
                    # `external`: se muestra, pero no cuenta como evidencia para subir la claim a 🟢
                    c.evidence.append(Evidence(path=f"memoria/{REPORT}", kind="external",
                                               note=texto("decisions.assume_claim.supuesto_por_revisar_no_es", did=did)))
                    store.save(f.stem, cs)
                return claim_id
    raise ValueError(texto("decisions.assume_claim.no_existe_la_claim", claim_id=claim_id))


# ------------------------------------------------------------------ revisar (solo la persona)
def _apply_review(d: dict, result: str, value: str, note: str, by: str, st: dict) -> str:
    """Anota la revisión y devuelve cómo quedó: volver a lo que EncoreLab había elegido, cuando ya se construyó con otro
    valor, también es un cambio que alguien tiene que aplicar."""
    if result == "ok" and _plain(d.get("built_with") or d["chosen"]) != _plain(d["chosen"]):
        result, value = "change", d["chosen"]
    d["status"] = "confirmada" if result == "ok" else "cambiada"
    if d.get("review"):                                 # la respuesta anterior no se borra: queda en el registro
        d.setdefault("earlier_reviews", []).append(d["review"])
    d["review"] = {"at": _now(), "by": by, "value": value if result == "change" else d["chosen"], "note": note}
    for key in ("applied_cycle", "applied_at", "applied_note"):          # si ya la había cambiado, se aplica lo nuevo
        d.pop(key, None)
    if result == "change":
        # por etapas la persona responde entre una y otra: lo que cambió se aplica en el ciclo en curso
        now = work_mode(st) != "piloto" and cycle_running(st)
        d["applied_cycle"] = int(st.get("cycle") or 1) if now else None
        d["applied_at"] = None
    return result


def _after_review(root: Path, d: dict, result: str) -> None:
    st = _state(root)
    if d.get("claim") and st:
        _answer_claim(root, st, d, result)
    value = str((d.get("review") or {}).get("value") or "")
    _log(root, texto("decisions.after_review.decision", id=d['id'],
        label=LABEL[d['status']]) + (f": {value[:120]}" if result == "change" else ""))


def review(root: Path, did: str, result: str, value: str = "", note: str = "", by: str = "human") -> dict:
    """La persona confirma (``ok``) o cambia (``change``) una decisión. Los agentes no revisan sus propias decisiones."""
    root = Path(root)
    if by != "human":
        raise ValueError(texto("decisions.review.una_decision_la_revisa_una"))
    if result not in ("ok", "change"):
        raise ValueError(texto("decisions.review.usa_ok_para_confirmar_o"))
    value, note = (value or "").strip(), (note or "").strip()
    if result == "change" and len(value) < 2:
        raise ValueError(texto("decisions.review.falta_el_valor_nuevo_change"))
    with _locked(root):
        items = _load_for_write(root)
        found = next((d for d in items if d.get("id") == did), None)
        if found is None:
            raise ValueError(texto("decisions.review.no_existe", did=did))
        written = file_answers(root).get(did, "")
        if result == "ok" and (other := _said_in_questions(root, [found])):
            raise ValueError(texto("decisions.review.no_confirme", did=did, other_answer=_other_answer(found, other[did])))
        if result == "ok" and written and _kind(written, found) == "change":
            raise ValueError(_contradicts({did: written}))
        if written and _kind(written, found) != "ok" and _plain(written) != _plain(value):
            note = " · ".join(x for x in (note, texto("decisions.review.en_el_archivo_decia",
                written=written)) if x)      # manda el comando, sin borrarla
        older = _said_in_questions(root, [found]).get(did, "") if result == "change" else ""
        if older and _plain(older) != _plain(value):
            note = " · ".join(x for x in (note, texto("decisions.review.en_questions_md_decia", older=older)) if x)
        result = _apply_review(found, result, value, note, by, _state(root))
        _save(root, items, [did])
    _after_review(root, found, result)
    return found


def _contradicts(answers: dict[str, str]) -> str:
    said = " · ".join(texto("decisions.contradicts.respuesta", id=k, answer=v[:120]) for k, v in sorted(answers.items()))
    return (texto("decisions.contradicts.en_el_archivo_hay_una", said=said))


def confirm_pending(root: Path, impacts: tuple[str, ...] | list[str] | None = None, note: str = "",
                    by: str = "human") -> tuple[list[dict], dict[str, str]]:
    """Confirma de una vez las que faltan. Deja fuera las que la persona respondió con otra cosa: ``{id: motivo}``."""
    root = Path(root)
    known = {d.get("id"): d for d in load(root)}
    ids = pending_ids(root, impacts)
    left = {k: texto("decisions.confirm_pending.en_el_archivo_respondiste_aplicala", v=v[:90])
            for k, v in file_answers(root).items() if k in ids and _kind(v, known[k]) != "ok"}
    for did, said in _said_in_questions(root, [known[i] for i in ids if i not in left]).items():
        left[did] = _other_answer(known[did], said)
    ids = [i for i in ids if i not in left]
    return (confirm(root, ids, note, by) if ids else []), left


def confirm(root: Path, ids: list[str], note: str = "", by: str = "human") -> list[dict]:
    """La persona confirma varias decisiones de una vez. O se confirman todas las pedidas o ninguna."""
    root = Path(root)
    if by != "human":
        raise ValueError(texto("decisions.confirm.una_decision_la_revisa_una"))
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise ValueError(texto("decisions.confirm.no_hay_decisiones_que_confirmar"))
    note = (note or "").strip()
    with _locked(root):
        items = _load_for_write(root)
        known = {d.get("id"): d for d in items}
        missing = [i for i in ids if i not in known]
        if missing:
            raise ValueError(texto("decisions.confirm.no_existe_no_confirme_ninguna", missing=', '.join(missing)))
        done = [known[i] for i in ids]
        written = {k: v for k, v in file_answers(root).items() if k in ids}
        against = {k: v for k, v in written.items() if _kind(v, known[k]) == "change"}
        if against:
            raise ValueError(_contradicts(against))
        for did, said in _said_in_questions(root, done).items():
            raise ValueError(texto("decisions.confirm.no_confirme_ninguna", other_answer=_other_answer(known[did], said)))
        results = []
        for d in done:
            said = written.get(d["id"], "")
            extra = texto("decisions.confirm.en_el_archivo_decia", said=said) if said and _kind(said, d) != "ok" else ""
            results.append(_apply_review(d, "ok", "", " · ".join(x for x in (note, extra) if x), by, _state(root)))
        _save(root, items, ids)
    for d, result in zip(done, results):
        _after_review(root, d, result)
    return done


def mark_applied(root: Path, ids: list[str], note: str, by: str = "piloto") -> list[dict]:
    """El agente deja constancia de que aplicó lo que la persona cambió, y de qué corrigió. Todas o ninguna."""
    root = Path(root)
    ids, note = list(dict.fromkeys(ids)), _flat(note)
    if not ids:
        raise ValueError(texto("decisions.mark_applied.falta_la_decision_encorelab_decide"))
    if len(note) < 12:
        raise ValueError(texto("decisions.mark_applied.falta_note_que_corregiste_para"))
    with _locked(root):
        items = _load_for_write(root)
        known, st = {d.get("id"): d for d in items}, _state(root)
        for did in ids:
            d = known.get(did)
            if d is None:
                raise ValueError(texto("decisions.mark_applied.no_existe_en_este_ciclo", did=did))
            if d.get("status") != "cambiada":
                raise ValueError(texto("decisions.mark_applied.esta_solo_se_aplica_lo",
                      did=did, label=LABEL.get(d.get('status'), '?')))
            if not d.get("applied_at") and not _apply_now(d, st):
                raise ValueError(texto("decisions.mark_applied.se_aplica_en_el_siguiente", did=did, next_encore=NEXT_ENCORE))
        done = [known[i] for i in ids]
        for d in done:
            d.update(applied_at=_now(), applied_note=note, applied_by=by, built_with=d["review"]["value"])
        _save(root, items)
    for d in done:
        _log(root, texto("decisions.mark_applied.decision_aplicada", id=d['id'], by=by, note=note[:160]))
    return done


def _answer_claim(root: Path, st: dict, d: dict, result: str) -> None:
    from .claims.model import Evidence
    from .claims.store import ClaimStore
    from .memory import record_answer
    from .render.markdown import written_answers
    store = ClaimStore(root / (st.get("output_folder") or DEFAULT_OUTPUT))
    said = _flat(written_answers(_output(root) / "questions.md").get(d["claim"], ""))
    answer = d["review"]["value"] + (f" ({d['review']['note']})" if d["review"]["note"] else "")
    for f in store.files():
        cs = store.load(f.stem)
        for c in cs:
            if c.id == d["claim"]:
                # Confirmar no baja una claim que ya se verificó con evidencia (🟢): solo queda validada y con la
                # respuesta anotada. Si la persona cambia el valor, o la claim seguía como supuesto, queda 🟡.
                keep = result == "ok" and c.confidence == "confirmed"
                c.reclassify(c.confidence if keep else "inferred", f"respuesta de la persona a {d['id']}: {answer}", by="human")
                c.status = "validated"
                if said and not is_doubt(said) and _assumed(c, d):      # `resume` no manda a poner encima lo que decía antes
                    c.evidence.append(Evidence(path="questions.md", kind="external", note=SEEN + said))
                store.save(f.stem, cs)
                record_answer(root, st, c.id, c.question or d["question"], answer, c.confidence, "human")
                return


# ------------------------------------------------------------------ encore
def carry_over(root: Path, cycle: int) -> None:
    """Encore: archiva las decisiones del ciclo y deja en ``aprendizajes.md`` las que la persona cambió.

    El ciclo nuevo conserva las que siguen por revisar y las cambiadas sin constancia de que se aplicaron. Las
    confirmadas y las ya aplicadas quedan en el archivo del ciclo, y el informe las sigue mostrando en «Ciclos anteriores».
    """
    root = Path(root)
    with _locked(root):
        items = _load_for_write(root)
        if not items:
            return
        _atomic_write(root / ENCORE_DIR / "cycles" / f"{cycle:02d}" / "decisions.json", _dump(items))
        st = _state(root)
        changed = [d for d in items if _to_apply(d, st)]
        try:
            from .memory import memory_dir
            if changed and st:
                mem = memory_dir(root, st)
                mem.mkdir(parents=True, exist_ok=True)
                p = mem / "aprendizajes.md"
                if not p.exists():
                    p.write_text(texto("decisions.carry_over.aprendizajes_por_ciclo"), encoding="utf-8")
                lines = [texto("decisions.carry_over.ciclo_decisiones_que_la_persona", cycle=cycle)]
                for d in changed:
                    lines.append(texto("decisions.carry_over.encorelab_eligio_la_persona_indico",
                          id=d['id'], phase=phase_name(d.get('phase')), agent=d.get('agent'), question=d['question'],
                          chosen=d['chosen'], value=d['review']['value'])
                                 + (f" · {d['review']['note']}" if d["review"].get("note") else ""))
                with p.open("a", encoding="utf-8") as fh:
                    fh.write("\n".join(lines) + "\n")
        except OSError:
            pass
        keep = []
        for d in items:
            if d.get("status") == "confirmada":
                continue
            if d.get("status") == "cambiada":
                if d not in changed:                # ya se aplicó en el ciclo que cierra
                    continue
                d.update(applied_cycle=cycle + 1, applied_at=None)
            keep.append(d)
        _save(root, keep)


# ------------------------------------------------------------------ salida legible y memoria
def _output(root: Path) -> Path:
    return root / (_state(root).get("output_folder") or DEFAULT_OUTPUT)


def report_path(root: Path) -> Path:
    return _output(Path(root)) / "memoria" / REPORT


def _render(root: Path, items: list[dict], answered: tuple[str, ...] | list[str] = ()) -> bool:
    """Escribe el informe conservando lo que la persona respondió ahí. ``False`` si lo dejó como estaba, con un aviso."""
    p = report_path(root)
    if unreadable(p):                                    # el registro ya se guardó: el informe se pone al día en la próxima
        print(texto("decisions.render.no_pude_leer_no_lo", p=p), file=sys.stderr)
        return False
    before = _report_text(root)
    if _foreign(before):                                 # está en un idioma que no se puede leer: no se pisa
        print(texto("decisions.render.no_reconozco_los_rotulos", p=p), file=sys.stderr)
        return False
    written = {k: v for k, v in _parse_answers(before).items() if k not in answered}   # lo que ya respondió, tal cual
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    n = {s: sum(1 for d in items if d.get("status") == s) for s in STATUSES}
    st = _state(root)
    try:
        from .memory import brief_goal, goal_line
        goal = goal_line(brief_goal(root))
    except Exception:                                    # el informe no depende de que el brief se pueda leer
        goal = ""
    lines = [texto("decisions.render.decisiones_y_dudas_por_revisar"), "",
             texto("decisions.render.lo_que_encorelab_decidio_sin"),
             texto("decisions.render.el_criterio_es_siempre_el", criterion=CRITERION)]
    if goal:
        lines.append(f"> {clean(goal)}")
    lines += [">",
              texto("decisions.render.responde_aqui_mismo_en_tu"),
              texto("decisions.render.ok_la_confirma_cualquier_otro"),
              texto("decisions.render.despues_escribe_encorelab_en_tu"),
              ">",
              texto("decisions.render.tambien_puedes_hacerlo_por_comando"),
              texto("decisions.render.lo_demas_lo_genera_encorelab"), "",
              texto("decisions.render.por_revisar_confirmadas_cambiadas",
                    pendiente=n['pendiente'], confirmada=n['confirmada'], cambiada=n['cambiada']), "",
              texto("decisions.render.id_fase_agente_lo_que"), "|---|---|---|---|---|---|---|---|"]
    order = {"alto": 0, "medio": 1, "bajo": 2}
    ranked = sorted(items, key=lambda d: (d.get("status") != "pendiente", order.get(d.get("impact"), 1), d.get("id", "")))
    for d in ranked:
        lines.append(f"| {ICON.get(d.get('status'), '?')} | {d['id']} | {clean(phase_name(d.get('phase')))} | {clean(d.get('agent'))} | "
                     f"{clean(d['question'])} | {clean(d['chosen'])} | {impact_name(d.get('impact'))} | {LABEL.get(d.get('status'), '?')} |")
    if not items:
        lines.append(texto("decisions.render.sin_decisiones_en_este_ciclo"))
    if items:
        lines += ["", texto("decisions.render.detalle")]
    for d in ranked:
        lines += ["", texto("decisions.render.impacto",
              id=d['id'], dato=_flat(phase_name(d.get('phase'))) or '—', dato2=_flat(d.get('agent')) or '—', impact=impact_name(d.get('impact')),
              label=LABEL.get(d.get('status'), '?')), "",
                  texto("decisions.render.lo_que_habria_preguntado", flat=_flat(d['question']))]
        others = [_flat(o) for o in d.get("options") or [] if _flat(o) != _flat(d["chosen"])]
        if others:
            lines.append(texto("decisions.render.otras_opciones_que_considero") + " · ".join(others))
        lines += [texto("decisions.render.decision", flat=_flat(d['chosen'])), texto("decisions.render.por_que",
            dato=_flat(d.get('why')) or '—')]
        if d.get("claim"):
            lines.append(texto("decisions.render.cacho_que_resuelve_por_supuesto", claim=d['claim']))
        if d.get("status") == "pendiente" or d["id"] in written:
            lines.append(texto("decisions.render.tu_respuesta", written=written.get(d['id'], '')))
        r = d.get("review")
        if r:
            when = ("" if d.get("status") != "cambiada" else
                    texto("decisions.render.aplicada_en_el_ciclo",
                          applied_cycle=d['applied_cycle'], flat=_flat(d.get('applied_note'))) if d.get("applied_at") else
                    texto("decisions.render.aplicada_en_el_ciclo_2", applied_cycle=d['applied_cycle']) if not _to_apply(d,
                        st) else
                    texto("decisions.render.por_aplicar_en_el_ciclo", applied_cycle=d['applied_cycle']) if _apply_now(d,
                        st) or _target(d) > int(st.get("cycle") or 1) else
                    (texto("decisions.render.sin_constancia_de_que_se",
                        applied_cycle=d['applied_cycle']) if d.get("applied_cycle") else "")
                    + texto("decisions.render.se_aplica_en_el_siguiente", next_encore=NEXT_ENCORE))
            lines.append(texto("decisions.render.revision", at=str(r.get('at', ''))[:10])
                         + (texto("decisions.render.cambiada_a",
                             flat=_flat(r.get('value'))) if d.get("status") == "cambiada" else texto("decisions.render.confirmada"))
                         + (f" · {_flat(r['note'])}" if r.get("note") else "") + when)
    live = {d.get("id") for d in items}
    loose = {k: v for k, v in written.items() if k not in live}
    if loose:                                             # nada de lo que escribió la persona se pierde
        lines += ["", texto("decisions.render.respuestas_sin_aplicar"), "",
            texto("decisions.render.son_de_decisiones_que_ya")]
        for did in sorted(loose):
            lines += ["", f"### {did}", "", texto("decisions.render.tu_respuesta_2", loose=loose[did])]
    past = [(name, d) for name, arch in _archives(root) for d in arch if d.get("id") not in live]
    if past:
        newest: dict[str, tuple[str, dict]] = {}
        for name, d in past:                              # una decisión arrastrada figura en varios archivos: vale el último
            newest[d["id"]] = (name, d)
        lines += ["", texto("decisions.render.ciclos_anteriores"), "",
                  texto("decisions.render.decisiones_que_ya_salieron_del"), "",
                  texto("decisions.render.id_ciclo_lo_que_habria"), "|---|---|---|---|---|---|"]
        for did in sorted(newest):
            name, d = newest[did]
            said = (d.get("review") or {}).get("value") if d.get("status") == "cambiada" else ""
            lines.append(f"| {did} | {name} | {clean(d['question'])} | {clean(d['chosen'])} | {clean(said) if said else '—'} | "
                         f"{LABEL.get(d.get('status'), '?')} |")
    text = "\n".join(lines) + "\n"
    try:
        _atomic_write(p, text)
    except OSError:
        p.write_text(text, encoding="utf-8")
    return True


def _log(root: Path, text: str) -> None:
    try:
        from .memory import _ensure_bitacora, memory_dir
        st = _state(root)
        if not st:
            return
        _ensure_bitacora(root, st)
        with (memory_dir(root, st) / "bitacora.md").open("a", encoding="utf-8") as fh:
            fh.write(f"\n- _{_now()[:16].replace('T', ' ')} · {text}_\n")
    except OSError:
        pass
