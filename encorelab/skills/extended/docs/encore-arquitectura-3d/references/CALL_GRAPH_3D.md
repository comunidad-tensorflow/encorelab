# Call Graph 3D

Árbol (o DAG) de **llamadas de función** explorable en 3D. Cada nodo es una función, cada arista es una llamada. Permite navegar la profundidad de una cadena de invocaciones partiendo de puntos de entrada (endpoints, handlers, main).

## Mapeo

| Concepto | Visual |
|---|---|
| Función | Cápsula o píldora 3D con label |
| Profundidad de llamada | Posición en Z (eje de profundidad) |
| Función síncrona | Cápsula sólida |
| Función asíncrona | Cápsula translúcida con partículas |
| Función recursiva | Cápsula con brillo (emissive) |
| Camino caliente (frecuencia) | Línea más gruesa, color saturado |
| Función externa (lib) | Color gris |
| Función del proyecto | Color por carpeta/módulo |

## Cuándo usarlo

- Entender el flujo de ejecución de un endpoint específico.
- Diagnosticar profundidad excesiva de llamadas (>15 niveles, señal de overengineering).
- Detectar recursión indirecta.
- Presentar cómo responde el sistema a una solicitud típica.

**Cuándo evitarlo**: el análisis estático sin datos de ejecución es incompleto (no captura el polimorfismo). Para una visión estructural usa Dependency Graph 3D.

## Modelo de datos esperado

```json
{
  "entrypoints": ["POST /api/orders", "handleWebhookStripe"],
  "calls": [
    {
      "from": "POST /api/orders",
      "to": "OrderController.create",
      "type": "sync",
      "weight": 1000
    },
    {
      "from": "OrderController.create",
      "to": "OrderService.placeOrder",
      "type": "sync",
      "weight": 1000
    },
    {
      "from": "OrderService.placeOrder",
      "to": "PaymentClient.charge",
      "type": "async",
      "weight": 1000
    }
  ]
}
```

`weight` es la frecuencia relativa (cantidad de invocaciones observadas en un período). `type` es `sync`, `async`, `recursive` o `external`.

## Algoritmo de layout: árbol radial 3D

Cada entrypoint se vuelve la raíz del árbol. La profundidad aumenta en el eje Z (alejándose de la cámara); las funciones del mismo nivel se distribuyen en un plano XY.

```javascript
function layoutTree(entrypoint, calls) {
    const nodes = new Map();
    nodes.set(entrypoint, { id: entrypoint, depth: 0, x: 0, y: 0, z: 0, children: [] });

    function buildChildren(parentId, parentDepth) {
        const outgoing = calls.filter((c) => c.from === parentId);
        outgoing.forEach((c, i, arr) => {
            if (nodes.has(c.to)) {
                // detectó recursión
                nodes.get(c.to).recursive = true;
                return;
            }
            const angle = (i / arr.length) * Math.PI * 2;
            const radius = parentDepth * 15 + 30;
            const node = {
                id: c.to,
                depth: parentDepth + 1,
                x: nodes.get(parentId).x + Math.cos(angle) * radius,
                y: nodes.get(parentId).y + Math.sin(angle) * radius,
                z: -(parentDepth + 1) * 40,
                type: c.type,
                weight: c.weight,
                children: []
            };
            nodes.set(c.to, node);
            nodes.get(parentId).children.push(node);
            buildChildren(c.to, parentDepth + 1);
        });
    }

    buildChildren(entrypoint, 0);
    return Array.from(nodes.values());
}
```

Para múltiples entrypoints, cada uno ocupa una región del plano XY (traslación del centro), creando árboles paralelos.

## Renderizado de las cápsulas

