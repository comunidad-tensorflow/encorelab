<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
> **Contexto adicional necesario**: plataformas/dispositivos objetivo y contextos de uso.

Adapta un diseño existente a un contexto distinto: otro tamaño de pantalla, dispositivo, plataforma o caso de uso. La trampa es tratar la adaptación como un escalado. El trabajo consiste en repensar la experiencia para el nuevo contexto.

**Solo web** (incluida la web móvil). Las plataformas nativas (`ios` / `android` / `adaptive`) se enrutan a [adapt.native.md](adapt.native.md); si el proyecto es nativo, cambia a ese archivo ahora.

---

## Evalúa el desafío de adaptación

Entiende qué necesita adaptarse y por qué:

1. **Identifica el contexto de origen**:
   - ¿Para qué se diseñó originalmente? (¿Web de escritorio? ¿App móvil?)
   - ¿Qué supuestos se hicieron? (¿Pantalla grande? ¿Entrada con mouse? ¿Conexión rápida?)
   - ¿Qué funciona bien en el contexto actual?

2. **Entiende el contexto de destino**:
   - **Dispositivo**: ¿móvil, tablet, escritorio, TV, reloj, impresión?
   - **Método de entrada**: ¿táctil, mouse, teclado, voz, gamepad?
   - **Restricciones de pantalla**: ¿tamaño, resolución, orientación?
   - **Conexión**: ¿wifi rápido, 3G lento, sin conexión?
   - **Contexto de uso**: ¿en movimiento o en el escritorio, vistazo rápido o lectura concentrada?
   - **Expectativas del usuario**: ¿qué espera la gente en esta plataforma?

3. **Identifica los desafíos de adaptación**:
   - ¿Qué no cabrá? (contenido, navegación, funciones)
   - ¿Qué no funcionará? (estados hover en táctil, áreas táctiles diminutas)
   - ¿Qué es inapropiado? (patrones de escritorio en móvil, patrones móviles en escritorio)

Adaptar es repensar la experiencia para el nuevo contexto, no escalar píxeles.

## Planifica la estrategia de adaptación

Crea una estrategia adecuada al contexto:

### Adaptación a móvil (escritorio → móvil)

**Estrategia de layout**:
- Una sola columna en lugar de varias
- Apilado vertical en lugar de lado a lado
- Componentes de ancho completo en lugar de anchos fijos
- Navegación inferior en lugar de navegación superior/lateral

**Estrategia de interacción**:
- Áreas táctiles de 44x44px como mínimo (sin depender del hover)
- Gestos de deslizamiento cuando corresponda (listas, carruseles)
- Bottom sheets en lugar de menús desplegables
- Diseño pensado para los pulgares (controles al alcance del pulgar)
- Áreas de toque más grandes con más espaciado

**Estrategia de contenido**:
- Divulgación progresiva (no mostrar todo a la vez)
- Priorizar el contenido principal (el secundario en pestañas/acordeones)
- Texto más corto (más conciso)
- Texto más grande (16px como mínimo)

**Estrategia de navegación**:
- Menú hamburguesa o navegación inferior
- Reducir la complejidad de la navegación
- Encabezados fijos para dar contexto
- Botón de retroceso en el flujo de navegación

### Adaptación a tablet (enfoque híbrido)

**Estrategia de layout**:
- Layouts de dos columnas (ni una sola ni tres)
- Paneles laterales para el contenido secundario
- Vistas maestro-detalle (lista + detalle)
- Adaptable según la orientación (vertical vs horizontal)

**Estrategia de interacción**:
- Admitir tanto táctil como puntero
- Áreas táctiles de 44x44px, pero permitiendo layouts más densos que en el teléfono
- Cajones de navegación lateral
- Formularios de varias columnas cuando corresponda

### Adaptación a escritorio (móvil → escritorio)

**Estrategia de layout**:
- Layouts de varias columnas (aprovechar el espacio horizontal)
- Navegación lateral siempre visible
- Varios paneles de información a la vez
- Anchos fijos con restricciones de max-width (no estirar a 4K)

**Estrategia de interacción**:
- Estados hover para información adicional
- Atajos de teclado
- Menús contextuales con clic derecho
- Arrastrar y soltar donde ayude
- Selección múltiple con Shift/Cmd

**Estrategia de contenido**:
- Mostrar más información de entrada (menos divulgación progresiva)
- Tablas de datos con muchas columnas
- Visualizaciones más ricas
- Descripciones más detalladas

### Adaptación a impresión (pantalla → impresión)

**Estrategia de layout**:
- Saltos de página en puntos lógicos
- Quitar navegación, pie de página y elementos interactivos
- Blanco y negro (o color limitado)
- Márgenes adecuados para encuadernación

