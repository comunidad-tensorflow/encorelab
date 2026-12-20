"""Métricas del protocolo de evaluación (Tabla 3 del paper), calculadas por el kernel.

- file coverage        : archivos de código referenciados por alguna evidencia / total.
- unit coverage        : unidades (módulos) con al menos una claim / total de módulos.
- traceability density : promedio de evidencias por claim.
- confidence distribution e índice interno (🟢=1.0, 🟡=0.5, 🔴=0).
- blocking gaps        : lagunas marcadas como bloqueantes.
- cost                 : tamaño de artefactos y conteo de preguntas abiertas.

El índice NO mide precisión factual (el paper lo advierte); mide la clasificación
interna. La precisión se mide aparte con ``validated``/``rejected`` del Reviewer o humano.
"""
from __future__ import annotations

from collections import Counter

from .model import Claim


def compute_metrics(claims: list[Claim], facts: dict | None, verification: dict | None = None) -> dict:
    total = len(claims)
    conf = Counter(c.confidence for c in claims)
    kinds = Counter(c.kind for c in claims)
    units = Counter(c.unit for c in claims)
    evid = sum(len(c.evidence) for c in claims)
    referenced = {e.path for c in claims for e in c.evidence if e.kind == "code"}

    langs = _code_langs()
    code_files = [f["path"] for f in (facts or {}).get("files", [])
                  if f.get("lang") in langs and not f.get("test") and f.get("loc") is not None]
    modules = [m["path"] for m in (facts or {}).get("modules", [])]
    covered_files = [p for p in code_files if p in referenced]
    files_of = {m["path"]: set(m.get("files", [])) for m in (facts or {}).get("modules", [])}
    covered_modules = [m for m in modules
                       if any(u == m or u == m.rsplit("/", 1)[-1] for u in units) or (files_of.get(m, set()) & referenced)]

    index = ((conf["confirmed"] + 0.5 * conf["inferred"]) / total * 100) if total else 0.0
    validated = sum(1 for c in claims if c.status == "validated")
    rejected = sum(1 for c in claims if c.status == "rejected")
    precision = (validated / (validated + rejected) * 100) if (validated + rejected) else None

    per_unit = {}
    for u in sorted(units):
        cs = [c for c in claims if c.unit == u]
        cc = Counter(c.confidence for c in cs)
        per_unit[u] = {
            "claims": len(cs), "confirmed": cc["confirmed"], "inferred": cc["inferred"], "gap": cc["gap"],
            "index": round((cc["confirmed"] + 0.5 * cc["inferred"]) / len(cs) * 100, 1) if cs else 0.0,
            "blocking_gaps": sum(1 for c in cs if c.confidence == "gap" and c.blocking),
        }

    return {
        "schema": "encorelab.metrics/1",
        "claims_total": total,
        "confidence_distribution": {k: conf.get(k, 0) for k in ("confirmed", "inferred", "gap")},
        "confidence_index": round(index, 1),
        "expert_precision": None if precision is None else round(precision, 1),
        "validated": validated, "rejected": rejected,
        "blocking_gaps": sum(1 for c in claims if c.confidence == "gap" and c.blocking),
        "open_questions": sum(1 for c in claims if c.confidence == "gap" and c.status == "open"),
        "traceability_density": round(evid / total, 2) if total else 0.0,
        "file_coverage": {"covered": len(covered_files), "total": len(code_files),
                          "ratio": round(len(covered_files) / len(code_files), 3) if code_files else None},
        "unit_coverage": {"covered": len(covered_modules), "total": len(modules),
                          "ratio": round(len(covered_modules) / len(modules), 3) if modules else None,
                          "uncovered": [m for m in modules if m not in covered_modules]},
        "by_kind": dict(kinds),
        "by_unit": per_unit,
        "verification": {k: verification.get(k) for k in ("passed", "evidence")} if verification else None,
    }


def _code_langs():
    from ..facts.languages import CODE_LANGS
    return CODE_LANGS
