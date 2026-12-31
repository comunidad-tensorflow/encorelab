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

### De la Ruta a la Medida (`assisted.json`)

- **quedó bien / cómo saber que quedó bien**: "it turned out well" / "how to know it turned out well". «¿Se cumplió?»: "Was it met?"; «se cumplió»: "it was met".
- **los criterios de éxito** (`criteria.*`): frases en primera persona ("I know which serious risks there are…"). El infinitivo del español no se lee bien entre comillas en inglés.
- **propuesta / te propongo**: "proposal", "the route I propose"; para una sugerencia chica (un criterio, una opción), "suggest".
- **rehacer / pedir otra propuesta**: "ask for another proposal".
- **a medio armar**: "half built"; **armar** (una ruta, una propuesta): "build".
- **dejar la ruta aquí / la dejamos**: "leave the route here". Sin "leave it" cuando se puede entender "déjalo como está".
- **segunda vuelta** (de preguntas): "second round".
- **el paso que toca**: "the current step"; **sigue la etapa**: "up next".
- **deducir** (de lo que dijo la persona): "deduce", como la opción `--deduced`.
- **preparado y sin aplicar**: "prepared but not applied" ("prepared, not applied" en un rótulo). Con verbo, "are prepared but not applied"; "stay prepared", no.
- **quien mantiene tu sistema**: "whoever maintains your system".
- **ordenar** (el código): "clean up"; el primer cambio de orden: "the first cleanup change"; **ordenar la idea**: "organize the idea"; el **orden** de las oportunidades: "order".
- **dejar escrito qué debe hacer**: "put in writing what it must do".
- **la falla**: "bug"; registro de la falla: "bug record". «Algo que falla», dicho por la persona: "something that fails".
- **no se toca** (una parte, como condición): "not to be touched" / "must not be touched". "Is not touched" solo para contar un hecho.
- **la tecnología no se cambia**: "the technology stays the same".
- **recibes**: "you get" cuando se afirma; "receive" en las preguntas y en la tabla.
- **entrega** (un archivo): "deliverable"; **la entrega** (el handoff de una etapa): "delivery".
- **lectura de la base** (el paso `db`): "database scan"; **medidas de calidad**: "quality measurements".
- **no calza con el catálogo**: "does not match the catalog".
- **sin siglas ni palabras en inglés** (`plain_brief`): "no acronyms or technical jargon". En inglés la regla original no tiene sentido.
- **valores entre ángulos** (`<informe, plan o cambios>`): se traduce solo la «o» y se explican al lado: "(a report, a plan, or changes)".
- **la línea «Camino»** de `contexto.md`: the "Route" line, igual que en `setup_wizard.context_head.*`.
- Los nombres de necesidades (`need_with.*`) van en forma base: el código los mete en "you need to …" y en "To …, you do not need a tailored route". Los `prep_says.*` van en tercera persona, después de "it".

### Del resto de los módulos y las plantillas

- **lo que habría preguntado / lo que decidió / otras opciones que consideró** (`decisions.json`): "What I would have asked" (glosario), "What I decided", "Other options I considered". El informe habla en primera persona en las tres.
- **lo que corresponde** (la respuesta de la persona): "what it should be", igual que en `cli.cmd_decide.*`.
- **no sé si confirma…**: "it is not clear whether…". Sin sujeto, para que no parezca que habla la persona.
- **no empiezo de cero**: "I am not starting from zero"; **no lo sobrescribo / no lo reescribí**: "I am not overwriting it" / "I did not rewrite it". El programa cuenta lo que dejó de hacer.
- **aprendizajes por ciclo**: "Lessons by cycle".
- **falta X**: "X is missing" para un dato o un archivo; "X has not been run" cuando falta correr un comando (`encorelab parity`).
- **está en rojo** (paridad): "parity is failing". "In the red" en inglés es tener deudas.
- **la última paridad**: "the last parity check".
- **manda** (una copia, una respuesta): "takes priority".
- **trae cambios tuyos**: "has changes you made".
- **comandos de entrada**: "entry commands".
- **retirada por el piloto**: "withdrawn by autopilot". "Autopilot" va siempre sin artículo.
- **afirmación** (el texto de una claim): "statement", que es el nombre del campo. "Claim" queda para el registro.
- **sin sustento**: "no support"; **con reparos**: "with objections"; **exagerada**: "overstated".
- **Fiscal optimizador**: "optimizer examiner"; **modo Fiscales dual**: "dual Examiners mode".
- **severidad «media»** en una frase: "medium"; el valor guardado sigue siendo `media`.
- **en etapa autónoma** dentro de una frase: "in autonomous stage mode".
- **clave primaria sustituta**: "surrogate primary key"; **volcado SOLO de estructura**: "schema-ONLY dump".
- **puntos calientes** (calidad): "hotspots"; **misma vara para ambos lados**: "Both sides are measured the same way".
- **Tesis** (en las reglas): "The idea behind it". "Thesis" suena académico.
- **Continuar, sigue, dale** (`reglas.md`): "continue", "go on", "go ahead".
- **camino de entrada / cinco caminos**: "way in" / "five ways in".
- **ronda al legado / control al código nuevo**: "sweep of the legacy code" / "check of the new code".
- **el usuario** (en `skill_claude_ai.md`): "the person", como pide el glosario.

