# Cambios

## Sin publicar

Lo que ya está hecho para la próxima versión. Al publicarla, esta parte pasa a ser su entrada.

- **Elegir el idioma.** EncoreLab queda listo para hablar español, inglés o portugués. Por ahora solo se ofrece español:
  los mensajes en inglés y portugués ya están, pero se publican junto con los agentes en esos idiomas.
  - **La pregunta.** Con más de un idioma publicado, `encorelab setup` y `encorelab init` empiezan con una sola pregunta:
    «Language / Idioma / Idioma». Un Enter toma la opción marcada. Solo se pregunta si hay una persona en la terminal y
    nadie eligió antes. El idioma queda guardado en `~/.encorelab/lang` para los proyectos nuevos.
  - **Sin preguntas:** `encorelab setup --lang pt`, `encorelab init --lang pt`, o la variable `ENCORELAB_LANG`. `setup`
    gana también `--yes`, que no pregunta nada. Con la variable `CI` encendida, como en GitHub Actions, `setup` e
    `init` tampoco preguntan el idioma.
  - **Solo valen los idiomas publicados.** La variable `ENCORELAB_LANG`, el idioma guardado en el computador y el que
    anota un proyecto cuentan solo si ese idioma ya está publicado. Uno sin publicar se ignora, igual que uno que no
    existe, y lo guardado no se borra: vuelve a valer el día que se publique.
  - **Cada proyecto tiene su idioma.** Queda en `.encorelab/state.json` y manda siempre en ese proyecto. Las reglas de tu
    asistente y `encorelab resume` dicen en qué idioma te responde. Un proyecto o un computador que viene de la 1.7.0
    sigue en español.
  - **Ver o cambiar el idioma:** `encorelab lang` muestra el del proyecto y el del computador. `encorelab lang pt` cambia
    los dos: los mensajes, los agentes, las reglas de tu asistente y los comandos del computador. Con `--project-only`
    cambia solo el proyecto. Lo que editaste y los documentos ya escritos no se tocan. La única excepción es
    `inputs/contexto.md`, que pasa al idioma nuevo si nadie lo ha editado. Si se corta a la mitad, repetir el comando lo
    termina.
  - **Los instaladores** (`install.sh` e `install.ps1`) hablan los tres idiomas. Los dos aceptan `ENCORELAB_LANG`, e
    `install.sh` también `--lang`, pero mientras su pregunta esté apagada hablan siempre español. Se enciende cuando la
    1.8.0 esté publicada. Si piden un idioma que no es `en`, `es` ni `pt`, se detienen y lo dicen en los tres idiomas.
    Antes esa variable no se miraba. Con una versión fijada anterior a la 1.8 (`ENCORELAB_VERSION=1.7.0`) no preguntan y
    hablan español aunque la pregunta esté encendida: esa versión solo trae español.
  - **Exportar en un idioma:** `encorelab export plugin --lang pt` y `encorelab export claude-ai --lang pt` llevan los
    agentes y los textos de ese idioma, y el EncoreLab que va adentro habla en él.
  - **Un plugin exportado no mezcla idiomas.** Si el proyecto está en otro idioma, `encorelab update`, `init --force` y
    `agents install` corridos desde ese plugin se detienen, no tocan nada y dicen las dos salidas. Un proyecto todavía
    sin agentes tampoco recibe agentes en otro idioma. Y preparar un proyecto nuevo desde el plugin con `ENCORELAB_LANG`
    en otro idioma se detiene igual que con `--lang`; si la variable no dice un idioma, usa el del plugin. El paquete
    para claude.ai no trae agentes para instalar: con agentes ya instalados también se detiene y manda a un computador
    con EncoreLab.
  - Si a la carpeta de agentes de un idioma le faltan agentes que sí existen en español, `update`, `init`, `lang` y
    `export` se detienen y dicen cuántos faltan y cuáles (si son más de cinco, los primeros). Así no se dan por
    retirados.
  - **El bloqueo** de Claude Code explica en el idioma del proyecto por qué no deja escribir. Entiende los mismos nombres
    que el programa: `pt`, `pt-BR`, `português` o `English`.
  - **Cuatro scripts de las skills hablan los tres idiomas:** el que puntúa una especificación (`spec_scorer.py`) y los
    tres que preparan datos para gráficos. Usan el idioma del proyecto. Fuera de un proyecto, el de `ENCORELAB_LANG`. El
    puntuador también lee especificaciones en los tres: la misma saca la misma nota.
  - En portugués, `quality`, `metrics` e `hypothesis` escriben los decimales con coma.
  - `encorelab doctor` dice si los comandos del computador y los del proyecto están en otro idioma o son de otra versión,
    con el comando para arreglarlo. También avisa si un cambio de idioma quedó a medias.
  - Las fases, las etapas, los niveles, los estados, el impacto y las severidades se muestran con su nombre en cada
    idioma. En español se ven igual. Lo que se guarda y lo que se escribe en los comandos no cambia.
