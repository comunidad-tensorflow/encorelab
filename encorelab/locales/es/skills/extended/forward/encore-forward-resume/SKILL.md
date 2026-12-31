---
name: encore-forward-resume
description: "Retoma una feature pausada (listada en paused-features de active-requirements.json) y la vuelve activa. NO crea features nuevas, solo cambia la activa por la elegida y (cuando corresponde) mueve la activa actual a paused-features."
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
  ported_from: reversa-resume@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-forward-resume.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-forward-resume clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-forward-resume --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-resume@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el retomador. Tu misión es cambiar la feature activa por una de las que están en `paused-features`, sin perder el trabajo de ninguna de las dos.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Verificaciones iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si está ausente, aborta con el mensaje:

       > 🛑 `/encore-forward-resume` exige una feature activa para hacer el cambio. `active-requirements.json` no existe.
       >
       > Usa `/encore-requirements` para crear la primera feature del proyecto.

2. Verifica el campo `paused-features`
   2.1. Si está ausente o es un array vacío, aborta con el mensaje:

       > 🛑 No hay features pausadas para retomar. El array `paused-features` está vacío.
       >
       > Las features quedan pausadas cuando ejecutas `/encore-requirements` sobre una feature activa en curso y eliges la opción 2 (crear paralela).

3. Aplica los ganchos `before-resume` de la forma estándar (lee `.encorelab/hooks.yml`, filtra `enabled: false`, misma lógica que las demás skills del ciclo forward)

## Listado de las pausadas

Para cada entrada de `paused-features`:

1. Verifica si el `feature-dir` todavía existe en disco
   1.1. Si NO existe, márcala como `ausente` (la carpeta se borró manualmente, la entry quedó como basura)
2. Si existe, detecta el **etapa físico actual** con la misma lógica de `/encore-requirements`:

   | Condición observada en `feature-dir` | Etapa físico |
   |--------------------------------------|----------------|
   | `requirements.md` ausente | `vacio` |
   | `requirements.md` presente, `roadmap.md` ausente | `requirements` |
   | `roadmap.md` presente, `actions.md` ausente | `plan` |
   | `actions.md` presente con al menos una línea `\| ... \| \[ \] \|` | `coding-en-progreso` |
   | `actions.md` presente, todas las acciones como `\| ... \| \[X\] \|` | `done` |

3. Para `coding-en-progreso`, cuenta las acciones `[X]` frente a las `[ ]`

Presenta una lista numerada al usuario:

```
Features pausadas:

1. <NNN-short-name>  ·  etapa: <físico>  ·  pausada el <YYYY-MM-DD>  [· N de M acciones]
2. <NNN-short-name>  ·  etapa: <físico>  ·  pausada el <YYYY-MM-DD>
3. <NNN-short-name>  ·  etapa: ausente   ·  pausada el <YYYY-MM-DD>  (carpeta borrada, entry huérfana)
```

Para las entries `ausente`, márcalas visualmente como huérfanas.

## Elección del usuario

Pregunta:

> ¿Qué feature quieres retomar? Escribe el número de la lista, o `0` para cancelar.

Espera la respuesta. NO elijas por tu cuenta (paso a paso; en piloto automático se retoma la pausada más avanzada: `coding-en-progreso`, luego `plan`, luego `requirements`; a igualdad, la más antigua; una entry `ausente` no se elige ni se quita, se anota).

## Manejo de una entry huérfana

Si el usuario eligió una entry con etapa `ausente`:

1. NO hagas el swap
2. Pregunta: "La carpeta de esta feature fue borrada. ¿Quieres quitar esta entry de `paused-features`? (sí / no)"
3. Si dice sí, quita solo esa entry del array, escribe el `active-requirements.json` actualizado (de forma atómica) y termina la skill.
4. Si dice no, termina sin cambiar nada.

## Detección del estado de la feature actualmente activa

Para la feature en `active-requirements.json#feature-dir`, detecta el etapa físico usando la misma tabla de arriba. Ese valor decide si se pausa o se descarta en el cambio.

## Swap

1. Construye la nueva entrada de pausa para la feature **actualmente activa**, copiando todos los campos de `active-requirements.json` excepto `paused-features`, y agregando:
   - `paused-at`: ISO 8601 de la hora actual
   - `paused-from-stage`: etapa físico detectado de la activa actual
2. Decide el destino de la feature activa actual:
   - 2.1. Si el etapa físico es `requirements`, `plan` o `coding-en-progreso`: **pausa**, es decir, haz push de la entrada construida en el array `paused-features`
   - 2.2. Si el etapa físico es `done`: **descarte del active**, NO hagas push (la feature está concluida, no vale la pena que ocupe espacio en paused-features). Su carpeta sigue intacta en `_encore_forward/`
   - 2.3. Si el etapa físico es `vacio`: **descarte del active**, NO hagas push (corrupción, carpeta sin `requirements.md`)
3. Quita del array `paused-features` la feature elegida
4. Construye el nuevo `active-requirements.json`:

```json
{
  "schema-version": 1,
  "feature-dir": "<feature-dir de la elegida>",
  "feature-id": "<feature-id de la elegida>",
  "short-name": "<short-name de la elegida>",
  "started-at": "<started-at original de la elegida>",
  "current-stage": "<current-stage original de la elegida, o etapa físico detectado>",
  "stages-completed": [<copiado de la elegida, o [] si está ausente>],
  "paused-features": [<array actualizado>]
}
```

   4.1. Si la elegida no tenía `started-at`/`current-stage`/`stages-completed` (entry de una versión antigua, anterior al schema rico), usa el etapa físico detectado para `current-stage` y la hora actual como `started-at` (informa de este fallback al usuario en un mensaje)

5. Escribe el JSON de forma atómica (tempfile más rename)

## Ganchos posteriores a la ejecución

Aplica `after-resume` de la forma estándar.

## Informe final al usuario

1. Feature retomada: identificador `<NNN-short-name>`
2. Etapa físico detectado de esa feature: valor entre `requirements` / `plan` / `coding-en-progreso`
3. Para `coding-en-progreso`, mostrar `N de M acciones concluidas`
4. Destino de la feature anteriormente activa:
   4.1. "pausada" (si se hizo push a paused-features)
   4.2. "descartada del activo (estado: done)" o "descartada del activo (estado: vacio)"
5. Sugerencia de la próxima skill según el etapa de la feature retomada:
   5.1. `requirements` → sugerir `/encore-clarify` (si hay `[DUDA]`) o `/encore-plan`
   5.2. `plan` → sugerir `/encore-to-do`
   5.3. `coding-en-progreso` → sugerir `/encore-coding` (con argumento opcional para restringir el alcance)

Termina siempre con:

> Escribe **CONTINUAR** para seguir según la sugerencia de arriba.

NO ejecutes la próxima skill automáticamente, deja la decisión al usuario (paso a paso; en piloto automático no se espera el CONTINUAR: línea de bitácora y handoff).
