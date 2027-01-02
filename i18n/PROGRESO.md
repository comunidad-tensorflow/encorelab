# Progreso

Memoria del trabajo de idiomas. Quien retome lee primero este archivo, después [`PLAN.md`](PLAN.md). Se actualiza antes de empezar cada paso y al terminarlo.

## Dónde estamos

**Primera entrega terminada, sin fusionar.** Visto bueno de la persona el 2026-12-30: empezar, con los nombres del glosario aprobados.

| Paso | Estado |
|---|---|
| Inventario, plan y glosario | hecho y revisado, 2026-12-30 |
| Visto bueno del plan y de los nombres del glosario | dado, 2026-12-30 |
| Primera entrega (el programa), pasos 1.1 a 1.7 | hecha: falta el visto bueno para fusionarla |
| Segunda entrega (las traducciones), pasos 2.1 a 2.9 | sin empezar |

## Primera entrega, paso a paso

Se ejecuta en este orden. Un paso se marca hecho cuando cumple su «Listo cuando» del plan y tiene su commit.

| Paso | Estado |
|---|---|
| 1.1 Glosario cerrado y red de seguridad | hecho |
| 1.3 Fallas que ya existen | hecho |
| 1.4 Motor, textos a sus archivos y skills a `locales/es/` | hecho |
| 1.2 Separar lo que el programa lee de lo que muestra | hecho |
| 1.5 Elegir y cambiar idioma | hecho |
| 1.6 Mensajes en inglés y portugués | hecho, sin publicar |
| 1.7 Revisión final | hecho |
| 1.8 Pruebas de GitHub en los tres sistemas | ver «Paso 1.8» |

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

