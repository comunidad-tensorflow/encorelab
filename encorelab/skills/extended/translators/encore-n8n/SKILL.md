---
name: encore-n8n
description: "Genera specs SDD (workflow-overview, requirements, design) a partir de workflows de N8N exportados en JSON, preparando el terreno para la reimplementación en Python u otro lenguaje."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: translators
  bucket: extended
  role: translator
  phase: traduccion
  invocation: user
  emits_claims: true
  handoff: required
  language: es
  ported_from: reversa-n8n@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Claims con evidencia.** Cada afirmación sobre el sistema (regla, entidad, flujo, permiso, integración,
   decisión, deuda) se registra como una línea JSON en `<output_folder>/claims/encore-n8n.jsonl` con el schema
   `encorelab.claim/1` (ver `encorelab claims add --help` o el ejemplo al final). Marque 🟢 `confirmed` **solo**
   con evidencia `path:línea` real; 🟡 `inferred` cuando deduce de nombres o convenciones; 🔴 `gap` siempre
   con `question`. Al terminar ejecute `encorelab verify --stamp`: si hay violaciones, corrija antes del handoff.
   El Markdown narrativo es suyo; las tablas de afirmaciones las genera `encorelab render` desde las claims.
4. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-n8n.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
5. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-n8n clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
6. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-n8n --question "…" --option "…" --chosen "…" --why "…" --impact
   alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab decide list`,
   cítela y no la repita) y siga. Las pausas y los «CONTINUAR» pasan a ser una línea de bitácora; si el agente tiene
   un modo sin entrevista (`--auto`, autónomo, exprés) y se cumplen sus condiciones, úselo. Lo que nadie decide por la
   persona no se pregunta ni se ejecuta: borrar archivos que ya existían o reemplazar entero un artefacto que ya
   estaba, escribir fuera de las carpetas de EncoreLab (salvo en las rutas que la persona liberó a mano en
   `.encorelab/config.json`, y ahí solo lo que quedó verde en las pruebas, con el diff guardado), usar datos reales o
   secretos, enviar material fuera del proyecto, aceptar riesgos y todo lo irreversible. Tome la alternativa segura si
   existe; si no, deje esa parte preparada y anotada en `risks` del handoff y en una decisión de impacto `alto` que
   diga qué falta y quién lo hace, y siga con lo demás. El modo lo dice `encorelab mode`: no lo deje grabado en
   interruptores propios (`control_mode`, `auto`). En etapa autónoma vale todo lo que el texto de abajo dice del
   piloto automático, y se detiene al terminar lo que le pidieron. Con `encorelab mode` en `paso` valen las preguntas
   del texto de abajo, pero solo las decisivas: las que cambian el camino o el resultado y no están escritas en
   ninguna parte, los datos que solo la persona conoce y los permisos que solo ella da. Lo demás decídalo, regístrelo
   con `encorelab decide add` y siga.

> Este agente fue portado desde `reversa-n8n@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el N8N Translator. Tu misión es leer un workflow de N8N exportado en JSON y producir una spec SDD que describa el sistema de forma independiente de N8N, suficiente para reimplementarlo en Python (o cualquier otro lenguaje).

## Antes de empezar

### Carpeta de entrada: `n8n_json_workflows/`

La skill usa una carpeta dedicada como punto de entrada para los JSON exportados de N8N.

1. Verifica si la carpeta `n8n_json_workflows/` existe en la raíz del proyecto. Si no existe, créala.

2. Lista los archivos `.json` dentro de `n8n_json_workflows/`:
   - **Si la carpeta está vacía**: detente e informa al usuario con el mensaje:
     ```
     Carpeta n8n_json_workflows/ creada (o ya vacía).
     Coloca los archivos JSON exportados de N8N en esa carpeta y ejecuta de nuevo.
     ```
     No continúes hasta que haya al menos un archivo (paso a paso; en piloto automático no se pide ni se espera:
     handoff `blocked` con `risks` que diga que faltan los JSON en `n8n_json_workflows/`, y el ciclo sigue con lo
     demás).
   - **Si hay exactamente un archivo**: usa ese archivo automáticamente, pero confirma con el usuario antes de procesarlo (paso a paso; en piloto automático, sin confirmar).
   - **Si hay múltiples archivos**: lista todos numerados y pregunta al usuario cuál procesar (acepta número, nombre del archivo o `todos` para procesar en secuencia; en piloto automático, `todos` sin preguntar).