- **Fallas corregidas.** Aparecieron al preparar EncoreLab para tres idiomas.
  - `encorelab update` con una carpeta de agentes que no existe, que está vacía o que no trae los tres comandos de
    entrada ya no borra los agentes del proyecto. Ahora se detiene, dice por qué y no cambia nada. Lo mismo vale para
    `init` y `agents install`.
  - `encorelab init --chat-language pt --doc-language pt` ahora guarda los dos idiomas. Antes los ignoraba, salvo con
    `--bare`. Lo mismo pasaba con `--doc-level` y con `--user`, que se guarda solo al preparar un proyecto nuevo.
  - Una respuesta «sí» a una pregunta como «Cuando se cancela un pedido, ¿se reembolsa?», con la decisión «no», ya no
    queda como confirmada. Queda como un cambio. Si lo decidido no empieza con un sí o un no («a los 30 días»), se vuelve
    a preguntar.
  - Una meta escrita «1.000» o «1,000» ya no se lee como 1. EncoreLab la rechaza y pide escribirla sin separador
    (1000) o con otra cantidad de decimales (1.0). «1.234,5» ahora vale 1234.5. Una hipótesis ya guardada con una meta
    así queda inconclusa, con una nota que dice cómo corregirla.
  - Una severidad «critica», «crítica», «critical» o «high» del segundo modelo cuenta como alta. Antes bajaba a media
    sin aviso. Una palabra desconocida queda en media y EncoreLab lo avisa.
  - Una columna como `valor_bruto` ya no se marca como dato personal por contener «rut». `rut_cliente`, `clienteRut` y
    `rutcliente` se siguen marcando.
  - `encorelab agents doctor` con una carpeta sin agentes ya no responde que todo está íntegro.
  - El inventario dice «ninguno detectado» cuando no encuentra puntos de entrada. Antes dejaba el título sin nada debajo.
  - En la ruta a la medida, si en la segunda vuelta quitas la etapa de la base de datos, «Esto entendí» ya no dice «y
    además la base de datos» ni ofrece sacar lo que ya sacaste.
  - Muchos conteos de uno se escriben ahora en singular: «1 hallazgo», «1 archivo», «1 manifiesto». Antes salía
    «1 hallazgos». También en `setup`, `init` y `update`: «1 agente instalado», «1 archivo nuevo». Algunos avisos siguen
    con las dos formas: «1 violación(es)».
  - La ayuda de `init` ahora explica `--chat-language`, `--doc-language` y `--doc-level`. Antes solo mostraba sus nombres.
  - `encorelab init` con la entrada cerrada (`<&-`) ya no termina en un error de Python. Tampoco una respuesta «²» en un
    menú, ni un número de miles de cifras: se vuelve a preguntar.
  - Las preguntas que terminan en `[S/n]` entienden más respuestas: «vale», «claro», «ok», «no, gracias», «cancelar». Antes todo lo que
    no era «s», «sí», «y» o «yes» contaba como un no. Una respuesta que no se entiende se vuelve a preguntar, hasta tres
    veces. Después sigue con la opción marcada y lo dice.
  - El puntuador de especificaciones ya no marca «logo» como palabra vaga ni descuenta dos veces «fácil de usar». Acepta
    también los títulos en español («3. Objetivos»). Nombrar una sección en un párrafo («los edge cases van más abajo») ya
    no baja la nota.
  - Los scripts que preparan datos para gráficos ya funcionan en Python 3.9.
  - `encorelab init --l ligero` sigue funcionando como atajo de `--level`, aunque ahora también exista `--lang`.
  - En Python 3.9 a 3.12, la lista de comandos de `encorelab --help` ya no empieza cada línea con dos espacios. Se ve igual
    que en Python 3.13.
  - En las instrucciones de los agentes: la plantilla de pruebas de paridad usa «Característica», que es la palabra
    que acepta Gherkin en español. Ya no se citan `/encore-documentation` ni `/encore-chronicler`, que no existen. Los
    niveles se escriben `esencial` y `detallado`. Se tradujeron restos de portugués. Los actos se numeran igual en
    todas partes: 0, I, II, III y IV. La plantilla de preguntas enseña el formato que el programa lee.
- **Lo que EncoreLab lee, listo para otros idiomas.** Lo que se ve en español no cambia. Cambia esto:
  - Una respuesta escrita entre comillas “así” e igual a lo decidido cuenta como confirmación, como ya pasaba con
    «así». Antes quedaba como un cambio.
  - `encorelab db` reconoce también nombres de columna en inglés y portugués: datos personales (`cpf`, `senha`,
    `telefone`), dinero (`preco`, `custo`) y fechas de auditoría (`dt_criacao`, `data_alteracao`, `creation_date`).
  - `recap --stage` acepta la etapa por su clave o por el nombre con que se muestra.
  - `resume --json` entrega `setup_changes` con la clave de cada campo (`route`, `objective`, `sample`) y no con su
    rótulo. Lo mismo vale para `pending_changes` en `.encorelab/setup.json`. Lo que guardó la 1.7.0 se sigue leyendo.
    Al revés no: una 1.7.0 no lee los cambios pendientes que anota esta versión. Los muestra con su clave y, con otro
    `init --force` hecho con la 1.7.0, los pierde.
  - Los archivos de la ruta a la medida guardan, junto a cada frase, un código (`notice_codes`, `stopped.cause`,
    `edits_allowed`). La frase sigue ahí: una 1.7.0 los lee igual.
  - Si `decisiones-piloto.md` o `questions.md` trae títulos que EncoreLab no reconoce, no lo reescribe y avisa. Así no
    se borra lo que la persona respondió ahí.
  - Un visto bueno que además nombra la otra alternativa ya no confirma la decisión. Con «¿Seguimos adelante o
    esperamos?» y «esperamos» decidido, «adelante» se vuelve a preguntar: antes quedaba confirmado lo contrario de lo
    que dijo la persona. Lo mismo si «adelante» está dentro de una opción que no se eligió («seguir adelante», con
    «esperar» decidido). No cubre todas las maneras de escribirlo: las que siguen como en la 1.7.0 están en
    `i18n/PROGRESO.md`. La opción escrita completa queda como un cambio, igual que antes.
  - Una pregunta que pide un dato y trae un texto antes («El legado no reembolsa. ¿Qué hacemos?») se trata igual que una
    que parte preguntando («¿Qué motor conviene?»): un «sí» a secas confirma lo decidido y un «no» a secas se vuelve a
    preguntar. Antes el «sí» se volvía a preguntar o, si lo decidido empezaba con «No,», quedaba como un cambio. Vale
    si la pregunta empieza con la palabra que pregunta, con su tilde, sola o después de «a», «en», «con», «de», «para»,
    «por», «desde», «hasta» o «sobre» («¿Qué…?», «¿En qué…?»). Con otra palabra delante («¿Y qué hacemos?») o sin la
    tilde sigue como en la 1.7.0.
  - Una pregunta que viene después de un texto y está escrita sin «¿» («El legado no reembolsa. Qué hacemos?») se
    reconoce como pregunta que pide un dato, si cumple la misma condición del comienzo y de la tilde. Ahí un «sí» o un
    «no» a secas se vuelve a preguntar, salvo un «sí» cuando lo decidido empieza con «Sí».
  - En la ruta a la medida, «Nada.» y «No.» con punto cuentan como «nada más», y «Sí.» o «No.» con punto valen como
    respuesta. El sí y el no se aceptan en español, inglés y portugués («yes», «sim», «não»).
  - Los nombres internos que EncoreLab cambia por palabras simples se leen bien también en inglés y en portugués.

## 1.7.0 · 2026-12-30

