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
from .state.machine import work_mode

FILE = f"{ENCORE_DIR}/decisions.json"
BACKUP = FILE + ".bak"
LOCK = f"{ENCORE_DIR}/decisions.lock"
LOCK_WAIT = 20.0        # segundos que un comando espera su turno antes de avisar
LOCK_STALE = 30.0       # un candado más viejo que esto es de un proceso que murió: se retira
REPORT = "decisiones-piloto.md"
IMPACTS = ("alto", "medio", "bajo")
STATUSES = ("pendiente", "confirmada", "cambiada")
ICON = {"pendiente": "○", "confirmada": "🟢", "cambiada": "🟡"}
LABEL = {"pendiente": "por revisar", "confirmada": "confirmada", "cambiada": "cambiada por la persona"}
ID_RE = re.compile(r"D-\d{3,}")
CRITERION = "la opción que mejor sirve al objetivo del brief"
NEXT_ENCORE = "/encoreloop evolve"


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
            return [], (f"falta {FILE}, pero {BACKUP} guarda {len(saved)} decisión(es): no empiezo de cero. Restaura el "
                        f"respaldo (copia {BACKUP} sobre {FILE}); si de verdad quieres empezar de cero, borra también "
                        "el respaldo.")
        return [], None
    items = _parse(p)
    if items is None:
        how = (f"Restaura el respaldo: copia {BACKUP} sobre {FILE}." if saved is not None else
               "No hay respaldo: revisa el archivo a mano o recupéralo de tu control de versiones.")
        return [], f"{FILE} está dañado y no lo sobrescribo. {how}"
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
                raise ValueError(f"no puedo escribir en {lock.parent}: sin permiso. Revisa de quién es esa carpeta "
                                 "y repite el comando") from None
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE:
                lock.unlink()
                continue
        except OSError:
            pass                                        # desapareció entre medio: se intenta de nuevo
        if time.monotonic() > deadline:
            raise ValueError("otro proceso está escribiendo las decisiones y no ha terminado: vuelve a correr el "
                             "comando en unos segundos")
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
# Una respuesta termina solo donde el kernel escribe lo que sigue: el encabezado de otra decisión, una de sus secciones
# o la línea «Revisión». Cualquier otro título, lista o negrita es texto de la persona y se conserva.
_HEAD_RE = re.compile(r"^###\s+(D-\d{3,})(?:\s+·.*|\s*)$")
# el mismo encabezado con una marca de la persona («### ✅ D-001», «### D-001 (lista) · …»): ver ``find_head``
_MARKED_HEAD_RE = re.compile(r"^#{1,6}\s.*?\b(D-\d{3,})\b")
_FIELDS = re.compile(r"^- \*\*(?:Lo que habría preguntado|Tu respuesta):\*\*")
_SECTION_RE = re.compile(r"^##\s+(?:Detalle|Respuestas sin aplicar|Ciclos anteriores)\s*$")
_REVIEW_RE = re.compile(r"^- \*\*Revisión \([^)]*\):\*\*")
_ANSWER_RE = re.compile(r"^\s*(?:[-*+]\s+)?[*_]*\s*tu respuesta\s*[*_]*\s*:\s*[*_]*\s?(.*)$", re.IGNORECASE)
# Vocabulario cerrado para reconocer un «ok», un «no» o un «no sé». Lo que no calza completo es lo que corresponde.
OK = {"ok", "okay", "okey", "oki", "confirmo", "confirmado", "confirmada", "correcto", "correcta", "acuerdo", "conforme",
      "bien", "vale", "dale", "perfecto", "perfecta", "apruebo", "aprobado", "aprobada", "adelante", "exacto", "sigamos"}
# …que además son datos corrientes: si la pregunta o una opción que no se eligió los nombra, no confirman
DATA = {"exacto", "conforme", "confirmado", "confirmada", "aprobado", "aprobada"}
YES = {"si", "sí", "s", "yes"}
NO = {"no", "n"}
REJECT = {"mal", "incorrecto", "incorrecta", "rechazo", "rechazada", "rechazado"}
FILLER = {"gracias", "muchas", "está", "esta", "así", "asi", "estoy", "de", "lo", "la", "es", "eso", "esto", "con", "muy",
          "decisión", "decision", "po", "nomás", "nomas", "totalmente", "por", "mí", "mi"}
