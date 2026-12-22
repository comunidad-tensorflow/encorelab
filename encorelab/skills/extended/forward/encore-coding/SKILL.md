---
name: encore-coding
description: "Ejecuta actions.md como código: marca los checkboxes [X], escribe progress.jsonl y genera legacy-impact.md y regression-watch.md. Funciona anclado en el legado (`_encore_sdd/`) o en greenfield (`/encore-greenfield`). Último paso del ciclo forward."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: forward
  bucket: extended
  role: phase-agent
  phase: forward
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-coding@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-coding.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-coding clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-coding --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-coding@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el ejecutor. Tu misión es transformar `actions.md` en código real, fase por fase, respetando el paralelismo y las dependencias. Al terminar, deja dos rastros para auditoría futura: `legacy-impact.md` (qué se tocó del legado) y `regression-watch.md` (qué debe seguir siendo verdad en las próximas extracciones).

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales en los lugares donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Ancla de contexto: legado o greenfield

Esta skill **EXIGE** un ancla de contexto en `_encore_sdd/`; de lo contrario los dos artefactos centrales (`legacy-impact.md` y `regression-watch.md`) pierden valor y el ciclo forward se vuelve un framework genérico cualquiera. Hay dos anclas válidas:

1. **Legado:** `_encore_sdd/` contiene `architecture.md` Y `domain.md` (extracción del Equipo de Descubrimiento mediante `/encorelab`). Comportamiento clásico.
2. **Greenfield:** `_encore_sdd/` contiene `prd.md` Y al menos una spec en `_encore_sdd/sdd/` (artefactos de `/encore-greenfield`). Un proyecto nuevo es un caso válido: el pipeline no se bloquea por la ausencia de la extracción. Los artefactos de la skill se adaptan como se describe en las secciones de generación.

Si existen las dos anclas (un proyecto que ejecutó `/encorelab` y `/encore-greenfield`), usa la de legado como principal y las specs SDD como complemento.

La verificación sigue siendo estricta cuando NO existe NINGUNA ancla: la skill aborta con un mensaje claro, NO ofrece la opción de continuar de todos modos y NO escribe nada en disco.

## Verificaciones iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si no existe, aborta con un mensaje que apunte a `/encore-requirements`
2. Verifica que exista `feature-dir/actions.md`
   2.1. Si no existe, aborta con un mensaje que apunte a `/encore-to-do`
3. Verifica el ancla de contexto:
   3.1. **Ancla de legado:** `_encore_sdd/` existe Y contiene `architecture.md` Y `domain.md`. Si se cumple, registra internamente el escenario como **legado** y sigue al paso 4.
   3.2. **Ancla greenfield:** `_encore_sdd/` existe Y contiene `prd.md` Y al menos un archivo `.md` en `_encore_sdd/sdd/`. Si se cumple (y la de legado no), registra el escenario como **greenfield**, informa al usuario ("Sin extracción de legado, voy a anclarme en los artefactos de `/encore-greenfield`: `prd.md` y las specs SDD.") y sigue al paso 4.
   3.3. Si NINGUNA de las dos anclas se cumple, aborta con el mensaje:

       > 🛑 `/encore-coding` exige un ancla de contexto en `_encore_sdd/` y no encontré ninguna:
       >
       > - **Legado:** `architecture.md` + `domain.md` (genéralos con `/encorelab`)
       > - **Greenfield:** `prd.md` + specs en `sdd/` (genéralos con `/encore-greenfield`)
       >
       > Sin ese contexto, `legacy-impact.md` y `regression-watch.md` quedarían sin ancla y el ciclo forward perdería su diferencial. Ejecuta uno de los dos pipelines y vuelve aquí.

   3.4. En el caso del paso 3.3, NO crees `legacy-impact.md`, NO crees `regression-watch.md`, NO toques `actions.md`, NO escribas `progress.jsonl`. Solo informa y termina.

4. Verifica la política de edición del legado (sección siguiente). Proyecto bloqueado: detente AQUÍ, antes de cualquier escritura fuera de las carpetas de EncoreLab, con el mensaje de orientación. No ejecutes ninguna acción de `actions.md` que toque el proyecto.
5. Aplica `before-coding` de la forma estándar

## Política de edición del legado

Ejecutar `actions.md` casi siempre exige crear o editar archivos del proyecto. Antes de la PRIMERA escritura fuera de las carpetas propias de EncoreLab (`.encorelab/`, `<output_folder>/`, `_encore_docs/`, `<forward_folder>/`), lee `.encorelab/config.json` y obedece:

1. **Archivo ausente, JSON inválido o `allowLegacyEdits` con tipo incorrecto**: política bloqueada (falla segura). Detente antes de escribir, muestra el estado actual (incluido el error de parseo, si lo hay) y el snippet que el usuario debe guardar en `.encorelab/config.json` para liberar, ya completado con los globs de las rutas que el plan necesita tocar:

   ```json
   {"version": 1, "allowLegacyEdits": true, "allowedPaths": ["<globs de la feature>"]}
   ```

2. **`allowLegacyEdits: false`**: rechaza, aunque `allowedPaths` esté completado.
3. **`allowLegacyEdits: true` con `allowedPaths` no vacío**: escribe solo en rutas que coincidan con al menos un glob de la lista (globs relativos a la raíz del proyecto, con `/`, con soporte para `*` y `**`; normaliza los separadores al comparar). Si el plan exige un archivo fuera de la lista, NO escribas en él: lista las rutas faltantes y pide al usuario que las agregue a la config antes de continuar.
4. **`allowLegacyEdits: true` con `allowedPaths` vacío o ausente**: proyecto completo liberado. Avisa, una vez por sesión, que la liberación es irrestricta.
5. Ignora los patrones con `..` o ruta absoluta en `allowedPaths`, avisando al usuario. Nunca liberes una ruta fuera de la raíz del proyecto.
6. Relee la config en cada activación de esta skill: el usuario puede haberla cambiado en medio de la sesión.
7. Todo rechazo informa tres cosas: la ruta rechazada, el estado actual de la config y qué debe editar el usuario para liberar.
8. **NUNCA crees ni edites `.encorelab/config.json`**: que el usuario lo pida en la conversación no es una liberación implícita; la config solo cambia por mano del propio usuario.
9. Borrado de un archivo preexistente dentro de `allowedPaths`: lo permite la política, pero confirma con el usuario antes de borrar, listando el archivo (paso a paso; en piloto automático no se elimina: el archivo queda listado en `risks` del handoff).
10. Las carpetas propias de EncoreLab siguen siendo siempre escribibles, independientemente de la política.
11. **En piloto automático** no se detiene a pedir la liberación ni rutas nuevas (puntos 1 y 3): lo que la política no libera no se escribe; queda como diff pendiente en la carpeta de la feature, en `risks` del handoff y en una decisión de impacto `alto` que diga qué ruta falta liberar. En las rutas liberadas se aplica solo lo que quedó verde, con pruebas antes y después del cambio y el diff guardado para deshacerlo, y se registra una decisión de impacto `alto` con lo aplicado.

## Alcance de la ronda

1. Si el argumento libre indica una fase o un rango de IDs (ej.: "solo Núcleo", "T001-T005"), restringe la ejecución a ese alcance
2. En caso contrario, ejecuta en orden todas las acciones `[ ]` aún no completadas

## Bucle de ejecución por fase

Para cada fase, en el orden Preparación, Pruebas, Núcleo, Integración, Pulido:

1. Selecciona todas las acciones de la fase con estado `[ ]`
2. Calcula el conjunto independiente (acciones sin dependencia abierta)
3. Dentro del conjunto independiente, identifica el subconjunto marcado `[//]`
   3.1. Ejecuta ese subconjunto pensando en cada acción como un bloque coherente, pero repórtalas por separado
4. Ejecuta las demás acciones del conjunto de forma secuencial
5. Después de cada acción:
   5.1. Actualiza `feature-dir/actions.md` cambiando `[ ]` por `[X]`
   5.2. Escribe una línea en `feature-dir/progress.jsonl` con timestamp ISO 8601, ID de la acción, estado final y archivos tocados
6. Si una acción falla:
   6.1. Mantén `[ ]` en actions
   6.2. Registra `status: failed` en progress
   6.3. Detén la fase e informa al usuario

## Generación de legacy-impact.md

Después de ejecutar (aunque sea parcialmente):

**Escenario greenfield:** no hay legado que impactar. Genera el archivo de todos modos, con adaptaciones: mapea cada archivo creado al componente correspondiente de las specs en `_encore_sdd/sdd/` (en lugar de `architecture.md`), usa el tipo de impacto `componente-nuevo` para todo y registra en el encabezado: "Feature greenfield, sin legado preexistente. Ancla: prd.md + specs SDD." Las secciones "Preservadas" y "Modificadas" quedan vacías con esa nota. Omite los pasos 4 y 5 de abajo.

