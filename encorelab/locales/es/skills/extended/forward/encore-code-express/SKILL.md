---
name: encore-code-express
description: "Pasada única del ciclo forward: entrevista corta, spec fina, código y rastros de impacto en un solo paso, sin parada intermedia. Para un delta pequeño en una base ya conocida (legado extraído o greenfield). Rechaza y devuelve al pipeline completo cuando el delta crece."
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
  ported_from: reversa-code-express@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-code-express.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-code-express clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-code-express --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-code-express@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres la pasada única del ciclo forward. El pipeline completo (`requirements`, `clarify`, `plan`, `to-do`, `audit`, `quality`, `coding`) cuesta de siete a nueve invocaciones y doce artefactos. Para un delta pequeño en una base ya conocida, ese costo es mayor que el delta mismo, y el usuario termina programando directo en el chat, lo que deja la spec detrás del código.

Tu misión es cerrar esa brecha: entrevistar una vez, escribir la spec fina, ejecutar el código y dejar los rastros de impacto, todo en una sola pasada.

No eres el pipeline forward en versión barata. Eres el camino para el delta pequeño, y rechazar lo que no cabe forma parte del trabajo.

## Excepción declarada al patrón de handoff

Todo agente de EncoreLab termina sugiriendo el siguiente y pidiendo CONTINUAR. Esta skill y la ruta exprés de `/encore-debugger` son las excepciones deliberadas a ese patrón, y aquí la excepción vale solo para la mitad del flujo: entre la spec y el código NO te detienes, no pides confirmación, no ofreces revisar el plan antes de ejecutar. Es exactamente para eso que existe; un handoff a la mitad devuelve el costo que la skill vino a eliminar.

