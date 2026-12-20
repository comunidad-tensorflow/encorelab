<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
Modo interactivo de variantes en vivo: selecciona elementos en el navegador, elige una acción de diseño y obtén variantes HTML+CSS generadas por IA, intercambiadas en caliente mediante el HMR del servidor de desarrollo.

## Requisitos previos

Un servidor de desarrollo con HMR en ejecución (Vite, Next.js, Bun, etc.), O un archivo HTML estático abierto en el navegador. Si el puerto por defecto del servidor de desarrollo está ocupado, lo más probable es que la app YA esté corriendo; sondea la URL por defecto antes de lanzar un segundo servidor.

La edición en vivo requiere un checkout local; la inyección en sitios de producción desplegados (incluido HTTPS) no está soportada. Para inspeccionar producción, usa `.claude/skills/impeccable/scripts/impeccable detect <url>` o la extensión del navegador, no el helper de live. No desactives la seguridad del navegador ni debilites el CSP de producción para habilitar el modo live.

## El contrato (léelo una vez)

Ejecuta en orden. Ningún paso omitido, ningún paso reordenado. Toda salida de herramienta en modo live puede traer un campo `_instructions`: es el siguiente paso autorizado para esa situación exacta, con los ids y rutas reales sustituidos; cuando entra en conflicto con tu recuerdo de este documento, `_instructions` manda.

1. `impeccable live`: arranque. Si la petición nombra o implica un archivo, una ruta o una app dentro de un monorepo, infiere la ruta concreta y ejecuta en su lugar `.claude/skills/impeccable/scripts/impeccable live --target <path>`; luego ejecuta el resto de esta sesión live desde el `projectRoot` devuelto. El arranque resuelve la raíz de la app a partir de los archivos de configuración del servidor de desarrollo y la persiste en `.impeccable/live/roots.json`; cada helper se reancla a ese manifiesto al iniciar (un cwd equivocado no puede bifurcar el estado de la sesión), PRODUCT.md / DESIGN.md se descubren hacia arriba hasta la raíz de git y los argumentos relativos de los helpers como `--file` se resuelven contra la raíz de la app.
2. Abre la URL de la app que sirve `pageFile` (infiérela de `package.json`, la documentación, la salida de la terminal o una pestaña abierta). Nunca uses `serverPort`; es el helper, no la app. **Cursor:** haz `browser_navigate` a esa URL antes de sondear; no lo omitas. **Otros harnesses:** usa la herramienta de navegador disponible; si la URL es incierta, pregunta una vez al usuario.
3. Bucle de sondeo con el timeout largo por defecto (600000 ms). Ejecuta `impeccable live-poll` de nuevo inmediatamente después de cada evento o `--reply`; Codex ejecuta este sondeo de un solo disparo en primer plano. Nunca pases un `--timeout=` corto. La **marca Impeccable** de la barra global se atenúa con un punto ámbar pulsante cuando nada está sondeando `/poll`; reinicia `impeccable live-poll` para reconectar.
4. En `generate`: reutiliza `event.scaffold` cuando esté presente; lee la captura de pantalla si existe; carga la referencia de la acción; entrega las variantes; `--reply done`; vuelve a sondear. Genera en este hilo: ya tienes los tokens y el layout del proyecto. La vista previa del overlay ES el canal de verificación; no tomes capturas, no vuelvas a renderizar ni hagas QA de las variantes entre generate y accept. Aplica por construcción los pisos de contraste, espaciado y tipografía de craft-floor mientras escribes; la verificación completa se hace una sola vez en accept, sobre la variante elegida.
5. En `steer`: lee el mensaje y `pageUrl`; haz el trabajo; `--reply steer_done`; vuelve a sondear. Sin acuse de recepción.
6. En `accept` / `discard`: el script de sondeo ejecuta `impeccable live-accept`, acusa la entrega e imprime `_completionAck`. Los accept/discard simples son terminales de inmediato; los accept con carbonize siguen siendo recuperables hasta que se ejecute `impeccable live-complete --id EVENT_ID`. Termina esa limpieza antes de volver a sondear.
7. Si te interrumpen, ejecuta `impeccable live-status` o `impeccable live-resume` antes de adivinar. El journal en `.impeccable/live/sessions/` es el canónico y reproduce el trabajo no confirmado tras un reinicio del helper; el `live.js` inyectado se vuelve a conectar cuando se reabre la página. Recurre al bucle de edición directa solo cuando `impeccable live-resume` informe que no hay sesión activa, nunca porque las desconexiones se sintieran frecuentes.
8. En `exit`: ejecuta la limpieza que está al final.

Política por harness:
- **Claude Code**: ejecuta el sondeo como una **tarea en segundo plano** (sin timeout corto); el harness te notifica al terminar. No bloquees el shell.
- **Cursor**: sondeo de **un solo disparo** en una **terminal en segundo plano** con notificación en `"type":"(steer|generate|accept|discard|manual_edit_apply|variant_mount_failed|prefetch|exit)"`; atiende, `--reply`, reinicia el sondeo. **No** uses `--stream` en Cursor (se midieron ~5 s de recogida frente a un tiempo de menos de un segundo del disparo único).
- **Codex**: sondeo de un solo disparo por defecto en una **sesión exec en primer plano con yield**. Sin `&`, sin `--stream`, nunca dejes Live sin un sondeo activo en primer plano. Iniciar el sondeo no basta: ATIÉNDELO (sigue leyendo la sesión exec hasta que devuelva un evento). Nunca anuncies "esperando al usuario" y te quedes inactivo; un sondeo con yield que nadie lee es una sesión muerta, y el Go del usuario queda sin respuesta.
- **Otros harnesses**: un solo disparo en primer plano, salvo que sepas que stdout devuelve el control de forma confiable cuando termina un shell.

