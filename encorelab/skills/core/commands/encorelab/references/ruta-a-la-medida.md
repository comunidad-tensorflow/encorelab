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
| `pregunta 1 de 10` | Pregunta qué quiere lograr. Si ya lo dijo, junto al comando o al pedirte la ruta, no se lo preguntes de nuevo: guárdalo con sus palabras, solo la parte que dice qué quiere lograr. No lo resumas ni lo redactes tú: «Esto entendí» se lo muestra para que lo corrija. |
| `pregunta 9 de 10` | «¿Algo más que debamos saber?» es opcional. Un «no» o un silencio se guarda como `nada`, sin insistir. |
| `pregunta 3 de 10, segunda parte`, cuando `PARA TI` dice que eligió «Otra cosa» | El bloque trae un hueco, `<etiqueta de la opción que elegiste>`. Elige en `OPCIONES` la que más se parece a su objetivo, pon su etiqueta en el hueco antes de mostrarlo y agrega debajo una frase de por qué. No inventes opciones. |
| `pregunta 3 de 10`, cuando `PARA TI` dice que eso lleva a una de las seis rutas | Confírmalo con ella y guárdalo sin `--deduced`. Si dice que no, muéstrale la lista de `OPCIONES`. |
| `segunda vuelta, pregunta N de M` | Son las preguntas después de pedir otra propuesta. Ofrece solo las opciones que trae el paso: si falta una (por ejemplo «menos»), es porque en esta ruta no cambia nada. |
| `esto entendí` | Muéstralo entero. Si está bien: `encorelab medida propose`. Si corrige algo: `encorelab medida answer <id> <valor>` y mira otra vez el paso. El `<id>` sale de la parte `PREGUNTAS` del paso, que trae el de cada respuesta que se puede corregir. Si ese comando avisa «Dejaron de valer estas respuestas…», el aviso nombra las que se anularon: no las des por respondidas. El paso que sigue dice cuál se pregunta ahora, y puede que alguna no vuelva a preguntarse. Si el aviso agrega «Si el programa vuelve a preguntar alguna, pregúntasela a ella aunque ya la haya respondido…», entre las anuladas hay una que responde solo la persona, como la forma de recorrer la ruta: cuando el programa la pregunte, se la haces de nuevo y no repites su respuesta anterior con `--by human`. Si lo que está mal es lo que necesita, no deduzcas otra cosa: muéstrale la lista de *Las necesidades*, más abajo, y guarda lo que elija con `encorelab medida answer necesitas <valor>`. |
| `esto entendí`, cuando pidió desde el principio la seguridad y también la base de datos | La pregunta 3 guarda una sola necesidad: en ese caso es `seguridad`, y la base de datos se suma aparte. Si el bloque no la nombra, no lo muestres todavía: `encorelab medida answer extras base-de-datos --deduced` y mira otra vez el paso. La ruta pasa a tener dos etapas, así que antes puede venir la pregunta de cómo recorrerla, que responde ella. El bloque nuevo dice que además se revisa la base de datos y que lo dedujiste: si no era eso, ella lo corrige ahí. Si el programa responde que ese valor no vale, es que no detectó una base de datos en el proyecto: díselo en simple y muestra el bloque como estaba. Hoy es lo único que se suma así. |
| `propuesta N` | Muéstrala completa, con la tabla y los avisos. Espera su decisión: aceptar (`encorelab medida accept --by human`), pedir otra (`encorelab medida redo --reason "<qué no le sirve, con sus palabras>" --by human`) o dejarla (`encorelab medida leave --by human`). |
| `la ruta sale igual` · `no queda ninguna etapa` | No llames a `propose` a secas. Muéstrale el bloque y espera a que elija: no recomiendes una salida ni redactes el objetivo por ella. El comando de cada salida viene en `DESPUÉS`. En `la ruta sale igual`, la primera salida es dejar las mismas etapas: los agentes trabajan tomando en cuenta lo que pidió al rechazar la propuesta. Si la elige, `encorelab medida answer mismas si`, sin `--by human`: después viene `esto entendí` y, con `encorelab medida propose`, una propuesta nueva con las mismas etapas y la línea «Cambió respecto de la anterior…». En `no queda ninguna etapa` esa salida no existe. Si pide armarla «con otro equipo», es el único caso en que la secuencia la propones tú, como dice `PARA TI`: elige en la lista «Agentes que pueden ser etapa», que viene en `DESPUÉS`, los que sirven a su objetivo, ensaya con `encorelab medida check --stages <agente,agente>` y ármala con `encorelab medida propose --stages <agente,agente>`. A ella no le muestres esa lista de nombres internos. Sigue siendo una propuesta: la acepta, pide otra o la deja ella. |
| `ruta aceptada, falta empezar` | `encorelab medida start` ahora, sin preguntar. |
| `sigue la etapa N de M` | Sale en las rutas con todas las etapas seguidas. Si trae un bloque, es la tarjeta de la etapa recién cerrada: muéstraselo como aviso. Primero escribes el bloque en el chat y después, sin esperar respuesta, `encorelab medida start`. |
| `etapa N de M: <alias> (<agente>)` | Es el encargo de la etapa. Ver *La etapa*. |
| `etapa N de M cerrada` | Muestra el bloque, que trae la tarjeta de la etapa, y termina el turno. Si la etapa se cerró en este mismo turno, no sigas: espera su «continuar». Solo «continuar» o «sigue», escritos después de ver ese resumen, empiezan la etapa siguiente: con uno de ellos, `encorelab medida start`. Un «continuar» escrito antes de ese resumen (el que empezó la etapa recién cerrada) no vale para la etapa siguiente. `/encoreresume` y `/encorelab` tampoco cuentan como «continuar»: ver *Retomar*. |
| `ruta detenida …` | Ver *Ruta detenida*. |
| `ruta terminada, falta la confirmación` | Muestra el bloque: trae el resumen final y la pregunta. Guarda su respuesta con `encorelab medida answer exito-final <si, en-parte o no> --by human`. |
| `ruta cerrada` | Es lo que responde ese comando al guardar la respuesta final. Su bloque es la despedida: muéstraselo y termina el turno. Ver *Al terminar o dejar la ruta*. |
| `te conviene una de las seis rutas` | Muéstralo. Si está de acuerdo, sigue con el ciclo normal y dile a La Brújula qué ruta recomendó la entrevista. Si ella vuelve a pedir una ruta y sale este mismo paso, no se lo repitas: pregúntale qué quiere lograr y guárdalo con el comando de `DESPUÉS`. |
| `todavía no tengo una ruta` | Díselo tal cual. No improvises una ruta por tu cuenta. Si ella vuelve a pedir una ruta y sale este mismo paso, no se lo repitas: pregúntale qué quiere lograr y guárdalo con el comando de `DESPUÉS`. |

