# Notas de la traducción al inglés

Elecciones que no están en `GLOSARIO.md`. Una línea cada una: español, inglés, por qué. Se usan siempre igual.

## Términos

- **lo decisivo, «pregunta solo lo decisivo»**: "the decisive questions", "asks only the decisive questions". Sigue a «pregunta decisiva» del glosario.
- **sin preguntas / sin preguntar** (modos): "without asking". "Without questions" haría creer que no puedes hacer preguntas. Los modos sin preguntas: "the modes that do not ask".
- **las dudas** (las que guarda una etapa autónoma): "its questions" ("saves its questions"). "Doubts" en inglés es desconfianza.
- **«ante cada duda»**: "whenever you are in doubt".
- **preguntas abiertas**: "open questions".
- **decisión tomada sin preguntar**: "made without asking" ("3 made without asking").
- **por revisar / que faltan por revisar**: "to review" / "left to review". También «decisiones pendientes»: el estado guardado es `pendiente`, lo que se muestra es "to review".
- **anotar, registrar**: "record". "Write down" solo cuando se habla de cómo trabaja un modo.
- **poner al día**: "bring up to date"; **actualizar** (el programa): "update". Los comandos `upgrade` y `update` se citan igual.
- **bajar de versión**: "move to an older version".
- **preparar un proyecto**: "set up"; ya preparado: "already set up".
- **comandos de usuario**: "user commands".
- **sin permiso**: "permission denied"; «Revisa de quién es esa carpeta y repite»: "Check who owns that folder and try again".
- **no pude (hacer algo)**: "could not", sin sujeto. "I" solo donde el programa cuenta algo que hizo o dejó de hacer ("I did not touch it").
- **carpeta de la versión nueva**: "the new version's folder".
- **copia aparte**: "a separate copy".
- **legado**: "legacy system"; "legacy code" cuando se escanean archivos (El Sereno).
- **la idea toca una parte / área que toca**: "affects" / "affected area". «No se toca» (tu sistema): "is not touched".
- **vuelta de la idea sobre lo construido**: "another round of the idea on top of what is already built".
- **arquitectura y plan por partes**: "incremental plan"; «mejorado por partes»: "improved incrementally".
- **equipo a pedido** (entre paréntesis): "on-demand team".
- **con los agentes justos**: "with just the agents you need".
- **recorrer la ruta / cómo se recorre**: "how the route runs".
- **dejar la ruta**: "leave the route" (glosario). "Drop" y "abandon", no.
- **la Forja, el Giro, la Obra** dentro de una frase: "the Forge stage", "the Shift stage". En listas y con su comando, solo el nombre. Evita el choque con las rutas `forge` y `shift`.
- **modo que conviene**: "suggested mode".
- **objetivo** (del brief, de la persona): "goal"; **objetivo** (el número de una hipótesis, `--target`): "target".
- **declarado** (tokens, archivos): "reported". No "claimed" ni "declared".
- **cacho, al ojímetro, firme** en minúscula: "gap", "eyeballed", "firm".
- **cachos respondidos** (contador): "filled".
- **problemas altos** (base de datos): "high-severity problems".
- **corregir**: "fix"; **corregir una decisión**: "correct".
- **sin dato(s)**: "no data"; **n/d**: "n/a".
- **la persona**: "the person", y después "they/them". «Por ella»: "for them".
- **a mano, uso, repetible** (ayuda de comandos): "by hand", "usage:", "repeatable".
- **¿…? en ejemplos del asistente de configuración**: sin "please"; preguntas directas.
- **p. ej., ej.**: "e.g.,".

## Forma

- Coma antes del "and" final de una lista (costumbre de Estados Unidos).
- "canceled", con una sola l.
- Ayuda de comandos: el resumen corto empieza con el verbo en su forma base ("Check for a new version"); la descripción larga, en tercera persona ("Looks up the latest version…").
- Los niveles (`ligero`, `completo`, `detallado`) salen en pantalla como claves: la explicación empieza con su nombre en inglés ("light: fast and cheap…").
- Miles y millones de tokens: "12 K tokens" y "1.2 M tokens". El segundo lleva espacio porque su texto empieza con un espacio que no se puede quitar; el primero lo sigue.

## Para las tandas que vienen

- `state_machine.mode_name.*` se mete en `cli.who.indica_quien_firma_by_human` al principio de la frase: "✗ {mode_name}, say who signs: …". Tiene que ser "in step-by-step mode", "in autonomous stage mode", "on autopilot".
- El rótulo "Your answer" se cita en `cli.review_file.*`, `cli.cmd_update.*` y `cli.build_parser.*`: en `decisions.json` se escribe igual.
- Las razones que entran en `{why}` (`print_review`, `queda_fuera`, `lado_omitido`) van en minúscula y sin punto final.

## Dudas

- `cards.tokens.millones_de_tokens`: lo normal en Estados Unidos es "1.2M" y "12K", sin espacio. El borde fijo del texto no lo permite. Se arregla juntando el número y la palabra en un solo texto (`{n}M tokens`).
- `cli.cmd_decide.impacto`, `.registrada_impacto` y `.de_impacto`: `{impact}` llega como clave (`alto`), así que en pantalla sale "impact alto". Lo mismo pasa con `{status}` en `cli.cmd_hypothesis.*` y `cli.cmd_rutas.este_proyecto_lleva_una_ruta`, y con las severidades. Haría falta un nombre visible por valor.
- `routes.scenarios.rebuild.tips.1`: `/encoreauto hasta arquitectura` queda tal cual. Falta saber si el comando en inglés va a aceptar "until arquitectura".
- La descripción larga de `encorelab --help` (la lista de comandos) sale en español: es el texto inicial de `cli.py` y no tiene clave en `cli.json`.
- Las fases se muestran con su clave (`reconocimiento`, `excavacion`) en tarjetas y en `encorelab resume`: `{phase}` llega sin nombre visible, aunque el glosario trae uno en inglés.
