"""Máquina de estados del ciclo EncoreLab con compuertas (gates) verificables.

El ciclo tiene cuatro actos y un *encore*. Antes de ellos va el Acto 0, que deja el brief:

  Acto 0   · Preflight (/encorelab)     init → preflight
  Acto I   · Forja     (/encoreforge)   reconocimiento → excavacion → interpretacion → generacion → revision
  Acto II  · Giro      (/encoreshift)   arquitectura
  Acto III · Oficio    (/encorecraft)   diseno
  Acto IV  · Obra      (/encorebuild)   construccion → entrega
  Encore   · Loop      (/encoreloop)    concluido → nuevo ciclo (preflight) con lo aprendido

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
import sys
from datetime import datetime, timezone
from pathlib import Path

from .. import DEFAULT_FORWARD, DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR, __version__
# Una sola definición del modo de trabajo, de «ciclo en curso» y de las etapas para todo el kernel. Vive en el hook
# porque ese archivo también se copia suelto a `.encorelab/hooks/` y tiene que decidir lo mismo sin el paquete a mano.
from ..hooks.check_policy import (ROUTE_BLOCKING, ROUTE_DRAFT, cycle_running, cycle_started, decides_alone,
                                  effective_mode, is_autopilot, route_governs, route_state, stage_of, work_mode)
from .handoff import validate_handoff
from .. import idioma
from ..idioma import constantes, texto

_K = constantes(globals(), "state_machine")

STATE_FILE = f"{ENCORE_DIR}/state.json"
ROUTES = ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift")
SYSTEM_ROUTES = ("mejora", "forge", "evoluciona", "rebuild", "shift")      # parten de un sistema existente
PARITY_ROUTES = ("shift", "evoluciona")                                    # paridad obligatoria en la entrega
# La esencia del sistema es un solo documento, ``<output>/esencia.md``. ``/encore-extract-soul`` puede dejar un borrador
# exprés antes de que la Forja termine: lo marca con esta línea, y la fase que escribe la esencia no cierra con ella.
ESSENCE_DRAFT = "<!-- encorelab:esencia-express -->"

# fase → agente principal, artefactos requeridos (relativos a output_folder), siguiente fase,
# comando que la conduce y alias criollo del agente para los logs.
PHASES: dict[str, dict] = _K("PHASES", lambda: {
    "init":           {"agent": "encorelab", "requires": [], "next": "preflight", "command": "/encorelab",
        "alias": texto("state_machine.phases.init.alias")},
    "preflight":      {"agent": "encore-strategist", "requires": ["brief.md"], "requires_encore": ["brief.json"],
                       "next": "reconocimiento", "command": "/encorelab",
                           "alias": texto("state_machine.phases.preflight.alias"), "verify": False},
    "ideacion":       {"agent": "encore-inventor", "requires": ["esencia.md", "units/"],
                       "next": "arquitectura", "command": "/encoreidea",
                           "alias": texto("state_machine.phases.ideacion.alias")},
    "reconocimiento": {"agent": "encore-scout", "requires": ["inventory.md"], "requires_encore": ["facts.json"],
                       "next": "excavacion", "command": "/encoreforge",
                           "alias": texto("state_machine.phases.reconocimiento.alias"), "verify": False},
    "excavacion":     {"agent": "encore-archaeologist", "requires": ["code-analysis.md", "claims/encore-archaeologist.jsonl"],
                       "next": "interpretacion", "command": "/encoreforge",
                           "alias": texto("state_machine.phases.excavacion.alias")},
    "interpretacion": {"agent": "encore-detective", "also": ["encore-cartographer", "encore-ux-researcher"],
                       "requires": ["domain.md", "architecture.md", "claims/encore-detective.jsonl"],
                       "next": "datos", "command": "/encoreforge",
                           "alias": texto("state_machine.phases.interpretacion.alias")},
    "datos":          {"agent": "encore-dba", "requires": ["datos/esquema.md", "datos/diagnostico.md"], "requires_encore": ["db-legacy.json"],
                       "next": "generacion", "command": "/encoredatos", "alias": texto("state_machine.phases.datos.alias"),
                           "db": "legacy"},
    "generacion":     {"agent": "encore-writer", "requires": ["units/", "esencia.md"], "next": "revision",
                       "command": "/encoreforge", "alias": texto("state_machine.phases.generacion.alias")},
    "revision":       {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["confidence-report.md"],
                       "next": "ronda", "command": "/encoreforge", "alias": texto("state_machine.phases.revision.alias"),
                           "fiscales": True},
    "ronda":          {"agent": "encore-sereno", "requires": ["seguridad/legado.md"], "requires_encore": ["security-legacy.json"],
                       "next": "arquitectura", "command": "/encoresereno",
                           "alias": texto("state_machine.phases.ronda.alias"), "security": "legacy"},
    "arquitectura":   {"agent": "encore-architect", "requires": ["target/architecture.md", "target/plan.md"],
                       "next": "datos-objetivo", "command": "/encoreshift",
                           "alias": texto("state_machine.phases.arquitectura.alias")},
    "datos-objetivo": {"agent": "encore-dba", "requires": ["datos/modelo-objetivo.md", "datos/migracion.md"],
                       "next": "diseno", "command": "/encoredatos",
                           "alias": texto("state_machine.phases.datos_objetivo.alias"), "db": "target"},
    "diseno":         {"agent": "encore-ui-designer", "also": ["encore-ux-researcher"],
                       "requires": ["target/design/design-plan.md", "target/design/tokens.json"],
                       "next": "construccion", "command": "/encorecraft",
                           "alias": texto("state_machine.phases.diseno.alias")},
    "construccion":   {"agent": "encore-developer", "requires": ["build/tasks/"], "next": "control",
                       "command": "/encorebuild", "alias": texto("state_machine.phases.construccion.alias"), "odd": True},
    "control":        {"agent": "encore-sereno", "requires": ["seguridad/entrega.md"], "requires_encore": ["security-target.json"],
                       "next": "entrega", "command": "/encoresereno", "alias": texto("state_machine.phases.control.alias"),
                           "security": "target"},
    "entrega":        {"agent": "encore-reviewer", "also": ["encore-optimizer"], "requires": ["build/delivery-report.md"],
                       "next": "concluido", "command": "/encorebuild", "alias": texto("state_machine.phases.entrega.alias"),
                           "odd": True, "parity": True, "db": "build"},
    "concluido":      {"agent": None, "requires": [], "next": None, "command": "/encoreloop", "alias": "Encore"},
})

ORDER = list(PHASES)
# Datos del proyecto que se fijan con `encorelab state set campo=valor` (None = texto libre). Nada que mueva la fase,
# el modo, las carpetas ni las compuertas: eso tiene su propio comando.
PROFILE_FIELDS: dict[str, tuple | None] = {"project": None, "user_name": None, "chat_language": None,
                                           "doc_language": None, "answer_mode": ("chat", "file")}
NO_FORCE = _K("NO_FORCE")
NO_FORCE_STAGE = _K("NO_FORCE_STAGE")
ROUTE_BLOCK = _K("ROUTE_BLOCK")
# Cómo se nombra cada modo en los mensajes a mitad de frase.
MODE_NAME = _K("MODE_NAME", lambda: {"paso": texto("state_machine.mode_name.paso"),
    "etapa": texto("state_machine.mode_name.etapa"), "piloto": texto("state_machine.mode_name.piloto")})
# Y al empezar una frase. Es un texto aparte: no se saca de MODE_NAME quitándole letras por posición.
MODE_TITLE = _K("MODE_TITLE", lambda: {"paso": texto("state_machine.mode_title.paso"),
    "etapa": texto("state_machine.mode_title.etapa"), "piloto": texto("state_machine.mode_title.piloto")})
# Variables que ponen los asistentes en los comandos que ejecutan: ahí quien teclea es un agente, no una persona,
# aunque el proceso tenga una terminal de verdad.
ASSISTANT_ENV = ("CLAUDECODE", "GEMINI_CLI")


def in_assistant_session() -> bool:
    """¿Este comando lo corre un asistente (Claude Code o Gemini CLI lo anotan en el entorno)?"""
    return any(os.environ.get(name, "").strip() == "1" for name in ASSISTANT_ENV)


def person_at_terminal() -> bool:
    """¿Hay una persona tecleando este comando? Terminal de verdad y fuera de una sesión de asistente.

    Es la regla con la que el kernel decide si puede dar por hecho que firma una persona. Con ``CLAUDECODE=1`` o
    ``GEMINI_CLI=1`` la sesión no es interactiva, aunque la entrada y la salida sean una terminal.
    """
    if in_assistant_session():
        return False
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except (AttributeError, ValueError, OSError):
        return False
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


class DamagedState(ValueError):
    """``state.json`` existe pero no se puede leer. El CLI lo explica en una línea en vez de mostrar el fallo."""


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
        self.notes: list[str] = []         # avisos al cargar (por ejemplo, un valor arreglado): los muestra el CLI
        self.state = self._load()

    # ------------------------------------------------------------------ io
    def _load(self) -> dict:
        if self.path.exists():
            try:
                st = json.loads(self.path.read_bytes())
                if not isinstance(st, dict):
                    raise ValueError(texto("state_machine.statemachine._load.no_es_un_objeto_json"))
            except ValueError as e:              # incluye un archivo cortado o con otra codificación
                raise DamagedState(texto("state_machine.statemachine._load.no_se_puede_leer_corre",
                      state_file=STATE_FILE, e=e)) from e
            st.setdefault("route", None)
            st.setdefault("ui", None)
            st.setdefault("cycle", 1)
            st.setdefault("next_folder", DEFAULT_NEXT)
            # un estado escrito por 1.4 en Windows puede traer «apps\nueva»: el hook y los alcances comparan con «/»
            st["next_folder"] = _portable_folder(st["next_folder"], st["next_folder"])
            # `autopilot` solo vale como booleano. Un "false" escrito a mano no enciende el piloto en ninguna parte.
            if st.get("autopilot") is not None and not isinstance(st["autopilot"], bool):
                self.notes.append(texto("state_machine.statemachine._load.autopilot_debe_ser_true_o",
                      state_file=STATE_FILE, dumps=json.dumps(st['autopilot'], ensure_ascii=False)))
                st["autopilot"] = False
            return st
        return self.fresh()

    @staticmethod
    def fresh(project: str = "", user: str = "", chat_language: str | None = None, doc_language: str | None = None,
              output_folder: str = DEFAULT_OUTPUT, forward_folder: str = DEFAULT_FORWARD,
              doc_level: str = "esencial", engines: list[str] | None = None, cycle: int = 1,
              lang: str | None = None) -> dict:
        """El estado de un proyecto nuevo. ``lang`` es su idioma (`es`, `en`, `pt`); sin pedirlo, el del proceso.

        El idioma en que responde el asistente y el de los documentos parten iguales al del proyecto, salvo que se
        pidan otros.
        """
        lang = idioma.normalizar(lang) or idioma.activo()
        return {
            "schema": "encorelab.state/3",
            "version": __version__,
            "project": project,
            "user_name": user,
            "lang": lang,                      # el idioma del proyecto: mensajes, agentes y reglas del asistente
            "chat_language": chat_language or lang,
            "doc_language": doc_language or lang,
            "doc_level": doc_level,            # esencial | completo | detallado
            "answer_mode": "chat",             # chat: pregunta lo decisivo · file: guarda las dudas (etapa autónoma)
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

    def set_mode(self, mode: str) -> None:
        """Cambia el modo de trabajo (``paso``, ``etapa`` o ``piloto``). Quién puede hacerlo lo decide el CLI."""
        self.state["autopilot"] = mode == "piloto"
        if mode != "piloto":                   # el piloto no pregunta nunca: conserva la preferencia por etapas
            self.state["answer_mode"] = "file" if mode == "etapa" else "chat"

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

    def idea_lap(self) -> int:
        """Número de vuelta de la idea: el ciclo, cuando es el segundo o posterior de la ruta ``nuevo``. Si no, 0.

        En la primera vuelta la idea parte de cero. En las siguientes el producto ya existe en la carpeta de la
        versión nueva: la Idea escribe solo lo que cambia, el Giro ajusta la arquitectura y la Obra modifica lo
        construido. No hay Forja antes: lo construido ya está descrito en la esencia y en las specs."""
        cyc = int(self.state.get("cycle", 1) or 1)
        return cyc if cyc >= 2 and self.state.get("route") == "nuevo" else 0

    def lap_file(self) -> str:
        """Dónde deja la Idea lo que cambia en esta vuelta (relativo a la carpeta de salida)."""
        return f"ideacion/vuelta-{int(self.state.get('cycle', 1) or 1):02d}.md"

    def set_next_folder(self, value) -> str:
        """Fija la carpeta de la nueva versión (``next_folder``) sin editar ``state.json`` a mano.

        Solo acepta la carpeta por defecto o el ``target_path`` del brief: la carpeta donde se puede escribir la fija
        el brief, y este comando no es una forma de abrir otra.
        """
        from ..brief import normalize_target_path
        norm, err = normalize_target_path(value)
        if err:
            raise ValueError(err.replace("target_path",
                texto("state_machine.set_next_folder.la_carpeta_de_la_nueva_version"), 1))
        brief = _read_json(self.encore_dir / "brief.json") or {}
        from_brief, bad = normalize_target_path(brief.get("target_path")) if isinstance(brief, dict) else ("", "sin brief")
        if norm != DEFAULT_NEXT and (bad or norm != from_brief):
            raise ValueError(texto("state_machine.statemachine.set_next_folder.la_carpeta_de_la_nueva",
                  default_next=DEFAULT_NEXT,
                      encore_dir=ENCORE_DIR) + ("" if bad else texto("state_machine.statemachine.set_next_folder.hoy",
                                   from_brief=from_brief))
                             + texto("state_machine.statemachine.set_next_folder.para_usar_otra_cambiala_en"))
        self.state["next_folder"] = norm
        self.event("next_folder", folder=norm)
        return norm

    def set_profile(self, fields: dict) -> dict:
        """Fija datos del proyecto (``PROFILE_FIELDS``) sin editar ``state.json`` a mano."""
        clean: dict[str, str] = {}
        for key, raw in fields.items():
            if key not in PROFILE_FIELDS:
                raise ValueError(texto("state_machine.statemachine.set_profile.no_se_cambia_con_state",
                      key=key, profile_fields=', '.join(PROFILE_FIELDS)))
            value = str(raw).strip()
            if not value or len(value) > 80 or any(ord(ch) < 32 for ch in value):
                raise ValueError(texto("state_machine.statemachine.set_profile.necesita_un_valor_de_una", key=key))
            options = PROFILE_FIELDS[key]
            if options and value not in options:
                raise ValueError(texto("state_machine.statemachine.set_profile.debe_ser_uno_de",
                      key=key, options=', '.join(options)))
            clean[key] = value
        if clean.get("answer_mode") == "chat" and work_mode(self.state) == "etapa" and not person_at_terminal():
            raise ValueError(texto("state_machine.statemachine.set_profile.el_proyecto_esta_en_etapa"))
        if not clean:
            raise ValueError(texto("state_machine.statemachine.set_profile.uso_encorelab_state_set_campo") + ", ".join(PROFILE_FIELDS) + ")")
        self.state.update(clean)
        self.event("set", fields=sorted(clean))
        return clean

    def checkpoint(self, agent: str, **data) -> None:
        cp = self.state.setdefault("checkpoints", {}).setdefault(agent, {})
        cp.update(data)
        cp["updated_at"] = _now()
        spec = PHASES.get(self.phase, {})        # `own`: lo anotó el agente de la fase, o sea que la fase ya empezó
        self.event("checkpoint", agent=agent, own=agent in {spec.get("agent"), *spec.get("also", [])})
        from ..memory import record_checkpoint
        record_checkpoint(self, agent, dict(data))

    # --------------------------------------------------------------- gates
    def _phase_checks(self, spec: dict) -> list[str]:
        """Verificaciones específicas de la fase que el kernel puede comprobar en disco."""
        reasons: list[str] = []
        if self.phase == "preflight":
            from ..brief import target_conflict, validate_brief
            brief = _read_json(self.encore_dir / "brief.json")
            if brief is not None:
                reasons += [f"brief: {e}" for e in validate_brief(brief)]
                clash = target_conflict(self.root, brief)
                if clash:
                    reasons.append(f"brief: {clash}")
        if self.phase == "ideacion" and self.idea_lap():
            # otra vuelta de la idea: el producto ya existe, así que la fase tiene que decir qué cambia
            lap = self.lap_file()
            if not (self.output_dir / lap).exists():
                reasons.append(texto("state_machine.statemachine._phase_checks.vuelta_de_la_idea_falta",
                      idea_lap=self.idea_lap(), output_folder=self.state.get('output_folder'), lap=lap))
        if "esencia.md" in spec.get("requires", []):
            try:
                draft = ESSENCE_DRAFT in (self.output_dir / "esencia.md").read_text(encoding="utf-8", errors="replace")
            except OSError:
                draft = False                      # si falta, ya lo dice la lista de artefactos
            if draft:
                reasons.append(texto("state_machine.statemachine._phase_checks.esencia_md_sigue_siendo_el",
                      output_folder=self.state.get('output_folder'), essence_draft=ESSENCE_DRAFT))
        if spec.get("fiscales"):
            brief = _read_json(self.encore_dir / "brief.json") or {}
            mode = (brief.get("reviewers") or {}).get("mode", "single")
            if mode == "dual":
                rec = _read_json(self.encore_dir / "review" / "reconcile.json")
                if rec is None:
                    reasons.append(texto("state_machine.statemachine._phase_checks.modo_fiscales_dual_falta_encorelab"))
                elif rec.get("reviewers", 0) < 2:
                    reasons.append(texto("state_machine.statemachine._phase_checks.modo_fiscales_dual_solo_fiscal",
                          reviewers=rec.get('reviewers', 0)))
        if spec.get("odd"):
            from ..odd import check_features
            from ..hypothesis import known_ids
            rep = check_features(self.output_dir / "build" / "tasks", known_hypotheses=known_ids(self.root))
            reasons += [f"ODD: {e}" for e in rep["errors"]]
            if self.phase == "entrega" and rep["open_tasks"]:
                reasons.append(texto("state_machine.statemachine._phase_checks.odd_tarea_s_sin_cerrar",
                      open_tasks=rep['open_tasks']))
        route = self.state.get("route")
        if spec.get("parity") and route in PARITY_ROUTES:
            rep = _read_json(self.encore_dir / "parity-report.json")
            if not isinstance(rep, dict):           # falta, o alguien lo dejó con otra forma: no sirve como informe
                rep = None
            # los lados que corrieron, como lista: un informe editado a mano no pasa por dos lados con un texto
            run = [str(x) for x in rep.get("sides_run")] if rep and isinstance(rep.get("sides_run"), list) else []
            if rep is None:
                reasons.append(texto("state_machine.statemachine._phase_checks.ruta_falta_encorelab_parity_paridad",
                      route=route))
            elif not rep.get("ok"):
                why = "; ".join(rep.get("reasons") or [])      # un informe de la 1.4 no trae `reasons`
                reasons.append(texto("state_machine.statemachine._phase_checks.ruta_paridad_en_rojo",
                      route=route, passed=rep.get('passed'), scenarios=rep.get('scenarios'))
                               + (f": {why}" if why else ""))
            elif not rep.get("partial") and not rep.get("sides_skipped") and len(run) < 2:
                # ni se pidió un solo lado ni se omitió ninguno: parity.json define uno solo (o el informe es de la 1.4
                # con --side, que no anotaba `partial`). Repetir el comando igual no cambia nada: se dice qué falta.
                only = ", ".join(run) or texto("state_machine.statemachine._phase_checks.ningun_lado")
                reasons.append(texto("state_machine.statemachine._phase_checks.ruta_la_ultima_paridad_corrio",
                      route=route, only=only))
            elif rep.get("partial") or rep.get("sides_skipped"):
                # también el informe que dejaba la 1.4: en verde con un lado omitido, sin `partial`
                reasons.append(texto("state_machine.statemachine._phase_checks.ruta_la_ultima_paridad_corrio_2",
                      route=route, dato=', '.join(run) or texto("state_machine.statemachine._phase_checks.un_lado")))
        if spec.get("security"):
            from ..security import gate_reasons
            reasons += gate_reasons(self.root, spec["security"])
        if spec.get("db") and (spec["db"] != "build" or self.has_database() is not False):
            from ..db import gate_reasons as db_gate
            reasons += db_gate(self.root, spec["db"])
        if self.phase in ("arquitectura", "entrega"):
            from ..hypothesis import gate_reasons as hyp_gate
            reasons += hyp_gate(self.root, self.phase, route, autopilot=decides_alone(self.state),
                                mode=MODE_NAME[work_mode(self.state)])
        if self.next_phase() == "concluido":     # lo que la persona cambió no se da por aplicado sin que alguien lo diga
            from ..decisions import gate_reasons as decision_gate
            reasons += decision_gate(self.root)
        return reasons

    def gate_report(self, handoff: dict | None, verification: dict | None) -> list[str]:
        """Lista de razones por las que NO se puede cerrar la fase actual. Vacía = pasa."""
        reasons: list[str] = []
        spec = PHASES[self.phase]
        if spec["next"] is None:
            return [texto("state_machine.statemachine.gate_report.el_ciclo_ya_esta_concluido")]
        if self.phase == "init":
            return reasons
        if handoff is None:
            reasons.append(texto("state_machine.statemachine.gate_report.falta_handoff_del_agente_de"))
        else:
            reasons += [f"handoff: {e}" for e in validate_handoff(self.root, handoff)]
            if handoff.get("status") != "completed":
                reasons.append(texto("state_machine.statemachine.gate_report.handoff_con_status_se_requiere",
                      status=handoff.get('status')))
            expected = {spec["agent"], *spec.get("also", [])}
            if handoff.get("agent") not in expected:
                reasons.append(texto("state_machine.statemachine.gate_report.handoff_de_no_corresponde_a",
                      agent=handoff.get('agent'), expected=', '.join(sorted(expected))))
        for req in spec["requires"]:
            if not (self.output_dir / req).exists():
                reasons.append(texto("state_machine.statemachine.gate_report.artefacto_requerido_ausente",
                      output_folder=self.state.get('output_folder'), req=req))
        for req in spec.get("requires_encore", []):
            if not (self.encore_dir / req).exists():
                reasons.append(texto("state_machine.statemachine.gate_report.artefacto_requerido_ausente_2",
                      encore_dir=ENCORE_DIR, req=req))
        if verification is not None and not verification.get("passed", False):
            reasons.append(texto("state_machine.statemachine.gate_report.verificacion_de_claims_con_violacion",
                  n_violations=len(verification.get('violations', []))))
        elif verification is None and (spec.get("verify", True) or (self.phase == "preflight" and self._reuse_forge())):
            reasons.append(texto("state_machine.statemachine.gate_report.falta_informe_de_verificacion_de"))
        reasons += self._phase_checks(spec)
        return reasons

    def _route_block(self) -> None:
        """Con una ruta a la medida aceptada o en curso el ciclo no avanza ni se reabre. No se salta con --force."""
        r = route_state(self.root)
        if r is not None and r["status"] in ROUTE_BLOCKING:
            raise GateError([ROUTE_BLOCK])

    def advance(self, handoff: dict | None = None, verification: dict | None = None, force: bool = False) -> str:
        self._route_block()
        reasons = self.gate_report(handoff, verification)
        if force and is_autopilot(self.state) and cycle_running(self.state):
            raise GateError([NO_FORCE, *reasons])       # forzar una compuerta es solo de la persona, en paso a paso
        if force and work_mode(self.state) == "etapa" and cycle_running(self.state) and not person_at_terminal():
            raise GateError([NO_FORCE_STAGE, *reasons])
        if reasons and not force:
            raise GateError(reasons)
        prev = self.phase
        if prev == "preflight":
            self._adopt_brief()
        nxt = self.next_phase(prev)
        if nxt is None:
            raise GateError([texto("state_machine.statemachine.advance.no_hay_fase_siguiente")])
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
        self._retire_draft()
        return nxt

    def _retire_draft(self) -> None:
        """El ciclo se abrió de verdad: la ruta a la medida que quedó a medio armar se archiva como dejada.

        «De verdad» es con una fase ya cerrada o, en un modo sin preguntas (etapa autónoma o piloto), desde que el
        ciclo está en curso: ahí un borrador olvidado dejaría preguntar y frenaría el empuje durante todo el preflight.
        Va con el estado ya guardado y es un favor, no una condición: si no se puede, el avance vale igual y
        ``resume`` sigue diciendo cómo quitarla."""
        try:
            seen = route_state(self.root)
            opened = cycle_started(self.state) or (cycle_running(self.state) and decides_alone(self.state))
            if seen is None or seen["status"] not in ROUTE_DRAFT or not opened:
                return
            self.save()
            from .. import assisted                 # aquí y no arriba: `assisted` importa este módulo
            assisted.retire_draft(self.root)
        except Exception:
            pass

    def _adopt_brief(self) -> None:
        brief = _read_json(self.encore_dir / "brief.json") or {}
        if brief.get("route") in ROUTES:
            self.state["route"] = brief["route"]
        if isinstance(brief.get("ui"), bool):
            self.state["ui"] = brief["ui"]
        if isinstance(brief.get("database"), bool):
            self.state["database"] = brief["database"]
        setup_path = self.encore_dir / "setup.json"      # lo que `init --force` dejó para este brief ya entró
        setup = _read_json(setup_path)
        if isinstance(setup, dict) and setup.pop("pending_changes", None) is not None:
            setup_path.write_text(json.dumps(setup, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if brief.get("target_path"):
            self.state["next_folder"] = _portable_folder(brief["target_path"], self.state.get("next_folder") or DEFAULT_NEXT)

    def new_cycle(self, reason: str = "") -> int:
        """Encore: archiva el ciclo concluido y reabre en preflight conservando claims y brief.

        Las hipótesis del ciclo quedan archivadas y resumidas en ``memoria/aprendizajes.md``; el nuevo ciclo
        parte sin hipótesis y debe declarar las suyas antes de cerrar la arquitectura. Las decisiones del piloto
        que la persona cambió también quedan en ``aprendizajes.md``, para aplicarlas en el ciclo que se abre."""
        from ..routes import phase_name
        self._route_block()
        if self.phase != "concluido":
            raise GateError([texto("state_machine.statemachine.new_cycle.el_ciclo_actual_esta_en", phase=phase_name(self.phase))])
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
        mode = effective_mode(self.root, self.state)     # el modo que rige: el de la ruta a la medida, si manda una
        return {
            "initialized": self.path.exists(),
            "phase": self.phase,
            "agent": spec["agent"],
            "alias": spec.get("alias"),
            "command": spec.get("command"),
            "route": self.state.get("route"),
            "ui": self.state.get("ui"),
            "cycle": self.state.get("cycle", 1),
            "autopilot": mode == "piloto",
            "mode": mode,
            "answer_mode": "file" if mode == "etapa" else "chat",
            "stage": stage_of(self.phase),
            "next_folder": self.state.get("next_folder"),
            "completed": self.state.get("completed", []),
            "next_phase": self.next_phase(),
            "plan": self.plan(),
            "requires": [f"{self.state.get('output_folder')}/{r}" for r in spec["requires"]]
                        + [f"{ENCORE_DIR}/{r}" for r in spec.get("requires_encore", [])],
            "checkpoints": self.state.get("checkpoints", {}),
            "events": len(self.state.get("events", [])),
        }