**Las tarjetas.** La tarjeta de una etapa son las líneas «Etapa N de M cerrada», «Hizo», «Entregó» y, si las hay,
«Resultado», «Decidió sin preguntarte», «Riesgos» y «Quedó abierto». `encorelab medida close` responde «✓ etapa N de
M cerrada: <alias>» y, debajo, el paso que sigue. La tarjeta nunca viene suelta: viene dentro del bloque de ese paso,
y la persona la ve ahí, una sola vez. Le muestras ese bloque y nada de lo que queda fuera de él:

- En `etapa N de M cerrada` y en `sigue la etapa N de M`, el bloque es la tarjeta de la etapa recién cerrada.
- En `ruta terminada, falta la confirmación`, el bloque es el resumen final: dice lo que hizo cada etapa y, debajo
  de cada una, sus riesgos y lo que quedó abierto. También trae las decisiones que se tomaron sin preguntarle.
- Mientras la ruta sigue abierta, `encorelab recap` vuelve a imprimir las tarjetas de las etapas cerradas. Cuando
  termina, el detalle queda en `<salida>/ruta-a-la-medida.md`.

**Si una decisión no le calza.** La tarjeta y el resumen final muestran cada decisión con palabras, sin su código. Si
la persona dice que una no le calza, busca su id con `encorelab decide list` y anota lo que ella dijo, con sus
palabras: `encorelab decide review <id> --change "<lo que ella dijo>" --by human`. Solo si ella lo pide: tú no revisas
las decisiones por ella. Ese comando deja anotado el cambio y no rehace el trabajo de la etapa: díselo en simple, sin
mostrarle el código ni el comando. Lo que el comando responde sobre «el siguiente encore» es del ciclo: no se lo
repitas. Después vuelve a lo que el paso esperaba de ella: su «continuar» o la respuesta final.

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
  el proyecto ya permite aplicarlos. Ese permiso lo da solo la persona, a mano: pone `allowLegacyEdits` en `true` en
  `.encorelab/config.json` antes de que empiece la etapa que hace los cambios. El aviso no nombra el permiso ni ese
  archivo: si ella pregunta cómo darlo, explícaselo en simple. No ofrezcas editar ese archivo por ella y no lo edites.
