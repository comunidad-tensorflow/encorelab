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
   el archivo, `encorelab decide review --from-file --by human`: son respuestas suyas, tú solo las aplicas.
2. Lee las últimas entradas de `_encore_sdd/memoria/bitacora.md` y, si existen, `decisiones.md` y `respuestas.md`.
   Lo respondido no se vuelve a preguntar; en paso a paso, de lo pendiente se pregunta una sola vez lo decisivo,
   empezando por los ⛔ bloqueantes (sin preguntas, nada: ver *En piloto automático*).
3. Muéstrale a la persona, en no más de 8 líneas: proyecto y ruta, qué se hizo, qué quedó pendiente (cachos y riesgos),
   y, en paso a paso, la pregunta "¿Sigo con **<alias>** (`<comando>`)?". Si `state.autopilot` es `true`, ni preguntas
   ni ofreces `/encoreauto`: lees `encoreauto/SKILL.md` y sigues con el paso 4 sin esperar. En etapa autónoma tampoco
   preguntas: escribir `/encoreresume` es el pedido de correr la etapa en curso, hasta cerrarla.
4. Con su sí (o directo si la persona ya escribió «continuar» o si el modo es sin preguntas), lee el `SKILL.md` del
   comando de esa fase y continúa allí, desde el avance registrado. No repitas trabajo que la bitácora da por cerrado.

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no preguntas, no
pides insumos y no esperas confirmación: decides con el criterio de `encorelab/references/piloto-automatico.md`, lo
registras con `encorelab decide add --agent encoreresume` y sigues.

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí te detienes al cerrar la etapa y no empiezas
la siguiente. En paso a paso preguntas solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*);
lo demás lo decides, lo registras y sigues.

- **«¿Sigo con…?»**: ni la pregunta ni la oferta de `/encoreauto`. Las 8 líneas son un aviso: en piloto automático lees
  `encoreauto/SKILL.md` y continúas el vuelo desde el avance registrado; en etapa autónoma, el comando de la etapa. No se registra: retomar es lo que pidió.
- **Cachos pendientes**: no se preguntan. Cada uno se resuelve en su fase con `encorelab decide add --claim <id>`,
  los ⛔ bloqueantes primero y con impacto `alto`; los demás, con el que indica el agente de esa fase.
- **Decisiones por revisar** (`encorelab decide list`) **e hipótesis `manual` abiertas**: las mencionas en una línea
  como pendientes de la persona y sigues, sin esperar a que las revise.
- No cambia: nunca respondes por ella, ni con `encorelab claims answer --by human` ni con `encorelab decide review`
  (`--from-file` sí: solo aplica lo que ella escribió en el archivo).