### De la revisión

- **el objetivo del brief**: "the goal in the brief", en todos los archivos y en `reglas.md`.
- **carpeta de usuario**: "home folder"; **copia de usuario**: "the user-level copy" (frente a la del proyecto).
- **no cambié nada**: "Nothing was changed."; **no confirmé nada**: "nothing was confirmed".
- **señal** (de un dominio, de una tecnología): "signal", no "sign".
- **carpetas con nombre de dominio**: "folders named after business domains". "Domain names" en inglés son direcciones de internet.
- **versión fija**: "pinned version". "Fixed" se lee como "corregida".
- **hay dos caminos / dos salidas**: "there are two options".
- **resuelto** (un hallazgo, una pregunta): "resolved".
- **corre por tu cuenta** (cumplir la regla): "you are responsible for". "Up to you" lo haría opcional.
- **de revisar decisiones**: "a decision is reviewed by a person, not by an agent".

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
- `cli.cmd_decide.impacto`, `.registrada_impacto` y `.de_impacto`: `{impact}` llega como clave (`alto`), así que en pantalla sale "impact: alto" (con dos puntos, para que se lea como un valor). Lo mismo pasa con `{status}` en `cli.cmd_hypothesis.*` y `cli.cmd_rutas.este_proyecto_lleva_una_ruta`, y con las severidades. Haría falta un nombre visible por valor.
- `routes.scenarios.rebuild.tips.1`: `/encoreauto hasta arquitectura` queda tal cual. Falta saber si el comando en inglés va a aceptar "until arquitectura".
- La descripción larga de `encorelab --help` (la lista de comandos) sale en español: es el texto inicial de `cli.py` y no tiene clave en `cli.json`.
- Las fases se muestran con su clave (`reconocimiento`, `excavacion`) en tarjetas y en `encorelab resume`: `{phase}` llega sin nombre visible, aunque el glosario trae uno en inglés.
- `assisted.and.y` y `assisted.or.o`: el mismo texto sirve para dos cosas y para tres o más, así que las listas que arma el programa salen sin la coma final ("a, b and c"). Haría falta un texto para dos y otro para más.
- `assisted.same_offer` y `assisted.event_words.left`: el código agrega el motivo entre « » (`same_offer()` y `_event_words()`), también en inglés. Las comillas tienen que ir en un texto.
- `assisted.m_ciclo`: `{fase}` llega como clave (`excavacion`).
- `assisted.reworded.del`: en inglés la palabra va después ("the `allowLegacyEdits` option") y el filtro la busca antes. La tabla `filtro` en inglés no alcanza para ese orden.
- `review.run_engine.review_engines_debe_ser_una`: el ejemplo queda `"--opcion"` en español, porque la prueba exige las opciones tal cual. Es un hueco de ejemplo: con una excepción en `tests/datos/traduccion_excepciones.json` se puede escribir `"--option"`.
- `render_markdown.render_inventory.ninguno_detectado`: el texto no sale nunca. En `render/markdown.py` la lista empieza con el título, así que el `or` no se cumple y "Entry points" queda vacío. Pasa también en español.
- `decisions.render.impacto` y las columnas de severidad de `db.json` y `security.json`: el valor sale como clave (`alto`, `alta`). Es la misma duda anotada para `{impact}`.
- `render_markdown.render_questions.las_escribio_la_persona_y` y `decisions.render.ok_la_confirma_cualquier_otro` citan "I don't know" y "pending": la tabla de lectura en inglés tiene que entender los dos como sin responder.
