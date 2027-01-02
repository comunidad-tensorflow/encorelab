# Plan: EncoreLab en español, inglés y portugués de Brasil

Versión que lo publica: **1.8.0**. Este documento es el plan; todavía no hay nada programado. Qué se traduce y dónde está, en [`INVENTARIO.md`](INVENTARIO.md). Las palabras, en [`GLOSARIO.md`](GLOSARIO.md). En qué vamos, en [`PROGRESO.md`](PROGRESO.md).

## 1. En una página

- Un solo programa y tres carpetas de textos: `encorelab/locales/es`, `en` y `pt`, con la misma estructura.
- La primera pregunta de la instalación es el idioma. Quien no quiera preguntas lo da con `--lang`.
- En el proyecto y en el asistente se instala **solo** el idioma elegido. Se cambia con `encorelab lang pt`.
- El idioma queda guardado en el proyecto y en el computador. Con él se muestran los mensajes del programa, las instrucciones de los agentes (*skills*) y las reglas que sigue el asistente de IA, como Claude Code o Codex.
- Lo difícil no es traducir: el programa **lee** español además de escribirlo. Si se traduce sin preparar esa parte, se borran respuestas de la persona sin aviso. Son unos 60 puntos, listados en la sección 8 del inventario, cada uno con su remedio.
- Se hace en dos entregas, cada una como una propuesta de cambios en GitHub (*pull request*) que la persona aprueba. La primera prepara el programa. La segunda trae los agentes y los documentos traducidos, y publica la 1.8.0. Hasta entonces, quien instale ve EncoreLab en español, igual que hoy.

## 2. Carpetas

```
encorelab/
  idioma.py                  el motor: idioma activo, textos y carpeta de skills
  locales/
    es/
      mensajes/              un archivo por módulo: cli.json, assisted.json, routes.json…
      lectura/               lo que el programa entiende, un archivo por módulo: sí, no, «no sé», rótulos, artículos
      plantillas/            textos largos del programa: reglas del asistente, Los Fiscales, tareas…
      skills/                los 96 agentes y comandos, con sus referencias y plantillas
    en/                      lo mismo, con los mismos nombres de archivo
    pt/                      lo mismo, con los mismos nombres de archivo
docs/
  MANUAL.md, RUTAS.md…       español, donde están hoy
  en/MANUAL.md, RUTAS.md…    inglés, mismos nombres
  pt/MANUAL.md, RUTAS.md…    portugués, mismos nombres
README.md                    inglés
README.es.md
README.pt.md
```

Diferencias con la idea original, y por qué:

- **No hay carpeta `agentes/`.** En EncoreLab cada agente es una skill. Una segunda carpeta sería una copia.
- **`mensajes/` es una carpeta, no un archivo.** Son 2.282 textos: un archivo por módulo se revisa y se traduce mejor.
- **`plantillas/` guarda solo las del programa.** Las plantillas de los agentes viven dentro de cada skill, porque el asistente las busca ahí.
- **Cada idioma lleva la carpeta de skills completa,** también los archivos que no cambian (scripts, licencias, una lista de fuentes). El instalador no tiene que mezclar dos carpetas. El paquete pasa de 2,1 MB a unos 5,5 MB. Git guarda una sola vez los archivos iguales. Una prueba exige que sigan siendo idénticos.

El paquete que se baja de PyPI trae los tres idiomas; así `encorelab lang pt` funciona sin internet. Lo que se copia al proyecto y al asistente es solo el elegido.

## 3. El motor de idioma

`encorelab/idioma.py`, sin dependencias nuevas:

| Función | Qué hace |
|---|---|
| `texto("cli.listo", ruta=x)` | Devuelve el texto en el idioma activo, con sus datos. No se llama `t`: 26 funciones ya usan ese nombre para otra cosa |
| `plantilla("reglas", …)` | Lo mismo para los textos largos |
| `constantes(globals(), armar)` | Registra las constantes de texto de un módulo |
| `usar("pt")` | Fija el idioma del proceso y vuelve a poner esas constantes en ese idioma |
| `carpeta_skills(idioma=None)` | La carpeta de skills del idioma pedido o, si no se pide, del activo |
| `disponibles()` | Los idiomas publicados. Es una lista fija en el código: `es` en la primera entrega; `es`, `en` y `pt` al publicar la 1.8.0 |
| `en_todos("decisions.tu_respuesta")` | El mismo rótulo en los tres idiomas, para leer |

Reglas:

1. **El idioma se decide antes de armar los comandos.** `main` lee `--root` y `--lang` de lo que se escribió, fija el idioma y después construye la ayuda y las opciones. `--agents-root` queda vacío por defecto y se resuelve al final.
2. **Las constantes conservan su nombre.** Unos 700 textos se arman hoy al cargar el programa, antes de saber el idioma. Cada módulo los registra una vez y `usar()` los renueva. Así el código de adentro (601 usos) y las pruebas (99 constantes, 469 usos) siguen igual. Probado en una copia con `routes.py` y con 82 constantes de `assisted.py`: sus pruebas pasan sin tocarlas.
3. **Ninguna constante queda pegada al español.** Quien use una de otro módulo importa el módulo, no el nombre. Una prueba con un idioma falso revisa que todas cambien.
4. **En los archivos de mensajes solo hay textos,** con claves planas como `wants.entender`. Las tablas que mezclan claves y textos se arman en el código, para que nadie traduzca una clave por error.
5. **Los datos dentro de un texto llevan nombre** (`{ruta}`) y son los mismos en los tres idiomas. Se reemplazan de una sola pasada y solo los que el programa entrega: una llave suelta en un ejemplo no rompe nada.
6. **Si falta un texto, sale en español.** El programa nunca se cae por una traducción. La prueba de paridad es la que falla.
7. **El español solo cambia donde este plan lo dice.** Al cerrar el paso 1.3 se guarda una copia de todos los textos. Una prueba compara contra ella, con una lista corta de cambios aprobados, cada uno con su motivo. Se retira al publicar la 1.8.0.
8. **Un catálogo de agentes vacío es un error.** Hoy, si la carpeta de skills no existe, `update` entiende que todos los agentes fueron retirados y los borra del proyecto. Con una carpeta por idioma eso sería más fácil de provocar. `install` y `update` se detienen sin tocar nada.

