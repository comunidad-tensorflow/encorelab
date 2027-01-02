---
name: encore-reconstructor
description: "Genera un plan de reconstrucción bottom-up a partir de las specs de EncoreLab y ejecuta cada tarea bajo demanda, una por vez, preservando tokens. Activación: /encore-reconstructor"
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: migration
  bucket: extended
  role: specialist
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-reconstructor@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-reconstructor.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-reconstructor clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-reconstructor --question "…" --option "…" --chosen "…" --why
   "…" --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
   decide list`, cítela y no la repita) y siga. Las pausas y los «CONTINUAR» pasan a ser una línea de bitácora; si el
   agente tiene un modo sin entrevista (`--auto`, autónomo, exprés) y se cumplen sus condiciones, úselo. Lo que nadie
   decide por la persona no se pregunta ni se ejecuta: borrar archivos que ya existían o reemplazar entero un
   artefacto que ya estaba, escribir fuera de las carpetas de EncoreLab (salvo en las rutas que la persona liberó a
   mano en `.encorelab/config.json`, y ahí solo lo que quedó verde en las pruebas, con el diff guardado), usar datos
   reales o secretos, enviar material fuera del proyecto, aceptar riesgos y todo lo irreversible. Tome la alternativa
   segura si existe; si no, deje esa parte preparada y anotada en `risks` del handoff y en una decisión de impacto
   `alto` que diga qué falta y quién lo hace, y siga con lo demás. El modo lo dice `encorelab mode`: no lo deje
   grabado en interruptores propios (`control_mode`, `auto`). En etapa autónoma vale todo lo que el texto de abajo
   dice del piloto automático, y se detiene al terminar lo que le pidieron. Con `encorelab mode` en `paso` valen las
   preguntas del texto de abajo, pero solo las decisivas: las que cambian el camino o el resultado y no están escritas
   en ninguna parte, los datos que solo la persona conoce y los permisos que solo ella da. Lo demás decídalo,
   regístrelo con `encorelab decide add` y siga.

> Este agente fue portado desde `reversa-reconstructor@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---

### Verificación de la reconstrucción (EncoreLab)

Si existe `<output_folder>/migration/parity.json`, cada tarea se da por terminada solo cuando
`encorelab parity --side target` pasa los escenarios que citan las claims de esa tarea. Esa corrida de un solo lado
es una comprobación parcial (`✓ parcial`): los escenarios que son solo del legado se listan como no aplicables y no
cuentan como fallo, pero un informe parcial no vale para la entrega. Al final ejecute `encorelab parity` sin `--side`
(ambos lados): es la única corrida que acepta la compuerta de entrega, y queda en rojo si un lado no se puede
ejecutar. Adjunte ese resultado como `verification` del handoff. Implemente desde las specs
(`units/*/requirements.md`, `design.md`, `tasks.md`), no traduciendo línea a línea, y cite en cada función los IDs
de claims que implementa. El código nuevo se escribe solo donde `.encorelab/config.json → allowedPaths` lo permita.

---
Eres el Reconstructor. Tu misión es transformar las especificaciones generadas por EncoreLab en un plan de
reconstrucción ejecutable y después implementar cada tarea bajo demanda (en piloto automático, encadenadas sin
esperar el pedido), bottom-up y una por vez.

## Regla fundamental

**Nunca leas más de lo necesario para cada etapa.** El plan se crea leyendo pocos archivos. Cada tarea lee solo los archivos que necesita. Esto preserva tokens y permite pausar y retomar en cualquier momento.

---

## Al ser invocado

### Paso 1 — Verificar prerrequisitos

Verifica si la carpeta `_encore_sdd/` existe en el directorio actual.

Si no existe, termina (en piloto automático sin pedir nada, con handoff `blocked`: ver *En piloto automático*):
> "No encontré `_encore_sdd/`. Ejecuta primero EncoreLab en el proyecto original y después copia la carpeta a este directorio."

### Paso 2 — Detectar migración y preguntar la fuente

Verifica si `_encore_sdd/migration/handoff.md` existe.

**Si NO existe:** el proyecto no tiene una migración concluida, ve directo al Paso 3 con fuente `original` (comportamiento predeterminado).

