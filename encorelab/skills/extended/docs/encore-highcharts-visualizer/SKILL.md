---
name: encore-highcharts-visualizer
description: "Crea visualizaciones de datos interactivas con Highcharts.js, generando HTML standalone con gráficos animados, responsivos y accesibles a partir de datos en línea, CSV o JSON."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: docs
  bucket: extended
  role: renderer
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-highcharts-visualizer@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-highcharts-visualizer.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-highcharts-visualizer clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-highcharts-visualizer --question "…" --option "…" --chosen "…"
   --why "…" --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en
   `encorelab decide list`, cítela y no la repita) y siga. Las pausas y los «CONTINUAR» pasan a ser una línea de
   bitácora; si el agente tiene un modo sin entrevista (`--auto`, autónomo, exprés) y se cumplen sus condiciones,
   úselo. Lo que nadie decide por la persona no se pregunta ni se ejecuta: borrar archivos que ya existían o
   reemplazar entero un artefacto que ya estaba, escribir fuera de las carpetas de EncoreLab (salvo en las rutas que
   la persona liberó a mano en `.encorelab/config.json`, y ahí solo lo que quedó verde en las pruebas, con el diff
   guardado), usar datos reales o secretos, enviar material fuera del proyecto, aceptar riesgos y todo lo
   irreversible. Tome la alternativa segura si existe; si no, deje esa parte preparada y anotada en `risks` del
   handoff y en una decisión de impacto `alto` que diga qué falta y quién lo hace, y siga con lo demás. El modo lo
   dice `encorelab mode`: no lo deje grabado en interruptores propios (`control_mode`, `auto`). En etapa autónoma vale
   todo lo que el texto de abajo dice del piloto automático, y se detiene al terminar lo que le pidieron. Con
   `encorelab mode` en `paso` valen las preguntas del texto de abajo, pero solo las decisivas: las que cambian el
   camino o el resultado y no están escritas en ninguna parte, los datos que solo la persona conoce y los permisos que
   solo ella da. Lo demás decídalo, regístrelo con `encorelab decide add` y siga.