Política de entrega: entrega atómica de una sola edición en todas partes; no cambies un harness a publicación progresiva salvo que se sepa que su bucle de sondeo no se bloquea con las llamadas adicionales.

El chat es sobrecarga. Sin resúmenes, sin salida tipo tutorial, sin pegar el contenido de PRODUCT / DESIGN. Gasta tokens en herramientas y ediciones; ante una falla, una o dos frases cortas.

## Bucle de sondeo

```
LOOP:
  .claude/skills/impeccable/scripts/impeccable live-poll   # timeout largo por defecto; sin --timeout=
  Read JSON; dispatch on "type"

  "generate"  → Handle Generate; reply done; LOOP
  "steer"     → Handle Steer; reply steer_done; LOOP
  "accept"    → Handle Accept; complete carbonize cleanup if required; LOOP
  "discard"   → Handle Discard; LOOP
  "prefetch"  → Handle Prefetch; LOOP
  "manual_edit_apply" → Handle Manual Edit Apply; reply done|partial|error; LOOP
  "variant_mount_failed" → Fix the variant files; reply done --file <path>; LOOP
  "timeout"   → LOOP
  "exit"      → break → Cleanup
```

`variant_mount_failed` significa que el navegador no pudo renderizar lo que publicaste (`variant`, `url` del módulo, `error`). El usuario ve una tarjeta de error persistente, no las variantes. Corrige los archivos de la variante y luego `--reply EVENT_ID done --file <manifiesto o ruta del código fuente>`; el navegador reintenta por su cuenta.

**Modo stream** (`--stream`, experimental, nunca en Cursor): un único proceso de larga vida, una línea JSON por evento, `--reply` desde un comando aparte. Solo para harnesses que leen stdout incremental de forma confiable.

## Inicio

```bash
.claude/skills/impeccable/scripts/impeccable live
```

Salida JSON: `{ ok, serverPort, serverToken, pageFiles, roots, hasProduct, product, productPath, hasDesign, design, designPath, hasSurfaceBrief, surfaceBrief }`. `roots` es el manifiesto de raíces resuelto; `projectRoot` refleja `roots.appRoot`. El surface brief viene incluido; no ejecutes `impeccable surface-brief` por separado. Precedencia para la generación: **DESIGN.md manda en las decisiones visuales; PRODUCT.md manda en las decisiones duraderas de producto y voz; el surface brief manda en la estrategia de esta superficie.** Cuando falta DESIGN.md, la identidad **no** está ausente; extráela de las variables CSS, los estilos computados y los componentes hermanos (Paso 4, Fase A). Preservar la identidad es lo predeterminado; apartarse de ella requiere la intención explícita de rediseño del usuario.

`serverPort`/`serverToken` pertenecen al pequeño servidor HTTP del helper (`/live.js`, SSE, `/poll`), no a tu servidor de desarrollo; la URL de la página es el origen que sirva una entrada de `pageFiles`.

Si la salida es `{ ok: false, error: "config_missing" | "config_invalid", path }`, este proyecto necesita una configuración inicial única: lee [live-setup.md](live-setup.md) y síguelo. Si la salida trae un `configDrift` no nulo, dile una vez al usuario qué archivos HTML quedan sin cubrir y sugiere agregarlos o cambiar `files` a un glob; nunca edites la configuración automáticamente.

## Comandos de recuperación

El journal de solo anexado en `.impeccable/live/sessions/` es el estado duradero canónico (no es código fuente del proyecto). Cuando el chat se interrumpió, se perdió un sondeo, el helper se reinició o el navegador se recargó:

```bash
.claude/skills/impeccable/scripts/impeccable live-status      # estado del helper, sesiones activas, eventos en cola; funciona con el helper caído
.claude/skills/impeccable/scripts/impeccable live-resume --id SESSION_ID   # instantánea activa, evento pendiente, próxima acción segura
.claude/skills/impeccable/scripts/impeccable live-complete --id SESSION_ID # acuse final manual canónico tras una limpieza verificada
```

Regla de reinicio del servidor: inicia de nuevo `impeccable live-server` y luego sondea; el arranque vuelve a encolar los eventos no confirmados, así que nunca le pidas al usuario que haga clic de nuevo en Go, salvo que `impeccable live-resume` diga que no existe una sesión activa.

## Atiende `generate`

**Modo reemplazo** (por defecto): `{id, action, freeformPrompt?, count, pageUrl, element, screenshotPath?, comments?, strokes?}`.

**Modo inserción** (`event.mode === "insert"`): `{id, mode: "insert", count, pageUrl, insert: { position, anchor }, placeholder: { width, height }, freeformPrompt?, screenshotPath?, comments?, strokes?}`. Sin `action`; requiere un `freeformPrompt` no vacío **o** anotaciones. `placeholder` es una pista de tamaño no estricta.

La velocidad importa; el usuario está mirando el elemento seleccionado. Reutiliza los metadatos del preflight y minimiza las llamadas de descubrimiento.

