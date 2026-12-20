<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
> **Contexto adicional necesario**: colores de marca existentes.

Introduce el color como jerarquía, significado y atmósfera. Preserva las convenciones de marca y semánticas confirmadas; no reemplaces un mundo visual con el pretexto de colorearlo.

---

## Modo de visitante

- **Persuade + Experience:** el color puede llevar la voz y ocupar grandes regiones cuando el mundo elegido lo pide.
- **Operate + Read:** el color codifica principalmente acción, selección, estado, orientación y jerarquía de lectura. La rareza le da fuerza a un acento.

## Auditar antes de elegir

Lee DESIGN.md, los tokens, los assets, los temas actuales y estados representativos. Identifica:

- qué colores son compromisos de marca confirmados;
- los roles actuales de superficie, texto, acción y semántica;
- los lugares donde la escala de grises oculta jerarquía o estado;
- fallas de contraste y comunicación solo por color;
- requisitos de modo claro/oscuro o de visualización de datos;
- si la tarea pide más color o una identidad nueva.

Si se requiere una identidad nueva, usa [new-work.md](new-work.md). Pregunta solo cuando una decisión de marca vinculante no pueda inferirse.

## Elegir una estrategia

Nombra la temperatura emocional buscada, la relación dominante, el rango de contraste y la dosis de color antes de editar. La estrategia puede ser contenida o inmersiva; debe seguir el brief y el mundo elegido, no una regla de porcentaje fija.

Construye roles, no una bolsa de muestras de color:

- lienzo y superficies elevadas;
- texto primario y secundario;
- acción, foco y selección;
- bordes y separadores;
- éxito, advertencia, error e información;
- categorías o escalas de datos cuando se necesiten.

Usa el espacio de color existente del proyecto. Para una paleta web nueva, prefiere OKLCH porque la luminosidad y el croma se pueden ajustar de forma predecible. Elige el tono a partir del significado del producto y de la dirección visual, nunca de una asociación de categoría por defecto.

## Aplicar a escala de sistema

- Deja que el color más fuerte sea dueño de una región o rol deliberado en lugar de esparcir pequeños acentos.
- Mantén la acción principal fácil de encontrar; no gastes su color en decoración.
- Tiñe los neutros solo cuando el tono de marca genuinamente crea cohesión. El gris neutro es válido cuando sirve al mundo.
- Sobre superficies de color, deriva el texto secundario del tono del primer plano o de la superficie en lugar de usar un gris genérico desvaído.
- Mantén consistentes los significados semánticos, pero respeta las convenciones de plataforma y de dominio en lugar de asumir tonos fijos.
- Para datos, usa luminosidad, croma, forma, etiqueta o patrón distintos para que el color no sea el único código.
- En modo oscuro, diseña de forma explícita la elevación de superficies y el contraste; no inviertas el tema claro de forma mecánica.
- Define valores primitivos y tokens semánticos cuando el proyecto tenga un sistema de tokens. Los cambios de tema normalmente deben reasignar roles semánticos.

La decoración sin relación con la jerarquía, el estado, el contenido o el mundo visual no es una estrategia de color.

## Contraste y percepción

Verifica los pares calculados de primer plano/fondo:

| Contenido | Mínimo WCAG AA |
|---|---|
| texto de cuerpo | 4.5:1 |
| texto grande | 3:1 |
| controles, íconos, indicadores de foco | 3:1 |

No te fíes solo de la vista. Revisa los estados interactivos, las superposiciones, el texto sobre imágenes, el contenido deshabilitado y ambos temas. Simula las deficiencias visuales comunes. La información transmitida por color también necesita texto, forma, iconografía o posición.

Al derivar rampas OKLCH, varía la luminosidad y reduce el croma cerca del blanco y del negro. No mantengas un croma alto en luminosidades extremas solo para que la matemática sea uniforme. Prefiere colores explícitos antes que cadenas de superposiciones translúcidas cuando el alfa haría que el contraste dependa del contexto.

## Verificar

- Cada color tiene un rol estable o un propósito atmosférico propio del mundo.
- La atención cae sobre la acción, el contenido o el estado previstos.
- La paleta funciona en los estados tranquilo, denso, interactivo, de error y vacío.
- Los temas claro y oscuro están cada uno compuesto, no invertidos mecánicamente.
- El contraste y las señales no cromáticas pasan en todos los estados relevantes.
- El resultado es reconociblemente este producto, no un tratamiento "colorido" genérico.

Cuando la paleta se gane su lugar, pasa a `/impeccable polish` para la pasada final.

## Parámetros de firma del modo live

Cuando se invoca desde el modo live, cada variante declara un parámetro `color-amount`. Escribe el CSS contra `var(--p-color-amount, 0.5)` para que el usuario pueda pasar de neutro a la estrategia de color completa de la variante sin regenerar.

```json
{"id":"color-amount","kind":"range","min":0,"max":1,"step":0.05,"default":0.5,"label":"Cantidad de color"}
```

Agrega como máximo dos parámetros específicos de la variante, como paleta, temperatura o comportamiento del tinte. Sigue el contrato de parámetros de [live.md](live.md).