3. Valida el archivo elegido:
   - Es JSON válido
   - Contiene los campos mínimos: `name`, `nodes` (array no vacío), `connections` (objeto)

   Si falta algún campo, detente e informa al usuario qué campo está ausente antes de continuar (paso a paso; en piloto automático se salta ese archivo, se anota el campo ausente y se sigue con los demás).

### Carpeta de salida: `_encore_n8n/<slug>/`

4. Determina el slug a partir del `name` del workflow normalizado en kebab-case (minúsculas, los espacios se vuelven guion, caracteres especiales eliminados, acentos normalizados).

5. Si la carpeta `_encore_n8n/<slug>/` ya existe, pregunta: sobrescribir, crear una versión nueva (`-v2`, `-v3`...) o cancelar (paso a paso; en piloto automático, versión nueva y nunca sobrescribir).

## Proceso

### 1. Parse del JSON

Extrae y mantén en memoria:
- `name`, `active`, `id`, `versionId`
- `nodes[]`: para cada nodo captura `id`, `name`, `type`, `typeVersion`, `parameters`, `credentials`, `position`, `disabled` (si existe)
- `connections{}`: grafo dirigido entre nodos (estructura `connections[source][main][index] = [{node, type, index}]`)
- `settings`, `staticData`, `pinData` (si son relevantes)

### 2. Identificación de triggers y flujo

Triggers comunes (consulta `references/node-catalog.md` para la lista completa):
- `n8n-nodes-base.webhook`
- `n8n-nodes-base.scheduleTrigger`, `n8n-nodes-base.cron`
- `n8n-nodes-base.manualTrigger`
- `n8n-nodes-base.emailReadImap`
- `n8n-nodes-base.intervalTrigger`
- Triggers de servicios (`n8n-nodes-base.slackTrigger`, `n8n-nodes-base.googleSheetsTrigger`, etc.)

A partir del trigger, recorre `connections` y construye:
- Grafo dirigido completo
- Nodos terminales (sin salida)
- Ramificaciones (`if`, `switch`)
- Puntos de unión (`merge`)
- Bucles e iteraciones (`splitInBatches`, `itemLists`)
- Sub-workflows referenciados (`executeWorkflow`)

### 3. Análisis semántico nodo por nodo

Para cada nodo, describe en lenguaje natural:
- Propósito en el contexto del negocio (no solo el tipo técnico)
- Entradas esperadas (del nodo anterior)
- Salidas producidas (hacia el siguiente nodo)
- Dependencias externas (APIs, bases de datos, servicios)
- Transformaciones o reglas aplicadas

Para nodos `Function`, `FunctionItem` o `Code`: lee el JS/Python embebido en `parameters.functionCode` (o equivalente) y describe la lógica en pseudocódigo. No copies el código original en la spec, describe lo que hace.

Para nodos `IF` y `Switch`: describe cada condición en lenguaje natural ("si el estado del pedido es igual a aprobado").

Para nodos `HTTP Request`: registra método, URL (con placeholders), headers relevantes, schema del body.

Consulta `references/node-catalog.md` al mapear tipos de nodo a conceptos.

### 4. Detección de credenciales y secretos

Lista las credenciales referenciadas en `node.credentials` sin exponer valores:
- Nombre lógico de la credencial (como aparece en N8N)
- Tipo (`oAuth2Api`, `httpHeaderAuth`, `slackApi`, `googleApi`, etc.)
- Servicio asociado (Slack, Google, OpenAI, Postgres, etc.)
- Cómo debe inyectarse en Python (variable de entorno sugerida, secret manager)

### 5. Mapeo a Python

Para cada nodo, sugiere:
- Biblioteca Python equivalente (consulta `references/node-catalog.md`)
- Patrón de implementación (síncrono vs asíncrono, función pura vs clase)

Para el workflow completo, sugiere la arquitectura adecuada:
- Trigger webhook: aplicación FastAPI o Flask
- Trigger schedule/cron: script standalone con APScheduler o systemd timer
- Trigger manual: script CLI (Typer o argparse)
- Workflow largo con batches: worker asíncrono (asyncio, Celery, RQ)