### Rama del modo inserción

1. Lee la captura de pantalla si existe (solo anotaciones).
2. Si `event.scaffold` está presente, úsalo y **no** vuelvas a ejecutar el helper. En caso contrario:

```bash
.claude/skills/impeccable/scripts/impeccable live-insert --id EVENT_ID --count EVENT_COUNT --position after \
  --element-id "ANCHOR_ID" --classes "class1,class2" --tag "section" --text "ANCHOR_TEXT"
```

`--position` ← `event.insert.position`; los flags del ancla se mapean exactamente como los de wrap. El scaffold **no** tiene `data-impeccable-variant="original"`; las variantes son HTML+CSS completamente nuevo en `insertLine`. En los objetivos de source-preview, el scaffold trae `sourceWritten: false` con `wrapperBlock` y `replaceEndLine < replaceStartLine` (una inserción): integra las variantes en `wrapperBlock` en el marcador e inserta en `replaceStartLine` en UNA sola edición, exactamente como describe la sección de wrap. Decide el modo de visitante a partir de la superficie y carga [craft-floor.md](craft-floor.md) antes de escribir marcado completamente nuevo. Los objetivos Svelte siguen el mismo flujo de componentes que wrap más abajo (`mode: "insert"` en el manifiesto): cada variante es un componente real de una sola raíz bajo `componentDir`, sin atributos `data-impeccable-*`; nunca edites la ruta durante la generación; accept integra mecánicamente el marcado elegido en `sourceFile`. Para los objetivos que no son Svelte, accept/discard elimina el wrapper; el ancla queda intacta.

### Modo reemplazo (por defecto)

### 1. Lee la captura de pantalla (si existe)

`event.screenshotPath` se envía **solo cuando el usuario anotó antes de Go**; es un PNG del elemento con las anotaciones incrustadas. Léelo antes de planificar. Cuando está ausente, no pidas una ni captures la página tú mismo: sin anotaciones, una captura te ancla al diseño existente y choca con el brief de tres direcciones distintas; trabaja a partir de `element.outerHTML`, los estilos computados y el prompt.

Semántica de las anotaciones: el `{x, y}` de un comentario es local al elemento y vincula el texto con el hijo que está bajo ese punto (un comentario cerca del título trata del título). Los comentarios y los trazos son independientes, salvo que estén claramente emparejados. Los trazos se leen por su forma: bucle cerrado = "esta cosa" (énfasis, no una región de recorte); flecha = dirección o movimiento; cruz/tachado = eliminar; garabato = énfasis o eliminar según el contexto. Si la intención de un trazo es genuinamente ambigua y cambia el brief, haz una pregunta corta antes de generar; en caso contrario, indica tu lectura en una frase.

### 2. Envuelve el elemento

Cuando `event.scaffold` está presente, el helper ya encontró el código fuente y calculó el wrapper; trátalo como la salida exitosa y omite el comando. `event.scaffoldAttempted` con `scaffoldError` significa que el preflight no pudo terminar; usa el comando de abajo.

**En los objetivos de source-preview, `event.scaffold` trae `sourceWritten: false`.** El helper NO escribió el wrapper; te entrega `scaffold.wrapperBlock` más el rango de código fuente del elemento elegido (`replaceStartLine`, `replaceEndLine`, indexados desde 1). Escribe el wrapper **y** todas las variantes en UNA sola edición: integra tus variantes en `wrapperBlock` en el marcador "Variants: insert below this line" y luego reemplaza las líneas `[replaceStartLine, replaceEndLine]` con el resultado. Una escritura de scaffold separada recarga el framework antes de que llegue la escritura de tu variante y deja al navegador varado en 0/N. (`replaceEndLine < replaceStartLine` significa modo inserción: inserta, no elimines nada.) La ruta `svelte-component` nunca establece `sourceWritten`.

```bash
.claude/skills/impeccable/scripts/impeccable live-wrap --id EVENT_ID --count EVENT_COUNT --element-id "ELEMENT_ID" --classes "class1,class2" --tag "div" --text "TEXT_SNIPPET"
```

Mapeo de flags (mantenlos separados, nunca los colapses en `--query`): `--element-id` ← `event.element.id`; `--classes` ← clases unidas con comas; `--tag` ← tagName; `--text` ← los primeros ~80 caracteres de textContent, **en cada llamada**: desambigua componentes hermanos repetidos; sin él, wrap cae en la primera coincidencia. Si `event.pageUrl` implica el archivo, pasa `--file PATH`. Si `--text` sigue coincidiendo con varios candidatos, wrap termina con `{ error: "element_ambiguous", candidates, fallback: "agent-driven" }`: elige el rango correcto a partir del contexto de la página y escribe el wrapper manualmente según el flujo de respaldo.

Salida exitosa: `{ file, insertLine, commentSyntax, styleMode, styleTag, cssSelectorPrefixExamples, cssAuthoring }` (más los campos `sourceWritten: false` de arriba en los objetivos de source-preview). Ejecutado directamente sin scaffold de preflight, escribe él mismo el wrapper y tú integras las variantes en `insertLine`. `styleMode` controla cómo debe redactarse el CSS de la vista previa. Trátalo como un modo de capacidad detectado, no como una suposición de framework: `scoped` significa reglas `@scope ([data-impeccable-variant="N"])`; `astro-global-prefixed` significa prefijos explícitos `[data-impeccable-variant="N"]` con el `styleTag` exacto devuelto. Usa `cssAuthoring` como fuente de verdad para el archivo actual (styleTag, estrategia de selectores, requisitos, patrones prohibidos); no apliques ninguna excepción específica de framework salvo que lo indique.

