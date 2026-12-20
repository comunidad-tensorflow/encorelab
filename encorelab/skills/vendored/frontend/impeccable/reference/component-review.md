<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Revisión del plan y de los assets

Usa este checkpoint en las construcciones guiadas por un comp, una vez que cada región raster tiene su plate y la compuerta de plates las ha puntuado, antes de que exista cualquier código de página. El comp aprobado es la referencia. El usuario revisa dos cosas: los plates que se entregarán y el plan de producción de todo lo demás, es decir, qué regiones dibuja el código. Una región pintada que se planificó como código es el error más caro de una construcción guiada por un comp, y aquí es donde el usuario lo detecta. El texto, los controles y el chrome se juzgan después, en el primer viewport ensamblado.

## Planificar, capturar, servir

Ejecuta `.claude/skills/impeccable/scripts/impeccable component-review plan`. Escribe `.impeccable/review/components.json` a partir de la spec medida, el comp y los archivos de plates, y se niega, nombrándolas una por una, mientras alguna región raster carezca de su plate. Nunca escribas ni edites ese archivo en esta etapa: el paquete se deriva de la spec, así que todo cambio pertenece al archivo de regiones.

Si el harness expone `component_review`, llámalo con `manifest_path` apuntando a `.impeccable/review/components.json`. El host captura, presenta la revisión y devuelve las decisiones del usuario. Una solicitud suspendida está esperando al usuario; no es una construcción fallida ni una aprobación.

De lo contrario, ejecuta `.claude/skills/impeccable/scripts/impeccable component-review capture --manifest .impeccable/review/components.json`, y luego inicia `.claude/skills/impeccable/scripts/impeccable component-review serve --session <returned session>` en segundo plano. Abre la URL que imprime en el navegador disponible y espera al usuario; `serve` termina con código 0 cuando el usuario envía su revisión. Lee las decisiones con `.claude/skills/impeccable/scripts/impeccable component-review status --session <id>`; `.claude/skills/impeccable/scripts/impeccable component-review verify --manifest .impeccable/review/components.json` confirma la aprobación y rechaza entradas pendientes, que necesitan trabajo u obsoletas. Nunca envíes la página ni escribas un recibo en nombre del usuario.

`serve` termina con código 2 cuando esta sesión no tiene navegador (la misma señal que la página de decisión) y con 4 cuando se cierra tras 30 minutos de inactividad sin una decisión. En cualquier caso, nadie está revisando: deja de esperar, no apruebes nada por tu cuenta y no construyas más allá de este checkpoint. Termina la ejecución e informa que la revisión del plan y de los assets queda pendiente, con su ID de sesión, para que el usuario pueda retomarla. Una revisión en espera es trabajo pendiente, no una construcción terminada.

## Actuar según el recibo

Aplica las decisiones del usuario tal como las dio, nunca tu propio veredicto favorable en su lugar.

- **approve**: cuando cada ítem esté aprobado y el inventario confirmado, avanza al hero.
- **revise** (un plate): regenera ese plate en la misma ruta con la retroalimentación del usuario.
- **revise with split** (un asset): reemplaza esa región en el archivo de regiones por sus capas: un plate de marco con una abertura transparente (kind `plate`, misma caja), el contenido como su propia región `image` en la caja de la abertura, y cada parte móvil (una persiana, una puerta) como su propio plate. Nombra cada capa a partir de la región original, como `<id>-frame`, `<id>-view` o `<id>-shutter-left`, para que la siguiente ronda la muestre como parte de la solicitud del usuario. Vuelve a ejecutar `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --regions <regions.json>` y produce los plates.
- **revise** (un ítem del plan): cambia el archivo de regiones como indique la retroalimentación (redimensiona o extiende una región raster, separa material en su propia región plate, o ajusta la región de código), vuelve a ejecutar `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --regions <regions.json>` y produce los plates nuevos.
- **reclassify** (una región de código): en el archivo de regiones, cambia el `kind` de esa región por el que eligió el usuario y reescribe su `note` para describir el material. Vuelve a ejecutar `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --regions <regions.json>` y luego produce los plates nuevos, con el productor de assets cuando haya subagentes disponibles.
- **missing**: agrega la región al archivo de regiones, vuelve a ejecutar `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --regions <regions.json>` y produce su plate si es raster.

Después ejecuta de nuevo `plan`, `capture` y `serve`. Las decisiones sin cambios se conservan, de modo que el usuario ve solo lo que cambió. Cualquier cambio de spec, o un plate reemplazado tras su aceptación, requiere una ronda nueva; la compuerta de la fase de construcción permanece cerrada hasta que se acepte la revisión de la spec vigente.