> Este agente fue portado desde `reversa-highcharts-visualizer@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
# Highcharts Visualizer

Crea visualizaciones de datos profesionales usando Highcharts.js. Genera siempre **HTML standalone**
(archivo único, autocontenido) con gráficos interactivos, animados, responsivos y accesibles.

## Flujo de trabajo

### 1. Recibir los datos

Los datos pueden venir de:

- **En línea en la conversación** → El usuario pega datos, una tabla o una lista de valores
- **CSV/JSON enviado** → Analiza el contenido usando `view_file` e inyecta los datos directamente en el HTML generado. Nunca crees scripts en Python.
- **Hoja de cálculo Excel** → Extrae los datos de las tablas e inyéctalos en el HTML. No uses Python.
- **Datos de ejemplo** → Cuando el usuario quiere explorar un tipo de gráfico sin datos reales
- **URL de datos** → Usar `web_fetch` para obtener datos remotos

### 2. Analizar los datos

Antes de generar el gráfico, entiende la naturaleza de los datos:

- **Dimensiones**: ¿cuántas series? ¿Cuántas categorías? ¿Temporal o categórico?
- **Escala**: rango de los valores, outliers, distribución
- **Relaciones**: comparación, composición, distribución, tendencia, correlación
- **Volumen**: pocos puntos (<100), medio (100-10K), grande (>10K — usar el módulo boost)

Analiza los datos internamente después de leerlos e inyecta las etiquetas mediante cadenas de texto. No crees programas Python intermedios.

### 3. Elegir el tipo de gráfico

Consulta `references/CHART_CATALOG.md` para el catálogo completo de más de 40 tipos de gráfico,
con orientación sobre cuándo usar cada uno.

**Regla de decisión rápida:**

| Objetivo | Tipos recomendados |
|----------|-------------------|
| Tendencia a lo largo del tiempo | line, area, spline, areaspline |
| Comparación entre categorías | column, bar, lollipop, bullet |
| Composición / proporción | pie, donut, stacked column, stacked area, treemap, sunburst |
| Distribución | histogram, box plot, scatter, bell curve |
| Correlación | scatter, bubble, heatmap |
| Flujo / proceso | sankey, dependency wheel, network graph |
| Jerarquía | treemap, sunburst, organization chart |
| Geográfico | map (módulo Highcharts Maps) |
| Financiero / timeline | stock chart (candlestick, OHLC, flags) |
| Progreso / KPI | gauge, solid gauge, activity gauge |
| Proyecto / planificación | gantt chart |
| Embudo / conversión | funnel, pyramid |

Si el usuario no especificó el tipo, sugiere 2-3 opciones que representen mejor los datos.

### 4. Generar el código

Consulta `references/HIGHCHARTS_PATTERNS.md` para patrones de código probados.

**Reglas fundamentales:**

1. **HTML standalone**: archivo único `.html`. Cuando la ejecuta el Equipo EncoreLab Docs, Highcharts viene de `assets/vendor/` (descargado por el Publisher mediante `vendor-pins.yaml`). Cuando se ejecuta de forma aislada, acepta CDN como alternativa, pero la ruta preferida es la local.
2. **Versión fijada**: `highcharts@11.4.8`. El core y los módulos deben ser de la misma versión.
3. **Módulos bajo demanda**: incluye scripts extra solo cuando sean necesarios (ver tabla de módulos).
4. **Accessibility siempre**: incluye siempre `assets/vendor/highcharts-accessibility.js`.
5. **Exporting siempre**: incluye siempre `assets/vendor/highcharts-exporting.js`.
6. **Responsivo**: el gráfico debe adaptarse al contenedor/viewport.
7. **Tema consistente**: aplica colores coherentes y tipografía profesional.
8. **Animación**: habilita animaciones de entrada y transiciones suaves.
9. **Tooltips ricos**: tooltips formateados, con unidades y contexto.
10. **Datos grandes**: para >10K puntos, incluye `modules/boost.js` (debe entrar en `vendor-pins.yaml`).
11. **Sin `fetch()` para archivos locales**: los datos vienen de `window.RV_DATA.metrics` (o `window.RV_DATA.timeline`), cargado por `assets/js/data.js`.

**Módulos necesarios por tipo de gráfico (preferencia: ruta local en `assets/vendor/`):**

| Recurso | Local (cuando lo ejecuta el equipo Docs) | Alternativa CDN |
|---------|--------------------------------------|--------------|
| Core (obligatorio) | `assets/vendor/highcharts.js` | `https://code.highcharts.com/11.4.8/highcharts.js` |
| Accessibility (obligatorio) | `assets/vendor/highcharts-accessibility.js` | `.../11.4.8/modules/accessibility.js` |
| Exporting (obligatorio) | `assets/vendor/highcharts-exporting.js` | `.../11.4.8/modules/exporting.js` |
| Treemap | `assets/vendor/highcharts-treemap.js` | `.../11.4.8/modules/treemap.js` |
| Sankey | `assets/vendor/highcharts-sankey.js` | `.../11.4.8/modules/sankey.js` |
| Timeline | `assets/vendor/highcharts-timeline.js` | `.../11.4.8/modules/timeline.js` |
| Otros (Sunburst, Heatmap, Funnel, etc.) | agregar en `vendor-pins.yaml` antes de usar | `.../11.4.8/modules/<modulo>.js` |
| Stock (candlestick, OHLC) | agregar en `vendor-pins.yaml` antes de usar | `.../stock/11.4.8/highstock.js` |
| Maps | agregar en `vendor-pins.yaml` antes de usar | `.../maps/11.4.8/highmaps.js` |
| Gantt | agregar en `vendor-pins.yaml` antes de usar | `.../gantt/11.4.8/highcharts-gantt.js` |

> Si una página necesita un módulo que **aún no está** en `vendor-pins.yaml`, el camino correcto es:
> 1. Pedirle al Publisher que agregue el pin (commit en esta skill o abrir un issue), con URL primaria + alternativas.
> 2. Solo después, usar el módulo.
> Apuntar directamente a un CDN en las páginas finales rompe la invariante "funciona vía `file://` sin internet".

Todos los CDN (alternativa) en el formato: `https://code.highcharts.com/11.4.8/{path}`.

### 5. Guardar y entregar

Guarda el HTML generado directamente en la carpeta de destino usando `write_to_file`. Genera siempre el archivo HTML puro con todos los datos procesados e inyectados en las variables `<script>`. No uses fragmentos de Python.

## Directrices de calidad

- **Estética profesional**: colores coherentes (usar paletas Highcharts o personalizadas), tipografía limpia, espaciados adecuados
- **Datos formateados**: números con separadores de miles, fechas localizadas, unidades en los ejes
- **Leyendas claras**: nombres de series descriptivos, posición que no obstruya los datos
- **Interactividad rica**: hover highlights, tooltips contextuales, zoom cuando aplique
- **Dark mode**: cuando sea apropiado, ofrece una versión dark con `backgroundColor: '#1a1a2e'`
- **Múltiples gráficos**: para dashboards, organiza en un grid CSS responsivo
- **Código comentado**: comentarios en español que expliquen cada sección

## Manejo de errores

Consulta `references/ERRORS.md` para escenarios de error y soluciones.