Excepciones a «nada de texto en el código», con prueba:

- `hooks/check_policy.py`, el bloqueo que protege el código, se copia suelto al proyecto y corre sin el paquete. Lleva sus textos adentro, en los tres idiomas.
- `install.sh` e `install.ps1` corren antes de que exista el paquete. También los llevan adentro.
- Cuatro scripts de dos agentes corren solos, sin el paquete: llevan una tabla adentro.

## 4. De dónde sale el idioma

| Dónde se guarda | Qué manda |
|---|---|
| `.encorelab/state.json`, campo nuevo `lang` | El idioma del **proyecto** |
| `~/.encorelab/lang`, archivo nuevo de una sola línea | El idioma del **computador**: los comandos disponibles en todos los proyectos, y los proyectos nuevos |

El del computador es un archivo de texto con `en`, `es` o `pt`, para que los instaladores lo lean antes de que exista Python. No va en `global.json`: ese archivo es el registro de lo instalado y se rehace en cada actualización. Ahí solo se anota en qué idioma se copiaron los comandos.

Hay dos órdenes para decidir, de más a menos fuerte, y no se mezclan:

| | Computador (`setup` y su actualización automática) | Proyecto (todo lo demás) |
|---|---|---|
| 1 | `--lang` | El del proyecto, si ya está preparado |
| 2 | La variable `ENCORELAB_LANG` | `--lang` |
| 3 | El guardado en el computador | La variable `ENCORELAB_LANG` |
| 4 | La respuesta a la pregunta | El del computador |
| 5 | Español | La respuesta a la pregunta (solo `init`) |
| 6 | | Español |

- El computador nunca mira el proyecto. La actualización automática de los comandos usa siempre el idioma guardado, ni el del proyecto ni la variable.
- `init --lang` sobre un proyecto que está en otro idioma no lo cambia: lo dice y muestra `encorelab lang`. `setup --lang` sí cambia el computador.
- La respuesta a la pregunta de `init` se guarda en el proyecto y en el computador.
- El idioma del sistema operativo **solo sugiere** la opción de la pregunta. Nunca decide en silencio: dos personas del mismo equipo verían cosas distintas sin saber por qué.

Quien viene de la 1.7.0 o antes no pierde nada:

- **Un proyecto** sin el campo es español y no cambia solo.
- **Un computador** sin idioma guardado queda en español con `encorelab upgrade`, que muestra una línea con el comando para cambiarlo. Si se vuelve a correr el instalador, pregunta una vez y la opción marcada es Español: un Enter deja todo igual.

`chat_language` y `doc_language` ya existen y unas 75 skills los leen. Se mantienen: parten iguales al idioma elegido, salvo que se pasen con `--chat-language` o `--doc-language`.

## 5. Instalar

### La primera pregunta

```
Language / Idioma / Idioma:
  [1] English   [2] Español   [3] Português
  >
```

Es lo primero que aparece, antes de cualquier otro mensaje. Enter acepta la opción sugerida, que se muestra marcada.

| Cómo se instala | Quién pregunta | Sin preguntas |
|---|---|---|
| macOS y Linux, `curl … \| sh` | `install.sh`, leyendo de la terminal | `curl … \| sh -s -- --lang pt`, o `ENCORELAB_LANG=pt` |
| Windows, `irm … \| iex` | `install.ps1` | `$env:ENCORELAB_LANG = "pt"` |
| `pipx install encorelab` o `uv tool install encorelab` | `encorelab setup` | `encorelab setup --lang pt` |
| Un proyecto, `encorelab init` | `encorelab init`, solo si el computador no tiene idioma | `encorelab init --lang pt --yes` |

- **Si lo instala un programa y no una persona,** nunca pregunta ni se queda esperando. Eso cubre CI, una terminal que no es de verdad, y los asistentes que se pueden reconocer (`CLAUDECODE`, `GEMINI_CLI`). Tampoco preguntan `--yes` (nuevo en `setup`), `--json`, `--status` y `--uninstall`. El programa hoy no reconoce a Codex: por eso las skills que corren `setup` o `init` siempre pasan `--yes`.
- **Si el computador ya tiene idioma,** no vuelve a preguntar. Lo dice en una línea, con el comando para cambiarlo.
- **`--lang` responde solo el idioma.** Las otras preguntas de `init` se saltan con `--yes`, como hoy.
- Se aceptan `en`, `es`, `pt` y formas comunes como `pt-BR`, `es-CL`, `english` o `português`. Un idioma que no existe da un error que muestra los tres.

**Los instaladores se bajan de `main`, no de PyPI.** Si la pregunta entrara antes de publicar, alguien elegiría English y recibiría la 1.7.0 en español. Por eso:

- la pregunta se escribe y se prueba en la primera entrega, pero **apagada**; se enciende con un cambio de una línea cuando la 1.8.0 ya está en PyPI (paso 2.9). Mientras esté apagada, el instalador habla siempre español;
- el instalador le pasa el idioma al programa con la variable `ENCORELAB_LANG` y nunca con `--lang`: una versión anterior ignora la variable, y con la opción falla;
- si se pide una versión anterior con `ENCORELAB_VERSION`, no pregunta.

### Qué queda instalado

Solo el idioma elegido: las skills y comandos del asistente, las reglas en `CLAUDE.md` y `AGENTS.md`, y el registro de lo instalado, que anota el idioma. Hay dos excepciones, que llevan los tres idiomas adentro porque corren solas: el bloqueo y cuatro scripts.

Las reglas del asistente empiezan con una línea nueva: *EncoreLab siempre le responde a la persona en portugués, sin importar en qué idioma estén el código o los documentos*. La línea sale de `chat_language`, que parte igual al idioma elegido, y se rehace si ese campo cambia: así nunca hay dos órdenes contrarias. La misma regla sale en `encorelab resume`, que es lo que el agente lee al retomar.

`encorelab export --lang pt` exporta solo ese idioma y lo deja anotado adentro, para que el programa que viaja en el plugin hable igual que sus skills. Con los tres pesaría 17 MB en vez de 9.

### Los comandos del computador y los del proyecto

En Claude Code, el comando `/encorelab` del computador gana sobre el del proyecto. Si el computador está en inglés y el proyecto en portugués, el agente leería instrucciones en un idioma y mensajes en otro. Por eso `/encorelab`, `/encoreauto` y `/encoreidea` primero revisan el idioma del proyecto. Si es otro, leen la versión del proyecto con `encorelab agents show` y siguen esa. `encorelab doctor` distingue «otro idioma» de «otra versión».

## 6. Cambiar de idioma

| Comando | Qué hace |
|---|---|
| `encorelab lang` | Muestra el idioma del proyecto y el del computador, y cómo cambiarlos |
| `encorelab lang pt` | Cambia el proyecto donde estás y también el computador |
| `encorelab lang pt --project-only` | Cambia solo el proyecto |

Qué cambia: los mensajes, las skills instaladas, las reglas del asistente y los tres comandos del computador. El idioma en que te responde y el de los documentos nuevos (`chat_language` y `doc_language`) cambian solo si eran iguales al idioma anterior. Si habías elegido otro, se respeta y el comando lo dice.

Qué **no** cambia: los documentos que ya se escribieron. Quedan en su idioma y EncoreLab los sigue leyendo. El comando lo dice.

Una skill que la persona editó a mano no se pisa: se conserva y se avisa, igual que hoy al actualizar.

Si se corta a la mitad, repetir el comando lo termina. Primero se comprueba que el proyecto se puede actualizar: si es de una versión más nueva que el programa, no cambia nada y lo dice. Después se guarda el idioma y al final se copian los archivos. Si `state.json` se daña, el idioma se recupera del registro de lo instalado.

Si la variable `ENCORELAB_LANG` está puesta con otro idioma, el comando avisa y muestra cómo quitarla: si no, parecería que el cambio no hizo nada. `setup --uninstall` borra también el idioma guardado en el computador.

Con una ruta a la medida abierta, los textos que la ruta ya guardó (alias, resumen, encargo) siguen en el idioma anterior, y el comando lo dice. La próxima propuesta sale en el idioma nuevo. Rehacerlos pedía guardar un código por cada texto: se decidió lo más simple al ejecutar el paso 1.2.

### Las seis reglas para que nada se pierda

1. **Se escribe en un idioma y se leen los tres.** Los rótulos donde responde la persona («Tu respuesta», «Your answer», «Sua resposta») y las palabras con que contesta (sí, no, «no sé») se entienden siempre en los tres idiomas. Así, un archivo escrito en español se lee bien después de cambiar a portugués. Si un archivo tiene decisiones pero no se reconoce ningún rótulo, no se vuelve a escribir: se avisa.
2. **Las claves no se traducen.** Comandos, valores, campos, archivos y estados. La lista está en la sección 7 del inventario. Donde una persona o un agente escribiría naturalmente la palabra en su idioma (`accepts:`, `high`, `lacuna`), se acepta como sinónimo.
3. **Lo que el programa necesita recordar se guarda sin depender del idioma.** Hoy varios lugares deciden comparando una frase guardada antes. Pasan a guardar un código. Lo escrito por la 1.7.0 se sigue entendiendo.
4. **Cada idioma tiene sus propias reglas de gramática en un archivo aparte.** Artículos, contracciones, «y» y «o», y las palabras del objetivo, en `lectura/<módulo>.json`. El código es uno solo.
5. **Las citas calzan.** Si una skill le dice al agente «cuando veas *Ruta: a la medida*», ese texto debe existir en los mensajes del mismo idioma. Lo revisa una prueba, que hoy ya existe para el español.
6. **Cada frase se traduce completa,** una por caso (uno, varios), para que no suene armada por pedazos.

Las palabras que confirman o rechazan (regla 1) se unen en los tres idiomas porque la persona puede contestar en cualquiera. Las que deducen qué necesita (regla 4) no: ahí mezclar idiomas hace deducir mal, y no deducir solo cuesta una pregunta.

## 7. Traducir los agentes

