"""Registro de agentes: lee ``agents/<bucket>/<team>/<name>/SKILL.md`` y valida invariantes.

Frontmatter mínimo (subconjunto de YAML que el parser propio entiende):

---
name: encore-scout
description: Interpreta facts.json y produce el inventario comentado.
disable-model-invocation: true
encorelab:
  team: discovery
  bucket: core
  role: phase-agent        # orchestrator | phase-agent | specialist | renderer | help | vendored
  phase: reconocimiento
  invocation: user         # user | model  (en lockstep con la marca de Claude y la de Codex)
  emits_claims: true
  handoff: required
  reads: [".encorelab/facts.json"]
  writes: ["_encore_sdd/inventory.md"]
  language: es
  ported_from: reversa-scout@1.3.6
---
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from .. import idioma
from ..idioma import lectura_todos, texto

BUCKETS = ("core", "extended", "vendored", "incubating", "deprecated")
ROLES = ("orchestrator", "phase-agent", "specialist", "renderer", "help", "vendored", "translator")
# Las tres puertas de entrada: los comandos con que la persona empieza. Un catálogo que no las trae no sirve para
# instalar ni poner al día un proyecto (``Registry.problem``). Las mismas que copia ``encorelab setup``.
DOORS = ("encorelab", "encoreauto", "encoreidea")


class CatalogueError(FileNotFoundError):
    """La carpeta de agentes no sirve para instalar ni poner al día: no existe, está vacía o le falta una puerta.

    Es un ``FileNotFoundError`` para que el CLI lo muestre en una línea y con código 1, sin volcado de Python.
    """


# Agentes que cambiaron de nombre: el anterior → el actual. `encorelab update` y `encorelab setup` quitan la copia
# anterior que nadie modificó y dejan la actual en su lugar; la que la persona cambió se conserva y se avisa.
RENAMED: dict[str, str] = {
    "encorenew": "encoreidea",                          # 1.6: el comando se llama como su etapa, la Idea
    "encore-new": "encore-greenfield",                  # 1.6: se confundía con /encorenew
    "encore-resume": "encore-forward-resume",           # 1.6: se confundía con /encoreresume
    "encore-optimize": "encore-performance",            # 1.6: se confundía con encore-optimizer, el segundo Fiscal
    "encore-designer": "encore-migration-designer",     # 1.6: se confundía con encore-ui-designer
    "encore-researcher": "encore-persona-researcher",   # 1.6: se confundía con encore-ux-researcher
    "encore-quality": "encore-requirements-quality",    # 1.6: se confundía con `encorelab quality`
}


def current_name(name: str) -> str:
    """El nombre con que el paquete trae hoy a un agente (sigue la cadena de renombres)."""
    seen = set()
    while name in RENAMED and name not in seen:
        seen.add(name)
        name = RENAMED[name]
    return name

ENGINES: dict[str, dict] = {
    "claude-code":    {"name": "Claude Code",   "entry": "CLAUDE.md",   "skills": [".claude/skills", ".agents/skills"], "slash": True},
    "codex":          {"name": "Codex",         "entry": "AGENTS.md",   "skills": [".agents/skills"], "slash": False},
    "cursor":         {"name": "Cursor",        "entry": ".cursorrules", "skills": [".agents/skills"], "slash": True},
    "gemini-cli":     {"name": "Gemini CLI",    "entry": "GEMINI.md",   "skills": [".agents/skills"], "slash": True},
    "windsurf":       {"name": "Windsurf",      "entry": ".windsurfrules", "skills": [".agents/skills"], "slash": True},
    "antigravity":    {"name": "Antigravity",   "entry": "AGENTS.md",   "skills": [".agents/skills"], "slash": True},
    "kiro":           {"name": "Kiro",          "entry": None,          "skills": [".kiro/skills", ".agents/skills"], "slash": True},
    "opencode":       {"name": "Opencode",      "entry": "AGENTS.md",   "skills": [".agents/skills"], "slash": False},
    "hermes":         {"name": "Hermes",        "entry": "AGENTS.md",   "skills": [".agents/skills"], "slash": False},
    "cline":          {"name": "Cline",         "entry": ".clinerules", "skills": [".agents/skills"], "slash": True},
    "roo-code":       {"name": "Roo Code",      "entry": ".roorules",   "skills": [".agents/skills"], "slash": True},
    "github-copilot": {"name": "GitHub Copilot", "entry": ".github/copilot-instructions.md", "skills": [".agents/skills"], "slash": True},
    "aider":          {"name": "Aider",         "entry": "CONVENTIONS.md", "skills": [".agents/skills"], "slash": False},
    "amazon-q":       {"name": "Amazon Q Developer", "entry": ".amazonq/rules/encorelab.md", "skills": [".agents/skills"], "slash": True},
}


# ----------------------------------------------------------------- frontmatter
def _parse_scalar(v: str):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        return [_parse_scalar(x) for x in _split_inline(inner)] if inner else []
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    if v.lower() in ("true", "yes"):
        return True
    if v.lower() in ("false", "no"):
        return False
    if v.lower() in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def _split_inline(s: str) -> list[str]:
    out, cur, q = [], "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            cur += ch
        elif ch == ",":
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Parser mínimo de YAML (mapas anidados por indentación, listas, escalares)."""
    text = text.replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    body = text[m.end():]
    root: dict = {}
    stack: list[tuple[int, dict | list]] = [(-1, root)]
    pending_key: str | None = None
    lines = m.group(1).split("\n")
    i = 0
    while i < len(lines):
        raw = lines[i]
        i += 1
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        container = stack[-1][1]
        if line.startswith("- "):
            item = _parse_scalar(line[2:])
            if isinstance(container, dict) and pending_key is not None:
                container[pending_key] = [item]
                stack.append((indent - 1, container[pending_key]))  # los demás ítems comparten indent
                pending_key = None
            elif isinstance(container, list):
                container.append(item)
            continue
        km = re.match(r"^([A-Za-z0-9_.\-]+):\s*(.*)$", line)
        if not km:
            continue
        key, val = km.group(1), km.group(2)
        if isinstance(container, list):
            container = stack[-2][1] if len(stack) > 1 else root
        if val == "" or val == "|" or val == ">":
            if val in ("|", ">"):  # bloque de texto
                buf = []
                while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip(" ")) > indent):
                    buf.append(lines[i].strip())
                    i += 1
                container[key] = " ".join(b for b in buf if b)
                continue
            # mapa anidado o lista a continuación
            nxt = lines[i].strip() if i < len(lines) else ""
            if nxt.startswith("- "):
                pending_key = key
                container[key] = []
                stack.append((indent, container))
            else:
                container[key] = {}
                stack.append((indent, container[key]))
            continue
        container[key] = _parse_scalar(val)
    return root, body


