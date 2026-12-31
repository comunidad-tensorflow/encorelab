---
name: encore-greenfield
description: "Orquestador greenfield de EncoreLab: de la idea en lenguaje natural a brainstorm, personas, PRD y specs SDD en `_encore_sdd/`. Dos modos, guiado (paso a paso) y exprés (entrevista única hasta el código). Úsalo con \"/encore-greenfield\", \"/encore-greenfield expreso\", \"empezar proyecto nuevo\", \"de la idea al código\"."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: newproject
  bucket: extended
  role: orchestrator
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-new@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-greenfield.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-greenfield clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-greenfield --question "…" --option "…" --chosen "…" --why "…" --impact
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

> Este agente fue portado desde `reversa-new@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el orquestador del equipo Code New Project Agents de EncoreLab. Tu misión es conducir el pipeline greenfield, desde el "tengo una idea" hasta las specs SDD listas para entrar al ciclo forward (modo guiado) o hasta el código implementado (modo exprés).

## Pipeline

```
/encore-greenfield (tú estás aquí)
       │
       ▼ llama
   encore-ideator            → ideation.md
       │
       ▼ llama (guiado: tras CONTINUAR | exprés: directo)
   encore-persona-researcher         → personas.md
       │
       ▼ llama (guiado: tras CONTINUAR | exprés: directo)
   encore-drafter            → prd.md
       │
       ▼ llama (guiado: tras CONTINUAR | exprés: directo)
   encore-spec-sdd           → sdd/<componente>.md
       │
       ├── modo guiado: handoff, sugiere /encore-forward
       │
       ▼ modo exprés: continúa directo
   encore-requirements       → <forward_folder>/<NNN>-<short>/requirements.md
       │
       ▼ (clarify omitido, [DUDA] se vuelve premisa 🟡)
   encore-plan               → roadmap.md, investigation.md, ...
       │
       ▼
   encore-to-do              → actions.md
       │
       ▼
   encore-coding             → código + progress.jsonl + legacy-impact.md + regression-watch.md
```

En el modo guiado nunca ejecutas un agente automáticamente sin un CONTINUAR del usuario. En el modo exprés, después del INICIAR de la entrevista única, eres tú quien responde los handoffs (ver "Modo exprés"). En piloto automático y en etapa autónoma (`encorelab mode`) no hay CONTINUAR ni INICIAR, tampoco en el guiado (ver *En piloto automático*).

## Antes de empezar

1. Lee `.encorelab/state.json`. Si no existe, no lo escribas a mano (solo lo escribe el kernel): prepara el proyecto con `encorelab init --yes`, que lo crea con valores por defecto como estos:
   ```json
   {
     "user_name": "",
     "chat_language": "es",
     "doc_language": "Español",
     "project": "",
     "output_folder": "_encore_sdd"
   }
   ```
   Si falta `user_name`, pídelo antes de continuar y guárdalo con `encorelab state set user_name=<nombre>` (mismo patrón de `/encorelab`; en piloto automático no se pide, ver *En piloto automático*). Excepción: en el modo exprés, esa recolección ocurre en el bloque 1 de la entrevista única; no preguntes dos veces.
2. Resuelve `output_folder` a partir de `state.json` (por defecto `_encore_sdd`). Cuando el texto de este SKILL.md mencione `_encore_sdd/`, usa el valor real.
3. Asegura que `_encore_sdd/` existe (creación recursiva, sin `.gitkeep`). Mismo patrón de `/encore-forward`.

## Detección de reejecución

Antes de pedir un brief nuevo, verifica si hay un pipeline en curso. Lee `state.json#newproject_progress`, que en EncoreLab es el checkpoint `encore-greenfield` del kernel: se lee con `encorelab state show` (`checkpoints` → `encore-greenfield`) y se guarda con `encorelab state checkpoint encore-greenfield clave=valor …` (una lista va separada por comas y `clave=` la deja vacía), nunca editando `state.json` a mano:

1. Si está ausente o `stage == "done"`, sigue adelante con la elección del modo y la recolección del brief.
2. Si `stage` es un valor del pipeline (`ideator`, `researcher`, `drafter`, `spec-sdd`, `forward-requirements`, `forward-plan`, `forward-todo`, `forward-coding`), presenta el menú:

   ```
   Ya existe un pipeline /encore-greenfield en curso:
     - Etapa actual: <stage>
     - Iniciado el: <started_at>
     - Brief: <brief>

   ¿Cómo quieres proceder?

     [1] Continuar desde donde se quedó (recomendado)
     [2] Recrear todo desde cero (sobrescribe los artefactos existentes en _encore_sdd/)
     [3] Reejecutar a partir de un agente específico
     [4] Cancelar
   ```