El español es el original. Cada `SKILL.md` se traduce entero, archivo por archivo, y conserva:

1. los mismos archivos y los mismos 96 agentes;
2. el mismo encabezado, salvo `description`, `compatibility`, `argument-hint`, el alias y `language`;
3. los mismos comandos `encorelab …`, que deben existir de verdad;
4. las mismas rutas y códigos entre acentos graves. Los huecos sí se traducen, con una lista fija que la prueba conoce: `<archivo>` es `<file>` y `<arquivo>`; `ruta:línea` es `path:line` y `caminho:linha`;
5. las mismas marcas y símbolos;
6. la misma cantidad y nivel de títulos, tablas y bloques de código;
7. las citas a otras skills y a sus secciones, sin ninguna rota;
8. una `description` de 1.024 bytes o menos. Si la `short_description` española es su comienzo, la traducida también.

Las `description` son la forma en que el asistente decide activar una skill. No se traducen literal: llevan las palabras con que una persona pediría eso en su idioma.

Casos aparte:

- **El bloque repetido en 68 skills** se traduce una vez y se copia con un script.
- **`impeccable` y `frontend-design` en inglés** usan el texto original en inglés más las dos notas de EncoreLab. Se mantiene la licencia. El aviso de cambios se escribe de nuevo en cada idioma: en inglés no puede decir «traducido al español». `reference/document.md` tiene otros títulos en el original y va como excepción, con nombre, en la prueba de estructura.
- **Los ejemplos de Chile.** En los agentes, RUT pasa a CPF en portugués y a un identificador neutro en inglés. En el programa, la Ley 21.719 pasa a LGPD y a «your local data protection law», y el país que propone `init` es Chile en español, Brasil en portugués y ninguno en inglés.
- **Los scripts `.py`** son iguales en los tres idiomas. Cuatro muestran textos y llevan una tabla adentro.

El nombre de personaje de cada agente (El Sapo, El Sereno) también se traduce, en una sola tabla por idioma. El identificador (`encore-scout`) no. Los nombres propuestos están en el glosario y se aprueban antes de traducir los mensajes, porque el programa ya los usa.

## 8. Documentos y selector

- **Selector** en la primera línea de cada guía y de cada `README`: **EN** | **ES** | **PT**, como botones con enlace y el idioma actual marcado. Los enlaces son completos, porque PyPI no entiende los relativos.
- **`README.md` en inglés,** con enlaces a `README.es.md` y `README.pt.md`. Es lo que muestra PyPI. Conserva las anclas que usan las páginas ya publicadas.
- **Las guías en español no se mueven.** Las páginas de versiones anteriores en PyPI apuntan ahí y no se pueden corregir. El inglés y el portugués van en `docs/en/` y `docs/pt/` con los mismos nombres, así los enlaces entre guías son iguales.
- **Los dos textos de `examples/`** (`js-a-python/README.md` y `gilded-rose-e2e/RESULTADOS.md`) quedan donde están en español, con `X.en.md` y `X.pt.md` al lado. La demo `run_example.sh` habla en el idioma de `ENCORELAB_LANG`.
- **Lo que se ve fuera del repositorio** pasa a inglés, como el `README` principal: la descripción en PyPI, `CITATION.cff` y la imagen para compartir el enlace. Esa imagen la sube la persona en los ajustes de GitHub.
- **Los textos cortos de comunidad** (conducta, seguridad, contribuir, plantillas de GitHub) llevan los tres idiomas en el mismo archivo, porque GitHub los busca por su nombre.
- **`CHANGELOG.md`:** la historia queda en español. Desde la 1.8.0 cada versión trae los tres idiomas.
- **Orden:** las guías se traducen al final, porque citan lo que el programa muestra.

## 9. Pruebas

| Prueba | Qué falla si… |
|---|---|
| **Paridad de archivos** | un archivo existe en un idioma y no en otro |
| **Paridad de estructura** | cambia el encabezado, un comando, una ruta, una marca o la cantidad de títulos, tablas o bloques |
| **Paridad de mensajes** | falta un texto, o tiene otros datos entre llaves |
| **Español cuidado** | un texto en español cambió y no está en la lista de cambios aprobados |
| **Citas** | una skill o una guía cita algo que el programa no dice en ese idioma |
| **Ida y vuelta** | se pierde una respuesta escrita en un idioma y leída en otro, incluso cambiando a mitad de camino |
| **Vocabulario** | un sí, un no o un «no sé» se entiende mal. Cada idioma tiene su propia lista de frases reales |
| **Restos de español** | queda español visible en inglés o portugués, fuera de las claves |
| **Instalación real** | falla `setup`, `init`, `doctor`, `lang` o `export` con cada idioma, en macOS, Linux y Windows |
| **Enlaces** | un enlace o un ancla no lleva a nada, en ninguna guía |

**La suite en los tres idiomas.** La suite actual tiene 888 funciones y unas 555 comparan frases en español. Correrla tal cual en inglés no tiene sentido: fallaría por estar en inglés. Entonces:

- en español corre completa, sin cambiar lo que compara;
- en inglés y portugués corren las que no dependen del idioma, unas 300, más todas las pruebas nuevas de la tabla;
- una prueba nueva recorre en los tres idiomas una instalación, un ciclo y una ruta a la medida, y exige el mismo estado final.

El resultado se informa así, con sus números.

