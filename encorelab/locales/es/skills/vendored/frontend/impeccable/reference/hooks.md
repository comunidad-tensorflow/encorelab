<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# /impeccable hooks

Gestiona el **hook detector de diseño** del proyecto actual.

El hook ejecuta el detector de diseño de impeccable en las ediciones directas de archivos relevantes para el diseño (`.tsx`, `.jsx`, `.html`, `.vue`, `.svelte`, `.astro`, `.css`, `.scss`, `.sass`, `.less`, `.ts`, `.js`). Claude Code, Codex y GitHub Copilot usan un hook post-tool-use y empujan un breve recordatorio del sistema al contexto del agente después de la edición; los hallazgos reciben un prompt de corrección, los problemas pendientes reciben un nuevo aviso, y los archivos de tipo UI limpios reciben un breve acuse salvo que el modo silencioso esté activo (`hook.quiet` en la config). Los archivos `.ts` y `.js` simples también se escanean, pero se mantienen en silencio a menos que el detector encuentre algo. Cursor usa `preToolUse` para bloquear las escrituras propuestas defectuosas antes de que se apliquen y se mantiene en silencio cuando permite una escritura limpia. Grok Build dispara el mismo escaneo PostToolUse para marcar los archivos tocados, y luego muestra los hallazgos en el `additionalContext` de Stop. No esperes un recordatorio por edición en Grok: Grok descarta esa salida stdout.

Las reglas del detector corren en dos niveles. El hook por edición muestra solo el nivel inmediato: problemas mecánicos e inequívocos que justifican interrumpir una edición, como imágenes rotas, contenido que se desborda, fallas de contraste y legibilidad, texto con degradado, sombras de resplandor y deriva del sistema de diseño. Todo lo demás (cadencia del texto, gusto en paleta y tipografía, ritmo del layout) se difiere a una pasada profunda en el evento de hook `Stop`, que ejecuta el conjunto completo de reglas sobre cada archivo de UI tocado en la sesión y muestra los hallazgos restantes una sola vez, deduplicados frente a lo que la pasada por edición ya reportó. Una sesión sin nada pendiente que reportar se detiene en silencio. Define `hook.perEditRules` como `"all"` en `.impeccable/config.json` para restaurar el conjunto completo de reglas en cada edición. La pasada profunda de Stop está conectada para Claude Code, Codex y Grok Build, que despachan un evento de hook `Stop` nativo. Cursor no tiene uno (su hook de stop no se despacha de forma consistente; el gate previo a la escritura lo cubre), y los eventos de tipo stop de GitHub Copilot no devuelven contexto al modelo, por lo que mantienen el detector completo en cada edición. Grok también dispara un Stop de solo observación con `reason: "shutdown"` después de `end_turn`; sáltalo, escanea solo `end_turn`.

Todo hook es una pasada mecánica. Los reflejos que ningún escáner detecta viven en [craft-floor.md](craft-floor.md), que la skill carga antes de editar UI, de modo que se aplican haya o no un hook conectado. Una sesión sin hook automático recibe una directiva `MANUAL_DETECTOR_REQUIRED` de `impeccable context` que pide una sola ejecución del detector al final.

Este comando activa o desactiva el hook **por proyecto** editando `.impeccable/config.json` (la config unificada de Impeccable; los ajustes de ejecución del hook viven bajo su clave `hook`, y las exclusiones compartidas del detector bajo `detector`). Las sobrescrituras por desarrollador, incluida la decisión de consentimiento de instalación (`hook.consent`) que registra la CLI, viven en el archivo `.impeccable/config.local.json`, ignorado por git. Define `hook.enabled: false` para apagar el hook, `hook.quiet: true` para silenciar los acuses de limpio/pendiente, o `hook.auditLog` con una ruta de archivo para un log NDJSON. Las variables de entorno heredadas `IMPECCABLE_HOOK_DISABLED`, `IMPECCABLE_HOOK_QUIET` e `IMPECCABLE_HOOK_LOG` se siguen respetando y, cuando están definidas, sobrescriben estos valores de config.

