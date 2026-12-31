<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# Plataforma iOS

Para apps nativas de iOS / iPadOS: SwiftUI, UIKit, React Native, Expo, Flutter que se entregan en hardware de Apple.

En nativo, el modo del visitante acota lo que la expresión puede anular. La conformidad con las HIG gobierna la estructura, la navegación y la interacción en todos los modos; la marca se expresa a través de la capa que la plataforma deja abierta (tint, tipografía, movimiento, contenido).

## La prueba de basura en iOS

¿Confiaría un usuario experto de iPhone en esta app, o se detendría ante controles fuera de especificación? La señal es "portado desde un sitio web": barras de navegación reinventadas, gestos de retroceso personalizados, botones con forma web, affordances que dependen de hover. Usa por defecto los componentes de la plataforma; sepárate solo por una razón que el usuario te agradecería.

## Layout y estructura

- **Safe area.** Organiza el layout dentro de los insets del safe area. Ningún control bajo el notch, la Dynamic Island, el indicador de inicio ni las esquinas redondeadas.
- **Navegación del sistema.** Tab bar para 2–5 secciones de primer nivel (secciones, nunca acciones), pila de navegación para la jerarquía, sheet para tareas autocontenidas. Sin navegación global personalizada, sin metáforas mezcladas.
- **El retroceso por deslizamiento desde el borde sigue vivo.** El gesto de retroceso del borde izquierdo es memoria muscular; nunca lo desactives ni lo superpongas.
- **Large titles** en las pantallas de primer nivel, que se colapsan a inline al hacer scroll. Las pantallas de detalle profundo se quedan inline.

## Áreas táctiles

- **44×44 pt como mínimo** para cada control tocable, con espacio de respiro entre áreas adyacentes.

## Tipografía

- **Dynamic Type.** Usa los estilos de texto del sistema (Large Title hasta Caption) para que el texto siga el tamaño de lectura del usuario. Sin tamaños en puntos fijos en el código.
- **San Francisco lleva la UI.** El cuerpo, las etiquetas y los controles se quedan en SF Pro / SF Compact; una tipografía de marca puede aparecer en los momentos display.
- **Piso de 11 pt**; el Body es de 17 pt.

## Color y materiales

- **Colores semánticos del sistema** (label, secondaryLabel, systemBackground, separator, tint). Se adaptan automáticamente al Dark Mode y al contraste aumentado; el hex crudo se rompe ahí.
- **El Dark Mode es una apariencia de primera clase.** Diseña y prueba ambas.
- **Un solo color tint** dirige los elementos interactivos; la decoración no es su trabajo.
- **Materiales del sistema** para el desenfoque y la translucidez detrás de barras y sheets; nada de glassmorphism hecho a mano.

## Componentes y controles

- **Controles de la plataforma.** Switch, segmented control, stepper, pickers del sistema, action sheets, alertas, menús contextuales, swipe actions. Reinventarlos por sabor es la basura nativa más común.
- **SF Symbols** para la iconografía: alineados a la línea base, conscientes de Dynamic Type, con variantes de peso y escala. No mezcles un set de íconos web.
- **Modalidad deliberada.** Sheet para una subtarea enfocada y descartable, full-screen cover para la inmersión. Cancel/Done claros; respeta el swipe-to-dismiss salvo que la pérdida de datos exija una protección.
- **Listas agrupadas/inset** para contenido con forma de configuración; sin pilas de tarjetas a medida.

## Movimiento

- **Transiciones del sistema.** Push desliza, los sheets suben, el descarte invierte la entrada. Las transiciones personalizadas que pelean contra el modelo de navegación desorientan.
- **Respeta Reduce Motion.** Crossfade en lugar de parallax y deslizamientos grandes.

## Verificar la build

- **Las capturas vienen del Simulator, nunca de un navegador.** Compila y ejecuta, luego captura con `xcrun simctl io booted screenshot <path>` (con varios en ejecución, reemplaza `booted` por el UDID del objetivo de `xcrun simctl list devices booted`; los nombres de pantalla pueden colisionar, el UDID nunca). Captura cada clase de dispositivo a la que se entrega la app, al menos un iPhone y, cuando el iPad es objetivo, un iPad, y escribe los archivos donde el flujo de revisión los espera.
- **El Dark Mode y el Dynamic Type van en la pasada.** `xcrun simctl ui booted appearance dark` cambia la apariencia, reutilizando el UDID de la captura cuando hay varios arrancados; una verificación con un tamaño grande de Dynamic Type atrapa el truncamiento que un layout fijo esconde.
- **Los simuladores dan amplitud; la postura, los gestos y el rendimiento necesitan hardware.** Di cuál produjo la evidencia.