Las paridades son estrictas para los idiomas publicados e informativas para uno en preparación. Van dentro de `tests/`, así corren en los tres chequeos obligatorios de `main` (`test (3.9)`, `test (3.11)`, `test (3.13)`) y una falta de verdad detiene la fusión. En un trabajo nuevo de CI van solo las instalaciones por idioma y sistema.

## 10. Ejecución

### Tamaño

| | Primera entrega: el programa | Segunda entrega: las traducciones |
|---|---|---|
| Qué se toca | unas 21.000 a 26.000 líneas en unos 500 archivos; 372 solo cambian de carpeta | unos 770 archivos nuevos |
| Qué se escribe | código, unas 25.000 palabras de mensajes por idioma y las pruebas nuevas | unas 237.000 palabras en inglés y 325.000 en portugués |
| Qué exige revisión a mano | entre 9.000 y 12.000 líneas; las más delicadas, los 60 puntos donde el programa lee | todo, con lectura completa de cada idioma |
| Qué tipo de trabajo es | programar: el kernel, los instaladores y cómo se guardan los datos | escribir |

Los tamaños de la primera son una estimación a partir de dos módulos convertidos en una copia.

### Primera entrega: el programa

| Paso | Qué | Listo cuando |
|---|---|---|
| 1.1 | Glosario cerrado. Red de seguridad: guardar la salida actual en español y arreglar las 5 pruebas que dependen de la última versión del `CHANGELOG` | los nombres están aprobados, la suite pasa y hay una copia para comparar |
| 1.2 | Separar claves de textos: los puntos de la sección 8 del inventario, todo todavía en español | la suite pasa sin tocar lo que compara |
| 1.3 | Corregir las fallas del programa listadas en la sección 9 del inventario, y que un catálogo vacío sea un error | cada una con su prueba |
| 1.4 | El motor y los 2.282 textos a sus archivos; mover las skills a `locales/es/` | la salida en español es idéntica a la copia |
| 1.5 | Elegir y cambiar idioma: `setup`, `init`, `lang`, `export`, el bloqueo y los dos instaladores, con la pregunta apagada. Trabajo de CI que instala en los tres sistemas con la pregunta encendida | la pregunta es lo primero que sale en macOS, Linux y Windows; Enter, 1, 2 y 3 funcionan; sin terminal no se queda esperando; un idioma falso se instala y se cambia |
| 1.6 | Mensajes del programa e instaladores en inglés y portugués, con sus tablas de lectura | pasan ida y vuelta, vocabulario y paridad de mensajes, y cada frase que citan las skills en español tiene su texto en los otros dos |
| 1.7 | Revisión final completa | todo en verde en los tres sistemas |

Los mensajes del programa se traducen aquí y no en la segunda, porque la lectura y la gramática solo se pueden probar con los textos reales.

Va un commit por paso, y cada paso se revisa antes de empezar el siguiente. Así los 60 arreglos delicados no quedan escondidos entre miles de líneas movidas.

**Orden en que se ejecuta:** 1.1, 1.3, 1.4, 1.2, 1.5, 1.6 y 1.7. El paso 1.2 pasó después del 1.4 al empezar a programar: con los textos ya en sus archivos, cada punto donde el programa lee se puede probar con un idioma falso, y antes no. Los números de los pasos no cambian.

Al fusionarla nadie nota nada: solo el español está publicado y la pregunta de los instaladores sigue apagada.

### Segunda entrega: las traducciones

| Paso | Qué | Listo cuando |
|---|---|---|
| 2.1 | Script para los párrafos repetidos | regenera las 68 skills en español sin diferencias |
| 2.2 | `core/commands` (11 agentes), los que más citan al programa | pasan citas y paridad |
| 2.3 | El resto de `core` (19) | igual |
| 2.4 | `extended` (64), por equipos | igual |
| 2.5 | `vendored` (2) | igual |
| 2.6 | `README`, guías, comunidad, ejemplos, imágenes, datos de PyPI y selector | pasan enlaces y citas |
| 2.7 | Lectura final completa de cada idioma por alguien que no lo tradujo | cada archivo tiene anotado en `PROGRESO.md` quién lo leyó y cuántas correcciones hizo, y no queda ninguna abierta |
| 2.8 | Versión 1.8.0: los tres idiomas pasan a publicados, notas en los tres e instalación de prueba de cada uno. Resumen de entrega: archivos por idioma, cómo elegir, cómo cambiar y resultado de las pruebas | todo en verde |
| 2.9 | Con la 1.8.0 ya en PyPI, encender la pregunta de los instaladores | una instalación limpia pregunta y queda en el idioma elegido, en los tres sistemas |

Las tandas de traducción van de a pocas a la vez, y el avance se anota en `PROGRESO.md` antes de cada una. Si algo se corta, se retoma desde ahí.

Nada se fusiona ni se publica en PyPI sin el visto bueno de la persona.

## 11. Decisiones tomadas

La tarea pide decidir lo ambiguo con lo más simple y anotarlo. Todas se pueden cambiar antes de empezar.