Declara las extensiones de plantillas del lado del servidor bajo **`detector.extensions`** cuando el proyecto use archivos Blade, Twig, ERB o Handlebars; de lo contrario el hook los omite porque están fuera de la lista de extensiones integrada. Una entrada por extensión, `{ "ext": ".blade.php", "engine": "html" }`. `engine` elige el analizador (`html` para plantillas de marcado, `text` para archivos tipo JS/TS/CSS) y por defecto es `html`. Se compara con el final del nombre de archivo, así que funcionan extensiones dobles como `.blade.php` y `.html.erb`. La config solo agrega extensiones; la lista integrada siempre se aplica.

Los escaneos manuales con `.claude/skills/impeccable/scripts/impeccable detect` usan por defecto la misma config de filtros del proyecto: `detector.ignoreRules`, `detector.ignoreFiles`, `detector.ignoreValues` y `detector.designSystem.enabled`. `hook.enabled` solo controla la ejecución automática del hook, no los escaneos manuales de la CLI. Usa `.claude/skills/impeccable/scripts/impeccable detect --no-config ...` para una ejecución cruda del detector que ignore la config y el contexto del proyecto. Usa `.claude/skills/impeccable/scripts/impeccable ignores ...` para el CRUD directo por CLI de las mismas exclusiones del detector.

Arneses soportados: Claude Code (`.claude/settings.local.json` para una instalación a nivel de proyecto; `~/.claude/settings.json` para una instalación a nivel de usuario; un hook de proyecto movido al `.claude/settings.json` compartido también se respeta donde esté), Codex (`.codex/hooks.json` en el proyecto), Cursor (`.cursor/hooks.json` en el proyecto), Grok Build (`.grok/hooks/impeccable.json` en el proyecto; requiere `/hooks-trust` o `--trust`) y GitHub Copilot (`.github/hooks/impeccable.json` en el proyecto, un archivo versionado compartido por el equipo que leen tanto la CLI de Copilot como el agente en la nube). Para la CLI de Copilot, los hooks a nivel de repo se disparan una vez que `.github/hooks/impeccable.json` se confirma en la rama por defecto del repositorio.

En **Cursor**, `preToolUse` revisa el contenido propuesto de escritura de Write/Edit/Shell y deniega solo cuando el detector real encuentra un problema. El mensaje de denegación es visible para el agente como el error de la herramienta, de modo que el agente pueda reconsiderar antes de que la escritura defectuosa se aplique.

Gemini instala hooks de sesión y de finalización en `.gemini/settings.json`, fusionados con los ajustes que ya hay allí (se toleran los comentarios; un archivo con comentarios se respalda en `settings.json.bak` antes de la reescritura, y un archivo que no es JSON válido se deja intacto). No instala un hook detector por edición. El hook `BeforeTool` solo reescribe los comandos de shell que ejecutan `build-phase`, y solo en macOS y Linux; en Windows (donde Gemini ejecuta los hooks a través de PowerShell) ningún id de sesión llega al shell, por lo que una compilación de comp no queda atada a la sesión y el recordatorio de finalización permanece en silencio.

## Enrutamiento

El primer argumento es la acción. Por defecto es `status`.

| Acción | Qué hace |
|---|---|
| `status` | Imprime el estado actual, las rutas de config compartida/local, las reglas / archivos / valores ignorados y la sobrescritura por entorno. |
| `on` | Define `enabled: true` en `.impeccable/config.json`, registra el consentimiento local del hook como aceptado e instala/repara los manifiestos de hook de los proveedores cuando la skill está instalada. |
| `off` | Define `enabled: false` en `.impeccable/config.json`. |
| `ignore-rule <id>` | Agrega `<id>` a `detector.ignoreRules`; para `overused-font`, requiere `--all-values`. Suprime la regla en todo el proyecto. |
| `ignore-file <glob>` | Agrega `<glob>` a `detector.ignoreFiles`. Suprime **todas** las reglas para los archivos que coincidan. |
| `ignore-value <id> <value> [--shared] [--reason "..."]` | Agrega una supresión de regla/valor al `.impeccable/config.json` compartido. |
| `ignore-value <id> <value> --local [--reason "..."]` | Agrega una supresión privada de regla/valor a `.impeccable/config.local.json`. |
| `ignore-value <id> "*" --file <glob> [--file <glob>...]` | Apaga una regla solo en los archivos que coincidan, dejándola activa en todo lo demás. Repite `--file`, o usa `--file=<glob>` / `--files=<glob>`. Un `"*"` solo, sin `--file`, se rechaza: usa `ignore-rule <id>` si de verdad quieres decir todo el proyecto. |
| `reset` | Elimina la config del proyecto, la caché de deduplicación y la cola pendiente de Cursor, y quita las entradas del hook de todos los manifiestos de proveedores que `on` instala, incluido el archivo de Copilot versionado (un `settings.json` compartido por el equipo que `on` nunca escribe jamás se toca). |

