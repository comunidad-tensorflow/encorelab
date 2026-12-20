"""Máquina de estados del ciclo EncoreLab con compuertas (gates) verificables.

El ciclo tiene tres actos y un *encore*:

  Acto 0 · Preflight (/encorelab)      init → preflight
  Acto I · Forge     (/encoreforge)    reconocimiento → excavacion → interpretacion → generacion → revision
  Acto II· Shift/Craft/Build           arquitectura (/encoreshift) → diseno (/encorecraft) → construccion → entrega (/encorebuild)
  Encore · Loop      (/encoreloop)     concluido → nuevo ciclo (preflight) con lo aprendido

La ruta la decide el brief del preflight (``.encorelab/brief.json``):

- ``forge``   : solo entender y especificar (termina tras ``revision``).
- ``shift``   : migrar/modernizar conservando comportamiento (paridad obligatoria en ``entrega``).
- ``rebuild`` : re-desarrollar con mejoras (olas 2 y 3 de BOI); paridad recomendada.

``diseno`` se omite si el brief declara ``ui: false``.

``advance`` solo pasa si:
  1. el handoff del agente es válido (``handoff.validate_handoff``),
  2. los artefactos requeridos de la fase existen,
  3. ``encorelab verify`` no tiene violaciones (las claims 🟢 tienen evidencia real),
  4. las verificaciones propias de la fase (Fiscales, ODD, paridad) están en verde.

El estado vive en ``.encorelab/state.json`` con un registro de eventos append-only, de
modo que una sesión nueva (o un engine distinto) puede retomar sin narrativa.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .. import DEFAULT_FORWARD, DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR, __version__
from .handoff import validate_handoff

STATE_FILE = f"{ENCORE_DIR}/state.json"
ROUTES = ("forge", "shift", "rebuild")

# fase → agente principal, artefactos requeridos (relativos a output_folder), siguiente fase,
# comando que la conduce y alias criollo del agente para los logs.
PHASES: dict[str, dict] = {
    "init":           {"agent": "encorelab", "requires": [], "next": "preflight", "command": "/encorelab", "alias": "El Director"},
    "preflight":      {"agent": "encore-strategist", "requires": ["brief.md"], "requires_encore": ["brief.json"],
                       "next": "reconocimiento", "command": "/encorelab", "alias": "La Brújula", "verify": False},
    "reconocimiento": {"agent": "encore-scout", "requires": ["inventory.md"], "requires_encore": ["facts.json"],
                       "next": "excavacion", "command": "/encoreforge", "alias": "El Sapo", "verify": False},
    "excavacion":     {"agent": "encore-archaeologist", "requires": ["code-analysis.md", "claims/encore-archaeologist.jsonl"],
                       "next": "interpretacion", "command": "/encoreforge", "alias": "El Viejo"},
    "interpretacion": {"agent": "encore-detective", "also": ["encore-cartographer", "encore-ux-researcher"],
                       "requires": ["domain.md", "architecture.md", "claims/encore-detective.jsonl"],
                       "next": "generacion", "command": "/encoreforge", "alias": "El Sabueso"},
    "generacion":     {"agent": "encore-writer", "requires": ["units/"], "next": "revision",
                       "command": "/encoreforge", "alias": "El Escribano"},
    "revision":       {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["confidence-report.md"],
                       "next": "arquitectura", "command": "/encoreforge", "alias": "Los Fiscales", "fiscales": True},
    "arquitectura":   {"agent": "encore-architect", "requires": ["target/architecture.md", "target/plan.md"],
                       "next": "diseno", "command": "/encoreshift", "alias": "El Maestro"},
    "diseno":         {"agent": "encore-ui-designer", "also": ["encore-ux-researcher"],
                       "requires": ["target/design/design-plan.md", "target/design/tokens.json"],
                       "next": "construccion", "command": "/encorecraft", "alias": "El Vitrinero"},
    "construccion":   {"agent": "encore-developer", "requires": ["build/tasks/"], "next": "entrega",
                       "command": "/encorebuild", "alias": "El Maestro Técnico", "odd": True},
    "entrega":        {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["build/delivery-report.md"],
                       "next": "concluido", "command": "/encorebuild", "alias": "Los Fiscales", "odd": True, "parity": True},
    "concluido":      {"agent": None, "requires": [], "next": None, "command": "/encoreloop", "alias": "Encore"},
}

ORDER = list(PHASES)
FORGE_PHASES = ("reconocimiento", "excavacion", "interpretacion", "generacion", "revision")


class GateError(Exception):
    def __init__(self, reasons: list[str]):
        super().__init__("; ".join(reasons))
        self.reasons = reasons


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class StateMachine:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.path = self.root / STATE_FILE
        self.state = self._load()

    # ------------------------------------------------------------------ io
    def _load(self) -> dict:
        if self.path.exists():
            st = json.loads(self.path.read_text(encoding="utf-8"))
            st.setdefault("route", None)
            st.setdefault("ui", None)
            st.setdefault("cycle", 1)
            st.setdefault("next_folder", DEFAULT_NEXT)
            return st
        return self.fresh()

    @staticmethod
    def fresh(project: str = "", user: str = "", chat_language: str = "es", doc_language: str = "es",
              output_folder: str = DEFAULT_OUTPUT, forward_folder: str = DEFAULT_FORWARD,
              doc_level: str = "esencial", engines: list[str] | None = None, cycle: int = 1) -> dict:
        return {
            "schema": "encorelab.state/3",
            "version": __version__,
            "project": project,
            "user_name": user,
            "chat_language": chat_language,
            "doc_language": doc_language,
            "doc_level": doc_level,            # esencial | completo | detallado
            "answer_mode": "chat",
            "output_folder": output_folder,
            "forward_folder": forward_folder,
            "next_folder": DEFAULT_NEXT,
            "engines": engines or [],
            "route": None,                     # forge | shift | rebuild (lo fija el preflight)
            "ui": None,                        # el sistema tiene interfaz que rediseñar
            "cycle": cycle,                    # número de encore
            "phase": "init",
            "completed": [],
            "specs": {"granularity": None, "custom_folders": [], "decided_at": None},
            "checkpoints": {},
            "events": [{"at": _now(), "type": "created"}],
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for d in ("handoffs", "claims"):  # donde los agentes escriben desde la primera fase
            (self.output_dir / d).mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def event(self, type_: str, **data) -> None:
        self.state.setdefault("events", []).append({"at": _now(), "type": type_, **data})

    # ------------------------------------------------------------ helpers
    @property
    def phase(self) -> str:
        return self.state.get("phase", "init")

    @property
    def output_dir(self) -> Path:
        return self.root / self.state.get("output_folder", DEFAULT_OUTPUT)

    @property
    def encore_dir(self) -> Path:
        return self.root / ENCORE_DIR

    def next_phase(self, phase: str | None = None) -> str | None:
        """Siguiente fase según la ruta del brief (forge termina en revisión; sin UI se omite diseño)."""
        phase = phase or self.phase
        nxt = PHASES[phase]["next"]
        route = self.state.get("route")
        if phase == "revision" and route == "forge":
            return "concluido"
        if phase == "preflight" and self._reuse_forge():
            return "arquitectura"
        if nxt == "diseno" and self.state.get("ui") is False:
            return "construccion"
        return nxt

    def _reuse_forge(self) -> bool:
        """Encore (ciclo ≥ 2): si el brief lo pide y la ruta no es forge, se reutiliza el conocimiento del Forge
        anterior y se salta a arquitectura. La compuerta exige que las claims sigan verificadas (sin deriva)."""
        if int(self.state.get("cycle", 1)) < 2:
            return False
        brief = _read_json(self.encore_dir / "brief.json") or {}
        return bool(brief.get("reuse_forge")) and brief.get("route", self.state.get("route")) in ("shift", "rebuild")

    def checkpoint(self, agent: str, **data) -> None:
        cp = self.state.setdefault("checkpoints", {}).setdefault(agent, {})
        cp.update(data)
        cp["updated_at"] = _now()
        self.event("checkpoint", agent=agent)

    # --------------------------------------------------------------- gates
    def _phase_checks(self, spec: dict) -> list[str]:
        """Verificaciones específicas de la fase que el kernel puede comprobar en disco."""
        reasons: list[str] = []
        if self.phase == "preflight":
            from ..brief import validate_brief
            brief = _read_json(self.encore_dir / "brief.json")
            if brief is not None:
                reasons += [f"brief: {e}" for e in validate_brief(brief)]
        if spec.get("fiscales"):
            brief = _read_json(self.encore_dir / "brief.json") or {}
            mode = (brief.get("reviewers") or {}).get("mode", "single")
            if mode == "dual":
                rec = _read_json(self.encore_dir / "review" / "reconcile.json")
                if rec is None:
                    reasons.append("modo Fiscales dual: falta `encorelab review reconcile` (.encorelab/review/reconcile.json)")
                elif rec.get("reviewers", 0) < 2:
                    reasons.append(f"modo Fiscales dual: solo {rec.get('reviewers', 0)} fiscal(es) registraron veredictos (se requieren 2)")
        if spec.get("odd"):
            from ..odd import check_features
            rep = check_features(self.output_dir / "build" / "tasks")
            reasons += [f"ODD: {e}" for e in rep["errors"]]
            if self.phase == "entrega" and rep["open_tasks"]:
                reasons.append(f"ODD: {rep['open_tasks']} tarea(s) sin cerrar con evidencia")
        if spec.get("parity") and self.state.get("route") == "shift":
            rep = _read_json(self.encore_dir / "parity-report.json")
            if rep is None:
                reasons.append("ruta shift: falta `encorelab parity` (paridad legado ↔ nueva versión)")
            elif not rep.get("ok"):
                reasons.append(f"ruta shift: paridad en rojo ({rep.get('passed')}/{rep.get('scenarios')})")
        return reasons

    def gate_report(self, handoff: dict | None, verification: dict | None) -> list[str]:
        """Lista de razones por las que NO se puede cerrar la fase actual. Vacía = pasa."""
        reasons: list[str] = []
        spec = PHASES[self.phase]
        if spec["next"] is None:
            return ["el ciclo ya está concluido (use `encorelab loop` para un nuevo encore)"]
        if self.phase == "init":
            return reasons
        if handoff is None:
            reasons.append("falta handoff del agente de la fase")
        else:
            reasons += [f"handoff: {e}" for e in validate_handoff(self.root, handoff)]
            if handoff.get("status") != "completed":
                reasons.append(f"handoff con status '{handoff.get('status')}', se requiere completed")
            expected = {spec["agent"], *spec.get("also", [])}
            if handoff.get("agent") not in expected:
                reasons.append(f"handoff de '{handoff.get('agent')}' no corresponde a la fase ({', '.join(sorted(expected))})")
        for req in spec["requires"]:
            if not (self.output_dir / req).exists():
                reasons.append(f"artefacto requerido ausente: {self.state.get('output_folder')}/{req}")
        for req in spec.get("requires_encore", []):
            if not (self.encore_dir / req).exists():
                reasons.append(f"artefacto requerido ausente: {ENCORE_DIR}/{req}")
        if verification is not None and not verification.get("passed", False):
            reasons.append(f"verificación de claims con {len(verification.get('violations', []))} violación(es)")
        elif verification is None and (spec.get("verify", True) or (self.phase == "preflight" and self._reuse_forge())):
            reasons.append("falta informe de verificación de claims (ejecute `encorelab verify`)")
        reasons += self._phase_checks(spec)
        return reasons

    def advance(self, handoff: dict | None = None, verification: dict | None = None, force: bool = False) -> str:
        reasons = self.gate_report(handoff, verification)
        if reasons and not force:
            raise GateError(reasons)
        prev = self.phase
        if prev == "preflight":
            self._adopt_brief()
        nxt = self.next_phase(prev)
        if nxt is None:
            raise GateError(["no hay fase siguiente"])
        if prev != "init":
            self.state.setdefault("completed", []).append(prev)
        self.state["phase"] = nxt
        self.event("advance", **{"from": prev, "to": nxt, "forced": bool(reasons and force),
                                  "agent": (handoff or {}).get("agent")})
        if reasons and force:
            self.event("gate_overridden", reasons=reasons)
        return nxt

    def _adopt_brief(self) -> None:
        brief = _read_json(self.encore_dir / "brief.json") or {}
        if brief.get("route") in ROUTES:
            self.state["route"] = brief["route"]
        if isinstance(brief.get("ui"), bool):
            self.state["ui"] = brief["ui"]
        if brief.get("target_path"):
            self.state["next_folder"] = brief["target_path"]

    def new_cycle(self, reason: str = "") -> int:
        """Encore: archiva el ciclo concluido y reabre en preflight conservando claims y brief."""
        if self.phase != "concluido":
            raise GateError([f"el ciclo actual está en '{self.phase}'; un encore parte desde 'concluido'"])
        cyc = int(self.state.get("cycle", 1))
        arch = self.encore_dir / "cycles" / f"{cyc:02d}"
        arch.mkdir(parents=True, exist_ok=True)
        (arch / "state.json").write_text(json.dumps(self.state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for name in ("metrics.json", "verification.json", "brief.json"):
            src = self.encore_dir / name
            if src.exists():
                (arch / name).write_bytes(src.read_bytes())
        self.state["cycle"] = cyc + 1
        self.state["completed"] = []
        self.state["phase"] = "preflight"
        self.event("encore", cycle=cyc + 1, reason=reason, archived=str(arch.relative_to(self.root)))
        return cyc + 1

    def plan(self) -> list[str]:
        """Secuencia de fases que recorrerá este ciclo según la ruta actual."""
        seq, ph = [], "init"
        while ph is not None:
            seq.append(ph)
            ph = self.next_phase(ph)
        return seq

    def status(self) -> dict:
        spec = PHASES[self.phase]
        return {
            "phase": self.phase,
            "agent": spec["agent"],
            "alias": spec.get("alias"),
            "command": spec.get("command"),
            "route": self.state.get("route"),
            "ui": self.state.get("ui"),
            "cycle": self.state.get("cycle", 1),
            "completed": self.state.get("completed", []),
            "next_phase": self.next_phase(),
            "plan": self.plan(),
            "requires": [f"{self.state.get('output_folder')}/{r}" for r in spec["requires"]]
                        + [f"{ENCORE_DIR}/{r}" for r in spec.get("requires_encore", [])],
            "checkpoints": self.state.get("checkpoints", {}),
            "events": len(self.state.get("events", [])),
        }
