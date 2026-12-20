"""ODD (Organic Driven Development) aplicado a EncoreBuild, con verificación del kernel.

Adaptado de gentle-shell (Gentleman Programming, docs/readme-reference.md#organic-driven-development):
explorar → implementar → comprobaciones proporcionadas. Trabajo pequeño y entendido no deja
artefacto; trabajo grande (no se podría retomar solo con el pedido + ``git diff``) se rastrea
en **un documento de feature** con tareas de ID estable y criterios de aceptación.

EncoreLab añade lo que ODD deja a la disciplina del agente y aquí verifica el kernel:

- cada tarea cita las claims (``C-…``) que implementa: trazabilidad spec → código;
- cada tarea marcada ``[x]`` trae ``evidencia:`` observada (comando y resultado, commit):
  "un checkbox no se marca sin prueba observada";
- los IDs citados existen en el almacén de claims;
- si la tarea pone a prueba una hipótesis del Método Encore (``· hipotesis: H-001``), esa hipótesis existe.

Formato de una tarea (una línea)::

    - [ ] T-003 Calcular total con IVA · claims: C-pricing-002, C-pricing-004 · acepta: 3 escenarios Gherkin en verde
    - [x] T-001 Validar RUT · claims: C-customers-001 · acepta: dígito verificador K · evidencia: `pytest -q tests/test_rut.py` → 6 passed · commit: 1a2b3c4
"""
from __future__ import annotations

import re
from pathlib import Path

TASK_RE = re.compile(r"^\s*[-*]\s+\[(?P<done>[ xX])\]\s+(?P<id>T-\d{3,})\s+(?P<rest>.+)$")
FIELD_RE = re.compile(r"·\s*(claims|acepta|evidencia|commit|riesgo|hipotesis|hipótesis)\s*:\s*([^·]+)", re.IGNORECASE)
HYP_ID_RE = re.compile(r"H-\d{3,}")
CLAIM_ID_RE = re.compile(r"C-[A-Za-z0-9_.\-]+-\d{3,}")

TEMPLATE = """# Feature: {name}

> Documento ODD de EncoreLab. Una sola fuente para objetivo, tareas, evidencia y siguiente paso.
> Regla: una tarea solo se marca `[x]` con `evidencia:` observada (comando → resultado, commit).

## Objetivo
{objective}

## Problema y por qué

## Alcance
- Incluye:
- No incluye:

## Restricciones
- Claims que gobiernan esta feature: (IDs del Forge)
- TDD: {tdd} · runner: `{runner}`
- Entrega: rebanadas de ~{slice} líneas de cambio por commit; una unidad de alto riesgo va sola.

## Tareas
- [ ] T-001 (describa la primera tarea) · claims: C-xxx-001 · acepta: (criterio observable) · hipotesis: H-001

## Verificación
(comandos ejecutados y su resultado; suite completa al cierre)

## Progreso
- Siguiente paso: T-001

## Log
"""


def new_feature(tasks_dir: Path, name: str, objective: str = "", tdd: bool = False,
                runner: str | None = None, slice_lines: int = 400) -> Path:
    tasks_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "feature"
    p = tasks_dir / f"{slug}.md"
    if p.exists():
        raise FileExistsError(f"ya existe {p.name}: retómelo en vez de crear otro (ODD: un documento por feature)")
    p.write_text(TEMPLATE.format(name=name, objective=objective or "(qué debe lograr y para quién)",
                                 tdd="on" if tdd else "off", runner=runner or "n/a", slice=slice_lines),
                 encoding="utf-8")
    return p


def parse_tasks(text: str) -> list[dict]:
    tasks = []
    for n, line in enumerate(text.splitlines(), 1):
        m = TASK_RE.match(line)
        if not m:
            continue
        fields = {k.lower(): v.strip() for k, v in FIELD_RE.findall(m.group("rest"))}
        title = m.group("rest").split("·", 1)[0].strip()
        tasks.append({"id": m.group("id"), "done": m.group("done").lower() == "x", "title": title, "line": n,
                      "claims": CLAIM_ID_RE.findall(fields.get("claims", "")),
                      "claims_raw": fields.get("claims"), "accept": fields.get("acepta"),
                      "evidence": fields.get("evidencia"), "commit": fields.get("commit"), "risk": fields.get("riesgo"),
                      "hypotheses": HYP_ID_RE.findall(fields.get("hipotesis", "") + " " + fields.get("hipótesis", ""))})
    return tasks


def check_features(tasks_dir: Path, known_claims: set[str] | None = None, known_hypotheses: set[str] | None = None) -> dict:
    """Valida todos los documentos de feature. Devuelve errores, conteos y detalle por feature."""
    rep = {"features": [], "errors": [], "tasks": 0, "done": 0, "open_tasks": 0}
    if not tasks_dir.exists():
        rep["errors"].append(f"no hay documentos de feature en {tasks_dir.name}/ (cree uno con `encorelab odd new`)")
        return rep
    docs = sorted(tasks_dir.glob("*.md"))
    if not docs:
        rep["errors"].append("carpeta de tareas vacía (cree un documento con `encorelab odd new`)")
    for doc in docs:
        text = doc.read_text(encoding="utf-8", errors="replace")
        tasks = parse_tasks(text)
        ferr: list[str] = []
        if not tasks:
            ferr.append("sin tareas con formato `- [ ] T-001 … · claims: … · acepta: …`")
        seen = set()
        for t in tasks:
            where = f"{doc.name}:{t['line']} {t['id']}"
            if t["id"] in seen:
                ferr.append(f"{where}: ID duplicado")
            seen.add(t["id"])
            if not t["claims_raw"]:
                ferr.append(f"{where}: falta `claims:` (IDs del Forge que implementa, o `nuevo: <motivo>`)")
            if not t["accept"]:
                ferr.append(f"{where}: falta `acepta:` (criterio de aceptación observable)")
            if t["done"] and not (t["evidence"] and len(t["evidence"]) >= 6):
                ferr.append(f"{where}: marcada [x] sin `evidencia:` observada")
            if known_claims is not None:
                for cid in t["claims"]:
                    if cid not in known_claims:
                        ferr.append(f"{where}: cita {cid}, que no existe en el almacén de claims")
            if known_hypotheses is not None:
                for hid in t["hypotheses"]:
                    if hid not in known_hypotheses:
                        ferr.append(f"{where}: cita {hid}, que no existe en `encorelab hypothesis list`")
        done = sum(1 for t in tasks if t["done"])
        rep["features"].append({"file": doc.name, "tasks": len(tasks), "done": done,
                                "claims_cited": sorted({c for t in tasks for c in t["claims"]}), "errors": ferr})
        rep["errors"] += ferr
        rep["tasks"] += len(tasks)
        rep["done"] += done
    rep["open_tasks"] = rep["tasks"] - rep["done"]
    rep["passed"] = not rep["errors"]
    return rep
