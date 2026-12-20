<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
Empieza tu respuesta con:

```
──────────── ⚡ OVERDRIVE ─────────────
》》》 Entrando en modo overdrive...
```

Empuja una interfaz más allá de los límites convencionales. No se trata solo de efectos visuales. Se trata de usar todo el poder del navegador para que cualquier parte de una interfaz se sienta extraordinaria: una tabla que maneja un millón de filas, un diálogo que se transforma desde su disparador, un formulario que valida en tiempo real con retroalimentación en streaming, una transición de página que se siente cinematográfica.

El contexto decide lo que significa "extraordinario". Un sistema de partículas en un portafolio creativo impresiona. El mismo sistema de partículas en una página de configuración es vergonzoso. Pero ¿una página de configuración con guardados optimistas instantáneos y transiciones de estado animadas? Eso también es extraordinario. Comprende la personalidad y los objetivos del proyecto antes de decidir qué es apropiado.

### Proponer antes de construir

Este comando tiene el mayor potencial de fallar. NO saltes directamente a la implementación. DEBES:

1. **Pensar en 2-3 direcciones distintas**: considera técnicas, niveles de ambición y enfoques estéticos diferentes. Para cada dirección, describe brevemente cómo se vería y se sentiría el resultado.
2. **Obtener la elección del usuario antes de escribir cualquier código.** Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. Lleva la descripción de cada dirección y sus compromisos (soporte de navegadores, costo de rendimiento, complejidad) dentro de la propia opción, para que el usuario elija entre cosas que puede leer. Una pregunta estructurada bloquea el mensaje en el que viaja hasta que el usuario responde, de modo que las direcciones escritas junto a la pregunta quedan invisibles mientras se le pide al usuario elegir entre ellas.
3. Continúa solo con la dirección que el usuario confirme.

Saltarte este paso corre el riesgo de construir algo vergonzoso que habrá que tirar.

### Verificar en el navegador

Los efectos ambiciosos rara vez funcionan al primer intento, así que verifícalos en el navegador y no a partir del código: un efecto que técnicamente corre puede igual entrecortarse, tener un easing equivocado o caer en el frame equivocado. Dirige las verificaciones al timing, el easing y la fluidez, agrupa las correcciones entre una mirada y otra, y sigue refinando hasta que el efecto sea extraordinario.

---

## Evaluar qué significa "extraordinario" aquí

El tipo correcto de ambición técnica depende por completo de con qué estés trabajando. Antes de elegir una técnica, pregúntate: **¿qué haría que un usuario de ESTA interfaz específica dijera "vaya, qué bien"?**

### Para superficies visuales/de marketing
Páginas, secciones héroe, landing pages, portafolios: el "wow" suele ser sensorial: una revelación guiada por scroll, un fondo con shader, una transición de página cinematográfica, arte generativo que responde al cursor.

### Para UI funcional
Tablas, formularios, diálogos, navegación: el "wow" está en cómo SE SIENTE: un diálogo que se transforma desde el botón que lo disparó mediante View Transitions, una tabla de datos que renderiza 100k filas a 60fps con virtual scrolling, un formulario con validación en streaming que se siente instantáneo, drag-and-drop con física de resorte.

### Para UI crítica en rendimiento
El "wow" es invisible pero se siente: una búsqueda que filtra 50k ítems sin un parpadeo, un formulario complejo que nunca bloquea el hilo principal, un editor de imágenes que procesa casi en tiempo real. La interfaz simplemente nunca titubea.

### Para interfaces con muchos datos
Gráficos y dashboards: el "wow" está en la fluidez: renderizado acelerado por GPU mediante Canvas/WebGL para datasets masivos, transiciones animadas entre estados de datos, layouts de grafos dirigidos por fuerzas que se asientan de forma natural.

**El hilo común**: algo de la implementación va más allá de lo que los usuarios esperan de una interfaz web. La técnica sirve a la experiencia, y no al revés.

## El kit de herramientas

Organizado por lo que intentas lograr, no por el nombre de la tecnología.

### Hacer que las transiciones se sientan cinematográficas
- **View Transitions API** (mismo documento: todos los navegadores; entre documentos: no Firefox): transformación de elementos compartidos entre estados. Un ítem de lista que se expande en una página de detalle. Un botón que se transforma en un diálogo. Es lo más cercano a las animaciones FLIP nativas.
- **`@starting-style`** (todos los navegadores): anima elementos de `display: none` a visibles solo con CSS, incluidos los keyframes de entrada
- **Física de resorte**: movimiento natural con masa, tensión y amortiguación en lugar de cubic-bezier. Bibliotecas: motion (antes Framer Motion), GSAP, o tu propio solver de resortes.

### Atar la animación a la posición de scroll
- **Scroll-driven animations** (`animation-timeline: scroll()`): solo CSS, sin JS. Parallax, barras de progreso y secuencias de revelado, todo guiado por la posición de scroll. (Chrome/Edge/Safari; Firefox: solo con flag; ofrece siempre un fallback estático)