# Suenan a visto bueno, pero también pueden ser el dato («claro» es un tema visual y «ya» es una fecha): se pregunta
VAGUE = {"claro", "ya", "obvio", "por supuesto", "déjalo", "dejalo", "déjalo así", "dejalo asi", "sigue"}
UNSURE = {"no sé", "no se", "no lo sé", "no lo se", "no sé aún", "no sé todavía", "ni idea", "no tengo idea", "no estoy seguro",
          "no estoy segura", "pendiente", "por definir", "por confirmar", "por ver", "a revisar", "lo reviso", "lo reviso después",
          "después", "despues", "después lo veo", "lo veo después", "luego", "luego lo veo", "más tarde", "mas tarde", "n a",
          "tbd", "lo consulto", "lo pregunto", "tengo que preguntar", "tengo que consultar", "debo preguntar", "debo consultar",
          "hay que preguntar", "hay que consultar", "gracias"}
_LATER = r"(?:después|despues|luego|mañana|más tarde|mas tarde|con)\b"
_END = r"(?=$|\s*[,.;:(])"
# Las mismas dudas dichas de otra forma. «no se» sin tilde solo cuenta si ahí termina la idea: «no se migra» es un dato
_DOUBT = re.compile(
    r"^(?:(?:aún|aun|todavía|todavia|la verdad|pucha|uf|mmm*)\s*,?\s+)*(?:"
    r"no (?:lo |la )?sé\b|no (?:lo |la )?se(?:" + _END + r"|\s+(?:aún|aun|todavía|todavia|bien|po)\b)|ni idea\b"
    r"|no tengo (?:ni )?idea\b|no (?:lo |la )?entiendo\b|no estoy segur[oa]\b|no (?:me )?(?:acuerdo|recuerdo)\b"
    r"|pendiente" + _END + r"|por (?:definir|confirmar|ver)(?:" + _END + r"|\s+con\b)"
    r"|(?:lo|la|te|les?) (?:confirmo|aviso|digo|veo|reviso|consulto|pregunto) " + _LATER +
    r"|(?:hay que|tengo que|tenemos que|debo|voy a|vamos a|déjame|dejame) (?:preguntar|consultar)(?:l[aeo]s?)?(?:" + _END + r"|\s+(?:a|al|con)\b)"
    r"|(?:decide|decidan|decídelo|elige|elijan|resuelve|resuelvan)(?: (?:tú|tu|ustedes))?$"
    r"|(?:me )?da (?:igual|lo mismo)$)")
# …salvo que además traigan un dato: «no estoy seguro, pero usa 30 días»
_HAS_VALUE = re.compile(r"\d|\b(?:pero|creo|usa|usen|usar|usemos|mejor|mientras|antes de|por ahora|de momento)\b")
_PHRASES = ((re.compile(r"[✓✔✅👍👌]"), " ok "),
            (re.compile(r"\b(?:todo (?:ok|bien|correcto|perfecto)|(?:ok|confirmo|apruebo) todo|me parece(?: (?:bien|perfecto|correcto))?"
                        r"|tal cual|sin problemas?|no hay problemas?)\b(?! que\b)"), " ok "),
            (re.compile(r"\b(?:claro que s[ií]|por supuesto que s[ií]|s[ií],? (?:claro|por supuesto|obvio))\b"), " sí "),
            (re.compile(r"\bpor favor\b"), " "))
# «¿Qué motor conviene?» no se responde con sí o no; «¿Hay base de datos?», sí. Ver ``_asks_for_data``
_OPEN_QUESTION = re.compile(r"^[¿\s]*(?:(?:a|en|con|de|para|por|desde|hasta|sobre)\s+)?"
                            r"(qu[eé]|cu[aá]l(?:es)?|c[oó]mo|cu[aá]nt[oa]s?|d[oó]nde|cu[aá]ndo|qui[eé]n(?:es)?)\b", re.IGNORECASE)


def find_head(lines: list[str], i: int, exact: re.Pattern, marked: re.Pattern, fields: re.Pattern) -> str | None:
    """Id que abre el encabezado de la línea ``i``; None si no es uno del kernel.

    La persona puede marcarlo («✅», «respondida») y sigue siendo ese encabezado: se reconoce porque lo que viene
    debajo es un campo del kernel. Un título suyo que nombra otro id dentro de una respuesta no lo es.
    """
    m = exact.match(lines[i])
    if not m and (m := marked.match(lines[i])):
        below = next((x for x in lines[i + 1:] if x.strip()), "")
        m = m if fields.match(below) else None
    return m.group(1) if m else None


