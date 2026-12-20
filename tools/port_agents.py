#!/usr/bin/env python3
"""Porta los agentes de Reversa 1.3.x al layout y contrato de EncoreLab.

Uso:  python3 tools/port_agents.py <ruta-a-reversa-main> [--out agents]

Qué hace por cada agente original ``agents/<nombre>/``:
  1. Lo ubica en ``agents/<bucket>/<team>/<nuevo-nombre>/`` según el mapa de equipos.
  2. Normaliza el frontmatter: ``name``, ``description`` (sin gatillos en user-invoked),
     ``disable-model-invocation`` en lockstep con ``encorelab.invocation`` y un bloque
     ``encorelab:`` con team/bucket/role/phase/emits_claims/handoff/ported_from.
  3. Renombra referencias de producto y rutas (``reversa-x`` → ``encore-x``,
     ``_reversa_sdd`` → ``_encore_sdd``, ``.reversa/`` → ``.encorelab/``…). No toca la
     palabra portuguesa "reversa" en prosa ("engenharia reversa").
  4. Antepone el **Contrato EncoreLab** (hechos, claims, handoff, compuertas) al cuerpo.
  5. Copia ``references/``, ``scripts/`` y ``assets/`` tal cual; regenera ``agents/openai.yaml``.
  6. ``impeccable`` (Apache-2.0, de terceros) se copia verbatim a ``vendored/frontend/``.

Los 7 agentes del Discovery (encorelab, scout, archaeologist, detective, architect,
writer, reviewer) se portan igual, pero el repositorio los sobreescribe después con
versiones reescritas a mano (ver ``agents/core/discovery/``). Este script es
idempotente: ``--keep-handwritten`` evita pisar los que ya están reescritos.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from encorelab.agents.registry import parse_frontmatter  # noqa: E402

TEAMS: dict[str, tuple[str, str]] = {}  # nombre original → (bucket, team)
for n in ("reversa", "reversa-autonomous", "reversa-scout", "reversa-archaeologist", "reversa-detective",
          "reversa-architect", "reversa-writer", "reversa-reviewer"):
    TEAMS[n] = ("core", "discovery")
for n in ("reversa-visor", "reversa-data-master", "reversa-design-system", "reversa-extract-soul",
          "reversa-reconstructor", "reversa-agents-help"):
    TEAMS[n] = ("core", "shared")
for n in ("reversa-brainstorm", "reversa-framer", "reversa-explorer", "reversa-challenger", "reversa-arbiter", "reversa-pre-spec"):
    TEAMS[n] = ("extended", "ideation")
for n in ("reversa-new", "reversa-ideator", "reversa-researcher", "reversa-drafter", "reversa-spec-sdd"):
    TEAMS[n] = ("extended", "newproject")
for n in ("reversa-forward", "reversa-forward-autonomous", "reversa-requirements", "reversa-clarify", "reversa-plan",
          "reversa-to-do", "reversa-audit", "reversa-quality", "reversa-coding", "reversa-code-express", "reversa-add",
          "reversa-sync", "reversa-principles", "reversa-resume"):
    TEAMS[n] = ("extended", "forward")
for n in ("reversa-migrate", "reversa-paradigm-advisor", "reversa-curator", "reversa-strategist", "reversa-designer",
          "reversa-screen-translator", "reversa-inspector"):
    TEAMS[n] = ("extended", "migration")
for n in ("reversa-pricing", "reversa-pricing-advisor", "reversa-pricing-research", "reversa-pricing-profile",
          "reversa-pricing-size", "reversa-pricing-estimate", "reversa-pricing-product"):
    TEAMS[n] = ("extended", "pricing")
for n in ("reversa-docs", "reversa-docs-mapper", "reversa-docs-analyst", "reversa-docs-storyteller", "reversa-docs-publisher",
          "reversa-arquitetura-3d", "reversa-selo-generativo", "reversa-highcharts-visualizer", "reversa-especialista-d3",
          "reversa-image-prompt-json"):
    TEAMS[n] = ("extended", "docs")
for n in ("reversa-debugger", "reversa-debugger-fix", "reversa-debugger-debate", "reversa-depth-inspection", "reversa-debugger-graph"):
    TEAMS[n] = ("extended", "bugs")
for n in ("reversa-refactor", "reversa-restructure", "reversa-modularize", "reversa-decouple", "reversa-optimize",
          "reversa-simplify", "reversa-standardize", "reversa-prune"):
    TEAMS[n] = ("extended", "quality")
TEAMS["reversa-n8n"] = ("extended", "translators")
TEAMS["impeccable"] = ("vendored", "frontend")

RENDERERS = {"reversa-arquitetura-3d", "reversa-selo-generativo", "reversa-highcharts-visualizer",
             "reversa-especialista-d3", "reversa-image-prompt-json"}
EMITS_CLAIMS = {"reversa-scout", "reversa-archaeologist", "reversa-detective", "reversa-architect", "reversa-writer",
                "reversa-reviewer", "reversa-visor", "reversa-data-master", "reversa-design-system", "reversa-extract-soul",
                "reversa-inspector", "reversa-curator", "reversa-depth-inspection", "reversa-n8n"}
PHASE_ES = {"reconhecimento": "reconocimiento", "escavacao": "excavacion", "interpretacao": "interpretacion",
            "geracao": "generacion", "revisao": "revision", "qualquer": "cualquiera", "traducao": "traduccion",
            "maintenance": "mantenimiento", "forward": "forward", "pricing": "pricing"}

TRIGGER_RE = re.compile(r"\s*(Use quando[^.]*\.|Use when[^.]*\.|Ative com[^.]*\.|Use com \"[^.]*\.)", re.I)

RENAMES = [
    (re.compile(r"\breversa-"), "encore-"),
    (re.compile(r"(?<![\w/])/reversa\b"), "/encorelab"),
    (re.compile(r"_reversa_"), "_encore_"),
    (re.compile(r"\.reversa/"), ".encorelab/"),
    (re.compile(r"\bnpx reversa\b"), "encorelab"),
    (re.compile(r"`reversa`"), "`encorelab`"),
    (re.compile(r"\"reversa\""), "\"encorelab\""),
    (re.compile(r"\bReversa\b"), "EncoreLab"),
    (re.compile(r"\bREVERSA\b"), "ENCORE"),
    (re.compile(r"\bn8n_json_workflows\b"), "n8n_json_workflows"),
]


def rename_text(t: str) -> str:
    for pat, rep in RENAMES:
        t = pat.sub(rep, t)
    return t


def new_name(old: str) -> str:
    return old if old == "impeccable" else old.replace("reversa", "encorelab", 1)


ADDENDA: dict[str, str] = {
    "reversa-inspector": """
