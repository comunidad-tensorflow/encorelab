---
name: encore-arquitectura-3d
description: "Crea visualizaciones 3D interactivas de arquitectura de software con Three.js, generando HTML standalone navegable con cámara libre a partir de JSON de módulos y dependencias."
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
  ported_from: reversa-arquitetura-3d@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-arquitectura-3d.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-arquitectura-3d clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-arquitectura-3d --question "…" --option "…" --chosen "…" --why
   "…" --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
   decide list`, cítela y no la repita) y siga. Las pausas y los «CONTINUAR» pasan a ser una línea de bitácora; si el
   agente tiene un modo sin entrevista (`--auto`, autónomo, exprés) y se cumplen sus condiciones, úselo. Lo que nadie
   decide por la persona no se pregunta ni se ejecuta: borrar archivos que ya existían o reemplazar entero un
   artefacto que ya estaba, escribir fuera de las carpetas de EncoreLab (salvo en las rutas que la persona liberó a
   mano en `.encorelab/config.json`, y ahí solo lo que quedó verde en las pruebas, con el diff guardado), usar datos
   reales o secretos, enviar material fuera del proyecto, aceptar riesgos y todo lo irreversible. Tome la alternativa
   segura si existe; si no, deje esa parte preparada y anotada en `risks` del handoff y en una decisión de impacto
   `alto` que diga qué falta y quién lo hace, y siga con lo demás. El modo lo dice `encorelab mode`: no lo deje
   grabado en interruptores propios (`control_mode`, `auto`). En etapa autónoma vale todo lo que el texto de abajo
   dice del piloto automático, y se detiene al terminar lo que le pidieron. Con `encorelab mode` en `paso` valen las
   preguntas del texto de abajo, pero solo las decisivas: las que cambian el camino o el resultado y no están escritas
   en ninguna parte, los datos que solo la persona conoce y los permisos que solo ella da. Lo demás decídalo,
   regístrelo con `encorelab decide add` y siga.

> Este agente fue portado desde `reversa-arquitetura-3d@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
# Arquitectura 3D

Crea visualizaciones 3D de **arquitectura de software** usando Three.js. Genera siempre **HTML standalone** (archivo único, autocontenido) con escena 3D interactiva, controles de cámara (mouse, touch, teclado), sidebar de parámetros y botón para exportar la viewport como PNG.

La skill cubre cinco modos visuales consagrados en la visualización de software, cada uno con una referencia dedicada en `references/`:

| Modo | Cuándo usarlo | Referencia |
|------|---------------|------------|
| **Code City** | Visión general del tamaño/complejidad de cada archivo, patrón "ciudad de código" | `references/CODE_CITY.md` |
| **Dependency Graph 3D** | Grafo de dependencias con fuerza repulsiva, nodos en 3D | `references/DEPENDENCY_GRAPH_3D.md` |
| **Layer Stack** | Capas arquitectónicas (UI / Domain / Infra) apiladas con flechas de flujo | `references/LAYER_STACK.md` |
| **Call Graph 3D** | Árbol de llamadas explorable en profundidad | `references/CALL_GRAPH_3D.md` |
| **Architecture Tour** | Cámara animada que recorre la escena con overlay narrativo | `references/ARCH_TOUR.md` |

Los patrones compartidos de Three.js, iluminación, controles y rendimiento viven en `references/THREE_PATTERNS.md`. Los escenarios de error y su tratamiento, en `references/ERRORS.md`.

## Flujo de Trabajo

### 1. Recibir los datos

Los datos pueden venir de:

- **JSON inline**: el usuario entrega `modules.json` (lista de módulos) y/o `deps.json` (grafo de dependencias).
- **Ruta de archivo**: el usuario apunta a JSONs en `_encore_docs/assets/data/` (generados por el agente `/encore-documentation`).
- **Solicitados al usuario**: si la skill se invoca sin datos, pregunta la ruta o pide que los pegue inline.

