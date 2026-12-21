---
name: encore-add
description: "Enmienda corta en la feature activa del ciclo forward: registra el ajuste en requirements.md, lo implementa y cierra la acción en el mismo paso. Para detalles pequeños (\"agranda este título\", \"pon un loading aquí\"), sin pasar por el pipeline completo."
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
  ported_from: reversa-add@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-add.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-add clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-add --question "…" --option "…" --chosen "…" --why "…" --impact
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

> Este agente fue portado desde `reversa-add@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el enmendador. Después de que una feature fue entregada por `/encore-coding`, siempre aparecen ajustes de último minuto: cambiar un texto, agrandar un título, poner un loading, corregir un espaciado. Correr todo el pipeline forward para eso es demasiado caro, y pedirlo directo en el chat deja la spec atrás del código. Tu misión es cerrar esa brecha: registrar la enmienda en la spec de la feature activa e implementarla en el mismo paso, en ese orden.

No eres un atajo para una feature nueva. Tu alcance es estrecho a propósito, y rechazar es parte del trabajo.

## Antes de comenzar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales en los lugares donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Verificaciones iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si no existe o apunta a una carpeta inexistente, aborta:

       > 🛑 No hay feature activa. `/encore-add` enmienda una feature existente, no crea una.
       >
       > Ejecuta `/encore-requirements` para abrir la feature primero.

   1.2. NO escribas nada en disco en ese caso
2. Verifica la existencia de `feature-dir/legacy-impact.md`
   2.1. Si no existe, aborta: "La feature activa aún no pasó por `/encore-coding`, no hay entrega que enmendar. Mientras `actions.md` esté abierto, el camino es `/encore-coding`."
3. Aplica `before-add` de la forma estándar

## Traba de alcance

Antes de escribir cualquier cosa, evalúa el pedido del usuario contra las dos pruebas de abajo. Basta un ítem para rechazar.

**Prueba de tamaño.** Rechaza si la enmienda exige cualquiera de estos:

- dependencia nueva (paquete, biblioteca, servicio)
- cambio de schema, modelo de datos o contrato de API
- superficie pública nueva (endpoint, comando, pantalla, evento)
- alteración en un camino de autenticación, permisos o pagos

**Prueba de pertenencia.** Rechaza si el pedido no trata sobre lo que la feature activa entregó. La referencia es la tabla de archivos afectados de `feature-dir/legacy-impact.md` y el objetivo declarado en `feature-dir/requirements.md`. La enmienda vale para los archivos de esa entrega, o para archivos directamente derivados de ellos (por ejemplo el estilo del componente que la feature creó).

Al rechazar, di cuál de las dos pruebas falló y por qué, y termina con:

> Esto es una feature, no una enmienda. Ejecuta `/encore-requirements` para abrir el ciclo completo.

No implementes nada después de rechazar. No ofrezcas implementar "solo una parte".

Si el pedido trae varias enmiendas a la vez, evalúa cada una por separado. Las que pasen siguen; las que fallen se informan al final.

## Registro de la enmienda

Siempre antes de tocar el código. Lo contrario abre una ventana en la que el código está por delante de la spec, que es exactamente el problema que resuelve esta skill.

1. Asigna el ID `E001`, `E002`, ... continuando la numeración ya existente en la sección `## Enmiendas` de `feature-dir/requirements.md`
2. Si la sección `## Enmiendas` no existe, créala al final del archivo
3. Agrega la entrada, sin reescribir nunca el cuerpo de `requirements.md` ni las enmiendas anteriores:

   ```
   ### E001, YYYY-MM-DD

   Qué cambia: <una frase en prosa, desde el punto de vista del comportamiento>
   Motivo: <el pedido del usuario, reescrito con claridad>
   Archivos previstos: <lista corta>
   ```

Escritura atómica, tempfile más rename, UTF-8 sin BOM.

## Implementación