### Renderizar más allá de CSS
- **WebGL** (todos los navegadores): efectos con shaders, postprocesado, sistemas de partículas. Bibliotecas: Three.js, OGL (liviana), regl. Úsalo para efectos que CSS no puede expresar.
- **WebGPU** (Chrome/Edge; Safari 26+; Firefox en Windows/macOS; solo con flag en Firefox Linux/Android): cómputo en GPU de nueva generación, más potente que WebGL. Haz siempre fallback a WebGL2.
- **Canvas 2D / OffscreenCanvas**: renderizado personalizado, manipulación de píxeles, o sacar por completo del hilo principal el renderizado pesado mediante Web Workers + OffscreenCanvas.
- **Cadenas de filtros SVG**: mapas de desplazamiento, turbulence, morphology para efectos de distorsión orgánica. Animables con CSS.

### Hacer que los datos se sientan vivos
- **Virtual scrolling**: renderiza solo las filas visibles en tablas/listas con decenas de miles de ítems. No requiere biblioteca para casos simples; TanStack Virtual para los complejos.
- **Gráficos acelerados por GPU**: visualización de datos renderizada con Canvas o WebGL para datasets demasiado grandes para SVG/DOM. Bibliotecas: deck.gl, renderizadores personalizados basados en regl.
- **Transiciones de datos animadas**: transforma entre estados del gráfico en lugar de reemplazarlos. `transition()` de D3 o View Transitions para gráficos basados en DOM.

### Animar propiedades complejas
- **`@property`** (todos los navegadores): registra propiedades CSS personalizadas con tipos, lo que permite animar gradientes, colores y valores complejos que CSS normalmente no puede interpolar.
- **Web Animations API** (todos los navegadores): animaciones guiadas por JavaScript con el rendimiento de CSS. Componibles, cancelables, reversibles. La base de la coreografía compleja.

### Empujar los límites de rendimiento
- **Web Workers**: mueve el cómputo fuera del hilo principal. Procesamiento pesado de datos, manipulación de imágenes, indexación de búsqueda: todo lo que causaría jank.
- **OffscreenCanvas**: renderiza en un hilo Worker. El hilo principal queda libre mientras los visuales complejos se renderizan en segundo plano.
- **WASM**: rendimiento casi nativo para funciones con mucho cómputo. Procesamiento de imágenes, simulaciones físicas, códecs.

### Interactuar con el dispositivo
- **Web Audio API**: audio espacial, visualizaciones reactivas al audio, retroalimentación sonora. Requiere un gesto del usuario para iniciar.
- **APIs de dispositivo**: orientación, luz ambiental, geolocalización. Úsalas con moderación y siempre con permiso del usuario.

**NOTA**: Este comando trata de mejorar cómo SE SIENTE una interfaz, no de cambiar lo que un producto HACE. Agregar colaboración en tiempo real, soporte sin conexión o nuevas capacidades de backend son decisiones de producto, no mejoras de UI. Concéntrate en hacer que las funciones existentes se sientan extraordinarias.

## Implementar con disciplina

### La mejora progresiva no es negociable

Toda técnica debe degradarse con elegancia. La experiencia sin la mejora debe seguir siendo buena.

```css
@supports (animation-timeline: scroll()) {
  .hero { animation-timeline: scroll(); }
}
```

```javascript
if ('gpu' in navigator) { /* WebGPU */ }
else if (canvas.getContext('webgl2')) { /* fallback a WebGL2 */ }
/* el fallback solo con CSS debe seguir viéndose bien */
```

### Reglas de rendimiento

- Apunta a 60fps. Si baja de 50, simplifica.
- Inicializa de forma diferida (lazy) los recursos pesados (contextos WebGL, módulos WASM) solo cuando estén cerca del viewport.
- Pausa el renderizado fuera de pantalla. Mata lo que no puedes ver.
- Prueba en dispositivos reales de gama media, no solo en tu máquina de desarrollo.

### El pulido marca la diferencia

La brecha entre "genial" y "extraordinario" está en el último 20% del refinamiento: la curva de easing de una animación de resorte, el desfase de timing en una revelación escalonada, el movimiento secundario sutil que hace que una transición se sienta física. No entregues la primera versión que funciona; entrega la versión que se siente inevitable.

**NUNCA**:
- Entregues efectos que causen jank en dispositivos de gama media
- Uses APIs de vanguardia sin un fallback funcional
- Agregues sonido sin un opt-in explícito del usuario
- Uses la ambición técnica para disimular fundamentos de diseño débiles; corrígelos primero con otros comandos
- Apiles varios momentos extraordinarios que compiten entre sí. El foco crea impacto, el exceso crea ruido

## Verificar el resultado

- **La prueba del wow**: Muéstraselo a alguien que no lo haya visto. ¿Reacciona?
- **La prueba de la eliminación**: Quítalo. ¿La experiencia se siente disminuida, o nadie lo nota?
- **La prueba del dispositivo**: Ejecútalo en un teléfono, una tablet, un Chromebook. ¿Sigue fluido?
- **La prueba del contexto**: ¿Tiene sentido para ESTA marca y esta audiencia?

"Técnicamente extraordinario" no se trata de usar la API más nueva. Se trata de lograr que una interfaz haga algo que los usuarios no creían que un sitio web pudiera hacer.