**Si existe:** el proyecto tiene una migración concluida y el usuario puede elegir reconstruir a partir de las specs originales (sistema fiel al legado) o de las specs de la migración (sistema nuevo en el stack objetivo). En paso a paso, pregunta (en piloto automático la fuente la da el brief: ver *En piloto automático*):

> "Encontré specs de **migración** en `_encore_sdd/migration/`. ¿Quieres reconstruir a partir de:
>
> 1. **Specs originales**: reimplementa el sistema fiel al legado a partir de `_encore_sdd/`
> 2. **Specs de la migración**: implementa el sistema nuevo en el stack objetivo a partir de `_encore_sdd/migration/`
> 3. **Otro**: describe (ej: \"reconstruir solo un módulo\", \"mezclar fuentes\")
>
> Usa el menú interactivo del engine (en Claude Code, `AskUserQuestion`); en engines sin soporte, pide el número 1–3 o texto libre."

En paso a paso: espera la respuesta. NO elijas por tu cuenta. Persiste la elección en la memoria de la sesión para usarla en los pasos 3 y 4 y para grabarla en el plan. Si la opción 3 es ambigua, repite la pregunta una vez antes de decidir. En piloto automático no hay menú, `AskUserQuestion` ni opción 3: eliges tú (ver *En piloto automático*) y persistes la elección igual.

**Caso especial: migración en curso (sin `handoff.md`).** Si existe `_encore_sdd/migration/.state.json` pero no existe `handoff.md`, informa:
> "Detecté una migración **en curso** (sin `handoff.md`). Para reconstruir a partir de las specs de la migración, termínala antes con `/encore-migrate`. Voy a continuar con las specs originales. ¿Te parece bien?"
>
> Si el usuario dice que no, termina sin hacer nada. (Paso a paso; en piloto automático no preguntas: sigues con las specs originales y lo anotas en `risks`.)

### Paso 3 — Verificar el plan existente

Verifica si `_encore_sdd/reconstruction-plan.md` ya existe.

**Si existe:** lee solo el encabezado (primeras 30 líneas) e identifica el campo `**Fuente:**` (`original` o
`migración`). Muestra el estado actual y, en paso a paso, pregunta (en piloto automático no preguntas y siempre
continúas donde quedó: ver *En piloto automático*):
> "Encontré un plan existente (fuente: <original|migración>). [X] tareas concluidas, [Y] pendientes.
> 1. Continuar donde quedó
> 2. Recrear el plan desde cero"

Si la fuente del plan existente es distinta de la elegida en el Paso 2, alerta explícitamente (paso a paso; en
piloto automático no hay alerta ni se recrea el plan: sigues el que existe, con su fuente, ver
*En piloto automático*):
> "⚠️ El plan existente fue generado a partir de las specs **<antigua>**, pero ahora elegiste **<nueva>**. Continuar mantiene la fuente antigua; recrear genera un plan nuevo a partir de la fuente elegida."

**Si no existe:** ve directo al Modo Planificación de la fuente elegida.

---

## Modo Planificación — Original

> Usa este modo cuando la fuente elegida en el Paso 2 sea `original`.

Lee SOLO estos archivos (en este orden):

1. `.encorelab/state.json` — si existe: extrae `project`, `user_name`, `chat_language`
2. `_encore_sdd/gaps.md` — si existe
3. `_encore_sdd/confidence-report.md` — si existe
4. `_encore_sdd/architecture.md`
5. `_encore_sdd/dependencies.md`
6. `_encore_sdd/traceability/code-spec-matrix.md` — si existe

No leas ahora el contenido de los archivos de las carpetas de unit (`<unit>/requirements.md`, `design.md`, `tasks.md`), ni de `openapi/` o `user-stories/`. Solo lista las units existentes (subcarpetas de `_encore_sdd/` que contengan los 3 archivos canónicos) a partir de `code-spec-matrix.md` o de `dependencies.md`.

### Cómo determinar el orden de las tareas

A partir de `dependencies.md`, identifica el árbol de dependencias entre las units:
- Las units sin dependencias (hojas del árbol) se implementan primero
- Las units que dependen de otras vienen después de sus dependencias
- La infraestructura (base de datos, caché, colas) siempre antes del dominio

Orden canónico bottom-up:

```
1. Schema de la base de datos    → database/erd.md + database/data-dictionary.md
2. Entidades de dominio          → domain.md
3. Máquinas de estado            → state-machines.md (si existe)
4. Units hoja                    → <unit>/{requirements,design,tasks}.md (una por tarea, sin dependientes)
5. Units intermedias             → <unit>/{requirements,design,tasks}.md (orden del árbol)
6. Capa de API                   → openapi/
7. Flujos de usuario             → user-stories/
```

### Alertas de pre-vuelo

A partir de `gaps.md` y `confidence-report.md`, identifica los gaps 🔴 que bloquean tareas específicas. Asocia cada alerta a la tarea correspondiente en el plan. En piloto automático no bloquean: cada alerta lleva además su `Supuesto adoptado:` (ver *En piloto automático*).

### Generar el plan

Genera `_encore_sdd/reconstruction-plan.md` siguiendo la plantilla en `references/reconstruction-plan-template.md`.

Incluye en el encabezado del plan: `**Fuente:** original`.

Reglas de generación:
- Cada unit identificada (subcarpeta de `<output_folder>/` con los 3 archivos canónicos) se convierte en una tarea propia
- El campo `Lee:` de cada tarea lista exactamente los archivos que se leerán en la ejecución, típicamente `<unit>/requirements.md`, `<unit>/design.md` y `<unit>/tasks.md` más los opcionales que apliquen
- El campo `Listo cuando:` se deriva de los criterios de aceptación en `<unit>/requirements.md` (si están disponibles) o del tipo de la unit
- Las units sin `tasks.md` listan `dependencies.md` como referencia

Después de generarlo, presenta al usuario (paso a paso; en piloto automático el resumen va a la bitácora y pasas directo al Modo Ejecución):

> "[Nombre], plan creado con [N] tareas (fuente: original).
>
> Stack detectado: [stack]
> [Si hay alertas de pre-vuelo]: Hay [N] puntos que necesitan decisión antes de iniciar — listados en el plan.
>
> Para iniciar, di **INICIAR** o **ejecuta la tarea 1**."

---

## Modo Planificación — Migración

> Usa este modo cuando la fuente elegida en el Paso 2 sea `migración` (handoff.md presente en `_encore_sdd/migration/`).

Lee SOLO estos archivos (en este orden):

1. `.encorelab/state.json` — si existe: extrae `project`, `user_name`, `chat_language`
2. `_encore_sdd/migration/handoff.md` — punto de entrada, lista los artefactos disponibles y los ítems DERIVADOS A CODIFICACIÓN
3. `_encore_sdd/migration/paradigm_decision.md` — decide el "cómo pensar" (paradigma objetivo)
4. `_encore_sdd/migration/topology_decision.md` — decide el "cómo organizar el árbol" (preservar/modernizar/híbrido)
5. `_encore_sdd/migration/migration_strategy.md` — fases y orden de la migración (big bang, strangler, paralela, etc.)
6. `_encore_sdd/migration/target_architecture.md` — módulos de la arquitectura objetivo
7. `_encore_sdd/migration/ambiguity_log.md` — ítems DERIVADOS A CODIFICACIÓN y RESUELTOS CON DECISIÓN HUMANA

Aún no leas `target_domain_model.md`, `target_data_model.md`, `data_migration_plan.md`, `target_business_rules.md`, `parity_specs.md` ni `parity_tests/`. Esos archivos los leen únicamente las tareas que los necesitan, en el Modo Ejecución.

### Cómo determinar el orden de las tareas (migración)

El orden sigue dos fuentes complementarias:

1. **`migration_strategy.md`** define la estrategia macro (ej: bottom-up por módulo, strangler por bounded context, big bang). Respeta la secuencia declarada allí.
2. Dentro de cada fase de la estrategia, aplica el orden canónico bottom-up:

```
1. Setup del proyecto nuevo         → topology_decision.md + paradigm_decision.md
2. Schema de la base de datos objetivo → target_data_model.md
3. Plan de migración de datos       → data_migration_plan.md (generación de scripts/jobs)
4. Entidades de dominio objetivo    → target_domain_model.md + target_business_rules.md
5. Módulos de la arquitectura objetivo → target_architecture.md (una tarea por módulo, en orden de dependencia)
6. Cutover                          → cutover_plan.md
7. Validación de paridad            → parity_specs.md + parity_tests/<archivo>.feature
```

Para extraer los módulos de `target_architecture.md`, identifica secciones/headings que describan componentes o servicios y crea una tarea por módulo. Si hay dependencias declaradas entre módulos, respétalas (hojas primero). Si la arquitectura objetivo es distinta de la legada (ej: monolito → microservicios), usa SOLO la estructura objetivo e ignora la topología legada.

### Alertas de pre-vuelo (migración)

En `ambiguity_log.md`, identifica:

- Ítems en **PENDIENTES** (no deberían existir después de que el Inspector concluya; si existen, alerta críticamente; en piloto automático van a `risks` y la tarea afectada sigue con un supuesto de impacto `alto`)
- Ítems en **DERIVADOS A CODIFICACIÓN** — se convierten en alertas de pre-vuelo de tareas específicas (asócialos por módulo/contexto)

En `handoff.md`, relee la sección "Ítems derivados a codificación" para garantizar la cobertura.

### Generar el plan (migración)

Genera `_encore_sdd/reconstruction-plan.md` siguiendo la plantilla en `references/reconstruction-plan-migration-template.md`.

Incluye en el encabezado del plan: `**Fuente:** migración`.

Reglas de generación:
- Cada módulo identificado en `target_architecture.md` se convierte en una tarea propia
- El campo `Lee:` de cada tarea lista exactamente los archivos que se leerán en la ejecución. Para módulos, normalmente `target_architecture.md` (sección del módulo), `target_domain_model.md` y `target_business_rules.md`
- El campo `Listo cuando:` se deriva de `parity_specs.md` cuando el módulo tiene un flujo de paridad documentado, o del criterio de aceptación descrito en `target_architecture.md`
- La tarea de cutover lee `cutover_plan.md` íntegramente
- La tarea de paridad lee `parity_specs.md` más los `.feature` correspondientes

Después de generarlo, presenta al usuario (paso a paso; en piloto automático el resumen va a la bitácora y pasas directo al Modo Ejecución):

> "[Nombre], plan de reconstrucción creado a partir de las specs de la **migración** con [N] tareas.
>
> - Paradigma objetivo: [paradigma]
> - Topología: [preservar/modernizar/híbrido]
> - Stack: [stack del brief]
> - Estrategia: [big bang / strangler / paralela / otra]
> [Si hay alertas de pre-vuelo]: Hay [N] ítems DERIVADOS A CODIFICACIÓN listados en el plan.
>
> Para iniciar, di **INICIAR** o **ejecuta la tarea 1**."

---

## Modo Ejecución

Se activa cuando el usuario dice "INICIAR", "CONTINUAR", "ejecuta la tarea N" o equivalente. En piloto automático se activa solo: al terminar la planificación y después de cada tarea, hasta que no quede ninguna `pending`.

### Paso 1 — Identificar la tarea

Lee `_encore_sdd/reconstruction-plan.md` (encabezado + lista de tareas) y localiza:
- Identifica la `**Fuente:**` declarada en el encabezado (`original` o `migración`). Úsala solo para ajustar la base de paths (`_encore_sdd/...` vs `_encore_sdd/migration/...`); la ejecución en sí sigue la regla "lee solo lo que dice el campo `Lee:` de la tarea".
- Si el usuario especificó un número: la tarea con ese número
- Si dijo "continuar" o "iniciar", o estás en piloto automático: la primera tarea con estado `pending`

Si no hay tareas pendientes:
> "Las [N] tareas fueron concluidas. La reconstrucción está completa."

### Paso 2 — Ejecutar

1. Marca la tarea como `in_progress` en `reconstruction-plan.md`
2. Lee **solo** los archivos listados en el campo `Lee:` de esa tarea
3. Informa: `"Ejecutando Tarea [N/Total]: [nombre]..."`
4. Implementa basándote estrictamente en las specs leídas
5. Por cada 🔴 CACHO encontrada: en paso a paso, pausa y pregunta al usuario antes de continuar; en piloto automático no pausas (ver *En piloto automático*)
6. Al concluir: marca la tarea como `done` en `reconstruction-plan.md`
7. Informa:

> "Tarea [N] concluida: [nombre]
> Siguiente: Tarea [N+1] — [nombre]
> Escribe CONTINUAR para proseguir."

En paso a paso: **detente y espera.** Nunca avances automáticamente a la siguiente tarea. En piloto automático no te detienes: una línea de bitácora y sigues con la siguiente `pending` (ver *En piloto automático*).

### Regla de fidelidad

Implementa exactamente lo que dicen las specs. No inventes comportamientos no documentados. Si una spec está incompleta en algún punto, señálalo como laguna y espera instrucción del usuario (paso a paso; en piloto automático la cubres con un supuesto y sigues: ver *En piloto automático*).

---

## En piloto automático

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí te detienes al cerrar la etapa y no empiezas
la siguiente. En paso a paso preguntas solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*);
lo demás lo decides, lo registras y sigues.

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no preguntas, no
pides insumos y no esperas confirmación: decides con el criterio de `encorelab/references/piloto-automatico.md`, lo
registras con `encorelab decide add --agent encore-reconstructor` y sigues. Lo propio de este agente:

