"""Hipótesis verificables: el tiempo 2 del Método Encore (HDD, Hypothesis-Driven Development).

Cada cambio importante se declara como una apuesta que se puede refutar::

    H-001 · si: separamos el cálculo de calidad por tipo de ítem
            entonces: la complejidad por función baja al menos 30 %
            métrica: quality.cc_per_function  <=  -30%

El kernel guarda las hipótesis en ``.encorelab/hypotheses.json`` y las resume en ``<output>/hipotesis.md``.
``encorelab hypothesis check`` las evalúa con números que ya mide sin IA:

- ``quality.<campo>``  → ``.encorelab/quality.json`` (``loc``, ``functions``, ``cc_total``, ``cc_per_function``,
  ``cc_per_100_loc``, ``test_ratio``, ``files``). El objetivo puede ser absoluto (``2.5``) o relativo al legado
  (``-30%``, ``+10%``). Vale con punto o con coma decimal; ``1.000`` no se acepta, porque puede ser mil o uno: se
  escribe ``1000`` o ``1.0``.
- ``parity.ratio`` / ``parity.passed`` / ``parity.failed`` → ``.encorelab/parity-report.json``.
- ``security.open_blocking`` / ``security.total`` → ``.encorelab/security-target.json``.
- ``db.open_high`` → ``.encorelab/db-target.json``.
- ``manual`` → la métrica vive fuera del kernel (encuesta, tiempo de un proceso, ventas): la cierra una persona con
  ``encorelab hypothesis close H-001 --result confirmada|refutada --note …``.

Compuertas (las aplica ``state advance``):

- ``arquitectura`` no cierra sin al menos una hipótesis con métrica (salvo ruta ``forge``, que no construye).
- ``entrega`` no cierra con hipótesis ``abierta`` o ``inconclusa``. Una hipótesis **refutada sí deja entregar**: es
  aprendizaje para el siguiente encore, y queda escrita.

En piloto automático nadie le pregunta a la persona, así que las compuertas no pueden depender de ella ni quedar
vacías:

- ``arquitectura`` exige al menos una hipótesis que mida el kernel (una ``manual`` no cuenta).
- En ``entrega`` las ``manual`` no frenan: quedan para la persona, y ``hypothesis check`` dice lo mismo que la compuerta.
- Un objetivo relativo (``-30%``) solo se acepta si hay una línea base distinta de cero con qué comparar.
- El piloto puede **retirar** (nunca confirmar ni refutar) una hipótesis que el kernel ya intentó medir y no puede:
  ``encorelab hypothesis close H-001 --result descartada --by piloto --note …``. Queda una decisión para la persona, y
  la entrega pide que al menos otra hipótesis sí esté medida.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR
from .state import machine
from .state.machine import decides_alone, person_at_terminal, work_mode
from .idioma import constantes, medida, texto

_K = constantes(globals(), "hypothesis")

FILE = f"{ENCORE_DIR}/hypotheses.json"
OPS = {"<=": lambda v, t: v <= t, ">=": lambda v, t: v >= t, "<": lambda v, t: v < t,
       ">": lambda v, t: v > t, "==": lambda v, t: v == t}
STATUSES = ("abierta", "confirmada", "refutada", "inconclusa", "descartada")
# Cómo se muestra cada estado. La clave es lo que se guarda y lo que se escribe en `--result`.
STATUS_NAME = _K("STATUS_NAME", lambda: {
    "abierta": texto("hypothesis.status_name.abierta"),
    "confirmada": texto("hypothesis.status_name.confirmada"),
    "refutada": texto("hypothesis.status_name.refutada"),
    "inconclusa": texto("hypothesis.status_name.inconclusa"),
    "descartada": texto("hypothesis.status_name.descartada"),
})
OPEN = ("abierta", "inconclusa")
MEASURED = ("confirmada", "refutada")
REPORTS = {"quality": "quality.json", "parity": "parity-report.json", "security": "security-target.json",
           "db": "db-target.json"}
HOW_TO_MEASURE = {"quality": "encorelab quality", "parity": "encorelab parity", "security": "encorelab security --target",
                  "db": "encorelab db --target"}
QUALITY_KEYS = ("files", "loc", "functions", "cc_total", "cc_per_function", "cc_per_100_loc", "test_ratio")
SOURCES = {
    "quality": QUALITY_KEYS,
    "parity": ("ratio", "passed", "failed"),
    "security": ("open_blocking", "total"),
    "db": ("open_high",),
}
ID_RE = re.compile(r"H-\d{3,}")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_bytes())      # desde bytes: vale con BOM y en UTF-16 (lo que guarda PowerShell 5.1)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _state(root: Path) -> dict:
    st = _read_json(root / ENCORE_DIR / "state.json")
    return st if isinstance(st, dict) else {}


def _route(root: Path, st: dict) -> str | None:
    """La ruta del ciclo: la del estado y, antes de que el brief se adopte, la del brief."""
    if st.get("route"):
        return st["route"]
    brief = _read_json(root / ENCORE_DIR / "brief.json")
    return brief.get("route") if isinstance(brief, dict) else None


def load(root: Path) -> list[dict]:
    data = _read_json(Path(root) / FILE)
    items = data.get("hypotheses", []) if isinstance(data, dict) else []
    return items if isinstance(items, list) else []


def _save(root: Path, items: list[dict]) -> None:
    p = Path(root) / FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": "encorelab.hypotheses/1", "hypotheses": items}, indent=2, ensure_ascii=False),
                 encoding="utf-8")
    _render(Path(root), items)


def validate_metric(metric: str) -> str | None:
    """Devuelve un error si la métrica no es ``manual`` ni ``fuente.campo`` conocido."""
    if metric == "manual":
        return None
    src, _, key = metric.partition(".")
    if src not in SOURCES or key not in SOURCES[src]:
        known = ", ".join(f"{s}.{k}" for s, ks in SOURCES.items() for k in ks)
        return texto("hypothesis.validate_metric.metrica_desconocida_usa_manual_o", metric=metric, known=known)
    return None


def _number(text: str, shown: str) -> float:
    """El número de un objetivo, escrito con punto o con coma: «2,5» y «2.5» valen 2.5. ``ValueError`` si no se entiende.

    - Con los dos signos, el último es el decimal y el otro separa miles: «1.234,5» y «1,234.5» valen 1234.5.
    - El mismo signo repetido separa miles: «1.234.567».
    - Un solo signo con tres cifras justas después y de 1 a 3 cifras antes, que no sean 0, se puede leer como miles o
      como decimales («1.000», «12,345»): no se adivina. «0,125» y «1234.567» no tienen esa duda.
    """
    unknown = texto("hypothesis.number.no_entiendo_como_numero_para", shown=shown)
    m = re.fullmatch(r"([+-]?)([\d.,]*\d[\d.,]*)", text)
    if m:
        sign, body = m.groups()
        used = [c for c in body if c in ".,"]
        if len(set(used)) == 2:
            whole, frac = body.rsplit(used[-1], 1)
            if not re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", whole) or used[-1] in whole or not frac:
                raise ValueError(unknown)
            text = f"{sign}{re.sub('[.,]', '', whole)}.{frac}"
        elif len(used) > 1:
            if not re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", body):
                raise ValueError(unknown)
            text = sign + re.sub("[.,]", "", body)
        elif used:
            whole, frac = body.split(used[0])
            if len(frac) == 3 and 1 <= len(whole) <= 3 and int(whole):
                pct = "%" if shown.endswith("%") else ""
                other = frac.rstrip("0") or "0"
                other = other if len(other) < 3 else frac + "0"
                raise ValueError(
                    texto("hypothesis.number.no_se_cuanto_es_puede",
                          shown=shown,
                          dato=texto("hypothesis.number.el_punto") if used[0] == '.' else texto("hypothesis.number.la_coma"),
                          sign=sign, whole=whole, frac=frac, pct=pct, used=used[0], other=other))
    try:
        return float(text.replace(",", "."))
    except ValueError:
        raise ValueError(unknown) from None


def _parse_target(target: str | float | None) -> tuple[float | None, bool]:
    """``-30%`` → (-30.0, True) relativo; ``2.5`` → (2.5, False) absoluto. ``ValueError`` si el número no se entiende o
    se puede leer de dos formas (ver ``_number``)."""
    if target is None or target == "":
        return None, False
    s = str(target).strip()
    if s.endswith("%"):
        return _number(s[:-1].strip(), s), True
    return _number(s, s), False


def _relative_problem(root: Path, metric: str, st: dict) -> str | None:
    """Por qué un objetivo relativo no se podría medir nunca, o None si hay (o puede haber) línea base."""
    key = metric.partition(".")[2]
    absolute = texto("hypothesis.relative_problem.usa_un_objetivo_absoluto_por")
    if _route(root, st) == "nuevo":
        return (texto("hypothesis.relative_problem.en_la_ruta_nuevo_no", absolute=absolute))
    q = _read_json(root / ENCORE_DIR / "quality.json")
    before = q.get("before") if isinstance(q, dict) else None
    if isinstance(before, dict):
        if not before.get(key):
            return (texto("hypothesis.relative_problem.la_linea_base_del_legado", key=key, absolute=absolute))
        return None
    if decides_alone(st):
        return (texto("hypothesis.relative_problem.un_objetivo_relativo_necesita_la",
            mode_name=machine.MODE_NAME[work_mode(st)]))
    return None


def add(root: Path, si: str, entonces: str, metric: str, op: str = "<=", target: str | None = None,
        author: str | None = None, hid: str | None = None) -> dict:
    """Declara una hipótesis. Sin ``author``, firma «piloto» si el modo es sin preguntas (piloto automático o etapa
    autónoma) y no hay una persona en la terminal; si no, «human»."""
    root = Path(root)
    st = _state(root)
    if not author:
        author = "piloto" if decides_alone(st) and not person_at_terminal() else "human"
    if len((si or "").strip()) < 5 or len((entonces or "").strip()) < 5:
        raise ValueError(texto("hypothesis.add.una_hipotesis_necesita_si_que"))
    err = validate_metric(metric)
    if err:
        raise ValueError(err)
    if metric != "manual":
        if op not in OPS:
            raise ValueError(texto("hypothesis.add.operador_invalido_usa_uno_de", op=op, ops=', '.join(OPS)))
        value, relative = _parse_target(target)
        if value is None:
            raise ValueError(texto("hypothesis.add.falta_target_numero_o_porcentaje"))
        if relative and not metric.startswith("quality."):
            raise ValueError(texto("hypothesis.add.un_objetivo_relativo_solo_vale"))
        if relative:
            bad = _relative_problem(root, metric, st)
            if bad:
                raise ValueError(bad)
    items = load(root)
    if hid is None:
        nums = [int(h["id"][2:]) for h in items if ID_RE.fullmatch(h["id"])]
        hid = f"H-{(max(nums) + 1) if nums else 1:03d}"
    elif not ID_RE.fullmatch(hid):
        raise ValueError(texto("hypothesis.add.el_id_debe_tener_la"))
    if any(h["id"] == hid for h in items):
        raise ValueError(texto("hypothesis.add.ya_existe", hid=hid))
    h = {"id": hid, "si": si.strip(), "entonces": entonces.strip(), "metric": metric,
         "op": op if metric != "manual" else None, "target": str(target) if metric != "manual" else None,
         "status": "abierta", "author": author, "phase": st.get("phase"), "created_at": _now(),
         "value": None, "baseline": None, "note": None, "evaluated_at": None}
    items.append(h)
    _save(root, items)
    _log(root, texto("hypothesis.add.hipotesis_registrada_si",
          hid=hid, author=author, si=h['si'][:80], entonces=h['entonces'][:80]))
    return h


def _measure(root: Path, metric: str) -> tuple[float | None, float | None, str | None]:
    """(valor actual, línea base o None, motivo si no hay datos)."""
    src, _, key = metric.partition(".")
    enc = root / ENCORE_DIR
    if src == "quality":
        q = _read_json(enc / "quality.json")
        if not q:
            return None, None, texto("hypothesis.measure.falta_encorelab_quality_no_hay")
        after = (q.get("after") or {}).get(key)
        before = (q.get("before") or {}).get(key)
        return after, before, None if after is not None else texto("hypothesis.measure.quality_json_no_tiene_de", key=key)
    if src == "parity":
        r = _read_json(enc / "parity-report.json")
        if not r:
            return None, None, texto("hypothesis.measure.falta_encorelab_parity")
        # Sin los dos lados no hay paridad que medir: un informe con un lado omitido o de un solo lado (--side)
        # no confirma ni refuta nada, aunque ese lado pase todos sus escenarios.
        if r.get("sides_skipped"):
            return None, None, texto("hypothesis.measure.la_ultima_paridad_no_corrio") + "; ".join(
                f"{n}: {w}" for n, w in r["sides_skipped"].items()) + ")"
        if r.get("partial"):
            return None, None, texto("hypothesis.measure.la_ultima_paridad_corrio_un")
        if key == "ratio":
            return (round(r["passed"] / r["scenarios"], 3) if r.get("scenarios") else None), None, None
        return r.get(key), None, None
    if src == "security":
        r = _read_json(enc / "security-target.json")
        if not r:
            return None, None, texto("hypothesis.measure.falta_encorelab_security_target")
        return r.get(key), None, None
    if src == "db":
        r = _read_json(enc / "db-target.json")
        if not r:
            return None, None, texto("hypothesis.measure.falta_encorelab_db_target")
        return r.get(key), None, None
    return None, None, texto("hypothesis.measure.metrica_manual_la_cierra_una")


def evaluate(h: dict, root: Path) -> dict:
    """Evalúa una hipótesis sin modificar el archivo."""
    if h["status"] in ("descartada",) or h["metric"] == "manual":
        return h
    value, base, why = _measure(root, h["metric"])
    res = dict(h, evaluated_at=_now(), baseline=base)
    try:
        target, relative = _parse_target(h["target"])
    except ValueError as e:
        # un objetivo que hoy no se aceptaría al declararla («1.000», de una versión anterior): no se mide contra un
        # número adivinado
        res.update(status="inconclusa", value=value, note=texto("hypothesis.evaluate.esta_hipotesis_ya_esta_guardada", e=e))
        return res
    if value is None:
        res.update(status="inconclusa", value=None, note=why)
        return res
    if relative:
        if not base:
            res.update(status="inconclusa", value=value, note=texto("hypothesis.evaluate.no_hay_linea_base_del"))
            return res
        change = round(100 * (value - base) / base, 1)
        ok = OPS[h["op"]](change, target)
        res.update(value=value, note=texto("hypothesis.evaluate.cambio_legado_nueva_objetivo",
              change=medida(format(change, '+.1f')), base=medida(base), value=medida(value), op=h['op'], target=format(target, '+.0f')))
    else:
        ok = OPS[h["op"]](float(value), target)
        res.update(value=value, note=texto("hypothesis.evaluate.valor_objetivo",
              value=medida(value), op=h['op'], target=medida(format(target, 'g'))))
    res["status"] = "confirmada" if ok else "refutada"
    return res


def status_name(status):
    """Cómo se muestra el estado de una hipótesis. Uno que no se conoce sale tal cual."""
    return STATUS_NAME.get(status, status) if isinstance(status, str) else status


def check(root: Path) -> dict:
    root = Path(root)
    items = load(root)
    out = []
    for h in items:
        if h["status"] in ("descartada",) or h["metric"] == "manual":
            out.append(h)
            continue
        r = evaluate(h, root)
        if r["status"] != h["status"]:
            _log(root, texto("hypothesis.check.hipotesis", id=h['id'], status=status_name(r['status']), dato=r.get('note') or ''))
        out.append(r)
    _save(root, out)
    counts = {s: sum(1 for h in out if h["status"] == s) for s in STATUSES}
    # La misma regla que la compuerta de entrega: sin preguntas, las `manual` no frenan y quedan para la persona.
    auto = decides_alone(_state(root))
    for_person = [h["id"] for h in out if auto and h["status"] in OPEN and h["metric"] == "manual"]
    return {"hypotheses": out, "counts": counts, "autopilot": auto, "for_person": for_person,
            "open": [h["id"] for h in out if h["status"] in OPEN and h["id"] not in for_person],
            "markdown": f"{_output(root).name}/hipotesis.md"}


def _not_measured_yet(root: Path, metric: str) -> str | None:
    """El comando que falta correr si todavía nadie intentó medir esta métrica; None si el intento ya existe."""
    src = metric.partition(".")[0]
    data = _read_json(root / ENCORE_DIR / REPORTS.get(src, ""))
    if not isinstance(data, dict) or (src == "quality" and not isinstance(data.get("after"), dict)):
        return HOW_TO_MEASURE.get(src)
    return None


def close(root: Path, hid: str, result: str, note: str, by: str = "human") -> dict:
    """Cierre a mano. Lo hace una persona: métricas manuales, hipótesis inconclusas o descartadas.

    Única excepción: en piloto automático y en etapa autónoma el agente puede **retirar** (``descartada``) una hipótesis medible que el
    kernel ya intentó medir y dejó inconclusa. Queda firmada por el piloto y con una decisión para la persona.
    """
    root = Path(root)
    if result not in ("confirmada", "refutada", "descartada"):
        raise ValueError(texto("hypothesis.close.el_resultado_debe_ser_confirmada"))
    note = (note or "").strip()
    if len(note) < 10:
        raise ValueError(texto("hypothesis.close.cerrar_una_hipotesis_exige_note"))
    items = load(root)
    h = next((x for x in items if x["id"] == hid), None)
    if by == "human":
        if h is None:
            raise ValueError(texto("hypothesis.close.no_existe", hid=hid))
        h.update(status=result, note=note, evaluated_at=_now(), closed_by=by)
        _save(root, items)
        _log(root, texto("hypothesis.close.hipotesis_cerrada_por_una_persona", hid=hid, result=status_name(result), note=note[:120]))
        return h
    st = _state(root)
    if not decides_alone(st) or result != "descartada":
        raise ValueError(texto("hypothesis.close.solo_una_persona_cierra_una"))
    if h is None:
        raise ValueError(texto("hypothesis.close.no_existe", hid=hid))
    if h["metric"] == "manual":
        raise ValueError(texto("hypothesis.close.es_manual_la_cierra_la", hid=hid))
    now = evaluate(h, root)
    if now["status"] != "inconclusa":
        raise ValueError(texto("hypothesis.close.si_se_puede_medir_hoy", hid=hid, status=status_name(now['status'])))
    pending = _not_measured_yet(root, h["metric"])
    if pending:
        raise ValueError(texto("hypothesis.close.todavia_no_se_intento_medir", hid=hid, pending=pending))
    from . import decisions
    why = now.get("note") or texto("hypothesis.close.el_kernel_no_puede_medirla")
    d = decisions.add(root, question=texto("hypothesis.close.que_hacer_con_la_hipotesis",
          hid=hid, entonces=h['entonces'][:100]),
                      chosen=texto("hypothesis.close.retirarla_y_dejarlo_anotado"),
                          options=[texto("hypothesis.close.dejarla_abierta_hasta_que_la")],
                      why=texto("hypothesis.close.no_se_puede_medir", why=why, note=note), impact="medio")
    h.update(status="descartada", note=texto("hypothesis.close.retirada_por_el_piloto", id=d['id'], why=why, note=note),
        evaluated_at=_now(),
             closed_by="piloto", decision=d["id"])
    _save(root, items)
    _log(root, texto("hypothesis.close.hipotesis_retirada_por_el_piloto", hid=hid, id=d['id'], note=note[:120]))
    return h


def known_ids(root: Path) -> set[str]:
    return {h["id"] for h in load(root)}


def gate_reasons(root: Path, phase: str, route: str | None, autopilot: bool = False,
                 mode: str | None = None) -> list[str]:
    """``autopilot``: el modo es sin preguntas (piloto automático o etapa autónoma; ``mode`` lo nombra). Las hipótesis ``manual`` (se miden fuera del sistema y las cierra una persona) no frenan la
    entrega; quedan abiertas y `encorelab resume` se las recuerda a la persona. Las medibles se exigen igual."""
    mode = mode or texto("hypothesis.gate_reasons.en_piloto_automatico")
    items = load(root)
    if phase == "arquitectura" and route != "forge":
        alive = [h for h in items if h["status"] != "descartada"]
        if not alive:
            return [texto("hypothesis.gate_reasons.metodo_encore_falta_al_menos")]
        if autopilot and not [h for h in alive if h["metric"] != "manual"]:
            # con solo una `manual` el piloto pasaría esta compuerta y la de entrega sin que nada se mida
            return [texto("hypothesis.gate_reasons.metodo_encore_la_hipotesis_debe", mode=mode)]
    if phase == "entrega" and items:
        # no se confía en el estado guardado: las medibles se vuelven a medir aquí
        items = [h if h["metric"] == "manual" or h["status"] == "descartada" else evaluate(h, Path(root)) for h in items]
        open_ = [h["id"] for h in items if h["status"] in OPEN and not (autopilot and h["metric"] == "manual")]
        if open_ and autopilot:
            # en piloto automático la salida no puede ser un comando que solo firma la persona
            return [texto("hypothesis.gate_reasons.metodo_encore_hipotesis_sin_resolver",
                  n_open=len(open_), open=', '.join(open_))]
        if open_:
            return [texto("hypothesis.gate_reasons.metodo_encore_hipotesis_sin_resolver_2",
                  n_open=len(open_), open=', '.join(open_))]
        withdrawn = [h["id"] for h in items if h.get("closed_by") == "piloto"]
        if autopilot and withdrawn and not [h for h in items if h["metric"] != "manual" and h["status"] in MEASURED]:
            return [texto("hypothesis.gate_reasons.metodo_encore_el_piloto_retiro", withdrawn=', '.join(withdrawn))]
    return []


def carry_over(root: Path, cycle: int) -> None:
    """Al pasar al siguiente encore: lo aprendido queda en la memoria y el ciclo nuevo parte en limpio."""
    root = Path(root)
    items = load(root)
    if not items:
        return
    st = _state(root)
    try:
        from .memory import memory_dir
        mem = memory_dir(root, st)
        mem.mkdir(parents=True, exist_ok=True)
        p = mem / "aprendizajes.md"
        if not p.exists():
            p.write_text(texto("hypothesis.carry_over.aprendizajes_por_ciclo_las_hipotesis"), encoding="utf-8")
        lines = [texto("hypothesis.carry_over.ciclo", cycle=cycle)]
        for h in items:
            lines.append(texto("hypothesis.carry_over.si_entonces",
                  icon=ICON.get(h['status'], '?'), id=h['id'], status=status_name(h['status']), si=h['si'], entonces=h['entonces'])
                         + (f" · {h['note']}" if h.get("note") else ""))
        with p.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass
    _save(root, [])


# ------------------------------------------------------------------ salida legible y memoria
def _output(root: Path) -> Path:
    return root / (_state(root).get("output_folder") or DEFAULT_OUTPUT)


ICON = {"abierta": "○", "confirmada": "🟢", "refutada": "🔴", "inconclusa": "🟡", "descartada": "⊘"}


def _render(root: Path, items: list[dict]) -> None:
    out = _output(root)
    out.mkdir(parents=True, exist_ok=True)
    lines = [texto("hypothesis.render.hipotesis_del_ciclo"), "",
             texto("hypothesis.render.tiempo_2_del_metodo_encore"),
             texto("hypothesis.render.archivo_generado_por_encorelab"), "",
             texto("hypothesis.render.id_si_entonces_metrica_objetivo"), "|---|---|---|---|---|---|---|"]
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    for h in items:
        goal = texto("hypothesis.render.persona") if h["metric"] == "manual" else f"{h['op']} {h['target']}"
        lines.append(f"| {ICON.get(h['status'], '?')} | {h['id']} | {clean(h['si'])} | {clean(h['entonces'])} | "
                     f"`{h['metric']}` | {goal} | {status_name(h['status'])}: {clean(h.get('note'))} |")
    if not items:
        lines.append(texto("hypothesis.render.sin_hipotesis_todavia"))
    (out / "hipotesis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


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