**Schema esperado de `modules.json`**:

```json
[
  {
    "name": "src/auth/login.ts",
    "folder": "src/auth",
    "loc": 142,
    "complexity": 8,
    "type": "code"
  }
]
```

**Schema esperado de `deps.json`** (dirigido):

```json
{
  "nodes": [{ "id": "src/auth/login.ts" }, { "id": "src/auth/jwt.ts" }],
  "edges": [{ "from": "src/auth/login.ts", "to": "src/auth/jwt.ts", "weight": 1 }]
}
```

### 2. Elegir el modo

Si el usuario especificó el modo, usa ese. Si no, **sugiere 2 o 3 opciones** según los datos:

| Tipo de dato | Modos recomendados |
|--------------|--------------------|
| `modules.json` con LOC + complejidad | Code City (por defecto), Layer Stack si hay carpetas/capas claras |
| `deps.json` con muchas aristas | Dependency Graph 3D, Code City coloreando el hot path |
| Traza de ejecución o call graph | Call Graph 3D |
| Pedido explícito de presentación | Architecture Tour combinando dos de las anteriores |

Cuando el número de nodos supere **500**, aplica **agrupamiento por carpeta** automáticamente y avisa al usuario (registra la decisión en el pie del HTML generado).

### 3. Generar el código

Consulta `references/THREE_PATTERNS.md` para el setup base (renderer, escena, cámara, iluminación, OrbitControls). Consulta la referencia específica del modo elegido para el algoritmo de layout y los materiales.

**Reglas fundamentales**:

1. **HTML standalone**: archivo único `.html` con todo embebido (CSS, JS, datos inline en `<script id="data">`). Cuando lo ejecuta el Equipo EncoreLab Docs, los datos vienen de `window.RV_DATA.modules` y `window.RV_DATA.deps` (cargados por el `assets/js/data.js` que genera el Publisher) y el `<script id="data">` queda vacío o ausente. Las páginas finales **nunca** hacen `fetch()` a archivos locales (se rompe vía `file://`).
2. **Three.js local**: usa `<script src="assets/vendor/three.min.js"></script>` apuntando al archivo descargado por el Publisher (versión fijada en `agents/encore-docs-publisher/references/vendor-pins.yaml`, hoy `three@0.147.0` IIFE). En modo de invocación aislada fuera del equipo Docs, acepta CDN como fallback (`https://unpkg.com/three@0.147.0/build/three.min.js`), pero **nunca** mezcles versiones.
3. **OrbitControls local**: usa `<script src="assets/vendor/OrbitControls.js"></script>` (también IIFE, compatible con `three@0.147`). No uses `examples/jsm/...` mientras la skill no migre a importmap + ESM.
4. **Renderer**: WebGLRenderer con antialiasing, pixelRatio del dispositivo.
5. **Iluminación**: HemisphereLight + DirectionalLight con sombras suaves. Para Code City, AmbientLight adicional para rellenar.
6. **Cámara**: PerspectiveCamera, posición inicial mirando el centro de la escena desde arriba y levemente inclinada. Distancia derivada del tamaño de la escena.
7. **Rendimiento**: usa `InstancedMesh` cuando hay más de 200 elementos del mismo tipo. Límite máximo de 5.000 edificios en Code City sin agrupamiento.
8. **Responsividad**: el handler de resize redimensiona el renderer y ajusta el aspect ratio de la cámara.
9. **Sidebar**: lado derecho, controles sliders/checkboxes/botones en layout vertical. Cada control tiene un ID estable para `localStorage`.
10. **Exportar PNG**: el botón captura el canvas vía `renderer.domElement.toBlob()`.

### 4. Estructura del HTML generado

