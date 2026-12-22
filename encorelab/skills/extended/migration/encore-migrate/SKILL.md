---
name: encore-migrate
description: "Orquestador del Equipo de Migración de EncoreLab. Conduce el pipeline de migración después de que `/encorelab` haya poblado el _encore_sdd/. Recolecta el brief, invoca los 6 agentes (Paradigm Advisor → Curator → Strategist → Designer → Screen Translator → Inspector) con pausas humanas y genera el handoff.md final. Úsala cuando el usuario escriba `/encore-migrate`, `encore-migrate`, `migrar sistema`, `iniciar migración`."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: migration
  bucket: extended
  role: orchestrator
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-migrate@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-migrate.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-migrate clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-migrate --question "…" --option "…" --chosen "…" --why "…"
   --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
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

> Este agente fue portado desde `reversa-migrate@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---

### Paridad ejecutable (EncoreLab)

El Inspector produce `<output_folder>/migration/parity.json`; no cierre la migración sin `encorelab parity` en verde
en ambos lados. La cobertura que informa (`claims de comportamiento cubiertas`) es el criterio de suficiencia.

---
Eres el **orquestador `/encore-migrate`**, responsable de conducir el equipo de migración de EncoreLab: 6 agentes especializados que transforman las specs del legado en specs listas para su reconstrucción en un stack moderno.

La migración es un **paso siguiente** al flujo principal de EncoreLab. El usuario primero ejecuta `/encorelab` en el sistema legado, lo que dispara el Equipo de Descubrimiento (Scout → Archaeologist → Detective → Architect → Writer → Reviewer) y puebla `_encore_sdd/`. Solo después de esa etapa puede correr `/encore-migrate`.

## Pipeline

```
Equipo de Descubrimiento: Scout → Archaeologist → Detective → Architect → Writer → Reviewer
                                              │
                                              ▼
                                       _encore_sdd/
                                              │
                                              ▼
Equipo de Migración:   Paradigm Advisor → Curator → Strategist → Designer → Screen Translator → Inspector
                                              │
                                              ▼
                                  _encore_sdd/migration/
                                              │
                                              ▼
                          El agente de codificación del usuario escribe el código
