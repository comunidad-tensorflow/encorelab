<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
> **Contexto adicional necesario**: solo el elemento objetivo, cuando la solicitud no nombra uno que se resuelva de forma única en la página.

Generate es la vía rápida hacia el modo live: el usuario nombra un elemento, una dirección y una cantidad en una sola frase, y en menos de un minuto está recorriendo variantes en su navegador. Un comando levanta el helper, le entrega el elemento al overlay en la página que tu harness ya muestra (se desplaza hasta él, lo selecciona y dispara el mismo Go que dispara un clic) y devuelve el evento generate; una edición escribe las variantes; una llamada responde y espera la elección del usuario, que el propio helper incorpora al código fuente. Este archivo es dueño de la plomería de la vía; desde el evento en adelante el trabajo de diseño es el de [live.md](live.md), sin cambios, así que léelo completo ahora si aún no lo has hecho en esta sesión.

**Solo web.** El overlay de navegador del modo live no tiene equivalente nativo; en proyectos `ios` / `android` / `adaptive`, rechaza este comando y ofrece `bolder` o `quieter` sobre el código fuente.

La plomería es donde la vía ahorra tiempo: un comando inicia la sesión alrededor de la página que tu harness ya muestra, una llamada responde y espera, y nada de esto es un navegador que tengas que vigilar. El trabajo de diseño no es donde ahorra tiempo. La preparación corre como en cualquier comando (`impeccable context`, esta referencia, craft-floor.md antes de la edición), y las variantes se planifican, se escriben y se aceptan exactamente como lo hace una sesión live.

Tres prohibiciones cubren las formas conocidas en que este comando sale mal:

- **Nunca ejecutes init ni document, y nunca pidas PRODUCT.md ni DESIGN.md.** Cuando existen, el comando de inicio los imprime bajo `boot` y los usas. Cuando no existen, lo dice (`contextMissing`, `contextNote`) y tú extraes la identidad del evento (Paso 3). Un archivo ausente nunca es motivo para entrevistar al usuario dentro de este comando; ofrece `init` en una línea cuando termine la sesión.
- **Nunca escribas a mano un wrapper de variantes ni inventes un id de sesión.** Solo el navegador acuña ids de sesión (8 caracteres hex, en Go). Un evento faltante se arregla volviendo a ejecutar el Paso 2, nunca con una edición directa del código fuente.
- **No actúes sobre los hallazgos de los hooks mientras haya marcadores live en el archivo**, y no reestilices las variantes para apaciguarlos; el accept verifica el archivo una vez que la variante es permanente.

## Paso 1: Interpretar la solicitud

Tres partes, todas sacadas de la frase del usuario:

- **Un número en la solicitud**: esa es la cantidad. **Sin número**: 3. El protocolo limita la cantidad a 8.
- **La redacción de la dirección** se mapea al vocabulario de acciones live; nunca inventes un valor de acción nuevo:
  - **audaz, más audaz, más fuerte, con más impacto (bold, bolder, stronger, punchier)**: `bolder`
  - **sobrio, más calmo, más suave, atenuado (quiet, calmer, softer, toned down)**: `quieter`
  - **más simple, minimalista, depurado (simpler, minimal, stripped)**: `distill`
  - **refinado, ajustado, pulido (refined, tightened, polished)**: `polish`
  - **palabras de fuente y tipografía**: `typeset`
  - **palabras de color**: `colorize`
  - **palabras de disposición y espaciado**: `layout`
  - **palabras de dispositivo y breakpoint**: `adapt`
  - **palabras de movimiento**: `animate`
  - **palabras de juego y simpatía (playful)**: `delight`
  - **palabras de romper las reglas**: `overdrive`
  - **Una redacción que expresa intención pero no usa ninguna palabra del vocabulario** ("que parezca de un banco", "más cálido", "más premium"): `impeccable`, pasando la redacción del usuario como prompt.
  - **Una acción encaja Y viene intención adicional** ("más audaz, pero mantenlo monocromático"): esa acción, con el resto como prompt.
  - **La redacción no nombra ninguna dirección** ("mejor", "mejóralo", "más bonito", "diferente", "fresco", "nuevo", "rediseña", "arregla", "algunas opciones", "ideas", "alternativas", o solo "variantes" sin nada más): Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. Haz una sola pregunta, ofreciendo el vocabulario: *"¿Qué dirección deben tomar las variantes? más audaz (bolder), más sobria (quieter), más simple (distill), pulida (polish), tipografía (typeset), color (colorize), layout, movimiento (animate), lúdica (delight) o rompe-reglas (overdrive)."* Mapea la respuesta con esta lista; una respuesta que sigue abierta ("sorpréndeme", "elige tú") es `impeccable` con la redacción original del usuario como prompt, y el Paso 2 empieza con esa respuesta.
- **La descripción del elemento** ("las tarjetas de precios", "el título del hero"): el Paso 2 la resuelve a un selector.

Listo cuando tengas una acción del vocabulario (preguntada, cuando la solicitud no nombró ninguna dirección), una cantidad del 1 al 8 y la descripción del elemento.