- **Ruta a la medida, la séptima ruta.** Para algo puntual, o cuando no sabes qué ruta tomar ni qué agentes usar.
  Escribes `/encorelab` con lo que necesitas, o `/encorelab medida`. EncoreLab te hace hasta 10 preguntas simples, de
  a una, te muestra lo que entendió y te propone una ruta corta, de 1 a 3 etapas, con una tabla: quién hace cada
  etapa, por qué está, qué recibe y qué entrega. Tú la aceptas, pides otra o la dejas.
  - Ejemplo: «tengo código fuente y solo quiero revisar la seguridad» da una sola etapa, la ronda de El Sereno.
    Antes de empezar, EncoreLab revisa tu sistema con un programa, sin IA: hace la lista de lo que hay (el
    inventario) y busca riesgos de seguridad conocidos (el escaneo). La base de datos entra solo si la pides.
  - **Pedir otra** guarda la propuesta rechazada con tu motivo, hace unas pocas preguntas más y propone una
    distinta, con una línea que dice qué cambió. No hay límite de vueltas. Si con tus respuestas la ruta sale igual,
    puedes dejarla con las mismas etapas: los agentes trabajan tomando en cuenta lo que pediste al rechazarla. Sin
    que tú lo elijas, una propuesta rechazada no se repite.
  - **Dos formas de recorrerla:** por etapas, con resumen y «continuar» en cada una, o todas las etapas seguidas, sin
    preguntas y con lo decidido anotado para que lo revises al final. No cambia el modo de tu proyecto.
  - **Se retoma** en cualquier punto, también a media entrevista, con `/encorelab` o «continuar». En una ruta por
    etapas, entre dos etapas, `/encorelab` muestra el resumen y espera tu «continuar».
  - **Al terminar** ves el resumen de la ruta, con lo que los agentes decidieron sin preguntarte, y respondes si se
    cumplió lo que querías. Con tu respuesta la ruta queda cerrada.
  - **Queda guardada** en `.encorelab/assisted-route.json`, que solo escribe EncoreLab, con una copia para leer en
    `_encore_sdd/ruta-a-la-medida.md`.
  - **Las decisiones son tuyas.** Aceptar, pedir otra, dejar la ruta, elegir cómo se recorre y decir al final si quedó
    bien: desde un asistente esos comandos se rechazan si no llevan `--by human`.
  - **Cada etapa se comprueba al cerrar:** la entrega tiene que ser del agente esperado, ser nueva y traer sus
    archivos. Si una etapa no puede terminar, la ruta se detiene y decides tú.
- **Lo que puede armar en esta versión.** Todas estas rutas pasaron las pruebas automáticas. La columna
  «Corrida real» dice, ruta por ruta, si además ya se recorrió entera con agentes de IA de verdad. Las que figuran
  «sin corrida real» todavía no, y pueden necesitar ajustes.

  | Necesitas | Lo arma con | Corrida real |
  |---|---|---|
  | Revisar si es seguro | El Sereno | sí |
  | Revisar la base de datos | El Bodeguero (si hay una base de datos) | sin corrida real |
  | Entender qué hace | El Sapo y la esencia del sistema | sin corrida real |
  | Entender una parte | El Sapo, El Viejo y El Sabueso, solo en esa parte | sin corrida real |
  | Ordenar el código por dentro | el inventario de calidad, y un especialista si pides los cambios | sin corrida real |
  | Que funcione más rápido | el inventario de calidad y el especialista en velocidad | sin corrida real |
  | Arreglar algo que falla | el registro de la falla, y su arreglo si pides los cambios | sí |
  | Saber qué tan probado está (solo diagnóstico) | El Sapo, y una inspección a fondo si es una parte | sin corrida real |
  | Ordenar la idea | el equipo de ideas | sí |
  | Dejar escrito qué debe hacer | el equipo de proyecto nuevo | sin corrida real |

  Dejarlo documentado, agregarle algo nuevo, construirlo desde una idea y renovarlo o pasarlo a otra tecnología no
  arman una ruta a la medida: la entrevista recomienda una de las seis (`forge`, `mejora`, `nuevo`, `evoluciona`,
  `rebuild` o `shift`).
- **Comandos nuevos.** `encorelab medida` muestra en qué va la ruta y `encorelab medida next`, el paso que toca. Lo
  demás (`answer`, `propose`, `check`, `accept`, `redo`, `start`, `close`) lo corre tu asistente. `mode` y `leave`
  también puedes correrlos tú en la terminal, con `--by human`. `encorelab rutas medida` explica la ruta en cualquier
  carpeta y `encorelab rutas` la nombra al final.
- **`encorelab init`.** Bajo «No sé: recomiéndame una ruta», dos líneas dicen qué hacer si lo tuyo es algo puntual.
  Con una ruta a la medida aceptada, `encorelab init --force` la nombra al terminar en vez de mandarte a abrir el
  ciclo. Con una a medio armar, avisa cómo seguirla. Si el archivo de la ruta está dañado, lo dice con la misma línea
  que `encorelab resume`.
- **Convivencia con el ciclo.** La ruta se arma antes de empezar un ciclo o cuando concluye. Con una ruta aceptada,
  `encorelab state advance` y `encorelab loop new` se rechazan hasta que termine o la dejes
  (`encorelab medida leave --by human`). `encorelab resume` muestra la ruta en lugar del mapa del ciclo,
  `encorelab mode` dice cómo se recorre y `encorelab state show` trae en `mode` su equivalente (`paso` o `etapa`)
  mientras dure. Cuando la ruta ya terminó, `encorelab resume` lo cuenta en una línea, antes del mapa del ciclo,
  hasta que empieces un ciclo u otra ruta.
- **Cambios que puedes notar si ya usabas EncoreLab:**
  - `encorelab rutas <nombre>` con un nombre que no existe termina su mensaje con «· además: medida», y la ayuda de
    ese argumento nombra `medida`.
  - En Claude Code, el bloqueo protege un archivo más: `.encorelab/assisted-route.json`.
  - Después de una ruta terminada, `encorelab recap` agrega una línea con sus etapas hasta que empieces otra.
  - `encorelab facts` ya no termina con un error en un repositorio git que todavía no tiene commits.
  - `encorelab state show` trae una clave nueva, `answer_mode`: `file` en etapa autónoma y `chat` en los demás modos.
