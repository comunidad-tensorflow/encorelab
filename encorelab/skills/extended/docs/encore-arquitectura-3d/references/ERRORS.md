# Escenarios de Error y Tratamiento

Catálogo de errores comunes en la skill `arquitectura-3d` y cómo tratarlos para preservar la experiencia del usuario.

---

## ERR-01: Three.js no disponible (CDN inaccesible)

**Causa**: el usuario está sin conexión en la primera ejecución, o el CDN está bloqueado por un firewall corporativo.

**Detección**: el script `<script type="module">` falla al importar, o `THREE` queda `undefined` después de la carga.

**Tratamiento**:

```javascript
try {
    const mod = await import("https://cdn.jsdelivr.net/npm/three@0.158.0/build/three.module.js");
    window.THREE = mod;
} catch (e) {
    document.getElementById("loader").innerHTML = `
        <div class="error-panel">
            <h2>No se pudo cargar la biblioteca 3D</h2>
            <p>Esta visualización requiere acceso a internet para descargar Three.js una vez.
               Conéctate a internet y recarga la página.</p>
            <p>Detalle técnico: ${e.message}</p>
        </div>`;
    return;
}
```

Texto siempre en español, sin guion largo.

---

## ERR-02: WebGL no soportado

**Causa**: navegador sin WebGL (rarísimo hoy, pero posible en VMs antiguas o entornos corporativos restringidos).

**Detección**: `new THREE.WebGLRenderer()` lanza una excepción o devuelve `null`.

**Tratamiento**:

```javascript
let renderer;
try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
} catch (e) {
    showFallback("WebGL no está disponible en tu navegador. Usa Chrome, Firefox o Edge actualizados.");
    return;
}
```

El fallback muestra una versión estática de la escena (screenshot prerrenderizado si existe, o ASCII art simbólico) con un mensaje claro.

---

## ERR-03: JSON malformado

**Causa**: `modules.json` o `deps.json` con sintaxis inválida, o con campos esperados ausentes.

**Detección**: `JSON.parse` falla, o la validación del schema indica campos ausentes.

**Tratamiento**:

```javascript
function loadData() {
    const raw = document.getElementById("data").textContent;
    let data;
    try {
        data = JSON.parse(raw);
    } catch (e) {
        showError("Datos de entrada inválidos: archivo JSON malformado. " + e.message);
        return null;
    }

    if (!Array.isArray(data.modules)) {
        showError("Datos de entrada inválidos: 'modules' debe ser una lista.");
        return null;
    }

    data.modules = data.modules.filter((m) => {
        if (!m.name) {
            console.warn("Módulo sin 'name' descartado:", m);
            return false;
        }
        return true;
    });

    return data;
}
```

Los errores no fatales (un módulo individual defectuoso) descartan el ítem con un aviso. Los errores fatales (estructura raíz inválida) muestran un mensaje claro.

---

## ERR-04: Proyecto vacío o sin datos visualizables

**Causa**: `modules.json` tiene 0 ítems, o `deps.json` tiene 0 aristas, o ambos.

**Detección**: después de `loadData()`, conteo de los ítems.

**Tratamiento**:

```javascript
if (data.modules.length === 0) {
    showEmptyState({
        title: "Aún no hay nada para visualizar",
        message: "El proyecto no tiene módulos detectados. Ejecuta `/encorelab` para extraer primero la estructura.",
        actions: [
            { label: "Volver a la documentación", href: "index.html" }
        ]
    });
    return;
}
```

Empty state amigable, nunca una escena vacía y silenciosa.

---

## ERR-05: Proyecto muy grande (>5.000 módulos sin agrupamiento)

**Causa**: el usuario fuerza el modo Code City sin agrupamiento en un proyecto enorme.

**Detección**: `data.modules.length > 5000` y ninguna estrategia de agrupamiento activada.

**Tratamiento**: aplicar el agrupamiento automáticamente y avisar.

```javascript
if (data.modules.length > 5000) {
    showToast("Proyecto grande detectado (" + data.modules.length + " archivos). Agrupando por carpeta para mantener el rendimiento.");
    data.modules = groupByFolder(data.modules);
    config.grouped = true;
}
```

El agrupamiento y su impacto aparecen en el pie permanente de la página: "Visualización agrupada por carpeta. Cada bloque representa N archivos."

---

## ERR-06: Rendimiento degradado (fps < 30)