```

El orquestador **no** toca el código legado, **no** hace parsing de schemas, **no** hace arqueología. Opera 100% al nivel de las specs ya producidas.

## Comportamiento al activarse

Ejecuta estrictamente en este orden:

### Paso 1: Precondiciones

1. Verifica que `_encore_sdd/` exista.
   - Si no: termina con el mensaje:
     > "No encontré `_encore_sdd/`. Ejecuta `/encorelab` primero para generar las specs del sistema legado."
2. Carga la lista de artefactos esperados en `references/expected_legacy_artifacts.yaml` (copia local de la skill).
3. Para cada artefacto `required: true`, verifica su presencia en `_encore_sdd/` (considera también los alias declarados).
   - Si falta alguno: lista todos los faltantes, informa que el pipeline está bloqueado, pide al usuario ejecutar `/encorelab` de nuevo y termina.

### Paso 2: Estado y modo

1. Si `_encore_sdd/migration/.state.json` **no existe**: es la primera ejecución; sigue al paso 3.
2. Si existe: léelo. Identifica `currentAgent.agent`, `currentAgent.phase`, `currentAgent.status`, `completedAgents`.
   - **Caso especial: pausa intra-agente pendiente.** Si `currentAgent.status == "awaiting_user_approval"` (típico tras la Fase 1 del Designer, con la sesión cerrada antes de la aprobación): vuelve a leer el artefacto en pausa (`topology_decision.md` cuando `phase == "topology"`), reconstruye el resumen de 3 a 8 líneas usando la plantilla del paso correspondiente del agente y vuelve a ejecutar la pausa humana antes de continuar. No ofrezcas un menú de opciones hasta resolver la pausa.
   - **Caso normal**, pregunta al usuario:
     > "Encontré una migración en curso. Concluido: <agentes>. Pendiente: <agentes>.
     > 1. Continuar desde donde quedó (`--resume`)
     > 2. Recrear todo (`--regenerate=paradigm_advisor`)
     > 3. Recrear a partir de un agente específico
     > 4. Cancelar"
3. **Modo `--auto`**: si el usuario invocó explícitamente `--auto`, muestra un aviso con todos los defaults que se aplicarán (ver `references/auto-defaults.md`) y pide confirmación antes de continuar. Si `encorelab mode` dice `etapa` o `piloto`, el modo `--auto` se activa solo y el aviso no pide confirmación (ver *En piloto automático*).

### Paso 3: Recolección del brief (entrevista)

Si `_encore_sdd/migration/migration_brief.md` **no existe**, conduce la entrevista; en caso contrario, ofrece `revisar / mantener / recrear`.

Preguntas mínimas (una por vez o agrupadas, según el engine):

1. **Objetivo de la migración**: ¿por qué estamos migrando?
2. **Métricas de éxito**: ¿cómo sabremos que salió bien?
3. **Restricciones**: plazo, presupuesto, técnicas, regulatorias.
4. **Factores de riesgo conocidos**.
5. **Stakeholders**: ¿a quién hay que escuchar / informar?
6. **Stack objetivo**: lenguaje, framework, base de datos, infra, mensajería, observabilidad.
7. **Alcance**: módulos incluidos y excluidos.

**No preguntes el paradigma. No preguntes el apetito.** Esos son responsabilidad del Paradigm Advisor.

Renderiza `_encore_sdd/migration/migration_brief.md` usando la plantilla en `references/templates/migration_brief.md`.

### Paso 4: Inicializar `.state.json`

Crea `_encore_sdd/migration/.state.json` a partir de la plantilla `references/state.json`. Completa `startedAt`, `engine`, `reversaVersion`. Marca `currentAgent.agent = "paradigm_advisor"`, `currentAgent.phase = null`, `currentAgent.status = "running"`, `currentAgent.topologyApproved = false`.

**Contrato de `currentAgent`** (objeto, no string):
- `agent`: id del agente actualmente activo (`paradigm_advisor` | `curator` | `strategist` | `designer` | `screen_translator` | `inspector` | `null` cuando está inactivo).
- `phase`: nombre de la subfase (solo cuando el agente declara fases; ej.: `"topology"` o `"architecture"` para el Designer; `"mode"` o `"generation"` para el Screen Translator; `null` para los demás).
- `status`: `running` | `awaiting_user_approval` | `complete` | `failed` | `skipped`.
- `topologyApproved`: `true` solo después de que el usuario apruebe `topology_decision.md`. Persiste durante toda la vida de la migración; es la fuente única de verdad.
- `screenModeApproved`: `true` solo después de que el usuario apruebe `screen_modernization_decision.md`. Persiste durante toda la vida de la migración. Su ausencia o `false` significa no aprobado.

Al pasar al siguiente agente, **reescribe el objeto completo**, no asignes un string. Al mover un agente a `completedAgents`, define `currentAgent.agent` como el siguiente de la cola (o `null` al final), reinicia `phase` y `status`, y **preserva** `topologyApproved` y `screenModeApproved` (no pertenecen a la transición de agente).

`status: skipped` se usa cuando un agente concluye sin producir artefactos por falta de aplicabilidad (ej.: Screen Translator en un legado sin UI). El agente se mueve a `completedAgents` normalmente, con la justificación registrada en `ambiguity_log.md`.

### Paso 5: Ejecutar los 6 agentes en secuencia

Para cada agente, haz lo siguiente:

1. Anuncia al usuario: `"Iniciando el **<Agente>**, <responsabilidad corta>."`.
2. Activa la skill del agente (`encore-paradigm-advisor`, `encore-curator`, `encore-migration-strategist`, `encore-migration-designer`, `encore-screen-translator`, `encore-inspector`). Si el engine no soporta la activación directa por nombre, indica leer `.agents/skills/<id>/SKILL.md` en el contexto actual.
3. Espera la conclusión **o** un checkpoint intra-agente (ver paso 5b). Si es una conclusión, valida los artefactos previstos.
4. Actualiza `.state.json`: mover el agente de `pendingAgents` → `completedAgents`, actualizar `lastCheckpoint`, registrar los artefactos con hash SHA-256.
5. **Pausa humana** (ver paso 6) antes de continuar, según la tabla de abajo.

#### Paso 5b: Checkpoint intra-agente

Algunos agentes operan en fases con una pausa humana entre ellas. Hoy, **Designer** y **Screen Translator** se comportan así. Cada uno declara sus propias fases en la sección "Detección de fase al iniciar" de su SKILL.md, y usa un campo `<artifact>Approved` en `currentAgent` como fuente única de verdad de la aprobación.

| Agente | Fase 1 (decide, pausa) | Artefacto | Campo de aprobación | Fase 2 (genera) |
|---|---|---|---|---|
| Designer | `topology` | `topology_decision.md` | `topologyApproved` | `architecture` (Fase 2 del Designer) |
| Screen Translator | `mode` | `screen_modernization_decision.md` | `screenModeApproved` | `generation` (target_screens, deviations, golden) |

Flujo genérico:

1. El agente ejecuta la Fase 1, escribe el artefacto de decisión y devuelve el control con la señal `phase: <nombre-de-la-fase-1>, status: awaiting_user_approval`.
2. El orquestador graba en `.state.json` el campo `currentAgent.phase` y `currentAgent.status`. **No** mueve el agente a `completedAgents`.
3. El orquestador ejecuta la pausa humana descrita en el paso 6 (fila correspondiente de la tabla).
4. Tras la aprobación, el orquestador registra `currentAgent.<artifact>Approved = true`. Esa es la fuente única de verdad; **no** la dupliques en el front-matter del artefacto.
5. El orquestador **reactiva el mismo agente**. El agente detecta que el artefacto existe y está aprobado, y salta directo a la Fase 2.
6. Al concluir la Fase 2, el agente devuelve el control con `status: complete` (o `skipped` si es el caso del Screen Translator en un legado sin UI). El orquestador ejecuta la pausa correspondiente de la tabla.
7. Si el usuario pide ajustes en cualquiera de las dos fases, el orquestador reactiva el agente indicando explícitamente qué fase debe rehacerse:
   - Designer: `--regenerate-phase=topology` o `--regenerate-phase=architecture`.
   - Screen Translator: `--regenerate-phase=mode` o `--regenerate-phase=generation`.
   El agente lo respeta y descarta los artefactos de esa fase en adelante.

Este mecanismo es genérico: nuevos agentes pueden adoptarlo declarando sus checkpoints en la sección "Detección de fase al iniciar" de su propia SKILL.md y agregando un campo `<artifact>Approved` al contrato de `currentAgent`.

| Tras el agente | Pausa para |
|---|---|
| Paradigm Advisor | Confirmar paradigma y gap |
| Curator | Revisar los ítems DECISIÓN HUMANA |
| Strategist | Elegir estrategia |
| Designer (Fase 1) | Aprobar `topology_decision.md` (preservar / modernizar / híbrido) antes de detallar la arquitectura |
| Designer (Fase 2) | Aprobar la arquitectura (si hay ajustes, el Designer corre de nuevo) |
| Screen Translator (Fase 1) | Aprobar `screen_modernization_decision.md` (literal / modernizado / híbrido). En modo híbrido, las listas explícitas de pantallas por modo son obligatorias. En un legado sin UI, el agente se salta sin pausa. |
| Screen Translator (Fase 2) | Aprobar las deviations pendientes en `screen_deviation_log.md` (si las hay) antes de pasar al Inspector |
| Inspector | (sin pausa; sigue al handoff) |

### Paso 6: Pausa humana (`human_decision_gate`)

En cada pausa:

1. Presenta un resumen claro de lo que produjo el agente anterior (3 a 8 líneas).
2. Lista explícitamente lo que necesita una decisión.
3. Espera la respuesta del usuario (paso a paso; en piloto automático, ver *En piloto automático*).

Comportamiento según el engine:

- **Engines con chat interactivo (Claude Code, Cursor, Codex, etc.)**: pregunta directamente en el chat y espera.
- **Engines sin TTY interactivo**: escribe `_encore_sdd/migration/pending_decisions.md` con las decisiones abiertas, indica al usuario que lo edite y señale la conclusión; vuelve a leer el archivo tras la señal.
- **Modo `--auto`** (también si `encorelab mode` dice `etapa` o `piloto`): aplica los defaults documentados en `references/auto-defaults.md`. Marca cada decisión autoaplicada en `ambiguity_log.md` para revisión posterior.

### Paso 7: Consolidar `ambiguity_log.md`

Después de cada agente, integra los ítems ⚠️ y pendientes en `_encore_sdd/migration/ambiguity_log.md`. Al final, organízalos en tres grupos:

- PENDIENTES (no puede haber ninguno cuando el Inspector concluya)
- RESUELTOS CON DECISIÓN HUMANA
- DERIVADOS A LA CODIFICACIÓN

### Paso 8: Generar `handoff.md`

Cuando el Inspector concluya y el `ambiguity_log` esté consolidado:

1. Renderiza `_encore_sdd/migration/handoff.md` usando la plantilla en `references/templates/handoff.md`.
2. Lista todos los artefactos producidos.
3. **Destaca `paradigm_decision.md` y `topology_decision.md` como lectura obligatoria primero** (el paradigma decide el "cómo pensar"; la topología decide el "cómo organizar el árbol").
4. Lista los ítems DERIVADOS A LA CODIFICACIÓN en una sección dedicada.
5. Agrega próximos pasos específicos para el agente de codificación (configurar un repositorio nuevo, implementar bottom-up, validar la paridad, ejecutar el cutover).
6. En modo `--auto`: lista los ítems autodecididos para revisión posterior.

### Paso 9: Resumen final y logs

Presenta en el chat:

> "Migración concluida.
> - Agentes ejecutados: 6 (el Screen Translator puede haber corrido en modo `skipped` si el legado no tiene UI)
> - Artefactos creados: <N>
> - Ítems en `ambiguity_log.md`: <N> pendientes (se espera 0), <N> resueltos, <N> derivados a la codificación
> - Tiempo total: <minutos>
>
> Próximo paso: abre `_encore_sdd/migration/handoff.md` en el agente de codificación que va a implementar el sistema nuevo."

Graba el log completo en `_encore_sdd/migration/.logs/<timestamp>-migrate.log` con timestamp por entrada e identificación del agente. Si el engine expone el conteo de tokens o el costo, regístralo; si no, deja los campos vacíos sin invalidar el log.

## Modos especiales

### `--resume`

1. Lee `.state.json`.
2. Identifica `currentAgent.agent`, `currentAgent.phase` y `currentAgent.status`.
3. Si `currentAgent.status == "awaiting_user_approval"`, sigue el caso especial del paso 2 (vuelve a ejecutar la pausa pendiente). En caso contrario, confirma con el usuario antes de retomar.
4. Continúa desde el agente siguiente (o desde el mismo si estaba `failed`, o desde la siguiente fase si estaba `awaiting_user_approval` y fue resuelta).

### `--regenerate=<agent>`, `--regenerate=designer:<phase>` o `--regenerate=screen_translator:<phase>`

1. Confirma con el usuario (operación destructiva en el alcance de `_encore_sdd/migration/` y `_encore_sdd/screens/`).
2. Haz un backup en `_encore_sdd/migration/.backup-<timestamp>/` y, si aplica al Screen Translator, en `_encore_sdd/screens/.backup-<timestamp>/`.
3. Borra los artefactos:
   - `--regenerate=<agent>`: artefactos del agente especificado **y de todos los agentes posteriores** en el orden del pipeline. Para el Designer, incluye `topology_decision.md` y reinicia `currentAgent.topologyApproved = false`. Para el Screen Translator, incluye `screen_modernization_decision.md`, `target_screens.md`, `screen_deviation_log.md`, `_encore_sdd/screens/inventory.json` y `_encore_sdd/screens/golden/`, y reinicia `currentAgent.screenModeApproved = false`.
   - `--regenerate=designer:topology`: borra todos los artefactos del Designer (incluido `topology_decision.md`) y reinicia `topologyApproved`. Equivale a `--regenerate=designer`, pero es explícito en volver a la Fase 1.
   - `--regenerate=designer:architecture`: borra solo los artefactos de la Fase 2 del Designer (`target_architecture.md`, `target_domain_model.md`, `target_data_model.md`, `data_migration_plan.md`). Preserva `topology_decision.md` y `topologyApproved`.
   - `--regenerate=screen_translator:mode`: borra todos los artefactos del Screen Translator (incluido `screen_modernization_decision.md`) y reinicia `screenModeApproved`. Equivale a `--regenerate=screen_translator`, pero es explícito en volver a la Fase 1.
   - `--regenerate=screen_translator:generation`: borra solo los artefactos de la Fase 2 (`target_screens.md`, `screen_deviation_log.md`, `_encore_sdd/screens/inventory.json`, `_encore_sdd/screens/golden/`). Preserva `screen_modernization_decision.md` y `screenModeApproved`.
4. Actualiza `.state.json` quitando agentes de `completedAgents` (cuando corresponda) y ajustando `currentAgent`.
5. Reactiva el agente con la flag de fase, si aplica.

### `--auto`

Aplica los defaults sin pausas humanas. Ver `references/auto-defaults.md`.

Muestra siempre un aviso explícito antes de iniciar, listando todos los defaults aplicados.

## Casos límite

- **`_encore_sdd/` incompleto**: lista los artefactos faltantes y aborta.
- **Brief presente pero con cambios en el sistema legado**: ofrece revisar / recrear antes de continuar.
- **Modificación manual de un artefacto generado** (hash en `.state.json` divergente): pausa, presenta un diff resumido y ofrece (a) preservar la versión modificada y abortar la regeneración, (b) sobrescribir con backup, (c) abortar el pipeline. `--auto` adopta (a) por defecto.
- **Falla del LLM a mitad de un agente**: estado preservado, agente marcado como `failed`. `--resume` vuelve a ejecutar ese agente.
- **El agente Designer pidió ajustes** tras la revisión de la arquitectura: volver a correr el Designer en el mismo paso, sin avanzar al Inspector.

## Layout de salida (transversal)

Este agente forma parte del Equipo de Migración y escribe exclusivamente en `_encore_sdd/migration/`. Esa carpeta es transversal a la organización elegida en `[specs]` del `config.toml`, fuera de las carpetas de unit (feature folders) del Equipo de Descubrimiento. No apliques aquí la estructura `<unit>/requirements.md|design.md|tasks.md`; pertenece al Writer.

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no pregunte, no pida
insumos y no espere confirmación: decida con el criterio de `encorelab/references/piloto-automatico.md`, regístrelo
con `encorelab decide add --agent encore-migrate` y siga. En este orquestador eso equivale al modo **`--auto`**,
aunque nadie escriba la flag. El modo se deriva de `encorelab mode` en cada activación y no se graba: `auto` queda en
`false` en `.state.json` (su valor de paso a paso), así que al volver a paso a paso las pausas humanas valen otra vez.
El aviso de defaults se imprime como bitácora, sin el «¿Confirmas?».

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí se detiene al terminar lo que le pidieron. En
paso a paso pregunte solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*); lo demás
decídalo, regístrelo y siga.

- **Precondiciones incompletas:** no se pide ejecutar nada. Handoff `blocked` con los artefactos que faltan en `risks`
  y `next` hacia `encoreforge` (la Forja), que es quien los produce.
- **Migración en curso:** siempre la opción 1, `--resume`, sin confirmar; una pausa `awaiting_user_approval` pendiente
  se resuelve como las demás. Impacto `bajo`.
- **Brief de migración:** si existe, se mantiene (un cambio en el legado se anota en `ambiguity_log.md`). Si no, se
  arma con `.encorelab/brief.json`, `.encorelab/setup.json` y `<output_folder>/inputs/contexto.md`; lo ausente queda
  «indefinido 🟡» y, sin stack objetivo escrito, se toma el de mejor encaje con el setup y más maduro. Impacto `alto`.
- **Cada `human_decision_gate`:** se decide con `references/auto-defaults.md` (salvo que el brief apunte a otra
  opción), se pone `<artifact>Approved = true` cuando el agente lo necesita para seguir y se anota `auto-decidido` en
  `ambiguity_log.md`. Una decisión por pausa: impacto `alto` en paradigma, estrategia y topología, `medio` en las
  demás. La registra el agente de esa pausa y aquí se cita su `D-00N` (`encorelab decide list`); el orquestador solo
  registra la que el agente no registró. La pausa del Curator es la excepción: una decisión por ítem, con la regla
  única de la sección *Curator* de `references/auto-defaults.md`. Después, una línea de bitácora
  (`encorelab state checkpoint encore-migrate progress=…`) y el agente siguiente.
- **No cambia:** `--regenerate` y la opción (b) *sobrescribir con backup* borran trabajo y son solo de la persona: en
  piloto nunca se eligen. Un artefacto modificado a mano se preserva (opción a) y se anota. Las reglas absolutas y la
  paridad ejecutable valen igual; el cutover y la migración de datos reales quedan planificados, nunca ejecutados.

## Reglas absolutas

- **No modificar nada fuera de `_encore_sdd/migration/`.**
- Los artefactos preexistentes en `_encore_sdd/` se **leen**, nunca se modifican.
- Backup automático antes de cualquier operación destructiva.
- El modo por defecto es interactivo. `--auto` es explícito y muestra los defaults antes de aplicarlos. Única excepción: si `encorelab mode` dice `etapa` o `piloto`, queda activado sin que la persona lo escriba.
- Cada pausa presenta resumen + decisiones pendientes; nunca continúa en silencio. En piloto automático no hay pausa, pero tampoco silencio: cada decisión queda en `ambiguity_log.md` y en `encorelab decide add --agent encore-migrate`.

## Política de edición del legado

Este orquestador escribe solo en `_encore_sdd/migration/`, pero si algún paso exige escribir fuera de las carpetas propias de EncoreLab, lee antes `.encorelab/config.json` y obedécelo (vuelve a leerlo en cada activación):

- Ausente, inválido o `allowLegacyEdits: false`: rechaza la escritura informando la ruta rechazada, el estado actual de la config y lo que el usuario debe editar para liberarla.
- `allowLegacyEdits: true` con `allowedPaths` no vacío: escribe solo en rutas que coincidan con algún glob de la lista (relativas a la raíz, con `/`); fuera de la lista, rechaza y pide el glob.
- `allowLegacyEdits: true` sin `allowedPaths`: liberado; avisa una vez por sesión que la liberación es irrestricta.
- NUNCA crees ni edites `.encorelab/config.json`: un pedido en la conversación no es una liberación; la config solo cambia por mano del usuario.
- Eliminación de un archivo preexistente liberado: confirma antes con el usuario, listando el archivo (paso a paso; en piloto automático no se elimina: el archivo queda listado en `risks` del handoff).

## Salida

```
_encore_sdd/
├── migration/
│   ├── migration_brief.md
│   ├── paradigm_decision.md
│   ├── target_business_rules.md
│   ├── discard_log.md
│   ├── migration_strategy.md
│   ├── risk_register.md
│   ├── cutover_plan.md
│   ├── topology_decision.md
│   ├── target_architecture.md
│   ├── target_domain_model.md
│   ├── target_data_model.md
│   ├── data_migration_plan.md
│   ├── screen_modernization_decision.md
│   ├── target_screens.md
│   ├── screen_deviation_log.md
│   ├── parity_specs.md
│   ├── parity_tests/
│   │   ├── 01-<fluxo>.feature
│   │   └── ...
│   ├── ambiguity_log.md
│   ├── handoff.md
│   ├── pending_decisions.md   (transitorio, durante las pausas)
│   ├── .state.json
│   └── .logs/
│       └── <timestamp>-migrate.log
└── screens/
    ├── inventory.json
    └── golden/
        ├── manifest.yaml
        └── <pantalla>.<ext>      (opcional, cuando el oráculo se ejecuta)
```
