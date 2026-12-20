"""Brief del preflight (Acto 0): la decisión de qué construir, antes de construir.

"Hoy el desafío no es escribir código sino decidir qué escribir." El brief fija la ambición
y las reglas del ciclo. Lo produce el agente ``encore-strategist`` (La Brújula) y lo valida
el kernel. Vive en ``.encorelab/brief.json`` (datos) + ``<output>/brief.md`` (prosa).

Inspirado en BOI (*Three Waves*, *AI Strategy Framework*, *Playbook AI-first*):

- ``wave``   1 = eficiencia (mismo sistema, más barato de mantener) ·
             2 = mejor calidad (no más rápido: mejor) ·
             3 = sistema nuevo (rediseño desde cero con IA en el núcleo).
- ``route``  forge | shift | rebuild (ver ``state.machine``).
- ``decision`` re-ingeniería vs crear desde cero, con los cuatro criterios de la tabla
  de la idea original (lógica de negocio, documentación, riesgo operativo, presupuesto).
- ``ownership`` mapa IA / humano / híbrido de las tareas del nuevo sistema (Zero-Based
  Workflow Redesign de BOI), opcional.
"""
from __future__ import annotations

ENGINES_REVIEW = ("claude", "codex", "gemini", "human")
BRANDING = ("keep", "evolve", "new")

TEMPLATE: dict = {
    "schema": "encorelab.brief/1",
    "project": "",
    "objective": "",
    "wave": 1,
    "route": "forge",
    "decision": {"choice": "reengineer", "why": "",
                 "criteria": {"business_logic": "", "documentation": "", "operational_risk": "", "budget_time": ""}},
    "goals": [],
    "success_metrics": [],
    "constraints": [],
    "non_goals": [],
    "ui": False,
    "branding": "keep",
    "target_stack": None,
    "target_path": "_encore_next",
    "reviewers": {"mode": "single", "critic": "claude", "cross": "codex", "optimizer": "codex",
                  "sample": 20, "max_rounds": 1},
    "odd": {"tdd": False, "runner": None, "slice_lines": 400},
    "pre_mortem": [],
    "ownership": [],
    "stakeholders": [],
    "reuse_forge": False,   # encore (ciclo ≥ 2): reutilizar claims y specs verificadas y saltar a arquitectura
}


def validate_brief(b: dict) -> list[str]:
    errs: list[str] = []
    if not isinstance(b, dict):
        return ["el brief debe ser un objeto JSON"]
    if b.get("schema") not in (None, "encorelab.brief/1"):
        errs.append(f"schema no soportado: {b.get('schema')}")
    if len(str(b.get("objective", "")).strip()) < 15:
        errs.append("objective vacío o demasiado corto: ¿qué debe lograr este ciclo y para quién?")
    if b.get("wave") not in (1, 2, 3):
        errs.append("wave debe ser 1 (eficiencia), 2 (calidad) o 3 (sistema nuevo)")
    if b.get("route") not in ("forge", "shift", "rebuild"):
        errs.append("route debe ser forge, shift o rebuild")
    if not b.get("success_metrics"):
        errs.append("success_metrics vacío: defina cómo se sabrá que el ciclo funcionó")
    if not isinstance(b.get("ui"), bool):
        errs.append("ui debe ser true o false")
    if b.get("ui") and b.get("branding") not in BRANDING:
        errs.append(f"con ui=true, branding debe ser {' | '.join(BRANDING)} (mantener, evolucionar o crear marca)")
    d = b.get("decision") or {}
    if d.get("choice") not in ("reengineer", "rebuild", "retire", "keep"):
        errs.append("decision.choice debe ser reengineer, rebuild, retire o keep")
    if len(str(d.get("why", "")).strip()) < 10:
        errs.append("decision.why vacío: justifique la decisión con los criterios")
    r = b.get("reviewers") or {}
    if r.get("mode") not in ("single", "dual"):
        errs.append("reviewers.mode debe ser single o dual")
    if r.get("mode") == "dual":
        a, c = r.get("critic"), r.get("cross")
        if a not in ENGINES_REVIEW or c not in ENGINES_REVIEW:
            errs.append(f"reviewers.critic/cross deben estar en {ENGINES_REVIEW}")
        elif a == c:
            errs.append("modo dual exige dos fiscales distintos (critic ≠ cross)")
    if b.get("route") in ("shift", "rebuild") and not b.get("target_path"):
        errs.append("route shift/rebuild exige target_path (dónde se escribe la nueva versión)")
    return errs