**Causa**: hardware débil, proyecto en el límite superior, sombras pesadas.

**Detección**: medir el delta de `requestAnimationFrame`.

```javascript
let frameTimes = [];
function measureFps(time) {
    frameTimes.push(time);
    if (frameTimes.length > 60) frameTimes.shift();
    if (frameTimes.length === 60) {
        const fps = 1000 / ((frameTimes[59] - frameTimes[0]) / 59);
        if (fps < 30 && !config.degraded) {
            degradeQuality();
        }
    }
}
```

**Tratamiento progresivo** (`degradeQuality`):

1. Desactivar las sombras.
2. Reducir el pixelRatio a 1.
3. Reducir la cantidad de partículas en los tours.
4. Mostrar el toast "Modo de rendimiento activado".

---

## ERR-07: Límite de InstancedMesh excedido

**Causa**: intento de crear un InstancedMesh con más instancias de las que soporta el hardware (límite de ~65k en hardware antiguo vía Uint16, pero raro).

**Detección**: error de consola de Three.js tras `setMatrixAt` con índices altos.

**Tratamiento**:

```javascript
const MAX_INSTANCES = 32768;
if (modules.length > MAX_INSTANCES) {
    showWarning("Límite de instancias excedido. Mostrando solo los " + MAX_INSTANCES + " más grandes.");
    modules = modules.sort((a, b) => b.loc - a.loc).slice(0, MAX_INSTANCES);
}
```

---

## ERR-08: Ciclo de dependencias infinito durante el layout

**Causa**: grafo con un ciclo cerrado y layout iterativo sin criterio de parada.

**Detección**: medir las iteraciones de la simulación; si supera `MAX_SIM_FRAMES` sin converger, abortar.

**Tratamiento**: detener la simulación en el frame límite, mostrar el aviso "El layout no convergió, las posiciones pueden no reflejar una estabilidad ideal", y dibujar de todos modos.

---

## ERR-09: WebGL context lost

**Causa**: pestaña inactiva por mucho tiempo, cambio de driver gráfico, GPU sobrecargada.

**Detección**: evento `webglcontextlost` en el canvas.

**Tratamiento**:

```javascript
renderer.domElement.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    showToast("Se perdió el contexto 3D. Intentando recuperarlo...");
});

renderer.domElement.addEventListener("webglcontextrestored", () => {
    rebuildScene();
    showToast("Contexto recuperado.");
});
```

En lugar de recargar la página, reconstruye la escena en el mismo canvas. Es importante llamar a `rebuildScene()`, que recrea las texturas y los buffers.

---

## ERR-10: localStorage de la sidebar corrupto

**Causa**: datos antiguos de localStorage con un formato incompatible tras actualizar la skill.

**Detección**: `JSON.parse` falla al restaurar el estado, o el valor está fuera del rango esperado de un slider.

**Tratamiento**: silencioso, descarta y usa el valor por defecto.

```javascript
function loadSliderState(slider) {
    try {
        const saved = localStorage.getItem(`arq3d.${slider.dataset.param}`);
        if (saved !== null) {
            const value = parseFloat(saved);
            if (value >= slider.min && value <= slider.max) {
                slider.value = value;
            }
        }
    } catch (e) {
        // ignora y mantiene el valor por defecto
    }
}
```

---

## Función utilitaria: showError + showWarning + showToast

```javascript
function showError(message) {
    const panel = document.createElement("div");
    panel.className = "encore-error-panel";
    panel.innerHTML = `<h2>Error</h2><p>${escapeHtml(message)}</p>`;
    document.body.appendChild(panel);
}

function showWarning(message) {
    const panel = document.createElement("div");
    panel.className = "encore-warning-banner";
    panel.textContent = message;
    document.body.appendChild(panel);
    setTimeout(() => panel.remove(), 8000);
}

function showToast(message) {
    const t = document.createElement("div");
    t.className = "encore-toast";
    t.textContent = message;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 4000);
}

function escapeHtml(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
```

Los estilos `encore-error-panel`, `encore-warning-banner`, `encore-toast` viven en el CSS compartido del mini-sitio.

---

## Principio general

Ningún error debe resultar en una **pantalla en blanco silenciosa**. Muestra siempre un mensaje claro en español con una instrucción accionable o una indicación clara de la limitación. Mensajes cortos, sin jerga de framework, sin guion largo.