- **Todas las etapas seguidas.** No le preguntas nada a la persona: decides, lo anotas con `encorelab decide add` y,
  al cerrar una etapa, empiezas la siguiente sin esperar. El paso `sigue la etapa N de M` trae la tarjeta de la etapa
  cerrada en su bloque: muéstraselo como aviso, sin preguntar. El resumen final le muestra lo que se decidió sin ella.
  Escribe la pregunta y lo elegido de cada decisión en palabras simples, como pide el encargo de la etapa: la persona
  las lee tal cual en la tarjeta y en el resumen final.

## Ruta detenida

Cuando `encorelab medida close` o `encorelab medida start` responden «RUTA DETENIDA…», esa misma salida trae
debajo el paso `ruta detenida …` completo, el mismo que da `encorelab medida next`. Su bloque dice qué etapa se
detuvo, por qué y los dos caminos: resolver lo que falta y seguir desde donde quedó, o dejar la ruta. Muéstralo,
termina el turno y espera su decisión, también en una ruta con todas las etapas seguidas.

- **Seguir.** Cuando esté resuelto, `encorelab medida start`: retoma la misma etapa, o la intenta de nuevo si no
  había empezado.
- **Dejarla.** `encorelab medida leave --by human --reason "<sus palabras>"`. Después detente: el ciclo se abre solo
  si ella lo pide.

Si el motivo que trae el bloque es un mensaje técnico, dilo en simple antes de mostrarlo: lo pide `PARA TI` en ese
paso.

Si el bloque dice «EncoreLab tuvo un error inesperado al preparar…», ya viene en simple y los caminos son otros:
intentarlo de nuevo o dejar la ruta. No es algo que ella tenga que resolver.

Si `PARA TI` trae aparte el mensaje técnico de un error, ese mensaje no va en el bloque: dáselo solo a quien lo pida
para revisarlo.

## Retomar

`encorelab resume` muestra «Ruta: a la medida» y en qué va. Desde cualquier estado, `encorelab medida next` devuelve
el paso que toca: la pregunta que faltaba, la propuesta sin responder, la etapa por empezar o el mismo encargo de la
etapa en curso (`encorelab medida start` sobre una etapa ya empezada no la reinicia).

**Una sola regla para retomar.** Vale cuando la persona vuelve con `/encoreresume`, o con `/encorelab` en una
conversación nueva. Depende de lo que diga `resume`:

- **Dice «Ruta: a la medida».** Primero le cuentas dónde va, en hasta 5 líneas, con los alias y sin comandos ni rutas
  de archivo, y le muestras el bloque del paso pendiente (`encorelab medida next`), si trae uno. Después:
  - **Ruta por etapas, entre dos etapas** (el paso es `etapa N de M cerrada`). Esperas su «continuar». Solo
    «continuar» o «sigue», escritos después de ver ese resumen, empiezan la etapa siguiente: `/encoreresume` y
    `/encorelab` no cuentan como «continuar».
  - **Ruta con todas las etapas seguidas.** Se lo cuentas y sigues, sin esperar.
  - **Cualquier otro paso** (una pregunta, la propuesta, una etapa a medio hacer). Haces lo que dice ese paso.
- **Trae la línea «Ruta a la medida: terminó…».** La ruta ya terminó. No preguntas el modo ni abres el ciclo, aunque
  `resume` diga «Falta saber cómo prefiere trabajar la persona»: eso es del ciclo completo y se hace cuando ella lo
  pida.
  - **Esa línea dice «Falta decir si quedó bien».** `encorelab medida next` trae el resumen final y esa pregunta: va
    primero.
  - **No lo dice.** Se la cuentas desde `<salida>/ruta-a-la-medida.md`, en hasta 5 líneas y sin comandos. No corras
    `encorelab medida next`: empezaría una ruta nueva. Si ella no dijo qué necesita ahora, pregúntaselo: otra ruta a
    su medida, o rehacer o renovar el sistema completo.

Si la conversación nueva empieza con «continuar» o «sigue», vale la misma regla, con una diferencia: entre dos etapas
ese mensaje sí es su «continuar», porque ella vio el resumen cuando la etapa cerró. Dile en una línea qué etapa
empieza y empiézala.

Además, al retomar:

- Cuando le cuentes a la persona dónde va, usa los alias (El Sereno, El Sapo) y di el paso siguiente con palabras. No
  le muestres nombres de agente como `encore-scout` ni comandos.
- Si pregunta «¿en qué vamos?» en cualquier momento: corre `encorelab medida` y cuéntaselo en hasta 5 líneas, sin
  comandos ni rutas de archivo. Si hay una pregunta pendiente, repítela al final.
- Si el ciclo ya empezó y `resume` dice que quedó pendiente decir si la ruta quedó bien, díselo en una línea y sigue
  con el ciclo. Cuando ella quiera responder, `encorelab medida next` trae esa pregunta.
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

- **Después de la respuesta final.** `encorelab medida answer exito-final …` responde con el paso `ruta cerrada`. Su
  bloque es la despedida: muéstraselo y nada más. Termina el turno y no preguntes nada más.
- **Después de dejarla.** `encorelab medida leave` no trae bloque. Dile en una línea que la ruta quedó dejada y que lo
  que ya se hizo se conserva, y detente.
- **Nunca le das comandos de terminal ni rutas de archivo por tu cuenta.** Ella ve los que trae un bloque. Otro, solo
  si te lo pide.
- **Si pregunta cómo se aplican los cambios preparados,** díselo en simple: los aplica quien mantiene su sistema. Si
  prefiere que los aplique un agente, ella da el permiso antes de empezar una ruta nueva (ver *Etapas que cambian
  código*, en *La etapa*).
- **Si pregunta por construir, o por el ciclo completo,** explícaselo en simple y dile que empieza escribiendo
  `/encorelab` (en Codex, `$encorelab`). La pregunta de cómo quiere trabajar no se hace todavía: es del ciclo, y se
  hace cuando ella lo empiece.
- **No abres el ciclo ni otra ruta por tu cuenta,** aunque `resume` vuelva a mostrar el piloto automático o el
  asistente te empuje a seguir al terminar el turno. `encorelab medida next` córrelo solo si ella pide otra ruta, por
  ejemplo con lo que faltó. Después de una ruta que se recorrió o se dejó, devuelve la primera pregunta de una ruta
  nueva. Después de una que terminó sin etapas (`te conviene una de las seis rutas` o `todavía no tengo una ruta`),
  repite ese mismo paso: la ruta nueva se abre con el comando de su `DESPUÉS`.
