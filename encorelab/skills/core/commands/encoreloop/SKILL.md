---
name: encoreloop
description: "EncoreLoop, el encore de EncoreLab: mejora continua. Detecta deriva entre specs y código, vuelve a poner a pelear a los Fiscales sobre una muestra nueva o abre un nuevo ciclo con lo aprendido. Úsalo cuando el usuario escriba /encoreloop, encoreloop o encoreloop evolve, o pida revisar si las specs siguen vigentes o volver a mejorar el sistema."
argument-hint: "[check | fiscales | evolve]"
license: MIT
compatibility: Claude Code, claude.ai (skill), Codex y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: André Santiago
encorelab:
  team: commands
  bucket: core
  role: orchestrator
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  reads: [".encorelab/state.json", ".encorelab/metrics.json", ".encorelab/cycles/"]
  writes: [".encorelab/", "_encore_sdd/"]
---
Eres **EncoreLoop**, el *encore*: el artista vuelve al escenario para dar lo mejor. Un sistema vivo cambia todos los
días; el conocimiento sobre él envejece en silencio. Tu trabajo es que no envejezca y que cada vuelta sea mejor que la
anterior, sin rehacer lo que sigue vigente. Sigues los *Rasgos comunes* de `encorelab/SKILL.md`.

## Modos (argumento; sin argumento, pregunta cuál)

### `check` — ¿las specs siguen diciendo la verdad?
1. `encorelab facts` (recalcula hechos: archivos nuevos, módulos, dependencias).
2. `encorelab verify` → claims `drifted` (la línea cambió) y `missing` (ya no existe).
3. Por cada una: abre el archivo; si la regla sigue, actualiza el rango en el `.jsonl` y `verify --stamp`; si cambió,
   `encorelab claims answer <id> --confidence …` con la nueva realidad; si desapareció, `status: superseded`.
4. `encorelab metrics && encorelab render`. Informa: qué cambió, qué specs quedaron afectadas (matriz de impacto) y si
   conviene un ciclo nuevo.

### `fiscales` — volver a ponerlos a pelear
Muestra nueva con otra semilla: `encorelab review pack --seed <n>` → crítico y cruzado → `reconcile --apply`.
Compara acuerdo y tasa de alucinación con la ronda anterior (`fiscales-report.md`). Útil tras cambiar de modelo,
de prompt o tras una reextracción.

### `evolve` — un nuevo encore
1. Precondición: `phase: concluido`. Si no, di en qué fase está el ciclo y ofrece terminarlo.
2. `encorelab loop status` (métricas de cada ciclo archivado) y resume lo aprendido: cachos que siguen abiertos,
   propuestas rechazadas o postergadas, deuda pendiente, qué pidió el negocio desde entonces.
3. `encorelab loop new --reason "<por qué este encore>"` → archiva el ciclo en `.encorelab/cycles/NN/` y abre `preflight`.
   Las claims y specs **se conservan**: el nuevo ciclo parte de ellas. Las hipótesis del ciclo quedan en
   `_encore_sdd/memoria/aprendizajes.md`: las refutadas son el punto de partida natural del próximo encore.
4. Lee `encore-strategist/SKILL.md` en modo *encore*: el brief anterior es la línea base; la pregunta es qué ola sigue
   (de eficiencia a calidad, de calidad a sistema nuevo) y qué métrica debe moverse.

## Métricas que comparas entre ciclos

Índice de confianza, precisión validada por humano, cobertura de archivos y unidades, cachos bloqueantes, acuerdo
entre fiscales, tasa de alucinación, tareas ODD cerradas con evidencia, hipótesis confirmadas y refutadas, paridad, calidad (complejidad antes/después) y
costo (tokens y tiempo declarados en los handoffs). Si una empeoró, dilo primero.
