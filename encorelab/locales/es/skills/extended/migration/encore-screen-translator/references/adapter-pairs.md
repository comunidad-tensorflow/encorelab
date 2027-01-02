# Adapter Pairs

Mapa de pares origen→destino soportados en v1, con el modo recomendado por defecto y el formato canónico de spec a usar en `target_screens.md`. Los pares no listados devuelven `EC-01` y ofrecen una plantilla raw.

## Tabla maestra

| Origen | Destino | Modo recomendado | Adapter | Formato de spec |
|---|---|---|---|---|
| `cobol-ansi-tui` | `go-cli` | literal | `cobol_ansi__go_cli` | `ansi-byte-stream` |
| `cobol-ansi-tui` | `rust-cli` | literal | `cobol_ansi__rust_cli` | `ansi-byte-stream` |
| `cobol-ansi-tui` | `web-spa` | modernizado | `cobol_ansi__web_spa` | `component-tree` |
| `cobol-screen-section` | `go-cli` | literal | `cobol_screen__go_cli` | `ansi-byte-stream` |
| `ncurses-c` | `go-cli` | literal | `ncurses__go_cli` | `ansi-byte-stream` |
| `ncurses-c` | `rust-cli` | literal | `ncurses__rust_cli` | `ansi-byte-stream` |
| `delphi-vcl` | `web-spa` | modernizado | `delphi_vcl__web_spa` | `component-tree` |
| `delphi-vcl` | `tauri` | modernizado (con opción literal-ish) | `delphi_vcl__tauri` | `component-tree` |
| `delphi-vcl` | `electron` | modernizado | `delphi_vcl__electron` | `component-tree` |
| `delphi-firemonkey` | `flutter` | modernizado | `delphi_firemonkey__flutter` | `composable` |
| `vb6` | `web-spa` | modernizado | `vb6__web_spa` | `component-tree` |
| `vb6` | `tauri` | modernizado | `vb6__tauri` | `component-tree` |
| `vbnet-winforms` | `web-spa` | modernizado | `vbnet_winforms__web_spa` | `component-tree` |
| `csharp-winforms` | `web-spa` | modernizado | `csharp_winforms__web_spa` | `component-tree` |
| `csharp-wpf` | `web-spa` | modernizado | `csharp_wpf__web_spa` | `component-tree` |
| `win32-mfc` | `web-spa` | modernizado | `win32_mfc__web_spa` | `component-tree` |
| `win32-raw` | `web-spa` | modernizado | `win32_raw__web_spa` | `component-tree` |
| `asp-classic` | `web-spa` (React/Vue/Svelte) | modernizado | `asp_classic__spa` | `route-component` |
| `aspnet-webforms` | `web-spa` | modernizado | `aspnet_webforms__spa` | `route-component` |
| `jsp` | `web-spa` | modernizado | `jsp__spa` | `route-component` |
| `php-server-rendered` | `web-spa` | modernizado | `php__spa` | `route-component` |
| `html-legacy-jquery` | `web-spa` | modernizado | `html_legacy__spa` | `route-component` |
| `android-xml-java` | `flutter` | modernizado | `android_xml__flutter` | `composable` |
| `android-xml-java` | `compose` | modernizado (idioma cercano) | `android_xml__compose` | `composable` |
| `android-xml-kotlin` | `compose` | modernizado (idioma cercano) | `android_xml_kt__compose` | `composable` |
| `ios-xib-objc` | `flutter` | modernizado | `ios_xib_objc__flutter` | `composable` |
| `ios-xib-objc` | `swiftui` | modernizado (idioma cercano) | `ios_xib_objc__swiftui` | `composable` |
| `ios-xib-swift` | `swiftui` | modernizado (idioma cercano) | `ios_xib_swift__swiftui` | `composable` |

## Modos disponibles por par

Para cada par, en general se presentan tres modos al usuario, pero algunas combinaciones tienen el modo literal **inviable**. La tabla de abajo lo restringe.

