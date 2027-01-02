<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

Ejecuta verificaciones sistemáticas de calidad **técnica** en una app nativa (`ios` / `android` / `adaptive`) y genera un informe completo. No corrijas los problemas; documéntalos para que otros comandos los atiendan.

Esta es una auditoría a nivel de código, no una crítica de diseño. Audita desde el código fuente (SwiftUI / UIKit / Compose / React Native / Flutter); no se aplica ninguna herramienta de navegador ni `impeccable detect`. Puntúa contra la(s) referencia(s) de plataforma: [ios.md](ios.md) / [android.md](android.md), ambas para `adaptive`. Léelas antes de puntuar si Setup aún no lo hizo. El esqueleto del informe replica [audit.md](audit.md); mantén ambos sincronizados cuando lo cambies.

## Escaneo diagnóstico

Ejecuta verificaciones completas en 5 dimensiones. Puntúa cada dimensión de 0 a 4 con los criterios de abajo.

### 1. Accesibilidad (VoiceOver / TalkBack)

**Verifica**:
- **Etiquetas faltantes**: elementos interactivos sin etiquetas de accesibilidad, traits/roles ni anuncios de estado
- **Orden de lectura y de foco**: recorrido ilógico, controles inalcanzables, foco perdido al navegar
- **Escalado de texto**: tamaños de punto fijos que anulan Dynamic Type (iOS) o px en lugar de sp (Android); layouts que se recortan o se superponen en tamaños grandes
- **Áreas táctiles**: menores a 44 pt (iOS) / 48 dp (Android), o amontonadas sin espaciado
- **Reduce Motion ignorado**: parallax y deslizamientos grandes sin alternativa de crossfade
- **Contraste**: texto que no cumple el contraste en alguna apariencia, clara u oscura

**Puntaje 0-4**: 0=Lector de pantalla inutilizable, 1=Brechas graves (controles sin etiqueta, sin escalado), 2=Parcial (hay etiquetas, el orden o el escalado se rompen), 3=Bueno (brechas menores), 4=Excelente (etiquetado, ordenado, escala limpiamente, Reduce Motion respetado)

### 2. Rendimiento

**Verifica**:
- **Arranque lento**: trabajo pesado al iniciar antes del primer frame
- **Listas sin virtualizar**: contenido largo sin reciclaje de FlatList / LazyColumn / List
- **Jank en el hilo principal**: trabajo síncrono en rutas de scroll o gestos, frames perdidos a 60/120 Hz
- **Renderizado desperdiciado**: re-renders innecesarios (React Native) o recomposiciones (Compose); memoización/keys faltantes
- **Manejo de imágenes**: imágenes a tamaño completo decodificadas para miniaturas, sin caché
- **Peso de la app**: bundle de JS o binario inflado, dependencias sin usar

**Puntaje 0-4**: 0=Con jank en todas partes, 1=Problemas graves (listas sin virtualizar, arranque lento), 2=Parcial, 3=Bueno (posibles mejoras menores), 4=Excelente (arranque rápido, scroll fluido, liviano)

### 3. Apariencia y theming

**Verifica**:
- **Colores hardcodeados**: hex crudo en lugar de colores semánticos del sistema (iOS) / roles de color Material (Android) / design tokens
- **Apariencia oscura rota**: variantes oscuras faltantes, mal contraste en oscuro, inversiones rápidas
- **Dynamic Color** (Android 12+): sin esquema estático de fallback, o ignorado donde corresponde
- **Materiales fuera de plataforma**: materiales visuales hechos a mano donde se esperan los materiales del sistema o la elevación tonal

**Puntaje 0-4**: 0=Todo hardcodeado, 1=Tokens mínimos, 2=Parcial (existen tokens, usados de forma inconsistente), 3=Bueno (pocos valores hardcodeados), 4=Excelente (semántico en todo, ambas apariencias de primera clase)

### 4. Conformidad con la plataforma (CRÍTICO)

Puntúa contra la(s) referencia(s) de plataforma cargada(s), incluidas sus pruebas de slop. **Verifica**:
- **Gestos del sistema rotos**: gesto de retroceso desde el borde deshabilitado (iOS), Back predictivo secuestrado (Android)
- **Violaciones de insets**: contenido bajo el notch, la Dynamic Island, el indicador de inicio, la barra de estado o el teclado
- **Navegación fuera de plataforma**: navegación global personalizada, tab bars sobrecargadas, patrones de iOS en Android o viceversa
- **Controles con forma web**: botones estilo HTML, toggles personalizados, affordances que dependen del hover
- **Deriva de íconos**: sets de íconos mezclados en lugar de SF Symbols / Material Symbols
- **Deriva del sistema**: atajos repetidos o patrones decorativos que chocan con el producto, la plataforma o el sistema de diseño establecido