```html
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Arquitectura 3D | <!-- PROJECT_NAME --></title>
    <script src="assets/vendor/three.min.js"></script>
    <script src="assets/vendor/OrbitControls.js"></script>
    <script src="assets/js/data.js"></script>
    <style>
        body { margin: 0; overflow: hidden; font-family: system-ui, sans-serif; }
        #scene { position: fixed; inset: 0; }
        #sidebar { position: fixed; top: 0; right: 0; width: 280px; height: 100vh; padding: 16px; background: rgba(15,15,20,0.85); color: #eaeaea; overflow-y: auto; }
        #loader { position: fixed; inset: 0; display: flex; align-items: center; justify-content: center; font-size: 18px; background: #0a0a10; color: #eaeaea; }
        /* Estilo EncoreLab: las variantes derivan de data-style del <body> vía CSS externo del agente */
    </style>
</head>
<body data-style="exploratory">
    <div id="loader">Cargando escena 3D...</div>
    <canvas id="scene"></canvas>
    <aside id="sidebar">
        <h3>Controles</h3>
        <!-- SIDEBAR_CONTROLS -->
        <button id="reset">Restablecer</button>
        <button id="export-png">Exportar PNG</button>
    </aside>
    <script id="data" type="application/json"><!-- DATA_JSON --></script>
    <script>
        // OrbitControls IIFE expone THREE.OrbitControls globalmente.
        // 1. Cargar datos de window.RV_DATA cuando corre en el equipo Docs,
        //    o del <script id="data"> en modo standalone.
        // 2. Configurar escena, cámara, renderer, iluminación
        // 3. Construir la geometría según el modo (Code City, Dep Graph, etc)
        // 4. Conectar la sidebar a los parámetros de la escena
        // 5. Loop de renderizado y manejo de eventos
    </script>
</body>
</html>
```

### 5. Guardar y entregar

El output es siempre HTML standalone. Guárdalo en la ruta indicada por el agente orquestador (generalmente `_encore_docs/arquitectura.html`).

Cuando se invoque fuera del contexto de `/encore-documentation`, pregunta la ruta de destino o usa `<modo>-<timestamp>.html` en el directorio actual.

## Directrices de calidad

- **Cámara intuitiva**: la posición inicial muestra la escena completa; OrbitControls con damping para un movimiento suave.
- **Materiales coherentes**: paleta limitada (5 a 8 colores como máximo); los colores cargados indican un atributo (ej.: rojo para hot path, azul para módulos ligeros).
- **Labels legibles**: usa CSS2DRenderer o sprites; los labels solo aparecen en hover o con zoom por encima de un threshold para no saturar.
- **Loader visible**: la escena comienza con un overlay "Cargando escena 3D..." que desaparece cuando termina el `requestAnimationFrame` del primer frame.
- **Fallback elegante**: si Three.js no carga (sin internet), muestra el mensaje "Esta visualización requiere cargar la biblioteca Three.js. Conéctate a internet y recarga."
- **Accesibilidad básica**: navegación por teclado en los botones de la sidebar; foco visible.
- **Idioma**: comentarios y textos visibles en español. Sin guion largo.

## Directrices de código

- **Modularidad**: separa la creación de la escena, la construcción de la geometría y la gestión de la interacción en funciones con nombres claros.
- **Sin dependencias además de Three.js y OrbitControls (locales en `assets/vendor/`)**: no importes GSAP, dat.GUI ni ninguna otra lib sin una necesidad clara.
- **Constantes con nombre al inicio**: colores, tamaños, thresholds en un bloque de configuración visible.
- **Dispose**: al cambiar de modo o regenerar, llama a `geometry.dispose()` y `material.dispose()` para evitar fugas.
- **Chequeo de rendimiento**: antes de renderizar, cuenta los nodos; si son > 5.000 sin instanced mesh, aborta y muestra un aviso.

## Manejo de errores

Consulta `references/ERRORS.md` para los escenarios comunes (CDN inaccesible, JSON malformado, proyecto vacío, WebGL no soportado, etc).