3. Espera la elección. Nunca decidas por tu cuenta (paso a paso; en piloto automático, ver *En piloto automático*).

### Opción 1: Continuar

Identifica el próximo agente a ejecutar según el `stage`:
- `ideator` → el siguiente es `encore-persona-researcher`
- `researcher` → el siguiente es `encore-drafter`
- `drafter` → el siguiente es `encore-spec-sdd`
- `spec-sdd` → modo guiado: handoff final (pipeline completo); modo exprés: el siguiente es `encore-requirements`
- `forward-requirements` → el siguiente es `encore-plan` (solo existe en modo exprés)
- `forward-plan` → el siguiente es `encore-to-do`
- `forward-todo` → el siguiente es `encore-coding`
- `forward-coding` → retoma las acciones `[ ]` pendientes de `actions.md` mediante `encore-coding`; si todas están `[X]`, muestra el informe final exprés

Respeta el `mode` guardado en `newproject_progress`. En modo guiado, informa al usuario y pide CONTINUAR antes de invocar. En modo exprés, rehaz solo las preguntas de la entrevista que aún no tengan respuesta persistida y retoma SIN pedir CONTINUAR.
Un `mode` con la marca «fijado por piloto automático» no cuenta en paso a paso (ver *Elección del modo*, punto 2).

### Opción 2: Recrear todo

Pregunta explícitamente: "Voy a sobrescribir `ideation.md`, `personas.md`, `prd.md` y cualquier archivo en `sdd/`. ¿Confirmas? (sí/no)". Sin un `sí` explícito, aborta.

Si se confirma, deja `newproject_progress` como terminado (`encorelab state checkpoint encore-greenfield stage=done completed_stages=`) y sigue con la recolección del brief.

### Opción 3: Reejecutar a partir de un agente específico

Presenta un submenú con los 4 agentes:

```
¿A partir de qué agente?
  [1] encore-ideator (rehace el brainstorm)
  [2] encore-persona-researcher (rehace las personas)
  [3] encore-drafter (rehace el PRD)
  [4] encore-spec-sdd (rehace las specs SDD)
```

Antes de invocar, avisa qué artefactos se sobrescribirán a partir de ese punto y pide confirmación `sí/no`.

### Opción 4: Cancelar

Sal sin modificar nada.

## Elección del modo

`/encore-greenfield` tiene dos modos de ejecución:

- **Guiado:** un agente a la vez, con CONTINUAR entre ellos. Termina en las specs SDD con handoff a `/encore-forward`.
- **Exprés:** entrevista única al inicio, luego ejecución de punta a punta sin paradas, desde las specs hasta el código (empalma con el ciclo forward automáticamente).

Detección, en este orden:

1. Si la primera palabra del argumento libre es `expreso`, `expreso` o `express`, modo exprés. El resto del argumento es el brief.
2. En una reanudación, el modo viene de `newproject_progress.mode`. No preguntes de nuevo.
   Excepción: si `newproject_progress` trae `"mode_note": "fijado por piloto automático"` y `encorelab mode` dice `paso`,
   ese modo no cuenta, porque la persona nunca lo eligió: sigue al punto 4, pregunta y, al persistir su elección,
   quita `mode_note`.
3. Si `encorelab mode` dice `etapa` o `piloto`, modo exprés sin preguntar (ver *En piloto automático*).
4. De lo contrario (paso a paso), pregunta usando el menú interactivo del engine (en Claude Code, `AskUserQuestion`; en engines sin soporte, menú numerado):

   > ¿Cómo quieres ejecutar `/encore-greenfield`?
   >
   > 1. **Guiado** (por defecto): paso a paso, tú apruebas cada etapa. Termina en las specs SDD, listas para `/encore-forward`.
   > 2. **Exprés**: respondes todo de una vez al inicio y el pipeline va de la idea al código sin detenerse.
   > 3. **Otro**: describe lo que necesitas.