Para los objetivos Svelte/SvelteKit, `impeccable live-wrap` devuelve `previewMode: "svelte-component"` con `file` apuntando a un `node_modules/.impeccable-live/<id>/manifest.json` temporal, `componentDir` con los componentes de las variantes y `sourceFile` con la ruta real. El scaffold está basado en AST: los bloques de control de flujo (`{#each}`, `{#if}`) sobreviven intactos y una colección libre de each cruza el contrato como UNA prop estructurada (tipo `collection`). La carga incluye `componentStubMarkup` (el marcado con las props sustituidas ya escrito en cada stub), así que no releas el manifiesto ni los stubs. EDITA `v1.svelte`, `v2.svelte`, ... en su lugar; nunca los borres ni los recrees; conserva el control de flujo del stub y los nombres de prop de `propContract`; nunca aplanes un bucle en ítems literales. El `<style>` del stub llega sembrado con las reglas del código fuente que actualmente dan estilo a la selección; reestiliza o elimina esas reglas libremente. Al hacer accept, cualquier regla sembrada que tu variante no vuelva a declarar se ELIMINA del código fuente (la vista previa nunca la aplicó, así que el usuario aprobó un diseño sin ella). Usa selectores de clase semánticos, sin `@scope`, sin `data-impeccable-*`. Responde con `--file` apuntando a la ruta del manifiesto; el navegador monta los componentes compilados para que el HMR de Svelte no reinicie el estado de la página. Accept fusiona mecánicamente el componente elegido de vuelta (marcado restaurado a expresiones de la ruta, CSS conciliado, parámetros horneados, sangría preservada); en esta ruta no tienes limpieza posterior al accept. Cuando la selección contiene construcciones que una vista previa desacoplada no puede soportar (etiquetas de componente, `bind:`/`use:`, bloques await, scripts en línea, atributos spread), wrap devuelve el wrapper normal de source-preview con `previewFallback: { from: "svelte-component", reason }`; simplemente sigue la forma devuelta.

**Los parámetros en las rutas de vista previa por componentes van en un sidecar, nunca como atributo** (Svelte interpreta `{` en los valores de atributo como una expresión). Decláralos en `componentDir/params.json` con clave por número de variante, usando el schema de la sección 7:

```json
{ "1": [ {"id":"density","kind":"steps","default":"snug","label":"Density","options":[
    {"value":"airy","label":"Airy"},{"value":"snug","label":"Snug"} ]} ] }
```

Redacta el `<style>` del componente contra `var(--p-<id>, default)` para `range`/`toggle` y `[data-p-<id>="…"]` para `steps`, envuelto en `:global(...)` para que los valores de los knobs en tiempo de ejecución sobre la raíz montada lleguen a tus reglas.

**Errores de respaldo.** Wrap se niega a escribir en archivos que no son código fuente (generados, sin seguimiento): aceptar en uno de ellos es pérdida silenciosa de datos. Tres formas, todas con `fallback: "agent-driven"` (ver **Atiende el respaldo**): `file_is_generated` (tu `--file` apunta a un archivo generado), `element_not_in_source` con `generatedMatch` (el elemento solo existe generado), `element_not_found` (probablemente inyectado en tiempo de ejecución).

### 3. Carga la referencia de la acción

`event.action` es `impeccable` (libre): trabaja a partir de las reglas de diseño de SKILL.md más [craft-floor.md](craft-floor.md); decide el modo de visitante a partir de la superficie; no cargues la referencia de un subcomando. Libre no es un permiso para omitir parámetros: sigue el presupuesto y el sesgo libre de la sección 7. Cualquier otra acción (`bolder`, `quieter`, `distill`, `polish`, `typeset`, `colorize`, `layout`, `adapt`, `animate`, `delight`, `overdrive`): lee `reference/<action>.md` antes de planificar; sus parámetros MUST se suman al presupuesto de la sección 7.

### 4. Planifica tres variantes: primero la identidad, luego el modo, luego los ejes

Live corre sobre una superficie existente; la marca ya está elegida. El trabajo es la variación **dentro de la identidad**, no la selección entre identidades. La peor falla son tres variantes fuera de marca que el usuario no puede aceptar. Cuatro fases, en orden.

#### Fase A: Extrae la identidad (no se puede omitir)

Fuentes por orden de prioridad: los campos del sistema visual de DESIGN.md; las propiedades personalizadas de CSS (tokens de facto); los estilos computados del elemento elegido y de su padre; la retórica visual de los componentes hermanos. Escribe UNA frase que registre lo que realmente hay en pantalla: superficie dominante y color de acento (valores reales, no "cálido"), el par tipográfico cargado, la topología del layout (apilado / lado a lado / grid / asimétrico / superpuesto), el tratamiento de la superficie (esquinas, bordes, sombras, densidad de decoración) y el tono de voz leído en el copy. Sé específico; omite un eje antes que inventarlo; no nombres una familia estética (es una conclusión, no un dato). Esta frase es el **bloqueo de identidad**: cada variante debe leerse como la misma marca lado a lado. La ausencia de DESIGN.md nunca es una excusa.