## Flujo

1. Resuelve la acción a partir del argumento del usuario. Si no se dio ninguna acción, usa `status` por defecto.
2. Invoca el script de administración y pasa la salida del usuario tal cual:

   ```bash
   .claude/skills/impeccable/scripts/impeccable hooks <action> [args...]
   ```

3. Si `<action>` es `off`, agrega una nota de una línea: "Listo. Las nuevas ediciones no activarán el hook de diseño en este proyecto hasta que ejecutes `/impeccable hooks on`."
4. Si `<action>` es `on`, agrega: "Listo. El hook de diseño se disparará después del próximo Edit/Write sobre un archivo de UI."
5. Si `<action>` es `ignore-value`, `ignore-file` o `ignore-rule`, solo imprime la salida del script. El alcance por defecto es el `.impeccable/config.json` compartido; agrega `--local` solo cuando el usuario pida explícitamente una excepción privada.
6. Si `<action>` es `status`, solo imprime la salida del script. No agregues comentarios a menos que el usuario haya hecho una pregunta de seguimiento.

## Triage de hallazgos

El hook nunca escribe la config de exclusiones por sí mismo; toda excepción pasa por `impeccable hooks`. Clasifica cada hallazgo en uno de tres desenlaces:

- **Problema real de diseño**: corrígelo. Nunca agregues una exclusión para saltarte una corrección ni para forzar el paso de una escritura bloqueada.
- **Falso positivo confiable o excepción autorizada**: persiste tú mismo la exclusión más estrecha y decláralo en tu respuesta. El criterio es una evidencia que puedas nombrar: una demo o fixture intencional, documentación de mal diseño, movimiento literal o propio del dominio (una pelota que rebota), o una decisión que el usuario ya confirmó. Pon esa evidencia en `--reason` como `"<quién decidió: evidencia>"`; escribe "usuario confirmó" solo cuando el usuario realmente lo hizo.
- **Dudoso**: deja el hallazgo en pie y pregúntale al usuario en una línea. Pregunta una sola vez; una pregunta de una línea cuesta menos que el hook disparándose en cada edición posterior.

El autoservicio termina en `ignore-value`. `ignore-file` e `ignore-rule` silencian demasiado como para agregarlos por tu propio criterio; pregúntale primero al usuario.

Prefiere la excepción más estrecha:

- Si la línea del hallazgo muestra un par `ignore-value <rule> <value>`, pásalo a `impeccable hooks ignore-value` con tu `--reason`. Esto escribe en el `.impeccable/config.json` compartido por defecto.
- Para hallazgos específicos de un valor como `overused-font` y `bounce-easing`, usa `ignore-value` con el valor específico. No uses `ignore-rule overused-font` para una fuente concreta.
- Si el hallazgo no tiene un comando específico de valor, como `side-tab`, limita esa única regla al archivo: `ignore-value <id> "*" --file <path>`. Ejecuta primero `.claude/skills/impeccable/scripts/impeccable detect <path>` para ver qué se dispara realmente allí.
- Recurre a `ignore-file <path>` solo cuando todo el archivo esté fuera del alcance de la revisión de diseño: un fixture, un artefacto generado, una demo deliberada de slop. Silencia permanentemente todas las reglas de ese archivo, incluidas las que aún no se han escrito. Una superficie de UI real con una regla ruidosa pide la exclusión de valor limitada al archivo de arriba.
- Usa `ignore-rule <id>` solo cuando el usuario pida suprimir esa regla completa en todo el proyecto. Para una supresión amplia de overused-font, usa `ignore-rule overused-font --all-values` solo cuando el usuario pida ignorar en general las fuentes sobreutilizadas.
- Prefiere por defecto las exclusiones de config (los comandos de arriba); mantienen las supresiones en un solo lugar revisable. Recurre a un comentario en línea solo cuando la dispensa deba viajar con un único archivo que sale del repo (un documento independiente generado/exportado, un HTML enviado por correo). El marcador soportado es `impeccable-disable <rule>` (archivo completo) o `impeccable-disable-line` / `impeccable-disable-next-line` (una línea), en cualquier sintaxis de comentario, con una razón opcional después de `:` o `--`. El detector lo respeta por defecto; `--no-inline-ignores` o `--no-config` lo omiten.