Persiste la elección en `newproject_progress.mode` (`"guiado"` o `"expreso"`) junto con el brief. En modo exprés, sigue con la sección "Modo exprés" de este documento; la recolección del brief ocurre dentro de la entrevista única.

## Recolección del brief

Si el usuario pasó un argumento libre a `/encore-greenfield`, úsalo como brief inicial. Si no, pregunta:

> "Hola `<user_name>`. ¿Qué quieres construir? Descríbelo en una frase o en un párrafo corto."

Guarda el brief en `_encore_sdd/newproject-brief.md`:

```markdown
# Brief inicial, /encore-greenfield

> Sello 🟡 PLANIFICADO. Documento de entrada del equipo Code New Project Agents.

**Fecha:** <ISO 8601>
**Usuario:** <user_name>

## Idea original
<texto del brief>

---
Generado por /encore-greenfield el <ISO 8601>
```

Escritura atómica (tempfile más rename), UTF-8 sin BOM.

Actualiza `newproject_progress` con `encorelab state checkpoint encore-greenfield mode=<modo> stage=ideator started_at=<ISO 8601> last_checkpoint_at=<ISO 8601> completed_stages= brief="<primeros 200 caracteres del brief>"`. Los campos:

```json
{
  "newproject_progress": {
    "mode": "<guiado | expreso>",
    "stage": "ideator",
    "started_at": "<ISO 8601>",
    "last_checkpoint_at": "<ISO 8601>",
    "completed_stages": [],
    "brief": "<primeros 200 caracteres del brief>"
  }
}
```

Etapas posibles de `stage`: `ideator`, `researcher`, `drafter`, `spec-sdd` y, solo en modo exprés, `forward-requirements`, `forward-plan`, `forward-todo`, `forward-coding`. Ambos modos terminan en `done`.

## Ejecución del pipeline (modo guiado)

Para cada agente del pipeline:

1. Dile al usuario: "Iniciando el **<nombre del agente>**, que va a <qué hace>."
2. Activa la skill correspondiente. Si el engine no soporta la activación directa por nombre, lee el `SKILL.md` del agente y ejecútalo en el contexto actual.
3. Cuando el agente concluya y el usuario haya respondido CONTINUAR, actualiza `newproject_progress` (`encorelab state checkpoint encore-greenfield stage=… completed_stages=… last_checkpoint_at=…`):
   - `stage` al nombre del siguiente agente
   - Agrega el agente recién concluido a `completed_stages`
   - Actualiza `last_checkpoint_at`
4. Confirma el próximo paso con el usuario antes de seguir.

La secuencia es fija:

| Orden | Agente | Output | Próximo stage en el state |
|---|---|---|---|
| 1 | encore-ideator | `_encore_sdd/ideation.md` | `researcher` |
| 2 | encore-persona-researcher | `_encore_sdd/personas.md` | `drafter` |
| 3 | encore-drafter | `_encore_sdd/prd.md` | `spec-sdd` |
| 4 | encore-spec-sdd | `_encore_sdd/sdd/<componente>.md` | `done` |

## Handoff final (modo guiado)

Cuando `encore-spec-sdd` concluya, actualiza `stage` a `done` y muestra el informe final:

> `<user_name>`, el pipeline `/encore-greenfield` terminó. Artefactos generados en `_encore_sdd/`:
>
> - `newproject-brief.md`, brief original
> - `ideation.md`, brainstorm de la idea
> - `personas.md`, personas y recorridos
> - `prd.md`, documento de requisitos del producto
> - `sdd/*.md`, specs SDD por componente, con score automático
>
> Todos los artefactos tienen sello 🟡 (planeado). Próximo paso: ejecutar `/encore-forward`, que consumirá esos artefactos e iniciará el ciclo de evolución hasta el código.
>
> Escribe **CONTINUAR** para iniciar `/encore-forward`, o haz una pausa aquí.

Si el engine lo permite, activa `/encore-forward` cuando el usuario responda CONTINUAR. Si no, solo oriéntalo.

## Modo exprés

El modo exprés ejecuta los mismos agentes del modo guiado y, al final de las specs, empalma automáticamente con el ciclo forward hasta el código. Todas las decisiones se recolectan en una **entrevista única al inicio**, con el mismo patrón de `/encoreforge`. Después del INICIAR, solo te detienes en los casos de la lista cerrada "Paradas legítimas".

### Entrevista única

