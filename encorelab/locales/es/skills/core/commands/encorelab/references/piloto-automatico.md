# Cuándo preguntar y cuándo decidir

La persona elige en la entrevista inicial cómo prefiere trabajar. `encorelab mode` dice en qué modo está el proyecto y
`encorelab resume` recuerda la regla en cada fase; cambiar a un modo que pregunta es solo de la persona.

| Modo | Pregunta | Se detiene |
|---|---|---|
| `paso` · paso a paso | solo lo decisivo; lo demás lo decide y lo deja anotado | al cerrar cada etapa |
| `etapa` · etapa autónoma | nada: guarda las dudas en el archivo | al cerrar cada etapa |
| `piloto` · piloto automático | nada: guarda las dudas en el archivo | al terminar el ciclo |

Una **etapa** es lo que se lanza con un comando: el brief (`/encorelab`), la idea (`/encoreidea`), la Forja
(`/encoreforge`, hasta la ronda de El Sereno), el Giro (`/encoreshift`), el Oficio (`/encorecraft`) y la Obra
(`/encorebuild`, hasta la entrega). En los tres modos la etapa corre de principio a fin, sin pausas ni «CONTINUAR»
entre sus fases.

## Paso a paso

Pregunta solo si se cumplen las tres:

1. la respuesta **cambia lo que se construye**: el camino, el alcance, los datos, la tecnología o un comportamiento;
2. **no está escrita** en el brief, el setup, el contexto, las respuestas ni las decisiones, y la evidencia tampoco la
   resuelve;
3. equivocarse **obliga a rehacer** trabajo de esta etapa o de la siguiente.

También se preguntan los permisos que solo da la persona (ver *Lo que nunca se decide por la persona*) y el dato que
solo ella conoce, si sin él el resultado no sirve.

- **Una pregunta a la vez**, en el chat o con la herramienta de preguntas, con las opciones, tu recomendación primero y
  qué cambia con cada una. Antes de preguntar adelanta todo lo que no dependa de la respuesta. Única excepción: al
  cierre de la Forja, las propuestas de Los Fiscales que cambian lo que se construirá y los cachos ⛔ van juntos, una
  sola vez, en una tabla (`encoreforge/SKILL.md` § *Revisión: Los Fiscales*).
- **Lo que puede esperar no se pregunta**: decides con el criterio de abajo, lo registras con `encorelab decide add` y
  sigues. Los insumos que faltan (capturas, esquema, documentos) entran aquí, salvo que sin ellos no haya etapa.
- **Al cerrar la etapa** muestras la tarjeta de la etapa que imprime `encorelab state advance` (trae el resultado, las
  decisiones de impacto alto y dónde se responden las demás) y pides confirmación para la siguiente. Al cerrar
  Preflight no la pides: el sí al brief ya vale para seguir.

## Etapa autónoma

Vale todo lo que este documento y los `SKILL.md` dicen del piloto automático, con dos diferencias:

- **La etapa termina en su último cierre de fase.** Ahí te detienes y muestras la tarjeta de la etapa que imprime
  `encorelab state advance`: resultado, decisiones de impacto alto, el archivo donde se responden
  (`<output_folder>/memoria/decisiones-piloto.md`) y el comando de la etapa siguiente. No la empiezas.
- **Lo que la persona cambie se aplica en este mismo ciclo**, al empezar la etapa siguiente (sección que sigue).

## Cuando la persona responde

Lo avisa `encorelab resume`, en los tres modos. Son respuestas suyas y tú solo las aplicas: `--by human` va siempre, y
solo cuando de verdad respondió ella.

- **En `decisiones-piloto.md`**: `encorelab decide review --from-file --by human`. Si te responde en el chat,
  `encorelab decide review <id> --ok --by human` o `--change "<sus palabras>" --by human`.
- **En `questions.md`**: `encorelab claims answer <id> --confidence confirmed|inferred --by human --note "<su texto>"`,
  antes de suponer nada. El kernel no deja registrar un supuesto sobre algo que ella ya respondió ahí.
- **Lo que cambió** se corrige por etapas en este mismo ciclo, antes de seguir, y en piloto automático en el encore
  siguiente. Cuando ya lo corregiste, déjalo anotado con
  `encorelab decide applied D-001 [D-002 …] --note "qué se corrigió"`. Mientras falte esa marca en un cambio que toca en
  el ciclo en curso, la compuerta de `entrega` no deja cerrar.

## La regla en los modos sin preguntas (piloto automático y etapa autónoma)

1. **No preguntes, no pidas insumos, no ofrezcas pausas y no esperes un «sí» ni un «CONTINUAR».**
   Ni con la herramienta de preguntas de tu engine (`AskUserQuestion` en Claude Code, `ask_user` en Gemini CLI,
   `request_user_input` en Codex) ni escribiendo la pregunta en el chat. Terminar el turno esperando a la persona
   también es preguntar. En Claude Code lo vigila el kernel: un hook bloquea `AskUserQuestion` y otro, si terminas el
   turno con el vuelo (o la etapa) a medio camino y sin aterrizar, te pide una vez que sigas. En Codex y en Gemini CLI no hay bloqueo: la
   regla la sostiene este protocolo, y vale igual.