#### Fase B: Elige el modo (por defecto vs ruptura)

**Por defecto** preserva la identidad y varía la expresión dentro de ella; es lo correcto en ~90% de las sesiones. **Ruptura** rechaza la identidad; actívala SOLO ante una petición explícita del usuario en la solicitud o el prompt actual ("rediseña esto", "reconstruye desde cero", "algo completamente distinto"); una crítica vieja o una nota antigua no es autorización. Ante la duda, por defecto: equivocarse con el modo por defecto cuesta "tres variantes fieles a la marca con sensación parecida" (recuperable); equivocarse con la ruptura cuesta tres variantes fuera de marca (irrecuperable).

#### Fase C: Planifica tres variantes

**Modo por defecto.** Cada variante se compromete con un **eje primario** distinto, preservando la frase de identidad. Los seis ejes: 1 **Jerarquía** (qué elemento domina la vista), 2 **Topología del layout** (apilado / lado a lado / grid / asimétrico / superpuesto), 3 **Sistema tipográfico** (lógica del par, razón de escala, mayúsculas/peso, *dentro de las fuentes disponibles*), 4 **Estrategia de color** (qué rol de la paleta existente lleva la superficie: Contenida / Comprometida / Paleta completa / Empapada; solo tokens existentes), 5 **Densidad** (mínima / cómoda / densa), 6 **Descomposición estructural** (fusionar, dividir, divulgación progresiva). Tres variantes, tres ejes DISTINTOS: la misma marca desde tres ángulos. Las fuentes nuevas, los tonos nuevos o las señales de una nueva familia estética pertenecen solo al modo ruptura.

**Modo ruptura.** Cada variante se ancla a una dirección estética distinta derivada de la marca, nunca de un catálogo fijo: lee las palabras de Brand Personality de PRODUCT.md; deriva experiencias físicas, espaciales o materiales que las encarnen; a partir de ellas, deriva tres direcciones genuinamente distintas entre sí Y de la superficie actual; rechaza las elecciones reflejas cuya justificación valdría para un producto vecino. Cada dirección debe ser una frase concreta que nombre un referente del mundo real ("un sistema de cédulas de exposición de museo", no "limpio y minimalista").

**En ambos modos, nombra los 2 o 3 knobs de parámetros de cada variante mientras planificas** (presupuesto de la sección 7). Los parámetros son parte del diseño; decidir "qué es ajustable" durante la planificación es mejor que adaptarlo después.

#### Fase D: Prueba de entrecerrar los ojos

**Por defecto:** compara cada variante con el bloqueo de la Fase A; si se desvía en paleta, voz tipográfica o retórica, cruzó a ruptura por accidente: rehazla. Luego confirma que hay tres ejes primarios distintos; tres variantes de "densidad más ajustada" es un fracaso. **Ruptura:** dos pasadas, primero la familia y luego la frase. Pasada de familia (innegociable): etiqueta cada variante con una familia concreta de tu elección; las etiquetas compartidas o intercambiables implican rehacer. Pasada de frase: tres descripciones de una línea lado a lado; dos que rimen implican rehacer. Cuando el eje primario es el color o el tema, el trío no debe compartir tema + tono dominante: tres mundos de color, no tres matices.

**Las invocaciones específicas de una acción** deben variar a lo largo de la dimensión de la acción:

- `bolder`: amplifica una dimensión distinta por variante (escala / saturación / cambio estructural).
- `quieter`: atenúa una dimensión distinta (color / ornamento / espaciado).
- `distill`: elimina una clase distinta de exceso (ruido visual / contenido redundante / estructura anidada).
- `polish`: un eje de refinamiento distinto (ritmo / jerarquía / microdetalles).
- `typeset`: un par tipográfico distinto Y una razón de escala distinta en cada una.
- `colorize`: una familia de tono distinta en cada una; varía el croma y la estrategia de contraste.
- `layout`: una disposición estructural distinta, no retoques de espaciado.
- `adapt`: un contexto objetivo distinto por variante (mobile-first / tablet / escritorio / impresión o bajo consumo de datos).
- `animate`: un vocabulario de movimiento distinto (cascada con stagger / barrido con clip / escala y foco / morph / parallax).
- `delight`: un sabor distinto de personalidad (microinteracción / sorpresa tipográfica / acento ilustrado / sonoro o háptico / easter egg).
- `overdrive`: una convención rota distinta (escala / estructura / movimiento / modelo de entrada / transiciones de estado); omite su paso de "proponer y preguntar", live no es interactivo.

### 5. Aplica el prompt libre (si existe)

`event.freeformPrompt` es el techo de dirección del usuario: todas las variantes lo respetan mientras exploran interpretaciones distintas dentro del modo de la Fase B. Modo por defecto: el prompt acota los ejes, no la identidad ("más seguro de sí" → una variante amplifica la jerarquía, otra compromete el color de acento, otra ajusta la densidad). Modo ruptura: el prompt acota los carriles, no las familias ("portada de periódico" → formato sábana vs tabloide vs revista especializada, y luego ejecuta la pasada de familia). Cuando el prompt entra en conflicto con un compromiso vinculante de la marca o una invariante de DESIGN.md, preserva la invariante salvo que el usuario la revoque explícitamente.

### 6. Entrega las variantes

