# Progreso

Memoria del trabajo de idiomas. Quien retome lee primero este archivo, después [`PLAN.md`](PLAN.md). Se actualiza antes de empezar cada paso y al terminarlo.

## Dónde estamos

**Primera entrega en curso.** Visto bueno de la persona el 2026-12-30: empezar, con los nombres del glosario aprobados.

| Paso | Estado |
|---|---|
| Inventario, plan y glosario | hecho y revisado, 2026-12-30 |
| Visto bueno del plan y de los nombres del glosario | dado, 2026-12-30 |
| Primera entrega (el programa), pasos 1.1 a 1.7 | en curso: ver la tabla de abajo |
| Segunda entrega (las traducciones), pasos 2.1 a 2.9 | sin empezar |

## Primera entrega, paso a paso

Se ejecuta en este orden. Un paso se marca hecho cuando cumple su «Listo cuando» del plan y tiene su commit.

| Paso | Estado |
|---|---|
| 1.1 Glosario cerrado y red de seguridad | hecho |
| 1.3 Fallas que ya existen | hecho |
| 1.4 Motor, textos a sus archivos y skills a `locales/es/` | hecho |
| 1.2 Separar lo que el programa lee de lo que muestra | hecho |
| 1.5 Elegir y cambiar idioma | sin empezar |
| 1.6 Mensajes en inglés y portugués | sin empezar |
| 1.7 Revisión final | sin empezar |

## Para retomar

- Base: `a7f116a`, versión 1.7.0. La suite pasa completa: 1.509 pruebas, 8 saltadas, unos 2 minutos en Linux.
- El orden importa. Primero separar claves de textos con todo en español, después mover los textos, después traducir los mensajes, después los agentes y al final las guías.
- Un paso termina cuando se cumple su columna «Listo cuando» de la sección 10 del plan.
- Los puntos donde el programa vuelve a leer su propio texto están en la sección 8 del inventario. Es lo primero que hay que tener a la vista al tocar un módulo.
- Los instaladores se bajan de `main`: la pregunta de idioma queda apagada hasta que la 1.8.0 esté en PyPI (paso 2.9).
- Las tandas de traducción se lanzan de a pocas, y se anota aquí cuáles antes de lanzarlas.

## Traducción de los agentes

Se marca cada equipo al pasar las pruebas de paridad y de citas.

| Equipo | Agentes | EN | PT |
|---|---:|:-:|:-:|
| `core/build` | 2 | · | · |
| `core/commands` | 11 | · | · |
| `core/data` | 1 | · | · |
| `core/design` | 2 | · | · |
| `core/discovery` | 7 | · | · |
| `core/ideation` | 1 | · | · |
| `core/preflight` | 1 | · | · |
| `core/security` | 1 | · | · |
| `core/shared` | 4 | · | · |
| `extended/bugs` | 5 | · | · |
| `extended/docs` | 10 | · | · |
| `extended/forward` | 14 | · | · |
| `extended/ideation` | 6 | · | · |
| `extended/migration` | 8 | · | · |
| `extended/newproject` | 5 | · | · |
| `extended/pricing` | 7 | · | · |
| `extended/quality` | 8 | · | · |
| `extended/translators` | 1 | · | · |
| `vendored/frontend` | 2 | · | · |
| `README`, guías y comunidad | · | · | · |

## Bitácora