| Tema | Decisión |
|---|---|
| «Instalar solo el idioma elegido» | Vale para lo que se copia al proyecto y al asistente. El paquete trae los tres, para poder cambiar sin internet. El bloqueo y cuatro scripts llevan los tres adentro |
| `--lang` «sin preguntas» | En los instaladores y en `setup` basta con `--lang`. En `init` responde solo el idioma; para saltar las demás se suma `--yes` |
| «Suite completa en los tres idiomas» | En español corre completa. En inglés y portugués corren las pruebas que no comparan frases en español (unas 300 de 888) más todas las nuevas |
| `mensajes.json` y `agentes/` | `mensajes/` es una carpeta con un archivo por módulo. No hay `agentes/`, porque cada agente es una skill |
| Dos entregas, aunque la primera sea grande | Se mantienen dos, con un commit por paso. Partir la primera en tres también funciona, pero pide tres aprobaciones |
| Cuándo aparece la pregunta en los instaladores | Después de publicar la 1.8.0, no al fusionar |
| Quien ya tiene la 1.7.0 | Sigue en español. El instalador le pregunta una vez, con Español marcado |
| Presentación en PDF e historia del `CHANGELOG` | Quedan en español |
| Nombres de personaje de los agentes | Se traducen buscando el mismo oficio y el mismo humor. El identificador no cambia |
| Nombres de las etapas (Forja, Giro, Obra) | En inglés se ve Forge en vez de Forja. Por dentro, el archivo sigue diciendo Forja |
| Avisos que el programa le da al agente («PEGA ESTO») | Se traducen, porque a veces la persona los ve |
| Nombres de archivos del proyecto (`esencia.md`) | No se traducen |
| Portugués | De Brasil, con el código `pt` |
| Idioma si nadie elige | Español, como hoy |
| Idioma del sistema | Solo sugiere la opción de la pregunta |
| `encorelab lang pt` dentro de un proyecto | Cambia el proyecto y el computador. Con `--project-only`, solo el proyecto |
| `encorelab init` con idioma en el computador | No vuelve a preguntar |
| Trato | Español de «tú», inglés de «you», portugués de «você» |
| Números y fechas | Los números siguen a cada idioma. Las fechas quedan AAAA-MM-DD |
| Ayuda de los comandos | Las palabras «usage» y «options» salen en inglés en los tres idiomas, como hoy. Las pone Python |
| Documentos ya escritos en un proyecto | No se traducen al cambiar de idioma |

Decididas al ejecutar el paso 1.3 (fallas):

| Tema | Decisión |
|---|---|
| Una meta ya guardada como «1.000» | Queda inconclusa, con una nota que dice cómo corregirla. Seguir leyéndola como 1 era la falla |
| Códigos personales pegados a otra palabra (`rutcliente`, `nrorut`) | Se marcan si el código va al final de la palabra, o al principio seguido de consonante. Así un volcado antiguo no pierde avisos, y «ruta» o «bruto» no se marcan |
| El paquete para claude.ai y un proyecto que ya tiene agentes | `update` e `init --force` se detienen y dicen que ese paquete no trae agentes. No borran nada |
| `init --doc-level` sin `--bare` | Vale lo mismo que `--level` (esencial es ligero). Si vienen los dos, manda `--level` |
| Un catálogo cortado que todavía trae los tres comandos de entrada | La regla del paso 1.3 no lo detecta. Se cierra en el paso 1.5: lo que se retira se calcula contra el catálogo en español, y un idioma al que le falten agentes es un error |
| Registro de cambios | Los cambios de la próxima versión se anotan bajo «Sin publicar». Al publicar la 1.8.0 pasan a ser su entrada |

Decididas al ejecutar el paso 1.4 (textos fuera del código):

| Tema | Decisión |
|---|---|
| `lectura.json` | Es una carpeta, `lectura/<módulo>.json`, con la misma forma que `mensajes/` |
| Textos largos | Siete van en `plantillas/` como archivos: las reglas del proyecto, las instrucciones para claude.ai, el README del plugin, los tres encargos de los Fiscales y la plantilla ODD |
| Lanzadores del plugin (`sh` y `cmd`) | El código se queda en el programa. Al idioma van solo el comentario de cabecera y el aviso de «no encuentro Python». En el `.cmd`, solo letras sin tilde |
| Listas con «y», «o» y «e» | Cada unión es un texto propio. La regla de «e» antes de «i» pasó en el paso 1.2 a la tabla de lectura de cada idioma |

Decididas al ejecutar el paso 1.2 (lo que el programa lee):

| Tema | Decisión |
|---|---|
| Vocabulario con que el programa lee | Sale del código a `locales/<idioma>/lectura/<módulo>.json`. La forma de cada expresión regular se queda en el código y se arma con esas listas |
| Lo que responde la persona (sí, no, «no sé») | Vale el vocabulario de todos los idiomas a la vez, sea cual sea el activo |
| Gramática (artículos, «y» y «e», palabras del objetivo) | Solo la del idioma activo. Si a un idioma le falta una tabla, vale la del español. No se mezclan dos idiomas |
| Un informe o `questions.md` escrito en un idioma que el programa no tiene | No se reescribe y se avisa, para no borrar lo respondido |
| Lo que la ruta a la medida guardaba como frase y después leía | Guarda además un código con sus datos (`notice_codes`, `stopped.cause`, `edits_allowed`, `code`). La frase se sigue guardando al lado: una 1.7.0 lee esos archivos igual |
| Lo que la 1.7.0 guardó solo como frase | Se reconoce por el texto en español de hoy. Una prueba con las 12 frases copiadas de la 1.7.0 avisa si alguna cambia |
| `pending_changes` de `setup.json` | Se guarda con la clave del campo (`route`, `objective`), no con el rótulo. Lo antiguo se lee y se reescribe con claves |
| Nombres de las etapas | La clave guardada no cambia (Forja, Giro). El nombre que se ve es un texto aparte, y `recap --stage` acepta la clave o el nombre en cualquier idioma |
| Textos que la ruta guarda para mostrar (alias, resumen, encargo) | Quedan en el idioma en que se escribieron. Si se cambia de idioma con una ruta abierta, siguen en el anterior hasta la próxima propuesta |
| Etiquetas de las opciones de una pregunta | Se aceptan en el idioma activo. El número y el valor valen siempre |
| Nombres de columnas sensibles, de dinero y de fecha | Una sola lista en el código con español, inglés y portugués. Los nombres son del sistema que se revisa, no del idioma de EncoreLab |
| Números | Cada idioma tiene su tabla (decimal, miles, porcentaje). En español quedan como estaban: tokens con coma, medidas y miles con punto |
| País que propone el instalador | Un dato por idioma (Chile en español). Puede ir vacío |
| El nombre del modo al empezar una frase | Un solo texto por modo, que usan `state/machine.py` y `db.py` |
| Comienzo de una pregunta | Se busca con «¿», que el inglés y el portugués no usan. Ahí una pregunta con texto antes no se reconoce como abierta y queda del lado seguro: se vuelve a preguntar. Se revisa en el paso 1.6 |
| Texto en español que queda en el código | Solo claves, marcas de archivo y el código de los lanzadores. Están anotados uno por uno en `tests/datos/espanol_en_el_codigo.json`, y una prueba rechaza cualquier otro |