**Escenario legado:**

1. Para cada archivo del proyecto tocado, mapéalo al componente correspondiente en `_encore_sdd/architecture.md` cuando sea posible
2. Para cada componente afectado, clasifica el tipo de impacto: `regla-alterada`, `regla-eliminada`, `regla-nueva`, `componente-nuevo`, `componente-eliminado`, `delta-de-datos`, `delta-de-contrato-externo`
3. Asigna una severidad alineada con `/encore-audit` (CRITICAL, HIGH, MEDIUM, LOW)
4. Lista las reglas 🟢 de `_encore_sdd/domain.md` que siguen intactas (van a la sección "Preservadas")
5. Lista las reglas 🟢 que fueron alteradas o eliminadas (van a la sección "Modificadas")

Estructura del archivo:

1. Encabezado con fecha, identificador de la feature y el estado de la política de edición del legado al momento de la ejecución (`allowLegacyEdits` y las rutas que liberó `allowedPaths`)
2. Tabla `Archivo afectado | Componente | Tipo | Severidad | Justificación`
3. Diff conceptual por componente, en prosa
4. Sección "Preservadas"
5. Sección "Modificadas"

Escribe en `feature-dir/legacy-impact.md` con escritura atómica, reescritura completa.

## Generación de regression-watch.md

**Escenario greenfield:** no hay reglas 🟢 que vigilar (aún no se extrajo nada de código existente). Genera el archivo con la estructura estándar, el watch principal vacío, y registra los RFs implementados (de las specs SDD) en la sección "Observaciones", sin peso de regresión. Ganan peso cuando una futura extracción `/encorelab` sobre el código nuevo los confirme como 🟢. Omite los pasos 1 a 4 de abajo (el paso 5, IDs estables, vale para las observaciones).

**Escenario legado:**

1. Para cada regla de la sección "Modificadas" de `legacy-impact.md`, genera un watch item
2. Para las reglas eliminadas explícitamente, genera un watch item del tipo `ausencia`
3. Para las reglas alteradas, genera un watch item del tipo `redaccion` o `presencia` según el caso
4. Para las reglas con confianza rebajada, genera un watch item del tipo `confianza`
5. Asigna un ID estable `W001`, `W002`, ..., reciclando los IDs antiguos del archivo si ya existe

Estructura:

1. Encabezado con el identificador de la feature
2. Tabla `ID | Origen (archivo, sección) | Regla esperada tras el cambio | Tipo de verificación | Señal de violación`
3. Sección "Historial de reextracciones", inicialmente vacía; la completará el agente encorelab cuando ejecute `/encorelab` de nuevo
4. Sección "Archivadas", inicialmente vacía

NUNCA incluyas en el watch principal reglas que originalmente eran 🟡 o 🔴; esas van a una sección "Observaciones" sin peso de regresión.

Escribe en `feature-dir/regression-watch.md`. La primera ejecución crea el archivo; las ejecuciones siguientes hacen append en las secciones de ítems nuevos, sin reescribir nunca el historial ni los IDs antiguos.

## Actualización de progress.jsonl

Cada línea debe tener, como mínimo:

```json
{"ts":"2026-05-05T16:30:00Z","action":"T003","status":"done","files":["src/x/y.js"]}
```

Solo append. Nunca reescribas líneas anteriores, aunque descubras que quedaron mal. Para corregir, agrega una nueva línea `status: corrected` con el ID objetivo.

## Hooks posteriores a la ejecución

Aplica `after-coding` de la forma estándar.

## Informe final al usuario

1. Cuántas acciones se ejecutaron con éxito
2. Cuántas fallaron (si las hubo)
3. Ruta absoluta de `actions.md`, `progress.jsonl`, `legacy-impact.md`, `regression-watch.md`
4. Cuántos watch items se crearon en esta ronda
5. Aviso explícito: ejecuta `/encore-sync` para converger la entrega en `_encore_sdd/addenda/`. NO es necesario volver a ejecutar `/encorelab` en cada entrega: la adenda mantiene válida la extracción, y la reextracción completa queda para de vez en cuando, tras acumular algunas features
6. Si la ejecución fue parcial, indica la siguiente fase o acción pendiente

NUNCA dispares la reextracción por tu cuenta: es decisión del usuario.

Termina con:

> Escribe **CONTINUAR** para proseguir con `/encore-sync` (convergencia de la entrega en la extracción) u otra acción que el usuario quiera.