- **2026-12-30.** Se midió el texto, se leyó el código por áreas y se escribieron los cuatro archivos de esta carpeta. Se probaron en una copia, sin tocar el repositorio, los cambios más delicados: leer respuestas en los tres idiomas, el filtro de nombres internos con una tabla por idioma y el cambio de skills con la función de actualizar que ya existe. Los tres funcionan.
- **2026-12-30, revisión.** Tres lecturas independientes: que se pueda construir, que no falte nada y que los nombres suenen bien en inglés y portugués. Se probó en una copia mover las skills a `locales/es/` (12 líneas en 10 archivos, la suite pasa) y sacar los textos de `routes.py` y parte de `assisted.py` (sus pruebas pasan sin tocarlas). Salieron 77 observaciones y se aplicaron casi todas; donde dos se contradecían, se eligió lo más simple. Las que más cambiaron el plan: la pregunta de los instaladores se enciende después de publicar, el idioma del computador y el del proyecto se deciden por separado, los nombres se aprueban antes de los mensajes, y una falla nueva: con una carpeta de agentes que no existe, `update` borra los agentes del proyecto.
- **2026-12-31, paso 1.1.** Glosario cerrado con el visto bueno. Las 5 pruebas que leían «la última entrada» del `CHANGELOG` ahora piden la 1.7.0 por su número. La red de seguridad es una captura de todo lo que el programa muestra hoy (la ayuda de cada comando, el ejemplo completo, unos 130 comandos sueltos y todas las constantes): se guarda fuera del repositorio y se compara después de cada paso.

## Paso 1.3: lo que quedó anotado

Las doce fallas de la sección 9 del inventario están corregidas, con 367 pruebas nuevas en `tests/test_fallas18_*.py`.
Tres revisores independientes las repasaron y corrigieron cuatro detalles. La suite completa pasa: 1.876 pruebas.

Encontrado de paso y **sin corregir**. Lo de las instrucciones de los agentes se resuelve en la segunda entrega, antes
de traducir:

- Más restos de portugués en las instrucciones: `01-<fluxo>.feature` (encore-migrate), `<ID>-r<rodada>`
  (encore-debugger-debate), `<razao>`, `<origem>` y «digitados» (encore-pricing-estimate), `<PedidoCriado>` con
  «Pagamento, Estoque» (encore-migration-designer), `interfaces/<nome>.md` (encore-plan), `tela-login.txt` y
  `name: nome` (encore-screen-translator), `dados.csv` y `dados.json` (encore-highcharts-visualizer), «JSONs
  intermediários» (encore-docs-mapper) y el ejemplo `042-pagamento-pix` de precios. Cuidado: `origem` y `precos` son
  claves fijas de `product-schema.json` y no se traducen.
- `encore-docs-publisher` nombra como productor a `encore-security-auditor`, un agente que no existe.
- Ningún agente escribe `.encorelab/chronicle.md`: la línea de tiempo del mini-sitio solo sale si el equipo escribe
  ese archivo a mano. Falta decidir si se crea ese agente o se quita la página.
- `confidence-report-template.md` de encore-reviewer enseña un informe distinto del que escribe `encorelab metrics`.
- `encore-extract-soul` dice que el nivel por defecto es `completo`; el programa usa `esencial` con `--bare`.
- `doc_language: Español` en encore-n8n y encore-greenfield, donde el programa usa `es`.
- La tabla del Director dice Forge, Shift, Craft y Build; el README dice Forja, Giro, Oficio y Obra.
- Diez archivos de instrucciones citan rutas que el paquete no trae (`templates/documentation/…`,
  `templates/migration/…`).

Del programa, límites que se conocen y se dejan así:

- `decisions.py`: «¿Cómo se manejan los reembolsos? ¿Se devuelve el total?», con la decisión «no» y la respuesta
  «sí», sigue quedando confirmada, igual que en la 1.7.0. Una condición sin coma ni «¿» tampoco se distingue.
- `hypothesis.py`: `--target nan` e `inf` se aceptan, como en la 1.7.0.
- `db.py`: los nombres con tilde o ñ («Teléfono», «contraseña») no se detectan. `rutempresa` o `rutalumno` («rut» más
  vocal) tampoco, porque no se distinguen de «ruta».
- `update --json` con un catálogo roto deja el error en stderr y nada en stdout.
- El programa escribe una raya larga en `questions.md` cuando una claim no tiene pregunta o evidencia.

## Paso 1.4: cómo quedó

- `encorelab/idioma.py` es el motor. Los textos están en `encorelab/locales/es/`: `mensajes/<módulo>.json` (2.641
  textos de 28 módulos), `plantillas/` (7 textos largos) y `skills/` (los 96 agentes, movidos con `git mv`).
