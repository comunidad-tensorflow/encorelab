<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Plataforma Android

Para apps nativas de Android: Jetpack Compose, Android Views, React Native, Expo, Flutter que se publican en hardware Android.

En nativo, el modo del visitante reduce lo que la expresión puede sobrescribir. Material Design 3 gobierna la estructura, la navegación y la interacción en todos los modos; la marca se expresa a través del theming de Material (roles de color, escala tipográfica, forma, movimiento). Una app multiplataforma que usa Material en todas partes y que además se publica en iPhone sigue debiéndole a iOS las garantías del sistema en ese hardware: safe-area insets, Reduce Motion, gesto de retroceso desde el borde.

## La prueba del slop en Android

¿Confiaría en esta app un usuario experto de Android, o tropezaría con componentes fuera de especificación? La señal más común es una app de iOS con piel de Android: una navegación solo inferior copiada del iPhone, una flecha de retroceso que ignora el gesto Back del sistema, switches y diálogos con forma de Cupertino. Material 3 es el reglamento; sigue sus componentes y aplica la marca a través de él.

## Layout y estructura

- **Navegación Material, adecuada al tamaño.** Navigation bar (inferior, 3–5 destinos) en ancho compacto; navigation rail o drawer en ancho expandido. Nunca publiques sin cambios la barra inferior del teléfono en una tablet.
- **El Back del sistema siempre funciona.** Respeta el gesto Back predictivo y el botón Back; nunca atrapes al usuario ni secuestres el gesto.
- **Edge-to-edge con window insets.** Aplica los insets de la barra de estado, la barra de navegación, el display cutout y el IME para que el contenido nunca quede oculto tras las barras del sistema o el teclado.
- **Top app bar para el contexto de la pantalla**; combínala con un FAB cuando la pantalla tenga una única acción primaria.

## Áreas táctiles

- **48×48 dp como mínimo** para cada área táctil, con al menos 8 dp entre ellas.

## Tipografía

- **Escala tipográfica de Material.** Roles Display, Headline, Title, Body, Label (large/medium/small cada uno). Asigna el texto a roles; nunca elijas tamaños a mano por pantalla.
- **Roboto es la tipografía del sistema**; incorpora una tipografía de marca a través de la escala tipográfica, manteniendo el cuerpo, las etiquetas y los controles legibles y consistentes.
- **Unidades sp, nunca px fijos**, para que el texto siga el ajuste de tamaño de fuente del sistema.

## Color y theming

- **Roles de color de Material** (primary, on-primary, surface, surface-variant, secondary-container, outline, error). Los tokens de rol resuelven automáticamente las variantes claro/oscuro y de contraste; el hex crudo se rompe ahí.
- **Dynamic Color (Material You)** donde corresponda: deriva el esquema del fondo de pantalla del usuario en Android 12+, con un fallback estático.
- **El tema oscuro es un esquema de primera clase.** Diséñalo y pruébalo; nunca es una inversión rápida.
- **Elevación tonal.** Transmite la elevación mediante los niveles tonales estándar de superficie (más sombra cuando corresponda); sin drop shadows arbitrarias.

## Componentes y movimiento

- **Componentes Material.** Botones (filled / tonal / outlined / text), FAB, switches, chips, snackbars, bottom sheets, diálogos Material, navigation bar/rail/drawer. Nunca portes controles de iOS ni inventes equivalentes.
- **Un FAB, una acción primaria.** Nunca apiles FABs ni gastes uno en una tarea secundaria.
- **Snackbars para feedback transitorio** (accionables cuando sea útil, nunca un toast para eso); diálogos solo para decisiones que deban interrumpir.
- **Patrones de movimiento de Material.** Container transform, shared-axis, fade-through, con easing y duraciones estándar; respeta el ajuste de sistema Remove animations con un crossfade o un corte instantáneo.

## Verificar el build

- **Las capturas salen del emulador o de un dispositivo conectado, nunca de un navegador.** Compila e instala, luego captura con `adb exec-out screencap -p > <path>` (elige un dispositivo con `adb -s <serial>` cuando haya varios conectados). Captura cada clase de dispositivo a la que se publica la app, al menos un teléfono y, cuando las tablets sean objetivo, una tablet, y escribe los archivos donde el flujo de revisión los espera.
- **El tema oscuro y la escala de fuente forman parte de la pasada.** `adb shell cmd uimode night yes` cambia el tema; `adb shell settings put system font_scale 1.3` (restaura `1.0` después) detecta las etiquetas recortadas que un layout fijo esconde; con varios objetivos conectados, el `-s <serial>` de la captura también va en estos comandos.
- **Los emuladores dan amplitud; los gestos, las tasas de refresco y el rendimiento necesitan hardware.** Indica cuál produjo la evidencia.
