# Patrones generativos del sello

Catálogo de los 5 patrones consagrados que produce la skill `sello-generativo`. Cada patrón tiene una apariencia distinta, un algoritmo central y parámetros derivados del seed.

Patrón general de seed: el hash sha256 (64 caracteres hex) se corta en porciones de 8 caracteres, cada porción se convierte con `parseInt(slice, 16)` y alimenta un parámetro distinto. Así, patrones diferentes del mismo seed comparten personalidad visual.

---

## 1. flow-field

Campos de flujo Perlin: miles de partículas siguen vectores derivados de ruido y dejan rastros orgánicos curvos. Estilo "natural turbulento".

**Cuándo combina**: estilos `sober` (versión suave) y `exploratory` (versión luminosa).

**Algoritmo**:

```javascript
let particles = [];
const PARTICLE_COUNT = 500;
const NOISE_SCALE = 0.004;
const STEP = 1.5;

function setup() {
    const canvas = createCanvas(SIZE, SIZE);
    canvas.parent("seal-container");
    randomSeed(seedInt);
    noiseSeed(seedInt);
    background(palette.bg);
    noFill();
    strokeWeight(0.6);

    for (let i = 0; i < PARTICLE_COUNT; i++) {
        particles.push({
            x: random(width),
            y: random(height),
            color: random(palette.foreground),
            life: random(200, 600)
        });
    }
    noLoop();
    drawFlowField();
}

function drawFlowField() {
    particles.forEach((p) => {
        stroke(p.color + "55"); // semitransparente
        let x = p.x, y = p.y;
        for (let step = 0; step < p.life; step++) {
            const angle = noise(x * NOISE_SCALE, y * NOISE_SCALE) * TWO_PI * 4;
            const nx = x + cos(angle) * STEP;
            const ny = y + sin(angle) * STEP;
            line(x, y, nx, ny);
            x = nx;
            y = ny;
            if (x < 0 || x > width || y < 0 || y > height) break;
        }
    });
}
```

**Parámetros derivados del seed**:
- `PARTICLE_COUNT`: de 300 a 1000 (slice 0 normalizado).
- `NOISE_SCALE`: de 0.002 a 0.008 (slice 1).
- Centro de gravedad del campo (si hay un atractor): coordenada XY (slices 2 y 3).

**Rendimiento**: hasta 1500 partículas en un canvas de 800x800 sin trabarse.

---

## 2. particle-orbit

Partículas que orbitan un centro con estelas decrecientes, creando un patrón de "constelación rotativa".

**Cuándo combina**: estilos `premium` (oscuro, dorado) y `exploratory` (pasteles luminosos).

**Algoritmo**:

```javascript
const ORBITS = 6;
const PARTICLES_PER_ORBIT = 24;

function setup() {
    const canvas = createCanvas(SIZE, SIZE);
    canvas.parent("seal-container");
    randomSeed(seedInt);
    noiseSeed(seedInt);
    background(palette.bg);
    drawOrbit();
    noLoop();
}

function drawOrbit() {
    const cx = width / 2;
    const cy = height / 2;
    for (let o = 0; o < ORBITS; o++) {
        const radius = (o + 1) * (width / (ORBITS * 2.5));
        const orbitColor = palette.foreground[o % palette.foreground.length];
        const phase = random(TWO_PI);
        const tilt = random(-PI / 6, PI / 6);

        for (let p = 0; p < PARTICLES_PER_ORBIT; p++) {
            const angle = (p / PARTICLES_PER_ORBIT) * TWO_PI + phase;
            const x = cx + cos(angle) * radius;
            const y = cy + sin(angle) * radius * cos(tilt);
            const size = map(noise(angle * 2, o), 0, 1, 1, 6);

            // Estela
            stroke(orbitColor + "33");
            strokeWeight(0.4);
            noFill();
            arc(cx, cy, radius * 2, radius * 2 * cos(tilt), phase, angle);

            // Partícula
            noStroke();
            fill(orbitColor);
            ellipse(x, y, size);
        }
    }

    // Centro
    fill(palette.accent);
    noStroke();
    ellipse(cx, cy, 14);
}
```

**Parámetros derivados del seed**:
- Número de órbitas: de 3 a 8 (slice 0).
- Inclinación de las órbitas (tilt): de -π/4 a π/4 (slice 1).
- Densidad de partículas por órbita (slice 2).

**Rendimiento**: trivial, decenas de elementos.

---

## 3. crystal-lattice

Forma cristalina simétrica derivada de un polígono base, con subdivisiones geométricas limpias. Estilo "logotipo arquitectónico".

**Cuándo combina**: estilos `dense` (saturado) y `sober` (limpio).

**Algoritmo**:

```javascript
function setup() {
    const canvas = createCanvas(SIZE, SIZE);
    canvas.parent("seal-container");
    randomSeed(seedInt);
    background(palette.bg);
    drawCrystal();
    noLoop();
}

function drawCrystal() {
    const cx = width / 2;
    const cy = height / 2;
    const sides = floor(random(5, 9)); // de 5 a 8 lados
    const radius = width * 0.35;
    const layers = floor(random(3, 6));

    push();
    translate(cx, cy);

    for (let layer = layers; layer > 0; layer--) {
        const r = radius * (layer / layers);
        const rotation = (layers - layer) * (PI / sides);
        const color = palette.foreground[layer % palette.foreground.length];
        fill(color);
        stroke(palette.bg);
        strokeWeight(2);

        beginShape();
        for (let i = 0; i < sides; i++) {
            const angle = (i / sides) * TWO_PI + rotation;
            const x = cos(angle) * r;
            const y = sin(angle) * r;
            vertex(x, y);
        }
        endShape(CLOSE);
    }

    // Núcleo central
    fill(palette.accent);
    noStroke();
    const coreRadius = radius * 0.15;
    beginShape();
    for (let i = 0; i < sides; i++) {
        const angle = (i / sides) * TWO_PI;
        vertex(cos(angle) * coreRadius, sin(angle) * coreRadius);
    }
    endShape(CLOSE);

    pop();
}
```

