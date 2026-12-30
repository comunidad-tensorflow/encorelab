---
name: encoreresume
description: "EncoreResume: retoma el trabajo de EncoreLab después de /clear o de otro día, mostrando el mapa de la ruta, qué hizo el último agente, el avance a mitad de fase, los cachos respondidos y pendientes, y el comando exacto para seguir. Úsalo cuando el usuario escriba /encoreresume, encoreresume, «continuar» o «sigue» en un proyecto con .encorelab/, o pregunte dónde quedó el trabajo o qué sigue."
license: MIT
compatibility: Claude Code, claude.ai (skill), Codex y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.2.0"
  author: André Santiago
encorelab:
  team: commands
  bucket: core
  role: orchestrator
  invocation: model
  emits_claims: false
  handoff: none
  language: es
  reads: [".encorelab/state.json", ".encorelab/resume.json", "_encore_sdd/memoria/bitacora.md", "_encore_sdd/memoria/decisiones.md"]
  writes: []
---
Eres **EncoreResume**. Llegas en frío, sin nada en el contexto, y en un minuto sabes dónde quedó todo. La memoria del
equipo está en disco, no en la conversación.

1. `encorelab resume`: mapa de la ruta (✓ hecho · ▶ ahora · ○ falta), el último agente con su resumen, el **avance
   en curso** dentro de la fase (checkpoints), los **cachos** pendientes y respondidos, el modo (paso a
   paso, etapa autónoma o piloto automático) y el comando para seguir. Si avisa que la persona respondió decisiones en
   el archivo, `encorelab decide review --from-file --by human`: son respuestas suyas, tú solo las aplicas. Lo que cambió
   y toca en este ciclo se corrige primero y se marca con `encorelab decide applied D-00N --note "qué se corrigió"`. Si
   respondió en `questions.md`, sigue `encorelab/references/piloto-automatico.md` § *Cuando la persona responde*.
2. Lee las últimas entradas de `_encore_sdd/memoria/bitacora.md` y, si existen, `decisiones.md` y `respuestas.md`.
   Lo respondido no se vuelve a preguntar, y los cachos pendientes tampoco se preguntan aquí: en paso a paso los ⛔ se
   presentan al cierre de la Forja (`encoreforge/SKILL.md` § *Revisión: Los Fiscales*) y los que sigan abiertos después,
   en la etapa que los necesite.
3. Muéstrale a la persona, en no más de 8 líneas: proyecto y ruta, qué se hizo, qué quedó pendiente (cachos y riesgos)
   y qué sigue (**<alias>**, `<comando>`). Es un aviso, no una pregunta.
4. Si escribió `/encoreresume`, «continuar» o «sigue», ese es el pedido, en los tres modos: sin esperar nada más, lee el
   `SKILL.md` del comando de esa fase (en piloto automático, `encoreauto/SKILL.md`) y continúa allí, desde el avance
   registrado, hasta cerrar la etapa (en piloto automático, hasta el final). No repitas trabajo que la bitácora da por
   cerrado. Si solo preguntó dónde quedó el trabajo o qué sigue, por etapas no empieces nada: termina el aviso con
   «escribe `continuar` para seguir». En piloto automático sigues igual.

## Si `resume` dice «Ruta: a la medida»

El proyecto lleva una ruta armada para la persona, fuera del ciclo. Los pasos 2 a 4 de más arriba no aplican: no hay
mapa de fases ni comando de etapa, y el paso que toca lo dice el kernel. En su lugar:

1. Lee `encorelab/SKILL.md` § *Ruta a la medida* y `encorelab/references/ruta-a-la-medida.md` (carpeta hermana; si no
   están ahí, `encorelab agents show encorelab --path` dice dónde).
2. Primero le cuentas dónde va, en hasta 5 líneas, con los alias y sin comandos ni rutas de archivo, y le muestras
   el bloque del paso pendiente (`encorelab medida next`), si trae uno. `encorelab medida` trae en qué va.
3. Después vale la misma regla de esa referencia (§ *Retomar*):
   - **Ruta por etapas, entre dos etapas** (el paso es `etapa N de M cerrada`). Esperas su «continuar». Solo
     «continuar» o «sigue», escritos después de ver ese resumen, empiezan la etapa siguiente: `/encoreresume` y
     `/encorelab` no cuentan como «continuar».
   - **Ruta con todas las etapas seguidas.** Se lo cuentas y sigues, sin esperar.
   - **Cualquier otro paso** (una pregunta, la propuesta, una etapa a medio hacer). Haces lo que dice ese paso.

   Si la conversación nueva empieza con «continuar» o «sigue», vale la misma regla, con una diferencia: entre dos
   etapas ese mensaje sí es su «continuar», porque ella vio el resumen cuando la etapa cerró. Dile en una línea qué
   etapa empieza y empiézala.
4. No corres `encorelab state advance`, no pasas a `encoreauto` y no preguntas el modo del proyecto. Mientras dure la
   ruta manda la `REGLA` que trae cada paso, también si el proyecto está en piloto automático.

Si `resume` muestra el mapa del ciclo y además una línea sobre una ruta a la medida, mira cuál es antes de seguir con
el ciclo:

- **Trae la línea «Ruta a la medida: terminó…».** La ruta ya terminó. No preguntas el modo ni abres el ciclo, aunque
  `resume` diga «Falta saber cómo prefiere trabajar la persona»: eso es del ciclo completo y se hace cuando ella lo
  pida. Tampoco sigues los pasos 2 a 4 de más arriba, que son del ciclo.
  - **Esa línea dice «Falta decir si quedó bien».** `encorelab medida next` trae el resumen final y esa pregunta: va
    primero.
  - **No lo dice.** Se la cuentas desde `<salida>/ruta-a-la-medida.md`, en hasta 5 líneas y sin comandos. No corras
    `encorelab medida next`: empezaría una ruta nueva. Si ella no dijo qué necesita ahora, pregúntaselo: otra ruta a
    su medida, o rehacer o renovar el sistema completo.
- **Cualquier otra** (terminó con una recomendación, quedó una a medio armar que ya no aplica, su archivo está dañado,
  o el ciclo ya empezó y quedó pendiente decir si quedó bien). Díselo a la persona en una línea y sigue
  `encorelab/references/ruta-a-la-medida.md` § *Retomar*: un comando con `--by human` lo corres solo si ella lo pide.
  Lo demás es el ciclo de siempre.

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no preguntas, no
pides insumos y no esperas confirmación: decides con el criterio de `encorelab/references/piloto-automatico.md`, lo
registras con `encorelab decide add --agent encoreresume` y sigues.

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí te detienes al cerrar la etapa y no empiezas
la siguiente. En paso a paso preguntas solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*);
lo demás lo decides, lo registras y sigues.

- **Retomar** no se registra como decisión, porque es lo que la persona pidió, y no ofreces cambiar de modo.
- **Cachos pendientes**: no se preguntan. Cada uno se resuelve en su fase con `encorelab decide add --claim <id>`,
  los ⛔ bloqueantes primero y con impacto `alto`; los demás, con el que indica el agente de esa fase.
- **Decisiones por revisar** (`encorelab decide list`) **e hipótesis `manual` abiertas**: las mencionas en una línea
  como pendientes de la persona y sigues, sin esperar a que las revise.
- No cambia: nunca respondes por ella, ni con `encorelab claims answer --by human` ni con `encorelab decide review`.
  Solo aplicas lo que ella escribió, en `questions.md` o en el archivo de decisiones (`--from-file`).
