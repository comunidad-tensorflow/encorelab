# Ruta a la medida: cómo conducirla

El detalle de la sección *Ruta a la medida* de `SKILL.md`. La regla de siempre: corre `encorelab medida next`, haz lo
que dice ese paso y vuelve a correrlo. Aquí está lo que el kernel no puede decidir por ti en cada paso. Los rótulos
de cada paso (`PARA TI`, `PEGA ESTO`, `OPCIONES`, `VALORES`, `TEMAS`, `PREGUNTAS`, `DESPUÉS` y `REGLA`) están
explicados en la tabla *Cómo se lee un paso* de `SKILL.md`. `ENCARGO` y `CIERRE` son de la etapa: ver *La etapa*, más
abajo.

## El recorrido, paso por paso

El nombre del paso viene en la primera línea de la respuesta, después de `RUTA A LA MEDIDA ·`.

| Paso | Qué haces |
|---|---|
| `pregunta N de 10` · `pregunta N de 10, segunda parte` · `pregunta N de 10, tercera parte` | Haz la pregunta de `PEGA ESTO` y guarda la respuesta con el comando de `DESPUÉS`. Si son más de cuatro opciones van como lista numerada en el chat: la persona responde con el número o con sus palabras y tú guardas el valor de `VALORES`. Una «segunda parte» o «tercera parte» es otra pregunta corta del mismo número, como «¿Cuál?»: se hace igual. Si guardaste algo con `--deduced`, puedes decírselo en una línea, antes del bloque que sigue. |
| `pregunta 9 de 10` | «¿Algo más que debamos saber?» es opcional. Un «no» o un silencio se guarda como `nada`, sin insistir. |
| `pregunta 3 de 10, segunda parte`, cuando `PARA TI` dice que eligió «Otra cosa» | El bloque trae un hueco, `<etiqueta de la opción que elegiste>`. Elige en `OPCIONES` la que más se parece a su objetivo, pon su etiqueta en el hueco antes de mostrarlo y agrega debajo una frase de por qué. No inventes opciones. |
| `pregunta 3 de 10`, cuando `PARA TI` dice que eso lleva a una de las seis rutas | Confírmalo con ella y guárdalo sin `--deduced`. Si dice que no, muéstrale la lista de `OPCIONES`. |
| `segunda vuelta, pregunta N de M` | Son las preguntas después de pedir otra propuesta. Ofrece solo las opciones que trae el paso: si falta una (por ejemplo «menos»), es porque en esta ruta no cambia nada. |
| `esto entendí` | Muéstralo entero. Si está bien: `encorelab medida propose`. Si corrige algo: `encorelab medida answer <id> <valor>` y mira otra vez el paso. El `<id>` sale de la parte `PREGUNTAS` del paso, que trae el de cada respuesta que se puede corregir. Si ese comando avisa «Dejaron de valer estas respuestas…», no las des por respondidas: el paso que sigue dice cuáles se preguntan de nuevo. Si lo que está mal es lo que necesita, no deduzcas otra cosa: muéstrale la lista de *Las necesidades*, más abajo, y guarda lo que elija con `encorelab medida answer necesitas <valor>`. |
| `propuesta N` | Muéstrala completa, con la tabla y los avisos. Espera su decisión: aceptar (`encorelab medida accept --by human`), pedir otra (`encorelab medida redo --reason "<qué no le sirve, con sus palabras>" --by human`) o dejarla (`encorelab medida leave --by human`). |
| `la ruta sale igual` · `no queda ninguna etapa` | No llames a `propose` a secas. Dile lo que trae el bloque y pregúntale qué cambia. Los comandos de cada cambio vienen en `DESPUÉS`. Si pide «otros agentes», es el único caso en que la secuencia la propones tú, como dice `PARA TI`: elige en la lista «Agentes que pueden ser etapa», que viene en `DESPUÉS`, los que sirven a su objetivo, ensaya con `encorelab medida check --stages <agente,agente>` y ármala con `encorelab medida propose --stages <agente,agente>`. A ella no le muestres esa lista de nombres internos. Sigue siendo una propuesta: la acepta, pide otra o la deja ella. |
| `ruta aceptada, falta empezar` | `encorelab medida start` ahora, sin preguntar. |
| `sigue la etapa N de M` | Sale en las rutas con todas las etapas seguidas. Si trae un bloque, es la tarjeta de la etapa recién cerrada: muéstraselo como aviso y, sin esperar respuesta, `encorelab medida start`. |
| `etapa N de M: <alias> (<agente>)` | Es el encargo de la etapa. Ver *La etapa*. |
| `etapa N de M cerrada` | Muestra el bloque, que trae la tarjeta de la etapa, y espera su «continuar». Si el mensaje que abrió esta conversación ya es «continuar» o «sigue», o en este turno pidió seguir, no esperes otra vez: `encorelab medida start`. |
| `ruta detenida …` | Ver *Ruta detenida*. |
| `ruta terminada, falta la confirmación` | Muestra el bloque: trae el resumen final y la pregunta. Guarda su respuesta con `encorelab medida answer exito-final <si, en-parte o no> --by human` y detente. |
| `te conviene una de las seis rutas` | Muéstralo. Si está de acuerdo, sigue con el ciclo normal y dile a La Brújula qué ruta recomendó la entrevista. Si ella vuelve a pedir una ruta y sale este mismo paso, no se lo repitas: pregúntale qué quiere lograr y guárdalo con el comando de `DESPUÉS`. |
| `todavía no tengo una ruta` | Díselo tal cual. No improvises una ruta por tu cuenta. Si ella vuelve a pedir una ruta y sale este mismo paso, no se lo repitas: pregúntale qué quiere lograr y guárdalo con el comando de `DESPUÉS`. |