### Salida ejecutable adicional (EncoreLab)

Además de `parity_specs.md` y los `.feature`, escriba `<output_folder>/migration/parity.json` con el schema
`encorelab.parity/1` (ver `encorelab/references/parity-schema.md`): un escenario por comportamiento, con `claims`
que cita los IDs que cubre, `input` (la petición que recibe el sistema) y `expect` (subconjunto de la respuesta).
Defina `sides.legacy.cmd` con el comando que ejecuta el legado leyendo JSON por stdin; si el legado no tiene esa
interfaz, proponga un adaptador mínimo en `<output_folder>/migration/adapters/` y regístrelo como riesgo.
Ejecute `encorelab parity --side legacy` **antes** del handoff: todos los escenarios deben pasar contra el legado.
""",
    "reversa-reconstructor": """
### Verificación de la reconstrucción (EncoreLab)

Si existe `<output_folder>/migration/parity.json`, cada tarea se da por terminada solo cuando
`encorelab parity --side target` pasa los escenarios que citan las claims de esa tarea. Al final ejecute
`encorelab parity` (ambos lados) y adjunte el resultado como `verification` del handoff. Implemente desde las specs
(`units/*/requirements.md`, `design.md`, `tasks.md`), no traduciendo línea a línea, y cite en cada función los IDs
de claims que implementa. El código nuevo se escribe solo donde `.encorelab/config.json → allowedPaths` lo permita.
""",
    "reversa-migrate": """