Reemplazo HTML completo del elemento original por variante, no un parche solo de CSS. Coloca el CSS de la vista previa como una etiqueta `<style>` dentro del wrapper. **Atómico por defecto:** CSS + todas las variantes + manifiestos de parámetros en una sola edición en `insertLine`.

```html
<!-- Variants: insert below this line -->
<style data-impeccable-css="SESSION_ID">
  /* reglas que coincidan con cssAuthoring.rulePattern */
</style>
<div data-impeccable-variant="1">
  <!-- variante 1: reemplazo completo del elemento (un único elemento de nivel superior) -->
</div>
<div data-impeccable-variant="2" style="display: none">
  <!-- variante 2 -->
</div>
<div data-impeccable-variant="3" style="display: none">
  <!-- variante 3 -->
</div>
```

Reemplaza la etiqueta de apertura de style por `cssAuthoring.styleTag` cuando la herramienta devuelva una distinta. **Cada div de variante contiene exactamente un elemento de nivel superior**, con la misma etiqueta que el original; los hermanos sueltos rompen el seguimiento del contorno y accept. La primera variante es visible, todas las demás `display: none`. El MutationObserver del navegador acepta la llegada atómica o progresiva; aceptar una variante ya llegada cierra el paso al worker, así que las publicaciones posteriores se rechazan.

