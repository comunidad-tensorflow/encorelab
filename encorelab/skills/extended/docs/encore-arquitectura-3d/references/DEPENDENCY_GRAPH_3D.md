# Dependency Graph 3D

Grafo dirigido de dependencias entre módulos visualizado en 3D, con simulación de fuerzas (atracción entre nodos conectados, repulsión entre no conectados) que distribuye el grafo en el espacio de forma orgánica.

## Mapeo

| Atributo del código | Atributo visual del nodo |
|---|---|
| Módulo | Esfera o ícono |
| Tamaño (LOC o número de dependientes) | Radio de la esfera |
| Tipo de módulo | Color |
| Carpeta | Color secundario o clúster cercano |
| Arista = `imports/requires` | Línea curva dirigida (con flecha) |
| Peso de la arista (frecuencia de uso) | Grosor de la línea |

## Cuándo usarlo

- Detectar **acoplamiento alto** (los nodos muy conectados quedan en el centro del clúster).
- Identificar **módulos centrales** (alto fan-in) y **módulos aislados**.
- Visualizar **ciclos de dependencia** (bucles visibles en la simulación).
- Comparar la cohesión entre carpetas (los módulos de la misma carpeta deberían estar cerca).

**Cuándo evitarlo**: proyectos con más de ~300 módulos, donde el grafo se vuelve un hairball ilegible. Usa Code City o agrupa por carpeta.

## Algoritmo de layout: fuerza en 3D

Simulación tipo D3-force adaptada a 3 dimensiones. Corre en bucle hasta estabilizarse y luego se congela.

```javascript
const nodes = deps.nodes.map((n) => ({
    id: n.id,
    x: (Math.random() - 0.5) * 200,
    y: (Math.random() - 0.5) * 200,
    z: (Math.random() - 0.5) * 200,
    vx: 0, vy: 0, vz: 0,
    fx: 0, fy: 0, fz: 0,
    mass: 1 + (n.loc ?? 0) / 100
}));

const edges = deps.edges.map((e) => ({
    source: nodes.find((n) => n.id === e.from),
    target: nodes.find((n) => n.id === e.to),
    weight: e.weight ?? 1
}));

const REPULSION = 800;
const ATTRACTION = 0.04;
const CENTER_GRAVITY = 0.002;
const DAMPING = 0.85;

function simulationStep() {
    nodes.forEach((n) => { n.fx = 0; n.fy = 0; n.fz = 0; });

    // Repulsión entre todos los pares
    for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
            const a = nodes[i], b = nodes[j];
            const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z;
            const distSq = dx * dx + dy * dy + dz * dz + 0.1;
            const dist = Math.sqrt(distSq);
            const force = REPULSION / distSq;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            const fz = (dz / dist) * force;
            a.fx -= fx; a.fy -= fy; a.fz -= fz;
            b.fx += fx; b.fy += fy; b.fz += fz;
        }
    }

    // Atracción a lo largo de las aristas
    edges.forEach((e) => {
        const dx = e.target.x - e.source.x;
        const dy = e.target.y - e.source.y;
        const dz = e.target.z - e.source.z;
        const f = ATTRACTION * e.weight;
        e.source.fx += dx * f; e.source.fy += dy * f; e.source.fz += dz * f;
        e.target.fx -= dx * f; e.target.fy -= dy * f; e.target.fz -= dz * f;
    });

    // Gravedad hacia el centro
    nodes.forEach((n) => {
        n.fx -= n.x * CENTER_GRAVITY;
        n.fy -= n.y * CENTER_GRAVITY;
        n.fz -= n.z * CENTER_GRAVITY;
    });

    // Integrar
    nodes.forEach((n) => {
        n.vx = (n.vx + n.fx / n.mass) * DAMPING;
        n.vy = (n.vy + n.fy / n.mass) * DAMPING;
        n.vz = (n.vz + n.fz / n.mass) * DAMPING;
        n.x += n.vx;
        n.y += n.vy;
        n.z += n.vz;
    });
}
```

Para grafos grandes (>200 nodos), sustituye la repulsión O(n²) por un **octree (Barnes-Hut)** para reducirla a O(n log n).

## Renderizado de los nodos

Usa `InstancedMesh` de esferas hasta 1.000 nodos; por encima de eso, billboard con sprites.