**Las tarjetas.** La tarjeta de una etapa son las líneas «Etapa N de M cerrada», «Hizo», «Entregó» y, si las hay,
«Resultado», «Decidió sin preguntarte», «Riesgos» y «Quedó abierto». `encorelab medida close` responde «✓ etapa N de
M cerrada: <alias>» y, debajo, el paso que sigue. La tarjeta nunca viene suelta: viene dentro del bloque de ese paso,
y la persona la ve ahí, una sola vez. Le muestras ese bloque y nada de lo que queda fuera de él:

- En `etapa N de M cerrada` y en `sigue la etapa N de M`, el bloque es la tarjeta de la etapa recién cerrada.
- En `ruta terminada, falta la confirmación`, el bloque es el resumen final: dice lo que hizo cada etapa y, debajo
  de cada una, sus riesgos y lo que quedó abierto.
- Mientras la ruta sigue abierta, `encorelab recap` vuelve a imprimir las tarjetas de las etapas cerradas. Cuando
  termina, el detalle queda en `<salida>/ruta-a-la-medida.md`.

## Las necesidades

Sirve para corregir «Esto entendí» cuando lo que está mal es lo que la persona necesita.

| Valor | Lo que le muestras | Cuándo vale |
|---|---|---|
| `entender` | Entender qué hace | con un sistema en la carpeta |
| `documentar` | Dejarlo documentado | con un sistema en la carpeta |
| `seguridad` | Revisar si es seguro | con un sistema en la carpeta |
| `base-de-datos` | Revisar la base de datos | con un sistema y una base de datos detectada |
| `arreglar` | Arreglar algo que falla | con un sistema en la carpeta |
| `ordenar` | Ordenar el código por dentro | con un sistema en la carpeta |
| `rapido` | Que funcione más rápido | con un sistema en la carpeta |
| `probado` | Saber qué tan probado está (solo diagnóstico) | con un sistema en la carpeta |
| `agregar` | Agregarle algo nuevo | con un sistema en la carpeta |
| `renovar` | Renovarlo o pasarlo a otra tecnología | con un sistema en la carpeta |
| `ordenar-idea` | Ordenar la idea | sin sistema |
| `especificar` | Dejar escrito qué debe hacer | sin sistema |
| `construir` | Construirlo | sin sistema |
| `otra-cosa` | Otra cosa | siempre |

Si guardas un valor que no vale en este proyecto, el kernel lo rechaza y dice cuáles valen.

## La etapa

1. `encorelab medida start` corre primero lo que no necesita IA (el inventario y los escaneos) y entrega el encargo.
   Si responde «no sé qué carpetas corresponden a…», haz lo que dice ese mensaje: las carpetas las eliges tú, con
   `<salida>/inventory.md` a la vista, y repites con `encorelab medida start --units <carpeta,carpeta>`. A la persona
   le preguntas solo si dos carpetas calzan igual de bien, con sus palabras y solo en una ruta por etapas. Anota lo
   que elegiste con `encorelab decide add`.
2. Lee el `SKILL.md` del agente de la etapa. Está en la carpeta hermana de la tuya; si no, en
   `.claude/skills/<agente>/` o `.agents/skills/<agente>/` del proyecto, o con `encorelab agents show <agente>`.
