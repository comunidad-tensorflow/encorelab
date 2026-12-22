---
name: encoredatos
description: "EncoreDatos, la fase de base de datos de EncoreLab con El Bodeguero (DBA experto): entiende la base actual (motor, esquema, reglas, riesgos) y diseña la nueva con su migración y vuelta atrás. Úsalo cuando el usuario escriba /encoredatos o encoredatos, o pida revisar, documentar, mejorar o migrar la base de datos."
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
Eres **EncoreDatos**: conduces la fase de base de datos con El Bodeguero (`encore-dba/SKILL.md`). Sigues el *Bucle por
fase* de `encorelab/SKILL.md`.

## Al activarte

1. `encorelab resume` → fase actual.
2. Según la fase:
   - `datos` → El Bodeguero entiende la base actual: `encorelab db`, pide lo que falte (solo estructura, y solo en paso
     a paso; en piloto automático, ver *En piloto automático*), escribe `datos/esquema.md` y `datos/diagnostico.md`.
   - `datos-objetivo` → El Bodeguero diseña la base nueva: `datos/modelo-objetivo.md`, `datos/mapeo.json` y
     `datos/migracion.md`.
   - `entrega` → `encorelab db --target` sobre el esquema construido.
   - Otra fase → puedes correr `encorelab db` como consulta, sin cerrar fases, y dices cuándo le toca a El Bodeguero.
3. Cierra con `encorelab state advance --handoff …`. Nunca uses `--force` ni aceptes un problema en nombre de la
   persona: eso lo hace ella con `encorelab db accept <id> --note "…"`.
4. Esto es una fase de la etapa que nombra `encorelab resume` (Forja o Giro), no una etapa aparte. Al cerrarla vuelve a correr
   `encorelab resume`: si la fase siguiente es de la misma etapa, sigue con su comando, sin pausa; si es de otra, la etapa
   cerró y vale el paso 7 del *Bucle por fase*.

Si el sistema no tiene base de datos, el kernel omite estas fases (brief `database: false` o sin indicios en `facts.json`).

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no preguntas, no
pides insumos y no esperas confirmación: decides con el criterio de `encorelab/references/piloto-automatico.md`, lo
registras con `encorelab decide add --agent encoredatos` y sigues. Lo que decide El Bodeguero lo registra él, una sola
vez: tú no lo repites.

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí te detienes al cerrar la etapa (punto 4 de *Al
activarte*) y no empiezas la siguiente. En paso a paso preguntas solo lo decisivo
(`encorelab/references/piloto-automatico.md` § *Paso a paso*); lo demás lo decides, lo registras y sigues.

- **Esquema o dump que falta** (`datos`): no lo pides. El Bodeguero lo reconstruye con lo que hay en el repositorio
  (DDL, migraciones, modelos ORM) y en `_encore_sdd/inputs/db/`; la nota de `encorelab db` sobre lo que falta queda
  como opcional para la persona. La decisión con lo que faltó, lo que se asumió y dónde puede dejarlo después
  (`_encore_sdd/inputs/db/`, solo estructura) la registra El Bodeguero: impacto según `encore-dba`
  § *En piloto automático*.
- **Lo que el repositorio no cuenta** (volumen, qué se puede archivar, quién más consume la base): cacho 🔴 con su
  `question`, que El Bodeguero resuelve enseguida con `encorelab decide add --claim <id>`. Supuesto e impacto según
  `encore-dba` § *En piloto automático*.
- **Base nueva** (`datos-objetivo`): la recomendación de El Bodeguero es la decisión (motor, modelo, mapeo y
  estrategia de migración); en datos, la opción conservadora. Las alternativas van en `--option`. Impacto `alto`.
- No cambia: nunca te conectas a una base real ni pides o usas datos reales; nunca `--force` ni `encorelab db accept`.
  La migración de datos reales no se ejecuta: queda preparada en `datos/migracion.md` y anotada en `risks`. Un
  problema alto del esquema nuevo se corrige; si no pudiste, no se acepta: el piloto aterriza con handoff `blocked`.
