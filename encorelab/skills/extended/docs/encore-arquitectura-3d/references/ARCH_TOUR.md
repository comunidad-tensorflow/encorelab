# Architecture Tour

Cámara animada que recorre la escena a un ritmo cinematográfico, con **overlay narrativo** sincronizado. Funciona como un "tráiler" del sistema: alguien presiona play y el video se desarrolla solo, deteniéndose en puntos clave con subtítulos explicativos.

## Concepto

El tour no es un modo aislado, es una **capa animada** que se superpone a cualquiera de los otros modos (Code City, Dependency Graph 3D, Layer Stack, Call Graph). La skill recibe una secuencia de waypoints y narraciones, y la cámara viaja entre ellos.

## Cuándo usarlo

- Presentaciones para stakeholders no técnicos.
- Onboarding de nuevos devs ("presiona play y mira cómo es el sistema").
- Demostración ejecutiva corta (1 a 3 minutos).
- Acompañamiento del `deck.html` del mini-sitio.

## Modelo de datos: la coreografía

```json
{
  "baseMode": "code-city",
  "duration": 90,
  "waypoints": [
    {
      "at": 0,
      "camera": { "position": [200, 250, 400], "target": [0, 0, 0] },
      "overlay": "Este es el sistema de pagos visto desde arriba."
    },
    {
      "at": 12,
      "camera": { "position": [50, 30, 80], "target": [40, 0, 20] },
      "overlay": "El distrito más alto, src/payments, concentra el 40% del código."
    },
    {
      "at": 24,
      "camera": { "position": [80, 60, 60], "target": [60, 20, 30] },
      "highlight": ["src/payments/charge.ts", "src/payments/refund.ts"],
      "overlay": "Charge y refund son los archivos centrales."
    },
    {
      "at": 40,
      "camera": { "position": [-100, 80, 200], "target": [-50, 0, 0] },
      "switchMode": "dependency-graph",
      "overlay": "Ahora veamos sus dependencias."
    }
  ]
}
```

- `at`: segundo de la línea de tiempo en que se dispara el waypoint.
- `camera`: posición y objetivo de la cámara al llegar.
- `highlight`: lista de IDs de nodo/módulo para destacar (los demás se desenfocan).
- `overlay`: texto del subtítulo, en español.
- `switchMode` (opcional): cambia el modo base en medio del tour, con transición.

## Algoritmo de interpolación

Entre dos waypoints, la cámara interpola posición y objetivo con easing.

```javascript
import { CatmullRomCurve3 } from "https://cdn.jsdelivr.net/npm/three@0.158.0/build/three.module.js";

const positions = waypoints.map((w) => new THREE.Vector3(...w.camera.position));
const targets = waypoints.map((w) => new THREE.Vector3(...w.camera.target));
const positionCurve = new CatmullRomCurve3(positions);
const targetCurve = new CatmullRomCurve3(targets);

let startTime = null;
function playTour() {
    startTime = performance.now();
    controls.enabled = false; // desactivar la interacción manual
    animateTour();
}

function animateTour() {
    const now = performance.now();
    const elapsed = (now - startTime) / 1000;

    if (elapsed >= tour.duration) {
        finishTour();
        return;
    }

    const t = elapsed / tour.duration; // 0..1
    const pos = positionCurve.getPoint(t);
    const tgt = targetCurve.getPoint(t);
    camera.position.copy(pos);
    camera.lookAt(tgt);

    updateOverlay(elapsed);
    updateHighlights(elapsed);

    renderer.render(scene, camera);
    requestAnimationFrame(animateTour);
}
```

## Overlay narrativo

Caja de texto ubicada en el pie o a un costado, con transiciones suaves entre intervenciones.

```html
<div id="tour-overlay">
    <p id="tour-text"></p>
    <div id="tour-progress"><div id="tour-progress-fill"></div></div>
    <div id="tour-controls">
        <button id="tour-pause">Pausar</button>
        <button id="tour-restart">Reiniciar</button>
        <button id="tour-skip">Saltar</button>
    </div>
</div>
```