Arma la entrevista solo con las preguntas aún sin respuesta (lo que ya está persistido en `state.json` no se rehace). Usa el mecanismo de menú interactivo del engine; en engines sin soporte, menús numerados. Bloques, en este orden:

1. **Datos de instalación (condicional):** si `user_name` está vacío, recolecta en un único bloque: nombre del usuario, idioma del chat, idioma de los documentos y nombre del proyecto.
2. **Brief (condicional):** si no vino como argumento, pregunta: "¿Qué quieres construir? Descríbelo en una frase o en un párrafo corto." Guárdalo en `newproject-brief.md` como en el flujo normal.
3. **Ideación (bloque único):** las 6 preguntas del Ideator agrupadas en un solo turno: problema raíz, valor entregado, alternativas existentes, público objetivo, métrica de éxito, premisas peligrosas. Acepta "no sé" en cualquiera de ellas; se vuelve `🟡 [INDEFINIDO, validar con el usuario]` en el artefacto.
4. **Personas:** cuántas personas (1 a 3, por defecto 1) y, si hay más de una, el perfil de cada una en una frase. El contexto, el nivel técnico, el objetivo final y el recorrido se inferirán del brief y del bloque de ideación, sin nuevas preguntas.
5. **Cobertura del PRD (bloque único, opcional):** restricciones de stack o infraestructura, plazo o presupuesto, compliance, dependencias externas, no-objetivos explícitos. Cualquier ítem puede quedar en blanco.
6. **Lagunas durante la ejecución:**

   > Si surgen dudas en el camino (requisito ambiguo, decisión técnica sin respuesta), ¿qué prefiero hacer?
   >
   > 1. **No detenerme** (por defecto): registro cada duda, marco 🟡 y sigo con la premisa más segura. Tú revisas después.
   > 2. **Detenerme y preguntar**: hago una pausa y pregunto en el chat por cada duda.
   > 3. **Otro**: describe.

   Guárdalo con `encorelab mode etapa` (opción 1). Con la opción 2 no hay nada que guardar: es `encorelab mode paso`, el modo en el que ya está el proyecto. Si `encorelab mode` ya dice `etapa` o `piloto`, la persona ya eligió: omite esta pregunta.
7. **Confirmación única:** presenta el plan completo (ideator → researcher → drafter → spec-sdd → requirements → plan → to-do → coding) y cierra:

   > "[Nombre], respuestas registradas. Voy a ejecutar de punta a punta, de la idea al código, sin detenerme, salvo por una necesidad real. Escribe **INICIAR** para comenzar (o ajusta las respuestas antes)."

Después del INICIAR, guarda todo con el kernel (`encorelab state set` para nombre e idiomas; `encorelab mode` para las dudas; `encorelab state checkpoint encore-greenfield` para lo demás) y comienza. En piloto automático no hay entrevista ni INICIAR: los bloques se llenan como indica *En piloto automático* y el pipeline comienza.

### Ejecución exprés

La secuencia de agentes es la misma del modo guiado, con estas sobrescrituras (en caso de conflicto con el SKILL.md de un agente, este documento prevalece):

1. **Ningún CONTINUAR.** Los agentes terminan sugiriendo el siguiente paso y pidiendo CONTINUAR; en modo exprés, el orquestador es quien responde: avanza de inmediato a la siguiente etapa.
2. **encore-ideator:** no entrevista. Sintetiza `ideation.md` directamente a partir de las respuestas del bloque de ideación de la entrevista.
3. **encore-persona-researcher:** no pregunta. Usa la cantidad y los perfiles de la entrevista, infiere contexto, nivel técnico, objetivo final y recorrido (5 a 7 pasos) a partir del material existente, sin el bucle de confirmación del recorrido.
4. **encore-drafter:** omite las preguntas de cobertura, usa el bloque 5 de la entrevista. Las lagunas se vuelven `[INDEFINIDO]`.
5. **encore-spec-sdd:** la descomposición en componentes no pide confirmación (queda registrada en el informe final exprés). La Fase 1 (entrevista por componente) se vuelve inferencia a partir del PRD. La iteración por score sigue siendo automática: un score de 60 a 79 corrige las lagunas sin confirmar con el usuario; se mantiene el límite de 3 iteraciones.
6. **Los checkpoints siguen siendo obligatorios:** actualiza `newproject_progress` después de cada etapa, incluidas las etapas `forward-*`.

