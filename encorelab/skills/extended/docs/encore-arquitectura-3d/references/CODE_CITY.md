# Code City

Patrón consagrado de visualización de software en 3D: cada archivo del proyecto es un **edificio**, agrupado en **distritos** que corresponden a carpetas. Permite captar el tamaño, la complejidad y la distribución del código de un solo vistazo.

## Mapeo de atributos

| Atributo del código | Atributo visual del edificio |
|---|---|
| Líneas de código (LOC) | Altura |
| Complejidad ciclomática | Área de la base (ancho x profundidad) |
| Carpeta del archivo | Distrito (posición en el plano) |
| Tipo de archivo (código, test, config) | Color base |
| Hot path (frecuencia de cambio o dependientes) | Color de destaque (rojo/amarillo) |

## Cuándo usarlo

- Visión general inicial de un proyecto desconocido.
- Identificar archivos muy grandes (edificios altos) o complejos (edificios anchos).
- Detectar agrupamiento por carpeta (distritos cohesivos vs dispersos).
- Presentación ejecutiva: visualmente impactante e intuitivo.

**Cuándo evitarlo**: proyectos pequeños (< 30 archivos), donde la metáfora urbana es overkill. Usa Dependency Graph 3D o módulos D3 2D.

## Algoritmo de layout

### 1. Agrupar por carpeta

```javascript
const districts = {};
modules.forEach((m) => {
    if (!districts[m.folder]) districts[m.folder] = [];
    districts[m.folder].push(m);
});
```

### 2. Calcular el tamaño de cada distrito

El área del distrito es proporcional al número de archivos. Usa empaquetado simple (fila por fila) o squarified treemap.

```javascript
function packDistrict(modules, padding = 1) {
    const count = modules.length;
    const cols = Math.ceil(Math.sqrt(count));
    const rows = Math.ceil(count / cols);
    return { cols, rows };
}
```

### 3. Posicionar los distritos en el plano

Los distritos forman la ciudad. Para hasta ~20 carpetas, empaqueta en una grilla simple. Para más, usa treemap.

```javascript
const districtSize = (count) => Math.sqrt(count) * cellSize * 2;
let offsetX = 0;
let offsetZ = 0;
const districtPositions = {};
Object.entries(districts).forEach(([folder, mods], i) => {
    const size = districtSize(mods.length);
    districtPositions[folder] = { x: offsetX, z: offsetZ, size };
    offsetX += size + districtGap;
    if ((i + 1) % gridCols === 0) {
        offsetX = 0;
        offsetZ += size + districtGap;
    }
});
```

### 4. Posicionar los edificios dentro del distrito

```javascript
modules.forEach((m) => {
    const district = districtPositions[m.folder];
    const local = packDistrict(districts[m.folder]);
    const indexInDistrict = districts[m.folder].indexOf(m);
    const col = indexInDistrict % local.cols;
    const row = Math.floor(indexInDistrict / local.cols);
    m.x = district.x + col * cellSize;
    m.z = district.z + row * cellSize;
});
```

### 5. Dimensionar cada edificio

```javascript
const LOC_TO_HEIGHT = 0.4;      // 1000 LOC = 400 unidades de altura
const COMPLEXITY_TO_WIDTH = 0.8;
const MIN_W = 2;
const MIN_H = 1;

modules.forEach((m) => {
    m.height = Math.max(MIN_H, m.loc * LOC_TO_HEIGHT);
    const baseW = Math.max(MIN_W, Math.sqrt(m.complexity) * COMPLEXITY_TO_WIDTH);
    m.w = baseW;
    m.d = baseW;
});
```

### 6. Renderizar con InstancedMesh

Consulta `THREE_PATTERNS.md` para el patrón de InstancedMesh. Cada edificio es una instancia de la misma BoxGeometry, con matriz y color distintos.