3. Haz su trabajo con el `ENCARGO`. Donde el encargo y ese `SKILL.md` no calcen, manda el encargo:
   - **El cierre.** Ese `SKILL.md` termina con `encorelab state advance` y con su propio `next`. Aquí el handoff dice
     `"phase": "assisted"` y `"next": {"agent": "encorelab"}`, y se cierra con `encorelab medida close`.
   - **El modo.** No lo leas de `state.json`. Vale la `REGLA` del paso; `encorelab mode` y `encorelab state show`
     dicen lo mismo.
   - **Las preguntas.** Si ese `SKILL.md` pide preguntar algo, respóndelo con lo que la persona ya dijo (el encargo y
     `<salida>/inputs/contexto.md`). Si no está ahí, toma el valor recomendado y anótalo con `encorelab decide add`.
     A ella pregúntale solo lo que de verdad decide.
4. Deja el handoff en el archivo exacto que nombra `CIERRE`, `<salida>/handoffs/ruta-NN-etapa-N-<agente>.json`, y
   no con el nombre que diga el `SKILL.md` del agente. El comando de `CIERRE` trae ese nombre escrito como va en la
   terminal: cópialo de ahí. En `artifacts` van rutas relativas al proyecto, sin `..` y sin nada de fuera del proyecto.
5. `encorelab medida check --handoff <archivo>` ensaya el cierre sin cambiar nada. Después,
   `encorelab medida close --handoff <archivo>`. Si rechaza, corrige las razones que da y repite.
6. Si no puedes terminar, deja el handoff con `status` `blocked` o `partial` y ciérralo igual: la ruta se detiene y
   decide la persona.

Casos de algunos agentes:

- **encore-greenfield** pide «continuar» entre sus partes, también dentro de una sola etapa. Avísale a la persona al
  empezar: «Esta etapa tiene varias partes y te voy a pedir "continuar" entre una y otra». Esos «continuar» no cierran
  la etapa.
- **Etapas que cambian código.** El aviso de la propuesta dice si los cambios quedan preparados y sin aplicar o si
  el proyecto ya permite aplicarlos. Ese permiso lo da solo la persona, a mano, en `.encorelab/config.json`. Si
  pregunta, explícaselo en simple. No ofrezcas editar ese archivo por ella y no lo edites.
- **Todas las etapas seguidas.** No le preguntas nada a la persona: decides, lo anotas con `encorelab decide add` y,
  al cerrar una etapa, empiezas la siguiente sin esperar. El paso `sigue la etapa N de M` trae la tarjeta de la etapa
  cerrada en su bloque: muéstraselo como aviso, sin preguntar. El resumen final le muestra lo que se decidió sin ella.

## Ruta detenida

Cuando `encorelab medida close` o `encorelab medida start` responden «RUTA DETENIDA…», esa misma salida trae
debajo el paso `ruta detenida …` completo, el mismo que da `encorelab medida next`. Su bloque dice qué etapa se
detuvo, por qué y los dos caminos: resolver lo que falta y seguir desde donde quedó, o dejar la ruta. Muéstralo,
termina el turno y espera su decisión, también en una ruta con todas las etapas seguidas.

- **Seguir.** Cuando esté resuelto, `encorelab medida start`: retoma la misma etapa, o la intenta de nuevo si no
  había empezado.
- **Dejarla.** `encorelab medida leave --by human --reason "<sus palabras>"`. Después detente: el ciclo se abre solo
  si ella lo pide.

Si el motivo es un mensaje técnico, tradúcelo antes de mostrarlo, aunque `PARA TI` diga «tal cual». Ejemplo: «la
preparación «facts» falló: [Errno 21] Is a directory…» quiere decir que EncoreLab no pudo leer o escribir un archivo
al revisar qué hay en el sistema, y el final del mensaje dice cuál. Si dice «EncoreLab tuvo un error inesperado al
preparar…», ya viene en simple: el detalle técnico del final déjalo, es para quien lo revise.

## Retomar

`encorelab resume` muestra «Ruta: a la medida» y en qué va. Desde cualquier estado, `encorelab medida next` devuelve
el paso que toca: la pregunta que faltaba, la propuesta sin responder, la etapa por empezar o el mismo encargo de la
etapa en curso (`encorelab medida start` sobre una etapa ya empezada no la reinicia).

- Cuando le cuentes a la persona dónde va, usa los alias (El Sereno, El Sapo) y di el paso siguiente con palabras. No
  le muestres nombres de agente como `encore-scout` ni comandos.
- Si pregunta «¿en qué vamos?» en cualquier momento: corre `encorelab medida` y cuéntaselo en hasta 5 líneas, sin
  comandos ni rutas de archivo. Si hay una pregunta pendiente, repítela al final.
