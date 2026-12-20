"""Ejecutor de escenarios de paridad (``encorelab.parity/1``).

Formato de ``<output>/migration/parity.json``::

    {
      "schema": "encorelab.parity/1",
      "sides": {
        "legacy": {"cmd": ["node", "cli.js"], "cwd": "."},
        "target": {"cmd": ["python3", "-m", "shop"], "cwd": "target"}
      },
      "scenarios": [
        {"id": "P-001", "title": "IVA 19 % sobre el neto",
         "claims": ["C-pricing-001"],
         "input": {"op": "quote", "order": {...}},
         "expect": {"iva": 19000, "total": 119000}}
      ]
    }

Protocolo de cada lado: un proceso por escenario, ``input`` serializado en stdin,
un objeto JSON en stdout. ``expect`` es un subconjunto: cada clave presente debe
coincidir (recursivo en objetos; listas completas). Números enteros y decimales se
comparan por valor; booleanos no se confunden con números.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from ..claims.model import now_iso

PARITY_FILE = "migration/parity.json"
TIMEOUT_S = 30


def load_parity(path: str | os.PathLike) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    errs = []
    if data.get("schema") not in (None, "encorelab.parity/1"):
        errs.append(f"schema no soportado: {data.get('schema')}")
    if not isinstance(data.get("sides"), dict) or not data["sides"]:
        errs.append("'sides' debe definir al menos un lado con 'cmd'")
    ids = set()
    for s in data.get("scenarios", []):
        if "id" not in s or "input" not in s or "expect" not in s:
            errs.append(f"escenario incompleto: {s.get('id', '?')} (requiere id, input, expect)")
        if s.get("id") in ids:
            errs.append(f"id de escenario duplicado: {s['id']}")
        ids.add(s.get("id"))
    if errs:
        raise ValueError("; ".join(errs))
    return data


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def subset_diff(expect, actual, path: str = "") -> list[str]:
    """Diferencias de ``expect`` contra ``actual`` (expect ⊆ actual)."""
    if isinstance(expect, dict):
        if not isinstance(actual, dict):
            return [f"{path or '.'}: se esperaba objeto, llegó {type(actual).__name__}"]
        out = []
        for k, v in expect.items():
            if k not in actual:
                out.append(f"{path}.{k}: ausente")
            else:
                out += subset_diff(v, actual[k], f"{path}.{k}")
        return out
    if not _same(expect, actual):
        return [f"{path or '.'}: esperado {json.dumps(expect, ensure_ascii=False)}, obtenido {json.dumps(actual, ensure_ascii=False)}"]
    return []


def _run_side(side: dict, base: Path, payload: dict) -> tuple[dict | None, str | None, float]:
    cmd = side["cmd"]
    cwd = base / side.get("cwd", ".")
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=cwd, input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                              text=True, timeout=side.get("timeout", TIMEOUT_S), env={**os.environ, **side.get("env", {})})
    except FileNotFoundError:
        return None, f"comando no encontrado: {cmd[0]}", 0.0
    except subprocess.TimeoutExpired:
        return None, f"timeout ({side.get('timeout', TIMEOUT_S)} s)", 0.0
    ms = (time.perf_counter() - t0) * 1000
    if proc.returncode != 0:
        return None, f"exit {proc.returncode}: {proc.stderr.strip()[:300]}", ms
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, f"salida no es JSON: {proc.stdout.strip()[:200]}", ms
    return out, None, ms


def run_parity(spec: dict, base: str | os.PathLike, sides: list[str] | None = None, claims: list | None = None) -> dict:
    base = Path(base)
    wanted = sides or list(spec["sides"])
    available, skipped = [], {}
    for name in wanted:
        side = spec["sides"].get(name)
        if side is None:
            skipped[name] = "lado no definido en parity.json"
        elif shutil.which(side["cmd"][0]) is None and not (base / side.get("cwd", ".") / side["cmd"][0]).exists():
            skipped[name] = f"ejecutable '{side['cmd'][0]}' no disponible"
        else:
            available.append(name)
    results = []
    for sc in spec.get("scenarios", []):
        row = {"id": sc["id"], "title": sc.get("title", ""), "claims": sc.get("claims", []), "sides": {}}
        outputs = {}
        only = sc.get("sides")  # cambio intencional (ruta rebuild): el escenario aplica solo a esos lados
        for name in available:
            if only and name not in only:
                continue
            out, err, ms = _run_side(spec["sides"][name], base, sc["input"])
            if err:
                row["sides"][name] = {"passed": False, "error": err, "ms": round(ms, 1)}
                continue
            diffs = subset_diff(sc["expect"], out)
            row["sides"][name] = {"passed": not diffs, "diffs": diffs, "ms": round(ms, 1)}
            outputs[name] = out
        # divergencia entre lados en las claves esperadas (aunque ambos fallen igual)
        if len(outputs) >= 2:
            names = list(outputs)
            ref = outputs[names[0]]
            row["divergent"] = [n for n in names[1:]
                                if subset_diff({k: ref.get(k) for k in sc["expect"] if k in ref}, outputs[n])]
        row["passed"] = bool(row["sides"]) and all(v["passed"] for v in row["sides"].values())
        results.append(row)

    covered = sorted({c for sc in spec.get("scenarios", []) for c in sc.get("claims", [])})
    coverage = None
    if claims is not None:
        behavioral = [c for c in claims if c.kind in ("business_rule", "requirement", "state_machine", "flow", "contract")
                      and c.confidence != "gap" and c.status != "superseded"]
        ids = {c.id for c in behavioral}
        known = {c.id for c in claims}
        coverage = {
            "behavioral_claims": len(ids),
            "covered": sorted(ids & set(covered)),
            "uncovered": sorted(ids - set(covered)),
            "unknown_refs": sorted(set(covered) - known),
            "ratio": round(len(ids & set(covered)) / len(ids), 3) if ids else None,
        }
    passed = sum(1 for r in results if r["passed"])
    return {
        "schema": "encorelab.parity-report/1",
        "ran_at": now_iso(),
        "sides_run": available,
        "sides_skipped": skipped,
        "scenarios": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "ok": bool(available) and passed == len(results),
        "coverage": coverage,
        "results": results,
    }


def render_parity_report(report: dict, path: str | os.PathLike) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    sides = report["sides_run"]
    lines = ["# Informe de paridad", "", f"> Generado por `encorelab parity` el {report['ran_at']}.", "",
             f"**Resultado:** {'✅' if report['ok'] else '❌'} {report['passed']}/{report['scenarios']} escenarios pasan "
             f"en {', '.join(sides) or 'ningún lado'}."]
    for n, why in report["sides_skipped"].items():
        lines.append(f"- Lado `{n}` omitido: {why}")
    cov = report.get("coverage")
    if cov:
        r = f"{cov['ratio'] * 100:.0f}%" if cov["ratio"] is not None else "n/d"
        lines += ["", "## Cobertura de claims de comportamiento", "",
                  f"- Cubiertas por algún escenario: {len(cov['covered'])}/{cov['behavioral_claims']} ({r})"]
        if cov["uncovered"]:
            lines.append("- Sin escenario: " + ", ".join(f"`{c}`" for c in cov["uncovered"]))
        if cov["unknown_refs"]:
            lines.append("- ⚠ Escenarios que citan claims inexistentes: " + ", ".join(f"`{c}`" for c in cov["unknown_refs"]))
    lines += ["", "## Escenarios", "", "| ID | Escenario | Claims | " + " | ".join(sides) + " |",
              "|---|---|---|" + "---|" * len(sides)]
    for r in report["results"]:
        cells = []
        for n in sides:
            s = r["sides"].get(n, {})
            cells.append("✅" if s.get("passed") else "❌")
        lines.append(f"| {r['id']} | {r['title']} | {', '.join(r['claims'])} | " + " | ".join(cells) + " |")
    fails = [r for r in report["results"] if not r["passed"]]
    if fails:
        lines += ["", "## Fallos", ""]
        for r in fails:
            lines.append(f"### {r['id']} — {r['title']}")
            for n, s in r["sides"].items():
                if not s.get("passed"):
                    lines.append(f"- **{n}**: {s.get('error') or '; '.join(s.get('diffs', []))}")
            if r.get("divergent"):
                lines.append(f"- Divergen del primer lado: {', '.join(r['divergent'])}")
            lines.append("")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
