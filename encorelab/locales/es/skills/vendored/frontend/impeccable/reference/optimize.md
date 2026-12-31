<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

El rendimiento es una característica. Identifica el cuello de botella real de ESTA interfaz, corrígelo y luego mide. No optimices lo que no es lento.

## Evaluar los problemas de rendimiento

Comprende el rendimiento actual e identifica los problemas:

1. **Mide el estado actual**:
   - **Core Web Vitals**: puntajes de LCP, INP, CLS
   - **Tiempo de carga**: time to interactive, first contentful paint
   - **Tamaño del bundle**: tamaños de JavaScript, CSS e imágenes
   - **Rendimiento en ejecución**: frame rate, uso de memoria, uso de CPU
   - **Red**: cantidad de requests, tamaños de payload, waterfall

2. **Identifica los cuellos de botella**:
   - ¿Qué es lo lento? (¿La carga inicial? ¿Las interacciones? ¿Las animaciones?)
   - ¿Qué lo causa? (¿Imágenes grandes? ¿JavaScript costoso? ¿Layout thrashing?)
   - ¿Qué tan grave es? (¿Perceptible? ¿Molesto? ¿Bloqueante?)
   - ¿A quién afecta? (¿A todos los usuarios? ¿Solo a móvil? ¿A conexiones lentas?)

Mide antes y después. Optimizar sin una medición gasta esfuerzo en cosas que no importan.

## Estrategia de optimización

Crea un plan de mejora sistemático:

### Rendimiento de carga

**Optimiza las imágenes**:
- Usa formatos modernos (WebP, AVIF)
- Dimensionamiento adecuado (no cargues una imagen de 3000px para mostrarla a 300px)
- Lazy loading para imágenes fuera del primer pliegue
- Imágenes responsivas (`srcset`, elemento `picture`)
- Comprime las imágenes (80-85% de calidad suele ser imperceptible)
- Usa un CDN para una entrega más rápida

```html
<img 
  src="hero.webp"
  srcset="hero-400.webp 400w, hero-800.webp 800w, hero-1200.webp 1200w"
  sizes="(max-width: 400px) 400px, (max-width: 800px) 800px, 1200px"
  loading="lazy"
  alt="Imagen hero"
/>
```

**Reduce el bundle de JavaScript**:
- Code splitting (por ruta, por componente)
- Tree shaking (eliminar el código no usado)
- Elimina las dependencias no usadas
- Lazy load del código no crítico
- Usa imports dinámicos para componentes grandes

```javascript
// Lazy load de un componente pesado
const HeavyChart = lazy(() => import('./HeavyChart'));
```

**Optimiza el CSS**:
- Elimina el CSS no usado
- CSS crítico inline, el resto async
- Minimiza los archivos CSS
- Usa CSS containment para regiones independientes

**Optimiza las fuentes**:
- Usa `font-display: swap` u `optional`
- Haz subsets de las fuentes (solo los caracteres que necesitas)
- Preload de las fuentes críticas
- Usa fuentes del sistema cuando corresponda
- Limita los pesos de fuente cargados

```css
@font-face {
  font-family: 'CustomFont';
  src: url('/fonts/custom.woff2') format('woff2');
  font-display: swap; /* Muestra el fallback de inmediato */
  unicode-range: U+0020-007F; /* Solo Basic Latin */
}
```

**Optimiza la estrategia de carga**:
- Recursos críticos primero (async/defer para lo no crítico)
- Preload de los assets críticos
- Prefetch de las páginas siguientes probables
- Service worker para offline/caché
- HTTP/2 o HTTP/3 para multiplexación

### Rendimiento de renderizado

**Evita el layout thrashing**:
```javascript
// ❌ Mal: alternar lecturas y escrituras (provoca reflows)
elements.forEach(el => {
  const height = el.offsetHeight; // Lectura (fuerza el layout)
  el.style.height = height * 2; // Escritura
});

// ✅ Bien: agrupar las lecturas, luego agrupar las escrituras
const heights = elements.map(el => el.offsetHeight); // Todas las lecturas
elements.forEach((el, i) => {
  el.style.height = heights[i] * 2; // Todas las escrituras
});
```

**Optimiza el renderizado**:
- Usa la propiedad CSS `contain` para regiones independientes
- Minimiza la profundidad del DOM (más plano es más rápido)
- Reduce el tamaño del DOM (menos elementos)
- Usa `content-visibility: auto` para listas largas
- Virtual scrolling para listas muy largas (react-window, TanStack Virtual)

**Reduce el paint y el composite**:
- Usa `transform` y `opacity` para un movimiento fiable, pero permite blur, filtros, máscaras, clip paths, sombras y cambios de color cuando generen un acabado significativo
- Evita animar de forma casual propiedades que gobiernan el layout (`width`, `height`, `top`, `left`, márgenes)
- Usa `will-change` con moderación, para operaciones costosas conocidas
- Acota las áreas de paint costosas para los efectos de blur/filter/shadow (más pequeñas y aisladas es más rápido)