**Estrategia de contenido**:
- Expandir el contenido abreviado (mostrar URL completas, secciones ocultas)
- Agregar números de página, encabezados y pies de página
- Incluir metadatos (fecha de impresión, título de la página)
- Convertir los gráficos a versiones aptas para impresión

### Adaptación a correo electrónico (web → email)

**Estrategia de layout**:
- Ancho estrecho (600px máximo)
- Solo una columna
- CSS en línea (sin hojas de estilo externas)
- Layouts basados en tablas (por compatibilidad con los clientes de correo)

**Estrategia de interacción**:
- CTA grandes y evidentes (botones, no enlaces de texto)
- Sin estados hover (no son confiables)
- Enlaces profundos a la app web para interacciones complejas

## Implementa las adaptaciones

Aplica los cambios de forma sistemática:

### Breakpoints responsivos

Elige breakpoints apropiados:
- Móvil: 320px-767px
- Tablet: 768px-1023px
- Escritorio: 1024px+
- O breakpoints guiados por el contenido (donde el diseño se rompe)

### Técnicas de adaptación de layout

- **CSS Grid/Flexbox**: reorganizan los layouts automáticamente
- **Container Queries**: se adaptan según el contenedor, no el viewport
- **`clamp()`**: tamaño fluido entre un mínimo y un máximo
- **Media queries**: estilos distintos para contextos distintos
- **Propiedades display**: mostrar/ocultar elementos según el contexto

### Adaptación táctil

- Aumenta el tamaño de las áreas táctiles (44x44px como mínimo)
- Agrega más espacio entre los elementos interactivos
- Elimina las interacciones que dependen del hover
- Agrega retroalimentación táctil (ondas, resaltados)
- Considera las zonas del pulgar (es más fácil llegar a la parte inferior que a la superior)

### Adaptación del contenido

- Usa `display: none` con moderación (igual se descarga)
- Mejora progresiva (primero el contenido esencial, las mejoras en pantallas más grandes)
- Carga diferida (lazy loading) para el contenido fuera de pantalla
- Imágenes responsivas (`srcset`, elemento `picture`)

### Adaptación de la navegación

- Transforma la navegación compleja en hamburguesa/cajón en móvil
- Barra de navegación inferior para apps móviles
- Navegación lateral persistente en escritorio
- Migas de pan (breadcrumbs) en pantallas pequeñas para dar contexto

Prueba en dispositivos reales. La emulación de DevTools es una buena primera pasada, pero no capta el toque real, el rendimiento ni el chrome del navegador.

**Evita**:
- Ocultar funcionalidad esencial en móvil (si importa, haz que funcione)
- Suponer que escritorio = dispositivo potente (considera la accesibilidad y los equipos antiguos)
- Usar una arquitectura de información distinta entre contextos (confunde)
- Romper las expectativas de la plataforma (los usuarios móviles esperan patrones móviles)
- Olvidar la orientación horizontal en móvil/tablet
- Usar breakpoints genéricos a ciegas (usa breakpoints guiados por el contenido)
- Ignorar el táctil en escritorio (muchos dispositivos de escritorio lo tienen)

## Verifica las adaptaciones

Prueba a fondo en todos los contextos:

- **Dispositivos reales**: prueba en teléfonos, tablets y equipos de escritorio reales
- **Distintas orientaciones**: vertical y horizontal
- **Distintos navegadores**: Safari, Chrome, Firefox, Edge
- **Distintos sistemas operativos**: iOS, Android, Windows, macOS
- **Distintos métodos de entrada**: táctil, mouse, teclado
- **Casos extremos**: pantallas muy pequeñas (320px), pantallas muy grandes (4K)
- **Conexiones lentas**: prueba con la red limitada

**Controles personalizados** (sliders, superficies de arrastre, tiras de control desplazables): un slider de antes/después puede pasar todas las verificaciones de ancho anteriores y aun así negarse a arrastrarse en iOS, así que ejercita cada uno de los que estén en el alcance en la misma ronda por lotes que las verificaciones anteriores:

- **Gesto principal**: tócalo y confirma que responde como se diseñó; luego arrástralo con el método de entrada objetivo; el arrastre debe completarse, no solo iniciarse
- **Desplazamiento sobre el control**: un deslizamiento a lo largo del eje de scroll de la página que cruce el control desplaza la página o el contenedor sin activarlo; un arrastre que empiece sobre el control a lo largo de su eje mueve el control, no la página. Ninguna de las dos fallas lanza un error, así que prueba ambas
- **Evidencia**: indica qué produjo la evidencia: un viewport emulado, entrada táctil sintetizada mediante una herramienta de navegador, qué motor la ejecutó (Chromium no es Safari) o un dispositivo físico. Las capturas de pantalla y los viewports redimensionados verifican el layout, nunca un gesto. Nombra lo que quedó sin probar y continúa; el hardware inalcanzable es una brecha que se reporta, no un bloqueo

