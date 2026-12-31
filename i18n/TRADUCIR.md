# Traducir los textos del programa

Para quien traduce `encorelab/locales/es/mensajes/` y `plantillas/` a otro idioma, o cambia un texto que ya está
traducido. El español es el original: un texto cambia primero ahí y después en los demás.

## Antes de empezar

- Lee [`GLOSARIO.md`](GLOSARIO.md) entero. Manda sobre cualquier traducción: los nombres, el trato, las comillas, los
  números y las diez reglas de «Cómo suena EncoreLab».
- La sección 7 de [`INVENTARIO.md`](INVENTARIO.md) lista lo que nunca se traduce.

## Qué hay en cada carpeta

| Carpeta | Qué trae | Qué se hace |
|---|---|---|
| `mensajes/<módulo>.json` | Una clave y su texto | Se traduce el texto. La clave no se toca y el orden es el mismo |
| `plantillas/` | Textos largos: las reglas del asistente, los encargos de Los Fiscales, la plantilla de tareas | Se traducen con la misma estructura |
| `lectura/<módulo>.json` | Lo que el programa entiende al leer: sí, no, artículos, sinónimos | No es una traducción. La escribe quien conoce el código (ver `PROGRESO.md`) |

## Lo que una prueba revisa

`python3 -m pytest -q tests/test_traduccion18.py` corre sobre cada idioma que tenga carpeta. Revisa esto:

1. Los mismos archivos y las mismas claves, en el mismo orden.
2. Los datos `{así}` son los mismos. No se traducen ni cambian de nombre. Sí se pueden mover dentro de la frase.
3. Los espacios y saltos de línea del principio y del final quedan iguales, y el texto tiene las mismas líneas.
4. No se traducen las opciones (`--by`), los comandos (`encorelab decide add`, `/encoreloop`), los nombres de archivo
   (`state.json`, `bitacora.md`) ni las claves con guion bajo (`target_path`).
5. Los signos que son señal (🟢 ✓ → ·) quedan iguales y en la misma cantidad.
6. No hay raya larga.
7. Los textos `export.shim_cmd.*` van solo con letras sin tilde: Windows los lee con otra tabla de letras.
8. Cada plantilla conserva sus títulos, viñetas, pasos, tablas y bloques de código.

Si un caso de verdad necesita romper una de estas reglas, se anota en `tests/datos/traduccion_excepciones.json` con
su motivo.

## Lo que ninguna prueba ve

- **Valores que parecen palabras.** `alto`, `medio`, `bajo`, `pendiente`, `confirmada`, `esencial`, `detallado`, `paso`,
  `etapa`, `piloto`, `firme`, `ojimetro`, `cacho`, las fases (`excavacion`) y las rutas (`nuevo`, `rebuild`) son
  claves cuando van como valor de una opción o entre comillas invertidas. Ahí se citan tal cual y se explican:
  "`--impact alto` (high)". Cuando son la forma de hablarle a la persona («piloto automático»), se traducen con el
  glosario.
- **Lo que va entre comillas invertidas** es código o un nombre: queda igual. La excepción son los huecos de un
  ejemplo (`<archivo>`), que sí se traducen con la lista del glosario.
- **Un texto que cita un rótulo** («Tu respuesta», «PEGA ESTO», «Respuestas sin aplicar») lo escribe igual que el
  rótulo traducido. Están en «Rótulos que imprime el programa» del glosario.
- **Etiquetas que el programa mete dentro de otra frase.** Empiezan con un verbo en su forma base y se tienen que
  leer bien en minúscula y con mayúscula inicial.
- **Pedazos.** Un texto que empieza o termina con un espacio, o que es una palabra suelta, se pega a otro. Se traduce
  pensando en la frase completa. Para ver dónde va: `grep -rn "módulo.clave" encorelab/`.
- **Uno y varios.** Hay un texto por caso. Cada uno se traduce entero, no cambiando una letra del otro.
- **Ejemplos de lo que responde la persona** (sí, no, «no sé»): se pone lo que diría alguien en ese idioma. El
  programa entiende los tres.
- **Los avisos de `brief.json` sobre `target_path`** conservan esa clave escrita tal cual. Otro módulo la cambia por
  el nombre de la opción, así que la frase tiene que leerse bien con «la carpeta de la nueva versión» en su lugar.
- **Los encargos de Los Fiscales** (`fiscal*.md`) conservan `{scope_mark}` y las claves que el otro modelo devuelve:
  `supported`, `partial`, `unsupported`, `unverifiable`, `alta`, `media`, `baja`, `S`, `M`, `L`, `ai`, `human`, `hybrid`.
- **La plantilla de tareas** (`odd.md`) usa los campos `claims:`, `acepta:`, `evidencia:`, `commit:`, `riesgo:` e
  `hipotesis:` tal cual. Son claves.
- **Las marcas ocultas** (`<!-- encorelab:… -->`) quedan iguales.
- **Los números de un ejemplo** siguen el formato del idioma, como dice el glosario.
- **Rótulos de columna.** El ancho se calcula solo, pero una tabla ancha se lee mal: un rótulo corto se traduce corto.

## Cómo trabajar un archivo grande

`assisted.json` tiene más de mil textos. Se traduce por partes de unas cien claves, en orden, y al final se juntan en
un solo archivo con las mismas claves. Después de cada archivo se corre la prueba.

Si una frase suena traducida, se escribe de nuevo. Lo que importa es que la persona la entienda a la primera.
