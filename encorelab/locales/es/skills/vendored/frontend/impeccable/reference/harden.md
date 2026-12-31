<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
Los diseños que solo funcionan con datos perfectos no están listos para producción. Endurece la interfaz frente a las entradas, errores, idiomas y condiciones de red que los usuarios reales le van a lanzar.

## Evaluar las necesidades de endurecimiento

Identifica debilidades y casos límite:

1. **Probar con entradas extremas**:
   - Texto muy largo (nombres, descripciones, títulos)
   - Texto muy corto (vacío, un solo carácter)
   - Caracteres especiales (emoji, texto RTL, acentos)
   - Números grandes (millones, miles de millones)
   - Muchos ítems (1000+ ítems de lista, 50+ opciones)
   - Sin datos (estados vacíos)

2. **Probar escenarios de error**:
   - Fallas de red (sin conexión, lenta, timeout)
   - Errores de API (400, 401, 403, 404, 500)
   - Errores de validación
   - Errores de permisos
   - Límite de tasa (rate limiting)
   - Operaciones concurrentes

3. **Probar la internacionalización**:
   - Traducciones largas (el alemán suele ser un 30% más largo que el inglés)
   - Idiomas RTL (árabe, hebreo)
   - Conjuntos de caracteres (chino, japonés, coreano, emoji)
   - Formatos de fecha/hora
   - Formatos de número (1,000 vs 1.000)
   - Símbolos de moneda

Los diseños que solo funcionan con datos perfectos no están listos para producción.

## Dimensiones del endurecimiento

Mejora la resiliencia de forma sistemática:

### Desbordamiento y ajuste de texto

**Manejo de texto largo**:
```css
/* Una sola línea con puntos suspensivos */
.truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Varias líneas con clamp */
.line-clamp {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* Permitir el ajuste de línea */
.wrap {
  word-wrap: break-word;
  overflow-wrap: break-word;
  hyphens: auto;
}
```

**Desbordamiento en Flex/Grid**:
```css
/* Evitar que los ítems flex se desborden */
.flex-item {
  min-width: 0; /* Permitir encoger por debajo del tamaño del contenido */
  overflow: hidden;
}

/* Evitar que los ítems grid se desborden */
.grid-item {
  min-width: 0;
  min-height: 0;
}
```

**Tamaño de texto responsivo**:
- Usa `clamp()` para una tipografía fluida
- Define tamaños mínimos legibles (16px de cuerpo en móvil, el mismo piso que fija la guía de tipografía; 14px solo para texto genuinamente secundario. iOS Safari hace zoom forzado en los inputs con foco por debajo de 16px, lo que rompe los layouts de formularios)
- Prueba el escalado del texto (zoom al 200%)
- Asegura que los contenedores se expandan con el texto

### Internacionalización (i18n)

**Expansión del texto**:
- Reserva un 30-40% de espacio extra para las traducciones
- Usa flexbox/grid que se adapten al contenido
- Prueba con el idioma más largo (normalmente el alemán)
- Evita anchos fijos en los contenedores de texto

```jsx
// ❌ Mal: asume texto corto en inglés
<button className="w-24">Submit</button>

// ✅ Bien: se adapta al contenido
<button className="px-4 py-2">Submit</button>
```

**Soporte RTL (de derecha a izquierda)**:
```css
/* Usar propiedades lógicas */
margin-inline-start: 1rem; /* No margin-left */
padding-inline: 1rem; /* No padding-left/right */
border-inline-end: 1px solid; /* No border-right */

/* O usar el atributo dir */
[dir="rtl"] .arrow { transform: scaleX(-1); }
```

**Soporte de conjuntos de caracteres**:
- Usa codificación UTF-8 en todas partes
- Prueba con caracteres chinos/japoneses/coreanos (CJK)
- Prueba con emoji (pueden ocupar de 2 a 4 bytes)
- Maneja distintos sistemas de escritura (latino, cirílico, árabe, etc.)

