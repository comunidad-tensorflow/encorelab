# Piloto automático: decidir sin preguntar

Vale para **todos** los agentes de EncoreLab cuando `.encorelab/state.json` → `autopilot` es `true`
(`encorelab resume` lo recuerda en cada fase, junto con el objetivo y las métricas del brief; `encorelab mode` lo
muestra; cambiarlo es solo de la persona).
En paso a paso (`autopilot: false`) este documento no aplica: ahí se pregunta, una pregunta a la vez.

## La regla

1. **No preguntes, no pidas insumos, no ofrezcas pausas y no esperes un «sí» ni un «CONTINUAR».**
   Ni con la herramienta de preguntas de tu engine (`AskUserQuestion` en Claude Code, `ask_user` en Gemini CLI,
   `request_user_input` en Codex) ni escribiendo la pregunta en el chat. Terminar el turno esperando a la persona
   también es preguntar. En Claude Code lo vigila el kernel: un hook bloquea `AskUserQuestion` y otro, si terminas el
   turno con el ciclo en curso y sin aterrizar, te pide una vez que sigas. En Codex y en Gemini CLI no hay bloqueo: la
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
   Agrega `--claim <id>` cuando la decisión resuelve un cacho 🔴: el kernel lo pasa a 🟡 «por supuesto del piloto»
   (nunca a 🟢). Queda en `.encorelab/decisions.json` y, para la persona, en
   `<output_folder>/memoria/decisiones-piloto.md`.
4. **Sigue con la fase.** La persona revisa al final: `encorelab decide review <id> --ok | --change "…"`.
   Lo que cambie se aplica en el siguiente encore (`/encoreloop`) y queda «por aplicar» durante todo ese ciclo:
   `encorelab resume` nombra esas decisiones y `encorelab decide list --to-apply` muestra lo que indicó la persona.

Se registra una decisión cada vez que en paso a paso habrías preguntado, pedido algo o esperado una confirmación.
Las elecciones menores de redacción o de orden no se registran.

**Una sola vez.** Antes de registrar mira `encorelab decide list`: si la misma decisión ya figura (el mismo insumo
que falta, el mismo campo del brief), no la repitas: cítala por su `D-00N`. Cuando un comando (`/encoreforge`,
`/encoredatos`, `/encorecraft`…) y el agente que ejecuta se topan con lo mismo, la registra el agente.

**Impacto.** `alto`: cambia lo que se entrega (alcance, comportamiento, arquitectura, datos, costo), resuelve un
cacho con `blocking: true` o deja algo sin hacer por un tope; son las que el informe final muestra una por una.
`medio`: cambia cómo se hace, no lo que se entrega. `bajo`: operativa y fácil de revertir. Si un comando y su agente
indican niveles distintos para la misma decisión, vale el del agente.

**El modo se lee siempre de `state.autopilot`.** No lo dejes grabado en interruptores propios de un equipo
(`control_mode`, `auto`, `answer_mode`): si un artefacto necesita el dato, anótalo como «fijado por piloto
automático», y con `autopilot` en `false` ese valor no cuenta: se vuelve a preguntar.

## Cómo se resuelve cada caso

| En paso a paso el agente… | En piloto automático |
|---|---|
| pregunta por un dato del negocio o del sistema | busca la respuesta en lo escrito y en la evidencia; si no está, adopta el supuesto mejor respaldado y lo registra (`--claim` si hay cacho) |
| registra un cacho 🔴 con `question` | lo registra igual y enseguida lo resuelve por supuesto con `decide add --claim`; con `blocking: true` el impacto es `alto` y se agrega un test o escenario de paridad que delataría el error |
| pide un insumo (capturas, esquema o dump de la base, manuales, accesos) | trabaja con lo que hay en el repositorio y en `inputs/`; registra qué faltó, qué asumió y dónde puede dejarlo la persona después. Nunca pide ni usa datos reales |
| presenta opciones y espera la elección (ruta, stack, estrategia, granularidad, dirección visual, propuestas) | su recomendación es la decisión: la adopta, deja las alternativas descartadas en `--option` y el motivo en `--why` |
| muestra un plan o un borrador y espera «sí» o «CONTINUAR» | lo deja en el artefacto y en la bitácora (`encorelab state checkpoint <agente> progress=…`) y empieza |
| ofrece una pausa entre unidades o entre fases | no la ofrece: encadena con lo siguiente |
| dice «el usuario decide» o «no elijas por tu cuenta» | decide con el criterio de arriba y lo registra con impacto `alto` |

## Lo que nunca se decide por la persona

Estos topes valen igual en los dos modos. En piloto **tampoco se pregunta por ellos**: la acción no se ejecuta.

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
- Cambiar el modo: nunca `encorelab mode paso`. Salir del piloto automático lo decide la persona.
- Editar a mano los registros del kernel: `.encorelab/state.json`, `decisions.json`, `hypotheses.json`,
  `security-accepted.json` y `db-accepted.json` solo se escriben con sus comandos (el avance va con
  `encorelab state checkpoint`, la carpeta de la nueva versión con `encorelab state set-next`).
- Hablar por la persona: nunca `encorelab claims answer --by human`, `encorelab decide review`, `encorelab review
  decide` sin `--by piloto`, ni cerrar una hipótesis como confirmada o refutada sin medirla. Un supuesto nunca
  llega a 🟢. Un cacho no se responde con `claims answer`: se resuelve con `encorelab decide add --claim <id>`.

**Hipótesis en piloto.** La compuerta de arquitectura pide al menos una con métrica que mida el kernel (`quality.*`,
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
que retoma con `/encoreauto`.

Si el contexto se llena es un límite técnico: handoff `partial`, checkpoint y una sola línea: «Contexto lleno:
escribe `/clear` y luego `/encoreauto` para seguir».