def _decision_head(lines: list[str], i: int) -> str | None:
    return find_head(lines, i, _HEAD_RE, _MARKED_HEAD_RE, _FIELDS)


def _parse_answers(text: str) -> dict[str, str]:
    """``{id: respuesta}`` tal como la persona la escribió después de «Tu respuesta:», con sus líneas. Vacías no figuran."""
    out: dict[str, list[str]] = {}
    did, open_ = None, False
    lines = text.splitlines()
    for i, line in enumerate(lines):
        head = _decision_head(lines, i)
        if head or _SECTION_RE.match(line):
            did, open_ = head, False
            continue
        if did is None:
            continue
        m = None if open_ else _ANSWER_RE.match(line)
        if m:
            open_ = True
            out.setdefault(did, []).append(m.group(1).strip())
        elif open_ and _REVIEW_RE.match(line):
            open_ = False
        elif open_:                                     # la respuesta puede seguir en las líneas de abajo
            out[did].append(line.rstrip())
    joined = {k: "\n".join(v).rstrip() for k, v in out.items()}
    return {k: v for k, v in joined.items() if v.strip()}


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


def _plain(text) -> str:
    text = unicodedata.normalize("NFC", str(text or "")).lower()
    return " ".join(text.strip(" .,;:!¡*_`\"'«»").split())


def _words(plain: str) -> list[str]:
    """Las palabras de una respuesta, con los vistos buenos («👍», «me parece bien») escritos como ``ok``."""
    for pattern, new in _PHRASES:
        plain = pattern.sub(new, plain)
    return re.findall(r"[^\W_]+", plain)


def _polarity(text) -> str | None:
    """``sí`` o ``no`` si el texto empieza respondiendo eso: «No, son archivos» sí, «No migrarlo» o «Si pasan 30 días» no."""
    m = re.match(r"(s[ií]|yes|no)(?=\s*(?:$|[,.;:(])|\s+[-–—]\s)", _plain(text))
    return None if not m else "no" if m.group(1) == "no" else "sí"


def is_doubt(answer: str) -> bool:
    """¿Dice que todavía no sabe, o devuelve una pregunta? Eso no responde nada: sigue pendiente y se puede suponer."""
    plain = _plain(answer)
    words = " ".join(_words(plain))
    return (not words or words in UNSURE or plain.endswith("?")
            or bool(_DOUBT.match(plain) and not _HAS_VALUE.search(plain)))


def _asks_for_data(question) -> bool:
    """¿La pregunta pide un dato («¿Qué motor conviene?») y no un sí o un no («¿Hay base de datos?»)?

    Cuenta lo que se pregunta, no cómo parte la frase: en «Cuando se cancela un pedido, ¿se reembolsa?» la pregunta
    es «¿se reembolsa?». Si el texto parte preguntando, decide esa primera pregunta. Si antes hay texto (una
    condición, una explicación, una pregunta citada), el «sí» puede responder cualquiera de las que vengan: tienen
    que pedir un dato todas, y con tilde («El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?» es de sí o no).
    Ante la duda es de sí o no: ahí un «sí» se compara con lo decidido en vez de confirmarlo.
    """
    parts = unicodedata.normalize("NFC", str(question or "")).split("?")
    if len(parts) > 1 and "¿" not in parts[-1]:
        parts.pop()                                          # lo que queda después de la última pregunta
    asked = [q[max(q.find("¿"), 0):] for q in parts]
    if not parts[0][:max(parts[0].find("¿"), 0)].strip():
        return _one_asks_for_data(asked[0])
    return all(_one_asks_for_data(q, sure=True) for q in asked if q.strip())