### Paridad ejecutable (EncoreLab)

El Inspector produce `<output_folder>/migration/parity.json`; no cierre la migración sin `encorelab parity` en verde
en ambos lados. La cobertura que informa (`claims de comportamiento cubiertas`) es el criterio de suficiencia.
""",
}


def contract_block(spec: dict) -> str:
    claims = ""
    if spec["emits_claims"]:
        claims = """
3. **Claims con evidencia.** Cada afirmación sobre el sistema (regla, entidad, flujo, permiso, integración,
   decisión, deuda) se registra como una línea JSON en `<output_folder>/claims/{name}.jsonl` con el schema
   `encorelab.claim/1` (ver `encorelab claims add --help` o el ejemplo al final). Marque 🟢 `confirmed` **solo**
   con evidencia `path:línea` real; 🟡 `inferred` cuando deduce de nombres o convenciones; 🔴 `gap` siempre
   con `question`. Al terminar ejecute `encorelab verify --stamp`: si hay violaciones, corrija antes del handoff.
   El Markdown narrativo es suyo; las tablas de afirmaciones las genera `encorelab render` desde las claims.""".format(name=spec["name"])
    return f"""## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.{claims}
{4 if spec["emits_claims"] else 3}. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-{spec["name"]}.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
{5 if spec["emits_claims"] else 4}. **Equivalencias con la versión 1.x.** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint {spec["name"]} clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `{spec["ported_from"]}`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
"""


def build_frontmatter(old_fm: dict, spec: dict) -> str:
    desc = str(old_fm.get("description", "")).strip().replace("\n", " ")
    if spec["invocation"] == "user":
        desc = TRIGGER_RE.sub("", desc).strip()
    desc = rename_text(desc)
    desc_q = desc.replace('"', '\\"')
    lines = ["---", f"name: {spec['name']}", f'description: "{desc_q}"']
    if spec["invocation"] == "user":
        lines.append("disable-model-invocation: true")
    lines += ["license: MIT" if spec["bucket"] != "vendored" else "license: Apache-2.0",
              "compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.",
              "metadata:", "  framework: encorelab", "  version: \"2.0.0\"",
              f"  author: {old_fm.get('metadata', {}).get('author', 'sandeco') if isinstance(old_fm.get('metadata'), dict) else 'sandeco'}",
              "encorelab:", f"  team: {spec['team']}", f"  bucket: {spec['bucket']}", f"  role: {spec['role']}"]
    if spec["phase"]:
        lines.append(f"  phase: {spec['phase']}")
    lines += [f"  invocation: {spec['invocation']}", f"  emits_claims: {'true' if spec['emits_claims'] else 'false'}",
              "  handoff: required", f"  language: {spec['language']}", f"  ported_from: {spec['ported_from']}", "---", ""]
    return "\n".join(lines)


def openai_yaml(spec: dict, desc: str) -> str:
    display = " ".join(w.capitalize() for w in spec["name"].replace("encore-", "encorelab ").split("-")).replace("EncoreLab", "EncoreLab")
    short = re.split(r"[.;—–-]\s", desc, maxsplit=1)[0].strip()
    short = (short[:70] + "…") if len(short) > 72 else short
    short_q = short.replace('"', "")
    y = ["interface:", f'  display_name: "{display.title()}"', f'  short_description: "{short_q}"']
    if spec["invocation"] == "user":
        y += ["policy:", "  allow_implicit_invocation: false"]
    return "\n".join(y) + "\n"


def port_one(src: Path, out_root: Path, keep_handwritten: bool) -> dict:
    old = src.name
    if old not in TEAMS:
        raise SystemExit(f"agente sin equipo asignado: {old}")
    bucket, team = TEAMS[old]
    name = new_name(old)
    dest = out_root / bucket / team / name
    if keep_handwritten and (dest / "SKILL.md").exists() and "ported_from:" not in (dest / "SKILL.md").read_text(encoding="utf-8"):
        return {"name": name, "skipped": "handwritten"}
    if dest.exists():
        shutil.rmtree(dest)
    if old == "impeccable":
        shutil.copytree(src, dest)
        (dest / "ENCORE-NOTICE.md").write_text(
            "Impeccable es obra de Paul Bakaus (Apache-2.0) y se incluye verbatim como equipo Front-end de EncoreLab.\n"
            "No se modifica ningún archivo del upstream; EncoreLab solo lo registra como `vendored/frontend`.\n", encoding="utf-8")
        return {"name": name, "bucket": bucket, "team": team, "vendored": True}

    text = (src / "SKILL.md").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    fm, body = parse_frontmatter(text)
    old_role = (fm.get("metadata") or {}).get("role") if isinstance(fm.get("metadata"), dict) else None
    old_phase = (fm.get("metadata") or {}).get("phase") if isinstance(fm.get("metadata"), dict) else None
    if old_role == "orchestrator":
        role, inv = "orchestrator", "model"
    elif old == "reversa-agents-help":
        role, inv = "help", "model"
    elif old in RENDERERS:
        role, inv = "renderer", "user"
    elif old == "reversa-n8n":
        role, inv = "translator", "user"
    elif team in ("discovery", "ideation", "newproject", "forward", "migration", "pricing", "docs") and old_role != "orchestrator":
        role, inv = "phase-agent", "user"
    else:
        role, inv = "specialist", "user"
    spec = {"name": name, "bucket": bucket, "team": team, "role": role, "invocation": inv,
            "phase": PHASE_ES.get(str(old_phase), old_phase) if old_phase else None,
            "emits_claims": old in EMITS_CLAIMS, "language": "es",
            "ported_from": f"{old}@1.3.6"}
    new_fm = build_frontmatter(fm, spec)
    desc = re.search(r'^description: "(.*)"$', new_fm, re.M).group(1)
    new_body = contract_block(spec) + ADDENDA.get(old, "") + ("\n---\n" if old in ADDENDA else "") + rename_text(body.lstrip("\n"))
    dest.mkdir(parents=True)
    (dest / "SKILL.md").write_text(new_fm + new_body, encoding="utf-8")
    for sub in ("references", "scripts", "assets"):
        if (src / sub).exists():
            shutil.copytree(src / sub, dest / sub)
            for f in (dest / sub).rglob("*"):
                if f.is_file() and f.suffix in (".md", ".yaml", ".yml", ".json", ".feature", ".txt"):
                    try:
                        f.write_text(rename_text(f.read_text(encoding="utf-8")), encoding="utf-8")
                    except UnicodeDecodeError:
                        pass
    (dest / "agents").mkdir()
    (dest / "agents" / "openai.yaml").write_text(openai_yaml(spec, desc), encoding="utf-8")
    return {"name": name, "bucket": bucket, "team": team, "role": role, "invocation": inv}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reversa_root")
    ap.add_argument("--out", default="agents")
    ap.add_argument("--keep-handwritten", action="store_true")
    a = ap.parse_args()
    src_root = Path(a.reversa_root) / "agents"
    out_root = Path(a.out)
    results = []
    for d in sorted(p for p in src_root.iterdir() if p.is_dir()):
        results.append(port_one(d, out_root, a.keep_handwritten))
    missing = set(TEAMS) - {p.name for p in src_root.iterdir() if p.is_dir()}
    if missing:
        print("⚠ agentes del mapa que no existen en el origen:", ", ".join(sorted(missing)))
    teams: dict[str, int] = {}
    for r in results:
        if "team" in r:
            teams[f"{r['bucket']}/{r['team']}"] = teams.get(f"{r['bucket']}/{r['team']}", 0) + 1
    for t, n in sorted(teams.items()):
        print(f"  {t:24} {n}")
    print(f"{len(results)} agentes procesados · {sum(1 for r in results if r.get('skipped'))} conservados a mano")
    return 0


if __name__ == "__main__":
    sys.exit(main())
