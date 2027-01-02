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
import unicodedata
from pathlib import Path
from .idioma import armado, constantes, lectura_todos, plantilla, texto

_K = constantes(globals(), "odd")

TASK_RE = re.compile(r"^\s*[-*]\s+\[(?P<done>[ xX])\]\s+(?P<id>T-\d{3,})\s+(?P<rest>.+)$")
# Los campos de una tarea son claves: se escriben igual en todos los idiomas. Donde un agente pondría la palabra en su
# idioma («hipótesis», «accepts»), se acepta como otra forma de escribir el mismo campo: la lista de cada idioma está
# en ``locales/<idioma>/lectura/odd.json`` y valen todas a la vez.
FIELDS = ("claims", "acepta", "evidencia", "commit", "riesgo", "hipotesis")
HYP_ID_RE = re.compile(r"H-\d{3,}")
CLAIM_ID_RE = re.compile(r"C-[A-Za-z0-9_.\-]+-\d{3,}")

TEMPLATE = _K("TEMPLATE", lambda: plantilla("odd.md"))


def new_feature(tasks_dir: Path, name: str, objective: str = "", tdd: bool = False,
                runner: str | None = None, slice_lines: int = 400) -> Path:
    tasks_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "feature"
    p = tasks_dir / f"{slug}.md"
    if p.exists():
        raise FileExistsError(texto("odd.new_feature.ya_existe_retomelo_en_vez", name=p.name))
    p.write_text(TEMPLATE.format(name=name, objective=objective or texto("odd.new_feature.que_debe_lograr_y_para"),
                                 tdd="on" if tdd else "off", runner=runner or "n/a", slice=slice_lines),
                 encoding="utf-8")
    return p


def _written(name: str) -> str:
    return unicodedata.normalize("NFC", str(name)).strip().lower()


@armado
def _fields() -> tuple[dict, re.Pattern]:
    """({como se escribe: campo}, la expresión que parte una tarea en sus campos), con las formas de todos los idiomas."""
    names = {k: k for k in FIELDS}
    for field, others in (("claims", lectura_todos("odd.campos.claims")), ("acepta", lectura_todos("odd.campos.acepta")),
                          ("evidencia", lectura_todos("odd.campos.evidencia")), ("commit", lectura_todos("odd.campos.commit")),
                          ("riesgo", lectura_todos("odd.campos.riesgo")), ("hipotesis", lectura_todos("odd.campos.hipotesis"))):
        for other in others:
            if _written(other):
                names.setdefault(_written(other), field)         # una clave nunca pasa a ser otra forma de otro campo
    alt = "|".join(re.escape(w) for w in sorted(names, key=lambda w: (-len(w), w)))
    return names, re.compile(r"·\s*(" + alt + r")\s*:\s*([^·]+)", re.IGNORECASE)


def parse_tasks(text: str) -> list[dict]:
    tasks = []
    names, field_re = _fields()
    for n, line in enumerate(text.splitlines(), 1):
        m = TASK_RE.match(line)
        if not m:
            continue
        said = {_written(k): v.strip() for k, v in field_re.findall(m.group("rest"))}     # como se escribió → valor
        fields = {}
        for how in sorted(said, key=lambda w: w not in FIELDS):         # si el campo viene dos veces, manda la clave
            # sin distinguir mayúsculas la expresión acepta letras que al pasar a minúscula son otras («CLAİMS»,
            # «rıesgo»): esa forma no es de ningún campo y se deja pasar, como texto de la tarea
            if how in names:
                fields.setdefault(names[how], []).append(said[how])
        one = lambda field: fields[field][0] if field in fields else None
        title = m.group("rest").split("·", 1)[0].strip()
        tasks.append({"id": m.group("id"), "done": m.group("done").lower() == "x", "title": title, "line": n,
                      "claims": CLAIM_ID_RE.findall(one("claims") or ""),
                      "claims_raw": one("claims"), "accept": one("acepta"),
                      "evidence": one("evidencia"), "commit": one("commit"), "risk": one("riesgo"),
                      "hypotheses": HYP_ID_RE.findall(" ".join(fields.get("hipotesis", [])))})
    return tasks


def check_features(tasks_dir: Path, known_claims: set[str] | None = None, known_hypotheses: set[str] | None = None) -> dict:
    """Valida todos los documentos de feature. Devuelve errores, conteos y detalle por feature."""
    rep = {"features": [], "errors": [], "tasks": 0, "done": 0, "open_tasks": 0}
    if not tasks_dir.exists():
        rep["errors"].append(texto("odd.check_features.no_hay_documentos_de_feature", name=tasks_dir.name))
        return rep
    docs = sorted(tasks_dir.glob("*.md"))
    if not docs:
        rep["errors"].append(texto("odd.check_features.carpeta_de_tareas_vacia_cree"))
    for doc in docs:
        text = doc.read_text(encoding="utf-8", errors="replace")
        tasks = parse_tasks(text)
        ferr: list[str] = []
        if not tasks:
            ferr.append(texto("odd.check_features.sin_tareas_con_formato_t"))
        seen = set()
        for t in tasks:
            where = f"{doc.name}:{t['line']} {t['id']}"
            if t["id"] in seen:
                ferr.append(texto("odd.check_features.id_duplicado", where=where))
            seen.add(t["id"])
            if not t["claims_raw"]:
                ferr.append(texto("odd.check_features.falta_claims_ids_del_forge", where=where))
            if not t["accept"]:
                ferr.append(texto("odd.check_features.falta_acepta_criterio_de_aceptacion", where=where))
            if t["done"] and not (t["evidence"] and len(t["evidence"]) >= 6):
                ferr.append(texto("odd.check_features.marcada_x_sin_evidencia_observada", where=where))
            if known_claims is not None:
                for cid in t["claims"]:
                    if cid not in known_claims:
                        ferr.append(texto("odd.check_features.cita_que_no_existe_en", where=where, cid=cid))
            if known_hypotheses is not None:
                for hid in t["hypotheses"]:
                    if hid not in known_hypotheses:
                        ferr.append(texto("odd.check_features.cita_que_no_existe_en_2", where=where, hid=hid))
        done = sum(1 for t in tasks if t["done"])
        rep["features"].append({"file": doc.name, "tasks": len(tasks), "done": done,
                                "claims_cited": sorted({c for t in tasks for c in t["claims"]}), "errors": ferr})
        rep["errors"] += ferr
        rep["tasks"] += len(tasks)
        rep["done"] += done
    rep["open_tasks"] = rep["tasks"] - rep["done"]
    rep["passed"] = not rep["errors"]
    return rep