```javascript
function updateOverlay(elapsed) {
    const current = waypoints.findLast((w) => w.at <= elapsed);
    if (!current) return;
    const textEl = document.getElementById("tour-text");
    if (textEl.dataset.at !== String(current.at)) {
        textEl.dataset.at = current.at;
        textEl.style.opacity = 0;
        setTimeout(() => {
            textEl.textContent = current.overlay;
            textEl.style.opacity = 1;
        }, 300);
    }
    const progress = (elapsed / tour.duration) * 100;
    document.getElementById("tour-progress-fill").style.width = progress + "%";
}
```

## Destaque de elementos

Durante los highlights, los módulos seleccionados ganan emissive y los demás reducen su opacidad.

```javascript
function updateHighlights(elapsed) {
    const current = waypoints.findLast((w) => w.at <= elapsed);
    const highlightIds = new Set(current?.highlight ?? []);

    modules.forEach((m, i) => {
        const isHighlighted = highlightIds.size === 0 || highlightIds.has(m.name);
        const targetOpacity = isHighlighted ? 1.0 : 0.15;
        // animar la opacity vía InstancedMesh es más trabajoso;
        // alternativa: cambiar el color a una versión desaturada cuando la opacity es baja
        const baseColor = colorForModule(m);
        const finalColor = isHighlighted ? baseColor : dim(baseColor, 0.3);
        instanced.setColorAt(i, new THREE.Color(finalColor));
    });
    instanced.instanceColor.needsUpdate = true;
}

function dim(hex, factor) {
    const c = new THREE.Color(hex);
    c.r *= factor; c.g *= factor; c.b *= factor;
    return c.getHex();
}
```

## Cambio de modo en medio del tour

Cuando un waypoint tiene `switchMode`, haz fade-out de la escena actual, dispose, crea la nueva escena y fade-in.

```javascript
function switchSceneMode(newMode) {
    fadeOverlay.style.opacity = 1;
    setTimeout(() => {
        clearScene();
        if (newMode === "dependency-graph") buildDependencyGraph();
        else if (newMode === "code-city") buildCodeCity();
        // etc
        fadeOverlay.style.opacity = 0;
    }, 600);
}
```

## Controles del tour

- **Pause**: detiene `requestAnimationFrame` y congela el tiempo.
- **Restart**: vuelve `startTime` al momento actual.
- **Skip**: salta al siguiente waypoint.
- **Manual takeover**: si el usuario arrastra el mouse sobre la escena, interrumpe el tour y habilita OrbitControls.

```javascript
renderer.domElement.addEventListener("pointerdown", () => {
    if (tourPlaying) {
        pauseTour();
        controls.enabled = true;
        showResumeButton();
    }
});
```

## Banda sonora opcional

El tour puede incluir música ambient sutil mediante `<audio>` embebido en base64 (corta, ~30 s en loop) o mediante la Web Audio API generando drones procedurales. Por defecto: sin audio.

## Generación de la coreografía

La skill recibe waypoints ya listos O los genera automáticamente a partir de heurísticas:

- Comenzar desde arriba mirando el centro.
- Sumergirse en los 3 edificios más grandes (Code City).
- Volar por el grafo de dependencias destacando el nodo más central.
- Terminar mostrando la layer stack de las capas infractoras (si las hay).

Cada heurística puede activarse o desactivarse mediante un parámetro.

## Sidebar del tour

```html
<aside id="sidebar">
    <h3>Architecture Tour</h3>

    <label>Duración total
        <input type="range" min="30" max="300" value="90" data-param="duration"> s
    </label>

    <label>Modo base
        <select data-param="baseMode">
            <option value="code-city">Code City</option>
            <option value="dependency-graph">Dependency Graph</option>
            <option value="layer-stack">Layer Stack</option>
        </select>
    </label>

    <label>
        <input type="checkbox" data-param="autoPlay"> Reproducir al abrir
    </label>

    <label>
        <input type="checkbox" data-param="includeViolationsScene" checked> Incluir escena de violaciones
    </label>

    <button id="play-tour">Reproducir Tour</button>
    <button id="pause-tour">Pausar</button>
    <button id="restart-tour">Reiniciar</button>
</aside>
```

## Rendimiento

El tour hereda el rendimiento del modo base. Agregar el tour cuesta poco: solo interpolación de cámara y animaciones de opacity. Cuidado con `switchMode` a mitad del tour: dispose + rebuild puede causar stutter de 200-500 ms.