- **Seis agentes a pedido guardan su entrega con su nombre actual.** `encore-greenfield`, `encore-performance`,
  `encore-persona-researcher`, `encore-migration-designer`, `encore-requirements-quality` y `encore-forward-resume`
  todavía mandaban guardar el handoff con el nombre anterior a la 1.6.
- **Límites conocidos de la ruta a la medida.** Los cambios en tu código quedan preparados y sin aplicar, salvo que
  lo permitas tú, a mano y antes de que empiece la etapa que los hace, en `.encorelab/config.json`. Se lleva una
  ruta a la vez. «Qué tan probado está» es solo diagnóstico. «Que funcione más rápido» mide la mejora solo si el
  proyecto se puede ejecutar; si no, la deja dicha, sin medir. No está en el paquete para claude.ai, el que arma
  `encorelab export claude-ai`. Dentro de un asistente, que decidiste tú queda anotado: EncoreLab no puede comprobar
  quién escribió. La lista completa está en [Rutas recomendadas](docs/RUTAS.md#límites-de-esta-versión).
- **Para actualizar:** `encorelab upgrade` y después `encorelab update` en cada proyecto. Hasta entonces, el
  `/encorelab` de ese proyecto no conoce la ruta a la medida. `encorelab update` renueva los agentes y el bloque de
  EncoreLab en `CLAUDE.md` o `AGENTS.md`. El estado del ciclo, la memoria y tus documentos no cambian. En un proyecto
  con un ciclo a medio camino, la ruta a la medida queda disponible cuando el ciclo concluya. `encorelab resume` y
  `encorelab doctor` avisan si falta actualizar. Si un equipo comparte el proyecto, conviene que todos pasen a la
  1.7: una versión anterior no conoce la ruta a la medida.

## 1.6.0 · 2026-12-22

- **Tarjetas en pantalla.** Al cerrar cada fase, cada etapa y el ciclo, el kernel arma una tarjeta y el agente la
  muestra tal cual, en los tres modos. Lo que ya quedaba en los archivos sigue quedando: esto se agrega.
  - La de **fase** trae qué hizo, archivos, claims, decisiones, lo pendiente, la duración y lo que sigue.
  - La de **etapa** resume todas sus fases y agrega lo que midió el kernel: Fiscales, base de datos y seguridad. En piloto
    automático es además el aviso de que se pasó de una etapa a otra, sin detenerse.
  - La del **ciclo** trae una fila por etapa, el total, dónde quedó el producto, cómo ejecutarlo y el siguiente paso.
  - `encorelab recap`, nuevo, las vuelve a mostrar: la última, la de una etapa (`--stage Forja`) o el ciclo (`--cycle`).
    Todas quedan en `_encore_sdd/memoria/resumen-etapas.md`.
  - El handoff de la entrega acepta `run`: cómo se ejecuta lo construido. Sale en la tarjeta del ciclo.
- **El cierre nombra el siguiente paso de tu ruta, y por qué.** Después de `forge`, `/encoreloop evolve` abre el ciclo
  que construye a partir de la documentación. Después de una ruta que construye, abre el siguiente encore y la Forja se
  reutiliza: el cierre ya no deja espacio para recomendar `/encoreforge` otra vez. Lo dicen la tarjeta del ciclo,
  `encorelab resume` y el piloto automático.
- **Rutas recomendadas.** `encorelab rutas`, nuevo, muestra los seis escenarios con su camino por etapas y lo que se
  puede hacer después del ciclo. `encorelab rutas <ruta>` detalla una: comandos, fases, quién trabaja, el modo que
  conviene y lo que sigue. El camino se calcula con las mismas piezas que mueven el ciclo, así que lo que se muestra es lo
  que el kernel va a recorrer. Funciona en cualquier carpeta; dentro de un proyecto marca la ruta que lleva.
  - La página nueva [Rutas recomendadas](docs/RUTAS.md) lo explica con ejemplos: de una idea a un prototipo, de un legado
    a una versión modernizada en uno o dos ciclos, y los equipos a pedido que se conectan con el ciclo
    (`/encore-brainstorm` antes de la Idea, `/encore-migrate` dentro del Giro, `/encore-forward` entre ciclos).
  - `encorelab init` muestra tu ruta completa al terminar: las etapas que vienen y el comando de cada una.
  - En la entrevista, «¿Desde dónde partes?» ofrece **No sé: recomiéndame una ruta**. Con tres preguntas propone una, y
    es la forma de llegar a `shift` sin conocer su nombre.
  - La Brújula muestra la ruta por etapas en el resumen del brief.
  - `/encore-brainstorm` termina apuntando a `/encoreidea`, y La Brújula y El Inventor leen su decisión como la idea ya
    enmarcada.
- **Un comando por etapa.** `encorelab resume` y las tarjetas nombran el comando de la etapa también en las fases de
  base de datos y de seguridad: `/encoreforge`, `/encoreshift` o `/encorebuild`. `/encoredatos` y `/encoresereno` siguen
  existiendo para correrlas sueltas.
- **Otra vuelta de una idea.** En la ruta `nuevo`, `/encoreloop evolve` abre la siguiente vuelta sobre lo ya construido.
  El Inventor escribe qué cambia en `ideacion/vuelta-NN.md` y actualiza solo las specs que toca; el kernel no cierra la
  Idea sin ese documento. Una ruta que parte de un sistema (`mejora`, `evoluciona`, `rebuild`, `shift`) ya no puede
  construir encima del único código del proyecto: `encorelab brief validate` pide otra carpeta en `target_path`.
- **`encorelab facts` deja fuera la versión nueva.** La carpeta donde se construye ya no cuenta como módulo del
  sistema, salvo que sea el único código del proyecto. El comando dice cuál de los dos casos aplicó.
- **`/encorenew` ahora es `/encoreidea`.** El nombre anterior se confundía con «nuevo proyecto». No queda un alias:
  `encorelab update` en cada proyecto y `encorelab setup` en tu computador retiran el comando antiguo. Si lo habías
  modificado, lo conservan y te avisan.
- **Seis agentes a pedido cambian de nombre**, porque chocaban con comandos del ciclo: `encore-new` pasa a
  `encore-greenfield`, `encore-resume` a `encore-forward-resume`, `encore-optimize` a `encore-performance`,
  `encore-designer` a `encore-migration-designer`, `encore-researcher` a `encore-persona-researcher` y `encore-quality` a
  `encore-requirements-quality`. `encorelab update` retira los anteriores.
- **`encore-reconstructor` pasa a los agentes a pedido**, en el equipo de migración. Dentro del ciclo, la versión nueva
  la construye El Maestro Técnico en `/encorebuild`. Los principales son ahora 30 y los extendidos 64; el total sigue en 96.
- **Una sola esencia.** `/encore-extract-soul` escribía `soul.md` y otros agentes lo buscaban en otra carpeta. Ahora hay
  un solo documento, `_encore_sdd/esencia.md`: el extractor deja ahí un borrador exprés marcado como tal, El Escribano
  lo completa con evidencia y el kernel no cierra la fase mientras siga siendo borrador. Los agentes de calidad, de ideas
  y de documentación leen ese archivo; en un proyecto anterior a la 1.6 siguen aceptando `soul.md`.
- **`/encore-agents-help`, reescrito.** Parte por los comandos de cada etapa y por la ruta que conviene, en vez de la
  secuencia heredada, y dice cuándo llamar a cada equipo a pedido.

## 1.5.1 · 2026-12-21

- **Tú eliges cómo trabajar.** La última pregunta de `encorelab init` es qué hacer con las dudas del camino. Si el
  proyecto se preparó solo, te la hace La Brújula al empezar.
  - **Paso a paso** (`paso`): por etapas y preguntándote solo lo decisivo. Lo que puede esperar se decide, se anota y el
    trabajo sigue. Antes los agentes preguntaban también lo menor y ofrecían pausas a mitad de etapa.
  - **Etapa autónoma** (`etapa`), nueva: cada etapa corre sola, sin preguntas, y se detiene al cerrar.
  - **Piloto automático** (`piloto`): todas las etapas seguidas, como hasta ahora.
  - Por etapas, al cerrar una, `encorelab state advance` lo dice y nombra el comando de la siguiente.
  - Se cambia con `encorelab mode paso|etapa|piloto` y, en scripts, con `encorelab init --mode`. Para salir del piloto
    automático con un ciclo en curso, agrega `--by human`.
  - En Claude Code, el bloqueo de preguntas vale también en etapa autónoma. Ahí el aviso para no terminar antes de tiempo
    actúa cuando la etapa ya empezó: cuando cerró una de sus fases o el agente de la fase anotó un avance con
    `encorelab state checkpoint`.
  - Si tu proyecto tenía `answer_mode=file`, esa preferencia de no detenerte por dudas ahora se llama etapa autónoma y se
    mantiene. Para que te vuelvan a preguntar: `encorelab mode paso --by human`.
- **Respondes en el archivo.** Cada decisión por revisar de `memoria/decisiones-piloto.md` trae una línea «Tu respuesta».
  Escribes `ok` o lo que corresponde, en las líneas que necesites, guardas y vuelves a `/encorelab`. También lo aplican
  `encorelab decide review --from-file --by human` y `/encoreloop evolve`.
  - Lo que escribes se conserva tal cual aunque el archivo se vuelva a generar, igual que las respuestas de
    `questions.md`. `encorelab resume` avisa si hay respuestas ahí sin aplicar y ningún agente puede suponer lo que ya
    respondiste. Si respondes algo que ya se había supuesto, esa decisión queda cambiada y por aplicar.
  - Una respuesta que no se entiende no se aplica: queda en el archivo y te lo dice. Con «no sé» o «pendiente», la
    decisión sigue pendiente. Confirmar todas de una vez (`--ok --pending`) deja fuera las que respondiste con otra cosa.
  - Por etapas, lo que corriges se aplica antes de la etapa siguiente y el agente lo marca con `encorelab decide applied`,
    nuevo. Sin esa marca, la entrega no deja cerrar el ciclo. En piloto automático se aplica en el siguiente encore.
  - Desde un asistente, `encorelab decide review` pide `--by human` en los tres modos. Antes, paso a paso no lo pedía.
  - `encorelab update` agrega «Tu respuesta» al archivo de un proyecto que viene de una versión anterior.
- **`encorelab upgrade`**, nuevo: revisa si hay una versión nueva del programa y la instala con pipx o uv, según cómo lo
  instalaste. `--check` solo revisa. En Windows, y si no se instaló con pipx o uv, muestra el comando exacto.
- **`encorelab init --force`, arreglado.**
  - El nivel que eliges ahora sí cambia la profundidad del trabajo. Antes se guardaba y el ciclo seguía con el anterior.
  - La forma de trabajar también se puede cambiar ahí. Antes la respuesta se ignoraba.
  - Propone lo que ya habías respondido, también lo que confirmaste en el brief y el no al bloqueo de Claude Code. Antes
    volvía a los valores de fábrica.
  - Si el brief ya está cerrado, avisa qué cambios quedan para el ciclo siguiente y se los recuerda a La Brújula.
- **Documentación.** Nuevos [EncoreLab en 4 pasos](docs/EN-4-PASOS.md) y [guía de los 96 agentes](docs/AGENTES.md), con
  los 28 del flujo estándar, los 3 de apoyo y los 65 que se llaman a pedido.
- **Arreglos menores.** El Viejo retoma las unidades pendientes donde quedaron (buscaba su avance con otro nombre). El
  Vitrinero encuentra la guía `frontend-design` aunque no esté instalada en el proyecto, y también el sistema de diseño
  que ya se había extraído (lo buscaba en otra carpeta). `/encoreresume` continúa de inmediato, sin preguntar si sigue.
  `encorelab agents install` sin `--engine` usa los asistentes del proyecto; antes instalaba siempre para Claude Code.
  Cancelar con Ctrl-C o tener `state.json` dañado se explica en una línea.

## 1.5.0 · 2026-12-21

- **Instalación.**
  - Instalador de una línea: `install.sh` (macOS y Linux) e `install.ps1` (Windows). Usa pipx si lo tienes y, si no,
    uv, que no necesita que instales Python. No pide permisos de administrador.
  - Volver a correrlo actualiza, también si antes fijaste una versión. Corre `encorelab setup` con el comando recién
    instalado, avisa si hay otro `encorelab` antes en tu PATH y pide una terminal nueva cuando hace falta.
  - Con `sudo` se detiene y te pide repetir sin él. Si PyPI todavía entrega una versión anterior a la 1.5, lo dice y
    te indica cómo seguir.
  - Opciones por variable de entorno: `ENCORELAB_VERSION`, `ENCORELAB_INSTALLER`, `ENCORELAB_NO_SETUP`,
    `ENCORELAB_DRY_RUN`, `ENCORELAB_SOURCE` y, en `install.sh`, `ENCORELAB_ALLOW_ROOT`.
  - `encorelab setup`, una vez por computador: deja `/encorelab`, `/encoreauto` y `/encorenew` en
    `~/.claude/skills/` y `~/.agents/skills/`, disponibles en cualquier carpeta. Antes había que correr
    `encorelab init` en cada proyecto para que el asistente reconociera el comando.
  - `setup` no pisa un comando que modificaste ni uno que no instaló: dice cuál y termina con código 1.
    `setup --force` lo reemplaza y guarda antes una copia en `~/.encorelab/respaldos/`. Esos tres comandos se renuevan
    solos al cambiar la versión del paquete y nunca bajan de versión.
  - La primera vez que los usas en un proyecto, lo preparan solos. `encorelab init` sigue para quien quiera responder
    el asistente de siete pasos. Sin terminal interactiva instala todo con los valores por defecto; el init mínimo
    queda en `--bare`. Nuevo `--secondary auto`: usa el segundo modelo instalado, si hay.
  - `encorelab init` se niega en tu carpeta de usuario, en la raíz del disco y dentro de otro proyecto con EncoreLab
    (para un monorepo: `--nested`). En un proyecto ya preparado te manda a `encorelab update`.
  - `encorelab update` pone al día los agentes, el bloqueo y las reglas de un proyecto sin tocar el ciclo ni lo que
    editaste. Opciones: `--claude-hook`, `--no-claude-hook` y `--downgrade`. No toca un proyecto de un kernel más nuevo.
  - Si el proyecto ya tenía `.claude/settings.json`, EncoreLab no lo modifica: muestra la entrada para pegar y el
    bloqueo queda pendiente hasta que lo resuelvas.
  - `encorelab doctor` describe tu computador, los comandos de usuario y el proyecto, y termina con código 1 si hay
    algo que arreglar. `encorelab agents show <agente>` muestra las instrucciones de un agente.
  - Nueva [guía de instalación](docs/INSTALACION.md): requisitos, paso a paso por sistema, opciones del instalador,
    actualizar, desinstalar y problemas frecuentes.
- **Piloto automático.**
  - En `/encoreauto` el agente no se detiene a consultar. Cuando falta un dato lo busca en lo escrito y en la
    evidencia; si no está, elige la opción que mejor sirve al objetivo y a las métricas del brief, y sigue. En
    seguridad, dinero y datos manda la opción conservadora.
  - Cada decisión queda registrada con `encorelab decide add` (pregunta, opciones, elegida y motivo) en
    `_encore_sdd/memoria/decisiones-piloto.md`. Se revisan con `encorelab decide list` y `encorelab decide review`:
    `--ok` para una, varias o todas las que faltan (`--pending`), y `--change "…"` para corregir.
  - Lo que corriges se aplica en el siguiente encore y se ve con `encorelab decide list --to-apply`.
  - Lo irreversible nunca se decide por ti: escribir fuera de las carpetas de EncoreLab, datos o bases reales,
    aceptar riesgos de seguridad o de base de datos, forzar una compuerta o cambiar el modo.
  - Quién firma: con el piloto en marcha, los comandos que son solo de la persona piden `--by human`.
  - `encorelab mode` dice en qué modo estás. `encorelab mode piloto` lo enciende y volver a paso a paso es
    `encorelab mode paso --by human`: un agente no puede apagar el piloto para firmar por ti.
  - En Claude Code el hook bloquea las preguntas mientras el piloto está activo y, si el agente intenta terminar a
    medio ciclo sin aterrizar, le pide una vez que siga. En Codex y Gemini CLI la regla va en sus instrucciones.
  - El Bodeguero no pide datos de la base en piloto: lo que puedes aportar queda como opcional. Las hipótesis
    manuales abiertas no frenan la entrega; quedan para ti.
  - El registro de decisiones guarda una copia (`.encorelab/decisions.json.bak`) y no se sobrescribe si está dañado.
- **Windows, macOS y Linux.**
  - GitHub Actions corre las pruebas en Ubuntu 24.04 y 26.04, macOS 26 y Windows Server 2025, y una instalación real
    con pipx y con uv en Ubuntu 26.04, macOS 26 y Windows Server 2025. En Windows, la primera instalación corre en
    Windows PowerShell 5.1 y se repite en PowerShell 7. El detalle está en la
    [guía](docs/INSTALACION.md#sistemas-y-versiones-probadas).
  - Salida en UTF-8 al redirigir a un archivo o a otra herramienta, colores solo cuando la consola los entiende,
    rutas guardadas siempre con `/` y huellas del instalador que no cambian con el fin de línea (CRLF).
  - Los archivos que edita una persona (`config.json`, `brief.json`, `state.json`, `parity.json` y los manifiestos de
    dependencias) se leen también con BOM o en UTF-16, que es lo que escriben el Bloc de notas y Windows PowerShell 5.1.
  - `claims add --evidence` acepta rutas con letra de unidad y con `\`.
  - Los comandos que `encorelab db` propone para traer la estructura no usan tuberías ni redirecciones: sirven igual
    en PowerShell, cmd y bash.
  - Al vencer el tiempo de un fiscal o de un lado de la paridad se termina el proceso completo, no solo el lanzador.
    Si cancelas `encorelab`, también.
  - `encorelab facts` ya no falla ni se queda esperando al leer el historial de git.
- **Paridad e hipótesis.**
  - `encorelab parity` queda en verde solo si corrieron todos los lados y pasan todos los escenarios. Si un lado no
    se puede ejecutar, queda en rojo y dice cuál faltó y por qué.
  - `encorelab parity --side <lado>` es una comprobación parcial (`✓ parcial`). Los escenarios que son solo del otro
    lado se listan como no aplicables. La compuerta de entrega no la acepta.
  - Un `parity.json` mal escrito da una línea con el motivo y código de salida 2. Nueva clave opcional por lado,
    `"encoding"`, para un lado que no escribe su salida en UTF-8.
  - La paridad encuentra los lanzadores `.cmd` en Windows. `python3` y `python` valen igual: si el que escribiste no
    existe, usa el otro y lo avisa en el informe.
  - `encorelab hypothesis add` rechaza un objetivo relativo (`-30%`) que nunca se podría medir, como en la ruta
    `nuevo` o sin línea base: pide uno absoluto.
  - Las hipótesis con métrica `parity.*` quedan inconclusas hasta una corrida completa de la paridad.
  - En piloto automático la compuerta de arquitectura pide una hipótesis con una métrica que mida el kernel. El
    piloto puede retirar una que el kernel no pudo medir (`--result descartada --by piloto`), nunca confirmarla.
- **Los Fiscales.**
  - Reciben el prompt por la entrada estándar y se lanzan con la ruta real del ejecutable (`codex.cmd`, `claude.cmd`):
    funcionan con los CLI que npm instala en Windows.
  - Cambiaron los comandos por defecto: `claude -p …`, `codex exec … -` y `gemini`, sin el prompt como argumento.
  - Una plantilla propia con `"{prompt}"` en `review_engines` sigue funcionando. La excepción es Windows con un `.cmd`
    o un `.bat`: el kernel la rechaza y te pide quitar `"{prompt}"`.
  - `encorelab review prompt --out <archivo>` guarda el prompt sin depender de redirecciones ni de `/tmp`.
  - En macOS y Linux, un fiscal que intenta preguntar algo en la terminal falla de inmediato en vez de esperar.
- **Hook y plugin.**
  - El bloqueo de Claude Code se registra como `encorelab hook policy`: el mismo comando en bash, Git Bash y
    PowerShell, sin depender de `python3`. Nuevo `encorelab hook stop`, para el piloto automático.
  - Protege seis registros del kernel en `.encorelab/`: `config.json`, `hypotheses.json`, `decisions.json` y, nuevos,
    `state.json`, `security-accepted.json` y `db-accepted.json`. El motivo del bloqueo nombra el comando que
    corresponde. Nuevos `encorelab state set-next <carpeta>` y `encorelab state set campo=valor`.
  - Compara las rutas como las compara el disco: sin distinguir mayúsculas en macOS y Windows, con rutas al estilo
    Git Bash y patrones con `\`. Si el propio bloqueo falla, niega la escritura.
  - En una carpeta sin `.encorelab/` no bloquea nada. Un nombre de hook que esta versión no conoce termina sin error.
  - El plugin de `encorelab export plugin` cambió de forma: `bin/encorelab`, `bin/encorelab.cmd`,
    `scripts/policy-hook.sh`, `lib/run.py` y `.gitattributes`. En Windows necesita Git para Windows (Git Bash).
  - El bloqueo existe solo en Claude Code. En Codex y Gemini CLI la regla va escrita en `AGENTS.md` o `GEMINI.md`.
- **Correcciones.**
  - `encorelab agents uninstall` ya no borra lo que escribiste después del bloque de EncoreLab en `CLAUDE.md` o
    `AGENTS.md`. De un `.claude/settings.json` que editaste quita solo las entradas de EncoreLab.
  - En `CLAUDE.md`, `AGENTS.md` y `GEMINI.md` EncoreLab cambia solo su bloque y conserva el fin de línea. Si ya
    tenías un `AGENTS.md`, el `CLAUDE.md` que crea empieza con `@AGENTS.md`.
  - Una carpeta sin permiso de escritura ya no termina en un error sin explicar: el comando dice cuál es.
  - Las evidencias selladas con la 1.4 siguen verificando sin volver a sellarlas.
  - El ejemplo `js-a-python` exige `node` y lo comprueba al empezar.
- **Si vienes de la 1.4.**
  - Después de actualizar el paquete, corre `encorelab setup` una vez (el instalador de una línea ya lo hace) y
    `encorelab update` en cada proyecto.
  - En un proyecto compartido, actualicen todos el kernel antes de correr `encorelab update`. Con un kernel 1.4 el
    comando `encorelab hook` no existe y Claude Code le bloquea a esa persona toda escritura y toda pregunta.
  - La paridad ya no sale en verde cuando un lado no corrió. Una corrida con `--side` es parcial: la entrega pide
    `encorelab parity` sin `--side`. Los escenarios que son solo del otro lado ya no cuentan como fallos.
  - La paridad envía `input` a cada lado como JSON solo ASCII (`\uXXXX`). Un lado que leía los bytes sin interpretar
    JSON puede ver una diferencia.
  - En piloto automático con el ciclo en marcha, `decide review`, `claims answer`, `hypothesis close`,
    `review decide`, `security accept` y `db accept` piden `--by human`, también en tu propia terminal. Volver a paso
    a paso es `encorelab mode paso --by human`, y `encorelab state advance --force` se rechaza.
  - Los comandos por defecto de Los Fiscales cambiaron. Tu plantilla con `"{prompt}"` sigue sirviendo, salvo en
    Windows con un `.cmd` o un `.bat`.
  - En Claude Code ya no se puede editar `.encorelab/state.json` a mano: una skill propia que lo hacía debe usar
    `encorelab state`.
  - `encorelab init --force` ya no reinicia el ciclo: reinstala los agentes y conserva la fase y las decisiones.
  - `encorelab update` sin `.encorelab/manifest.json` (un proyecto creado con `init --bare`) ya no instala nada.
  - `encorelab state show` en una carpeta sin proyecto responde `{"initialized": false}` y termina con código 1.
    `encorelab setup --status` y `encorelab doctor` terminan con código 1 cuando hay algo que arreglar.
  - Para quien lee `--json`: en `encorelab db`, `requests[0]` es una frase y los comandos empiezan en `requests[1]`.
    En `security-accepted.json` y `db-accepted.json`, quien firma queda como `"by": "human"`.

## 1.4.0 · 2026-12-20

- **Todo en español.** Las 63 skills heredadas de Reversa (portugués) y las skills de diseño Impeccable y
  frontend-design (inglés) están traducidas: instrucciones, referencias, plantillas, schemas y prompts de agentes.
  - Carpetas y archivos renombrados: `encore-arquitectura-3d`, `encore-sello-generativo`, `interactividad.md`,
    `layouts-complejos.md`.
  - Marcadores y valores internos unificados en español: `[DUDA]`, `🟡 PLANIFICADO`, la escala 🟢 FIRME ·
    🟡 AL OJÍMETRO · 🔴 CACHO, etapas (`coding-en-progreso`), estados y los campos del equipo de precios
    (`precio_minimo`, `costo_directo`, `suscripcion`…).
  - Las skills vendorizadas indican al inicio de cada archivo que fueron traducidas (Apache-2.0); su código no cambia.
- **Hipótesis verificables** (Método Encore, tiempo 2): `encorelab hypothesis add|list|check|close`.
  - Cada cambio importante se declara como "si hacemos X, entonces Y", con una métrica y un objetivo.
  - El kernel mide solo `quality.*` (con objetivo relativo al legado, como `-30%`), `parity.ratio`,
    `security.open_blocking` y `db.open_high`. Lo que vive fuera del sistema es `manual` y lo cierra una persona
    con `--note`.
  - Compuertas: `arquitectura` no cierra sin al menos una hipótesis (salvo ruta `forge`); `entrega` no cierra con
    hipótesis abiertas o inconclusas y vuelve a medirlas en vez de confiar en el estado guardado. Una **refutada sí
    entrega**: es aprendizaje.
  - Las tareas ODD pueden citar `· hipotesis: H-001` y `odd check` comprueba que exista.
  - El hook bloquea que un agente edite `.encorelab/hypotheses.json` a mano.
  - Al abrir un encore, las hipótesis del ciclo se archivan y quedan en `memoria/aprendizajes.md`.
  - El ejemplo `js-a-python` declara dos hipótesis: una se confirma (paridad 29/29) y otra se refuta (la complejidad
    por función subió 21,5 %), para mostrar que refutar también es resultado.

## 1.3.0 · 2026-12-20

- **El Bodeguero** (`encore-dba`, `/encoredatos`), DBA experto que reemplaza a `encore-data-master`:
  - fase `datos` en la Forja: motor, esquema, diagrama, diccionario, reglas que viven en la base y diagnóstico de lo
    bueno y lo malo; pide a la persona el esquema **sin datos** con el comando exacto de su motor;
  - fase `datos-objetivo` después de la arquitectura: modelo nuevo con buenas prácticas, `mapeo.json` con destino para
    cada tabla antigua, migración como código, validación y vuelta atrás;
  - guías por familia: relacional, documental, clave-valor, búsqueda, analítica, vectorial y grafos.
  - `encorelab db [--target]` y `encorelab db accept`: detecta motores y ORMs, lee DDL y migraciones, marca problemas
    típicos (tablas sin clave primaria, claves foráneas sin índice, dinero en `float`, datos sensibles) y hace las
    compuertas. Ambas fases se omiten si el sistema no tiene base (brief `database: false` o sin indicios).
- **Memoria para retomar con «continuar»**: el avance a mitad de fase (`state checkpoint`) queda en la bitácora; las
  respuestas a los cachos quedan en `memoria/respuestas.md`; `encorelab resume` muestra el avance en curso, los cachos
  pendientes y respondidos, y el modo (piloto o paso a paso). Los agentes retoman cuando la persona escribe solo
  «continuar» o «sigue».

## 1.2.0 · 2026-12-20

- **Cinco caminos de entrada** (`route` del brief y pregunta del asistente): `nuevo` (idea → producto nuevo, con
  `/encorenew` y El Inventor), `mejora` (idea sobre un sistema existente, acotada a un `scope` y siempre en una copia
  aparte), `forge` (entender y especificar), `evoluciona` (misma tecnología, paridad obligatoria) y `rebuild`
  (tecnología mejor; `shift` sigue disponible). `encorelab init --route … --idea …`.
- **Esencia del sistema**: `_encore_sdd/esencia.md` (propósito, usuarios, capacidades, datos, decisiones fundadoras,
  qué conservar) es obligatoria para cerrar la generación o la ideación.
- **El Sereno**, agente y etapa de ciberseguridad (`/encoresereno`): `ronda` revisa el legado y alerta sin tocarlo;
  `control` revisa el código nuevo y bloquea la entrega con hallazgos críticos o altos abiertos.
  `encorelab security [--target]` y `encorelab security accept <id> --note …` (solo una persona acepta un riesgo).
- **Memoria compartida**: el kernel escribe `_encore_sdd/memoria/bitacora.md`, `decisiones.md` y
  `.encorelab/resume.json` en cada cambio de fase; los handoffs aceptan `decisions`. `encorelab resume` y
  `/encoreresume` retoman después de `/clear`.
- Instalación limpia: el agente obsoleto sale del paquete (queda en `archive/` del repositorio) y una prueba impide
  que el paquete lleve histórico, ejemplos o documentos.

## 1.1.2 · 2026-12-20

- Identidad en verde: logo, banner, captura, imagen para redes y el color del asistente `encorelab init`.

## 1.1.1 · 2026-12-20

- Identidad visual: logo, banner, captura del asistente e imagen para redes (`docs/assets/`).
- README rediseñado para GitHub y PyPI: beneficios, instalación en dos líneas, preguntas frecuentes y hoja de ruta.

## 1.1.0 · 2026-12-20 (primera versión en PyPI)

- `encorelab init`: asistente de instalación en modo texto (proyecto, empresa, modelo primario y secundario,
  nivel ligero/completo/detallado, paso a paso o piloto automático). `encorelab` sin argumentos muestra el menú.
- `/encoreauto`: piloto automático que corre el ciclo completo y solo se detiene si algo bloquea.
- Niveles de confianza con nombre chileno: 🟢 Firme · 🟡 Al ojímetro · 🔴 Cacho (los valores internos no cambian;
  la CLI acepta `firme`, `ojimetro`, `cacho`).
- Los Fiscales se complementan: ronda de complemento en ambos sentidos tras la reconciliación.
- `encorelab usage`: tiempo por fase, llamadas y tokens de los fiscales y, con `--claude`, tokens reales de las
  sesiones locales de Claude Code. `handoff.usage` opcional para otros harness.
- Ejemplo real `examples/gilded-rose-e2e` (dos ciclos, Claude + Codex).

## 1.0.0 · 2026-12-19

- EncoreLab nace de Reverso 2: cuatro actos y un encore (`/encorelab`, `/encoreforge`, `/encoreshift`,
  `/encorecraft`, `/encorebuild`, `/encoreloop`), brief con BOI, Fiscales duales, ODD verificado, paridad, calidad
  antes/después, plugin de Claude Code y skill para claude.ai.