**Puntaje 0-4**: 0=Port web (nada nativo), 1=Violaciones graves (3-4 tipos), 2=Algunas (1-2 notorias), 3=Mayormente conforme (problemas sutiles), 4=Totalmente nativa (un usuario experto confía en cada pantalla)

### 5. Adaptabilidad

**Verifica**:
- **Layouts de teléfono estirados**: tablet/iPad que muestra una UI de teléfono ampliada en vez de usar size classes / window size classes
- **Rotura por orientación**: landscape recortado, ignorado o bloqueado sin razón
- **Manejo del teclado/IME**: inputs ocultos tras el teclado, sin ajuste de insets
- **Multitarea**: iPad Split View / multiventana de Android que rompe el layout
- **Plegables**: layouts que no tienen en cuenta la bisagra al cambiar de postura (Android)

**Puntaje 0-4**: 0=Un solo tamaño de pantalla, 1=Rotura grave (landscape o tablet rotos), 2=Parcial, 3=Bueno (edge cases menores), 4=Excelente (se adapta a tamaños, orientaciones y ventanas)

## Generar el informe

### Puntaje de salud de la auditoría

| # | Dimensión | Puntaje | Hallazgo clave |
|---|-----------|-------|-------------|
| 1 | Accesibilidad | ? | [problema más crítico o "--"] |
| 2 | Rendimiento | ? | |
| 3 | Apariencia y theming | ? | |
| 4 | Conformidad con la plataforma | ? | |
| 5 | Adaptabilidad | ? | |
| **Total** | | **??/20** | **[Banda de calificación]** |

**Bandas de calificación**: 18-20 Excelente (pulido menor), 14-17 Bueno (atender las dimensiones débiles), 10-13 Aceptable (se necesita trabajo significativo), 6-9 Deficiente (renovación mayor), 0-5 Crítico (problemas fundamentales)

### Veredicto de conformidad con la plataforma
**Empieza aquí.** Aprobado/reprobado: ¿se lee como una app nativa o como un sitio web portado? Lista las violaciones específicas. Sé brutalmente honesto.

### Resumen ejecutivo
- Puntaje de salud de la auditoría: **??/20** ([banda de calificación])
- Total de problemas encontrados (conteo por severidad: P0/P1/P2/P3)
- Los 3-5 problemas críticos principales
- Próximos pasos recomendados

### Hallazgos detallados por severidad

Etiqueta cada problema con una **severidad P0-P3**:
- **P0 Bloqueante**: Impide completar la tarea. Corregir de inmediato
- **P1 Mayor**: Dificultad significativa o violación de las guías de la plataforma. Corregir antes del lanzamiento
- **P2 Menor**: Molestia, existe un workaround. Corregir en la próxima pasada
- **P3 Pulido**: Conviene corregirlo, sin impacto real en el usuario. Corregir si hay tiempo

Para cada problema, documenta:
- **[P?] Nombre del problema**
- **Ubicación**: Pantalla, archivo, línea
- **Categoría**: Accesibilidad / Rendimiento / Theming / Conformidad / Adaptabilidad
- **Impacto**: Cómo afecta a los usuarios
- **Guía**: La regla de HIG / Material que viola (si aplica)
- **Recomendación**: Cómo corregirlo
- **Comando sugerido**: Qué comando usar (preferir: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset)

### Patrones y problemas sistémicos

Identifica los problemas recurrentes que indican brechas sistémicas en lugar de errores aislados:
- "Hay colores hardcodeados en más de 15 pantallas, deberían usar colores semánticos"
- "Las áreas táctiles son sistemáticamente menores a 44 pt en toda la tab bar y las filas de las listas"

### Hallazgos positivos

Anota lo que funciona bien: buenas prácticas por mantener y replicar.

## Acciones recomendadas

Lista los comandos recomendados en orden de prioridad (primero P0, luego P1, luego P2):

1. **[P?] `/command-name`**: Descripción breve (contexto específico de los hallazgos de la auditoría)
2. **[P?] `/command-name`**: Descripción breve (contexto específico)

**Reglas**: Recomienda solo comandos de esta lista: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset. Asigna los hallazgos al comando más apropiado. Termina con `/impeccable polish` como paso final si se recomendó alguna corrección.

Tras presentar el resumen, dile al usuario:

> Puedes pedirme que los ejecute uno por uno, todos a la vez o en el orden que prefieras.
>
> Vuelve a ejecutar `/impeccable audit` después de las correcciones para ver cómo mejora tu puntaje.

Mantén pocos P3: una cola larga de problemas menores entierra los que importan.

**Evita**:
- Reportar problemas sin explicar el impacto (¿por qué importa?)
- Dar recomendaciones genéricas (sé específico y accionable)
- Omitir los hallazgos positivos (celebra lo que funciona)
- Olvidar priorizar (no todo puede ser P0)
- Reportar falsos positivos sin verificarlos
