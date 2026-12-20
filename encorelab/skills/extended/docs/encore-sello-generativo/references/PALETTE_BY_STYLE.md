# Paletas por estilo visual

Tabla de las paletas que usa el sello, derivadas del estilo visual elegido por el usuario en `/encore-documentation`.

Cada paleta tiene 4 campos:

- `bg`: color de fondo del canvas.
- `foreground`: lista de colores principales usados por el patrón (de 3 a 5 colores).
- `accent`: color de acento para los elementos centrales (1 color).
- `fg`: color del texto del label fuera del canvas.

---

## Paleta: `sober`

Estilo sobrio, técnico, neutro. Foco en legibilidad y atemporalidad.

```json
{
  "bg": "#f5f3ee",
  "foreground": ["#3d4a5c", "#7c8a99", "#a06b4a", "#4f6b5d", "#bdb4a4"],
  "accent": "#1e2937",
  "fg": "#1e2937"
}
```

Traducción visual:
- Fondo: papel roto.
- Foreground: azul petróleo, gris piedra, terracota, verde musgo, arena.
- Accent: azul medianoche profundo.

**Variante dark**: para usar en un mini-sello sobre un header oscuro, invertir (bg ↔ fg).

---

## Paleta: `premium`

Estilo cinematográfico, lujoso, oscuro. Foco en contraste y brillo.

```json
{
  "bg": "#0a0a14",
  "foreground": ["#d4af37", "#7a1c2a", "#b8b8b8", "#1e2b4f", "#3a3a4a"],
  "accent": "#f4d03f",
  "fg": "#eaeaea"
}
```

Traducción visual:
- Fondo: negro noche azulado.
- Foreground: dorado, rojo vino, plata, azul medianoche, gris humo.
- Accent: dorado claro (más brillante que el dorado base).

**Uso típico**: hero de presentación ejecutiva, sello de portada de documentación premium.

---

## Paleta: `dense`

Estilo denso, saturado, de alta densidad visual. Foco en la distinción entre múltiples categorías.

```json
{
  "bg": "#f8f9fa",
  "foreground": ["#ff7a3e", "#00c6c6", "#e93f8f", "#a3d930", "#5b3fce"],
  "accent": "#1a1a2e",
  "fg": "#1a1a2e"
}
```

Traducción visual:
- Fondo: blanco hielo.
- Foreground: naranja, cian, magenta, lima, índigo.
- Accent: negro azulado.

**Uso típico**: documentación de sistemas con muchos componentes que hay que distinguir; el sello cubre múltiples matices.

---

## Paleta: `exploratory`

Estilo exploratorio, etéreo, luminoso. Foco en 3D y contemplación.

```json
{
  "bg": "#0d0d1a",
  "foreground": ["#ffb3ba", "#a0e7e5", "#c9b6e8", "#fff5b8", "#b8e0d2"],
  "accent": "#ffffff",
  "fg": "#eaeaea"
}
```

Traducción visual:
- Fondo: negro violáceo profundo.
- Foreground: rosa aurora, cian glaciar, lila neblina, amarillo suave, verde acuoso.
- Accent: blanco luz.

**Uso típico**: documentación con fuerte presencia de escenas 3D; el sello dialoga con la estética de `arquitetura.html`.

---

## Paleta `other` (fallback)

Cuando el usuario elige "Otro" en el menú de estilo y entrega una descripción libre, la skill mapea la descripción a la paleta más cercana, o aplica una heurística básica:

```javascript
function paletteFromFreeform(text) {
    const lower = text.toLowerCase();
    if (/(luxo|lujo|premium|cinematogr|dark|oscuro)/.test(lower)) return palettes.premium;
    if (/(t[ée]cnico|s[óo]brio|clean|minimal)/.test(lower)) return palettes.sober;
    if (/(denso|saturado|colorido|colorid|vibra)/.test(lower)) return palettes.dense;
    if (/(explora|3D|luminoso|et[ée]reo)/.test(lower)) return palettes.exploratory;
    return palettes.sober; // fallback seguro
}
```

---

## Distribución de colores dentro de la paleta

Aunque `foreground` tenga 5 colores, el sello no los usa todos por igual. Regla de proporción visual:

| Posición en la paleta | Proporción visual en el sello |
|---|---|
| 1.er color | 50% (dominante) |
| 2.º color | 25% (secundario) |
| 3.er color | 15% |
| 4.º color | 7% |
| 5.º color | 3% (vestigio) |

Patrones como `flow-field` y `wave-interference` heredan esta distribución automáticamente (el color 1 aparece en más partículas).

Patrones como `crystal-lattice` usan los colores en capas distintas, pero las capas más visibles (externas) usan los colores 1 y 2; las capas internas usan 3, 4 y 5.

---

## Adaptación automática para mini-sello

En mini-sellos (<200px), la paleta se simplifica a solo 3 colores:

```javascript
function simplifyForMini(palette) {
    return {
        ...palette,
        foreground: palette.foreground.slice(0, 3)
    };
}
```

Mantiene la legibilidad y el impacto visual incluso en tamaño reducido.

---

## Verificación de contraste

Antes de renderizar, verifica que `accent` tenga contraste suficiente con `bg` en los patrones que destacan el centro (ratio mínimo 4.5:1 según WCAG AA).

```javascript
function contrastRatio(hex1, hex2) {
    const lum = (hex) => {
        const { r, g, b } = hexToRgb(hex);
        const sRGB = [r, g, b].map((c) => {
            const v = c / 255;
            return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * sRGB[0] + 0.7152 * sRGB[1] + 0.0722 * sRGB[2];
    };
    const l1 = lum(hex1);
    const l2 = lum(hex2);
    const lighter = Math.max(l1, l2);
    const darker = Math.min(l1, l2);
    return (lighter + 0.05) / (darker + 0.05);
}
```

Si el contraste falla, reemplaza `accent` por una versión más clara u oscura derivada automáticamente.
