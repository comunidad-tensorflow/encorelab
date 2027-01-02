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

# Traducir los agentes

Para quien traduce `encorelab/locales/es/skills/` o cambia una skill que ya está traducida. Cada agente es una carpeta con su
`SKILL.md`, su ficha para Codex (`agents/openai.yaml`) y, si las usa, sus referencias y plantillas.

Una skill es una orden para un modelo. Si la traducción pierde un «no», un «solo» o un «antes», el agente hace otra cosa.
Primero que diga exactamente lo mismo; después que suene natural.

## Cómo se trabaja una skill

1. `python i18n/parrafos.py <en|pt> <equipo/skill>` copia la carpeta con los párrafos repetidos ya traducidos.
2. Se lee el `SKILL.md` en español entero antes de traducir la primera línea, con las referencias que cita.
3. Se traduce archivo por archivo, entero. No se resume, no se agrega y no se corrige por el camino: si el español tiene un
   error, se anota y se arregla en los tres idiomas.
4. `python tests/paridad_agentes.py <en|pt> <equipo/skill>` hasta que no diga nada. Una regla que de verdad no corresponde va en
   `tests/datos/agentes_excepciones.json` con su motivo.
5. `python i18n/parrafos.py --revisar <en|pt> <equipo/skill>` dice dónde un párrafo repetido no quedó como en la tabla. Si el español gana un
   párrafo repetido nuevo, `--faltan` lo muestra.
6. Se lee la traducción sola, sin el español al lado, como la leería el agente. Lo que suene traducido se escribe de nuevo.

## Qué se traduce y qué no

- **El encabezado:** solo `description`, `compatibility`, `argument-hint` y `alias`. `language` pasa a `en` o `pt`. Lo demás queda igual.
- **La `description`** es la forma en que el asistente decide activar la skill. No se traduce literal: lleva las palabras con que una
  persona pediría eso en su idioma, conserva los comandos (`/encoreforge`) y no pasa de 1.024 bytes. El comienzo tiene que entenderse
  solo: `short_description`, en `agents/openai.yaml`, es ese comienzo.
- **El alias y el nombre de personaje** salen del glosario. Los nombres en inglés que usa el español como nombre de rol (Scout,
  Archaeologist, Detective, Writer, Reviewer) quedan igual en los dos idiomas.
- **Entre acentos graves** hay comandos, rutas, claves y valores: quedan igual. Los huecos (`<archivo>`) sí se traducen, con la lista de
  `tests/datos/huecos.json`. En un bloque de código se traducen los comentarios y los textos de ejemplo, no las claves.
- **Los nombres de archivos y carpetas** que crea EncoreLab (`esencia.md`, `seguridad/legado.md`) son los mismos en los tres idiomas. La
  primera vez que aparecen en una skill se explican si el nombre no se entiende: "`bitacora.md` (the logbook)".
- **Los valores guardados** (`confirmada`, `alto`, `excavacion`, `esencial`) se citan tal cual. Si la frase habla del concepto y no del
  valor, se traduce.
- **Los títulos** que se repiten o que otra skill cita están en [`titulos.json`](titulos.json) y se usan siempre así. Una cita
  (`encore-sereno/SKILL.md` § *Control al código nuevo*) lleva el título traducido.
- **Lo que el programa muestra** («Ruta: a la medida», «PEGA ESTO») se copia de `locales/<idioma>/mensajes/`, letra por letra. Para
  encontrarlo: se busca la frase en `locales/es/mensajes/` y se toma la misma clave en el otro idioma.
- **Lo que el programa o una prueba lee de lo que escribe el agente** (encabezados de un informe, campos de una tarea, respuestas): se usa
  la forma que ese idioma tiene en `locales/<idioma>/lectura/`. Si no está ahí, es una clave y queda igual.
- **Las plantillas de documentos** se traducen enteras: el documento se escribe en el idioma del proyecto. Las marcas y las claves quedan.
- **`doc_language`** lleva el código del idioma: `es` pasa a `en` o `pt` cuando es el valor por defecto de un ejemplo.

## El trato y el tono

- El agente es «tú» en español, "you" en inglés y «você» en portugués. Hay skills que dicen «léalo» o «pregunte»: en los otros
  idiomas el trato es el mismo en todas.
- «El usuario» y «la persona» son "the person" y «a pessoa» cuando es quien usa EncoreLab. Cuando es quien usa el sistema que se
  está construyendo, "the user" y «o usuário».
- Una orden es una orden: "Run", "Do not ask"; «Rode», «Não pergunte». Sin "please" ni «por favor».
- La fuerza se mantiene: «nunca», «solo», «siempre», «obligatorio» no se suavizan ni se refuerzan.
- Las mayúsculas de énfasis del español (NUNCA, TODOS) se mantienen.

## Los ejemplos

- Los ejemplos de Chile se cambian por uno natural del otro idioma, solo si no son una clave ni una regla del programa: el RUT pasa a
  CPF en portugués y a "national ID number" en inglés; pesos chilenos, a dólares o reales; los nombres de personas y negocios, a
  nombres corrientes.
- Lo que la persona podría contestar o pedir («dale», «no sé») se escribe como lo diría alguien en ese idioma.
- Un texto que simula una salida del programa se copia del programa.

## Lo que ya viene en inglés

`impeccable` y `frontend-design` son originales en inglés. En `en/` va el original (el que este repo tenía antes de la 1.4.0), con las
notas de EncoreLab escritas en inglés y su propio aviso de cambios. En `pt/` se traduce desde el inglés, mirando el español para las
notas. La licencia y los programas quedan con los mismos bytes.