# --------------------------------------------------------------------- registry
@dataclass
class AgentSpec:
    name: str
    path: Path
    description: str
    bucket: str
    team: str
    role: str
    phase: str | None
    invocation: str
    emits_claims: bool
    handoff: str
    reads: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    language: str = "es"
    ported_from: str | None = None
    claude_user_invoked: bool = False
    codex_user_invoked: bool | None = None
    frontmatter: dict = field(default_factory=dict)

    @property
    def dir(self) -> Path:
        return self.path.parent


class Registry:
    def __init__(self, agents_root: str | Path):
        self.root = Path(agents_root)
        self.agents: dict[str, AgentSpec] = {}
        self.errors: list[str] = []
        self._load()

    def _load(self) -> None:
        for skill in sorted(self.root.rglob("SKILL.md")):
            rel = skill.relative_to(self.root)
            if len(rel.parts) < 2:
                continue
            text = skill.read_text(encoding="utf-8", errors="replace")
            fm, _ = parse_frontmatter(text)
            name = fm.get("name") or skill.parent.name
            rv = fm.get("encorelab") or {}
            bucket = rel.parts[0]
            team = rel.parts[1] if len(rel.parts) >= 3 else bucket
            yaml_path = skill.parent / "agents" / "openai.yaml"
            codex_user = None
            if yaml_path.exists():
                ytxt = yaml_path.read_text(encoding="utf-8", errors="replace")
                codex_user = bool(re.search(r"^\s*allow_implicit_invocation:\s*false\s*$", ytxt, re.M))
            claude_user = bool(fm.get("disable-model-invocation", False))
            default_role = "vendored" if bucket == "vendored" else "specialist"
            default_inv = ("user" if claude_user else "model") if bucket == "vendored" else "user"
            spec = AgentSpec(
                name=name, path=skill, description=str(fm.get("description", "")).strip(),
                bucket=bucket, team=str(rv.get("team", team)), role=str(rv.get("role", default_role)),
                phase=rv.get("phase"), invocation=str(rv.get("invocation", default_inv)),
                emits_claims=bool(rv.get("emits_claims", False)), handoff=str(rv.get("handoff", "required")),
                reads=list(rv.get("reads", []) or []), writes=list(rv.get("writes", []) or []),
                language=str(rv.get("language", "es")), ported_from=rv.get("ported_from"),
                claude_user_invoked=bool(fm.get("disable-model-invocation", False)),
                codex_user_invoked=codex_user, frontmatter=fm,
            )
            if name in self.agents:
                self.errors.append(texto("agents_registry.registry._load.nombre_duplicado_y",
                      name=name, skill=skill, path=self.agents[name].path))
            self.agents[name] = spec

    def by_bucket(self, bucket: str) -> list[AgentSpec]:
        return [a for a in self.agents.values() if a.bucket == bucket]

    def by_team(self, team: str) -> list[AgentSpec]:
        return [a for a in self.agents.values() if a.team == team]

    def teams(self) -> dict[str, list[AgentSpec]]:
        out: dict[str, list[AgentSpec]] = {}
        for a in sorted(self.agents.values(), key=lambda x: (x.bucket, x.team, x.name)):
            out.setdefault(f"{a.bucket}/{a.team}", []).append(a)
        return out

    def installable(self, buckets: tuple[str, ...] = ("core", "extended", "vendored")) -> list[AgentSpec]:
        return [a for a in self.agents.values() if a.bucket in buckets]

    def problem(self) -> str | None:
        """Por qué este catálogo no sirve para instalar, poner al día ni retirar agentes. None: sirve.

        No sirve si la carpeta no existe, si no trae ningún agente, si le falta alguna puerta de entrada (``DOORS``) o
        si es la de un idioma del paquete y no trae todos los agentes del español (``missing``).
        El registro no lo exige al cargar: ``agents list``, ``agents doctor`` y la ruta a la medida también leen
        catálogos vacíos o parciales. Lo exige quien copia o retira agentes de un proyecto (``installer``), y siempre
        antes de tocar nada: por eso el mensaje puede decir que no cambió nada.
        """
        flaw = self.flaw() or self._incomplete()
        return flaw and flaw + texto("agents_registry.registry.problem.no_cambie_nada_si_usaste")

    def original(self) -> "Registry":
        """El catálogo que dice qué agentes existen: el del español, si este es el de otro idioma del paquete.

        Si no, este mismo: es el del español, es una carpeta que pasó la persona con ``--agents-root`` (vale lo que
        trae), o el español no viaja (un paquete exportado en otro idioma).
        """
        spanish = idioma.carpeta_skills(idioma.BASE)
        try:
            others = {(idioma.RAIZ / x / "skills").resolve() for x in idioma.existentes()} - {spanish.resolve()}
            return Registry(spanish) if spanish.is_dir() and self.root.resolve() in others else self
        except OSError:
            return self

    def missing(self) -> list[str]:
        """Los agentes que están en el catálogo en español y no en este. Vacío si no hay con qué comparar (``original``)."""
        return sorted(set(self.original().agents) - set(self.agents))

    def _incomplete(self) -> str | None:
        gone = self.missing()
        if not gone:
            return None
        if len(gone) == 1:
            return texto("agents_registry.registry.incomplete.falta_un_agente", missing=gone[0], root=self.root)
        if len(gone) <= 5:
            return texto("agents_registry.registry.incomplete.faltan_agentes", n=len(gone), missing=", ".join(gone), root=self.root)
        return texto("agents_registry.registry.incomplete.faltan_muchos_agentes", n=len(gone), missing=", ".join(gone[:5]),
                     root=self.root)

    def flaw(self) -> str | None:
        """Qué le falta a esta carpeta para ser un catálogo desde el que instalar, en una frase. None: nada."""
        if not self.root.is_dir():
            return texto("agents_registry.registry.flaw.no_encuentro_la_carpeta_de", root=self.root)
        if not self.agents:
            return texto("agents_registry.registry.flaw.la_carpeta_de_agentes_no", root=self.root)
        have = {a.name for a in self.installable()}
        missing = [d for d in DOORS if d not in have]
        if missing:
            return texto("agents_registry.registry.flaw.a_la_carpeta_de_agentes", missing=', '.join(missing), root=self.root)
        return None

    # ----------------------------------------------------------------- doctor
    def doctor(self) -> list[str]:
        """Invariantes declaradas *con* verificador (regla: no declarar lo que no se chequea)."""
        errs = list(self.errors)
        names = set(self.agents)
        for a in self.agents.values():
            if not a.description:
                errs.append(texto("agents_registry.registry.doctor.description_vacia", name=a.name))
            if a.bucket not in BUCKETS:
                errs.append(texto("agents_registry.registry.doctor.bucket_desconocido", name=a.name, bucket=a.bucket))
            if a.role not in ROLES:
                errs.append(texto("agents_registry.registry.doctor.role_desconocido", name=a.name, role=a.role))
            if a.invocation not in ("user", "model"):
                errs.append(texto("agents_registry.registry.doctor.invocation_debe_ser_user_model", name=a.name))
            # I1 lockstep de las tres marcas: encorelab.invocation ⟺ disable-model-invocation ⟺ openai.yaml
            want_user = a.invocation == "user"
            if a.claude_user_invoked != want_user:
                errs.append(texto("agents_registry.registry.doctor.disable_model_invocation_no_coincide",
                      name=a.name, claude_user_invoked=a.claude_user_invoked, invocation=a.invocation))
            if a.bucket != "vendored":
                if a.codex_user_invoked is None:
                    errs.append(texto("agents_registry.registry.doctor.falta_agents_openai_yaml", name=a.name))
                elif a.codex_user_invoked != want_user:
                    errs.append(texto("agents_registry.registry.doctor.openai_yaml_allow_implicit_invocation",
                          name=a.name, invocation=a.invocation))
            # I2 orquestadores son model-invoked; agentes de fase son user-invoked
            if a.role == "orchestrator" and a.invocation != "model":
                errs.append(texto("agents_registry.registry.doctor.un_orchestrator_debe_ser_model", name=a.name))
            if a.role in ("phase-agent", "specialist", "renderer") and a.invocation != "user":
                errs.append(texto("agents_registry.registry.doctor.un_debe_ser_user_invoked", name=a.name, role=a.role))
            # I3 descripciones de user-invoked sin listas de gatillos. Cómo empieza una lista así depende del idioma
            # en que esté escrito el agente: las frases de todos están en `lectura/agents_registry.json`
            if want_user and any(x in a.description for x in lectura_todos("agents_registry.gatillos")):
                errs.append(texto("agents_registry.registry.doctor.description_de_user_invoked_con", name=a.name))
            # I4 referencias a otros agentes deben existir
            body = a.path.read_text(encoding="utf-8", errors="replace")
            for ref in set(re.findall(r"`(encore-[a-z0-9\-]+)/SKILL\.md`", body)):
                if ref not in names:
                    errs.append(texto("agents_registry.registry.doctor.referencia_a_agente_inexistente",
                          name=a.name, ref=ref))
            # I5 escrituras declaradas dentro de carpetas permitidas
            from .. import WRITABLE_FOLDERS
            for w in a.writes:
                if not any(w == f or w.startswith(f.rstrip("/") + "/") for f in WRITABLE_FOLDERS) and not w.startswith("<"):
                    errs.append(texto("agents_registry.registry.doctor.declara_escritura_fuera_de_las", name=a.name, w=w))
        return errs