- Lo que el programa lee irá en `locales/<idioma>/lectura/<módulo>.json`, un archivo por módulo igual que los
  mensajes. El plan decía un solo `lectura.json`: se cambió para que cada módulo tenga lo suyo junto.
- La extracción la hizo una herramienta, con una decisión por cadena: mostrar, leer o clave. Las herramientas y las
  decisiones no van en el repositorio; quedaron en los archivos del proyecto (`i18n/herramientas/`).
- Comprobado contra el commit anterior: la ayuda de todos los comandos, el ejemplo de punta a punta, los archivos que
  deja y 103 comandos sueltos salen idénticos en español. El paquete que se instala con pip trae los 407 archivos de
  `locales/`.
- `tests/datos/textos_es_1_7.json` es la foto de los textos en español. Si un paso posterior cambia uno a propósito,
  se anota en `CAMBIOS_APROBADOS` de `tests/test_idiomas18.py` con su motivo. Se retira al publicar la 1.8.0.
- Por ahora el idioma sale solo de `ENCORELAB_LANG`, y la carpeta de agentes es siempre la del español. La elección
  completa llega en el paso 1.5.
- Quedan 61 líneas nuevas de más de 125 caracteres, casi todas una condición larga sin comas donde cortar.

## Paso 1.2: cómo quedó

Se hizo en tres áreas a la vez (respuestas, ruta a la medida, pantalla), cada una programada y después revisada por
separado, y al final se unieron. Un commit por área y uno de la unión.

- **Lo que se lee en todos los idiomas** (`en_todos`, `lectura_todos`, `en_cada_idioma`): los rótulos de
  `decisiones-piloto.md` y `questions.md`, lo que responde la persona, el sí del instalador, la cabecera de
  `contexto.md`, el nombre de una etapa en `recap --stage`, los nombres de la guía del producto, los campos de una
  tarea, `--confidence` y la severidad del segundo modelo.
- **Lo que depende de la gramática de un idioma** (`lectura`): las palabras del objetivo, el filtro de nombres
  internos (artículos, contracciones, números), «y» que pasa a «e», los números y el país que propone el instalador.
- **Lo que se guardaba como frase** ahora lleva un código: avisos de una propuesta, motivo de una detención, permiso
  de una etapa, ruta dañada, cambios para el brief siguiente, la fila de datos de una tarjeta.
- **Frases enteras por caso** donde antes se armaban con pedazos: resumen de la propuesta, quién sale y quién entra,
  cantidades con su nombre, nombre que no se puede leer, nombre del modo, signos de pregunta, lo que le falta al
  bloqueo.
- `encorelab/idioma.py` ganó dos funciones: `en_cada_idioma()` (un texto armado con varios mensajes, en cada idioma)
  y `armado()` (guarda lo que un módulo arma con lo leído y lo pone al día solo).
- **Comprobado:** 2.158 pruebas pasan (250 nuevas). La ayuda, el ejemplo completo, los archivos que deja y 103
  comandos salen idénticos en español. Con un idioma inventado, los 103 comandos dan el mismo código de salida y las
  mismas líneas, salvo tres tarjetas que cortan una línea más porque sus etiquetas son más anchas. El vocabulario
  que salió del código se comparó contra el de antes con decenas de miles de respuestas, textos y nombres de
  columna: lee lo mismo.
- **Un proyecto de la 1.5.0 de verdad** quedó en `tests/datos/proyecto_1_5/` (lo escribió esa versión). Su informe
  de decisiones no trae «Tu respuesta» y se reconoce igual.
- **Texto en español en el código:** quedan 13 cadenas, todas claves, marcas o código de lanzadores. Están en
  `tests/datos/espanol_en_el_codigo.json` con su motivo, y una prueba rechaza cualquier otra.
- Los textos en español que cambiaron de forma (56, casi todos pedazos que pasaron a ser frases enteras) están en
  `tests/datos/cambios_aprobados/`, cada uno con su motivo. Ninguno cambia lo que se ve.

