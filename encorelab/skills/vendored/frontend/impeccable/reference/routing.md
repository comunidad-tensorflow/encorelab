<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# Guía de comandos

## Preguntas sobre el flujo de trabajo

Da consejo sin ejecutar comandos; el menú de abajo es solo para invocaciones sin argumentos. Consulta las referencias de comandos relevantes según haga falta para los prerrequisitos y el alcance. Enlaza a la [documentación](https://impeccable.style/docs/) para la guía más amplia del flujo de trabajo. Si el usuario además pide ejecución, sigue esa petición.

## Enrutamiento sin argumentos: el menú según el contexto

Lee esto cuando el usuario invoque `/impeccable` sin argumento. Está preguntando "¿qué debería hacer?". Haz que el menú dependa del contexto en lugar de ser estático.

La preparación ya ejecutó `impeccable context`. Si informó `NO_PRODUCT_MD`, el proyecto aún no tiene contexto capturado: encabeza el menú con `/impeccable init` como la primera recomendación (una línea con el porqué) y muestra igualmente el resto de abajo; no saltes en silencio a init. En caso contrario, ejecuta una vez `.claude/skills/impeccable/scripts/impeccable signals` y lee su JSON; luego encabeza con los **2-3 próximos comandos de mayor valor**, cada uno con una razón de una línea tomada de las señales, seguidos del menú completo (la tabla de Commands en SKILL.md, agrupada por categoría). **Nunca ejecutes un comando automáticamente; la recomendación es una sugerencia que el usuario confirma.**

Razona sobre las señales; no hay un puntaje al cual obedecer:

- `setup.hasDesign` falso mientras `setup.hasCode` es verdadero → `document` (captura el sistema visual).
- `critique.latest` es `null` → el proyecto nunca ha sido criticado; para un proyecto configurado con una superficie real, ofrecer `/impeccable critique <surface>` es una buena opción por defecto.
- `critique.latest` con un `score` bajo o `p0` / `p1` distintos de cero → `polish` (lee esa instantánea como su backlog y la cierra cuando está obsoleta o resuelta).
- `git.changedFiles` apuntando a una sola superficie → acota `audit` o `polish` a esos archivos específicamente, nombrándolos.
- `devServer.running` verdadero → `live` está disponible para iterar en el navegador, y `generate` para ejecuciones de variantes de un solo disparo sobre un elemento nombrado; si es falso, no encabeces con ninguno. **`live`, `generate` y el `impeccable detect` incluido son solo web.** Si `setup.platform` es `ios`, `android` o `adaptive`, no encabeces con ninguno de ellos; el overlay del navegador y el motor de reglas HTML no aplican al código de apps nativas.
- En caso contrario, agrupa por intención (construir algo nuevo / mejorar lo existente / iterar visualmente), adaptado a la superficie actual y a `setup.platform`.

**Si `scan.targets` no está vacío y `setup.platform` no es `ios`/`android`/`adaptive`, ejecuta una vez `.claude/skills/impeccable/scripts/impeccable detect --json <scan.targets unidos por espacios>`** (el detector incluido sobre archivos locales: sin red, sin npx; lee HTML/CSS, así que omítelo en proyectos nativos). `scan.via` te dice qué son: `git-changes` (los archivos de marcado/estilo de tu árbol modificado, el conjunto más relevante), `source-dir` (p. ej. `src`, `app`), `html` o `root`. Incorpora los resultados a tus recomendaciones: muchos hallazgos de calidad / contraste → `audit` o `polish`; una familia específica de slop → el comando correspondiente (texto con gradiente o eyebrows → `quieter` / `typeset`, paleta plana o gris → `colorize`, y así sucesivamente). Es una señal real y actual que supera a las conjeturas. Si detect falla o el árbol es grande y lento, omítelo y recomienda al usuario que ejecute `audit` por su cuenta; nunca bloquees la sugerencia por eso.

Limítate a 2-3 recomendaciones puntuales con el comando exacto que hay que escribir. El menú sigue siendo el respaldo; la recomendación es el titular.
