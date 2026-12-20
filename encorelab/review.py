"""Los Fiscales: revisión dual con dos LLM distintos, sin quemar tokens.

"Ponerlos a pelear en el buen sentido": el mismo paquete de evidencia lo juzgan dos
fiscales de proveedores distintos (por defecto Claude y Codex). Es poco probable que dos
modelos distintos cometan el mismo error; donde discrepan, decide un humano.

Por qué no quema tokens:

1. **Muestra acotada** (``sample``, defecto 20 claims), priorizando 🟢 (el error caro es
   un 🟢 inventado) y estratificando por unidad.
2. **Contexto mínimo**: cada fiscal recibe solo la afirmación y el extracto citado
   (líneas ± 2), no el repositorio.
3. **Una sola ronda** (``max_rounds = 1``): no hay debate infinito; el desacuerdo se
   convierte en pregunta para el humano.
4. El kernel reconcilia sin LLM.

Roles:

- ``critic``    (Fiscal A, y el *cross* con otro proveedor): ¿la evidencia sostiene la afirmación?
- ``optimizer`` (Fiscal B): propone mejoras funcionales y de flujo antes del diseño nuevo.

Archivos en ``.encorelab/review/``: ``packet.json`` · ``<fiscal>-<rol>.jsonl`` ·
``reconcile.json`` · ``proposals.json``.
"""
from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import time
from collections import defaultdict
from pathlib import Path

from .claims.model import Claim, now_iso

REVIEW_DIR = "review"
VERDICTS = ("supported", "partial", "unsupported", "unverifiable")