def _one_asks_for_data(asked: str, sure: bool = False) -> bool:
    """Lo mismo para una sola pregunta, desde su «¿» y sin el «?».

    Con tilde, «qué», «cuándo» o «cómo» siempre preguntan. Sin tilde también abren una condición o una comparación
    («cuando se cancela», «como máximo»): con ``sure`` no cuentan; sin él cuentan, como antes, salvo que después
    venga una coma, y ahí decide lo que sigue a la última («Cuando se cancela un pedido, se reembolsa» es de sí o no).
    """
    m = _OPEN_QUESTION.match(asked)
    if not m:
        return False
    if set(m.group(1).lower()) & set("áéó"):
        return True
    parts = re.split(r",\s+", asked)
    return not sure and (len(parts) == 1 or bool(_OPEN_QUESTION.match(parts[-1])))


def _kind(answer: str, d: dict) -> str:
    """Qué quiso decir la persona: ``ok`` (confirma), ``change`` (dice lo que corresponde) o ``unclear``.

    Un «sí» o un «no» a secas puede responder la pregunta o la decisión. Si la pregunta no se podía responder con sí o
    no, el «sí» confirma y el «no» no dice qué corresponde. Si se podía y lo decidido también es un sí o un no, se
    comparan; si no lo es, no se sabe a qué contesta. «ok, gracias» confirma,
    «ok, pero 4 horas» es un cambio, y «no sé», «pendiente» o una pregunta de vuelta no dicen qué hacer. Ante la duda,
    no se aplica nada: confirmar lo contrario de lo que quiso decir sería peor que volver a preguntar.
    """
    plain = _plain(answer)
    if plain == _plain(d.get("chosen")):
        return "ok"
    if plain in {_plain(o) for o in d.get("options") or []} and plain not in YES | NO:
        return "change"                                      # eligió otra de las opciones, con sus palabras exactas
    words = _words(plain)
    if is_doubt(answer) or " ".join(words) in VAGUE:
        return "unclear"
    core = set(words) - FILLER
    if not core:
        return "unclear"
    if not core <= OK | YES | NO | REJECT:       # trae contenido propio: es lo que corresponde
        return "unclear" if len(plain) < 2 and not plain.isdigit() else "change"
    rest = [d.get("question"), *(o for o in d.get("options") or [] if _plain(o) != _plain(d.get("chosen")))]
    if core & DATA & {w for text in rest for w in _words(_plain(text))}:      # «¿exacto o con tolerancia?» · «exacto»: es el dato
        return "unclear"
    ok, yes, no = core & OK, core & YES, core & NO
    if core & REJECT or (no and (ok or yes)):                # la rechaza, pero no dice qué corresponde
        return "unclear"
    if _asks_for_data(d.get("question")):
        return "unclear" if no else "ok"
    chose = _polarity(d.get("chosen"))
    if ok:
        return "unclear" if yes and chose == "no" else "ok"
    if chose:
        return "ok" if ("sí" if yes else "no") == chose else "change"
    return "unclear"


def review_file(root: Path, by: str = "human") -> dict:
    """Aplica de una vez lo que la persona respondió en el archivo.

    ``ok`` confirma; otro texto es lo que corresponde; lo que no se entiende (ver ``_kind``) queda en el archivo, igual
    que las respuestas de decisiones que ya no están en el ciclo. Devuelve lo confirmado, lo cambiado y lo que quedó sin
    aplicar con su motivo. Ninguna respuesta se borra sin aplicarse.
    """
    root = Path(root)
    if by != "human":
        raise ValueError("una decisión la revisa una persona, no un agente")
    out: dict = {"confirmed": [], "changed": [], "skipped": []}
    if unreadable(report_path(root)):
        raise ValueError(f"no pude leer {report_path(root).name}: revisa sus permisos, o que esté descargado en este equipo, y repite")
    with _locked(root):
        items = _load_for_write(root)
        known = {d.get("id"): d for d in items}
        other = _said_in_questions(root, items)
        done = []
        for did, answer in sorted(file_answers(root).items()):
            d = known.get(did)
            kind = _kind(answer, d) if d else None
            if d is None:
                out["skipped"].append((did, "esa decisión ya no está en este ciclo"))
            elif kind == "unclear":
                out["skipped"].append((did, f"no sé si «{answer[:120]}» confirma «{_flat(d.get('chosen'))[:80]}» o lo cambia: "
                                            "escribe `ok` para confirmarla, o lo que corresponde"))
            elif did in other and _plain(other[did]) != _plain(answer):
                out["skipped"].append((did, f"la persona respondió dos cosas distintas: «{answer[:120]}» aquí y «{other[did][:120]}» "
                                            f"a {d['claim']} en questions.md. No elijas por ella: que deje una sola"))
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
    return any(_ANSWER_RE.match(line) for line in _report_text(root).splitlines())