Decididas al ejecutar los pasos 1.5 y 1.6 (elegir el idioma y mensajes en inglés y portugués):

| Tema | Decisión |
|---|---|
| Un proyecto preparado | Su idioma manda siempre, también sobre `ENCORELAB_LANG`. Si no lo anota, es español: así uno de la 1.7.0 sigue igual |
| `init --lang` | No guarda el idioma del computador: la persona habló de ese proyecto. Lo guardan `setup`, `encorelab lang` y la pregunta |
| Una respuesta que no se entiende en la pregunta | Se vuelve a preguntar. A la tercera queda la marcada, para no dejar a nadie atrapado |
| `init --bare` | No pregunta el idioma: lo usan programas |
| `--lang ""` | Es un error. Casi siempre es una variable vacía en un script, y conviene saberlo |
| Un `ENCORELAB_LANG` que no existe | En los instaladores es un error, porque alguien lo acaba de pedir. El programa lo ignora: puede llevar años en la terminal |
| Computador que viene de la 1.7.0 | La marcada es Español aunque el sistema esté en otro idioma, en los instaladores y en el programa. Un Enter deja todo igual |
| `carpeta_skills` y `carpeta_agentes` | Son dos. Si la estricta cayera al idioma que viaja, `export --lang es` desde un paquete en otro idioma exportaría los agentes equivocados |
| Un agente idéntico al de otro idioma | Cuenta como de EncoreLab y no como editado. Así se puede terminar un cambio de idioma cortado |
| `encorelab lang` sin los comandos del computador | Guarda el idioma y no instala nada donde no había |
| Comandos del computador más nuevos que el programa | `lang` se detiene sin tocar nada. Con `--project-only` sí se puede |
| `state.json` dañado | `lang` no lo cambia y dice cómo recuperarlo. El idioma se recupera del registro de lo instalado |
| `contexto.md` al cambiar de idioma | Se reescribe solo si es entero de EncoreLab y los agentes no lo citan: una cita apunta a una línea |
| `encorelab lang pt` desde una subcarpeta | Cambia solo el computador y dice dónde está el proyecto que no cambió |
| Qué viaja en un paquete exportado | Los mensajes de todos los idiomas, porque pesan poco, y los agentes de uno solo |
| El idioma de un paquete exportado | Lo dice su lanzador y no la carpeta de agentes: un idioma sin agentes propios se exporta con los del español |
| `update` desde un paquete en otro idioma | Se detiene y dice las dos salidas. Seguir les cambiaba el idioma a los agentes sin que nadie lo pidiera. Vale también para `init --force` y `agents install` |
| `setup`, `init` y `export` con `--lang` | Mismo nombre del valor en la ayuda y misma validación (`idioma.publicado`) |
| La ayuda principal | Pasó a una plantilla. En Python 3.9 a 3.12 pierde dos espacios de sangría y queda como en 3.13 |
| Niveles, fases y etapas | Se ven con su nombre en cada idioma. En los comandos se escribe siempre la clave (`--level ligero`) |
| Conteos | Un texto para uno y otro para varios. Los que dicen «(s)» se dejaron: no están mal y cambiarlos movía las pantallas |
| Inglés y portugués | Están en `locales/` sin publicar: se ofrecen cuando sus agentes estén traducidos |

Decididas en la revisión final (paso 1.7):

