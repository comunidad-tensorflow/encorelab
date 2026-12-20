<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
Ejecuta verificaciones sistemáticas de calidad **técnica** y genera un informe completo. No corrijas los problemas; documéntalos para que otros comandos los atiendan.

Esta es una auditoría a nivel de código, no una crítica de diseño. Revisa lo que es medible y verificable en la implementación.

**Solo web.** Las plataformas nativas (`ios` / `android` / `adaptive`) se enrutan a [audit.native.md](audit.native.md); si el proyecto es nativo, cambia a ese archivo ahora.

## Escaneo diagnóstico

Ejecuta verificaciones exhaustivas en 5 dimensiones. Puntúa cada dimensión de 0 a 4 con los criterios de abajo.

### 1. Accesibilidad (A11y)

**Revisa**:
- **Problemas de contraste**: relaciones de contraste de texto < 4.5:1 (o 7:1 para AAA)
- **Sensibilidad al movimiento**: `prefers-reduced-motion` necesita una alternativa intencional que preserve el cambio de estado y la jerarquía; marca un corte global de `0.01ms` que destruye retroalimentación útil, destellos por encima del umbral y movimiento que bloquea el foco, la lectura o la finalización de la tarea
- **ARIA faltante**: elementos interactivos sin roles, etiquetas o estados adecuados
- **Navegación por teclado**: indicadores de foco ausentes, orden de tabulación ilógico, trampas de teclado
- **HTML semántico**: jerarquía de encabezados incorrecta, landmarks ausentes, divs en lugar de botones
- **Texto alternativo**: descripciones de imagen ausentes o deficientes
- **Problemas de formularios**: inputs sin etiquetas, mensajes de error pobres, indicadores de obligatoriedad ausentes

**Puntaje 0-4**: 0=Inaccesible (incumple WCAG A), 1=Brechas mayores (pocas etiquetas ARIA, sin navegación por teclado), 2=Parcial (algo de esfuerzo en a11y, brechas significativas), 3=Bueno (WCAG AA mayormente cumplido, brechas menores), 4=Excelente (WCAG AA plenamente cumplido, se acerca a AAA)

### 2. Rendimiento

**Revisa**:
- **Layout thrashing**: lectura/escritura de propiedades de layout en bucles
- **Animaciones costosas**: animación casual de propiedades de layout, efectos de blur/filter/sombra sin límites o efectos que pierden cuadros de forma visible
- **Optimización ausente**: imágenes sin carga diferida, assets sin optimizar
- **Abuso de will-change**: `will-change` aplicado de forma amplia o dejado activo en reposo (es una pista dirigida para animaciones costosas conocidas, no un requisito de base)
- **Tamaño del bundle**: imports innecesarios, dependencias sin usar
- **Rendimiento de render**: re-renders innecesarios, memoización ausente

**Puntaje 0-4**: 0=Problemas graves (layout thrash, todo sin optimizar), 1=Problemas mayores (sin carga diferida, animaciones costosas), 2=Parcial (algo de optimización, quedan brechas), 3=Bueno (mayormente optimizado, posibles mejoras menores), 4=Excelente (rápido, liviano, bien optimizado)

### 3. Theming

**Revisa**:
- **Colores hardcodeados**: colores que no usan design tokens
- **Modo oscuro roto**: variantes de modo oscuro ausentes, mal contraste en el tema oscuro
- **Tokens inconsistentes**: uso de tokens equivocados, mezcla de tipos de token
- **Problemas al cambiar de tema**: valores que no se actualizan al cambiar el tema

**Puntaje 0-4**: 0=Sin theming (todo hardcodeado), 1=Tokens mínimos (mayormente hardcodeado), 2=Parcial (los tokens existen pero se usan de forma inconsistente), 3=Bueno (se usan tokens, valores hardcodeados menores), 4=Excelente (sistema de tokens completo, el modo oscuro funciona a la perfección)

### 4. Diseño responsivo

**Revisa**:
- **Anchos fijos**: anchos hardcodeados que se rompen en móvil
- **Áreas táctiles**: elementos interactivos < 44x44px
- **Interacción táctil rota**: sliders personalizados, superficies de arrastre y tiras de control desplazables cuyo gesto principal falla al tacto, que se tragan el scroll de la página o pierden el arrastre frente a este, o que quedan atascados tras un gesto interrumpido. Indicios en el código: handlers solo de mouse, ausencia de `touch-action` en una superficie de arrastre con pointer events, estado de arrastre que nada limpia al cancelar, captura perdida o blur. Ejercita el gesto cuando una herramienta de navegador pueda sintetizar toques (un viewport renderizado prueba el layout, no el gesto); luego indica qué produjo la evidencia (viewport emulado, toque sintetizado, qué motor, dispositivo físico) y qué quedó sin probar
- **Scroll horizontal**: desbordamiento de contenido en viewports angostos
- **Escalado de texto**: layouts que se rompen al aumentar el tamaño del texto
- **Breakpoints ausentes**: sin variantes para móvil/tablet

**Puntaje 0-4**: 0=Solo escritorio (se rompe en móvil), 1=Problemas mayores (algunos breakpoints, muchas fallas), 2=Parcial (funciona en móvil, aristas sin pulir), 3=Bueno (responsivo, problemas menores de áreas táctiles o desbordamiento), 4=Excelente (fluido, todos los viewports, áreas táctiles correctas, los gestos funcionan al tacto)