### Rendimiento de animación

**Aceleración por GPU**:
```css
/* ✅ Acelerado por GPU (rápido) */
.animated {
  transform: translateX(100px);
  opacity: 0.5;
}

/* ❌ Limitado por CPU (lento) */
.animated {
  left: 100px;
  width: 300px;
}
```

**60fps fluidos**:
- Apunta a 16 ms por frame (60fps)
- Usa `requestAnimationFrame` para las animaciones en JS
- Debounce/throttle de los handlers de scroll
- Usa animaciones CSS cuando sea posible
- Evita JavaScript de larga ejecución durante las animaciones

**Intersection Observer**:
```javascript
// Detecta de forma eficiente cuándo los elementos entran al viewport
const observer = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      // El elemento es visible, hacer lazy load o animar
    }
  });
});
```

### Optimización para React/frameworks

**Específico de React**:
- Usa `memo()` para componentes costosos
- `useMemo()` y `useCallback()` para cómputos costosos
- Virtualiza las listas largas
- Code split de las rutas
- Evita crear funciones inline en el render
- Usa el Profiler de React DevTools

**Agnóstico de framework**:
- Minimiza los re-renders
- Debounce de las operaciones costosas
- Memoiza los valores calculados
- Lazy load de rutas y componentes

### Optimización de red

**Reduce los requests**:
- Combina archivos pequeños
- Usa sprites SVG para los íconos
- Inline de los assets críticos pequeños
- Elimina los scripts de terceros no usados

**Optimiza las APIs**:
- Usa paginación (no cargues todo)
- GraphQL para pedir solo los campos necesarios
- Compresión de respuestas (gzip, brotli)
- Headers de caché HTTP
- CDN para los assets estáticos

**Optimiza para conexiones lentas**:
- Carga adaptativa según la conexión (navigator.connection)
- Actualizaciones optimistas de la UI
- Priorización de requests
- Mejora progresiva

## Optimización de Core Web Vitals

### Largest Contentful Paint (LCP < 2.5s)
- Optimiza las imágenes hero
- CSS crítico inline
- Preload de los recursos clave
- Usa un CDN
- Renderizado en el servidor

### Interaction to Next Paint (INP < 200ms)
- Divide las tareas largas
- Difiere el JavaScript no crítico
- Usa web workers para el cómputo pesado
- Reduce el tiempo de ejecución de JavaScript

### Cumulative Layout Shift (CLS < 0.1)
- Define las dimensiones de imágenes y videos
- No inyectes contenido por encima del contenido existente
- Usa la propiedad CSS `aspect-ratio`
- Reserva espacio para anuncios/embeds
- Evita las animaciones que provocan layout shifts

```css
/* Reserva espacio para la imagen */
.image-container {
  aspect-ratio: 16 / 9;
}
```

## Monitoreo del rendimiento

**Herramientas a usar**:
- Chrome DevTools (Lighthouse, panel Performance)
- WebPageTest
- Core Web Vitals (Chrome UX Report)
- Analizadores de bundle (webpack-bundle-analyzer)
- Monitoreo de rendimiento (Sentry, DataDog, New Relic)

**Métricas clave**:
- LCP, INP, CLS (Core Web Vitals; INP reemplazó a FID en marzo de 2024)
- Time to Interactive (TTI)
- First Contentful Paint (FCP)
- Total Blocking Time (TBT)
- Tamaño del bundle
- Cantidad de requests

Mide en dispositivos reales con condiciones de red reales. Chrome de escritorio con una conexión rápida no es representativo.

**Evita**:
- Optimizar sin medir (optimización prematura)
- Sacrificar la accesibilidad por el rendimiento
- Romper la funcionalidad mientras se optimiza
- Usar `will-change` en todas partes (crea capas nuevas, consume memoria)
- Hacer lazy load del contenido del primer pliegue
- Hacer micro-optimizaciones mientras se ignoran los problemas mayores (optimiza primero el mayor cuello de botella)
- Olvidar el rendimiento en móvil (dispositivos más lentos, conexiones más lentas)

## Verificar las mejoras

Prueba que las optimizaciones funcionaron:

- **Métricas antes/después**: compara los puntajes de Lighthouse
- **Real user monitoring**: sigue las mejoras para usuarios reales
- **Distintos dispositivos**: prueba en Android de gama baja, no solo en un iPhone insignia
- **Conexiones lentas**: limita a 3G y prueba la experiencia
- **Sin regresiones**: asegura que la funcionalidad siga funcionando
- **Percepción del usuario**: ¿*se siente* más rápido?

Cuando los números visibles para el usuario mejoren, pasa a `/impeccable polish` para la pasada final.