- En inglés y portugués, una pregunta con texto antes («The legacy doesn't refund. What do we do?») se reconoce como
  abierta, pero sin «¿» no se sabe qué contesta un «sí» a secas. Queda del lado seguro: se vuelve a preguntar.
- Las etiquetas de las opciones de una pregunta se aceptan solo en el idioma activo; el número y el valor, siempre.
- Nombres de columna con tilde, ñ o ç (`endereço`) no se reconocen; sin ellas sí (`endereco`).
- `encorelab quality`, `metrics`, `review reconcile` y `hypothesis` imprimen números sin la tabla de cada idioma. En
  portugués salen con punto («50.0%», «+21.5%») donde las tarjetas y el texto usan coma («1,0», «+21,5%»). Al
  arreglarlo, `hypothesis` tiene que usar `cards._measure`, que en español deja el punto, y solo en la nota.
- Las tres líneas de avance del instalador («Instalando agentes… [ OK ]») tienen ancho fijo.
- `rutas --json` entrega la clave de cada etapa, sin el nombre que se muestra.
- Cuatro uniones con « o » en la ruta a la medida no pasan por la lista del idioma: con tres elementos dicen «a o b
  o c». Cambiarlas cambia el español.

## Pasos 1.5 y 1.6: cómo quedaron

El paso 1.5 se hizo en tres áreas (programa, instaladores, exportar y bloqueo) y el 1.6 en tres (valores visibles,
mensajes y tablas de lectura de cada idioma). Cada una se programó y después la revisó alguien que no la había
escrito. El paso 1.7 las unió, tradujo los textos del 1.5 y recorrió todo junto, desde el instalador hasta el bloqueo de
lo exportado. Ese recorrido es una prueba: `tests/test_cierre18_programa.py`.

El inglés y el portugués ya están en `encorelab/locales/`, pero no se ofrecen. Publicarlos, cuando los agentes estén
traducidos (paso 2.8), es cambiar dos listas que tienen que ser iguales: `PUBLICADOS` en `encorelab/idioma.py` y la que
lleva adentro el bloqueo, en `encorelab/hooks/check_policy.py`, porque corre suelto. No hay variable que publique un
idioma.

Al hacerlo hay que ajustar las pruebas que cuentan con un solo idioma. Con las dos listas en `("es", "en", "pt")` y la
suite entera, en una copia, fallan 44 casos en seis archivos. Salen de tres lugares:

- `publicar_en`, en `tests/conftest.py`, busca la línea `("es",)` en una copia del programa. La usan pruebas de
  `test_elegir18_exportar.py`, `test_elegir18_kernel.py`, `test_elegir18_cambiar.py` y `test_cierre18_programa.py`.
- `tests/test_final18_publicado.py` prueba qué pasa con un idioma sin publicar, y su fixture `otro` exige que solo esté
  el español.
- Cuatro pruebas dicen que hay un solo idioma: en `tests/test_elegir18_kernel.py`, la que mira `PUBLICADOS` y
  `test_lang_vacio_es_un_error_y_no_lo_mismo_que_no_pedirlo`; en `tests/test_elegir18_cambiar.py`,
  `test_con_un_solo_idioma_publicado_lang_lo_dice`; y en `tests/test_init_upgrade151.py`,
  `test_an_intermediate_version_says_which_one_is_missing`, porque `upgrade` suma el aviso del idioma.

Antes de publicar, apenas `en` y `pt` tengan su carpeta de agentes, fallan dos más:
`test_en_espanol_lo_exportado_solo_gana_la_linea_que_anota_el_idioma` (`tests/test_elegir18_exportar.py`) y
`test_de_punta_a_punta_con_los_tres_idiomas` (`tests/test_cierre18_programa.py`), que cuenta con que el inglés todavía
no tiene agentes propios.

### Qué se construyó

- **De dónde sale el idioma.** Un proyecto preparado manda siempre. Donde no hay proyecto: `--lang`, `ENCORELAB_LANG`, lo
  guardado en el computador (`~/.encorelab/lang`), la pregunta y, al final, español.
- **`setup` e `init`** preguntan el idioma una sola vez y solo a una persona en la terminal.
- **`encorelab lang`** muestra el idioma del proyecto y el del computador, y los cambia.
- **`install.sh` e `install.ps1`** hablan los tres idiomas cuando su pregunta está encendida. Apagada, como queda ahora,
  hablan siempre español, salvo el error de un idioma que no existe (`ENCORELAB_LANG=klingon` en los dos, o
  `--lang klingon`, que solo tiene `install.sh`), que sale en los tres y detiene la instalación. Encendida, el idioma
  viaja a `encorelab setup` en `ENCORELAB_LANG`, y `setup` lo guarda.
- **`export --lang`** arma el plugin y el paquete para claude.ai en un idioma. Viajan los mensajes de todos y los agentes de
  uno solo. El idioma queda anotado en `run.py` y en `policy-hook.sh`.
- **El bloqueo** (`hooks/check_policy.py`) lleva sus textos adentro en los tres idiomas y decide el idioma por su cuenta.
- **Los valores que se ven** (fase, etapa, nivel, estado, impacto, severidad, familia de base de datos) tienen nombre en cada
  idioma. Lo guardado sigue siendo la clave.

### Las funciones que importan

| Dónde | Qué hace |
|---|---|
| `idioma.decidir(ambito, raiz, pedido)` | El idioma y de dónde salió. No pregunta ni escribe |
| `idioma.publicado(valor)` | El código si es un idioma que se ofrece, escrito de cualquier forma. Es la única validación |
| `idioma.carpeta_skills` y `idioma.carpeta_agentes` | La primera es estricta y la usa `export`. La segunda da los agentes que sí vienen, y la usan instalar, actualizar y cambiar de idioma |
| `idioma.del_paquete()` y `idioma.no_viaja(idioma)` | El idioma de un paquete exportado (lo dice su lanzador) y si el que se pide no viene en él |
| `idioma.sugerido()` | La opción marcada en la pregunta. Español si el computador viene de la 1.7.0 |
| `idioma.count(n, uno, varios)` | El texto de uno o el de varios |
| `Registry.missing()` | Los agentes que el español trae y este catálogo no. Es la única comparación |
| `installer.refresh_rules(raiz)` | Rehace las reglas del asistente después de cambiar `lang` o `chat_language` |
| `routes.phase_name`, `routes.stage_name`, `setup_wizard.level_name` | El nombre visible de una fase, una etapa y un nivel |
| `check_policy.TEXTS`, `PHASE_SHOWN`, `STAGE_SHOWN` | Los textos del bloqueo. No están en `locales/`: quien revise traducciones tiene que mirarlos aparte |
| `tests/conftest.py`, `proyecto_en(raiz, codigo)` | Deja un proyecto de prueba en ese idioma. `ENCORELAB_LANG` no basta: el proyecto manda. Falla si el idioma no está publicado |
| `tests/conftest.py`, `publicar` y `publicar_en` | Publican un idioma en una prueba: en este proceso o en una copia que corre en otro |

### Anotado para la segunda entrega

- **Encender la pregunta de los instaladores (paso 2.9).** Es cambiar 0 por 1 en la línea `ASK_LANGUAGE` de los dos. Hay que
  ajustar ocho pruebas de `tests/test_elegir18_instaladores.py`, que exigen que esté apagada:
  `test_the_switch_is_one_line_at_the_top_the_same_in_both_and_off`, `test_turning_it_on_is_a_change_of_that_one_line`,
  `test_switched_off_a_person_at_the_terminal_sees_what_they_saw_with_the_1_7_installer`,
  `test_switched_off_a_person_who_asks_for_a_language_sees_the_1_7_installer`,
  `test_switched_off_it_always_speaks_spanish_whatever_language_is_asked_or_saved`,
  `test_switched_off_the_saved_language_is_not_used_nor_said`,
  `test_the_smoke_script_that_ci_runs_passes_against_install_sh` y
  `test_the_smoke_script_fails_when_a_switched_off_installer_speaks_another_language`. No cambian
  `test_switched_off_and_with_nobody_asking_it_does_exactly_what_the_1_7_installer_does` ni
  `test_switched_off_install_ps1_only_checks_that_it_is_a_language`.
  - Los casos «apagada, …» de `.github/scripts/probar_idioma.py` son cuatro. Conviene quitarlos primero: con la línea en
    1, cada prueba que corre el script espera tres minutos a que alguien responda la pregunta.
  - **Los pasos 2.8 y 2.9 van seguidos.** Entre los dos el instalador habla español: `--lang` no cambia nada, pero con
    `ENCORELAB_LANG` o con un idioma ya guardado `encorelab setup` contesta en ese idioma, y con la variable lo deja
    guardado.
  - **Por decidir antes del 2.9:** encendida, `ENCORELAB_VERSION=1.7.0` con `--lang en` o con la variable habla inglés
    e instala una versión que solo trae español. El arreglo sería que una versión anterior a la 1.8 cuente como
    apagado, pero cambia lo decidido en el paso 1.5.
- **Lo que las skills traducidas citan igual que el programa:** en portugués “COLE ISTO”, “PARA O AGENTE”, “DEPOIS”, “O que
  eu entendi”, “rota expressa”, `Agora: …` y “Rota: sob medida”; en inglés “PASTE THIS”, “FOR THE AGENT”, “THEN” y
  `Now: …`. Los textos están en `locales/<idioma>/mensajes/`.
- **`/encoreauto hasta arquitectura`** sigue en español en los consejos de la ruta rebuild. Hay que decidir si la skill en
  inglés y portugués acepta también «until» y «até».
- **`/encorelab`, `/encoreauto` y `/encoreidea`** tienen que revisar primero el idioma del proyecto (sección 5 del plan).
- **`encorelab lang` y `--lang`** faltan en el `README` y en `docs/`.
- Las descripciones de `agents list` salen de las skills: siguen en español hasta traducirlas.

### Límites conocidos

- Una skill sin traducir se copia en español aunque el proyecto esté en otro idioma. Las reglas y los mensajes sí salen en
  el del proyecto.
- Con `ENCORELAB_NO_SETUP=1`, el instalador no guarda el idioma elegido: solo lo escribe `setup`.
- Correr `setup` desde un plugin guarda el idioma del plugin como el del computador, porque su lanzador deja puesta la
  variable.
- El bloqueo entiende códigos (`pt`, `pt-BR`) y no nombres (`português`).
- Un catálogo en español cortado, que todavía trae los tres comandos de entrada, no se detecta: no hay con qué compararlo.
- El informe de los Fiscales y `review` muestran valores internos en inglés (supported, disputed), también en español.
- En la ruta a la medida, los códigos que se escriben en el comando (`objetivo`, `si`) no se traducen.
- `update --json` con un catálogo que no sirve, o con un paquete en otro idioma, deja el error en stderr y nada en stdout.

### Fallas que ya existían en la 1.7.0 y siguen igual

Salen en los tres idiomas. Se dejan para después de esta entrega:

- Al concluir el ciclo, el programa dice «(agente: None)».
- `encorelab review decide` sin id dice «no existe None».
- `state show` y `state advance` terminan en un error de Python (`KeyError`) si `state.json` trae una fase que no existe.
- Si `~/.encorelab` no se puede crear, `setup` dice que otro comando está instalando los comandos.
- Si `.encorelab/state.json` es una carpeta, casi todos los comandos terminan en un error de Python. El arreglo acotado es
  mirar solo `is_dir()`: tratar cualquier error de lectura como estado dañado haría apartar un archivo sano sin permiso.
- `encorelab quality` y `encorelab facts` dicen «None» cuando no hay nada que medir, y `encorelab state checkpoint` sin
  agente dice «checkpoint None guardado».
- «adelante» todavía confirma lo contrario de lo que dijo la persona, igual que en la 1.7.0, al menos en estos casos:
  - la pregunta no trae la otra alternativa: «¿Seguimos adelante?», con «esperamos» decidido;
  - lo decidido nombra su alternativa con una palabra que no está en la pregunta: «¿Seguimos adelante o esperamos?», con
    «parar antes de seguir adelante» decidido;
  - lo decidido la niega con «nunca», que no cuenta como un no: «nunca seguir adelante»;
  - la alternativa está solo en las opciones y lo decidido también la nombra: opciones «seguir adelante» y «esperar antes
    de seguir adelante», decidida la segunda. En `decisions._offered`, `backs()` busca la otra alternativa en la pregunta
    y no en las opciones.

## Paso 1.7: la revisión final

Tres personas revisaron todo junto (compatibilidad con la 1.7.0, elegir el idioma y las pantallas en inglés y portugués) y
otras tres repitieron cada hallazgo. Fueron 22 y ninguno se refutó. Lo decidido está en la sección 11 del plan.

### Lo que se arregló

- **Un idioma sin publicar no vale por ningún camino:** ni por la variable, ni por lo guardado en el computador o en el
  proyecto, ni en el bloqueo, ni al exportar. `resume --json` también dice `es` ahí.
- **Los instaladores hablan siempre español** mientras su pregunta esté apagada. Lo único que sale en los tres idiomas
  es el error de un idioma que no existe.
- **Elegir el idioma:** se entiende «inglés» y «portugués» con tilde, «²» ya no termina en un error de Python y con `CI`
  encendida no se pregunta. `encorelab lang` ya no nombra el español en un paquete exportado en otro idioma.
- **Lo que funcionaba en la 1.7.0:** `init --l ligero` volvió a servir, `init` con la entrada cerrada ya no falla y
  `agents status` dice `es` en un proyecto que viene de la 1.7.0.
- **Inglés y portugués:** `resume` dice en el idioma del proyecto quién respondió, el inglés ya no nombra la ley chilena, y
  siete detalles de texto.
- **`resume` y `decide`** tardaban casi el doble que en la 1.7.0. `decisions.py` tiene ahora dos tablas: `_rotulos()` (los
  rótulos del informe) y `_lee()` (el vocabulario de las respuestas), y la segunda se arma solo si hay una respuesta.

### Anotado para la segunda entrega

- **Antes de publicar los idiomas:** dentro de un paquete exportado, `encorelab init` con `ENCORELAB_LANG` en otro idioma
  tiene que detenerse con el mismo error que da `--lang`. Hoy prepararía el proyecto en el idioma de la variable con los
  agentes del paquete. Va solo en `init`: cambiar `idioma.decidir` afecta también a los comandos sin proyecto.
- **En las preguntas `[S/n]` del asistente de `init`,** «ok», «yes.» o «sim.» se leen como no, igual que «vale» en la
  1.7.0. Hay que volver a preguntar lo que no se entiende, con una lista de noes. Cambia el español: pide aprobación.
- **Los números de `hypothesis`, `quality` y `metrics` en portugués:** ver «Límites conocidos que no se tocaron».
- **`doctor` no avisa** en un proyecto que quedó entero en un idioma sin publicar (`state.json` y `manifest.json`): habla
  español y dice «proyecto: ✓». `encorelab update` pasa a español los agentes y las reglas, pero `state.json` conserva
  ese idioma y la regla sigue diciendo que el asistente responde en él. Para dejarlo todo en español: `encorelab lang es`.
  Hoy nadie tiene un proyecto así.
- **`agents install` o `init --force` desde un plugin en otro idioma, en un proyecto sin agentes** (`init --bare`),
  instalan los agentes de ese idioma y no cambian el del proyecto. Con agentes ya instalados sí se detienen.
- **El bloqueo no entiende el nombre del idioma.** Con `ENCORELAB_LANG=English` (el nombre y no el código), en una carpeta
  sin preparar, el programa habla inglés y el bloqueo español. O el bloqueo entiende los mismos nombres, o la variable
  acepta solo códigos.
- **Los nombres de idioma con la tilde como carácter aparte** («inglés» pegado desde macOS) no se entienden. Leído, sin
  ejecutar.
- **Una respuesta de más de 4.300 dígitos en un menú** termina en un error de Python. Solo se llega pegando texto.

### Límites y sospechas

- Mientras `main` se siga llamando 1.7.0, los comandos del computador no se renuevan solos, porque se compara el número de
  versión. Quien instala desde `main` sobre la 1.7.0 de PyPI corre `encorelab setup`. Con la 1.8.0 se renuevan solos.
- Una 1.7.0 no lee los `pending_changes` que anota esta versión.
- Con una respuesta escrita y sin aplicar, `resume` y `decide` siguen tardando unos 55 ms más que la 1.7.0.
- `decide list` en inglés y portugués muestra las preguntas guardadas en español sin el «¿» del comienzo.
- Con Ctrl-D en la pregunta, `install.sh` toma la opción marcada. `install.ps1` deja la pregunta sin elegir solo si la
  consola no puede preguntar: en Windows Ctrl-D no cierra la entrada. Leído, sin ejecutar en PowerShell.
- `chat_language` acepta un idioma sin publicar, igual que en la 1.7.0. Un proyecto con `lang` y `chat_language` en `en`
  habla español, pero su regla sigue diciendo que el asistente responde en inglés.
- `golden.py <copia> <salida> pt` ya no cambia de idioma con la variable. Para comparar pantallas en inglés o portugués
  hay que pasarle una copia con las dos listas cambiadas.
- `tests/test_textos18_final.py` cambia `idioma.PUBLICADOS` directo y no con `publicar`: no toca la lista del bloqueo.
- Nombres internos de Python que ya no existen: `decisions.OK`, `YES`, `NO`, `REJECT`, `UNSURE`, `VAGUE`, `FILLER` y `DATA`,
  `render.markdown.LABEL_ES`, `db.MODE_NAME`, `hypothesis.MODE_NAME`, `assisted.NEED_WORDS`, `odd.FIELD_RE` y
  `export.SKILLS`. Solo le importa a quien importe el interior del paquete, y no se encontró a nadie.
- La comparación guardada `g-base` se tomó después del paso 1.3: no es la 1.7.0 pura. Para comparar con la 1.7.0 se usa el
  commit `a7f116a`.

## Paso 1.8: lo que apareció en GitHub

Con el PR 25 abierto, estos cambios corrieron por primera vez en Windows y macOS, y el trabajo `idioma` corrió por
primera vez. Lo que falló estaba en las pruebas, no en el programa:

- **El testigo de `.github/scripts/probar_idioma.py`.** pipx deja el comando `encorelab` con `python -E`, que no mira
  `PYTHONPATH`, y el testigo entraba por ahí: en Linux y macOS no veía ninguna llamada. Ahora entra además por una copia
  del wheel que lleva un archivo `.pth` (`con_testigo`). Comprobado aquí con un pipx de verdad.
- **Pruebas que cambiaban `os.name` para todo el programa.** Desde que `cli.main` decide el idioma en cada comando, eso
  rompía las rutas en Windows. Se cambia con `fingir_sistema` (en `tests/conftest.py`), que solo toca `upgrade` y `cli`.
- **El idioma de las pantallas de Windows.** La opción marcada de la pregunta sale de ahí (`idioma._de_windows`) y en el
  computador de GitHub es inglés. Las pruebas lo apagan con una fixture y hay una prueba propia para esa función.
- **El idioma del sistema en macOS.** Una prueba de Ctrl-D tomaba el inglés de las variables del computador de GitHub
  (`LC_ALL`, `LC_MESSAGES` o `LANG`). Ahora las quita.
- **Fines de línea.** Tres pruebas comparaban bytes con archivos que en Windows llegan con CRLF.
- **Una prueba sin `encoding=`** al llamar a otro programa: solo falla con `PYTHONWARNDEFAULTENCODING=1` y Python 3.10 o
  más. Al correr la suite aquí, usar esa variable con Python 3.11 o 3.13: con 3.9 no avisa.
- **CodeQL** marcó dos expresiones regulares de `tests/test_valores18.py` (comentarios HTML de varias líneas y una que
  podía tardar demasiado). Corregidas.
- **El `sh` de macOS es bash.** Al arrancar, bash toma como terminal de la sesión la terminal que reciba como entrada, y
  desde ahí `/dev/tty` se puede leer. La prueba de «la salida es una terminal, pero no hay de dónde leer» lanzaba el
  instalador con la terminal como entrada y la cerraba después: en macOS el instalador preguntaba, con razón, y la
  prueba se quedaba esperando. Ahora la entrada nace cerrada (`tty(..., no_input=True)`). En Linux `sh` es dash y no se
  ve. Para verlo aquí: cambiar `/bin/sh` por `/bin/bash` en `_combos`, en `tests/test_instaladores15.py`, y correr las
  pruebas de instaladores. Así se comprobó.

`install.ps1` corrió por primera vez en una consola de Windows de verdad, en el trabajo `idioma`, y pasó todos los casos.
`install.sh` pasó los mismos casos en macOS y en Linux, con un pipx de verdad.

Al final las 26 comprobaciones del PR pasan en los tres sistemas. Después, tres revisores independientes miraron estos
cambios (pruebas, testigo y documentos) y otra persona repitió cada hallazgo. No apareció ninguna falla del programa.
Quedó esto:

- **Antes de encender la pregunta (paso 2.9):** `probar_idioma.py` comprueba que el idioma llega a `encorelab setup` solo
  cuando se elige en la pregunta. Con `--lang`, con `ENCORELAB_LANG` y con un idioma guardado corre una simulación y no
  mira las llamadas. Pasarían cuatro fallas del instalador: que `--lang` o la variable no lleguen a `setup`, que con un
  idioma guardado viaje otro y que la simulación corra `setup` de verdad. En macOS y Linux las detiene
  `tests/test_elegir18_instaladores.py`; en Windows nadie más ejecuta `install.ps1`. Arreglo propuesto: en `correr`, con
  `ENCORELAB_DRY_RUN`, exigir que no haya llamadas a `encorelab`; y hacer de verdad tres casos con `a_setup`:
  `--lang en` espera `en`, `ENCORELAB_LANG=pt-BR` espera `pt` y el idioma guardado espera que no viaje ninguno. Probado
  solo en Linux.