### 5. Integridad de la implementación (CRÍTICO)

Ejecuta el detector incluido y verifica cada hallazgo en contexto. Busca atajos de implementación repetidos, deriva del sistema de diseño, contenido engañoso o decorativo y estructuras intercambiables con las de un producto sin relación. Mantén separados los hallazgos deterministas del juicio visual y señala los falsos positivos.

**Apps de escritorio** (Electron, NW.js, CEF, WebView2): lanza la app con un puerto local de DevTools (`--remote-debugging-port=9222`, o `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9222` para WebView2; mantenlo en 127.0.0.1, nunca expuesto), siembra el estado que vas a auditar, deja la ventana en pantalla (una oculta omite las lecturas de contraste por píxeles) y luego ejecuta `.claude/skills/impeccable/scripts/impeccable detect --cdp 9222 --target <parte de la URL o del título de la página> --json`. Devuelve el mismo JSON que un escaneo de URL y deja la ventana como la encontró. Toma las capturas de pantalla con las herramientas CDP del harness y deja también la ventana como la encontraste. Tauri en macOS (WKWebView) y en Linux (WebKitGTK) no exponen CDP: escanea el código fuente y di que la verificación renderizada no se ejecutó.

**Puntaje 0-4**: 0=deriva sistémica, 1=fallas mayores repetidas, 2=varios problemas verificados, 3=problemas menores aislados, 4=coherente e intencional

## Genera el informe

### Puntaje de salud de la auditoría

| # | Dimensión | Puntaje | Hallazgo clave |
|---|-----------|-------|-------------|
| 1 | Accesibilidad | ? | [el problema de a11y más crítico o "--"] |
| 2 | Rendimiento | ? | |
| 3 | Theming | ? | |
| 4 | Diseño responsivo | ? | |
| 5 | Integridad de la implementación | ? | |
| **Total** | | **??/20** | **[Banda de calificación]** |

**Bandas de calificación**: 18-20 Excelente (pulido menor), 14-17 Bueno (atender las dimensiones débiles), 10-13 Aceptable (se necesita trabajo significativo), 6-9 Deficiente (reforma mayor), 0-5 Crítico (problemas fundamentales)

### Veredicto de integridad de la implementación
**Empieza aquí.** Aprobado/reprobado: ¿la implementación expresa un sistema coherente y específico del producto? Cita evidencia verificada y hallazgos del detector.

### Resumen ejecutivo
- Puntaje de salud de la auditoría: **??/20** ([banda de calificación])
- Total de problemas encontrados (conteo por severidad: P0/P1/P2/P3)
- Los 3-5 problemas críticos principales
- Próximos pasos recomendados

### Hallazgos detallados por severidad

Etiqueta cada problema con una **severidad P0-P3**:
- **P0 Bloqueante**: impide completar la tarea. Corrígelo de inmediato
- **P1 Mayor**: dificultad significativa o violación de WCAG AA. Corrígelo antes del lanzamiento
- **P2 Menor**: molestia, existe un workaround. Corrígelo en la siguiente pasada
- **P3 Pulido**: conviene corregirlo, sin impacto real en el usuario. Corrígelo si hay tiempo

Para cada problema, documenta:
- **[P?] Nombre del problema**
- **Ubicación**: componente, archivo, línea
- **Categoría**: Accesibilidad / Rendimiento / Theming / Responsivo / Integridad de la implementación
- **Impacto**: cómo afecta a los usuarios
- **WCAG/Estándar**: qué estándar incumple (si aplica)
- **Recomendación**: cómo corregirlo
- **Comando sugerido**: qué comando usar (prefiere: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset)

### Patrones y problemas sistémicos

Identifica los problemas recurrentes que indican brechas sistémicas y no errores aislados:
- "Hay colores hardcodeados en más de 15 componentes; deberían usar design tokens"
- "Las áreas táctiles son sistemáticamente demasiado pequeñas (<44px) en toda la experiencia móvil"

### Hallazgos positivos

Anota lo que funciona bien: buenas prácticas que conviene mantener y replicar.

## Acciones recomendadas

Enumera los comandos recomendados en orden de prioridad (primero P0, luego P1, luego P2):

1. **[P?] `/command-name`**: descripción breve (contexto específico de los hallazgos de la auditoría)
2. **[P?] `/command-name`**: descripción breve (contexto específico)

**Reglas**: recomienda únicamente comandos de esta lista: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset. Asigna cada hallazgo al comando más adecuado. Termina con `/impeccable polish` como paso final si se recomendó alguna corrección.

Tras presentar el resumen, dile al usuario:

> Puedes pedirme que los ejecute uno por uno, todos a la vez o en el orden que prefieras.
>
> Vuelve a ejecutar `/impeccable audit` después de las correcciones para ver cómo mejora tu puntaje.

Mantén pocos P3: una larga cola de problemas menores entierra los que importan.

**Evita**:
- Reportar problemas sin explicar su impacto (¿por qué importa?)
- Dar recomendaciones genéricas (sé específico y accionable)
- Omitir los hallazgos positivos (celebra lo que funciona)
- Olvidar priorizar (no todo puede ser P0)
- Reportar falsos positivos sin verificarlos