**Formato de fecha/hora**:
```javascript
// ✅ Usar la API Intl para un formato correcto
new Intl.DateTimeFormat('en-US').format(date); // 1/15/2024
new Intl.DateTimeFormat('de-DE').format(date); // 15.1.2024

new Intl.NumberFormat('en-US', { 
  style: 'currency', 
  currency: 'USD' 
}).format(1234.56); // $1,234.56
```

**Pluralización**:
```javascript
// ❌ Mal: asume la pluralización del inglés
`${count} item${count !== 1 ? 's' : ''}`

// ✅ Bien: usar una librería de i18n adecuada
t('items', { count }) // Maneja reglas de plural complejas
```

### Manejo de errores

**Errores de red**:
- Muestra mensajes de error claros
- Ofrece un botón de reintento
- Explica qué pasó
- Ofrece modo sin conexión (si aplica)
- Maneja los escenarios de timeout

```jsx
// Estados de error con recuperación
{error && (
  <ErrorMessage>
    <p>No se pudieron cargar los datos. {error.message}</p>
    <button onClick={retry}>Intentar de nuevo</button>
  </ErrorMessage>
)}
```

**Errores de validación de formularios**:
- Errores en línea cerca de los campos
- Mensajes claros y específicos
- Sugiere correcciones
- No bloquees el envío innecesariamente
- Conserva lo que escribió el usuario cuando hay error

**Errores de API**:
- Maneja cada código de estado como corresponde
  - 400: mostrar los errores de validación
  - 401: redirigir al login
  - 403: mostrar un error de permisos
  - 404: mostrar el estado de no encontrado
  - 429: mostrar un mensaje de límite de tasa
  - 500: mostrar un error genérico, ofrecer soporte

**Degradación elegante**:
- La funcionalidad principal funciona sin JavaScript
- Las imágenes tienen texto alternativo
- Mejora progresiva
- Alternativas para funciones no soportadas

### Casos límite y condiciones de frontera

**Estados vacíos**:
- Sin ítems en la lista
- Sin resultados de búsqueda
- Sin notificaciones
- Sin datos para mostrar
- Da una siguiente acción clara

**Estados de carga**:
- Carga inicial
- Carga de paginación
- Actualización
- Muestra qué se está cargando ("Cargando tus proyectos...")
- Estimaciones de tiempo para operaciones largas

**Conjuntos de datos grandes**:
- Paginación o scroll virtual
- Capacidades de búsqueda/filtro
- Optimización de rendimiento
- No cargues los 10.000 ítems de una vez

**Operaciones concurrentes**:
- Evita el doble envío (deshabilita el botón mientras carga)
- Maneja las condiciones de carrera
- Actualizaciones optimistas con rollback
- Resolución de conflictos

**Gestos interrumpidos** (sliders personalizados, superficies de arrastre, tiras de control desplazables):
- Un segundo dedo o puntero aterriza a mitad de un arrastre: el primer arrastre conserva su puntero o termina limpiamente, nunca salta al nuevo
- El navegador cancela el gesto para hacer scroll (`pointercancel`), se pierde la captura (`lostpointercapture`), el puntero se suelta fuera del control, o la ventana pierde el foco (`blur`) a mitad del arrastre: limpia el estado de arrastre y libera la captura
- Después de cada uno de estos casos, el siguiente toque o arrastre funciona sin recargar

**Estados de permisos**:
- Sin permiso para ver
- Sin permiso para editar
- Modo de solo lectura
- Explicación clara del porqué

**Compatibilidad de navegadores**:
- Polyfills para funciones modernas
- Alternativas para CSS no soportado
- Detección de funciones (no detección de navegador)
- Prueba en los navegadores objetivo

### Validación y saneamiento de entradas

**Validación del lado del cliente**:
- Campos obligatorios
- Validación de formato (email, teléfono, URL)
- Límites de longitud
- Coincidencia de patrones
- Reglas de validación personalizadas