DEFAULT_ENGINES = {
    # {prompt} se reemplaza por el texto del prompt. Ajustable en .encorelab/config.json → "review_engines".
    "claude": ["claude", "-p", "{prompt}", "--output-format", "text", "--max-turns", "1", "--permission-mode", "dontAsk"],
    "codex": ["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "{prompt}"],
    "gemini": ["gemini", "-p", "{prompt}"],
}

CRITIC_PROMPT = """Eres un FISCAL de EncoreLab. Tu único trabajo: decidir si la EVIDENCIA citada sostiene cada AFIRMACIÓN
sobre un sistema de software. No eres amable ni creativo: eres un auditor. No inventes contexto que no esté en el extracto.
Las líneas que aparecen antes de "(contexto que encierra el extracto)" son las condiciones, bucles y funciones
que contienen la evidencia: úsalas para saber bajo qué condición corre el código citado.

Para cada ítem responde un veredicto:
- "supported": el extracto dice exactamente eso.
- "partial": el extracto sostiene parte; la afirmación exagera, generaliza u omite una condición.
- "unsupported": el extracto no dice eso o dice lo contrario (posible alucinación).
- "unverifiable": el extracto no basta para juzgar (depende de otro archivo, de configuración o de un servicio externo).

Responde SOLO con un arreglo JSON, sin texto antes ni después, con un objeto por ítem:
[{{"claim_id": "...", "verdict": "supported|partial|unsupported|unverifiable", "reason": "una oración", "suggested_confidence": "confirmed|inferred|gap"}}]

ÍTEMS:
{items}
"""

OPTIMIZER_PROMPT = """Eres el FISCAL OPTIMIZADOR de EncoreLab. Recibes afirmaciones verificadas sobre un sistema existente y el
objetivo del nuevo ciclo. Propón como máximo {max_props} mejoras funcionales o de flujo que valga la pena considerar ANTES de
diseñar la nueva versión. Prioriza: reglas de negocio frágiles, pasos manuales que podrían ser automáticos (IA, humano o híbrido),
riesgos de seguridad y deuda que encarece el cambio. Clasifica cada propuesta por ola (1 eficiencia, 2 calidad, 3 sistema nuevo).
No propongas cosas que contradigan las restricciones.

OBJETIVO DEL CICLO: {objective}
RESTRICCIONES: {constraints}

Responde SOLO con un arreglo JSON:
[{{"title": "...", "problem": "...", "proposal": "...", "wave": 1, "effort": "S|M|L", "benefit": "...", "risk": "...", "claims": ["C-..."], "ownership": "ai|human|hybrid"}}]

AFIRMACIONES:
{items}
"""


# ------------------------------------------------------------------ packet
_CONT = ("}", "else", "elif", "except", "catch", "finally", "case", "when", "rescue", "elsif")


def _indent(s: str) -> int:
    return len(s) - len(s.lstrip(" \t").replace("\t", "    ")) if s.strip() else -1


def scope_chain(lines: list[str], a: int, max_lines: int = 10) -> list[int]:
    """Líneas que *encierran* la línea ``a`` (ifs, bucles, funciones, clases), de afuera hacia adentro.

    Determinista y agnóstico del lenguaje: sube buscando líneas con menor sangría. Si una de ellas es la
    continuación de un bloque (``} else {``, ``elif``, ``except``…), incluye también la apertura del bloque.
    Así un fiscal ve *bajo qué condición* corre el extracto (p.ej. a qué tipo de artículo aplica).
    """
    if not 0 < a <= len(lines):
        return []
    cur = _indent(lines[a - 1])
    out: list[int] = []
    n = a - 2
    need_opener = lines[a - 1].strip().startswith(_CONT)  # el extracto parte en un `} else {`
    while n >= 0 and len(out) < max_lines and cur != 0:
        ln = lines[n]
        ind = _indent(ln)
        if ind >= 0 and (ind < cur or (need_opener and ind == cur)):
            stripped = ln.strip()
            if need_opener and ind == cur and stripped.startswith(_CONT):
                out.append(n + 1); n -= 1; continue
            out.append(n + 1)
            need_opener = stripped.startswith(_CONT)
            cur = ind
        n -= 1
    return sorted(out)


def _excerpt(root: Path, path: str, a: int | None, b: int | None, ctx: int = 2, cap: int = 40) -> str:
    p = root / path
    if not p.is_file() or a is None:
        return ""
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    s, e = max(1, a - ctx), min(len(lines), (b or a) + ctx)
    if e - s + 1 > cap:
        e = s + cap - 1
    scope = [n for n in scope_chain(lines, a) if n < s]
    head = []
    if scope:
        head = [f"{n:>5} | {lines[n - 1]}" for n in scope] + ["  ... | (contexto que encierra el extracto)"]
    return "\n".join(head + [f"{n:>5} | {lines[n - 1]}" for n in range(s, e + 1)])


def build_packet(root: Path, claims: list[Claim], sample: int = 20, unit: str | None = None, seed: int = 7) -> dict:
    pool = [c for c in claims if c.status != "superseded" and c.kind != "proposal" and (unit is None or c.unit == unit)
            and any(e.kind == "code" and e.line_start for e in c.evidence)]
    rnd = random.Random(seed)
    by_unit: dict[str, list[Claim]] = defaultdict(list)
    for c in pool:
        by_unit[c.unit].append(c)
    for lst in by_unit.values():
        lst.sort(key=lambda c: (0 if c.confidence == "confirmed" else 1, rnd.random()))
    chosen: list[Claim] = []
    units = sorted(by_unit)
    while len(chosen) < sample and any(by_unit.values()):
        for u in units:
            if by_unit[u] and len(chosen) < sample:
                chosen.append(by_unit[u].pop(0))
    items = []
    for c in chosen:
        evs = [{"ref": e.ref(), "excerpt": _excerpt(root, e.path, e.line_start, e.line_end)}
               for e in c.evidence if e.kind == "code"][:3]
        items.append({"claim_id": c.id, "unit": c.unit, "kind": c.kind, "statement": c.statement,
                      "confidence": c.confidence, "evidence": evs})
    return {"schema": "encorelab.review-packet/1", "created_at": now_iso(), "seed": seed, "sample": sample,
            "pool": len(pool), "items": items}


def render_items(packet: dict, with_excerpts: bool = True) -> str:
    out = []
    for it in packet["items"]:
        out.append(f"### {it['claim_id']} ({it['kind']}, unidad {it['unit']}, confianza declarada {it['confidence']})")
        out.append(f"AFIRMACIÓN: {it['statement']}")
        if with_excerpts:
            for ev in it["evidence"]:
                out.append(f"EVIDENCIA {ev['ref']}:\n```\n{ev['excerpt']}\n```")
        out.append("")
    return "\n".join(out)


def build_prompt(role: str, packet: dict, brief: dict | None = None, max_props: int = 7) -> str:
    if role == "optimizer":
        b = brief or {}
        return OPTIMIZER_PROMPT.format(max_props=max_props, objective=b.get("objective", "(sin brief)"),
                                       constraints="; ".join(b.get("constraints", [])) or "(ninguna declarada)",
                                       items=render_items(packet, with_excerpts=False))
    return CRITIC_PROMPT.format(items=render_items(packet))


# ------------------------------------------------------------------ engines
def extract_json_array(text: str) -> list:
    """Extrae el primer arreglo JSON válido de la salida de un LLM (tolera ```json y texto alrededor)."""
    text = re.sub(r"```(?:json)?", "", text)
    starts = [m.start() for m in re.finditer(r"\[", text)]
    for s in starts:
        depth = 0
        for i in range(s, len(text)):
            ch = text[i]
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[s:i + 1])
                        if isinstance(data, list) and (not data or isinstance(data[0], dict)):
                            return data
                    except json.JSONDecodeError:
                        break
                    break
    raise ValueError("la salida del fiscal no contiene un arreglo JSON reconocible")


