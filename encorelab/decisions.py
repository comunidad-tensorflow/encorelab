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

Una decisión cambiada queda «por aplicar» hasta que concluye el ciclo que la aplica. Por etapas (paso a paso o etapa
autónoma) es el ciclo en curso: la persona responde entre etapas y la siguiente parte de lo que indicó. En piloto
automático, o con el ciclo concluido, es el siguiente encore (``/encoreloop evolve``): el vuelo no se rehace.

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
import tempfile
import time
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
_HEAD_RE = re.compile(r"^#{2,4}\s+(D-\d{3,})\b")
_ANSWER_RE = re.compile(r"^\s*(?:[-*+]\s+)?[*_]*\s*tu respuesta\s*[*_]*\s*:\s*[*_]*\s?(.*)$", re.IGNORECASE)
_FIELD_RE = re.compile(r"^\s*[-*+]\s+\*\*[^*]+:\*\*")
OK = {"ok", "okay", "okey", "confirmo", "confirmado", "confirmada", "correcto", "correcta", "de acuerdo", "estoy de acuerdo",
      "está bien", "esta bien", "bien", "vale", "dale", "perfecto", "aprobado", "aprobada", "✓", "✅", "👍"}
YES = {"si", "sí", "s", "yes"}
NO = {"no", "n"}
REJECT = {"mal", "incorrecto", "incorrecta", "no estoy de acuerdo", "✗", "❌", "👎"}
# «¿Qué motor conviene?» no se responde con sí o no; «¿Hay base de datos?», sí
_OPEN_QUESTION = re.compile(r"^[¿\s]*(?:(?:a|en|con|de|para|por|desde|hasta|sobre)\s+)?"
                            r"(?:qu[eé]|cu[aá]l(?:es)?|c[oó]mo|cu[aá]nt[oa]s?|d[oó]nde|cu[aá]ndo|qui[eé]n(?:es)?)\b", re.IGNORECASE)


def _parse_answers(text: str) -> dict[str, str]:
    """``{id: respuesta}`` con lo que la persona escribió después de «Tu respuesta:». Vacías no figuran."""
    out: dict[str, list[str]] = {}
    did, open_ = None, False
    for line in text.splitlines():
        head = _HEAD_RE.match(line)
        if head:
            did, open_ = head.group(1), False
            continue
        if line.startswith("#"):
            did, open_ = None, False
            continue
        if did is None:
            continue
        m = _ANSWER_RE.match(line)
        if m:
            open_ = True
            out.setdefault(did, []).append(m.group(1).strip())
        elif open_ and _FIELD_RE.match(line):
            open_ = False
        elif open_:                                     # la respuesta puede seguir en las líneas de abajo
            out[did].append(line.strip())
    joined = {k: " ".join(x for x in v if x).strip() for k, v in out.items()}
    return {k: v for k, v in joined.items() if v}