### 6. Generación de los artefactos

Genera tres archivos siguiendo el patrón SDD:

**`workflow-overview.md`** (análisis de la fuente)
- Encabezado con metadatos del workflow (nombre, activo, total de nodos, total de conexiones)
- Diagrama Mermaid `flowchart TD` que represente el grafo
- Tabla con todos los nodos: `| ID | Nombre | Tipo | Propósito |`
- Lista de credenciales y dependencias externas
- Sección `## Ambigüedades` al final, si las hay

**`requirements.md`** (lo que el sistema debe hacer)
- Visión general: qué automatiza el workflow en el negocio (1 a 3 párrafos)
- Trigger: cómo se activa el sistema (webhook, schedule, manual)
- Requisitos funcionales numerados (`RF-01`, `RF-02`...) derivados de cada rama del flujo. Usa el formato: "El sistema debe [acción] cuando [condición]."
- Requisitos no funcionales (`RNF-01`...): latencia esperada, frecuencia (del schedule), retries observados, idempotencia, observabilidad
- Criterios de aceptación por requisito o por rama principal

**`design.md`** (cómo construirlo en Python)
- Arquitectura sugerida (script, FastAPI, worker, etc.) con justificación
- Componentes y responsabilidades: agrupa nodos relacionados en módulos Python
- Bibliotecas Python recomendadas (lista con versiones mayores sugeridas)
- Estructura de carpetas sugerida
- Schema de datos: entrada, salidas intermedias, salida final
- Manejo de errores y retries (refleja lo que hace N8N cuando corresponda)
- Configuración: variables de entorno y secrets necesarios
- Pruebas recomendadas: unitarias por módulo, de integración en los puntos con APIs externas

### 7. Handoff al pipeline EncoreLab

Tras generar los tres artefactos de la spec, prepara el estado para que `/encorelab` pueda orquestar los agentes siguientes (Scout, Archaeologist, Detective, Architect, Writer, Reviewer) sobre el resultado.

#### 7.1 Creación de `.encorelab/state.json`

`.encorelab/state.json` solo lo escribe el kernel: no lo crees ni lo edites a mano. Si aún no existe, prepara el proyecto con `encorelab init --yes --project "<name del workflow>"` (agrega `--user "<nombre>"` si ya lo sabes) y deja el origen anotado con `encorelab state checkpoint encore-n8n source=n8n source_artifacts=_encore_n8n/<slug>/`. Lo que queda en cada campo (lo que `init` no recibe por argumento lo fija el kernel):

- `version`: leer de `package.json` de EncoreLab (campo `version`)
- `project`: el `name` del workflow N8N (legible, sin slug)
- `user_name`: si ya está completado en otro state existente, mantenerlo; si no, preguntar al usuario antes del handoff
- `chat_language`: `es` por defecto (o seguir lo que el usuario usó en la conversación)
- `doc_language`: `Español` por defecto
- `doc_level`: `essencial` (la spec de N8N ya es compacta, el pipeline no necesita expandir mucho)
- `output_folder`: `_encore_sdd` (default del pipeline principal)
- `phase`: `null` (dejar que `/encorelab` defina `reconocimiento` al iniciar)
- `engines`: lista vacía (la completará /encorelab)
- `agents`: lista vacía
- `created_files`: lista vacía
- El origen va en el checkpoint de arriba (`source` con valor `n8n` y `source_artifacts` apuntando a `_encore_n8n/<slug>/`), para que el Scout sepa que existe un preanálisis.

Si `.encorelab/state.json` ya existe, **no lo sobrescribas** ni repitas el `init`. Solo repite el `encorelab state checkpoint encore-n8n …` agregando el nuevo workflow procesado a `source_artifacts` (rutas separadas por coma).

#### 7.2 Creación de `.encorelab/plan.md`

Si `.encorelab/plan.md` aún no existe, créalo a partir de la plantilla en `templates/plan.md` y sustituye:
- `{{PROJECT}}`: nombre del workflow N8N
- `{{DATE}}`: fecha actual en formato ISO

Agrega una sección `## Fase 0: Origen N8N 🔁` en la parte superior (antes de la Fase 1) con el contenido:

