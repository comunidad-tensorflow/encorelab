# Layer Stack 3D

Visualización de **capas arquitectónicas** apiladas verticalmente, cada capa como un plano con sus módulos, conectadas por flechas verticales que muestran el flujo de dependencias entre capas.

## Mapeo

| Concepto arquitectónico | Visual |
|---|---|
| Capa (UI, Domain, Infra, etc) | Plano horizontal a una altura distinta |
| Módulo dentro de la capa | Caja/disco posicionado en el plano de la capa |
| Dependencia entre capas | Línea vertical dirigida que conecta módulos |
| Dirección del flujo | Flecha en la punta de la línea |
| Violación de capa (la capa de abajo importando de la de arriba) | Línea roja pulsante |

## Cuándo usarlo

- Validar que la arquitectura sigue Clean Architecture, Hexagonal u Onion.
- Detectar **violaciones de capa** (UI importando directamente de Infra, por ejemplo).
- Presentar el sistema a stakeholders que piensan en capas.
- Comparar con el diagrama arquitectónico esperado lado a lado.

**Cuándo evitarlo**: sistemas sin una separación clara de capas (monolitos planos). Usa Code City.

## Detección de capas

La skill acepta el mapeo de capas proveniente del usuario (vía JSON) o intenta inferirlo a partir de patrones de carpeta.

**Mapeo explícito**:

```json
{
  "layers": [
    { "name": "UI", "order": 0, "folders": ["src/components", "src/pages"] },
    { "name": "Application", "order": 1, "folders": ["src/services", "src/use-cases"] },
    { "name": "Domain", "order": 2, "folders": ["src/domain", "src/entities"] },
    { "name": "Infrastructure", "order": 3, "folders": ["src/db", "src/external"] }
  ]
}
```

**Inferencia heurística** (cuando no se entrega): regex sobre nombres de carpeta.

```javascript
const LAYER_PATTERNS = [
    { name: "UI", regex: /(components|pages|views|screens|ui)/i, order: 0 },
    { name: "Application", regex: /(services|use-cases|application|handlers)/i, order: 1 },
    { name: "Domain", regex: /(domain|entities|models|business)/i, order: 2 },
    { name: "Infrastructure", regex: /(db|database|repositories|external|infra|adapters)/i, order: 3 }
];

function inferLayer(folder) {
    for (const p of LAYER_PATTERNS) {
        if (p.regex.test(folder)) return p;
    }
    return { name: "Otros", order: 999 };
}
```

## Algoritmo de layout

### 1. Apilar las capas verticalmente

```javascript
const LAYER_GAP = 80;
const LAYER_SIZE = 400; // plano 400x400

const layerPlanes = layers.map((layer, i) => ({
    name: layer.name,
    y: i * LAYER_GAP,
    modules: modules.filter((m) => belongsToLayer(m, layer))
}));
```

### 2. Posicionar los módulos dentro de la capa

Empaquetado simple en una grilla 2D sobre el plano de la capa.

```javascript
layerPlanes.forEach((layer) => {
    const cols = Math.ceil(Math.sqrt(layer.modules.length));
    const cellSize = LAYER_SIZE / cols;
    layer.modules.forEach((m, idx) => {
        const col = idx % cols;
        const row = Math.floor(idx / cols);
        m.x = (col - cols / 2) * cellSize;
        m.y = layer.y;
        m.z = (row - cols / 2) * cellSize;
    });
});
```

### 3. Renderizar los planos de capa

```javascript
layerPlanes.forEach((layer, i) => {
    const planeGeo = new THREE.PlaneGeometry(LAYER_SIZE, LAYER_SIZE);
    const planeMat = new THREE.MeshStandardMaterial({
        color: LAYER_COLORS[i % LAYER_COLORS.length],
        transparent: true,
        opacity: 0.15,
        side: THREE.DoubleSide
    });
    const plane = new THREE.Mesh(planeGeo, planeMat);
    plane.rotation.x = Math.PI / 2;
    plane.position.y = layer.y;
    scene.add(plane);

    // Label lateral de la capa
    const label = addLabel(layer.name, new THREE.Vector3(LAYER_SIZE / 2 + 20, layer.y, 0));
    scene.add(label);
});

const LAYER_COLORS = [0x4a9eff, 0x6cc46c, 0xffc857, 0xb39ddb, 0xff9aa2];
```

