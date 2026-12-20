<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

> **Contexto adicional necesario**: plataformas/dispositivos objetivo y contextos de uso.

Adapta un diseño **nativo** existente (`ios` / `android` / `adaptive`) a un contexto distinto: otra clase de dispositivo, orientación, plataforma u origen. La trampa es tratar la adaptación como un escalado. El trabajo consiste en repensar la experiencia para el nuevo contexto, dentro de las convenciones de plataforma de [ios.md](ios.md) / [android.md](android.md); lee la referencia de la plataforma destino antes de planificar si el Setup aún no lo hizo.

## Evalúa el desafío de adaptación

1. **Contexto de origen**: ¿para qué se diseñó y qué supuestos hizo? (¿Solo teléfono? ¿Solo vertical? ¿Los modismos de una sola plataforma? ¿Un sitio web?)
2. **Contexto destino**: ¿qué clase de dispositivo (teléfono, tableta, plegable), orientación, plataforma y postura de uso (a una mano en movimiento vs a dos manos en reposo)?
3. **Qué se rompe**: ¿navegación que no encaja en el destino, layouts que se estiran en vez de reestructurarse, gestos o controles que allí no existen?

## Estrategias de adaptación

### Teléfono → Tableta (iPad / pantallas grandes)

- **Reestructura, no estires.** Una UI de teléfono ampliada en una tableta es el modo de falla. Usa size classes (iOS) / window size classes (Android) para cambiar la estructura.
- **La navegación cambia de forma**: la tab bar se mantiene o se convierte en sidebar en iPad; la navigation bar de Android se convierte en rail o drawer en anchos expandidos.
- **Aprovecha el ancho**: split view / master-detail (lista + detalle lado a lado), grillas de varias columnas, popovers donde los teléfonos usaban sheets.
- **El multitasking es un tamaño, no un caso límite**: Split View de iPad y multi-window de Android pueden darte una ventana del ancho de un teléfono en una tableta; un layout guiado por size classes maneja ambos sin esfuerzo.

### Orientación y plegables

- El modo horizontal reestructura (paneles lado a lado, controles reubicados); nunca recortes ni pongas letterbox. Bloquea la orientación solo cuando la tarea realmente lo exige.
- Plegables (Android): reacciona a la postura y a la bisagra mediante window size classes; prueba plegado, desplegado y en modo tabletop.

### Plataforma → plataforma (iOS ↔ Android)

Traduce los modismos; nunca los trasplantes:

| iOS | Android |
|---|---|
| Tab bar | Navigation bar / rail / drawer |
| Back con deslizamiento desde el borde, chevron de retroceso | Gesto Predictive Back / botón |
| Switch, segmented control, pickers del sistema | Material switch, chips, Material pickers |
| Action sheet | Bottom sheet / Material dialog |
| SF Symbols, SF Pro, Dynamic Type | Material Symbols, Roboto, escalado en sp |
| Colores semánticos del sistema, materials | Roles de color Material, elevación tonal |
| Transiciones push/sheet del sistema | Container transform, shared-axis, fade-through |

Reconstruye la navegación y los controles en el vocabulario del destino; traslada la capa expresiva de la marca (intención de la paleta, acento tipográfico, personalidad del movimiento) mediante el sistema de theming del destino.

### Web → nativo (portar un sitio web o una web app)

Reconforma, no refluyas. Reemplaza la navegación web por el modelo de la plataforma, los controles con forma de HTML por controles de la plataforma, las affordances de hover por otras pensadas primero para el tacto y la tipografía en px por Dynamic Type / sp. Luego somete el resultado a la referencia completa de la plataforma; la prueba de slop de allí es la vara de aceptación.

## Implementa y verifica

- Guía la estructura con **size classes / window size classes**, nunca con verificaciones del modelo de dispositivo.
- Respeta las safe areas y los window insets en cada nueva configuración (notch, bisagra, barra de estado, teclado).
- Prueba en simuladores para la amplitud, luego en hardware real para la verdad: al menos un teléfono y una tableta por plataforma entregada, en ambas orientaciones, con pantalla dividida donde se soporte.

Cuando la adaptación se sienta nativa en cada contexto, pasa a `/impeccable polish` para la pasada final.

**Evita**:
- Entregar un layout de teléfono estirado en una tableta
- Portar los controles o la navegación de una plataforma a la otra
- Ocultar funcionalidad central en dispositivos más pequeños (si importa, haz que funcione)
- Bloquear la orientación para esquivar un bug de layout
- Confiar solo en los simuladores (la postura, los gestos y el rendimiento necesitan hardware)