**Parámetros derivados del seed**:
- Número de lados: de 5 a 8 (slice 0).
- Número de capas concéntricas: de 3 a 6 (slice 1).
- Rotación de desfase entre capas (slice 2).

**Exportable como SVG**: este patrón es puramente geométrico, ideal para convertirlo a SVG real en mini-sellos.

**Rendimiento**: trivial.

---

## 4. wave-interference

Patrones de interferencia tipo moiré: ondas circulares que parten de múltiples centros y se cruzan, generando texturas complejas a partir de reglas simples.

**Cuándo combina**: estilos `premium` (negro + dorado, alto contraste) y `dense`.

**Algoritmo**:

```javascript
function setup() {
    const canvas = createCanvas(SIZE, SIZE);
    canvas.parent("seal-container");
    randomSeed(seedInt);
    pixelDensity(1);
    background(palette.bg);
    drawInterference();
    noLoop();
}

function drawInterference() {
    const centers = [];
    const numCenters = floor(random(2, 5));
    for (let i = 0; i < numCenters; i++) {
        centers.push({
            x: random(width * 0.2, width * 0.8),
            y: random(height * 0.2, height * 0.8),
            frequency: random(0.04, 0.10),
            phase: random(TWO_PI)
        });
    }

    loadPixels();
    for (let y = 0; y < height; y++) {
        for (let x = 0; x < width; x++) {
            let value = 0;
            centers.forEach((c) => {
                const dx = x - c.x;
                const dy = y - c.y;
                const dist = sqrt(dx * dx + dy * dy);
                value += sin(dist * c.frequency + c.phase);
            });
            value = (value / centers.length + 1) / 2;

            const colorIdx = floor(value * palette.foreground.length);
            const hex = palette.foreground[constrain(colorIdx, 0, palette.foreground.length - 1)];
            const rgb = hexToRgb(hex);
            const i = (y * width + x) * 4;
            pixels[i] = rgb.r;
            pixels[i + 1] = rgb.g;
            pixels[i + 2] = rgb.b;
            pixels[i + 3] = 255;
        }
    }
    updatePixels();
}

function hexToRgb(hex) {
    const h = hex.replace("#", "");
    return {
        r: parseInt(h.slice(0, 2), 16),
        g: parseInt(h.slice(2, 4), 16),
        b: parseInt(h.slice(4, 6), 16)
    };
}
```

**Parámetros derivados del seed**:
- Número de centros: de 2 a 4 (slice 0).
- Frecuencia de las ondas: de 0.04 a 0.10 (slice 1).
- Posición de cada centro (slices 2-N).

**Rendimiento**: O(width * height * centers). En 800x800 con 3 centros, ~ 1.9M operaciones. Sin problema para `noLoop()`.

---

## 5. noise-strata

Estratos horizontales de ruido que forman un "paisaje abstracto" con capas de Perlin noise.

**Cuándo combina**: estilos `sober` (terracota neutro) y `exploratory` (auroral).

**Algoritmo**:

```javascript
function setup() {
    const canvas = createCanvas(SIZE, SIZE);
    canvas.parent("seal-container");
    randomSeed(seedInt);
    noiseSeed(seedInt);
    background(palette.bg);
    drawStrata();
    noLoop();
}

function drawStrata() {
    const layers = floor(random(4, 8));
    const baseY = height * 0.3;
    const layerHeight = (height - baseY) / layers;

    for (let l = 0; l < layers; l++) {
        const y0 = baseY + l * layerHeight;
        const color = palette.foreground[l % palette.foreground.length];
        fill(color);
        noStroke();
        beginShape();
        vertex(0, height);
        for (let x = 0; x <= width; x += 4) {
            const n = noise(x * 0.005, l * 0.7);
            const y = y0 + n * layerHeight * 1.5;
            vertex(x, y);
        }
        vertex(width, height);
        endShape(CLOSE);
    }

    // Sol/luna decorativa
    fill(palette.accent);
    noStroke();
    const sunX = random(width * 0.2, width * 0.8);
    const sunY = baseY - random(20, 60);
    const sunR = random(30, 70);
    ellipse(sunX, sunY, sunR * 2);
}
```

**Parámetros derivados del seed**:
- Número de capas: de 4 a 8 (slice 0).
- Altura base del horizonte: del 25% al 40% del canvas (slice 1).
- Posición del sol/luna decorativo (slices 2 y 3).

**Rendimiento**: trivial.

---

## Selección del patrón por el seed

```javascript
const PATTERNS = ["flow-field", "particle-orbit", "crystal-lattice", "wave-interference", "noise-strata"];

function pickPattern(seedHex, styleHint) {
    const patternIndex = parseInt(seedHex.slice(0, 2), 16) % PATTERNS.length;
    let chosen = PATTERNS[patternIndex];

    // Ajuste suave por estilo (elige entre patrones "compatibles" si hay desajuste)
    if (styleHint && !isStyleCompatible(chosen, styleHint)) {
        chosen = pickCompatible(seedHex, styleHint);
    }
    return chosen;
}
```

La compatibilidad `patrón x estilo` aparece al inicio de esta referencia. Cuando hay una incompatibilidad declarada, la función `pickCompatible` vuelve a evaluar entre los patrones marcados como apropiados para el estilo.

---

## Override manual

La skill acepta el parámetro `forcePattern` para ignorar la derivación por seed y elegir el patrón manualmente, útil cuando el usuario quiere un sello específico en un estilo distinto del predeterminado.