Ejemplo de excepción específica de un valor:

```bash
.claude/skills/impeccable/scripts/impeccable hooks ignore-value overused-font Inter --shared --reason "El usuario confirmó que Inter es intencional"
```

Ejemplo de excepción por autoservicio, con la evidencia nombrada:

```bash
.claude/skills/impeccable/scripts/impeccable hooks ignore-value bounce-easing bounce-ball --shared --reason "Agente: animación literal de pelota que rebota, el easing de rebote es el tema"
```

Ejemplo de excepción de fuente para toda la regla:

```bash
.claude/skills/impeccable/scripts/impeccable hooks ignore-rule overused-font --all-values --reason "El usuario pidió ignorar en general las fuentes sobreutilizadas"
```

Ejemplo de excepción de una regla en un archivo, para un archivo que sigue valiendo la pena
revisar en todo lo demás:

```bash
.claude/skills/impeccable/scripts/impeccable hooks ignore-value design-system-font-size "*" --file "src/overlay/widget.js" --reason "El widget inyectado construye su propia escala tipográfica; la rampa de DESIGN.md describe el sitio"
```

Ejemplo de excepción de archivo completo, para un archivo que está totalmente fuera de alcance:

```bash
.claude/skills/impeccable/scripts/impeccable hooks ignore-file "src/legacy/Card.tsx"
```

## Restricciones

- Nunca modifiques a mano `.impeccable/config.json` ni `.impeccable/config.local.json` desde este comando. Pasa siempre por `impeccable hooks` para que las escrituras se mantengan validadas y la forma del archivo consistente. Una excepción: `detector.extensions` no tiene acción de administración, así que cuando el usuario pida cubrir un stack de plantillas, edita directamente ese único campo en `.impeccable/config.json` y deja intacto el resto del archivo.
- No edites el launcher ni el binario detrás de `impeccable hook` y `impeccable hook-before-edit` desde este flujo. Son infraestructura de la skill.
- Cursor puede bloquear una escritura propuesta cuando el detector encuentra un problema real. Claude Code, Codex y GitHub Copilot no bloquean la edición; emiten en su lugar un recordatorio posterior a la edición. Desactivar detiene tanto el bloqueo como los recordatorios.
- El hook viene incluido con la skill Impeccable. Las instalaciones de proyecto usan `.claude/settings.local.json`, `.codex/hooks.json`, `.cursor/hooks.json`, `.github/hooks/impeccable.json` y `.gemini/settings.json`; una instalación de Claude a nivel de usuario usa `~/.claude/settings.json`. En Codex, el usuario debe aprobar el hook mediante `/hooks` la primera vez. En Cursor, confirma que los hooks estén habilitados en Settings -> Hooks. En GitHub Copilot, la CLI carga `.github/hooks/impeccable.json` una vez que se confirma en la rama por defecto del repositorio, y el agente en la nube lo lee directamente del repo.

## Modos de falla

- Si `.impeccable/config.json` o `.impeccable/config.local.json` es ilegible o está malformado, el hook ignora ese archivo y usa la config válida restante o los valores por defecto. `impeccable hooks status` mostrará los archivos malformados como ignorados.
- Si el usuario pide "desactivar el hook" globalmente, empieza con `/impeccable hooks off` (persistente para este proyecto; escribe `hook.enabled: false` en la config). La variable de entorno heredada `IMPECCABLE_HOOK_DISABLED=1` también funciona como una sobrescritura de una sola vez que sigue al shell.
