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
import os
import random
import re
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

from .claims.model import Claim, now_iso
from .parity.runner import resolve_executable, run_captured
from .idioma import armado, constantes, count, en_todos, lectura_todos, plantilla, texto

_K = constantes(globals(), "review")

REVIEW_DIR = "review"
VERDICTS = ("supported", "partial", "unsupported", "unverifiable")

DEFAULT_ENGINES = {
    # El prompt viaja por la entrada estándar: mide decenas de miles de caracteres, con saltos de línea, comillas
    # y código ajeno, y eso no cabe ni sobrevive en una línea de comandos de Windows (8.191 caracteres para un
    # .cmd, 32.767 para un .exe). De dónde sale cada forma:
    #   claude -p …      sin texto, lee el prompt de la entrada estándar (su error con la entrada vacía lo dice:
    #                    "Input must be provided either through stdin or as a prompt argument when using --print")
    #   codex exec … -   "-" es «lee las instrucciones de la entrada estándar» (`codex exec --help`)
    #   gemini           sin terminal en la entrada corre en modo no interactivo y la usa como prompt (referencia
    #                    de su CLI: `cat logs.txt | gemini`, `Get-Content logs.txt | gemini`)
    # Ajustable en .encorelab/config.json → "review_engines". Una plantilla propia puede seguir usando {prompt}:
    # ahí el texto va como argumento, igual que en 1.4.
    "claude": ["claude", "-p", "--output-format", "text", "--max-turns", "1", "--permission-mode", "dontAsk"],
    "codex": ["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "-"],
    "gemini": ["gemini"],
}

CRITIC_PROMPT = _K("CRITIC_PROMPT", lambda: plantilla("fiscal.md"))

OPTIMIZER_PROMPT = _K("OPTIMIZER_PROMPT", lambda: plantilla("fiscal_optimizador.md"))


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


def source_lines(text: str) -> list[str]:
    """Líneas de un archivo de código, numeradas como las muestra un editor: solo cortan «\\n», «\\r\\n» y «\\r».

    ``str.splitlines()`` corta además en el salto de página (``\\f``), U+0085, U+2028 y U+2029, y a partir de ahí
    todos los números quedan corridos respecto de lo que el agente citó en la evidencia. Es la misma cuenta que
    hace ``claims.verify`` al sellar y verificar: el extracto que ve un fiscal es el que el kernel verificó.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _excerpt(root: Path, path: str, a: int | None, b: int | None, ctx: int = 2, cap: int = 40) -> str:
    p = root / path
    if not p.is_file() and "\\" in path:
        p = root / path.replace("\\", "/")     # evidencia anotada con ruta de Windows y revisada en otro sistema
    if not p.is_file() or a is None:
        return ""
    lines = source_lines(p.read_text(encoding="utf-8", errors="replace"))
    s, e = max(1, a - ctx), min(len(lines), (b or a) + ctx)
    if e - s + 1 > cap:
        e = s + cap - 1
    scope = [n for n in scope_chain(lines, a) if n < s]
    head = []
    if scope:
        head = [f"{n:>5} | {lines[n - 1]}" for n in scope] + [_SCOPE_LINE.format(texto("review.excerpt.contexto_que_encierra_el_extracto"))]
    return "\n".join(head + [f"{n:>5} | {lines[n - 1]}" for n in range(s, e + 1)])


# La línea que separa, dentro de un extracto, el contexto que lo encierra del extracto mismo. El encargo del fiscal
# cita ese mismo texto para explicarla, así que los dos salen de un solo mensaje y siempre calzan.
_SCOPE_LINE = "  ... | {}"


def _scope_mark_today(excerpt: str) -> str:
    """El extracto con la marca del contexto en el idioma activo. El paquete guarda el extracto como texto: si se armó
    en otro idioma, la marca que trae no es la que el encargo de hoy le explica al fiscal."""
    now = _SCOPE_LINE.format(texto("review.excerpt.contexto_que_encierra_el_extracto"))
    for before in en_todos("review.excerpt.contexto_que_encierra_el_extracto"):
        old = _SCOPE_LINE.format(before)
        if old != now and old in excerpt:
            excerpt = "\n".join(now if line == old else line for line in excerpt.split("\n"))
    return excerpt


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
        out.append(texto("review.render_items.unidad_confianza_declarada",
              claim_id=it['claim_id'], kind=it['kind'], unit=it['unit'], confidence=it['confidence']))
        out.append(texto("review.render_items.afirmacion", statement=it['statement']))
        if with_excerpts:
            for ev in it["evidence"]:
                out.append(texto("review.render_items.evidencia", ref=ev['ref'], excerpt=_scope_mark_today(ev['excerpt'])))
        out.append("")
    return "\n".join(out)


def build_prompt(role: str, packet: dict, brief: dict | None = None, max_props: int = 7) -> str:
    if role == "optimizer":
        b = brief or {}
        return OPTIMIZER_PROMPT.format(max_props=max_props, objective=b.get("objective",
            texto("review.build_prompt.sin_brief")),
                                       constraints="; ".join(b.get("constraints",
                                           [])) or texto("review.build_prompt.ninguna_declarada"),
                                       items=render_items(packet, with_excerpts=False))
    return CRITIC_PROMPT.format(items=render_items(packet), scope_mark=texto("review.excerpt.contexto_que_encierra_el_extracto"))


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
    raise ValueError(texto("review.extract_json_array.la_salida_del_fiscal_no"))


class EngineError(FileNotFoundError, ValueError):
    """El fiscal no se pudo usar. ``kind`` dice por qué: ``config`` (no está definido o la plantilla está mal),
    ``missing`` (no está instalado), ``launch`` (no arrancó) o ``timeout`` (no terminó a tiempo).

    Hereda de ``FileNotFoundError`` y de ``ValueError``, que son las dos excepciones que ``run_engine`` lanzaba en
    1.4: ``encorelab review run`` captura ambas y ``cli.main`` la primera, y las muestran como una línea
    ``✗ mensaje``. Así ningún caso termina en una traza, tampoco en ``review delivery``.
    """
    kind = "launch"


def _engine_error(kind: str, message: str) -> EngineError:
    err = EngineError(message)
    err.kind = kind
    return err


_USE_STDIN = _K("_USE_STDIN")


def _prompt_arg_problem(argv: list[str], windows: bool | None = None) -> str | None:
    """Por qué este comando no puede llevar el prompt como argumento en Windows; None si puede (o no es Windows).

    Un ``.cmd`` o ``.bat`` (todo lo que instala npm) lo ejecuta cmd.exe, que corta en 8.191 caracteres y trata
    ``& | < > ^ %`` y las comillas del texto como órdenes suyas: el extracto de código ajeno que va dentro del
    prompt acabaría ejecutándose. Un ``.exe`` admite hasta 32.767 caracteres.
    """
    if not (os.name == "nt" if windows is None else windows):
        return None
    if argv[0].lower().endswith((".cmd", ".bat")):
        return texto("review.prompt_arg_problem.en_windows_el_prompt_no",
              basename=os.path.basename(argv[0]), use_stdin=_USE_STDIN)
    size = len(subprocess.list2cmdline(argv))
    if size > 32000:
        return texto("review.prompt_arg_problem.el_comando_mide_caracteres_y", size=size, use_stdin=_USE_STDIN)
    return None


def run_engine(engine: str, prompt: str, cwd: Path, engines: dict | None = None, timeout: int = 900) -> dict:
    """Lanza el CLI de un fiscal con ``prompt`` y devuelve su salida.

    El prompt va por la entrada estándar salvo que la plantilla tenga ``{prompt}``; en ese caso va como argumento
    (plantillas de 1.4). Si el fiscal no se puede usar lanza ``EngineError``, con un mensaje para la persona.
    """
    cmd_t = (engines or {}).get(engine) or DEFAULT_ENGINES.get(engine)
    if not cmd_t:
        raise _engine_error("config", texto("review.run_engine.engine_desconocido_definelo_en_review", engine=engine))
    if not isinstance(cmd_t, (list, tuple)):
        raise _engine_error("config", texto("review.run_engine.review_engines_debe_ser_una", engine=engine))
    cmd_t = [str(part) for part in cmd_t]
    exe = resolve_executable(cmd_t[0])
    if not exe:
        raise _engine_error("missing", texto("review.run_engine.no_se_encontro_el_ejecutable", cmd_t=cmd_t[0],
            engine=engine))
    # Solo se reemplaza un elemento que sea exactamente "{prompt}" (como en 1.4): el texto nunca se mezcla dentro
    # de otro argumento, así que no puede acabar interpretado por un `sh -c "…"` de la plantilla.
    as_argument = "{prompt}" in cmd_t[1:]
    argv = [exe] + [prompt if part == "{prompt}" else part for part in cmd_t[1:]]
    if as_argument:
        problem = _prompt_arg_problem(argv)
        if problem:
            raise _engine_error("launch", texto("review.run_engine.fiscal", engine=engine, problem=problem))
    t0 = time.time()
    try:
        code, stdout, stderr = run_captured(argv, cwd=cwd, stdin_text=None if as_argument else prompt, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        last = (e.stderr or "").strip().rsplit("\n", 1)[-1][:200]
        raise _engine_error("timeout", texto("review.run_engine.el_fiscal_no_termino_en", engine=engine,
            timeout=timeout) + (texto("review.run_engine.lo_ultimo_que_dijo", last=last) if last else "")) from e
    except (OSError, ValueError) as e:                    # existe pero no arranca: sin permiso, formato inválido, línea demasiado larga…
        hint = f" {_USE_STDIN}" if as_argument else ""
        raise _engine_error("launch", texto("review.run_engine.no_se_pudo_iniciar_el",
              engine=engine, cmd_t=cmd_t[0], e=e, hint=hint)) from e
    return {"engine": engine, "returncode": code, "stdout": stdout, "stderr": stderr[-4000:],
            "seconds": round(time.time() - t0, 1), "prompt_chars": len(prompt)}


# ------------------------------------------------------------------ entrega
DELIVERY_PROMPT = _K("DELIVERY_PROMPT", lambda: plantilla("fiscal_entrega.md"))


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
        numbered = "\n".join(f"{i:>4} | {ln}" for i, ln in enumerate(source_lines(body), 1))
        block = f"### {f.relative_to(root).as_posix()}\n```\n{numbered}\n```"
        if used + len(block) > max_chars:
            parts.append(texto("review.build_delivery_prompt.omitido_por_tamano",
                relative_to=f.relative_to(root).as_posix()))
            continue
        parts.append(block); used += len(block)
    return DELIVERY_PROMPT.format(objective=(brief or {}).get("objective", texto("review.build_delivery_prompt.sin_brief")),
        rules=rules or texto("review.build_delivery_prompt.sin_claims"),
                                  code="\n\n".join(parts) or texto("review.build_delivery_prompt.sin_codigo"))


# Lo que el fiscal puede escribir en ``severity`` y cuánto pesa. Las tres claves valen siempre y no se traducen; las
# otras formas de decirlo en cada idioma («crítica», «high») están en ``locales/<idioma>/lectura/review.json`` y
# valen todas a la vez. Otra palabra queda en media y se avisa
SEVERITIES = ("alta", "media", "baja")


def _severity_word(raw) -> str:
    return " ".join(unicodedata.normalize("NFC", str(raw)).lower().split())


@armado
def severity_words() -> dict:
    out = {s: s for s in SEVERITIES}
    for severity, words in (("alta", lectura_todos("review.severidad.alta")), ("media", lectura_todos("review.severidad.media")),
                            ("baja", lectura_todos("review.severidad.baja"))):
        for word in words:
            if _severity_word(word):
                out.setdefault(_severity_word(word), severity)       # una clave nunca cambia de peso
    return out


def normalize_findings(rows: list) -> list[dict]:
    """Los hallazgos del fiscal con los campos del kernel y la severidad en ``alta``, ``media`` o ``baja``.

    Sin severidad, un hallazgo queda en media. Con una palabra que el kernel no conoce también, pero lleva
    ``severity_unknown`` con esa palabra y se avisa en una línea (``unknown_severity_note``): bajar un hallazgo
    grave sin decirlo sería peor que el aviso.
    """
    out = []
    known = severity_words()
    for r in rows:
        if isinstance(r, dict) and r.get("finding"):
            raw = r.get("severity")
            word = _severity_word("media" if raw is None else raw)
            row = {"claim_id": r.get("claim_id"), "severity": known.get(word or "media", "media"),
                   "file": r.get("file"), "line": r.get("line"), "finding": str(r["finding"])[:500],
                   "test": str(r.get("test", ""))[:300]}
            if word and word not in known:
                row["severity_unknown"] = " ".join(str(raw).split())[:40]
            out.append(row)
    note = unknown_severity_note(out)
    if note:
        print(f"! {note}", file=sys.stderr)
    return out


def unknown_severity_note(findings: list[dict]) -> str:
    """La línea que avisa de los hallazgos con una severidad que el kernel no conoce; vacía si no hay ninguno."""
    words = [str(f["severity_unknown"]) for f in findings if isinstance(f, dict) and f.get("severity_unknown")]
    if not words:
        return ""
    seen = ", ".join(texto("review.unknown_severity_note.palabra", word=w) for w in dict.fromkeys(words))
    if len(words) == 1:
        return (texto("review.unknown_severity_note.1_hallazgo_traia_una_severidad", seen=seen))
    return (texto("review.unknown_severity_note.hallazgos_traian_una_severidad_que", n_words=len(words), seen=seen))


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


def _jsonl(record: dict) -> str:
    """Un registro en una sola línea física.

    ``json.dumps(ensure_ascii=False)`` deja sin escapar U+0085, U+2028 y U+2029, que muchos lectores de JSONL (y
    EncoreLab 1.4) toman por saltos de línea. Se escriben como ``\\uXXXX``: es el mismo JSON.
    """
    line = json.dumps(record, ensure_ascii=False)
    return line.replace("\x85", "\\u0085").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + "\n"


def save_records(review_dir: Path, reviewer: str, role: str, rows: list[dict], meta: dict | None = None) -> Path:
    review_dir.mkdir(parents=True, exist_ok=True)
    p = review_dir / f"{reviewer}-{role}.jsonl"
    with p.open("w", encoding="utf-8") as fh:
        fh.write(_jsonl({"_meta": {"reviewer": reviewer, "role": role, "at": now_iso(), **(meta or {})}}))
        for r in rows:
            fh.write(_jsonl(r))
    return p


def load_records(review_dir: Path, role: str = "critic") -> dict[str, dict]:
    """reviewer → {"meta": {...}, "rows": [...]}"""
    out: dict[str, dict] = {}
    for p in sorted(review_dir.glob(f"*-{role}.jsonl")):
        reviewer = p.name[: -len(f"-{role}.jsonl")]
        meta, rows = {}, []
        # Un registro por línea física y solo «\n» separa: splitlines() también corta en U+0085, U+2028 y U+2029,
        # que los archivos de 1.4 traen sin escapar dentro de un «reason» pegado desde un documento.
        for line in p.read_text(encoding="utf-8-sig").split("\n"):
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
            action = {"to": "gap", "question": texto("review.reconcile.los_fiscales_no_encuentran_sustento",
                  reviewers=', '.join(reviewers), statement=it['statement'])}
        elif outcome in ("disputed", "overstated", "unverifiable") and it["confidence"] == "confirmed":
            reasons = " | ".join(f"{rv}: {vs[rv]['verdict']} — {vs[rv].get('reason', '')}" for rv in vs)
            action = {"to": "inferred", "question": texto("review.reconcile.fiscales_en_desacuerdo_o_con",
                  cid=cid, reasons=reasons)}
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
                c.reclassify(d["action"]["to"], texto("review.apply_reconcile.fiscales", outcome=d['outcome']),
                    by="fiscales")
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
    pct = lambda x: texto("review.render_reconcile_md.n_d") if x is None else f"{x * 100:.0f}%"
    lines = [texto("review.render_reconcile_md.informe_de_los_fiscales"), "",
             count(rec["sampled"], texto("review.render_reconcile_md.fiscales_muestra_de_una",
                                         dato=", ".join(rec["names"]) or "—", judged=rec["judged"]),
                   texto("review.render_reconcile_md.fiscales_muestra_claims_juzgadas",
                         dato=", ".join(rec["names"]) or "—", sampled=rec["sampled"], judged=rec["judged"])), "",
             texto("review.render_reconcile_md.indicador_valor"), "|---|---|",
             texto("review.render_reconcile_md.acuerdo_entre_fiscales", pct=pct(rec['agreement_rate'])),
             texto("review.render_reconcile_md.tasa_de_alucinacion_ambos_sin", pct=pct(rec['hallucination_rate'])),
             texto("review.render_reconcile_md.claims_con_reparos_alucinacion_disputa", pct=pct(rec['flagged_rate'])),
             texto("review.render_reconcile_md.verificadas_por_ambos", cross_checked=o.get('cross_checked', 0)),
             texto("review.render_reconcile_md.en_disputa_decide_el_humano", disputed=o.get('disputed', 0)), "",
             texto("review.render_reconcile_md.decisiones"), "",
                 texto("review.render_reconcile_md.claim_declarada_veredictos_resultado"), "|---|---|---|---|---|"]
    for d in rec["decisions"]:
        v = ", ".join(f"{k}: {x}" for k, x in d["verdicts"].items()) or "—"
        act = f"→ {d['action']['to']}" if d.get("action") else ""
        lines.append(f"| {d['claim_id']} | {d['declared']} | {v} | {d['outcome']} | {act} |")
    if proposals:
        lines += ["", texto("review.render_reconcile_md.propuestas_del_fiscal_optimizador"), "",
                  texto("review.render_reconcile_md.decida_cada_una_con_encorelab"), "",
                  texto("review.render_reconcile_md.id_ola_esfuerzo_propuesta_estado"), "|---|---|---|---|---|"]
        for p in proposals:
            lines.append(f"| {p['id']} | {p.get('wave') or '—'} | {p.get('effort') or '—'} | **{p['title']}** — {p.get('proposal', '')} | {p['status']} |")
    return "\n".join(lines) + "\n"