```javascript
const sphereGeo = new THREE.SphereGeometry(1, 16, 16);
const sphereMat = new THREE.MeshStandardMaterial({ roughness: 0.4 });
const nodeMesh = new THREE.InstancedMesh(sphereGeo, sphereMat, nodes.length);
nodeMesh.castShadow = true;

const dummy = new THREE.Object3D();
const color = new THREE.Color();

function updateNodes() {
    nodes.forEach((n, i) => {
        dummy.position.set(n.x, n.y, n.z);
        const radius = 1 + Math.sqrt(n.mass) * 0.5;
        dummy.scale.set(radius, radius, radius);
        dummy.updateMatrix();
        nodeMesh.setMatrixAt(i, dummy.matrix);
        color.set(colorForNode(n));
        nodeMesh.setColorAt(i, color);
    });
    nodeMesh.instanceMatrix.needsUpdate = true;
    nodeMesh.instanceColor.needsUpdate = true;
}
```

## Renderizado de las aristas

Líneas curvas en 3D usando `BufferGeometry` con `LineSegments` o `TubeGeometry` para aristas con volumen.

```javascript
const edgePositions = new Float32Array(edges.length * 6);
const edgeGeo = new THREE.BufferGeometry();
edgeGeo.setAttribute("position", new THREE.BufferAttribute(edgePositions, 3));
const edgeMat = new THREE.LineBasicMaterial({ color: 0x4a9eff, transparent: true, opacity: 0.4 });
const edgeLines = new THREE.LineSegments(edgeGeo, edgeMat);
scene.add(edgeLines);

function updateEdges() {
    edges.forEach((e, i) => {
        edgePositions[i * 6 + 0] = e.source.x;
        edgePositions[i * 6 + 1] = e.source.y;
        edgePositions[i * 6 + 2] = e.source.z;
        edgePositions[i * 6 + 3] = e.target.x;
        edgePositions[i * 6 + 4] = e.target.y;
        edgePositions[i * 6 + 5] = e.target.z;
    });
    edgeGeo.attributes.position.needsUpdate = true;
}
```

Para aristas dirigidas con flecha visible, usa `ArrowHelper` o pequeños conos cerca del target.

## Loop de simulación + renderizado

```javascript
let frame = 0;
const MAX_SIM_FRAMES = 400; // se estabiliza tras ~7 s a 60 fps
function tick() {
    if (frame < MAX_SIM_FRAMES) {
        simulationStep();
        updateNodes();
        updateEdges();
        frame++;
    }
    controls.update();
    renderer.render(scene, camera);
    requestAnimationFrame(tick);
}
```

Después de estabilizarse, mantén el renderizado pero pausa la simulación para ahorrar CPU.

## Detección de ciclos

Ejecuta Tarjan o Kosaraju antes de renderizar; los nodos que pertenecen a ciclos reciben un color especial (naranja) y sus aristas se vuelven rojas.

```javascript
const cycles = findStronglyConnectedComponents(nodes, edges).filter((c) => c.length > 1);
cycles.flat().forEach((n) => n.inCycle = true);
edges.forEach((e) => {
    e.inCycle = e.source.inCycle && e.target.inCycle;
});
```

## Sidebar de controles

```html
<aside id="sidebar">
    <h3>Dependency Graph 3D</h3>

    <label>Repulsión
        <input type="range" min="100" max="2000" value="800" data-param="repulsion">
    </label>

    <label>Atracción
        <input type="range" min="0.01" max="0.2" step="0.01" value="0.04" data-param="attraction">
    </label>

    <label>Filtrar por carpeta
        <select data-param="folderFilter">
            <option value="all">Todas</option>
        </select>
    </label>

    <label>
        <input type="checkbox" data-param="highlightCycles" checked> Destacar ciclos
    </label>

    <label>
        <input type="checkbox" data-param="showLabels"> Labels visibles
    </label>

    <button id="reset">Restablecer</button>
    <button id="freeze">Congelar simulación</button>
    <button id="export-png">Exportar PNG</button>
</aside>
```

Los cambios en los sliders reactivan la simulación por 100 frames más antes de congelarla de nuevo.

## Interacción

- **Hover sobre un nodo**: tooltip con nombre, número de dependientes (fan-in), dependencias (fan-out).
- **Clic sobre un nodo**: destaca el nodo y sus aristas conectadas, desenfoca los demás (opacity reducida).
- **Doble clic sobre un nodo**: enfoca la cámara en el nodo.
- **Scroll**: zoom.

## Rendimiento

| Nodos | Estrategia |
|---|---|
| < 50 | Esferas individuales con `add()` |
| 50 a 500 | InstancedMesh + repulsión O(n²) |
| 500 a 2.000 | InstancedMesh + octree Barnes-Hut |
| > 2.000 | Agrupar por carpeta antes (cada clúster = un meta-nodo) |

Aristas: hasta **10.000** con LineSegments. Por encima de eso, simplifica (muestra solo las top N por peso) o usa un gradiente de color en vez de duplicar geometría.