## Paso 2: Reutilizar la página y luego iniciar

**Reutiliza** el servidor de desarrollo que ya está corriendo y la pestaña en la que tu harness ya lo muestra; un segundo servidor o una segunda ventana de navegador es la falla que este paso previene.

1. **Encuentra el servidor de desarrollo**, empezando por la fuente más barata, y detente en la primera que lo dé: el mensaje del usuario, una pestaña de navegador ya abierta en la app (Claude Code: un origen en `tabs_context`), un servidor que tu harness inició (Claude Code: `preview_list`), una terminal que imprimió su URL. Su origen es tu `--dev-url`. **Sin resultado**: deja fuera `--dev-url` y ejecuta el comando de inicio sin espera; el boot busca un servidor en ejecución y su veredicto indica el siguiente movimiento. `browser_needed` trae el `devUrl` que encontró: ábrelo como en el punto 2 y vuelve a ejecutar con `--dev-url <devUrl> --wait-for-browser 60000`. `no_dev_server` significa que nada sirve la app: inicia el script de desarrollo como indica el veredicto (Claude Code: `preview_start`; Cursor: una terminal en segundo plano; Codex: un exec del que cedes el control), espera su URL y vuelve a ejecutar con `--dev-url <url>`.
2. **Abre en tu navegador la página que renderiza el elemento y luego inicia.** La ruta que nombra la solicitud, o si no, la que sirve `--target`; `--dev-url` toma solo el origen.
   - **Cursor** (`browser_navigate`) y **Claude Code** (`navigate`, que abre el panel Browser cuando está cerrado y toma el `tabId` de `tabs_context` cuando ya hay una pestaña en ese origen): abre la URL y luego ejecuta el comando de inicio con `--dev-url <url> --wait-for-browser 60000`. El boot inyecta el overlay y la página se recarga con él mientras el comando espera. Tu herramienta de navegador es el único que abre en estos harnesses; el motor ignora `--open` ahí.
   - **Sin herramienta de navegador** (Codex, otros): ejecuta el comando de inicio con `--open --wait-for-browser 120000`; abre el navegador del sistema, y la espera más larga cubre el tiempo que el usuario tarda en encontrar la pestaña. **Si vuelve `browser_open_failed`**: dile al usuario la `url` en una línea y vuelve a ejecutar con `--wait-for-browser 120000`.

```bash
.claude/skills/impeccable/scripts/impeccable live-generate --target src/App.jsx --dev-url http://127.0.0.1:5173/ --selector ".pricing-grid" --action bolder --count 3 --boot --wait-for-browser 60000
```

Ejecútalo en primer plano en Cursor y Claude Code (retorna dentro de la espera); en Codex, en un exec del que cedes el control, de la misma forma en que el Paso 3 ejecuta el poll.

- `--target`: el archivo que renderiza el elemento cuando la solicitud o el proyecto lo hacen obvio; omítelo en caso contrario.
- `--dev-url`: el origen del punto 1; si lo omites, el boot lo busca.
- `--selector`: primero una clase única, luego una etiqueta de landmark más clase, un id al final (cada variante monta una copia del elemento, así que un id se repite en el DOM). **La solicitud nombra un componente repetido en plural** ("las tarjetas de precios"): apunta al contenedor que guarda el conjunto, de modo que una hoja de estilos con alcance reestilice cada instancia. Se permite una lectura del archivo fuente que renderiza el elemento cuando el selector no es obvio; `--dry-run` resuelve e informa sin iniciar nada cuando no estás seguro.
- `--boot`: ejecuta el boot de la vía (PRODUCT.md y DESIGN.md cargados de nuevo para el helper, archivos ausentes tolerados, dev URL encontrada, barra inferior oculta mientras viva el helper) y reutiliza un helper que ya esté corriendo. Su resultado viaja como `boot`.
- También disponibles: `--prompt`, `--text` (conserva solo las coincidencias cuyo texto visible contiene un fragmento), `--index` (selección entre las coincidencias, empezando en 1).

Lee la salida en este orden: `boot` (o `boot.contextMissing` con `boot.contextNote`: la página es la fuente de verdad, según la nota), luego `event`, el evento generate de `sessionId`, con las mismas `_instructions` que recibe un Go del usuario. Cada veredicto trae `_instructions`, y ganan sobre tu recuerdo de este archivo; los casos cuyo movimiento es decisión tuya:

- **`ambiguous`**: se listan los candidatos; apunta a su contenedor común, o vuelve a ejecutar con `--text "<texto visible>"` o `--index <n>`.
- **`dev_server_gone`**: el servidor de desarrollo dejó de responder mientras el comando esperaba la página (en Cursor, un servidor que inició otro chat muere con ese chat). Inícialo como indica el veredicto y vuelve a ejecutar con `--dev-url <url>`.
- **`no_match`**: la pestaña está en una ruta que no renderiza el elemento (navega a la ruta correcta y vuelve a ejecutar), o el selector es incorrecto (deriva uno mejor del código fuente, o agrega `--text`).
- **`config_missing` / `config_invalid`** bajo `bootError`: sigue primero [live-setup.md](live-setup.md) y luego vuelve a ejecutar.
- **`event: null`** con `ok: true`: el evento fue más lento que la espera; ejecuta `.claude/skills/impeccable/scripts/impeccable live-poll` una vez para recogerlo y continúa.