def file_answers(root: Path) -> dict[str, str]:
    """Respuestas que la persona dejó escritas en ``decisiones-piloto.md`` y todavía no se aplican."""
    try:
        raw = report_path(root).read_bytes()
    except OSError:
        return {}
    for enc in (("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252")):
        try:
            return _parse_answers(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return {}


def _plain(text) -> str:
    return " ".join(str(text or "").lower().strip(" .,;:!¡*_`\"'«»").split())


def _polarity(text) -> str | None:
    """``sí`` o ``no`` si el texto empieza respondiendo eso; None si no."""
    first = re.split(r"[\s,.;:]", _plain(text), maxsplit=1)[0]
    return "sí" if first in YES else "no" if first in NO else None


def _kind(answer: str, d: dict) -> str:
    """Qué quiso decir la persona: ``ok`` (confirma), ``change`` (dice lo que corresponde) o ``unclear``.

    Un «sí» o un «no» a secas puede responder la pregunta o la decisión. Si lo decidido también es un sí o un no, se
    comparan. Si no, un «sí» solo confirma cuando la pregunta no se podía responder con sí o no. Ante la duda, no se
    aplica nada: confirmar lo contrario de lo que quiso decir sería peor que volver a preguntar.
    """
    plain = _plain(answer)
    if plain == _plain(d.get("chosen")):
        return "ok"
    parts = [p for p in (_plain(x) for x in re.split(r"[,;.]", plain)) if p]
    if parts and all(p in OK or p in YES for p in parts) and any(p in OK for p in parts):
        return "ok"
    if plain in YES or plain in NO:
        said, chose = _polarity(plain), _polarity(d.get("chosen"))
        if chose:
            return "ok" if said == chose else "change"
        return "ok" if said == "sí" and _OPEN_QUESTION.match(d.get("question") or "") else "unclear"
    return "unclear" if plain in REJECT or len(plain) < 2 else "change"


def review_file(root: Path, by: str = "human") -> dict:
    """Aplica de una vez lo que la persona respondió en el archivo.

    ``ok`` confirma; otro texto es lo que corresponde; lo que no se entiende (ver ``_kind``) queda en el archivo, igual que las respuestas de decisiones que ya no están en el ciclo. Devuelve lo confirmado, lo
    cambiado y lo que quedó sin aplicar con su motivo. Ninguna respuesta se borra sin aplicarse.
    """
    root = Path(root)
    if by != "human":
        raise ValueError("una decisión la revisa una persona, no un agente")
    out: dict = {"confirmed": [], "changed": [], "skipped": []}
    with _locked(root):
        items = _load_for_write(root)
        known = {d.get("id"): d for d in items}
        done = []
        for did, answer in sorted(file_answers(root).items()):
            d = known.get(did)
            kind = _kind(answer, d) if d else None
            if d is None:
                out["skipped"].append((did, "esa decisión ya no está en este ciclo"))
            elif kind == "unclear":
                out["skipped"].append((did, f"no sé si «{answer}» confirma «{str(d.get('chosen'))[:80]}» o lo cambia: escribe "
                                            "`ok` para confirmarla, o lo que corresponde"))
            else:
                _apply_review(d, kind, answer if kind == "change" else "", "", by, _state(root))
                d["review"]["via"] = "archivo"
                done.append((d, kind))
                out["confirmed" if kind == "ok" else "changed"].append(d)
        if done:
            _save(root, items, [d["id"] for d, _ in done])
    for d, kind in done:
        _after_review(root, d, kind)
    return out


# ------------------------------------------------------------------ resumen
def _to_apply(d: dict, st: dict) -> bool:
    """¿Sigue por aplicar lo que la persona cambió?

    Sí mientras no se haya abierto el encore que la aplica (``applied_cycle`` vacío) y durante todo ese ciclo, hasta
    que concluye.
    """
    if d.get("status") != "cambiada":
        return False
    try:
        target = int(d.get("applied_cycle") or 0)
        cycle = int(st.get("cycle") or 1)
    except (TypeError, ValueError):
        return True
    if not target:
        return True
    return target > cycle or (target == cycle and st.get("phase") != "concluido")


def summary(root: Path) -> dict:
    """Conteo para ``encorelab resume``: cuántas hay por revisar y cuáles cambió la persona y siguen por aplicar."""
    root = Path(root)
    items, bad = _inspect(root)
    st = _state(root)
    by = {s: [d for d in items if d.get("status") == s] for s in STATUSES}
    return {"total": len(items), "pending": [d["id"] for d in by["pendiente"]],
            "confirmed": len(by["confirmada"]),
            "to_apply": [d["id"] for d in by["cambiada"] if _to_apply(d, st)],
            # de esas, las que ya tienen ciclo: el encore que las aplica está abierto (las demás esperan a /encoreloop)
            "to_apply_now": [d["id"] for d in by["cambiada"] if d.get("applied_cycle") and _to_apply(d, st)],
            "answers": [] if bad else sorted(file_answers(root)), "damaged": bad}


def pending_ids(root: Path, impacts: tuple[str, ...] | list[str] | None = None) -> list[str]:
    """Ids por revisar, opcionalmente solo los de ciertos impactos (para confirmar en bloque)."""
    return [d["id"] for d in load(root) if d.get("status") == "pendiente" and (not impacts or d.get("impact") in impacts)]


# ------------------------------------------------------------------ registrar
def add(root: Path, question: str, chosen: str, why: str, options: list[str] | None = None, agent: str | None = None,
        impact: str = "medio", claim: str | None = None, did: str | None = None) -> dict:
    """Registra una decisión tomada por un agente en lugar de preguntar."""
    root = Path(root)
    question, chosen, why = (question or "").strip(), (chosen or "").strip(), (why or "").strip()
    if len(question) < 8:
        raise ValueError("falta `--question`: lo que habrías preguntado a la persona, con texto")
    if not chosen:
        raise ValueError("falta `--chosen`: la opción que elegiste")
    if len(why) < 12:
        raise ValueError(f"falta `--why`: por qué es {CRITERION} (una frase completa)")
    if impact not in IMPACTS:
        raise ValueError(f"impacto '{impact}' inválido: usa {', '.join(IMPACTS)}")
    st = _state(root)
    if not st:
        raise ValueError(f"este proyecto no tiene {ENCORE_DIR}/state.json: corre `encorelab init --yes` primero")
    if did is not None and not ID_RE.fullmatch(did):
        raise ValueError("el id debe tener la forma D-001")
    opts = [o.strip() for o in (options or []) if o and o.strip()]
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
def _apply_review(d: dict, result: str, value: str, note: str, by: str, st: dict) -> None:
    d["status"] = "confirmada" if result == "ok" else "cambiada"
    d["review"] = {"at": _now(), "by": by, "value": value if result == "change" else d["chosen"], "note": note}
    if result == "change":
        # por etapas la persona responde entre una y otra: lo que cambió se aplica en el ciclo en curso
        now = work_mode(st) != "piloto" and cycle_running(st)
        d["applied_cycle"] = int(st.get("cycle") or 1) if now else None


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
        _apply_review(found, result, value, note, by, _state(root))
        _save(root, items, [did])
    _after_review(root, found, result)
    return found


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
        for d in done:
            _apply_review(d, "ok", "", note, by, _state(root))
        _save(root, items, ids)
    for d in done:
        _after_review(root, d, "ok")
    return done


def _answer_claim(root: Path, st: dict, d: dict, result: str) -> None:
    from .claims.store import ClaimStore
    from .memory import record_answer
    store = ClaimStore(root / (st.get("output_folder") or DEFAULT_OUTPUT))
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
                store.save(f.stem, cs)
                record_answer(root, st, c.id, c.question or d["question"], answer, c.confidence, "human")
                return


# ------------------------------------------------------------------ encore
def carry_over(root: Path, cycle: int) -> None:
    """Encore: archiva las decisiones del ciclo y deja en ``aprendizajes.md`` las que la persona cambió.

    El ciclo nuevo conserva las que siguen por revisar y las cambiadas que todavía hay que aplicar (quedan «por
    aplicar» durante todo ese ciclo). Las confirmadas y las cambiadas que ya se aplicaron en el ciclo que cierra quedan
    en el archivo del ciclo, y el informe las sigue mostrando en «Ciclos anteriores».
    """
    root = Path(root)
    with _locked(root):
        items = _load_for_write(root)
        if not items:
            return
        _atomic_write(root / ENCORE_DIR / "cycles" / f"{cycle:02d}" / "decisions.json", _dump(items))
        changed = [d for d in items if d.get("status") == "cambiada" and not d.get("applied_cycle")]
        try:
            from .memory import memory_dir
            st = _state(root)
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
                if d.get("applied_cycle"):          # ya se aplicó en el ciclo que cierra
                    continue
                d["applied_cycle"] = cycle + 1
            keep.append(d)
        _save(root, keep)


# ------------------------------------------------------------------ salida legible y memoria
def _output(root: Path) -> Path:
    return root / (_state(root).get("output_folder") or DEFAULT_OUTPUT)


def report_path(root: Path) -> Path:
    return _output(Path(root)) / "memoria" / REPORT


def _render(root: Path, items: list[dict], answered: tuple[str, ...] | list[str] = ()) -> None:
    p = report_path(root)
    written = {k: v for k, v in file_answers(root).items() if k not in answered}      # lo que la persona ya respondió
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
              "> `ok` la confirma · cualquier otro texto es lo que corresponde · vacía queda pendiente.",
              "> Después escribe `/encorelab` en tu asistente, o corre `encorelab decide review --from-file` en la terminal.",
              ">",
              "> También puedes hacerlo por comando: `encorelab decide review D-001 --ok` · "
              "`encorelab decide review D-001 --change \"lo que corresponde\"` · todas las de bajo impacto: "
              "`encorelab decide review --ok --pending --impact bajo`",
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
        lines += ["", f"### {d['id']} · {d.get('phase') or '—'} · {d.get('agent') or '—'} · impacto {d.get('impact')} · "
                      f"{LABEL.get(d.get('status'), '?')}", "",
                  f"- **Lo que habría preguntado:** {d['question']}"]
        others = [o for o in d.get("options", []) if o != d["chosen"]]
        if others:
            lines.append("- **Otras opciones que consideró:** " + " · ".join(others))
        lines += [f"- **Decisión:** {d['chosen']}", f"- **Por qué:** {d.get('why') or '—'}"]
        if d.get("claim"):
            lines.append(f"- **Cacho que resuelve por supuesto:** `{d['claim']}` (queda 🟡 al ojímetro hasta que lo confirmes)")
        if d.get("status") == "pendiente" or d["id"] in written:
            lines.append(f"- **Tu respuesta:** {written.get(d['id'], '')}")
        r = d.get("review")
        if r:
            when = ("" if d.get("status") != "cambiada" else
                    f" · por aplicar en el ciclo {d['applied_cycle']}" if d.get("applied_cycle") and _to_apply(d, st) else
                    f" · aplicada en el ciclo {d['applied_cycle']}" if d.get("applied_cycle") else
                    f" · se aplica en el siguiente encore (`{NEXT_ENCORE}`)")
            lines.append(f"- **Revisión ({str(r.get('at', ''))[:10]}):** "
                         + (f"cambiada a «{r.get('value')}»" if d.get("status") == "cambiada" else "confirmada")
                         + (f" · {r['note']}" if r.get("note") else "") + when)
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