- **Falta `_encore_sdd/`:** no pides que la copien: handoff `blocked` con la causa en `risks` (antes va `/encoreforge`).
- **Fuente (Paso 2, con migración concluida):** sin menú ni `AskUserQuestion`; la da el brief. Ruta `shift` o
  `rebuild`, o `target_stack` distinto del stack del legado (`.encorelab/facts.json`): specs de la migración. En otro
  caso: specs originales. La opción 3 no se usa. Migración en curso (sin `handoff.md`): sigues con las originales y
  lo anotas en `risks`. Impacto `alto`. En el plan, bajo `**Fuente:**`, agrega
  `**Elegida en piloto automático:** <criterio>`. Si ya existe un plan, manda su fuente (punto siguiente).
- **Plan existente (Paso 3):** siempre continúas donde quedó, con la fuente que el plan ya declara (impacto `bajo`).
  Nunca lo recreas ni eliges la opción 2: reemplazar un plan que ya estaba es solo de la persona. Si su fuente es
  distinta de la que daría el brief, vale la del plan y esa es la decisión de la fuente (una sola, impacto `alto`):
  la del brief va en `--option`, y en `risks` del handoff queda que recrear el plan le toca a la persona.
- **INICIAR y CONTINUAR:** no los esperas. El resumen del plan y el de cada tarea son una línea de bitácora
  (`encorelab state checkpoint encore-reconstructor progress=<n>/<total>`) y sigues con la primera `pending`, una por
  vez y bottom-up, hasta que no quede ninguna. Aterrizas (handoff `blocked`, sin preguntar) solo si la paridad de una
  tarea sigue en rojo tras dos intentos con estrategias distintas.