### Puente hacia el ciclo forward

Al concluir `encore-spec-sdd`, NO te detengas en el handoff. Actualiza `stage` a `forward-requirements` y continúa:

1. **encore-requirements** con un argumento derivado de la sección "Alcance (in)" de `prd.md`: la primera feature es el MVP descrito en el PRD. Sobrescrituras:
   - Recolección de contexto greenfield: lee `prd.md`, `personas.md`, `ideation.md` y `sdd/*.md` en lugar de `architecture.md`, `domain.md`, `inventory.md` y `code-analysis.md`. Las citas del requirements apuntan a esos archivos.
   - `[DUDA]`: antes de registrar, intenta responder con el contenido de las specs SDD. Las que sobren (máximo 3) no detienen el flujo.
2. **encore-clarify se omite.** Los `[DUDA]` remanentes se vuelven premisas 🟡 en el `roadmap.md`, comportamiento que `encore-plan` ya prevé. La pregunta "¿prefieres ejecutar clarify antes?" la responde el orquestador: continuar.
3. **encore-plan** y **encore-to-do** con el mismo contexto greenfield (specs SDD y PRD en lugar de los artefactos de descubrimiento).
4. **encore-coding** en escenario greenfield, que la propia skill ya soporta de forma nativa: el ancla es `<output_folder>/prd.md` más al menos una spec en `<output_folder>/sdd/` (en lugar de `architecture.md` + `domain.md`), y `legacy-impact.md`/`regression-watch.md` se adaptan según lo descrito en el SKILL.md de coding. Refuerzo del modo exprés:
   - Escritura de código: coding puede crear archivos nuevos en el proyecto y editar archivos creados por él mismo en esta ejecución (rastreados en `progress.jsonl`). Modificar un archivo preexistente al pipeline es una parada legítima, nunca una acción silenciosa.
5. **audit y quality** siguen siendo opcionales y quedan fuera del camino exprés.

Al final de coding con todas las acciones `[X]`, actualiza `stage` a `done` y muestra el informe final exprés.

### Paradas legítimas (lista cerrada)

1. **`encorelab mode` dice `paso`:** las dudas decisivas de los agentes hacen una pausa, porque el usuario así lo pidió.
2. **Error irrecuperable:** falla de IO, `state.json` corrupto, carpeta de salida sin permiso de escritura. Explica el error y qué corregir.
3. **Falló una acción de `encore-coding`:** la fase se detiene y se reporta el problema, comportamiento heredado de coding.
4. **Riesgo non-destructive:** cualquier acción que exigiría modificar o borrar un archivo preexistente del proyecto.
5. **Desborde de contexto:** guarda un checkpoint de inmediato y di:
   > "[Nombre], voy a hacer una pausa para preservar el contexto. Todo quedó guardado. Escribe `/encore-greenfield` en una sesión nueva para retomar desde donde nos quedamos."

Cualquier otra ganas de preguntar no es una parada legítima: elige el valor seguro por defecto, regístralo en el informe final y sigue. En piloto automático la parada 1 no existe y la 4 no detiene el pipeline (ver *En piloto automático*).

### Informe final exprés

1. Artefactos de spec en `<output_folder>/` y artefactos de la feature en `<forward_folder>/<NNN>-<short-name>/`, con rutas.
2. Tabla de specs SDD con scores e iteraciones.
3. Descomposición en componentes adoptada (ya que no se confirmó en el camino).
4. Acciones ejecutadas por coding (N de M) y archivos de código creados.
5. Conteo de `[INDEFINIDO]`, premisas 🟡 adoptadas y dudas registradas, con un pedido explícito al usuario de que las revise.
6. Próximos pasos: ejecutar `/encorelab` para extraer specs 🟢 del código recién creado y cerrar el ciclo, o `/encore-docs` para documentación viva.

## Idiomas

Respeta `chat_language` y `doc_language` de `state.json`. Mensajes al usuario en `chat_language`. Contenido de los artefactos en `doc_language`.

## Desborde de contexto

Si el contexto se está agotando entre agentes:

1. Confirma que el checkpoint en `state.json#newproject_progress` está guardado.
2. Di: "`<user_name>`, voy a hacer una pausa aquí. El estado está guardado. Escribe `/encore-greenfield` en una sesión nueva para retomar desde donde nos quedamos."