### 4. Renderizar los módulos como discos

```javascript
const moduleGeo = new THREE.CylinderGeometry(1, 1, 0.5, 16);
const moduleMat = new THREE.MeshStandardMaterial({ roughness: 0.5 });
const modulesMesh = new THREE.InstancedMesh(moduleGeo, moduleMat, modules.length);

modules.forEach((m, i) => {
    const dummy = new THREE.Object3D();
    const size = 1 + Math.sqrt(m.loc / 100);
    dummy.position.set(m.x, m.y, m.z);
    dummy.scale.set(size, 1, size);
    dummy.updateMatrix();
    modulesMesh.setMatrixAt(i, dummy.matrix);
});
modulesMesh.instanceMatrix.needsUpdate = true;
scene.add(modulesMesh);
```

### 5. Renderizar las dependencias como líneas verticales

```javascript
edges.forEach((e) => {
    const src = modules.find((m) => m.name === e.from);
    const dst = modules.find((m) => m.name === e.to);
    if (!src || !dst) return;

    const isViolation = isLayerViolation(src, dst);
    const color = isViolation ? 0xff5a4f : 0x6c8eb0;

    const points = [
        new THREE.Vector3(src.x, src.y, src.z),
        new THREE.Vector3(dst.x, dst.y, dst.z)
    ];
    const geo = new THREE.BufferGeometry().setFromPoints(points);
    const mat = new THREE.LineBasicMaterial({
        color,
        transparent: true,
        opacity: isViolation ? 1.0 : 0.4
    });
    const line = new THREE.Line(geo, mat);
    if (isViolation) line.userData.pulse = true; // anima la opacidad
    scene.add(line);
});
```

### 6. Detección de violación de capa

La regla estándar (Clean Architecture): las capas solo dependen de capas con `order` mayor (más hacia "adentro").

```javascript
function isLayerViolation(src, dst) {
    return src.layerOrder > dst.layerOrder;
}
```

Puede haber excepciones configurables (ej.: ports/adapters en hexagonal).

## Animación de violaciones

Las líneas rojas pulsan (opacity oscilando) para llamar la atención.

```javascript
function pulseViolations(time) {
    scene.traverse((obj) => {
        if (obj.userData?.pulse) {
            obj.material.opacity = 0.5 + 0.5 * Math.sin(time * 0.003);
        }
    });
}
```

## Sidebar de controles

```html
<aside id="sidebar">
    <h3>Layer Stack</h3>

    <label>Espaciado entre capas
        <input type="range" min="40" max="200" value="80" data-param="layerGap">
    </label>

    <label>
        <input type="checkbox" data-param="showViolations" checked> Destacar violaciones
    </label>

    <label>
        <input type="checkbox" data-param="showLabels" checked> Labels de módulo
    </label>

    <label>Mostrar solo
        <select data-param="layerFilter">
            <option value="all">Todas las capas</option>
            <!-- POPULATED -->
        </select>
    </label>

    <div id="violations-count"></div>

    <button id="reset">Restablecer</button>
    <button id="export-png">Exportar PNG</button>
</aside>
```

El contador `#violations-count` muestra en tiempo real "X violaciones detectadas".

## Interacción

- **Hover sobre un módulo**: tooltip con nombre, capa, dependencias.
- **Clic sobre una violación**: enfoca la cámara en los dos módulos involucrados y muestra los detalles de la relación en el panel.
- **Filtro de capa**: oculta las capas no seleccionadas.

## Rendimiento

Las capas suelen tener de decenas a pocos cientos de módulos cada una. Límite total de ~2.000 módulos. Por encima de eso, agrupa por carpeta dentro de cada capa.