def refresh_report(root: Path) -> bool:
    """Vuelve a generar el informe si hay decisiones por revisar y todavía no trae dónde responderlas."""
    root = Path(root)
    items, bad = _inspect(root)
    if bad or _has_field(root) or not any(d.get("status") == "pendiente" for d in items):
        return False
    with _locked(root):
        _render(root, _load_for_write(root))
    return True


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
    return [f"la persona cambió {', '.join(now)} y no hay constancia de que se aplicó: corrige lo que dependía de eso "
            "(`encorelab decide list --to-apply`) y anótalo con `encorelab decide applied "
            f"{now[0]} --note \"qué corregiste\"`"]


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
        raise ValueError("falta `--question`: lo que habrías preguntado a la persona, con texto")
    if not chosen:
        raise ValueError("falta `--chosen`: la opción que elegiste")
    if len(why) < 12:
        raise ValueError(f"falta `--why`: por qué es {CRITERION} (una frase completa)")
    if impact not in IMPACTS:
        raise ValueError(f"impacto '{impact}' inválido: usa {', '.join(IMPACTS)}")
    if claim:
        _refuse_answered_claim(root, claim)
    st = _state(root)
    if not st:
        raise ValueError(f"este proyecto no tiene {ENCORE_DIR}/state.json: corre `encorelab init --yes` primero")
    if did is not None and not ID_RE.fullmatch(did):
        raise ValueError("el id debe tener la forma D-001")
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
            raise ValueError(f"ya existe {did}")
        d = {"id": did, "at": _now(), "cycle": st.get("cycle", 1), "phase": st.get("phase"), "agent": agent,
             "mode": work_mode(st), "question": question, "options": opts,
             "chosen": chosen, "why": why, "impact": impact, "claim": None, "status": "pendiente", "review": None}
        if claim:
            d["claim"] = _assume_claim(root, st, claim, did, chosen)
        items.append(d)
        _save(root, items)
    _log(root, f"decisión {did} ({agent}, impacto {impact}): {question[:90]} → {chosen[:90]}")
    return d


def _refuse_answered_claim(root: Path, claim: str) -> None:
    """Un supuesto no pisa lo que la persona ya contestó en ``questions.md``: primero se aplica su respuesta."""
    from .claims.store import ClaimStore
    from .render.markdown import unapplied_answers
    out = _output(root)
    said = unapplied_answers(out, ClaimStore(out).load_all()).get(claim)
    if said:
        raise ValueError(f"la persona ya respondió {claim} en questions.md: «{_flat(said)[:200]}». No lo supongas, aplica su "
                         f"respuesta: `encorelab claims answer {claim} --confidence firme|ojimetro --note \"…\" --by human`")


SEEN = "en questions.md decía: "         # así queda en la claim lo que la persona tenía escrito ahí cuando se aplicó su respuesta


def _assumed(c, d: dict) -> bool:
    """¿Fue esta decisión la que resolvió el cacho por supuesto? Otra puede citar la misma claim y preguntar algo distinto."""
    return any(f"({d.get('id')})" in str(h.get("reason")) for h in c.history if h.get("by") == "piloto")


