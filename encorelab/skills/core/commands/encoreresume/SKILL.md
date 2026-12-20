---
name: encoreresume
description: "EncoreResume: retoma el trabajo de EncoreLab después de /clear o de otro día, mostrando el mapa de la ruta, qué hizo el último agente y el comando exacto para seguir. Úsalo cuando el usuario escriba /encoreresume o encoreresume, o pregunte dónde quedó el trabajo o qué sigue."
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

1. `encorelab resume`: mapa de la ruta (✓ hecho · ▶ ahora · ○ falta), el último agente con su resumen, las preguntas
   abiertas y el comando para seguir.
2. Lee las últimas 3 entradas de `_encore_sdd/memoria/bitacora.md` y, si existe, `decisiones.md`.
3. Muéstrale a la persona, en no más de 8 líneas: proyecto y ruta, qué se hizo, qué quedó pendiente (cachos y riesgos),
   y la pregunta "¿Sigo con **<alias>** (`<comando>`)?". Si `state.autopilot` es `true`, ofrece `/encoreauto`.
4. Con su sí, lee el `SKILL.md` del comando de esa fase y continúa allí. No repitas trabajo que la bitácora da por cerrado.