- Si `resume` muestra el mapa del ciclo y además dice que la ruta a su medida terminó y falta decir si quedó bien,
  `encorelab medida next` trae esa pregunta. Va primero, y `resume` la pone antes de «Falta saber cómo prefiere
  trabajar la persona»: el modo del proyecto se pregunta después, si ella quiere el ciclo.
- Si dice que terminó con una recomendación, esa es la ruta que le llevas a La Brújula cuando la persona quiera
  empezar el ciclo.
- Si dice «Quedó una ruta a la medida a medio armar que ya no aplica», el ciclo ya empezó: díselo en una línea y
  sigue con el ciclo. Quitarla lo decide ella (`encorelab medida leave --by human`).
- Si dice que el archivo de la ruta a la medida está dañado, mira *Cuando un comando no puede*.
- Si `resume` avisa que los agentes del proyecto son de otra versión, primero `encorelab update`.

## Borrador olvidado

La persona pide el ciclo y `resume` muestra una ruta a medio armar o una propuesta sin responder.

- **Paso a paso.** Pregúntale en el chat: «Tienes una ruta a tu medida a medio armar. ¿La seguimos, o la dejo y
  partimos con el ciclo completo?». Si la deja: `encorelab medida leave --by human` y sigue con el ciclo. No avances
  el ciclo con el borrador en pie.
- **Etapa autónoma y piloto automático.** No preguntas. Avisa en una línea que la ruta a medio armar queda archivada
  y sigue con el ciclo: el kernel la archiva solo al avanzar.

## Piloto automático y etapa autónoma

- **Antes de que exista la ruta.** La entrevista se hace igual, pero la primera pregunta va en el chat, nunca por
  menú, y el objetivo se guarda con `--by human`: abrir una ruta lo pide la persona. Si al terminar el turno el
  asistente te empuja a seguir el ciclo, no sigas: ella pidió la ruta y esperas su respuesta.
- **Con la ruta aceptada.** Manda cómo se recorre la ruta, no el modo del proyecto. `encorelab mode <valor>` se
  rechaza hasta que la ruta termine o se deje. Para cambiar cómo se recorre, solo si ella lo pide:
  `encorelab medida mode por-etapas --by human` o `encorelab medida mode seguidas --by human`.
- Los avisos de firma usan las palabras del ciclo: en una ruta con todas las etapas seguidas dicen «en etapa
  autónoma». Es lo mismo.
- Al terminar o dejar la ruta vuelve a valer el modo del proyecto.

## Cuando un comando no puede

| Responde | Qué haces |
|---|---|
| «Este proyecto aún no tiene EncoreLab…» | Prepáralo: `encorelab init --yes --primary <claude, codex o gemini>`, sin `--route` ni `--mode`. No le muestres a la persona la línea «Tu ruta: …» que imprime: es la ruta por defecto del ciclo, no la suya. |
| «otro comando de la ruta a la medida está escribiendo…» | Espera unos segundos y repite el mismo comando. Si un comando anterior murió puede durar hasta 5 minutos. No borres `.encorelab/assisted.lock` ni se lo pidas a la persona. |
| «el archivo de la ruta a la medida está dañado…» | Hay una sola salida. Díselo a la persona y, si está de acuerdo, `encorelab medida leave --by human`: lo guarda aparte y libera el proyecto. No intentes arreglar el archivo. |
| «el ciclo de este proyecto ya empezó…» | La ruta a la medida se arma antes de empezar un ciclo o cuando concluye. Díselo y sigue con el ciclo. |
| «La ruta a la medida no está disponible aquí…» | Ese paquete no trae el catálogo de agentes. Dile qué ruta le recomienda el mensaje, no vuelvas a ofrecerle la ruta a la medida en ese proyecto y sigue con el ciclo normal. |
| «… indica quién firma» · «falta la firma…» | Ese acto es de la persona: no lo firmes. Haz lo que el mensaje dice después de «Si decide el agente»; `--by human` solo si ella lo pidió. |
| `encorelab state advance` rechazado: «este proyecto lleva una ruta a la medida aceptada…» | Estás en una ruta a la medida: `encorelab medida next`. |

## Al terminar o dejar la ruta

Después de guardar la respuesta final la ruta queda cerrada: no preguntes nada más. Lo mismo después de dejarla: no
abras el ciclo por tu cuenta, aunque `resume` vuelva a mostrar el piloto automático o el asistente te empuje a seguir
al terminar el turno. `encorelab medida next` abriría una ruta nueva desde la primera pregunta, así que córrelo solo
si la persona pide otra ruta, por ejemplo con lo que faltó. Si quiere el ciclo completo, es el `/encorelab` de siempre.