| Par | ¿literal viable? | Por qué |
|---|---|---|
| `cobol-ansi-tui` → `go-cli` | sí | las terminales textuales respetan ANSI byte a byte |
| `cobol-ansi-tui` → `web-spa` | no | la terminal no tiene un equivalente literal en el DOM; rechaza el modo literal |
| `delphi-vcl` → `web-spa` | parcial | solo con screenshot del legado y aceptación explícita; el pixel-perfect es raro |
| `win32-mfc` → `web-spa` | no | rechaza el modo literal; recomienda modernizado |
| `android-xml-*` → `flutter` | parcial | solo con screenshots por densidad; el pixel-perfect depende de la fuente tipográfica |
| `android-xml-*` → `compose` | parcial | mismo idioma, más cercano, pero los widgets divergen |
| `ios-xib-*` → `swiftui` | parcial | misma plataforma, pero los constraints y el auto-layout divergen |

Cuando `literal` no es viable, el agente presenta solo modernizado e híbrido como opciones, y explica al usuario por qué se descartó literal.

## Formato de spec por kind

### `ansi-byte-stream` (terminales textuales)

Cada línea como un bloque `bytes` que contiene la secuencia literal, incluidos los escapes ANSI. Usar `\x1b[...m` para los colores. Las interpolaciones se declaran con `interpolations.<nombre>` por línea. Los inputs del usuario van en `spec.input_prompts`.

Implementación destino típica: una función por pantalla en `pkg/menu/screens.<ext>` que escribe en `io.Writer`.

### `component-tree` (desktop/web/mobile gráfico, modo modernizado)

Jerarquía de componentes nominales (`PageLayout`, `Form`, `FormField`, `Button`, ...). Tokens referenciados en `tokens: [...]`. Eventos en `submit_event`, `action`. Estados en `spec.states: [idle, loading, error, success]`. Mensajes por estado en `spec.state_messages`.

Implementación destino: framework libre (React, Vue, Svelte, SwiftUI, Compose, Tauri webview, etc.) salvo que `target_architecture.md` ya haya fijado un framework específico.

### `route-component` (web modernizado a partir de renderizado en servidor)

Incluye `spec.route` (URL canónica del destino) y `spec.layout` (layout padre). El body es un `component-tree`. `spec.api_changes` lista los cambios de contrato HTTP entre el legado y el destino (URL, método, content-type), referenciando deviations.

### `composable` (mobile cross-platform)

Bloque `spec.composable` con pseudocódigo declarativo en el idioma del destino (Flutter Dart, Compose Kotlin, SwiftUI Swift). Incluye `spec.viewmodel` cuando el destino separa la vista del estado.

### `raw-prose` (fallback EC-01)

Cuando el adapter no cubre el par. El contenido es prosa estructurada con secciones obligatorias (identidad, layout, campos, mensajes, eventos, validaciones). Cada pantalla en `raw-prose` debe tener una deviation registrada que señale que el codificador deberá interpretar la prosa.

## Entradas y estados especiales

Toda spec, en cualquier kind, puede incluir:

- `spec.normalize`: reglas aceptadas al comparar con el golden file (line endings, espacios al final, trim ANSI, etc.).
- `spec.interpolations`: puntos donde entran datos dinámicos del dominio (ej.: `{{titular}}`, `{{saldo}}`). Con tipos y restricciones (max_width, regex, lookup).
- `spec.transitions`: lista de eventos que llevan a otra pantalla.
- `spec.legacy_origin`: ruta `archivo:línea` o `archivo:parrafo` en el legado.
- `spec.deviations`: ids `DEV-XXX` que afectan la pantalla.

## Pares no cubiertos en v1

- Plataformas con renderizado personalizado (Canvas HTML5, OpenGL, juegos): devuelven `EC-01`.
- 3D, AR/VR: fuera de alcance (NG-07).
- Voz / conversacional: fuera de alcance.
- Plugins embebidos descontinuados (Crystal Reports, Flash, ActiveX): tratamiento en v2 (OQ-03).

Se pueden agregar pares nuevos como filas en esta tabla, junto con un adapter descriptivo (no código, es una heurística textual que el agente usa para generar la spec).