def run_engine(engine: str, prompt: str, cwd: Path, engines: dict | None = None, timeout: int = 900) -> dict:
    cmd_t = (engines or {}).get(engine) or DEFAULT_ENGINES.get(engine)
    if not cmd_t:
        raise ValueError(f"engine desconocido '{engine}' (configure review_engines en .encorelab/config.json)")
    if not shutil.which(cmd_t[0]):
        raise FileNotFoundError(f"no se encontró el ejecutable '{cmd_t[0]}' para el fiscal {engine}")
    cmd = [prompt if part == "{prompt}" else part for part in cmd_t]
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    return {"engine": engine, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr[-4000:],
            "seconds": round(time.time() - t0, 1), "prompt_chars": len(prompt)}


# ------------------------------------------------------------------ entrega
DELIVERY_PROMPT = """Eres un FISCAL de entrega de EncoreLab. Revisas la NUEVA versión de un sistema contra las reglas
que el legado cumplía (claims verificadas). No reescribas el código ni propongas estilo: busca lo que puede estar MAL.

Objetivo del ciclo: {objective}

REGLAS QUE LA NUEVA VERSIÓN DEBE CUMPLIR (claims del legado):
{rules}

CÓDIGO NUEVO:
{code}

Responde SOLO con un arreglo JSON (vacío si no hay hallazgos), un objeto por hallazgo:
[{{"claim_id": "C-… o null", "severity": "alta|media|baja", "file": "ruta", "line": 0,
   "finding": "qué está mal o en riesgo, en una oración", "test": "entrada concreta que lo demostraría"}}]
"""


def build_delivery_prompt(root: Path, claims: list[Claim], code_dir: Path, brief: dict | None = None,
                          max_chars: int = 60000) -> str:
    kinds = ("business_rule", "requirement", "state_machine", "contract", "flow", "permission")
    rules = "\n".join(f"- {c.id} [{c.confidence}] {c.statement}" for c in claims
                      if c.kind in kinds and c.status != "superseded")
    parts, used = [], 0
    for f in sorted(code_dir.rglob("*")):
        if not f.is_file() or any(x in f.parts for x in ("__pycache__", ".git", "node_modules")):
            continue
        if f.suffix.lower() not in (".py", ".js", ".ts", ".java", ".cs", ".go", ".rb", ".php", ".kt", ".rs", ".tsx", ".jsx"):
            continue
        body = f.read_text(encoding="utf-8", errors="replace")
        numbered = "\n".join(f"{i:>4} | {ln}" for i, ln in enumerate(body.splitlines(), 1))
        block = f"### {f.relative_to(root).as_posix()}\n```\n{numbered}\n```"
        if used + len(block) > max_chars:
            parts.append(f"### (omitido por tamaño: {f.relative_to(root).as_posix()})")
            continue
        parts.append(block); used += len(block)
    return DELIVERY_PROMPT.format(objective=(brief or {}).get("objective", "(sin brief)"), rules=rules or "(sin claims)",
                                  code="\n\n".join(parts) or "(sin código)")


