# Platform Detection

Heurísticas que usa `encore-screen-translator` para clasificar la plataforma de origen del legado a partir del contenido de `_encore_sdd/inventory.md` y del código fuente. Úsalas junto con `references/adapter-pairs.md` para elegir el adapter.

La escala de confianza aplicada por clasificación:

- 🟢 **FIRME**: está presente al menos una firma fuerte (header, namespace, marcador único).
- 🟡 **AL OJÍMETRO**: la extensión y el patrón general coinciden, pero no hay una firma única.
- 🔴 **CACHO**: artefacto de código fuente ausente; clasifica solo por el `inventory.md`.
- ⚠️ **AMBIGUO**: dos plataformas plausibles empatadas (ej.: ASP clásico vs ASP.NET WebForms en proyectos antiguos).

## Tabla de firmas

| Slug de origen | Extensión típica | Firma fuerte | Firma débil |
|---|---|---|---|
| `cobol-ansi-tui` | `.cob`, `.cbl`, `.cpy` | `PROCEDURE DIVISION.` + `DISPLAY`/`ACCEPT` + secuencias `\x1B[`, box-drawing Unicode (`╔ ╗ ┌ ┐`) | solo `PROCEDURE DIVISION` (sin ANSI = COBOL batch) |
| `cobol-screen-section` | `.cob`, `.cbl` | `SCREEN SECTION` + atributos `LINE`, `COLUMN`, `FOREGROUND-COLOR` | `SCREEN SECTION` sin detalles |
| `ncurses-c` | `.c`, `.h` | `#include <ncurses.h>` o `<curses.h>` + `WINDOW *`, `wprintw`, `mvwaddstr` | `printf` + `\033[` (TUI artesanal) |
| `delphi-vcl` | `.pas`, `.dfm`, `.dpr` | `unit `, `interface`, `TForm`, `TPanel`, `TButton` en `.dfm` | `.pas` puro sin `.dfm` (probable CLI) |
| `delphi-firemonkey` | `.pas`, `.fmx` | `TForm` en archivo `.fmx` (FireMonkey) | solo `.pas` |
| `vb6` | `.frm`, `.bas`, `.cls`, `.vbp` | `VERSION 5.00` en el header, `Begin VB.Form`, `Begin VB.CommandButton` | `.bas` puro (módulo sin UI) |
| `vbnet-winforms` | `.vb` + `Designer.vb` | `Inherits System.Windows.Forms.Form` | solo `Module ... Sub Main` (CLI) |
| `csharp-winforms` | `.cs`, `.designer.cs` | `using System.Windows.Forms;` + `partial class ... : Form` | solo `using System;` |
| `csharp-wpf` | `.xaml`, `.cs` | `xmlns="http://schemas.microsoft.com/winfx/..."` + `<Window>`, `<Grid>` | solo `.cs` sin `.xaml` |
| `win32-mfc` | `.cpp`, `.h`, `.rc` | `BEGIN_MESSAGE_MAP`, `CDialog`, `WinMain`, `IDD_*` en `.rc` | `WinMain` suelto |
| `win32-raw` | `.cpp`, `.h` | `WinMain` + `RegisterClass`, `CreateWindow`, mensajes `WM_*` | solo `WinMain` |
| `asp-classic` | `.asp`, `.inc` | `<%@ Language=VBScript %>` o `<%@ Language=JScript %>` + `Response.Write` | `.asp` sin `<%@` |
| `aspnet-webforms` | `.aspx`, `.aspx.cs`, `.aspx.vb` | `<%@ Page Language="C#"`, `runat="server"`, controles `<asp:` | solo `.aspx` simple |
| `jsp` | `.jsp`, `.jspf` | `<%@ page language="java" %>`, `<jsp:`, `<%! %>` | `.jsp` con solo HTML |
| `php-server-rendered` | `.php` | `<?php ... ?>` + HTML inline + `mysql_*` o `mysqli_*` | solo `.php` en la carpeta `api/` (probablemente API REST, no UI) |
| `html-legacy-jquery` | `.html`, `.htm`, `.js` | `jQuery`/`$.ajax` + form submits del lado del servidor, sin framework SPA | HTML estático (sin JS dinámico) |
| `android-xml-java` | `res/layout/*.xml`, `*.java` | `<LinearLayout>`/`<RelativeLayout>`/`<ConstraintLayout>` + `Activity extends`, `setContentView(R.layout...)` | solo Java sin `res/layout/` |
| `android-xml-kotlin` | `res/layout/*.xml`, `*.kt` | lo mismo de arriba + `Activity()` Kotlin + `setContentView(R.layout...)` | solo Kotlin sin `res/layout/` |
| `android-compose` | `*.kt` | `@Composable`, `setContent { ... }` | sin `setContent` |
| `ios-xib-objc` | `.xib`, `.m`, `.h`, `.storyboard` | `UIViewController` + `*.xib` o `*.storyboard` referenciados | solo `*.m` sin XIB |
| `ios-xib-swift` | `.xib`, `.swift`, `.storyboard` | `UIViewController` Swift + XIB/Storyboard | solo `*.swift` sin XIB |
| `ios-swiftui` | `*.swift` | `View` + `var body: some View`, ciclo de vida `App` | sin `var body` |
| `flutter` | `*.dart`, `pubspec.yaml` | `import 'package:flutter/material.dart'` + `StatelessWidget`/`StatefulWidget` | sin `material.dart` |
| `react-class` | `*.jsx`, `*.tsx` | `class ... extends React.Component` + `render()` | solo `*.tsx` (probablemente moderno) |
| `react-hooks` | `*.jsx`, `*.tsx` | `function ... ({...}) { return <...>; }` + `useState`, `useEffect` | (no es legado, es destino) |