Listo cuando la salida muestre `ok: true`, un `sessionId` y un `event`, alcanzado con a lo sumo un servidor iniciado y una pestaña abierta por ti.

## Paso 3: Generar

El evento es un evento `generate` estándar: el contexto del elemento elegido, un scaffold con preflight y `_instructions` que nombran la referencia de la acción, la sección de planificación y el splice exacto. Manéjalo exactamente según **Handle generate** de live.md, que es dueño de todo desde el bloqueo de identidad hasta la respuesta de done: lee la referencia de la acción y craft-floor.md como indica, planifica según la sección 4 (primero la identidad, luego el modo, luego tres ejes primarios distintos, luego la prueba de entrecerrar los ojos), declara los knobs según la sección 7 y entrega según la sección 6 (un reemplazo completo del elemento por variante, el CSS de preview más cada variante en una sola edición en el splice del scaffold). La vía no cambia nada sobre lo que puede ser una variante: los movimientos que haría una sesión live sobre este elemento (un nivel promovido, un conjunto reestructurado, una tarjeta reordenada, una superficie distinta) también están abiertos aquí. Nunca captures la pantalla de la página; el preview del overlay es el canal de revisión hasta el accept.

**Responde y espera en una sola llamada**, con el archivo que escribiste:

```bash
.claude/skills/impeccable/scripts/impeccable live-poll --reply EVENT_ID done --file src/App.jsx --then-poll
```

Esto responde done (el navegador monta las variantes) y luego se bloquea hasta que llega la elección del usuario, así que ejecútalo como tu harness ejecuta una espera larga: **Claude Code** en primer plano con el timeout más largo de tu herramienta (600000 ms), de modo que quedas en pausa hasta que llegue la elección; **Codex** en un exec en primer plano del que cedes el control; **Cursor** en una terminal en segundo plano con notificación en `"type":"(accept|discard|variant_mount_failed|exit)"`. Nunca pases un `--timeout=` corto. Mientras corre no hay nada más que hacer: nunca hagas sleep y nunca consultes su salida con un temporizador; un harness que lo manda a segundo plano te despierta cuando termina. `{"type":"timeout"}` significa que el usuario aún no ha elegido: vuelve a ejecutar `live-poll` y sigue esperando. Si la edición falla después de que el navegador pasó a GENERATING, usa `--reply EVENT_ID error "Motivo breve"` (sin `--then-poll`) para que la barra se reinicie.

Luego dile al usuario, en una línea, dónde están sus variantes: *"Tres variantes [más audaces] están en vivo sobre [las tarjetas de precios]: recórrelas con las flechas de la barra flotante, ajusta los knobs de Tune y acepta la que te guste."*

Fuera de la ruta de reemplazo, lee la sección correspondiente de live.md antes de actuar: `scaffold.previewMode: "svelte-component"` (los previews de Svelte se editan como componentes y su accept es mecánico), `mode: "insert"`, `variant_mount_failed`, `steer`, `manual_edit_apply` y cualquier error de wrap con `fallback: "agent-driven"`.

## Paso 4: Aceptar y cerrar

La llamada del Paso 3 devuelve la elección del usuario. **`discard`**: no hay nada que hacer. **`accept`**: `_acceptResult.carbonize: true` es el caso normal, y la limpieza es **Required after accept** de live.md, sin cambios: mueve las reglas de la variante aceptada a la hoja de estilos que ya es dueña del elemento, con selectores reales, incorpora los valores de knob elegidos, desenvuelve el elemento y elimina todos los atributos `data-impeccable-*`, borra el bloque `<style>` en línea y los dos marcadores `impeccable-carbonize`, luego `.claude/skills/impeccable/scripts/impeccable live-complete --id SESSION_ID` y confirma `phase: "completed"`. (`baked: true` aparece solo cuando el accept se ejecutó con `--bake`; en ese caso el helper ya hizo permanente la variante y no se debe ningún `live-complete`.)

Cierra sin que te lo pidan, apenas la elección esté manejada:

```bash
.claude/skills/impeccable/scripts/impeccable live-server stop
```

Detenerlo elimina el script inyectado y recarga la página una vez: el usuario ve el diseño aceptado sin la cromática del overlay, servido todavía por su servidor de desarrollo. **Nunca mates ni reinicies el servidor de desarrollo**, incluido uno que iniciaste tú en el Paso 2.

- **El usuario pide más variantes antes de que cerraras**: omite el cierre, ejecuta de nuevo el Paso 2 para el siguiente elemento (el helper se reutiliza) y cierra tras la última elección.
- **Interrumpido o sin certeza del estado**: `.claude/skills/impeccable/scripts/impeccable live-status`, luego `live-resume`; el journal bajo `.impeccable/live/sessions/` es el canónico.

Listo cuando el helper esté detenido y el sitio de desarrollo siga respondiendo con el diseño aceptado.