def normalize_findings(rows: list) -> list[dict]:
    out = []
    for r in rows:
        if isinstance(r, dict) and r.get("finding"):
            sev = str(r.get("severity", "media")).lower()
            out.append({"claim_id": r.get("claim_id"), "severity": sev if sev in ("alta", "media", "baja") else "media",
                        "file": r.get("file"), "line": r.get("line"), "finding": str(r["finding"])[:500],
                        "test": str(r.get("test", ""))[:300]})
    return out


# ------------------------------------------------------------------ records
def normalize_verdicts(rows: list, packet: dict) -> list[dict]:
    ids = {it["claim_id"] for it in packet["items"]}
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        cid, v = r.get("claim_id"), str(r.get("verdict", "")).lower()
        if cid in ids and v in VERDICTS:
            out.append({"claim_id": cid, "verdict": v, "reason": str(r.get("reason", ""))[:400],
                        "suggested_confidence": r.get("suggested_confidence")})
    return out


def save_records(review_dir: Path, reviewer: str, role: str, rows: list[dict], meta: dict | None = None) -> Path:
    review_dir.mkdir(parents=True, exist_ok=True)
    p = review_dir / f"{reviewer}-{role}.jsonl"
    with p.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"_meta": {"reviewer": reviewer, "role": role, "at": now_iso(), **(meta or {})}},
                            ensure_ascii=False) + "\n")
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


def load_records(review_dir: Path, role: str = "critic") -> dict[str, dict]:
    """reviewer → {"meta": {...}, "rows": [...]}"""
    out: dict[str, dict] = {}
    for p in sorted(review_dir.glob(f"*-{role}.jsonl")):
        reviewer = p.name[: -len(f"-{role}.jsonl")]
        meta, rows = {}, []
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            d = json.loads(line)
            if "_meta" in d:
                meta = d["_meta"]
            else:
                rows.append(d)
        out[reviewer] = {"meta": meta, "rows": rows}
    return out


# ------------------------------------------------------------------ reconcile
def reconcile(packet: dict, records: dict[str, dict]) -> dict:
    """Cruza los veredictos de los fiscales. Sin LLM."""
    reviewers = sorted(records)
    by_claim: dict[str, dict[str, dict]] = defaultdict(dict)
    for rv, rec in records.items():
        for r in rec["rows"]:
            by_claim[r["claim_id"]][rv] = r
    decisions = []
    counts = defaultdict(int)
    for it in packet["items"]:
        cid = it["claim_id"]
        vs = by_claim.get(cid, {})
        verdicts = {rv: vs[rv]["verdict"] for rv in vs}
        vals = set(verdicts.values())
        if len(verdicts) < len(reviewers) or not verdicts:
            outcome = "incomplete"
        elif vals == {"supported"}:
            outcome = "cross_checked"
        elif vals <= {"unsupported"}:
            outcome = "hallucination"
        elif vals <= {"supported", "partial"} and "partial" in vals and len(vals) == 1:
            outcome = "overstated"
        elif vals <= {"unverifiable"}:
            outcome = "unverifiable"
        else:
            outcome = "disputed"
        counts[outcome] += 1
        action = None
        if outcome in ("hallucination",) and it["confidence"] != "gap":
            action = {"to": "gap", "question": f"Los fiscales ({', '.join(reviewers)}) no encuentran sustento para: «{it['statement']}». ¿Es correcto?"}
        elif outcome in ("disputed", "overstated", "unverifiable") and it["confidence"] == "confirmed":
            reasons = " | ".join(f"{rv}: {vs[rv]['verdict']} — {vs[rv].get('reason', '')}" for rv in vs)
            action = {"to": "inferred", "question": f"Fiscales en desacuerdo o con reparos sobre {cid}: {reasons}"}
        decisions.append({"claim_id": cid, "declared": it["confidence"], "verdicts": verdicts, "outcome": outcome,
                          "reasons": {rv: vs[rv].get("reason", "") for rv in vs}, "action": action})
    judged = len([d for d in decisions if d["outcome"] != "incomplete"])
    pair_agree = sum(1 for d in decisions if d["outcome"] != "incomplete" and len(set(d["verdicts"].values())) == 1)
    usage = {rv: {k: rec["meta"].get(k) for k in ("engine", "seconds", "prompt_chars") if rec["meta"].get(k) is not None}
             for rv, rec in records.items()}
    return {
        "schema": "encorelab.review-reconcile/1", "at": now_iso(), "reviewers": len(reviewers), "names": reviewers,
        "sampled": len(packet["items"]), "judged": judged,
        "outcomes": dict(counts),
        "agreement_rate": round(pair_agree / judged, 3) if judged else None,
        "hallucination_rate": round(counts["hallucination"] / judged, 3) if judged else None,
        "flagged_rate": round((counts["hallucination"] + counts["disputed"] + counts["overstated"]) / judged, 3) if judged else None,
        "decisions": decisions, "usage": usage,
    }


