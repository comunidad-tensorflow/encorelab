"""Modelo de datos de claims y evidencia."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from ..idioma import armado, constantes, lectura_todos, texto

_K = constantes(globals(), "claims_model")

CONFIDENCE = ("confirmed", "inferred", "gap")
EMOJI = {"confirmed": "🟢", "inferred": "🟡", "gap": "🔴"}
# Nombres chilenos que ve la persona; los valores internos (confirmed/inferred/gap) no cambian.
LABEL_ES = _K("LABEL_ES", lambda: {"confirmed": texto("claims_model.label_es.confirmed"),
    "inferred": texto("claims_model.label_es.inferred"), "gap": texto("claims_model.label_es.gap")})
LABEL_HELP = _K("LABEL_HELP", lambda: {"confirmed": texto("claims_model.label_help.confirmed"),
              "inferred": texto("claims_model.label_help.inferred"),
              "gap": texto("claims_model.label_help.gap")})
# Lo que se escribe en ``--confidence`` (la CLI y los agentes). Estas son claves y valen igual en todos los idiomas.
CONFIDENCE_ALIASES = {"firme": "confirmed", "confirmed": "confirmed", "ojimetro": "inferred", "inferred": "inferred",
                      "cacho": "gap", "gap": "gap"}


def _written(value) -> str:
    return unicodedata.normalize("NFC", str(value)).strip().lower()


@armado
def confidence_aliases() -> dict:
    """Las claves más las otras formas de decir lo mismo en cada idioma («ojímetro», «laguna»): están en
    ``locales/<idioma>/lectura/claims_model.json`` y valen todas a la vez. Una clave nunca cambia de sentido."""
    out = dict(CONFIDENCE_ALIASES)
    for level, words in (("confirmed", lectura_todos("claims_model.confianza.confirmed")),
                         ("inferred", lectura_todos("claims_model.confianza.inferred")),
                         ("gap", lectura_todos("claims_model.confianza.gap"))):
        for word in words:
            if _written(word):
                out.setdefault(_written(word), level)
    return out


def normalize_confidence(value):
    if value is None:
        return None
    v = confidence_aliases().get(_written(value))
    if v is None:
        raise ValueError(texto("claims_model.normalize_confidence.confianza_desconocida_use_firme_ojimetro", value=value))
    return v

KINDS = (
    "business_rule",   # regla de negocio
    "requirement",     # requisito funcional
    "nfr",             # requisito no funcional
    "entity",          # entidad / estructura de datos
    "function",        # función, método, procedimiento
    "flow",            # flujo de control / caso de uso
    "state_machine",   # estados y transiciones
    "permission",      # roles y permisos
    "integration",     # integración externa
    "decision",        # decisión arquitectónica (ADR retroactivo)
    "debt",            # deuda técnica
    "contract",        # contrato HTTP/RPC/cola
    "ui",              # pantalla / interfaz
    "ux",              # recorrido de usuario, tarea, fricción o hallazgo heurístico (UX)
    "proposal",        # propuesta de mejora (Fiscal optimizador); no describe el legado
    "security",        # riesgo de seguridad (El Sereno): legado o código nuevo
    "data",            # BD, DDL, migraciones
    "other",
)

STATUS = ("open", "validated", "rejected", "superseded")
_ID_RE = re.compile(r"^C-[A-Za-z0-9_.\-]+-\d{3,}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_claim_id(unit: str, seq: int) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.\-]+", "-", unit).strip("-") or "root"
    return f"C-{slug}-{seq:03d}"


def hash_lines(lines: list[str]) -> str:
    """Hash estable de un rango de líneas: ignora espacios finales y CRLF."""
    norm = "\n".join(l.rstrip() for l in lines)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


@dataclass
class Evidence:
    path: str
    line_start: int | None = None
    line_end: int | None = None
    hash: str | None = None
    note: str | None = None
    kind: str = "code"  # code | artifact | git | user | external

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}

    @classmethod
    def from_dict(cls, d: dict) -> "Evidence":
        return cls(path=d["path"], line_start=d.get("line_start"), line_end=d.get("line_end"),
                   hash=d.get("hash"), note=d.get("note"), kind=d.get("kind", "code"))

    def ref(self) -> str:
        if self.line_start and self.line_end and self.line_end != self.line_start:
            return f"{self.path}:{self.line_start}-{self.line_end}"
        if self.line_start:
            return f"{self.path}:{self.line_start}"
        return self.path


@dataclass
class Claim:
    id: str
    unit: str
    kind: str
    statement: str
    confidence: str
    source_agent: str
    evidence: list[Evidence] = field(default_factory=list)
    phase: str | None = None
    tags: list[str] = field(default_factory=list)
    question: str | None = None       # obligatoria si confidence == gap
    blocking: bool = False            # gap que bloquea la reimplementación
    status: str = "open"
    created_at: str = field(default_factory=now_iso)
    history: list[dict] = field(default_factory=list)
    attrs: dict = field(default_factory=dict)  # campos libres por kind (p.ej. fields de una entity)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["evidence"] = [e.to_dict() for e in self.evidence]
        return {k: v for k, v in d.items() if v not in (None, [], {}, False) or k in ("evidence", "statement")}

    @classmethod
    def from_dict(cls, d: dict) -> "Claim":
        return cls(
            id=d["id"], unit=d.get("unit", "root"), kind=d.get("kind", "other"),
            statement=d["statement"], confidence=d.get("confidence", "inferred"),
            source_agent=d.get("source_agent", "unknown"),
            evidence=[Evidence.from_dict(e) for e in d.get("evidence", [])],
            phase=d.get("phase"), tags=list(d.get("tags", [])), question=d.get("question"),
            blocking=bool(d.get("blocking", False)), status=d.get("status", "open"),
            created_at=d.get("created_at", now_iso()), history=list(d.get("history", [])),
            attrs=dict(d.get("attrs", {})),
        )

    def validate(self) -> list[str]:
        errs = []
        if not _ID_RE.match(self.id):
            errs.append(texto("claims_model.claim.validate.id_invalido_formato_c_unit", id=self.id))
        if self.kind not in KINDS:
            errs.append(texto("claims_model.claim.validate.kind_desconocido", id=self.id, kind=self.kind))
        if self.confidence not in CONFIDENCE:
            errs.append(texto("claims_model.claim.validate.confidence_desconocida", id=self.id, confidence=self.confidence))
        if self.status not in STATUS:
            errs.append(texto("claims_model.claim.validate.status_desconocido", id=self.id, status=self.status))
        if not self.statement or len(self.statement.strip()) < 8:
            errs.append(texto("claims_model.claim.validate.statement_vacio_o_demasiado_corto", id=self.id))
        if self.confidence == "gap" and not self.question:
            errs.append(texto("claims_model.claim.validate.un_cacho_gap_debe_traer", id=self.id))
        if self.confidence == "confirmed" and not any(e.kind in ("code", "artifact", "user") for e in self.evidence):
            errs.append(texto("claims_model.claim.validate.firme_sin_evidencia_de_codigo", id=self.id))
        for e in self.evidence:
            if e.line_start is not None and e.line_end is not None and e.line_end < e.line_start:
                errs.append(texto("claims_model.claim.validate.rango_de_lineas_invalido_en", id=self.id, path=e.path))
        return errs

    def reclassify(self, new_conf: str, reason: str, by: str) -> None:
        self.history.append({"at": now_iso(), "from": self.confidence, "to": new_conf, "reason": reason, "by": by})
        self.confidence = new_conf

    def emoji(self) -> str:
        return EMOJI[self.confidence]
