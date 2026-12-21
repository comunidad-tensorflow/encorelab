"""Máquina de estados del ciclo EncoreLab con compuertas (gates) verificables.

El ciclo tiene tres actos y un *encore*:

  Acto 0 · Preflight (/encorelab)      init → preflight
  Acto I · Forge     (/encoreforge)    reconocimiento → excavacion → interpretacion → generacion → revision
  Acto II· Shift/Craft/Build           arquitectura (/encoreshift) → diseno (/encorecraft) → construccion → entrega (/encorebuild)
  Encore · Loop      (/encoreloop)     concluido → nuevo ciclo (preflight) con lo aprendido

La ruta la decide el brief del preflight (``.encorelab/brief.json``). Cinco caminos de entrada:

- ``nuevo``      : de una idea a algo nuevo (ideación → esencia y specs → arquitectura → … sin Forja).
- ``mejora``     : de una idea a mejorar un sistema existente (Forja solo del área afectada; siempre en copia aparte).
- ``forge``      : entender y documentar un sistema (termina tras la ronda de seguridad del legado).
- ``evoluciona`` : evolucionar el sistema en su misma tecnología, por partes y con paridad obligatoria.
- ``rebuild``    : reconstruir con mejor tecnología (paridad recomendada). ``shift`` es la variante
                   "mismo comportamiento" (paridad obligatoria).

El Sereno (seguridad) hace dos rondas: ``ronda`` revisa el legado al cerrar la Forja (solo alerta) y ``control``
revisa el código nuevo antes de la entrega (no deja pasar hallazgos críticos o altos sin aceptar).

El Bodeguero (DBA) también trabaja dos veces: ``datos`` documenta y diagnostica la base actual dentro de la Forja, y
``datos-objetivo`` diseña la base nueva, su migración y la vuelta atrás después de la arquitectura. Ambas se omiten si
el sistema no tiene base de datos (brief ``database: false``, o ningún indicio en ``facts.json``).

``diseno`` se omite si el brief declara ``ui: false``.

``advance`` solo pasa si:
  1. el handoff del agente es válido (``handoff.validate_handoff``),
  2. los artefactos requeridos de la fase existen,
  3. ``encorelab verify`` no tiene violaciones (las claims 🟢 tienen evidencia real),
  4. las verificaciones propias de la fase (Fiscales, ODD, paridad, seguridad, datos) están en verde,
  5. hay hipótesis con métrica al cerrar la arquitectura y ninguna sin resolver en la entrega (Método Encore).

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
ROUTES = ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift")
SYSTEM_ROUTES = ("mejora", "forge", "evoluciona", "rebuild", "shift")      # parten de un sistema existente
PARITY_ROUTES = ("shift", "evoluciona")                                    # paridad obligatoria en la entrega

# fase → agente principal, artefactos requeridos (relativos a output_folder), siguiente fase,
# comando que la conduce y alias criollo del agente para los logs.
PHASES: dict[str, dict] = {
    "init":           {"agent": "encorelab", "requires": [], "next": "preflight", "command": "/encorelab", "alias": "El Director"},
    "preflight":      {"agent": "encore-strategist", "requires": ["brief.md"], "requires_encore": ["brief.json"],
                       "next": "reconocimiento", "command": "/encorelab", "alias": "La Brújula", "verify": False},
    "ideacion":       {"agent": "encore-inventor", "requires": ["esencia.md", "units/"],
                       "next": "arquitectura", "command": "/encorenew", "alias": "El Inventor"},
    "reconocimiento": {"agent": "encore-scout", "requires": ["inventory.md"], "requires_encore": ["facts.json"],
                       "next": "excavacion", "command": "/encoreforge", "alias": "El Sapo", "verify": False},
    "excavacion":     {"agent": "encore-archaeologist", "requires": ["code-analysis.md", "claims/encore-archaeologist.jsonl"],
                       "next": "interpretacion", "command": "/encoreforge", "alias": "El Viejo"},
    "interpretacion": {"agent": "encore-detective", "also": ["encore-cartographer", "encore-ux-researcher"],
                       "requires": ["domain.md", "architecture.md", "claims/encore-detective.jsonl"],
                       "next": "datos", "command": "/encoreforge", "alias": "El Sabueso"},
    "datos":          {"agent": "encore-dba", "requires": ["datos/esquema.md", "datos/diagnostico.md"], "requires_encore": ["db-legacy.json"],
                       "next": "generacion", "command": "/encoredatos", "alias": "El Bodeguero", "db": "legacy"},
    "generacion":     {"agent": "encore-writer", "requires": ["units/", "esencia.md"], "next": "revision",
                       "command": "/encoreforge", "alias": "El Escribano"},
    "revision":       {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["confidence-report.md"],
                       "next": "ronda", "command": "/encoreforge", "alias": "Los Fiscales", "fiscales": True},
    "ronda":          {"agent": "encore-sereno", "requires": ["seguridad/legado.md"], "requires_encore": ["security-legacy.json"],
                       "next": "arquitectura", "command": "/encoresereno", "alias": "El Sereno", "security": "legacy"},
    "arquitectura":   {"agent": "encore-architect", "requires": ["target/architecture.md", "target/plan.md"],
                       "next": "datos-objetivo", "command": "/encoreshift", "alias": "El Maestro"},
    "datos-objetivo": {"agent": "encore-dba", "requires": ["datos/modelo-objetivo.md", "datos/migracion.md"],
                       "next": "diseno", "command": "/encoredatos", "alias": "El Bodeguero", "db": "target"},
    "diseno":         {"agent": "encore-ui-designer", "also": ["encore-ux-researcher"],
                       "requires": ["target/design/design-plan.md", "target/design/tokens.json"],
                       "next": "construccion", "command": "/encorecraft", "alias": "El Vitrinero"},
    "construccion":   {"agent": "encore-developer", "requires": ["build/tasks/"], "next": "control",
                       "command": "/encorebuild", "alias": "El Maestro Técnico", "odd": True},
    "control":        {"agent": "encore-sereno", "requires": ["seguridad/entrega.md"], "requires_encore": ["security-target.json"],
                       "next": "entrega", "command": "/encoresereno", "alias": "El Sereno", "security": "target"},
    "entrega":        {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["build/delivery-report.md"],
                       "next": "concluido", "command": "/encorebuild", "alias": "Los Fiscales", "odd": True, "parity": True, "db": "build"},
    "concluido":      {"agent": None, "requires": [], "next": None, "command": "/encoreloop", "alias": "Encore"},
}

ORDER = list(PHASES)
FORGE_PHASES = ("reconocimiento", "excavacion", "interpretacion", "datos", "generacion", "revision")
BUILD_PHASES = ("arquitectura", "datos-objetivo", "diseno", "construccion", "control", "entrega", "concluido")
DB_PHASES = ("datos", "datos-objetivo")


def route_sequence(route: str | None) -> list[str]:
    """Fases que recorre cada ruta, en orden (sin aplicar ``ui`` ni ``reuse_forge``)."""
    if route == "nuevo":
        return ["init", "preflight", "ideacion", *BUILD_PHASES]
    if route == "forge":
        return ["init", "preflight", *FORGE_PHASES, "ronda", "concluido"]
    return ["init", "preflight", *FORGE_PHASES, "ronda", *BUILD_PHASES]


class GateError(Exception):
    def __init__(self, reasons: list[str]):
        super().__init__("; ".join(reasons))
        self.reasons = reasons


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_bytes())      # desde bytes: vale con BOM y en UTF-16 (lo que guarda PowerShell 5.1)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _portable_folder(value, fallback):
    """La carpeta de la nueva versión, siempre relativa y con ``/`` (un ``apps\\nueva`` escrito en Windows vale igual).

    Si el valor no sirve (absoluto, con ``..``, nombre que Windows no puede crear) se conserva ``fallback``.
    """
    from ..brief import normalize_target_path
    norm, err = normalize_target_path(value)
    return fallback if err else norm


class StateMachine:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.path = self.root / STATE_FILE
        self.state = self._load()

    # ------------------------------------------------------------------ io
    def _load(self) -> dict:
        if self.path.exists():
            st = json.loads(self.path.read_bytes())
            st.setdefault("route", None)
            st.setdefault("ui", None)
            st.setdefault("cycle", 1)
            st.setdefault("next_folder", DEFAULT_NEXT)
            # un estado escrito por 1.4 en Windows puede traer «apps\nueva»: el hook y los alcances comparan con «/»
            st["next_folder"] = _portable_folder(st["next_folder"], st["next_folder"])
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

    def sequence(self) -> list[str]:
        """Fases de este ciclo según la ruta, la interfaz y el encore (``reuse_forge``)."""
        route = self.state.get("route")
        if self.phase == "preflight" or route is None:   # el brief aún no se adopta: se lee del disco
            brief = _read_json(self.encore_dir / "brief.json") or {}
            if brief.get("route") in ROUTES:
                route = brief["route"]
            else:                                         # propuesta del asistente `encorelab init`
                setup = _read_json(self.encore_dir / "setup.json") or {}
                route = setup.get("route") if setup.get("route") in ROUTES else route
        seq = route_sequence(route)
        if self.state.get("ui") is False:
            seq = [p for p in seq if p != "diseno"]
        if self.has_database() is False:
            seq = [p for p in seq if p not in DB_PHASES]
        if self._reuse_forge():
            seq = [p for p in seq if p not in (*FORGE_PHASES, "ronda", "ideacion")]
        return seq

    def next_phase(self, phase: str | None = None) -> str | None:
        """Siguiente fase según la secuencia de la ruta."""
        phase = phase or self.phase
        seq = self.sequence()
        if phase in seq:
            i = seq.index(phase)
            return seq[i + 1] if i + 1 < len(seq) else None
        return PHASES[phase]["next"]

    def has_database(self) -> bool | None:
        """¿El sistema tiene base de datos? Lo dice el brief (``database``); si no, los indicios de ``facts.json``.
        ``None`` = no se sabe aún (se asume que sí: El Bodeguero lo confirma o lo descarta con evidencia)."""
        if isinstance(self.state.get("database"), bool):
            return self.state["database"]
        brief = _read_json(self.encore_dir / "brief.json") or {}
        if isinstance(brief.get("database"), bool):
            return brief["database"]
        facts = _read_json(self.encore_dir / "facts.json")
        if facts is not None:
            return bool(facts.get("database_hints"))
        return None

    def _reuse_forge(self) -> bool:
        """Encore (ciclo ≥ 2): si el brief lo pide y la ruta no es forge, se reutiliza el conocimiento del Forge
        anterior y se salta a arquitectura. La compuerta exige que las claims sigan verificadas (sin deriva)."""
        if int(self.state.get("cycle", 1)) < 2:
            return False
        brief = _read_json(self.encore_dir / "brief.json") or {}
        return bool(brief.get("reuse_forge")) and brief.get("route", self.state.get("route")) in ("shift", "rebuild", "evoluciona")

    def checkpoint(self, agent: str, **data) -> None:
        cp = self.state.setdefault("checkpoints", {}).setdefault(agent, {})
        cp.update(data)
        cp["updated_at"] = _now()
        self.event("checkpoint", agent=agent)
        from ..memory import record_checkpoint
        record_checkpoint(self, agent, dict(data))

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
            from ..hypothesis import known_ids
            rep = check_features(self.output_dir / "build" / "tasks", known_hypotheses=known_ids(self.root))
            reasons += [f"ODD: {e}" for e in rep["errors"]]
            if self.phase == "entrega" and rep["open_tasks"]:
                reasons.append(f"ODD: {rep['open_tasks']} tarea(s) sin cerrar con evidencia")
        route = self.state.get("route")
        if spec.get("parity") and route in PARITY_ROUTES:
            rep = _read_json(self.encore_dir / "parity-report.json")
            if rep is None:
                reasons.append(f"ruta {route}: falta `encorelab parity` (paridad legado ↔ nueva versión)")
            elif not rep.get("ok"):
                why = "; ".join(rep.get("reasons") or [])      # un informe de la 1.4 no trae `reasons`
                reasons.append(f"ruta {route}: paridad en rojo ({rep.get('passed')}/{rep.get('scenarios')})"
                               + (f": {why}" if why else ""))
            elif rep.get("partial"):
                reasons.append(f"ruta {route}: la última paridad corrió solo en {', '.join(rep.get('sides_run') or [])}; "
                               "corre `encorelab parity` sin --side, con los dos lados")
        if spec.get("security"):
            from ..security import gate_reasons
            reasons += gate_reasons(self.root, spec["security"])
        if spec.get("db") and (spec["db"] != "build" or self.has_database() is not False):
            from ..db import gate_reasons as db_gate
            reasons += db_gate(self.root, spec["db"])
        if self.phase in ("arquitectura", "entrega"):
            from ..hypothesis import gate_reasons as hyp_gate
            reasons += hyp_gate(self.root, self.phase, route, autopilot=bool(self.state.get("autopilot")))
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
        if prev != "init":
            from ..memory import record_advance
            record_advance(self, prev, nxt, handoff, forced=bool(reasons and force))
        return nxt

    def _adopt_brief(self) -> None:
        brief = _read_json(self.encore_dir / "brief.json") or {}
        if brief.get("route") in ROUTES:
            self.state["route"] = brief["route"]
        if isinstance(brief.get("ui"), bool):
            self.state["ui"] = brief["ui"]
        if isinstance(brief.get("database"), bool):
            self.state["database"] = brief["database"]
        if brief.get("target_path"):
            self.state["next_folder"] = _portable_folder(brief["target_path"], self.state.get("next_folder") or DEFAULT_NEXT)

    def new_cycle(self, reason: str = "") -> int:
        """Encore: archiva el ciclo concluido y reabre en preflight conservando claims y brief.

        Las hipótesis del ciclo quedan archivadas y resumidas en ``memoria/aprendizajes.md``; el nuevo ciclo
        parte sin hipótesis y debe declarar las suyas antes de cerrar la arquitectura. Las decisiones del piloto
        que la persona cambió también quedan en ``aprendizajes.md``, para aplicarlas en el ciclo que se abre."""
        if self.phase != "concluido":
            raise GateError([f"el ciclo actual está en '{self.phase}'; un encore parte desde 'concluido'"])
        cyc = int(self.state.get("cycle", 1))
        arch = self.encore_dir / "cycles" / f"{cyc:02d}"
        arch.mkdir(parents=True, exist_ok=True)
        (arch / "state.json").write_text(json.dumps(self.state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for name in ("metrics.json", "verification.json", "brief.json", "hypotheses.json"):
            src = self.encore_dir / name
            if src.exists():
                (arch / name).write_bytes(src.read_bytes())
        from ..hypothesis import carry_over
        carry_over(self.root, cyc)
        from ..decisions import carry_over as carry_decisions
        carry_decisions(self.root, cyc)
        self.state["cycle"] = cyc + 1
        self.state["completed"] = []
        self.state["phase"] = "preflight"
        self.event("encore", cycle=cyc + 1, reason=reason, archived=str(arch.relative_to(self.root)))
        return cyc + 1

    def plan(self) -> list[str]:
        """Secuencia de fases que recorrerá este ciclo según la ruta actual."""
        return self.sequence()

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
            "autopilot": bool(self.state.get("autopilot")),
            "completed": self.state.get("completed", []),
            "next_phase": self.next_phase(),
            "plan": self.plan(),
            "requires": [f"{self.state.get('output_folder')}/{r}" for r in spec["requires"]]
                        + [f"{ENCORE_DIR}/{r}" for r in spec.get("requires_encore", [])],
            "checkpoints": self.state.get("checkpoints", {}),
            "events": len(self.state.get("events", [])),
        }