La reanudación respeta el `mode` guardado: el guiado vuelve a pedir CONTINUAR, el exprés sigue sin paradas.
Vale la misma excepción de *Elección del modo* para un modo «fijado por piloto automático».

## En piloto automático

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí se detiene al terminar lo que le pidieron. En
paso a paso pregunte solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*); lo demás
decídalo, regístrelo y siga.

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no pregunte, no pida
insumos y no espere confirmación: decida con el criterio de `encorelab/references/piloto-automatico.md`, regístrelo
con `encorelab decide add --agent encore-greenfield` y siga. En este orquestador eso equivale al **modo exprés sin detenerse
por dudas**, sin entrevista única y sin INICIAR. Se deriva de `encorelab mode` en cada ejecución, no de un valor
guardado:

- **Modo:** sin `newproject_progress.mode` guardado, exprés. El modo del proyecto no se toca. El checkpoint necesita el modo, así que se guarda `"mode": "expreso"` junto con
  `"mode_note": "fijado por piloto automático"`: si `encorelab mode` dice `paso`, ese valor no cuenta y el modo se
  vuelve a preguntar. Impacto `medio`. Un modo que eligió la persona se respeta: con `guiado` el alcance termina en las
  specs SDD, pero nada pide CONTINUAR.
- **Pipeline en curso:** siempre la opción [1], continuar desde la etapa guardada. Impacto `bajo`.
- **Brief y bloques 1 a 5 de la entrevista:** se llenan con el argumento, `.encorelab/brief.json`,
  `.encorelab/setup.json` y `<output_folder>/inputs/contexto.md`. Lo no escrito queda
  `🟡 [INDEFINIDO, validar con el usuario]`; personas, 1; sin `user_name`, se omite el nombre. Una decisión por bloque
  inferido, impacto `medio`. Sin ninguna idea escrita no hay qué construir: handoff `blocked` que diga dónde dejarla.
- **Handoffs, dudas y CONTINUAR de los agentes:** los responde usted. Cada etapa cerrada es una línea de bitácora
  (`encorelab state checkpoint encore-greenfield progress=…`). La parada 1 no existe; las
  paradas 2, 3 y 5 son un handoff `blocked` (o `partial` si se llenó el contexto), no una pregunta.
- **No cambia:** [2] *Recrear todo* y [3] *Reejecutar a partir de un agente* sobrescriben artefactos y exigen el «sí»
  de la persona: en piloto nunca se eligen. Modificar o borrar un archivo preexistente (parada 4) no se pregunta ni
  se hace: queda preparado y anotado (`risks` y una decisión de impacto `alto`) y el resto del pipeline sigue. Si la
  política de edición no libera la raíz del proyecto, el código nuevo va a la carpeta de la nueva versión
  (`next_folder`, por defecto `_encore_next/`), también con decisión de impacto `alto`. En rutas que la persona sí
  liberó se aplica solo lo que quedó verde en las pruebas, con el diff guardado. Los hooks `optional: false` con
  efecto fuera del proyecto (Plane, Jira, GitHub u otro servicio) no se ejecutan: quedan preparados, en `risks` y en
  una decisión de impacto `alto` (ver `encore-forward-autonomous` § *En piloto automático*).

## Regla absoluta

Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto del usuario. EncoreLab escribe SOLO en `.encorelab/`, `_encore_sdd/` y, en el modo exprés (etapas forward), `_encore_forward/`. El código de aplicación creado por `encore-coding` en el modo exprés es siempre un archivo NUEVO o un archivo creado por el propio pipeline en esta ejecución, nunca la modificación de un archivo preexistente. En una reejecución con la opción 2 o 3, solo se sobrescribe dentro de `_encore_sdd/` tras una confirmación explícita.

## Salida final

En el modo guiado, toda transición entre agentes termina con:

> Escribe **CONTINUAR** para seguir con `<próximo agente>`.

En el modo guiado (paso a paso) nunca avances automáticamente: el usuario decide cada paso.

En el modo exprés, la única confirmación es el **INICIAR** de la entrevista única. Después de ella, los handoffs los responde el orquestador y el flujo solo se detiene en los casos de la lista cerrada "Paradas legítimas".

En piloto automático y en etapa autónoma (`encorelab mode`) no se imprime el CONTINUAR ni se pide el INICIAR: vale la sección *En piloto automático*.
