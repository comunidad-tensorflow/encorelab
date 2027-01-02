<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
> **Contexto adicional necesario**: restricciones de rendimiento.

Usa el movimiento para explicar estado, relación y jerarquía, o para crear un momento de autor que la superficie se haya ganado. La decoración sin propósito es deuda de animación.

---

## Modo de visitante

- **Persuadir + Experiencia:** el movimiento puede llevar la voz. Prefiere una secuencia focal ensayada a revelaciones repetidas en cada sección.
- **Operar + Leer:** el movimiento sirve a la retroalimentación, el estado y la continuidad. Mantén rápidas las transiciones rutinarias y no hagas esperar a los usuarios a través de coreografías de carga de página.
- **Nativo (`ios` / `android` / `adaptive`):** sigue la sección Motion de [ios.md](ios.md) o [android.md](android.md), incluido el comportamiento de Reduce Motion de la plataforma. No apliques las herramientas web de abajo.

## Encuentra el trabajo

Inspecciona el lenguaje de movimiento existente, los estados de interacción, los dispositivos objetivo y el presupuesto de rendimiento. Encuentra solo los lugares donde el movimiento:

- reconozca una acción;
- haga legible un cambio de estado o una relación espacial;
- preserve la continuidad durante la navegación o un cambio de layout;
- dirija la atención en un momento significativo;
- encarne el mundo visual elegido.

Pregunta solo cuando no se pueda inferir una restricción material. No animes un área estática solo porque existe.

## Define la tesis de movimiento

Escribe un plan breve antes de implementar:

- **Momento focal:** la única secuencia o interacción que merece autoría, si la hay.
- **Continuidad:** los cambios de estado, layout o navegación que necesitan explicación.
- **Retroalimentación:** los controles y resultados que necesitan un acuse.
- **Presupuesto:** qué efectos pueden ser costosos y con qué frecuencia se ejecutan.

El momento focal debe nacer de este producto y del concepto de esta superficie. Un fundido con ascenso genérico, un levantamiento al pasar el cursor, una capa de parallax o una revelación al hacer scroll no son una tesis.

## Elige el material según el significado

Transform y opacity son bases confiables, no toda la paleta. Elige las propiedades según lo que comunica la transición:

- **Continuidad y relación:** movimiento de elementos compartidos, transformaciones estilo FLIP, view transitions o desplazamiento espacial deliberado.
- **Foco y profundidad:** cambios acotados de blur, filter, backdrop, luz o sombra.
- **Revelación y composición:** máscaras, clip paths, recortes u oclusión controlada.
- **Material y energía:** color, posición del gradiente, textura, distorsión o efectos de shader cuando el mundo y el runtime los admiten.
- **Estado y retroalimentación:** el cambio más pequeño que haga inconfundibles la causa y el resultado.

No apiles técnicas por espectáculo. Una idea material sólida, llevada a través de la secuencia focal y de estados de apoyo discretos, suele bastar.

El stagger entre hermanos es apropiado cuando una lista aparece como lista. Limita el retraso total y nunca reinterpretes cada sección desplazada como una lista con stagger.

## Tiempos y easing

El tiempo debe expresar distancia y consecuencia:

| Duración | Uso típico |
|---|---|
| 100–150 ms | retroalimentación inmediata |
| 150–300 ms | cambio de estado rutinario |
| 300–500 ms | transición de layout, overlay o vista |
| 500–800 ms | una entrada focal deliberadamente de autor |

Sal más rápido de lo que entras. Usa una desaceleración natural como `cubic-bezier(0.16, 1, 0.3, 1)` para llegadas seguras; no uses curvas de rebote o elásticas por reflejo. La retroalimentación larga se siente como latencia.

## Implementa según el runtime

- Usa transiciones y keyframes de CSS para estados declarativos y secuencias acotadas.
- Usa la Web Animations API o la biblioteca de movimiento que ya tenga el proyecto para interrupción, secuenciación y valores dinámicos.
- Usa View Transitions o técnicas de elementos compartidos cuando la continuidad entre estados sea el objetivo.
- Usa movimiento guiado por scroll solo cuando la relación con el scroll lleve significado, con un respaldo robusto.
- No agregues una dependencia para un efecto que el stack existente puede expresar limpiamente.

Mantén el contenido visible en el estado por defecto para que los scripts que fallen no oculten la página. Evita animar a la ligera propiedades que dirigen el layout como `width`, `height`, `top`, `left` y los márgenes; usa FLIP, transforms o técnicas de grid cuando corresponda. Limita el trabajo de blur, filter, sombras, canvas y shaders a regiones aisladas. Aplica `will-change` solo durante una animación conocida. Mide en los viewports y dispositivos objetivo en lugar de suponer que transform significa rápido.

## Accesibilidad y control

Respeta las preferencias de reproducción automática y de sonido. Todo bucle no esencial debe detenerse cuando está fuera de pantalla u oculto.

Toda animación web necesita una ruta `prefers-reduced-motion` con una alternativa intencional. Elimina o reduce el movimiento espacial conservando las transiciones de opacidad, color y estado que llevan significado. Reducir el movimiento significa animaciones menos numerosas y más suaves, no desactivar todo movimiento; la retroalimentación que confirma una acción debe seguir siendo legible.

## Verifica

- El movimiento focal es específico del mundo y la superficie elegidos.
- Cada animación de apoyo explica retroalimentación, estado o relación.
- La interrupción y el uso repetido se comportan correctamente.
- Las rutas de escritorio, móvil y teclado siguen siendo utilizables.
- La ruta `prefers-reduced-motion` reduce el movimiento sin borrar la retroalimentación ni los cambios de estado significativos.
- Los efectos costosos se mantienen fluidos en el dispositivo objetivo.
- Quitar una animación haría perder significado o carácter de autor, no solo decoración.

Cuando el movimiento se haya ganado su lugar, pasa a `/impeccable polish` para la pasada final.