Cuando la adaptación se sienta nativa en cada contexto, pasa a `/impeccable polish` para la pasada final.

---

## Material de referencia

Las secciones siguientes antes eran `responsive-design.md` y ahora viven en línea para que el flujo de adaptación tenga su referencia responsiva profunda en un solo lugar.

### Diseño responsivo

#### Mobile-first: hazlo bien

Parte de estilos base para móvil y usa consultas `min-width` para sumar complejidad. El enfoque desktop-first (`max-width`) hace que el móvil cargue primero estilos innecesarios.

#### Breakpoints: guiados por el contenido

No persigas tamaños de dispositivos; deja que el contenido te diga dónde cortar. Empieza angosto, estira hasta que el diseño se rompa y agrega el breakpoint ahí. Normalmente bastan tres breakpoints (640, 768, 1024px). Usa `clamp()` para valores fluidos sin breakpoints.

#### Detecta el método de entrada, no solo el tamaño de pantalla

**El tamaño de pantalla no te dice el método de entrada.** Hay laptops con pantalla táctil y tablets con teclado. Usa las consultas de pointer y hover:

```css
/* Puntero fino (mouse, trackpad) */
@media (pointer: fine) {
  .button { padding: 8px 16px; }
}

/* Puntero grueso (táctil, stylus) */
@media (pointer: coarse) {
  .button { padding: 12px 20px; }  /* Área táctil más grande */
}

/* El dispositivo admite hover */
@media (hover: hover) {
  .card:hover { transform: translateY(-2px); }
}

/* El dispositivo no admite hover (táctil) */
@media (hover: none) {
  .card { /* Sin estado hover: usa active en su lugar */ }
}
```

**Crítico**: no dependas del hover para la funcionalidad. Los usuarios táctiles no pueden hacer hover.

#### Áreas seguras: maneja el notch

Los teléfonos modernos tienen notch, esquinas redondeadas e indicadores de inicio. Usa `env()`:

```css
body {
  padding-top: env(safe-area-inset-top);
  padding-bottom: env(safe-area-inset-bottom);
  padding-left: env(safe-area-inset-left);
  padding-right: env(safe-area-inset-right);
}

/* Con valor de respaldo */
.footer {
  padding-bottom: max(1rem, env(safe-area-inset-bottom));
}
```

**Activa viewport-fit** en tu etiqueta meta:
```html
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
```

#### Imágenes responsivas: hazlo bien

##### srcset con descriptores de ancho

```html
<img
  src="hero-800.jpg"
  srcset="
    hero-400.jpg 400w,
    hero-800.jpg 800w,
    hero-1200.jpg 1200w
  "
  sizes="(max-width: 768px) 100vw, 50vw"
  alt="Imagen principal"
>
```

**Cómo funciona**:
- `srcset` enumera las imágenes disponibles con sus anchos reales (descriptores `w`)
- `sizes` le dice al navegador qué ancho tendrá la imagen al mostrarse
- El navegador elige el mejor archivo según el ancho del viewport Y la densidad de píxeles del dispositivo

##### Elemento picture para dirección de arte

Cuando necesitas recortes/composiciones distintos (no solo resoluciones):

```html
<picture>
  <source media="(min-width: 768px)" srcset="wide.jpg">
  <source media="(max-width: 767px)" srcset="tall.jpg">
  <img src="fallback.jpg" alt="...">
</picture>
```

#### Patrones de adaptación de layout

**Navegación**: tres etapas: hamburguesa + cajón en móvil, horizontal compacta en tablet y completa con etiquetas en escritorio. **Tablas**: transfórmalas en tarjetas en móvil usando `display: block` y atributos `data-label`. **Divulgación progresiva**: usa `<details>/<summary>` para el contenido que puede colapsarse en móvil.

#### Pruebas: no confíes solo en DevTools

La emulación de dispositivos de DevTools es útil para el layout, pero no capta:

- Las interacciones táctiles reales
- Las restricciones reales de CPU/memoria
- Los patrones de latencia de red
- Las diferencias de renderizado de fuentes
- El chrome del navegador y la aparición del teclado

**Prueba al menos en**: un iPhone real, un Android real y una tablet si corresponde. Los Android baratos revelan problemas de rendimiento que nunca verás en simuladores.

---

**Evita**: el diseño desktop-first. La detección de dispositivo en lugar de la detección de funcionalidades. Bases de código separadas para móvil/escritorio. Ignorar la tablet y la orientación horizontal. Suponer que todos los dispositivos móviles son potentes.
