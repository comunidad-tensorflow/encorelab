"""Decisiones del piloto automático: el agente decide, el kernel lo deja escrito y la persona revisa después.

En piloto automático (``state.autopilot``) ningún agente pregunta ni espera una respuesta. Cada vez que una fase
pediría algo a la persona, el agente elige **la opción que mejor sirve al objetivo del brief** (la que da el mejor
análisis o el mejor resultado), la registra con ``encorelab decide add`` y sigue::

    D-003 · datos · encore-dba · impacto alto
            pregunta: ¿Cuánto pesa la tabla pedidos y cuánto crece?
            decisión: diseñar para más de 10 millones de filas, con particionado por fecha
            por qué:  es el supuesto que no deja corta la base nueva; si pesa menos, el costo extra es bajo

- ``.encorelab/decisions.json``                 lo que lee la máquina (solo se escribe con ``encorelab decide``).
- ``<output>/memoria/decisiones-piloto.md``     lo que lee la persona: cada decisión, sus opciones y su porqué.

Si la decisión resuelve un 🔴 cacho (``--claim``), el kernel lo pasa a 🟡 «al ojímetro» con el supuesto anotado: nunca
queda 🟢 sin evidencia. La persona revisa cuando quiera::

    encorelab decide review D-003 --ok
    encorelab decide review D-003 --change "pesa 200 mil filas y no crece" --note "dato del DBA"

Una decisión cambiada no rehace el ciclo: queda marcada para aplicarse en el siguiente encore (``/encoreloop``).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR

FILE = f"{ENCORE_DIR}/decisions.json"
REPORT = "decisiones-piloto.md"
IMPACTS = ("alto", "medio", "bajo")
STATUSES = ("pendiente", "confirmada", "cambiada")
ICON = {"pendiente": "○", "confirmada": "🟢", "cambiada": "🟡"}
LABEL = {"pendiente": "por revisar", "confirmada": "confirmada", "cambiada": "cambiada por la persona"}
ID_RE = re.compile(r"D-\d{3,}")
CRITERION = "la opción que mejor sirve al objetivo del brief"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _state(root: Path) -> dict:
    return _read_json(Path(root) / ENCORE_DIR / "state.json") or {}


def load(root: Path) -> list[dict]:
    data = _read_json(Path(root) / FILE) or {}
    items = data.get("decisions", [])
    return items if isinstance(items, list) else []


def _save(root: Path, items: list[dict]) -> None:
    p = Path(root) / FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": "encorelab.decisions/1", "decisions": items}, indent=2, ensure_ascii=False) + "\n",
                 encoding="utf-8")
    _render(Path(root), items)


def summary(root: Path) -> dict:
    """Conteo para ``encorelab resume``: cuántas hay por revisar y cuántas cambió la persona sin aplicar todavía."""
    items = load(root)
    by = {s: [d for d in items if d.get("status") == s] for s in STATUSES}
    return {"total": len(items), "pending": [d["id"] for d in by["pendiente"]],
            "confirmed": len(by["confirmada"]),
            "to_apply": [d["id"] for d in by["cambiada"] if not d.get("applied_cycle")]}


def add(root: Path, question: str, chosen: str, why: str, options: list[str] | None = None, agent: str | None = None,
        impact: str = "medio", claim: str | None = None, did: str | None = None) -> dict:
    """Registra una decisión tomada por un agente en lugar de preguntar."""
    root = Path(root)
    question, chosen, why = (question or "").strip(), (chosen or "").strip(), (why or "").strip()
    if len(question) < 8:
        raise ValueError("falta `--question`: lo que habrías preguntado a la persona, con texto")
    if len(chosen) < 2:
        raise ValueError("falta `--chosen`: la opción que elegiste")
    if len(why) < 12:
        raise ValueError(f"falta `--why`: por qué es {CRITERION} (una frase completa)")
    if impact not in IMPACTS:
        raise ValueError(f"impacto '{impact}' inválido: usa {', '.join(IMPACTS)}")
    st = _state(root)
    if not st:
        raise ValueError(f"este proyecto no tiene {ENCORE_DIR}/state.json: corre `encorelab init` primero")
    items = load(root)
    if did is None:
        nums = [int(d["id"][2:]) for d in items if ID_RE.fullmatch(str(d.get("id", "")))]
        did = f"D-{(max(nums) + 1) if nums else 1:03d}"
    elif not ID_RE.fullmatch(did):
        raise ValueError("el id debe tener la forma D-001")
    if any(d.get("id") == did for d in items):
        raise ValueError(f"ya existe {did}")
    opts = [o.strip() for o in (options or []) if o and o.strip()]
    if chosen not in opts:
        opts.append(chosen)
    if not agent:
        from .state.machine import PHASES
        agent = (PHASES.get(st.get("phase", ""), {}) or {}).get("agent") or "encorelab"
    d = {"id": did, "at": _now(), "cycle": st.get("cycle", 1), "phase": st.get("phase"), "agent": agent,
         "mode": "piloto" if st.get("autopilot") else "paso", "question": question, "options": opts,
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
                    c.reclassify("inferred", f"supuesto del piloto automático ({did}): {chosen}", by="piloto")
                    # `external`: se muestra, pero no cuenta como evidencia para subir la claim a 🟢
                    c.evidence.append(Evidence(path=f"memoria/{REPORT}", kind="external",
                                               note=f"{did}: supuesto por revisar; no es evidencia del sistema"))
                    store.save(f.stem, cs)
                return claim_id
    raise ValueError(f"no existe la claim {claim_id}")


def review(root: Path, did: str, result: str, value: str = "", note: str = "", by: str = "human") -> dict:
    """La persona confirma (``ok``) o cambia (``change``) una decisión. Los agentes no revisan sus propias decisiones."""
    root = Path(root)
    if by != "human":
        raise ValueError("una decisión del piloto la revisa una persona, no un agente")
    if result not in ("ok", "change"):
        raise ValueError("usa `--ok` para confirmar o `--change \"lo que corresponde\"` para cambiarla")
    value, note = (value or "").strip(), (note or "").strip()
    if result == "change" and len(value) < 2:
        raise ValueError("falta el valor nuevo: `--change \"lo que corresponde\"`")
    items = load(root)
    for d in items:
        if d.get("id") == did:
            d["status"] = "confirmada" if result == "ok" else "cambiada"
            d["review"] = {"at": _now(), "by": by, "value": value if result == "change" else d["chosen"], "note": note}
            if result == "change":
                d["applied_cycle"] = None
            _save(root, items)
            st = _state(root)
            if d.get("claim") and st:
                _answer_claim(root, st, d, result)
            _log(root, f"decisión {did} {LABEL[d['status']]}" + (f": {value[:120]}" if result == "change" else ""))
            return d
    raise ValueError(f"no existe {did}")


def _answer_claim(root: Path, st: dict, d: dict, result: str) -> None:
    from .claims.store import ClaimStore
    from .memory import record_answer
    store = ClaimStore(root / (st.get("output_folder") or DEFAULT_OUTPUT))
    answer = d["review"]["value"] + (f" ({d['review']['note']})" if d["review"]["note"] else "")
    for f in store.files():
        cs = store.load(f.stem)
        for c in cs:
            if c.id == d["claim"]:
                c.reclassify("inferred", f"respuesta de la persona a {d['id']}: {answer}", by="human")
                c.status = "validated"
                store.save(f.stem, cs)
                record_answer(root, st, c.id, c.question or d["question"], answer, "inferred", "human")
                return


def carry_over(root: Path, cycle: int) -> None:
    """Encore: archiva las decisiones del ciclo y deja en ``aprendizajes.md`` las que la persona cambió.

    El ciclo nuevo conserva las que siguen por revisar y las cambiadas (que ahora se aplican); las confirmadas
    quedan en el archivo del ciclo."""
    root = Path(root)
    items = load(root)
    if not items:
        return
    arch = root / ENCORE_DIR / "cycles" / f"{cycle:02d}"
    arch.mkdir(parents=True, exist_ok=True)
    (arch / "decisions.json").write_text(json.dumps({"schema": "encorelab.decisions/1", "decisions": items}, indent=2,
                                                    ensure_ascii=False) + "\n", encoding="utf-8")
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
            lines = [f"\n## Ciclo {cycle} · decisiones del piloto que la persona cambió (aplicar en el siguiente)"]
            for d in changed:
                lines.append(f"- 🟡 **{d['id']}** ({d.get('phase')}, {d.get('agent')}): {d['question']} · el piloto eligió "
                             f"«{d['chosen']}»; la persona indicó «{d['review']['value']}»"
                             + (f" · {d['review']['note']}" if d["review"].get("note") else ""))
            with p.open("a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
    except OSError:
        pass
    keep = [d for d in items if d.get("status") != "confirmada"]
    for d in keep:
        if d.get("status") == "cambiada" and not d.get("applied_cycle"):
            d["applied_cycle"] = cycle + 1
    _save(root, keep)


# ------------------------------------------------------------------ salida legible y memoria
def _output(root: Path) -> Path:
    return root / (_state(root).get("output_folder") or DEFAULT_OUTPUT)


def report_path(root: Path) -> Path:
    return _output(Path(root)) / "memoria" / REPORT


def _render(root: Path, items: list[dict]) -> None:
    p = report_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda s: str(s or "—").replace("|", "¦").replace("\n", " ")
    n = {s: sum(1 for d in items if d.get("status") == s) for s in STATUSES}
    lines = ["# Decisiones del piloto automático", "",
             "> En piloto automático EncoreLab no pregunta: decide, lo deja escrito aquí y sigue.",
             f"> El criterio es siempre el mismo: {CRITERION}.",
             "> Revisa cada una y confírmala o cámbiala:",
             "> `encorelab decide review D-001 --ok` · `encorelab decide review D-001 --change \"lo que corresponde\" --note \"por qué\"`",
             "> Archivo generado por `encorelab decide`; la fuente es `.encorelab/decisions.json`.", "",
             f"**Por revisar: {n['pendiente']}** · confirmadas: {n['confirmada']} · cambiadas: {n['cambiada']}", "",
             "| | ID | Fase | Agente | Lo que habría preguntado | Lo que decidió | Impacto | Estado |", "|---|---|---|---|---|---|---|---|"]
    order = {"alto": 0, "medio": 1, "bajo": 2}
    ranked = sorted(items, key=lambda d: (d.get("status") != "pendiente", order.get(d.get("impact"), 1), d.get("id", "")))
    for d in ranked:
        lines.append(f"| {ICON.get(d.get('status'), '?')} | {d['id']} | {clean(d.get('phase'))} | {clean(d.get('agent'))} | "
                     f"{clean(d['question'])} | {clean(d['chosen'])} | {d.get('impact')} | {LABEL.get(d.get('status'), '?')} |")
    if not items:
        lines.append("| | — | | | (sin decisiones todavía) | | | |")
    if items:
        lines += ["", "## Detalle"]
    for d in ranked:
        lines += ["", f"### {d['id']} · {d.get('phase') or '—'} · {d.get('agent') or '—'} · impacto {d.get('impact')} · "
                      f"{LABEL.get(d.get('status'), '?')}", "",
                  f"- **Lo que habría preguntado:** {d['question']}"]
        others = [o for o in d.get("options", []) if o != d["chosen"]]
        if others:
            lines.append("- **Otras opciones que consideró:** " + " · ".join(others))
        lines += [f"- **Decisión:** {d['chosen']}", f"- **Por qué:** {d['why']}"]
        if d.get("claim"):
            lines.append(f"- **Cacho que resuelve por supuesto:** `{d['claim']}` (queda 🟡 al ojímetro hasta que lo confirmes)")
        r = d.get("review")
        if r:
            lines.append(f"- **Revisión ({r.get('at', '')[:10]}):** " + (f"cambiada a «{r['value']}»" if d["status"] == "cambiada" else "confirmada")
                         + (f" · {r['note']}" if r.get("note") else "")
                         + (f" · se aplica en el ciclo {d['applied_cycle']}" if d.get("applied_cycle") else
                            (" · se aplica en el siguiente encore (`/encoreloop`)" if d["status"] == "cambiada" else "")))
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")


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