| Tema | Decisión |
|---|---|
| Un idioma sin publicar | No existe para ningún origen: comando, variable, computador, proyecto, registro de agentes, bloqueo y `export`. Es lo que la primera entrega promete. Se trata como uno que no existe |
| Lo guardado con un idioma sin publicar | No se reescribe. El día que se publique, ese proyecto o ese computador vuelve a su idioma |
| El interruptor de los instaladores | Apaga el idioma y no solo la pregunta: apagado, hablan siempre español, salvo el error de un idioma que no existe, que sale en los tres porque no se sabe cuál lee la persona. Si no, un instalador en inglés dejaría instalada la 1.7.0, que contesta en español. Un `--lang` con un idioma de verdad se acepta sin aviso, para no romper un guion escrito para después |
| La variable `CI` encendida | `setup` e `init` no preguntan el idioma, igual que los instaladores: ahí no hay una persona. Vacía, `0`, `false` y `no` cuentan como apagada |
| `pending_changes` y la 1.7.0 | Se guarda con claves y la 1.7.0 no las lee. Límite aceptado: solo afecta a quien vuelve a la 1.7.0 con cambios pendientes |
| `init --l` | Se conserva como atajo de `--level` con una opción escondida. En la 1.7.0 funcionaba, y `--lang` lo volvió ambiguo |
| Exportar llamando a las funciones | Valida igual que `--lang`: solo un idioma publicado |
| El registro de lo instalado con un idioma sin publicar | No decide el idioma, pero `agents status` muestra lo que dice, porque es lo que se copió. `doctor` lo nombra solo si `state.json` anota un idioma publicado distinto |
| `chat_language` en un idioma sin publicar | Se respeta: es el idioma en que responde el asistente, existía en la 1.7.0 y acepta cualquiera |
| Instalador apagado y `ENCORELAB_LANG` | El instalador no la pone, no la cambia ni la borra: `setup` la hereda igual que con la 1.7.0, y el programa la ignora si el idioma no está publicado |
| Una pregunta que pide un dato con un texto antes («El legado no reembolsa. ¿Qué hacemos?») | Un «sí» a secas confirma lo decidido, igual que cuando la pregunta va sola. Cambia la lectura frente a la 1.7.0, que volvía a preguntar: a una pregunta así no se responde que sí, así que el «sí» habla de la decisión |
| La frase «respuesta de la persona a D-001» que guarda una claim | Se sigue guardando en español, porque después se busca ahí. `resume` la muestra en el idioma del proyecto |
| Lo que cuesta leer en tres idiomas | `resume` y `decide` arman los rótulos del informe siempre y el vocabulario de las respuestas solo si hay una que leer. Sin respuestas escritas tardan unos 10 ms más que la 1.7.0. Con una respuesta sin aplicar, unos 55 ms más: costo conocido |

Decididas al empezar la segunda entrega:

| Tema | Decisión |
|---|---|
| `short_description` | Una línea de hasta 120 letras. Si la española es el comienzo de su `description`, la traducida también. No se obliga a las 17 españolas que dicen otra cosa: cumplen su función y cambiarlas no mejora nada |
| `init` dentro de un paquete exportado | Con `ENCORELAB_LANG` o el computador en otro idioma se detiene, igual que con `--lang`. Si la variable no es un idioma, usa el del paquete. Ahí no pregunta |
| `agents install` e `init --force` sin agentes | Se detienen si el paquete trae otro idioma que el del proyecto |
| Las preguntas `[S/n]` | Lo que no se entiende se pregunta de nuevo, y a la tercera queda la opción marcada. «Cancelar» y «salir» son un no |
| Instalar una versión anterior a la 1.8 con la pregunta encendida | El idioma cuenta como apagado: esa versión solo trae español |
| El bloqueo | Entiende también los nombres de idioma («English»), con una copia de la lista que una prueba compara |
| Los cuatro scripts de las skills | Los mismos bytes en los tres idiomas. Hablan el del proyecto y, fuera de uno, el de la variable. No miran qué idiomas están publicados |
| `/encoreauto hasta <etapa>` | Acepta `hasta`, `until` y `até`, y el nombre de la etapa en los tres idiomas. Se detiene al llegar, sin hacerla |
| Plantillas de `.encorelab/templates/` | Nadie las crea. Las skills siguen la del proyecto si existe y, si no, las secciones escritas ahí |
| Los decimales en portugués | Con coma en `quality`, `metrics` e `hypothesis`. La meta de una hipótesis sale como la escribió la persona |

## 12. Riesgos

| Riesgo | Cómo se controla |
|---|---|
| Perder una respuesta de la persona | Regla 1, prueba de ida y vuelta, y no reescribir un archivo que no se entiende |
| Que el agente no reconozca un aviso del programa | Prueba de citas por idioma |
| Que algo cambie en español sin querer | Comparación con la copia guardada y lista corta de cambios aprobados |
| Que `main` cambie mientras la primera entrega está abierta | Toca casi todos los mensajes: conviene no cambiar textos en `main` hasta fusionarla |
| Traducción correcta pero que suena a máquina | Glosario, lectura final de cada idioma y, si se puede, un hablante nativo antes de publicar |
| Que una skill no se active en inglés o portugués | Se prueba en un asistente real con pedidos naturales. No hay prueba automática para esto |
| Que `sh` por tubería se quede esperando en un equipo sin persona | Sin terminal no pregunta, y `ENCORELAB_LANG` lo evita siempre |
| La pregunta con `irm \| iex` en Windows | Está sin comprobar. Es lo primero que se prueba en el paso 1.5 |

## 13. Fuera de esta versión

- **La presentación en PDF** queda en español. Hoy va por la 1.6 y su archivo de origen no está en el repositorio. Los `README` en inglés y portugués lo indican.
- **Los registros de corridas reales** en `examples/`: son evidencia, con huella por línea.
- **La historia del `CHANGELOG`** anterior a la 1.8.0.
- **Otros idiomas.** Con esta estructura, uno nuevo es una carpeta más.

## 14. Después de publicar

Desde la 1.8.0, **cada cambio de texto se hace en los tres idiomas**. Si falta uno, la prueba de paridad no deja fusionar. `CONTRIBUTING.md` lo explica. Es el costo permanente de esta decisión: cada agente nuevo o cambiado se escribe tres veces.