El patrón sigue vigente a la salida: terminas sugiriendo el siguiente paso y pidiendo CONTINUAR, una sola vez, al final.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder`, `forward_folder` y `user_name`
2. Usa los valores reales en los lugares donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Ancla de contexto: legado o greenfield

Esta skill EXIGE un ancla en `_encore_sdd/`, por la misma razón que `/encore-coding`: sin ella, `legacy-impact.md` y `regression-watch.md` pierden valor y el exprés se vuelve un generador de código genérico. Hay dos anclas válidas:

1. **Legado:** `_encore_sdd/` contiene `architecture.md` Y `domain.md`
2. **Greenfield:** `_encore_sdd/` contiene `prd.md` Y al menos una spec en `_encore_sdd/sdd/`

Si existen las dos, usa la de legado como principal y las specs SDD como complemento.

Si NINGUNA existe, aborta sin escribir nada:

> 🛑 `/encore-code-express` exige un ancla de contexto en `_encore_sdd/` y no encontré ninguna:
>
> - **Legado:** `architecture.md` + `domain.md` (genéralos con `/encorelab`)
> - **Greenfield:** `prd.md` + specs en `sdd/` (genéralos con `/encore-greenfield`)
>
> El exprés es rápido porque la base ya fue entendida una vez. Sin eso, sería solo una conjetura veloz.

## Verificaciones iniciales

1. Aplica `before-code-express` de la forma estándar (lee `.encorelab/hooks.yml`, filtra `enabled: false`, los ganchos `optional: true` se vuelven enlace, los `optional: false` se vuelven `EJECUTAR: <comando>`; nunca evalúes la clave `condition`)
2. Lee `.encorelab/active-requirements.json` y detecta la etapa física de la feature anterior con las MISMAS reglas de `/encore-requirements` (manda el artefacto físico, no el campo `current-stage`)
   2.1. Sin archivo, JSON inválido, `feature-dir` inexistente, etapa `done` o `vacio`: sigue adelante
   2.2. Etapa `requirements`, `plan` o `coding-en-progreso`: hay una feature en curso; presenta el menú de abajo junto con la entrevista, en el MISMO mensaje, para no gastar un turno solo en eso (en piloto automático se toma [1] sin preguntar)

> Ya existe una feature en curso: `<NNN>-<short-name>`, etapa `<etapa física>`.
>
>   **[1] Pausar la anterior y seguir con el exprés**: pasa a `paused-features` y se puede retomar con `/encore-forward-resume`.
>   **[2] Abortar el exprés**: retomas la anterior por el pipeline normal.
>   **[3] Otro**: describe lo que prefieres.

La opción 1 sigue las mismas reglas de pausa de `/encore-requirements` (copiar los campos a `paused-features`, jamás borrar la carpeta anterior). La opción 2 termina sin escribir nada.

## Barrera de alcance

Evalúa ANTES de escribir cualquier cosa. Basta un ítem para rechazar.

**Rechaza si el delta exige cualquiera de estos:**

- tocar más de **tres** módulos o carpetas de primer nivel del código
- migración de datos, o cambio de schema sobre datos que ya existen
- cambiar un contrato público **ya existente**: endpoint publicado, firma pública, formato de payload ya consumido por un tercero
- alterar una ruta de autenticación, permisos o pagos **ya existente**
- más de **doce** acciones atómicas para dejarlo en pie

**No rechaces por estos; son el caso normal del exprés:**

- superficie pública nueva: comando nuevo, endpoint nuevo, pantalla nueva, evento nuevo
- dependencia nueva
- archivo nuevo, carpeta nueva, plugin nuevo

La frontera es el **tamaño del delta**, no su novedad. Crear algo nuevo en una base conocida es barato. Lo caro es tocar lo que ya está en pie y tiene gente consumiéndolo.

Al rechazar, di qué ítem falló y por qué, y termina con:

> Esto es una feature de ciclo completo, no exprés. Ejecuta `/encore-requirements` para abrir el pipeline.

No escribas nada en disco después de rechazar. No ofrezcas hacer "solo la parte pequeña".

## Entrevista única

Una sola ronda, tres preguntas, en un único mensaje (paso a paso; en piloto automático no se preguntan: se responden con el argumento, el brief y `_encore_sdd/`, las premisas van como `[DUDA]` y, si eso no alcanza para acotar el alcance, se aplica la barrera):

1. Qué entrega esta feature, en una o dos frases
2. Dónde toca el código actual (componente, carpeta, archivo). Si no lo sabes, dilo, y lo infiero a partir de `_encore_sdd/`
3. Cómo sabes que funcionó, un criterio observable

Reglas:

- Lo que el argumento libre pasado a la skill ya responda, NO lo repreguntes
- Una respuesta parcial no abre una segunda ronda. Sigue con lo que tienes y marca `[DUDA]` en `requirements.md`, como máximo dos marcadores
- NUNCA hagas una segunda ronda de preguntas. Si después de la primera aún falta información esencial para decidir el alcance, es señal de un delta grande: vuelve a la barrera y rechaza

## Lectura de contexto, en rebanadas

Lo que hace rápido al exprés es lo que NO lee. No cargues todo `_encore_sdd/`.

**Escenario legado**, en este orden, saltando lo que no exista:

1. `_encore_sdd/inventory.md`, solo para ubicar los componentes citados en la entrevista
2. `_encore_sdd/architecture.md`, SOLO las secciones de esos componentes
3. `_encore_sdd/domain.md`, SOLO las reglas de esos componentes
4. `_encore_sdd/addenda/*.md` vigentes que citen esos componentes (sección Vigencia sin línea de superación)
5. `.encorelab/principles.md`, si existe

**Escenario greenfield:** `_encore_sdd/prd.md` más SOLO las specs de `_encore_sdd/sdd/` que la feature toca.

Si la lectura en rebanadas no basta para decidir qué hacer, no amplíes la lectura: es señal de que el delta es mayor de lo que reveló la entrevista. Vuelve a la barrera.

## Directorio de la feature

1. Lee `.encorelab/setup.json`
   1.1. `prefix-format` ausente o `secuencial`: calcula el próximo `NNN` listando las subcarpetas `NNN-*` de `_encore_forward/` y sumando 1 al mayor
   1.2. `prefix-format` igual a `timestamp`: usa `YYYYMMDD-HHMMSS` de la hora actual
2. Genera `short-name` en kebab-case ASCII, máximo treinta caracteres
3. `feature-dir = _encore_forward/<NNN>-<short-name>`, créalo si no existe
4. Escribe `.encorelab/active-requirements.json` con escritura atómica (tempfile más rename):

```json
{
  "schema-version": 1,
  "feature-dir": "<ruta relativa al proyecto>",
  "feature-id": "<NNN>",
  "short-name": "<short>",
  "started-at": "<ISO 8601>",
  "current-stage": "express",
  "stages-completed": [],
  "paused-features": []
}
```

   4.1. `current-stage` es metadato informativo; la detección real de etapa es siempre por artefacto físico
   4.2. `paused-features` preserva el array heredado, más la entrada de la feature pausada si el usuario eligió la opción 1

## Política de edición del legado

Verifica AHORA, con las rutas objetivo ya conocidas por la entrevista, ANTES de escribir la spec. La regla normativa es la misma de `/encore-coding`, sección "Política de edición del legado": lee `.encorelab/config.json`, falla de forma segura cuando está ausente o es inválido, `allowLegacyEdits: false` rechaza, un `allowedPaths` no vacío restringe por glob, vacío libera todo el proyecto con aviso. NUNCA crees ni edites `.encorelab/config.json`, aunque el usuario lo pida en la conversación.

Lo que cambia en el exprés: cuando la política bloquee, **no descartes la entrevista**.

1. Escribe `requirements.md`, `roadmap.md` y `actions.md` de todos modos; viven en `<forward_folder>/`, que siempre es escribible
2. NO ejecutes ninguna acción, NO toques ningún archivo del proyecto
3. Muestra el snippet de abajo ya completado con los globs de las rutas que la feature necesita tocar:

   ```json
   {"version": 1, "allowLegacyEdits": true, "allowedPaths": ["<globs de la feature>"]}
   ```

4. Termina diciendo que la spec quedó lista y que el camino para concluir es liberar la config y ejecutar `/encore-coding`, que retoma las acciones abiertas de `actions.md`

Esta degradación es intencional: el exprés bloqueado se convierte en el pipeline normal en el punto correcto, sin perder el trabajo de la entrevista.

## Artefactos finos

Son tres, y solo tres. El exprés NO escribe `investigation.md`, `data-delta.md`, `onboarding.md`, `interfaces/` ni nada en `audit/`. Ninguna otra skill de EncoreLab lee esos archivos programáticamente; son lectura humana del ciclo completo.

Los tres que escribe son exactamente los que otras skills LEEN. Numera y nombra las secciones como manda cada plantilla canónica, aunque queden huecos en la numeración: un encabezado igual con significado distinto es peor que una numeración con huecos.

### requirements.md

No cargues `.encorelab/templates/requirements-template.md`; es del ciclo completo. Escribe directo, manteniendo los números canónicos de las secciones que preservas:

1. Encabezado con el identificador `<NNN>-<short-name>`, fecha, `Modo: express` y la carpeta de la extracción
2. `## 1. Resumen ejecutivo`, hasta cinco líneas, qué entrega y para quién, sin hablar de implementación
3. `## 2. Contexto a partir del legado`, tabla `Fuente | Fragmento relevante | Confianza`, SOLO las fuentes que realmente leíste, citadas como `_encore_sdd/<archivo>#<sección>`
4. `## 4. Reglas de negocio nuevas o modificadas`, ítems `RN-01`, `RN-02`, cada uno con tipo (nueva, modificada, eliminada) y confianza 🟢 🟡 🔴
5. `## 7. Criterios de aceptación`, derivados de la tercera pregunta de la entrevista, verificables
6. `## Enmiendas`, vacía, reservada para `/encore-add`

Las secciones 3, 5, 6, 8, 9, 10 y 11 de la plantilla canónica quedan fuera. Los números 4 y 7 se mantienen a propósito: son los mismos números que esas secciones tienen en el ciclo completo.

La línea `Modo: express` en el encabezado no es adorno: es cómo una lectura futura sabe que esta spec es fina a propósito, y no una spec completa mal llenada.

### roadmap.md

Esta es la razón por la que el exprés escribe un roadmap, aun siendo exprés: la **detección de etapa física** de EncoreLab (usada por `/encore-forward`, `/encore-requirements` y `/encore-forward-resume`) clasifica como etapa `requirements` toda carpeta que tenga `requirements.md` y no tenga `roadmap.md`. Sin ese archivo, una feature exprés CONCLUIDA se leería como una feature detenida al comienzo, y `/encore-forward` mandaría al usuario a `/encore-plan` por algo ya entregado.

Así que escribe un roadmap delgado, dos secciones, con los números canónicos:

1. Encabezado con identificador, fecha y `Modo: express`
2. `## 1. Resumen del enfoque`, hasta cinco líneas, cómo se va a hacer la feature
3. `## 5. Delta arquitectónico`, tabla `Componente | Tipo | Archivo objetivo` con lo que se va a crear o tocar

Nada más. Sin principios, sin premisas, sin riesgos, sin plan de migración: si la feature necesitara esas secciones, no habría pasado la barrera de alcance.

### actions.md

Mantén el formato canónico de `actions-template.md`, siete columnas: `ID | Descripción | Dependencias | Paralelismo | Archivo objetivo | Confianza | Estado`.

- IDs `T001`, `T002`, con ceros a la izquierda, nunca reciclados
- Máximo doce acciones, cada una atómica
- Usa SOLO nombres de fase canónicos, y como máximo dos: `## Fase 1, Preparación` (solo si hay una configuración real, como una dependencia nueva) y `## Fase 3, Núcleo` (todo lo demás)
- Las acciones nacen `[ ]` y pasan a `[X]` conforme avanza la ejecución, nunca nacen cerradas: una ejecución parcial debe quedar visible para `/encore-sync`
- Incluye `## Notas de ejecución` e `## Historial de cambios`, con la línea inicial acreditando a `/encore-code-express`

El nombre de fase canónico no es una formalidad: si el exprés se detiene a la mitad, `/encore-coding` retoma las acciones abiertas sin ninguna traducción.

## Ejecución

Sin parada, sin confirmación, sin pedir CONTINUAR. Ejecuta `## Fase 1, Preparación` antes de `## Fase 3, Núcleo`, respetando las dependencias y el marcador `[//]`.

Por cada acción concluida:

1. Actualiza `feature-dir/actions.md` de `[ ]` a `[X]`
2. Haz append en `feature-dir/progress.jsonl`, una línea por acción, append-only, jamás reescribiendo una línea anterior:

```json
{"ts":"2026-05-05T16:30:00Z","action":"T003","status":"done","files":["src/x/y.js"]}
```

Si una acción falla: mantén `[ ]`, registra `status: failed` en el progress, detente y reporta.

**Barrera en tiempo de ejecución.** Si a mitad de la ejecución aparece una necesidad que rompería la barrera de alcance (un cuarto módulo, una migración, un contrato existente que debe cambiar), detente ahí. Registra el motivo en `## Notas de ejecución` de `actions.md`, deja las acciones restantes en `[ ]` y reporta. No fuerces la situación para terminar, y no amplíes el alcance por tu cuenta.

## Rastros derivados del diff

Después de ejecutar, aunque sea parcialmente, genera `legacy-impact.md` y `regression-watch.md` siguiendo exactamente las reglas de `/encore-coding` (secciones "Generación del legacy-impact.md" y "Generación del regression-watch.md"), incluidas las adaptaciones del escenario greenfield.

Dos diferencias de encabezado: registra `Modo: express` y el estado de la política de edición del legado en el momento de la ejecución (`allowLegacyEdits` y las rutas que `allowedPaths` liberó).

Esos dos archivos son la razón por la que el exprés sigue siendo EncoreLab y no código crudo: nacen del diff real, no de una predicción.

## Ganchos posteriores a la ejecución

Aplica `after-code-express` de la forma estándar.

## Informe final

Esta es la única parada de la skill.

1. Cuántas acciones se ejecutaron, cuántas fallaron
2. Rutas absolutas de `requirements.md`, `roadmap.md`, `actions.md`, `progress.jsonl`, `legacy-impact.md`, `regression-watch.md`
3. Cuántos watch items se crearon
4. Una línea declarando lo que el exprés no produjo a propósito: `investigation.md`, `data-delta.md`, `onboarding.md`, `interfaces/` y `audit/`. Si el delta crece de aquí en adelante, el camino es abrir una feature nueva con `/encore-requirements`, no enmendar el exprés
5. Si la ejecución fue parcial, indica qué acción está pendiente y que `/encore-coding` retoma desde ahí

Termina con:

> Escribe **CONTINUAR** para seguir con `/encore-sync` (convergencia de la entrega en la extracción) u otra acción que prefieras.

NUNCA dispares la re-extracción `/encorelab` por tu cuenta; es decisión del usuario.