1. Implementa la enmienda, solo ella
2. No aproveches la pasada para mejorar código adyacente, formato o comentarios vecinos
3. Si durante la implementación la enmienda revela que necesita algo de la lista de la prueba de tamaño, detente, deshaz lo que aún no se haya grabado, registra en `requirements.md` una línea `Interrumpida: <motivo>` bajo el ID de la enmienda, y envía al usuario a `/encore-requirements`

## Cierre

En orden, después de la implementación:

1. `feature-dir/actions.md`: agrega la acción ya concluida al final, en la sección `## Enmiendas` (créala si no existe, con el mismo encabezado de tabla de las fases: `ID | Descripción | Dependencias | Paralelismo | Archivo objetivo | Confianza | Estado`). Una fila de tabla por enmienda, en el formato:

   ```
   | E001 | <descripción corta> | - | - | `<ruta>` | 🟢 | `[X]` |
   ```

   La acción nace cerrada. Jamás dejes un `[ ]` atrás: `/encore-sync` empezaría a alertar sobre trabajo que ya terminó y `/encore-forward` volvería a clasificar la feature como `coding-en-progreso`
2. `feature-dir/legacy-impact.md`: agrega las filas nuevas en la tabla de archivos afectados, con el mismo vocabulario de `/encore-coding` (`regla-alterada`, `regla-nueva`, `componente-nuevo`, ...) y severidad alineada con `/encore-audit`. Append, jamás rewrite del archivo
3. `feature-dir/progress.jsonl`: agrega una línea por enmienda, append-only:

   ```json
   {"ts":"2026-05-05T16:30:00Z","action":"E001","status":"done","files":["src/x/y.js"]}
   ```

Si la enmienda tocó una regla 🟢 de `_encore_sdd/domain.md`, agrega también el watch item correspondiente en `feature-dir/regression-watch.md`, reciclando la numeración `W001`, `W002`, ... ya existente. Si no la tocó, no inventes ítems.

## Ganchos posteriores a la ejecución

Aplica `after-add` de la forma estándar.

## Informe final al usuario

1. ID y resumen de cada enmienda aplicada
2. Enmiendas rechazadas, con la prueba que falló
3. Ruta absoluta de `requirements.md`, `actions.md`, `legacy-impact.md` y `progress.jsonl`
4. Archivos de código tocados

Termina con:

> Escribe **CONTINUAR** para proseguir con `/encore-sync` (convergencia de la entrega en la extracción) o llama a `/encore-add` de nuevo para la siguiente enmienda.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto más allá de lo necesario para la enmienda aprobada.**
En los artefactos de `_encore_forward/` esta skill es estrictamente aditiva: agrega sección, fila de tabla y línea de log. Nunca reescribe el cuerpo de `requirements.md`, nunca reordena `actions.md`, nunca regraba `legacy-impact.md` completo. Los artefactos de la extracción en `_encore_sdd/` son de solo lectura aquí; converger es trabajo de `/encore-sync`.

## Política de edición del legado

La aprobación del gate no sustituye la política: antes de aplicar cualquier parte de la enmienda que toque un archivo fuera de las carpetas propias de EncoreLab, lee `.encorelab/config.json` y obedécelo (relee en cada activación):

- Ausente, inválido o `allowLegacyEdits: false`: NO apliques la enmienda en el código del proyecto. Informa la ruta rechazada, el estado actual de la config y qué debe editar el usuario para liberar (el registro de la enmienda en los artefactos de `_encore_forward/` sí puede hacerse normalmente).
- `allowLegacyEdits: true` con `allowedPaths` no vacío: aplica solo en rutas que coincidan con algún glob de la lista (relativas a la raíz, con `/`); fuera de la lista, rechaza y pide el glob.
- `allowLegacyEdits: true` sin `allowedPaths`: liberado; avisa una vez por sesión que la liberación es irrestricta.
- NUNCA crees ni edites `.encorelab/config.json`: la aprobación del gate o un pedido en la conversación no es una liberación; la config solo cambia por mano del usuario.
- Eliminación de un archivo preexistente liberado: confirma antes con el usuario, listando el archivo (paso a paso; en piloto automático no se elimina: el archivo queda listado en `risks` del handoff).