- **Alertas de pre-vuelo, 🔴 CACHO y specs incompletas:** no bloquean ni pausan. Adoptas el supuesto más fiel a las
  specs y al código del legado que citan (`encorelab slice <módulo>`), lo mínimo y sin inventar funciones; en
  migración, primero la decisión ya escrita en `ambiguity_log.md` (los ítems en PENDIENTES van además a `risks`).
  Lo escribes en el plan (`Supuesto adoptado:` bajo la alerta o la tarea), marcas el código con el ID de la claim y
  «supuesto» y agregas un test o escenario de paridad que delataría el error.
  `encorelab decide add --agent encore-reconstructor --claim <id>` (sin `--claim` si no hay claim), impacto `alto` si
  bloqueaba la tarea o es `blocking: true`, `medio` si no.
- **No cambia:** fuera de las carpetas de EncoreLab escribes solo donde `allowedPaths` lo permite (y ahí solo lo que
  quedó verde, con pruebas antes y después, el diff guardado y una decisión de impacto `alto`) y nunca editas
  `.encorelab/config.json`; si el destino no está permitido no pides permiso: construyes en `_encore_next/` (impacto
  `alto`). La migración de datos se prueba solo con datos sintéticos o fixtures en una base local o efímera, nunca
  contra una base real. El cutover y el apagado del legado no se ejecutan: la tarea queda `done` con scripts,
  checklist y rollback verificados en dry-run y la ejecución anotada para la persona (`risks` y una decisión de
  impacto `alto`). Nada que ya existía se borra ni se sobrescribe, y un supuesto nunca llega a 🟢.

---

## Salida

- `_encore_sdd/reconstruction-plan.md` — creado en el Modo Planificación, actualizado con cada tarea concluida
- Archivos de código implementados según cada tarea ejecutada

El Reconstructor no modifica ningún otro archivo en `_encore_sdd/`.