```javascript
const boxGeo = new THREE.BoxGeometry(1, 1, 1);
boxGeo.translate(0, 0.5, 0); // base en el suelo
const mat = new THREE.MeshStandardMaterial({ roughness: 0.6 });
const buildings = new THREE.InstancedMesh(boxGeo, mat, modules.length);
buildings.castShadow = true;
buildings.receiveShadow = true;

const dummy = new THREE.Object3D();
const color = new THREE.Color();

modules.forEach((m, i) => {
    dummy.position.set(m.x, 0, m.z);
    dummy.scale.set(m.w, m.height, m.d);
    dummy.updateMatrix();
    buildings.setMatrixAt(i, dummy.matrix);
    color.set(colorForModule(m));
    buildings.setColorAt(i, color);
});
buildings.instanceMatrix.needsUpdate = true;
buildings.instanceColor.needsUpdate = true;
scene.add(buildings);
```

### 7. Suelo y distritos

Agrega un plano grande como suelo y cuadrados de color que demarquen cada distrito.

```javascript
const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(2000, 2000),
    new THREE.MeshStandardMaterial({ color: 0x14141a, roughness: 1 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);

Object.entries(districtPositions).forEach(([folder, d]) => {
    const districtPlane = new THREE.Mesh(
        new THREE.PlaneGeometry(d.size, d.size),
        new THREE.MeshStandardMaterial({ color: districtColor(folder), transparent: true, opacity: 0.15 })
    );
    districtPlane.rotation.x = -Math.PI / 2;
    districtPlane.position.set(d.x + d.size / 2, 0.01, d.z + d.size / 2);
    scene.add(districtPlane);
});
```

## Colores por tipo de archivo

```javascript
const TYPE_COLORS = {
    code:    0x4a9eff,  // azul
    test:    0x6cc46c,  // verde
    config:  0xffc857,  // amarillo
    doc:     0xb39ddb,  // lila
    style:   0xff9aa2,  // rosa
    asset:   0x999999   // gris
};

function colorForModule(m) {
    if (m.isHotPath) return 0xff5a4f;
    return TYPE_COLORS[m.type] || 0xcccccc;
}
```

## Sidebar de controles (Code City)

```html
<aside id="sidebar">
    <h3>Code City</h3>

    <label>Altura (LOC)
        <input type="range" min="0.1" max="2.0" step="0.1" value="0.4" data-param="locScale">
    </label>

    <label>Base (complejidad)
        <input type="range" min="0.2" max="2.0" step="0.1" value="0.8" data-param="complexityScale">
    </label>

    <label>Threshold de hot path
        <input type="range" min="0" max="100" step="5" value="50" data-param="hotPathThreshold">
    </label>

    <label>
        <input type="checkbox" data-param="showLabels" checked> Labels visibles
    </label>

    <label>
        <input type="checkbox" data-param="showDistricts" checked> Mostrar distritos
    </label>

    <label>Filtrar carpeta
        <select data-param="folderFilter">
            <option value="all">Todas</option>
            <!-- POPULATED_FROM_DATA -->
        </select>
    </label>

    <button id="reset">Restablecer</button>
    <button id="export-png">Exportar PNG</button>
</aside>
```

Cuando un slider cambia, recalcula `m.height`, `m.w`, `m.d` y actualiza la `InstancedMesh` con nuevas matrices.

## Interacción

- **Hover sobre un edificio**: el tooltip muestra el nombre del archivo, LOC, complejidad, carpeta.
- **Clic sobre un edificio**: enfoca la cámara en el edificio (anima `controls.target` hacia la posición del edificio).
- **Drag sobre un distrito**: rota la cámara con OrbitControls.
- **Scroll**: zoom in/out.

## Rendimiento

- Hasta **5.000 edificios** es seguro con InstancedMesh.
- Por encima de eso, agrupa los archivos por carpeta (un edificio = una carpeta con la altura agregada de LOC, área según el número de archivos).
- Desactiva las sombras si el framerate cae por debajo de 30 fps (detéctalo vía un timer de `requestAnimationFrame`).

## Variantes opcionales

- **Code City temporal**: animar el crecimiento a lo largo del historial del proyecto (cada commit hace crecer edificios).
- **Code City coloreada por autor**: los colores indican quién es el maintainer principal de cada archivo.
- **Code City con lluvia**: los hot paths reciben un efecto de partículas rojas cayendo, que indica "inestabilidad".

Estas variantes quedan para versiones futuras de la skill.
