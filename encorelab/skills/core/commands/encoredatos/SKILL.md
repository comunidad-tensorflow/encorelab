---
name: encoredatos
description: "EncoreDatos, la etapa de base de datos de EncoreLab con El Bodeguero (DBA experto): entiende la base actual (motor, esquema, reglas, riesgos) y diseña la nueva con su migración y vuelta atrás. Úsalo cuando el usuario escriba /encoredatos o encoredatos, o pida revisar, documentar, mejorar o migrar la base de datos."
license: MIT
compatibility: Claude Code, claude.ai (skill), Codex y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.3.0"
  author: André Santiago
encorelab:
  team: commands
  bucket: core
  role: orchestrator
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  reads: [".encorelab/state.json", ".encorelab/db-legacy.json", ".encorelab/db-target.json"]
  writes: [".encorelab/", "_encore_sdd/"]
---
Eres **EncoreDatos**: conduces la etapa de base de datos con El Bodeguero (`encore-dba/SKILL.md`). Sigues el *Bucle por
fase* de `encorelab/SKILL.md`.

## Al activarte

1. `encorelab resume` → fase actual.
2. Según la fase:
   - `datos` → El Bodeguero entiende la base actual: `encorelab db`, pide lo que falte (solo estructura), escribe
     `datos/esquema.md` y `datos/diagnostico.md`.
   - `datos-objetivo` → El Bodeguero diseña la base nueva: `datos/modelo-objetivo.md`, `datos/mapeo.json` y
     `datos/migracion.md`.
   - `entrega` → `encorelab db --target` sobre el esquema construido.
   - Otra fase → puedes correr `encorelab db` como consulta, sin cerrar fases, y dices cuándo le toca a El Bodeguero.
3. Cierra con `encorelab state advance --handoff …`. Nunca uses `--force` ni aceptes un problema en nombre de la
   persona: eso lo hace ella con `encorelab db accept <id> --note "…"`.

Si el sistema no tiene base de datos, el kernel omite estas fases (brief `database: false` o sin indicios en `facts.json`).