2. **Decide tú**, con este criterio y en este orden:
   1. lo que ya está escrito: el brief, `.encorelab/setup.json`, `inputs/contexto.md`, `memoria/respuestas.md` y las
      decisiones anteriores (`encorelab decide list`);
   2. la evidencia: código, tests, migraciones, configuración versionada, `facts.json`; en las rutas con paridad, lo
      que el legado hace de verdad es el oráculo;
   3. **la opción que mejor sirve al objetivo y a las métricas del brief** (`encorelab resume` los imprime bajo la
      regla); si varias sirven igual, la que deja el mejor análisis (más cobertura y más evidencia) antes que la más
      rápida o la más barata.

   **En seguridad, dinero y datos manda la opción conservadora.** No es un cuarto criterio: prevalece sobre el punto
   3, aunque otra opción sirva mejor al objetivo.
3. **Déjalo escrito antes de seguir**, con el kernel:

   ```bash
   encorelab decide add --agent <tu-nombre-de-agente> --question "lo que habrías preguntado" \
     --option "opción A" --option "opción B" --chosen "opción A" \
     --why "por qué es la que mejor sirve al objetivo del brief" --impact alto|medio|bajo
   ```

   Pasa siempre `--agent`: sin él, el kernel atribuye la decisión al agente titular de la fase.
   Agrega `--claim <id>` cuando la decisión resuelve un cacho 🔴: el kernel lo pasa a 🟡 «supuesto del piloto automático»
   (nunca a 🟢). Queda en `.encorelab/decisions.json` y, para la persona, en
   `<output_folder>/memoria/decisiones-piloto.md`, donde ella responde en «Tu respuesta». Ese archivo no lo editas tú.
4. **Sigue con la fase.** La persona responde cuando quiera, en el archivo o con
   `encorelab decide review <id> --ok | --change "…"`. En piloto automático lo que cambie se aplica en el siguiente
   encore (`/encoreloop evolve`); por etapas, en este mismo ciclo. Hasta que lo corriges y lo marcas queda «por
   aplicar»: `encorelab resume` nombra esas decisiones y `encorelab decide list --to-apply` muestra lo que indicó ella.

Se registra una decisión cada vez que en paso a paso habrías preguntado, pedido algo o esperado una confirmación.
Las elecciones menores de redacción o de orden no se registran.

**Una sola vez.** Antes de registrar mira `encorelab decide list`: si la misma decisión ya figura (el mismo insumo
que falta, el mismo campo del brief), no la repitas: cítala por su `D-00N`. Cuando un comando (`/encoreforge`,
`/encoredatos`, `/encorecraft`…) y el agente que ejecuta se topan con lo mismo, la registra el agente.

**Impacto.** `alto`: cambia lo que se entrega (alcance, comportamiento, arquitectura, datos, costo), resuelve un
cacho con `blocking: true` o deja algo sin hacer por un tope; son las que el informe final muestra una por una.
`medio`: cambia cómo se hace, no lo que se entrega. `bajo`: operativa y fácil de revertir. Si un comando y su agente
indican niveles distintos para la misma decisión, vale el del agente.

**El modo lo dice siempre `encorelab mode`.** No lo dejes grabado en interruptores propios de un equipo
(`control_mode`, `auto`): si un artefacto necesita el dato, anótalo como «fijado por piloto automático», y en paso a
paso ese valor no cuenta: se vuelve a preguntar.

## Cómo se resuelve cada caso

| Si el texto del agente… | Sin preguntas (y en paso a paso, cuando puede esperar) |
|---|---|
| pregunta por un dato del negocio o del sistema | busca la respuesta en lo escrito y en la evidencia; si no está, adopta el supuesto mejor respaldado y lo registra (`--claim` si hay cacho) |
| registra un cacho 🔴 con `question` | lo registra igual y enseguida lo resuelve por supuesto con `decide add --claim`; con `blocking: true` el impacto es `alto` y se agrega un test o escenario de paridad que delataría el error |
| pide un insumo (capturas, esquema o dump de la base, manuales, accesos) | trabaja con lo que hay en el repositorio y en `inputs/`; registra qué faltó, qué asumió y dónde puede dejarlo la persona después. Nunca pide ni usa datos reales |
| presenta opciones y espera la elección (ruta, stack, estrategia, granularidad, dirección visual, propuestas) | su recomendación es la decisión: la adopta, deja las alternativas descartadas en `--option` y el motivo en `--why` |
| muestra un plan o un borrador y espera «sí» o «CONTINUAR» | lo deja en el artefacto y en la bitácora (`encorelab state checkpoint <agente> progress=…`) y empieza |
| ofrece una pausa entre unidades o entre fases | no la ofrece: encadena con lo siguiente, hasta el cierre de la etapa o del vuelo |
| dice «el usuario decide» o «no elijas por tu cuenta» | decide con el criterio de arriba y lo registra con impacto `alto` |