## Ensamblar y revisar

Construye el primer viewport a partir de los plates y el plan aprobados, y ejecuta la compuerta del hero. La revisión humana no exime de sus verificaciones de integridad. Tras tres intentos fallidos del hero, o tres intentos responsive fallidos antes de que se acepte cualquier primer viewport, deja de iterar y presenta la revisión del primer viewport con la construcción actual; el ojo del usuario resuelve lo que las mediciones no pudieron.

Presenta un segundo manifiesto en `.impeccable/review/hero.json`. Este lo escribes tú, y su forma es fija:

```json
{
  "schemaVersion": 2,
  "stage": "hero",
  "id": "hero",
  "title": "Primer viewport",
  "comp": {"path": ".impeccable/mocks/comp.png", "width": 1536, "height": 1024},
  "components": [{
    "id": "first-viewport",
    "name": "Primer viewport",
    "medium": "HTML / CSS",
    "note": "Primer viewport ensamblado",
    "box": {"x": 0, "y": 0, "w": 1, "h": 1},
    "preview": {"kind": "page", "path": "index.html"},
    "dependencies": ["styles.css", "assets/plates/sky.png", "fonts/display.woff2"]
  }]
}
```

- `schemaVersion` es 2. La versión 3 es el paquete de revisión del plan y exige la etapa `components`. `codeRegions` y `specSha256` existen solo en la versión 3 y aquí se rechazan. `reviewGroup` también se rechaza: la versión 3 lo rechaza, y cualquier otra versión lo acepta solo en una vista previa de página dentro de un manifiesto de la etapa `components`, nunca en un manifiesto hero.
- `comp.path` es el valor `comp` de `.impeccable/build/spec.json`, y `width` y `height` son el tamaño en píxeles de ese PNG.
- Exactamente un componente, con `box` exactamente `{"x": 0, "y": 0, "w": 1, "h": 1}` y `name`, `medium` y `note` como strings.
- `preview.path` es la entrada de página que controlan las compuertas de construcción (`artifact` en `.impeccable/build/state.json`).
- `dependencies` lista todos los demás archivos que carga la página (hojas de estilo, scripts, plates, imágenes, fuentes) como strings simples. Toda ruta, aquí y arriba, es relativa al proyecto y simple: sin `./` ni `/` inicial, sin `..`, sin URL, sin `?`, `#`, `%`, `:` ni barra invertida. Una solicitud a un archivo ausente de esta lista, o a otro host, hace fallar la captura.

La referencia sigue siendo el comp aprobado. Llama a la misma herramienta de revisión del host, o ejecuta `capture`, `serve` y `verify` con este manifiesto. La retroalimentación de needs-work inicia otra ronda de ensamblaje.

La aceptación cierra la revisión humana para esta construcción: nunca vuelvas a solicitar la aprobación del plan, de los assets ni del ensamblaje. Mientras la página renderice lo que el usuario aceptó, el puntaje del hero, la verificación de paleta y toda lectura numérica son meramente informativos; los vetos materiales siguen vigentes (un plate ausente o sin referencia, una ilustración SVG, un clip orgánico, un plate recortado, tinta inventada, una presencia renderizada fallida). Una región de texto, control o chrome que la captura aceptada tampoco tiene queda resuelta por la aceptación; un plate que le falta es una pregunta para el usuario que la razón de la compuerta formula: no te alejes por tu cuenta de lo que aceptó, pero ejecuta su respuesta, incluida la colocación del plate. Cuando la captura ya no coincida con la captura de pantalla aceptada, restaura lo que el usuario aceptó; mientras tanto, rigen las lecturas. Completa el resto de la página, el comportamiento responsive, las verificaciones finales y la documentación tomando el primer viewport aceptado como dirección visual. Esto es una calibración del primer viewport, no una afirmación de que el usuario revisó el resto de la página. Las ediciones a la hoja de estilo compartida no reabren la aprobación. Preserva la dirección aceptada; un cambio explícito posterior del usuario es una tarea nueva.

La captura de la página ensamblada ejecuta los scripts en línea y los scripts locales declarados desde las entradas fijadas. Las APIs de red, los frames y los workers no están disponibles; el viewport inicial debe estabilizarse antes de la captura. Conserva la página real y declara sus scripts en lugar de quitar comportamiento para pasar la revisión.