### Anotado para el paso 1.5 (elegir y cambiar idioma)

- `contexto.md` solo se reescribe cuando cambian las respuestas. Si solo cambia el idioma, su cabecera queda en el
  anterior: `encorelab lang` tiene que decidir si la reescribe.
- Con una ruta a la medida abierta, los textos que guardó (alias, resumen, encargo) siguen en el idioma anterior.
  `encorelab lang` lo tiene que decir.
- `hooks/check_policy.py` no se tocó: lee las claves de las etapas, que no cambiaron.
- El aviso de `upgrade` empieza con un comienzo que escribe el código (`global_setup.NOTICE`); el paso 1.5 toca esa
  misma función.

### Anotado para el paso 1.6 (mensajes en inglés y portugués)

Las tablas de `lectura/` de cada idioma, con sus cuidados:

- `decisions.json`: las listas de todos los idiomas valen a la vez. Una palabra por entrada en `ok`, `dato`, `si`,
  `no`, `rechazo` y `relleno`. Las expresiones van sin grupos y sin marcas para toda la expresión. En portugués
  «mas» (pero) choca con «mas tarde» del español: va como `mas(?! (?:tarde|adelante))`. Los interrogativos sin
  tilde del portugués (que, como, quando, onde, quem, qual) van en `dudosa`, nunca en `segura`.
- `odd.json`, `claims_model.json`, `review.json`: los sinónimos de cada idioma (accepts, evidence, risk, hypothesis;
  firm, eyeballed; crítica, média, baixa). Una clave nunca pasa a ser sinónimo de otro campo.
- `assisted.json`: las dos tablas de palabras del objetivo (con sistema y sin sistema), la gramática del filtro, la
  regla de «y» (vacía donde no hay) y «nada más».
- `setup_wizard.json` (el sí y el país), `cards.json` y `telemetry.json` (números), `agents_registry.json` (las
  frases en inglés y portugués están hoy en la carpeta del español: se mueven a la suya).

Lo que tiene que cuidar quien traduzca los mensajes:

- `fiscal.md` conserva `{scope_mark}` y las claves fijas (supported, partial, alta, media, baja). La tarea de ejemplo
  de `odd.md` usa las claves o sinónimos declarados.
- Los avisos de `brief.py` sobre `target_path` conservan esa clave escrita tal cual: otro módulo la reemplaza por
  el nombre de la opción.
- Hay etiquetas que también se usan dentro de una oración, en minúscula o con mayúscula inicial: se escriben
  pensando en los dos usos.
- «Tu respuesta» y los demás rótulos que un mensaje cita entre comillas se escriben igual que el rótulo.

Pruebas que faltan y van en ese paso: que cada mensaje de cada idioma traiga los mismos datos `{así}` que el del
español (13 constantes se llenan con `.format()` y una llave suelta bota el programa); que cada tabla de lectura
tenga la misma forma que la del español; que la letra del «S/n» de cada idioma sea una que el instalador entiende.

### Límites conocidos que no se tocaron

- En inglés y portugués, una pregunta con texto antes («The legacy doesn't refund. What do we do?») no se reconoce
  como abierta, porque el comienzo se busca con «¿». Queda del lado seguro: se vuelve a preguntar.
- Las etiquetas de las opciones de una pregunta se aceptan solo en el idioma activo; el número y el valor, siempre.
- Nombres de columna con tilde, ñ o ç (`endereço`) no se reconocen; sin ellas sí (`endereco`).
- `encorelab quality`, `metrics` y `review reconcile` imprimen números sin la tabla de cada idioma.
- Las tres líneas de avance del instalador («Instalando agentes… [ OK ]») tienen ancho fijo.
- `rutas --json` entrega la clave de cada etapa, sin el nombre que se muestra.
- Cuatro uniones con « o » en la ruta a la medida no pasan por la lista del idioma: con tres elementos dicen «a o b
  o c». Cambiarlas cambia el español.