## Indicadores adicionales

- **Estructura de directorios**:
  - `forms/`, `Forms/` → Delphi, VB6, .NET WinForms.
  - `views/`, `templates/` → MVC del lado del servidor (ASP, JSP, PHP).
  - `app/src/main/res/layout/` → Android.
  - `Storyboard.storyboard` o `*.xib` en la raíz → iOS legado.
  - `Pages/` en un proyecto Razor → ASP.NET.
- **Archivos de build**:
  - `*.dpr` (Delphi), `*.vbp` (VB6), `*.csproj` (.NET), `pom.xml`/`build.gradle` (Java/Android), `Podfile` (iOS), `pubspec.yaml` (Flutter).
- **Strings de versión en comentarios o headers**: VB6 marca `VERSION 5.00`; Delphi 7 marca `{$OBJECT}`; .NET con `<TargetFramework>net48</TargetFramework>` indica WinForms legado.

## Cuando dos plataformas empatan

- **ASP clásico vs ASP.NET WebForms**: archivos `.asp` sin `.aspx` → clásico. `.aspx` + `.asp` en el mismo proyecto → proyecto en migración, marcar ⚠️ AMBIGUO y preguntar.
- **VB6 vs VB.NET**: `.frm` + `.vbp` → VB6. `.vb` + `.designer.vb` + `.vbproj` → VB.NET WinForms.
- **Delphi VCL vs FireMonkey**: `.dfm` → VCL. `.fmx` → FireMonkey. Ambos en el proyecto → marcar ⚠️ AMBIGUO.
- **Android Java vs Kotlin**: `.java` + `.kt` en el mismo proyecto → proyecto en migración; clasificar por archivo individual.
- **iOS Storyboard vs XIB**: ambos soportados; tratar como una sola clase (`ios-xib-*`). La diferencia está en el detalle de la captura.

## Cuando nada coincide

Registra `EC-01` (plataforma de origen desconocida) y ofrece al usuario una plantilla "raw" donde describa la pantalla en prosa estructurada, con secciones obligatorias:

- Identidad.
- Layout en ASCII art o screenshot.
- Lista de campos / componentes.
- Mensajes / labels literales.
- Eventos y transiciones.
- Validaciones.

El agente entonces genera `target_screens.md` con `spec.kind: raw-prose` y marca en `screen_deviation_log.md` que la pantalla no pasó por el adapter.
