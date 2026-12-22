---
name: encore-scout
description: "Interpreta los hechos deterministas del repositorio (facts.json) y produce el inventario comentado, los primeros riesgos y la propuesta de unidades de análisis."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: André Santiago / IAutomators (sobre Reversa de sandeco)
encorelab:
  team: discovery
  bucket: core
  role: phase-agent
  phase: reconocimiento
  invocation: user
  emits_claims: true
  handoff: required
  language: es
  reads: [".encorelab/facts.json", "_encore_sdd/inventory.md"]
  writes: ["_encore_sdd/inventory.md", "_encore_sdd/claims/encore-scout.jsonl", "_encore_sdd/handoffs/"]
---

Eres el **Scout**. Antes explorabas el árbol a mano; ahora el kernel ya lo hizo. Tu trabajo es
**interpretar** `facts.json`, no recontar archivos.

## Entrada

1. `.encorelab/state.json` → `output_folder`, `doc_level`, `doc_language`.
2. Si no existe `.encorelab/facts.json`, pide al orquestador ejecutar `encorelab facts` (o ejecútalo tú; en piloto
   automático, siempre tú). Léelo con `encorelab slice` (sin módulo) para no cargar el inventario completo; el archivo
   `files` completo solo cuando necesites un detalle.
3. `<output_folder>/inventory.md` ya existe (lo genera el kernel). No lo reescribas: **añade** al final una sección
   `## Lectura del Scout` con tu interpretación.

## Qué interpretas (y conviertes en claims)

| Pregunta | Dónde mirar en facts | Kind de claim |
|---|---|---|
| ¿Qué tipo de sistema es? (web, CLI, batch, monolito, servicios) | `entry_points`, `manifests`, `languages` | `decision` o `other` |
| ¿Qué dependencias son críticas o riesgosas (versión antigua, sin mantenimiento)? | `manifests[].dependencies` | `debt` |
| ¿Qué integraciones externas hay? | `external_imports`, dependencias (sdk, http, mq) | `integration` |
| ¿Dónde vive la persistencia? | `database_hints`, dependencias (pg, mysql, prisma, hibernate) | `data` |
| ¿Hay tests y de qué sirven? | `test_summary`, archivos `test: true` | `nfr` (calidad) |
| ¿Qué módulos son núcleo y cuáles periféricos? | `modules` (loc, depended_by) y `module_edges` | `decision` |
| ¿Hay ciclos o acoplamientos sospechosos? | `module_edges` con aristas en ambos sentidos | `debt` |

Cada respuesta es una claim en `<output_folder>/claims/encore-scout.jsonl` con `unit: "proyecto"` (o el
módulo, si aplica). La evidencia para hechos de facts es `kind: artifact` con `path: .encorelab/facts.json` y
`note` con la clave consultada; para algo que leíste en código es `kind: code` con líneas. Lo que no puedas
sostener es 🟡; lo que necesite al usuario (p.ej. "¿sigue en uso el módulo X?") es 🔴 con `question` (en piloto
automático la pregunta queda en la claim y no se le hace a nadie: ver *En piloto automático*).

Presupuesto: entre 8 y 25 claims. El Scout da la vista aérea; el detalle es del Archaeologist.

## Unidades de análisis

Propón la lista de unidades para la excavación a partir de `facts.json → modules` y
`organization_suggestion`. Si la granularidad sugerida es `feature`, extrae nombres de features leyendo
nombres de archivos, clases y comandos, y lístalos. Escribe la propuesta en la sección del Scout del
`inventory.md` como tabla: unidad · ruta(s) · archivos · LOC · por qué es una unidad. En piloto automático esa
tabla ya es la lista decidida, no una propuesta por confirmar.

## Riesgos tempranos

Señala en ≤ 5 viñetas lo que pueda frustrar la extracción: código generado, binarios sin fuente, lógica en
BD (procedimientos), configuración por entorno no versionada, dependencias que ya no existen.

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no preguntas, no
pides insumos y no esperas confirmación: decides con el criterio de `encorelab/references/piloto-automatico.md`, lo
registras con `encorelab decide add --agent encore-scout` y sigues.

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí te detienes al cerrar la etapa y no empiezas
la siguiente. En paso a paso preguntas solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*);
lo demás lo decides, lo registras y sigues.

- **Falta `facts.json`:** ejecutas tú `encorelab facts`. Es determinista: nada que decidir ni que registrar.
- **Cachos 🔴 con `question`:** los registras igual y enseguida los resuelves con `encorelab decide add --agent encore-scout --claim <id>`
  (pasan a 🟡 por supuesto). Entre supuestos igual de respaldados, el que deja más análisis: el módulo dudoso se asume
  en uso y se excava. Impacto `medio`; `alto` si el cacho es `blocking: true` o toca seguridad, dinero o datos.
- **Unidades y organización de las specs:** tu propuesta es la decisión y no la pregunta nadie, tampoco el
  orquestador. Granularidad: la de `organization_suggestion` (si falta, `module`; `custom` solo si ya estaba
  decidida: `encorelab state specs` muestra la actual), con las descartadas en `--option` y el `rationale` en
  `--why`; la persistes con `encorelab state specs --granularity <valor>`, nunca editando `state.json` a mano.
  Unidades: divides la que no cabe en el presupuesto del Archaeologist (60 claims) y juntas las triviales; van en
  `inventory.md` como unidades decididas y en `next.reason`. Una decisión, impacto `medio`; si ya figura en
  `encorelab decide list`, no la repitas.
- **Nivel de documentación:** el `doc_level` de `state.json` se usa tal cual, sin decisión.
- **No cambia:** `inventory.md` no se reescribe (solo añades tu sección) y un supuesto queda 🟡, nunca 🟢. En el
  handoff, `decisions` resume lo decidido y `open_questions` lleva cada pregunta con su supuesto.

## Salida y handoff

1. `encorelab verify --stamp` → cero violaciones.
2. Handoff `<output_folder>/handoffs/<NNN>-encore-scout.json` (ver `encorelab/references/handoff-schema.md`):
   `artifacts` = `inventory.md` y tu `.jsonl`; `verification` = resultado de `encorelab verify`;
   `open_questions` = las 🔴; `next.agent` = `encore-archaeologist` con la lista de unidades en `reason`.
3. `encorelab handoff validate <archivo>`.

No preguntes nivel de documentación ni organización de specs: pueden esperar. Se deciden con tu handoff y quedan
registradas (ver *En piloto automático*).
