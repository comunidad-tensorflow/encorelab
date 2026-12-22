# Escenarios de error y su tratamiento

Escenarios comunes en la skill `sello-generativo` y cómo tratarlos.

---

## ERR-01: p5.js no disponible (CDN inaccesible)

**Causa**: el usuario está sin conexión en la primera ejecución, o el CDN está bloqueado.

**Detección**: la variable global `p5` no está definida después del `<script>` del CDN.

**Tratamiento**:

```javascript
window.addEventListener("load", () => {
    if (typeof p5 === "undefined") {
        document.getElementById("seal-container").innerHTML = `
            <div class="seal-fallback" style="width: ${SIZE}px; height: ${SIZE}px;
                 background: ${palette.bg}; display: flex; align-items: center;
                 justify-content: center; border-radius: 50%; color: ${palette.fg};">
                <span>Sello no disponible</span>
            </div>`;
        return;
    }
    // setup normal aquí
});
```

Respaldo (fallback): SVG mínimo (círculo + color de fondo de la paleta) inline, sin dependencia de p5.

---

## ERR-02: Canvas no soportado por el navegador

**Causa**: navegador muy antiguo sin soporte para `<canvas>` (caso rarísimo hoy).

**Detección**: `canvas.getContext("2d")` devuelve `null`.

**Tratamiento**: caer a un SVG inline con `crystal-lattice` (que es el patrón más compatible con SVG real).

---

## ERR-03: Seed inválido o ausente

**Causa**: el agente llamó a la skill sin seed, o pasó una cadena vacía.

**Detección**: validación en la entrada.

**Tratamiento**: fallback seguro.

```javascript
function resolveSeed(rawSeed) {
    if (!rawSeed || typeof rawSeed !== "string" || rawSeed.length === 0) {
        const timestamp = Date.now().toString();
        console.warn("Seed ausente, usando timestamp como fallback. El sello no será reproducible.");
        return timestamp;
    }
    return rawSeed;
}
```

Cuando se usa el timestamp, muestra un aviso en el pie de la página (solo si es un hero grande): "Sello no reproducible (sin seed)".

---

## ERR-04: Tamaño extremo

**Causa**: solicitud de un canvas muy grande (>4096) o muy pequeño (<16).

**Detección**: validación del parámetro `size`.

**Tratamiento**:

```javascript
function clampSize(requested) {
    const MIN = 16;
    const MAX = 4096;
    if (requested < MIN) {
        console.warn(`Tamaño ${requested} por debajo del mínimo (${MIN}). Ajustando.`);
        return MIN;
    }
    if (requested > MAX) {
        console.warn(`Tamaño ${requested} por encima del máximo (${MAX}). Ajustando.`);
        return MAX;
    }
    return requested;
}
```

Por encima de 1024, los patrones de pixel-loop como `wave-interference` se vuelven pesados. La skill debe avisar y ofrecer `noLoop()` obligatorio con caché del canvas.

---

## ERR-05: Paleta con colores inválidos

**Causa**: paleta recibida con un hex mal formado o un campo ausente.

**Detección**: regex de validación en cada color.

**Tratamiento**:

```javascript
function validatePalette(palette) {
    const HEX_RX = /^#[0-9a-fA-F]{6}$/;
    const required = ["bg", "foreground", "accent", "fg"];
    for (const field of required) {
        if (!(field in palette)) {
            throw new Error(`Paleta inválida: falta el campo '${field}'.`);
        }
    }
    if (!Array.isArray(palette.foreground) || palette.foreground.length === 0) {
        throw new Error("Paleta inválida: 'foreground' debe ser una lista no vacía.");
    }
    [palette.bg, palette.accent, palette.fg].forEach((c) => {
        if (!HEX_RX.test(c)) throw new Error(`Color inválido: ${c}`);
    });
    palette.foreground.forEach((c) => {
        if (!HEX_RX.test(c)) throw new Error(`Color inválido en foreground: ${c}`);
    });
}
```

Si la paleta es inválida, caer a `palettes.sober` (la paleta de respaldo más conservadora) y registrar la falla en el log.

---

## ERR-06: Contraste insuficiente

**Causa**: paleta con `accent` y `bg` muy parecidos, lo que vuelve invisible el elemento central.

**Detección**: `contrastRatio(accent, bg) < 4.5` (ver PALETTE_BY_STYLE.md).

**Tratamiento**: derivar un `accent` ajustado automáticamente.

```javascript
function ensureContrast(palette) {
    if (contrastRatio(palette.accent, palette.bg) < 4.5) {
        const bgIsLight = luminance(palette.bg) > 0.5;
        palette.accent = bgIsLight ? darken(palette.accent, 0.4) : lighten(palette.accent, 0.4);
    }
    return palette;
}
```

---

## ERR-07: Patrón elegido incompatible con el estilo

**Causa**: la derivación por seed resultó en un patrón visualmente incompatible con el estilo elegido (ej.: `crystal-lattice` en estilo `exploratory`).

**Detección**: tabla de compatibilidad declarada en `GENERATIVE_PATTERNS.md`.

**Tratamiento**: volver a sortear dentro de los patrones compatibles.

```javascript
const STYLE_COMPATIBLE = {
    sober: ["flow-field", "crystal-lattice", "noise-strata"],
    premium: ["particle-orbit", "wave-interference"],
    dense: ["crystal-lattice", "wave-interference"],
    exploratory: ["flow-field", "particle-orbit", "noise-strata"]
};

function pickCompatible(seedHex, styleHint) {
    const allowed = STYLE_COMPATIBLE[styleHint];
    if (!allowed) return PATTERNS[0];
    const idx = parseInt(seedHex.slice(2, 4), 16) % allowed.length;
    return allowed[idx];
}
```

---

## ERR-08: Rendimiento muy malo en mini-sello

**Causa**: un patrón pesado en un canvas pequeño consume una CPU desproporcionada.

**Detección**: medir el tiempo entre `setup` y el `draw` final.

**Tratamiento**: si el canvas es mini (<200px) y el patrón elegido es `wave-interference` (pixel loop), cambiar automáticamente a `crystal-lattice` (geometría simple) con un mensaje en la consola.

---

## ERR-09: Múltiples instancias del mismo sello en la misma página

**Causa**: el mini-sello aparece en todas las páginas del mini-sitio. Recargar p5.js y generar un canvas en cada una es un desperdicio.

**Tratamiento**: generar el sello una vez como SVG (para `crystal-lattice`) o como PNG dataURI (para otros patrones) e incrustarlo inline en todas las páginas. La skill acepta el parámetro `mode: "svg" | "dataURI" | "html"` para devolver el formato apropiado.

```javascript
function exportAs(mode) {
    if (mode === "svg") return canvasToSvg();
    if (mode === "dataURI") return canvas.elt.toDataURL("image/png");
    return wrapInStandaloneHtml(canvas);
}
```

---

## ERR-10: localStorage del seed corrupto

No aplica directamente, porque la skill no persiste estado entre ejecuciones. El seed siempre viene del invocador (agente orquestador), y la reproducibilidad depende solo de él.

Si el invocador perdió el seed, el agente debe recalcularlo a partir de `_encore_sdd/esencia.md` (sha256). Esta skill no es responsable de eso.

---

## Principio general

El sello es un elemento **decorativo**. Que el sello falle nunca debe romper la página completa. En todos los escenarios anteriores existe un fallback que siempre renderiza algo: un círculo de color, un SVG mínimo, una versión simplificada. Nada de pantalla en blanco.

Mensajes en español, sin guion largo.