## Lo que nunca se decide por la persona

Estos topes valen igual en los tres modos. Sin preguntas **tampoco se pregunta por ellos**: la acción no se ejecuta.

- Escribir fuera de las carpetas de EncoreLab. Única excepción: las rutas que la persona liberó a mano en
  `.encorelab/config.json` (`allowLegacyEdits` y `allowedPaths`), porque esa liberación ya es una decisión suya por
  escrito. Ahí, en piloto, se aplica solo lo que quedó verde (pruebas antes y después del cambio), con el diff
  guardado para deshacerlo y una decisión de impacto `alto`; lo que no quedó verde queda como diff pendiente.
  Editar `.encorelab/config.json`, nunca.
- Borrar archivos que ya existían, o reemplazar entero un artefacto que ya estaba (un plan, una spec, un sitio de
  documentación): se continúa o se completa el que hay. Actualizar tu propio trabajo dentro de las carpetas de
  EncoreLab (estado de las tareas, bitácora, secciones nuevas) no es sobrescribir.
- Toda acción que no se puede deshacer: desplegar, cortar tráfico, apagar el legado, migrar o reparar datos reales,
  publicar, enviar. Incluye mandar material del proyecto a un servicio o a un harness externo y ejecutar hooks con
  efecto fuera del proyecto.
- Conectarse a una base de datos real, o pedir o usar datos reales o secretos.
- Aceptar un riesgo: nunca `encorelab security accept` ni `encorelab db accept` (el kernel exige `--by human`).
  Los hallazgos se corrigen.
- `--force` en cualquier comando de `encorelab` (`state advance`, `init`, `brief template`). Con el ciclo en curso
  el kernel rechaza `state advance --force`.
- Cambiar de modo por tu cuenta: ni a uno que pregunta (`encorelab mode paso`) ni de etapa autónoma a piloto
  automático. Lo decide la persona; que ella escriba `/encoreauto` o `/encoreforge autonomo` ya es decidirlo.
- Escribir en `memoria/decisiones-piloto.md`: el kernel lo genera y «Tu respuesta» es de la persona.
- Editar a mano los registros del kernel: `.encorelab/state.json`, `decisions.json`, `hypotheses.json`,
  `security-accepted.json` y `db-accepted.json` solo se escriben con sus comandos (el avance va con
  `encorelab state checkpoint`, la carpeta de la nueva versión con `encorelab state set-next`).
- Hablar por la persona: nunca `encorelab claims answer --by human`, `encorelab decide review` ni `encorelab review
  decide --by human` con una respuesta que ella no dio. Lo que ella dijo o escribió sí se firma `--by human`
  (`--from-file` aplica lo que escribió en el archivo); lo que decides tú va con `encorelab review decide … --by
  piloto`. Tampoco se cierra una hipótesis como confirmada o refutada sin medirla. Un supuesto nunca
  llega a 🟢. Un cacho que ella no respondió no se cierra con `claims answer`: se resuelve con
  `encorelab decide add --claim <id>`.

**Hipótesis sin preguntas.** La compuerta de arquitectura pide al menos una con métrica que mida el kernel (`quality.*`,
`parity.*`, `security.*`, `db.*`): una `manual` queda para la persona y no frena la entrega, pero sola no alcanza. Un
objetivo relativo (`-30%`) solo vale si `encorelab quality` ya midió una línea base distinta de cero; si no, usa uno
absoluto. Si el kernel ya intentó medir una hipótesis y no puede, lo único que haces es retirarla, y queda una
decisión para la persona: `encorelab hypothesis close <id> --result descartada --by piloto --note "por qué"`.

Ante un tope: toma la alternativa segura si existe (por ejemplo, construir en `_encore_next/` en vez de tocar el
sistema) y regístrala con impacto `alto`. Si no existe, deja esa parte **preparada y anotada** (`risks` del handoff y
una decisión que diga qué falta hacer y quién lo hace) y sigue con todo lo demás.

## Aterrizar

El vuelo se detiene solo cuando el ciclo no puede avanzar: una compuerta que sigue rechazando después de dos
intentos con estrategias distintas, la paridad de la nueva versión en rojo tras agotar los intentos, o un riesgo
crítico o alto que no se pudo corregir. Aterrizar no es preguntar: es un handoff `blocked`, un
`encorelab state checkpoint` y un informe con lo que frenó, lo que se intentó y lo que tiene que hacer la persona,
que retoma con `/encorelab`.

Si el contexto se llena es un límite técnico: handoff `partial`, checkpoint y una sola línea, la misma en los tres
modos: «Contexto lleno: escribe `/clear` y luego `/encorelab` para seguir».