Para `styleMode: "scoped"`, redacta cada regla `:scope` con un combinador descendiente: el límite de `@scope` es el div wrapper de la variante, no tu elemento, así que un `:scope { ... }` a secas da estilo a un cascarón `display: contents`. Entra siempre un nivel (`:scope > .card`, `:scope .hero-title`). El CSS del agente de prueba falso en la [plantilla de agente del repo](https://github.com/pbakaus/impeccable/blob/8dac6ae7e020c43ab10ce9b41939f6fd42627b96/tests/live-e2e/agent.mjs) es una plantilla fiel.

**Objetivos JSX / TSX:** envuelve el contenido de `<style>` en un template literal (las llaves del CSS se interpretarían como JSX), usa `className=` / `style={{…}}` y mantén los atributos `data-impeccable-*` como strings simples:

```tsx
<style data-impeccable-css="SESSION_ID">{`
  @scope ([data-impeccable-variant="1"]) { ... }
`}</style>
<div data-impeccable-variant="2" style={{ display: 'none' }}>
  {/* variante 2 */}
</div>
```

El script wrap provee un wrapper JSX de una sola raíz con los comentarios marcadores dentro; coloca el bloque en el marcador y el código fuente sigue siendo TSX válido.

### 7. Parámetros (a escala de composición, 0-4 por variante)

Cada variante puede exponer knobs **gruesos**; el navegador acopla un control por parámetro con costo de regeneración cero (los knobs manejan una variable CSS o un atributo data contra los cuales está redactado tu CSS con scope). Conecta un eje en cuanto el usuario pudiera murmurar razonablemente "un poco más ajustado" o "un toque más de acento" sin querer una regeneración; los micromárgenes y los empujones puntuales no son parámetros. Sesgo libre: como elegiste los ejes, exponlos; un hero con 0 parámetros es casi siempre un error, y 1 se queda corto salvo que el diseño sea un punto genuinamente fijo.

El presupuesto escala con el peso VISUAL del elemento (cuenta hijos visuales, no la profundidad del DOM):

- **Hoja / diminuto** (botón, ícono, encabezado simple): **0 parámetros.**
- **Composición pequeña** (tarjeta simple, input con etiqueta, ≤ ~5 hijos visuales): **0-1**.
- **Composición mediana** (sección, grupo de navegación, 6-15 hijos): **objetivo 2**; 1 si es simple.
- **Composición grande** (hero, región completa, 16+ hijos o subsecciones): **objetivo 2-3, hasta 4** cuando todos los ejes independientes están redactados en CSS.

**Tope duro: cuatro** por variante. Para los subcomandos con nombre, los parámetros MUST de la referencia de la acción son innegociables cuando se pueden expresar; respeta el tope, sin knobs duplicados.

**Declara** en la ruta HTML/JSX como un atributo del wrapper (las rutas de vista previa por componentes usan en su lugar `componentDir/params.json`, mismo schema, con clave por número de variante; ver la sección de wrap):

```html
<div data-impeccable-variant="1" data-impeccable-params='[
  {"id":"color-amount","kind":"range","min":0,"max":1,"step":0.05,"default":0.5,"label":"Color amount"},
  {"id":"serif","kind":"toggle","default":false,"label":"Serif display"}
]'>
```

Tres tipos: `range` (slider; maneja `--p-<id>`; redacta `var(--p-color-amount, 0.5)`; campos min/max/step/default/label), `steps` (radio segmentado; maneja `data-p-<id>`; redacta `:scope[data-p-density="airy"] .grid { ... }`; campos options/default/label), `toggle` (maneja tanto `--p-<id>: 0|1` como la presencia del atributo; campos default/label). El reinicio al cambiar de variante es una limitación conocida: cada variante parte de sus valores por defecto declarados.

**Al hacer accept**, el navegador envía los valores actuales y `impeccable live-accept` los escribe como un comentario hermano: `<!-- impeccable-param-values SESSION_ID: {"color-amount":0.7} -->`. La limpieza de carbonize los hornea: conserva solo la rama `steps`/`toggle` que coincide, descarta las demás, colapsa `:scope[data-p-…]` a reglas semánticas; sustituye los literales de `range` o actualiza el valor por defecto de la variable.

### 8. Señala que terminaste

```bash
.claude/skills/impeccable/scripts/impeccable live-poll --reply EVENT_ID done --file RELATIVE_PATH
```

`RELATIVE_PATH` es relativa a la raíz del proyecto; el navegador obtiene el código fuente directamente si el servidor de desarrollo no tiene HMR. Luego vuelve a sondear de inmediato.

### Cómo abortar una sesión en curso

Si wrap o la generación fallan después de que el navegador pasó a GENERATING, avísale al **navegador** para que su barra se reinicie: `.claude/skills/impeccable/scripts/impeccable live-poll --reply EVENT_ID error "Short reason"`. Nunca uses `live-accept --discard` para esto (es un mutador puro de archivos, el navegador nunca lo ve y la barra se queda en los puntos); `--discard` es solo una limpieza del lado del código fuente para un descarte iniciado por el propio navegador.

## Atiende el respaldo

Cuando wrap devuelve `fallback: "agent-driven"`, eliges tú mismo el archivo fuente; el objetivo no cambia: tres variantes de vista previa ahora, y la aceptada persistida donde la próxima compilación no pueda borrarla.

1. **Encuentra dónde vive realmente el elemento** a partir de la carga del error: `element_not_in_source` + `generatedMatch` significa que el HTML servido es generado, así que busca la plantilla o el parcial del generador; `element_not_found` significa inyectado en tiempo de ejecución, así que busca el componente que lo renderiza o la fuente de datos; `file_is_generated` se resuelve igual. Un cambio puramente visual puede pertenecer a una hoja de estilos compartida en lugar de a una plantilla.
2. **Previsualiza en el archivo servido**: escribe manualmente el mismo scaffold de wrapper que produce `impeccable live-wrap` en el archivo que el navegador realmente cargó, moviendo el elemento mismo al hueco original: `<!-- impeccable-variants-start ID --><div data-impeccable-variants="ID" data-impeccable-variant-count="3" style="display: contents"><div data-impeccable-variant="original">THE ELEMENT, UNCHANGED</div><!-- Variants: insert below this line --></div><!-- impeccable-variants-end ID -->`. Inserta tus divs de variantes después del marcador y luego `--reply EVENT_ID done --file <archivo servido>`. Nunca elimines el hueco original: discard restaura el elemento desde él y rechaza un wrapper que no lo tenga. Esta edición es temporal; está bien que una regeneración la borre.
3. **Al hacer accept, escribe en el código fuente verdadero** (accept rechaza los archivos generados, así que `_acceptResult.handled` suele ser `false` aquí): cambio estructural → código fuente de la plantilla/componente; solo visual → la hoja de estilos correcta; contenido renderizado desde datos → la fuente de datos o la lógica de render. Luego quita el wrapper temporal del archivo servido.
4. **Al hacer discard**, simplemente quita el wrapper temporal.

## Atiende `accept`

Evento: `{id, variantId, _acceptResult, _completionAck}`. El script de sondeo ya ejecutó `impeccable live-accept` de forma determinista y acusó la entrega; el DOM del navegador ya está actualizado.

- El evento accept incluye `pageUrl`; el script de sondeo debe reenviarlo a `impeccable live-accept --page-url PAGE_URL` para que la limpieza al aceptar solo depure las ediciones de copy en preparación de la página actual.
- `_completionAck.ok !== true`: no sondees todavía. Ejecuta `impeccable live-status` / `impeccable live-resume`, termina la limpieza manualmente si hace falta y luego `impeccable live-complete --id EVENT_ID`.
- `handled: true, carbonize: false`: nada que hacer; sondea de nuevo.
- `handled: true, carbonize: true`: limpieza obligatoria de abajo; `_acceptResult.todo`, `_completionAck.requiresComplete` y el banner de stderr apuntan a ella.
- `handled: false, mode: "fallback"`: la sesión vivió en un archivo generado; ya escribiste el código fuente verdadero en el Paso 3 del respaldo; limpia el wrapper temporal y sondea.
- `handled: false, mode: "error"`: **no edites el archivo a mano.** `source_locked`: vuelve a ejecutar el mismo comando `impeccable live-accept` (idempotente) hasta que el publicador lo libere. `accept_receipt_conflict`: la sesión ya se resolvió como `priorOperation`; ejecuta `impeccable live-status` y avísale al usuario. Cualquier otro caso: informa brevemente y ejecuta primero `impeccable live-status`.
- `handled: false` sin `mode`: limpieza manual: lee el archivo, encuentra los marcadores, edita.

### Obligatorio tras el accept (carbonize)

`carbonize: true` significa que la variante aceptada está cosida en el código fuente con marcadores del helper y CSS en línea (para que el navegador renderice sin huecos). Esa costura es temporal; reescríbela a su forma permanente antes que nada, o las reglas `@scope` muertas, los divs wrapper y los comentarios marcadores se acumulan entre sesiones. Cinco pasos, de forma sincrónica, antes del siguiente sondeo:

1. **Localiza el bloque carbonize** en `_acceptResult.file`: delimitado por `<!-- impeccable-carbonize-start/end SESSION_ID -->` con un elemento `<style data-impeccable-css>`; lee primero el comentario `<!-- impeccable-param-values -->` cuando esté presente, porque dirige los pasos 3 y 4.
2. **Mueve las reglas CSS** a la hoja de estilos real del proyecto (la que ya se encargue del estilo del elemento circundante).
3. **Hornea los valores de los parámetros mientras reescribes los selectores**: reorienta `@scope ([data-impeccable-variant="N"])` a clases semánticas reales; conserva solo la rama `:scope[data-p-<id>="VALUE"]` que coincida con el valor elegido; sustituye los literales de `var(--p-<id>)` o actualiza el valor por defecto de la variable.
4. **Desenvuelve el contenido aceptado**: elimina el div interno de la variante (y en JSX el div externo `data-impeccable-carbonize`); descarta `data-impeccable-params` y todos los atributos `data-p-*`.
5. **Elimina** el bloque `<style>` en línea, el comentario de valores de parámetros, ambos marcadores de carbonize y cualquier regla `@scope` de las variantes no aceptadas.

Luego ejecuta `impeccable live-complete --id SESSION_ID` y verifica `phase: "completed"` antes de volver a sondear. El comando es una compuerta, no una formalidad: se niega con `error: "source_dirty"` más los hallazgos mientras quede algún resto del modo live; corrige y vuelve a ejecutar (`--force` solo para falsos positivos).

## Atiende `discard`

Evento: `{id, _acceptResult, _completionAck}`. El script de sondeo ya restauró el original y acusó `discarded`. No hay nada que hacer salvo que `_completionAck.ok !== true`; en ese caso `impeccable live-complete --id EVENT_ID --discarded` y sondea de nuevo.

## Atiende `steer`

Evento: `{id, message, pageUrl}`: dirección a nivel de página desde el control Steer de la barra global (escrita o hablada), sin contexto de elemento ni ciclo de variantes. Lee `message`, inspecciona la página o los archivos según haga falta, haz ediciones o responde en prosa. Responde `.claude/skills/impeccable/scripts/impeccable live-poll --reply EVENT_ID steer_done ["Optional short toast"]`, o ante una falla `--reply EVENT_ID error "Short reason"`, y luego sondea de inmediato. Sin respuesta de recogida aparte; la barra Steer se desbloquea con `steer_done` o `error`.

## Atiende `prefetch`

Evento: `{pageUrl}`: se dispara una vez por ruta en la primera selección; es probable que el usuario esté a punto de dar Go en una página que no has leído. Resuelve la ruta a su archivo (la raíz `/` suele ser el `pageFile` del arranque; los sitios de varias páginas suelen mapear `/foo` a `public/foo/index.html`; las SPA mapean todo a una sola entrada), léelo y sondea de nuevo. Sin `--reply`. Si no puedes resolverlo con seguridad, omítelo y sondea.

## Atiende `manual_edit_apply`

Evento: `{id, pageUrl, batch: {entries}, evidencePath?, chunk?, repair?, deadlineMs}`.

El usuario ya hizo clic en Apply. No preguntes qué hacer, no descartes ni redirijas a Go. El hilo live padre conserva el bucle de sondeo en primer plano y envía el `/poll --reply --data` final.

Cuando haya subagentes nativos disponibles, delega las ediciones de código fuente a `impeccable_manual_edit_applier` / `impeccable-manual-edit-applier`. Pásale cwd, la ruta de los scripts, el id del evento, la URL de la página, chunk/deadline, `batch`, `evidencePath` y el schema JSON canónico del resultado. El subagente no debe sondear ni responder. Si no está disponible, aplica en línea con el mismo contrato.

Si `repair` está presente, el Apply anterior cambió el código fuente pero la validación final falló. Corrige el código fuente actual y devuelve el mismo resultado JSON canónico; no reviertas archivos por tu cuenta. El navegador le preguntará al usuario antes de cualquier reversión.

Cuando terminen las ediciones de código fuente, responde exactamente una vez con `.claude/skills/impeccable/scripts/impeccable live-poll --reply EVENT_ID done --data '{"status":"done","appliedEntryIds":["8hexid"],"failed":[],"files":["src/page.html"],"notes":[]}'`. Usa `status:"partial"` o `status:"error"` con `failed[]` cuando no todas las entradas se aplicaron. Luego sondea de nuevo. Nunca respondas sin el id del evento; `--reply done --file ...` no es válido para el Apply manual.

## Salida

El usuario detiene el modo live diciéndolo en el chat, cerrando la pestaña (SSE se cae; el sondeo devuelve `exit` tras 8 s) o con el botón de salida del navegador. En `exit`, mata cualquier sondeo en segundo plano aún en ejecución y luego limpia.

## Limpieza

```bash
.claude/skills/impeccable/scripts/impeccable live-server stop
```

Detiene el helper y ejecuta `impeccable live-inject --remove` para quitar el script inyectado (usa `stop --keep-inject` para conservarlo en un reinicio rápido; `.impeccable/live/config.json` persiste como configuración del proyecto). Luego busca y elimina cualquier wrapper `impeccable-variants-start` o bloque `impeccable-carbonize-start` que haya quedado.

## Configuración inicial

Solo cuando `impeccable live` informe `config_missing` / `config_invalid`, o `configDrift` necesite explicación, o a la configuración le falte `cspChecked`: lee [live-setup.md](live-setup.md). Allí viven el schema de configuración, la tabla de `files` por framework, los adaptadores de inyección, la corrección de deriva y el flujo de detección de CSP y consentimiento.