def _fits(c, d: dict, said: str) -> bool:
    """¿La respuesta a la claim responde también la decisión? Un «sí» o un «no» a secas, solo si las dos hacen la misma
    pregunta: ante la pregunta contraria diría lo opuesto de lo que quiso decir la persona."""
    bare = set(_words(_plain(said))) - FILLER <= OK | YES | NO | REJECT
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
    return (f"en questions.md la persona respondió otra cosa a {d['claim']}: «{said[:120]}». Aplica esa con `encorelab claims "
            f"answer {d['claim']} --confidence firme|ojimetro --note \"…\" --by human` o, si ya no vale, que la borre de ahí")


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
            note = f"en este archivo decía «{said}»" if said and _plain(said) != _plain(text) else ""
            result = _apply_review(d, kind, _flat(text) if kind == "change" else "", note, "human", st)
            d["review"]["via"] = "questions.md"
            done.append((d, result))
        if done:
            _save(root, items, [d["id"] for d, _ in done])
    for d, result in done:
        _log(root, f"decisión {d['id']} {LABEL[d['status']]} por la respuesta a {claim}"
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
                    who = "supuesto del piloto automático" if work_mode(st) == "piloto" else "supuesto anotado sin preguntar"
                    c.reclassify("inferred", f"{who} ({did}): {chosen}", by="piloto")
                    # `external`: se muestra, pero no cuenta como evidencia para subir la claim a 🟢
                    c.evidence.append(Evidence(path=f"memoria/{REPORT}", kind="external",
                                               note=f"{did}: supuesto por revisar; no es evidencia del sistema"))
                    store.save(f.stem, cs)
                return claim_id
    raise ValueError(f"no existe la claim {claim_id}")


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
    _log(root, f"decisión {d['id']} {LABEL[d['status']]}" + (f": {value[:120]}" if result == "change" else ""))


def review(root: Path, did: str, result: str, value: str = "", note: str = "", by: str = "human") -> dict:
    """La persona confirma (``ok``) o cambia (``change``) una decisión. Los agentes no revisan sus propias decisiones."""
    root = Path(root)
    if by != "human":
        raise ValueError("una decisión la revisa una persona, no un agente")
    if result not in ("ok", "change"):
        raise ValueError("usa `--ok` para confirmar o `--change \"lo que corresponde\"` para cambiarla")
    value, note = (value or "").strip(), (note or "").strip()
    if result == "change" and len(value) < 2:
        raise ValueError("falta el valor nuevo: `--change \"lo que corresponde\"`")
    with _locked(root):
        items = _load_for_write(root)
        found = next((d for d in items if d.get("id") == did), None)
        if found is None:
            raise ValueError(f"no existe {did}")
        written = file_answers(root).get(did, "")
        if result == "ok" and (other := _said_in_questions(root, [found])):
            raise ValueError(f"no confirmé {did}: {_other_answer(found, other[did])}")
        if result == "ok" and written and _kind(written, found) == "change":
            raise ValueError(_contradicts({did: written}))
        if written and _kind(written, found) != "ok" and _plain(written) != _plain(value):
            note = " · ".join(x for x in (note, f"en el archivo decía «{written}»") if x)      # manda el comando, sin borrarla
        older = _said_in_questions(root, [found]).get(did, "") if result == "change" else ""
        if older and _plain(older) != _plain(value):
            note = " · ".join(x for x in (note, f"en questions.md decía «{older}»") if x)
        result = _apply_review(found, result, value, note, by, _state(root))
        _save(root, items, [did])
    _after_review(root, found, result)
    return found


def _contradicts(answers: dict[str, str]) -> str:
    said = " · ".join(f"{k}: «{v[:120]}»" for k, v in sorted(answers.items()))
    return (f"en el archivo hay una respuesta que no la confirma ({said}): no confirmé nada. Aplícala con `encorelab decide "
            "review --from-file --by human` o, si ya no vale, bórrala de «Tu respuesta» y repite")


def confirm_pending(root: Path, impacts: tuple[str, ...] | list[str] | None = None, note: str = "",
                    by: str = "human") -> tuple[list[dict], dict[str, str]]:
    """Confirma de una vez las que faltan. Deja fuera las que la persona respondió con otra cosa: ``{id: motivo}``."""
    root = Path(root)
    known = {d.get("id"): d for d in load(root)}
    ids = pending_ids(root, impacts)
    left = {k: f"en el archivo respondiste «{v[:90]}». Aplícala con `encorelab decide review --from-file --by human`"
            for k, v in file_answers(root).items() if k in ids and _kind(v, known[k]) != "ok"}
    for did, said in _said_in_questions(root, [known[i] for i in ids if i not in left]).items():
        left[did] = _other_answer(known[did], said)
    ids = [i for i in ids if i not in left]
    return (confirm(root, ids, note, by) if ids else []), left


def confirm(root: Path, ids: list[str], note: str = "", by: str = "human") -> list[dict]:
    """La persona confirma varias decisiones de una vez. O se confirman todas las pedidas o ninguna."""
    root = Path(root)
    if by != "human":
        raise ValueError("una decisión la revisa una persona, no un agente")
    ids = list(dict.fromkeys(ids))
    if not ids:
        raise ValueError("no hay decisiones que confirmar")
    note = (note or "").strip()
    with _locked(root):
        items = _load_for_write(root)
        known = {d.get("id"): d for d in items}
        missing = [i for i in ids if i not in known]
        if missing:
            raise ValueError(f"no existe {', '.join(missing)}: no confirmé ninguna")
        done = [known[i] for i in ids]
        written = {k: v for k, v in file_answers(root).items() if k in ids}
        against = {k: v for k, v in written.items() if _kind(v, known[k]) == "change"}
        if against:
            raise ValueError(_contradicts(against))
        for did, said in _said_in_questions(root, done).items():
            raise ValueError(f"no confirmé ninguna: {_other_answer(known[did], said)}")
        results = []
        for d in done:
            said = written.get(d["id"], "")
            extra = f"en el archivo decía «{said}»" if said and _kind(said, d) != "ok" else ""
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
        raise ValueError("falta la decisión: `encorelab decide applied D-001 --note \"qué corregiste\"`")
    if len(note) < 12:
        raise ValueError("falta `--note`: qué corregiste para aplicar lo que indicó la persona (una frase completa)")
    with _locked(root):
        items = _load_for_write(root)
        known, st = {d.get("id"): d for d in items}, _state(root)
        for did in ids:
            d = known.get(did)
            if d is None:
                raise ValueError(f"no existe {did} en este ciclo")
            if d.get("status") != "cambiada":
                raise ValueError(f"{did} está {LABEL.get(d.get('status'), '?')}: solo se aplica lo que la persona cambió")
            if not d.get("applied_at") and not _apply_now(d, st):
                raise ValueError(f"{did} se aplica en el siguiente encore ({NEXT_ENCORE}), no en este ciclo")
        done = [known[i] for i in ids]
        for d in done:
            d.update(applied_at=_now(), applied_note=note, applied_by=by, built_with=d["review"]["value"])
        _save(root, items)
    for d in done:
        _log(root, f"decisión {d['id']} aplicada ({by}): {note[:160]}")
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
                    p.write_text("# Aprendizajes por ciclo\n", encoding="utf-8")
                lines = [f"\n## Ciclo {cycle} · decisiones que la persona cambió (aplicar en el siguiente)"]
                for d in changed:
                    lines.append(f"- 🟡 **{d['id']}** ({d.get('phase')}, {d.get('agent')}): {d['question']} · EncoreLab eligió "
                                 f"«{d['chosen']}»; la persona indicó «{d['review']['value']}»"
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


def _render(root: Path, items: list[dict], answered: tuple[str, ...] | list[str] = ()) -> None:
    p = report_path(root)
    if unreadable(p):                                    # el registro ya se guardó: el informe se pone al día en la próxima
        print(f"! no pude leer {p}: no lo reescribí, para no borrar lo que hayas respondido ahí", file=sys.stderr)
        return
    written = {k: v for k, v in _parse_answers(_report_text(root)).items() if k not in answered}   # lo que ya respondió, tal cual
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    n = {s: sum(1 for d in items if d.get("status") == s) for s in STATUSES}
    st = _state(root)
    try:
        from .memory import brief_goal, goal_line
        goal = goal_line(brief_goal(root))
    except Exception:                                    # el informe no depende de que el brief se pueda leer
        goal = ""
    lines = ["# Decisiones y dudas por revisar", "",
             "> Lo que EncoreLab decidió sin preguntarte, para que lo revises cuando quieras. No frena el trabajo.",
             f"> El criterio es siempre el mismo: {CRITERION}. En seguridad, dinero y datos manda la opción conservadora."]
    if goal:
        lines.append(f"> {clean(goal)}")
    lines += [">",
              "> **Responde aquí mismo**, en «Tu respuesta» de cada decisión (más abajo, en el detalle), y guarda el archivo:",
              "> `ok` la confirma · cualquier otro texto es lo que corresponde · vacía, o con un «no sé», queda pendiente.",
              "> Después escribe `/encorelab` en tu asistente, o corre `encorelab decide review --from-file --by human` en la terminal.",
              ">",
              "> También puedes hacerlo por comando: `encorelab decide review D-001 --ok --by human` · "
              "`encorelab decide review D-001 --change \"lo que corresponde\" --by human` · todas las de bajo impacto: "
              "`encorelab decide review --ok --pending --impact bajo --by human`",
              "> Lo demás lo genera `encorelab decide`; la fuente es `.encorelab/decisions.json`.", "",
              f"**Por revisar: {n['pendiente']}** · confirmadas: {n['confirmada']} · cambiadas: {n['cambiada']}", "",
              "| | ID | Fase | Agente | Lo que habría preguntado | Lo que decidió | Impacto | Estado |", "|---|---|---|---|---|---|---|---|"]
    order = {"alto": 0, "medio": 1, "bajo": 2}
    ranked = sorted(items, key=lambda d: (d.get("status") != "pendiente", order.get(d.get("impact"), 1), d.get("id", "")))
    for d in ranked:
        lines.append(f"| {ICON.get(d.get('status'), '?')} | {d['id']} | {clean(d.get('phase'))} | {clean(d.get('agent'))} | "
                     f"{clean(d['question'])} | {clean(d['chosen'])} | {d.get('impact')} | {LABEL.get(d.get('status'), '?')} |")
    if not items:
        lines.append("| | — | | | (sin decisiones en este ciclo todavía) | | | |")
    if items:
        lines += ["", "## Detalle"]
    for d in ranked:
        lines += ["", f"### {d['id']} · {_flat(d.get('phase')) or '—'} · {_flat(d.get('agent')) or '—'} · impacto "
                      f"{d.get('impact')} · {LABEL.get(d.get('status'), '?')}", "",
                  f"- **Lo que habría preguntado:** {_flat(d['question'])}"]
        others = [_flat(o) for o in d.get("options") or [] if _flat(o) != _flat(d["chosen"])]
        if others:
            lines.append("- **Otras opciones que consideró:** " + " · ".join(others))
        lines += [f"- **Decisión:** {_flat(d['chosen'])}", f"- **Por qué:** {_flat(d.get('why')) or '—'}"]
        if d.get("claim"):
            lines.append(f"- **Cacho que resuelve por supuesto:** `{d['claim']}` (queda 🟡 al ojímetro hasta que lo confirmes)")
        if d.get("status") == "pendiente" or d["id"] in written:
            lines.append(f"- **Tu respuesta:** {written.get(d['id'], '')}")
        r = d.get("review")
        if r:
            when = ("" if d.get("status") != "cambiada" else
                    f" · aplicada en el ciclo {d['applied_cycle']}: {_flat(d.get('applied_note'))}" if d.get("applied_at") else
                    f" · aplicada en el ciclo {d['applied_cycle']}" if not _to_apply(d, st) else
                    f" · por aplicar en el ciclo {d['applied_cycle']}" if _apply_now(d, st) or _target(d) > int(st.get("cycle") or 1) else
                    (f" · sin constancia de que se aplicó en el ciclo {d['applied_cycle']}" if d.get("applied_cycle") else "")
                    + f" · se aplica en el siguiente encore (`{NEXT_ENCORE}`)")
            lines.append(f"- **Revisión ({str(r.get('at', ''))[:10]}):** "
                         + (f"cambiada a «{_flat(r.get('value'))}»" if d.get("status") == "cambiada" else "confirmada")
                         + (f" · {_flat(r['note'])}" if r.get("note") else "") + when)
    live = {d.get("id") for d in items}
    loose = {k: v for k, v in written.items() if k not in live}
    if loose:                                             # nada de lo que escribió la persona se pierde
        lines += ["", "## Respuestas sin aplicar", "", "Son de decisiones que ya no están en este ciclo."]
        for did in sorted(loose):
            lines += ["", f"### {did}", "", f"- **Tu respuesta:** {loose[did]}"]
    past = [(name, d) for name, arch in _archives(root) for d in arch if d.get("id") not in live]
    if past:
        newest: dict[str, tuple[str, dict]] = {}
        for name, d in past:                              # una decisión arrastrada figura en varios archivos: vale el último
            newest[d["id"]] = (name, d)
        lines += ["", "## Ciclos anteriores", "",
                  "Decisiones que ya salieron del ciclo en curso (confirmadas, o cambiadas y ya aplicadas). El detalle "
                  "de cada una está en `.encorelab/cycles/<ciclo>/decisions.json`.", "",
                  "| ID | Ciclo | Lo que habría preguntado | Lo que decidió | Lo que indicó la persona | Estado |", "|---|---|---|---|---|---|"]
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