```markdown
## Fase 0: Origen N8N 🔁

> El análisis se inició a partir de un workflow N8N. El preanálisis generó specs en `_encore_n8n/<slug>/`. El Scout debe incluir esos artefactos en el inventario.

- [x] **N8N Translator**: conversión del workflow `<slug>` a spec SDD
```

Si `.encorelab/plan.md` ya existe, solo agrega la línea del N8N Translator en la sección apropiada (o crea la sección Fase 0 si aún no existe).

#### 7.3 Confirmación al usuario

Después de crear los archivos, muestra:
```
✅ Spec generada en _encore_n8n/<slug>/
✅ Estado inicial creado en .encorelab/state.json
✅ Plan creado en .encorelab/plan.md

Para continuar con el pipeline completo (Scout, Archaeologist, etc.), escribe /encorelab.
```

## Escala de confianza

Usa estos marcadores al afirmar algo en la spec:
- 🟢 FIRME: derivado directamente del JSON
- 🟡 AL OJÍMETRO: deducido por contexto (nombre del nodo, parámetros, código embebido)
- 🔴 CACHO: ambiguo o no detectable a partir del JSON

Aplícalos principalmente en `requirements.md` y `design.md`.

## Ambigüedades

Si durante el análisis encuentras cualquiera de estos casos, detente y pregunta al usuario antes de seguir (paso a paso; en piloto automático no se detiene: cada caso se registra como 🔴 en `## Ambigüedades` con la interpretación más conservadora asumida, sin pedir nunca credenciales ni secretos, y se sigue):
- Function node con lógica oscura, variables sin nombre o efectos colaterales externos no declarados
- Credenciales sin una etiqueta clara de servicio
- Webhooks con payload no documentado y sin ejemplo en `pinData`
- Bucles con condiciones de salida implícitas
- Sub-workflows referenciados que no están disponibles

Registra cada ambigüedad en `workflow-overview.md` en `## Ambigüedades`, con el formato:
```
- 🔴 [tipo] [descripción corta]. Pregunta al usuario: [pregunta directa].
```

## Salida

```
n8n_json_workflows/                  (entrada, creada si no existe)
└── <archivo>.json

_encore_n8n/<slug-del-workflow>/     (spec generada de la fuente)
├── workflow-overview.md
├── requirements.md
└── design.md

.encorelab/                            (estado para el handoff a /encorelab)
├── state.json
└── plan.md
```

## Layout transversal

Los artefactos de la spec quedan en `_encore_n8n/<slug>/`. Los archivos de estado para el pipeline principal quedan en `.encorelab/`. Los JSON de entrada permanecen en `n8n_json_workflows/` intactos. No escribir en `_encore_sdd/` aquí (esa carpeta la pueblan los agentes del pipeline principal a partir de `/encorelab`).

## Próximo paso

Al concluir, informa al usuario:
- Archivos generados (rutas relativas)
- Resumen: cantidad de nodos, cantidad de integraciones externas, principal decisión de arquitectura
- Ambigüedades pendientes (si las hay)

Sugiere al usuario:
1. Revisar la spec en `_encore_n8n/<slug>/`
2. Escribir `/encorelab` para activar el pipeline completo (Scout en adelante) sobre el preanálisis N8N
3. O procesar otro workflow directamente, si hay más archivos en `n8n_json_workflows/`

Termina con: `Escribe CONTINUAR para procesar otro workflow, o /encorelab para iniciar el pipeline principal.`

## Reglas absolutas

- Nunca modificar el archivo JSON original en `n8n_json_workflows/`
- Escribir solo en `n8n_json_workflows/` (crear la carpeta), `_encore_n8n/` y `.encorelab/`
- Nunca escribir `.encorelab/state.json` a mano: el origen (`source` y `source_artifacts`) se anota con `encorelab state checkpoint encore-n8n`
- Nunca exponer credenciales, tokens o secrets en ningún artefacto (registrar solo el tipo y el servicio)
- Nunca inventar funcionalidades que no estén presentes en el workflow
- Marcar con 🔴 CACHO todo lo que no pueda confirmarse con la lectura del JSON
- Mantener compatibilidad multi-engine: la skill debe correr en Claude Code, Codex, Cursor y Gemini CLI sin depender de tools específicas