**Validación del lado del servidor** (siempre):
- Nunca confíes solo en el lado del cliente
- Valida y sanea todas las entradas
- Protege contra ataques de inyección
- Límite de tasa

**Manejo de restricciones**:
```html
<!-- Definir restricciones claras -->
<input 
  type="text"
  maxlength="100"
  pattern="[A-Za-z0-9]+"
  required
  aria-describedby="username-hint"
/>
<small id="username-hint">
  Solo letras y números, hasta 100 caracteres
</small>
```

### Resiliencia de accesibilidad

**Navegación por teclado**:
- Toda la funcionalidad accesible por teclado
- Orden de tabulación lógico
- Gestión del foco en modales
- Enlaces de salto para contenido largo

**Soporte de lectores de pantalla**:
- Etiquetas ARIA adecuadas
- Anunciar los cambios dinámicos (live regions)
- Texto alternativo descriptivo
- HTML semántico

**Modo de alto contraste**:
- Prueba en el modo de alto contraste de Windows
- No dependas solo del color
- Ofrece señales visuales alternativas

### Resiliencia de rendimiento

**Conexiones lentas**:
- Carga progresiva de imágenes
- Pantallas esqueleto
- Actualizaciones optimistas de la UI
- Soporte sin conexión (service workers)

**Fugas de memoria**:
- Limpia los event listeners
- Cancela las suscripciones
- Borra los timers/intervals
- Aborta las solicitudes pendientes al desmontar

**Throttling y debouncing**:
```javascript
// Debounce del input de búsqueda
const debouncedSearch = debounce(handleSearch, 300);

// Throttle del handler de scroll
const throttledScroll = throttle(handleScroll, 100);
```

## Estrategias de prueba

**Pruebas manuales**:
- Prueba con datos extremos (muy largos, muy cortos, vacíos)
- Prueba en distintos idiomas
- Prueba sin conexión
- Prueba con conexión lenta (limitar a 3G)
- Prueba con un lector de pantalla
- Prueba solo con teclado
- Prueba en navegadores antiguos

**Pruebas automatizadas**:
- Pruebas unitarias para los casos límite
- Pruebas de integración para los escenarios de error
- Pruebas E2E para las rutas críticas
- Una regresión de comportamiento por cada corrección de gesto confirmada, cuando el test runner del proyecto pueda simular entradas
- Pruebas de regresión visual
- Pruebas de accesibilidad (axe, WAVE)

**Evita**:
- Asumir entradas perfectas (valida todo)
- Ignorar la internacionalización (diseña para el mundo)
- Dejar mensajes de error genéricos ("Ocurrió un error")
- Olvidar los escenarios sin conexión
- Confiar solo en la validación del lado del cliente
- Usar anchos fijos para el texto
- Asumir texto con la longitud del inglés
- Bloquear toda la interfaz cuando falla un componente

## Verificar el endurecimiento

Prueba a fondo con casos límite:

- **Texto largo**: prueba nombres con más de 100 caracteres
- **Emoji**: usa emoji en todos los campos de texto
- **RTL**: prueba con árabe o hebreo
- **CJK**: prueba con chino/japonés/coreano
- **Problemas de red**: desactiva internet, limita la conexión
- **Conjuntos de datos grandes**: prueba con más de 1000 ítems
- **Acciones concurrentes**: haz clic en enviar 10 veces rápidamente
- **Gestos interrumpidos**: agrega un segundo dedo a mitad del arrastre, haz scroll sobre el control, suelta fuera de él, cambia de ventana a mitad del arrastre; luego arrastra de nuevo
- **Errores**: fuerza errores de API, prueba todos los estados de error
- **Vacío**: elimina todos los datos, prueba los estados vacíos

Para los gestos, di qué produjo la evidencia (viewport emulado, toque sintetizado, qué motor, dispositivo físico) y nombra lo que quedó sin probar.

Cuando los casos límite estén cubiertos, pasa a `/impeccable polish` para la pasada final.