```javascript
const capsuleGeo = new THREE.CapsuleGeometry(2, 6, 8, 12);
const capsuleMat = new THREE.MeshStandardMaterial({ roughness: 0.4 });
const capsules = new THREE.InstancedMesh(capsuleGeo, capsuleMat, nodes.length);

nodes.forEach((n, i) => {
    const dummy = new THREE.Object3D();
    dummy.position.set(n.x, n.y, n.z);
    dummy.rotation.z = Math.PI / 2; // horizontal
    const scale = 0.6 + Math.log(1 + (n.weight ?? 1)) * 0.2;
    dummy.scale.set(scale, scale, scale);
    dummy.updateMatrix();
    capsules.setMatrixAt(i, dummy.matrix);

    const color = new THREE.Color(colorForCall(n));
    capsules.setColorAt(i, color);
});
capsules.instanceMatrix.needsUpdate = true;
capsules.instanceColor.needsUpdate = true;
scene.add(capsules);
```

`colorForCall(n)` devuelve gris para las externas, el color de la carpeta para las internas, con emissive si `n.recursive`.

## Renderizado de las llamadas (aristas)

Líneas curvas tipo bezier que conectan padre con hijo. Más gruesas para `weight` alto.

```javascript
calls.forEach((c) => {
    const src = nodesById.get(c.from);
    const dst = nodesById.get(c.to);
    if (!src || !dst) return;

    const mid = new THREE.Vector3(
        (src.x + dst.x) / 2,
        (src.y + dst.y) / 2 + 10,
        (src.z + dst.z) / 2
    );
    const curve = new THREE.QuadraticBezierCurve3(
        new THREE.Vector3(src.x, src.y, src.z),
        mid,
        new THREE.Vector3(dst.x, dst.y, dst.z)
    );
    const tube = new THREE.TubeGeometry(curve, 20, 0.2 + Math.log(1 + c.weight) * 0.1, 6, false);
    const isAsync = c.type === "async";
    const mat = new THREE.MeshStandardMaterial({
        color: isAsync ? 0xb39ddb : 0x4a9eff,
        transparent: true,
        opacity: 0.6
    });
    scene.add(new THREE.Mesh(tube, mat));
});
```

## Animación de flujo (opcional)

Partículas que viajan a lo largo de las aristas, indicando que la llamada está "viva". Útil para presentaciones.

```javascript
function animateFlow(time) {
    edgeParticles.forEach((p) => {
        const t = (time * 0.001 + p.offset) % 1;
        const pos = p.curve.getPoint(t);
        p.mesh.position.copy(pos);
    });
}
```

## Sidebar de controles

```html
<aside id="sidebar">
    <h3>Call Graph 3D</h3>

    <label>Entrypoint
        <select data-param="entrypoint">
            <!-- POPULATED -->
        </select>
    </label>

    <label>Profundidad máxima
        <input type="range" min="1" max="20" value="10" data-param="maxDepth">
    </label>

    <label>
        <input type="checkbox" data-param="showAsync" checked> Destacar async
    </label>

    <label>
        <input type="checkbox" data-param="showExternal"> Mostrar libs externas
    </label>

    <label>
        <input type="checkbox" data-param="animateFlow"> Animar flujo
    </label>

    <div id="depth-info"></div>
    <div id="recursive-warnings"></div>

    <button id="reset">Restablecer</button>
    <button id="export-png">Exportar PNG</button>
</aside>
```

## Interacción

- **Hover sobre una cápsula**: nombre de la función, módulo de origen, número de llamadores y llamados, tipo.
- **Clic sobre una cápsula**: enfoca la cámara, destaca la cadena desde el entrypoint hasta esa función.
- **Doble clic**: expande/colapsa el subárbol.
- **Toggle entrypoint**: cambia la raíz de la visualización, recalcula el layout.

## Rendimiento

- Límite práctico: ~500 funciones por entrypoint.
- Por encima de eso, colapsa los subárboles automáticamente después de la profundidad 5 y muestra un botón "+N funciones".
- Animación de flujo: limita a 50 partículas simultáneas para no derrumbar los fps.