def apply_reconcile(claims_by_agent: dict[str, list[Claim]], rec: dict) -> int:
    acts = {d["claim_id"]: d for d in rec["decisions"] if d.get("action")}
    tags = {d["claim_id"]: d["outcome"] for d in rec["decisions"]}
    n = 0
    for cs in claims_by_agent.values():
        for c in cs:
            if c.id in tags and f"fiscales:{tags[c.id]}" not in c.tags:
                c.tags.append(f"fiscales:{tags[c.id]}")
            d = acts.get(c.id)
            if d and c.confidence != d["action"]["to"]:
                c.reclassify(d["action"]["to"], f"Fiscales: {d['outcome']}", by="fiscales")
                if d["action"]["to"] == "gap" or not c.question:
                    c.question = c.question or d["action"]["question"]
                n += 1
    return n


def normalize_proposals(rows: list, reviewer: str, start: int = 1) -> list[dict]:
    out = []
    for i, r in enumerate([r for r in rows if isinstance(r, dict) and r.get("title")], start):
        out.append({"id": f"P-{i:03d}", "by": reviewer, "status": "proposed",
                    "title": str(r.get("title"))[:160], "problem": r.get("problem", ""), "proposal": r.get("proposal", ""),
                    "wave": r.get("wave") if r.get("wave") in (1, 2, 3) else None, "effort": r.get("effort"),
                    "benefit": r.get("benefit", ""), "risk": r.get("risk", ""), "claims": r.get("claims", []),
                    "ownership": r.get("ownership")})
    return out


def render_reconcile_md(rec: dict, proposals: list[dict] | None = None) -> str:
    o = rec.get("outcomes", {})
    pct = lambda x: "n/d" if x is None else f"{x * 100:.0f}%"
    lines = ["# Informe de los Fiscales", "",
             f"Fiscales: {', '.join(rec['names']) or '—'} · muestra {rec['sampled']} claims · juzgadas {rec['judged']}", "",
             "| Indicador | Valor |", "|---|---|",
             f"| Acuerdo entre fiscales | {pct(rec['agreement_rate'])} |",
             f"| Tasa de alucinación (ambos: sin sustento) | {pct(rec['hallucination_rate'])} |",
             f"| Claims con reparos (alucinación + disputa + exagerada) | {pct(rec['flagged_rate'])} |",
             f"| Verificadas por ambos | {o.get('cross_checked', 0)} |",
             f"| En disputa (decide el humano) | {o.get('disputed', 0)} |", "",
             "## Decisiones", "", "| Claim | Declarada | Veredictos | Resultado | Acción |", "|---|---|---|---|---|"]
    for d in rec["decisions"]:
        v = ", ".join(f"{k}: {x}" for k, x in d["verdicts"].items()) or "—"
        act = f"→ {d['action']['to']}" if d.get("action") else ""
        lines.append(f"| {d['claim_id']} | {d['declared']} | {v} | {d['outcome']} | {act} |")
    if proposals:
        lines += ["", "## Propuestas del Fiscal optimizador", "",
                  "Decida cada una con `encorelab review decide P-00N accept|reject`. El Arquitecto solo usa las aceptadas.", "",
                  "| ID | Ola | Esfuerzo | Propuesta | Estado |", "|---|---|---|---|---|"]
        for p in proposals:
            lines.append(f"| {p['id']} | {p.get('wave') or '—'} | {p.get('effort') or '—'} | **{p['title']}** — {p.get('proposal', '')} | {p['status']} |")
    return "\n".join(lines) + "\n"
