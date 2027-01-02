<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/AGENTES.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/AGENTES.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/AGENTES.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Los 96 agentes de EncoreLab

Esta guía explica cada agente: cómo se llama, qué hace, cuándo se usa, qué necesita y qué deja. También separa los que
trabajan solos dentro del ciclo de los que llamas tú cuando los necesitas. Para saber qué comandos usar y en qué orden
según lo que quieres lograr, mira las [rutas recomendadas](RUTAS.md).

**Son 96 en total y no hay otros.** Una prueba automática compara esta lista con los agentes que trae el paquete.

| Grupo | Cuántos | Quién los llama |
|---|---:|---|
| [En el flujo estándar](#en-el-flujo-estándar) | 28 | EncoreLab, en cada etapa. Tú solo escribes el comando de la etapa |
| [De apoyo](#de-apoyo) | 3 | Tú, en cualquier momento del ciclo. `/encorecraft` también puede usar `impeccable` |
| [A pedido](#a-pedido) | 65 | Tú, cuando los necesitas. Ninguna etapa del ciclo los usa. La [ruta a la medida](RUTAS.md#la-ruta-a-la-medida) usa algunos como etapa |

## Cómo llamarlos

- En **Claude Code** y **Gemini CLI** escribe `/` y el nombre, por ejemplo `/encore-debugger`. En **Codex**, `$encore-debugger`.
- En el flujo normal no necesitas llamar a ninguno por su nombre: `/encorelab` te dice qué etapa toca.
- `encorelab init` instala los 30 principales. Los otros 66 (64 extendidos, más `impeccable` y `frontend-design`) se
  agregan respondiendo que sí en la entrevista, o después, desde la carpeta del proyecto:

  ```bash
  encorelab agents install
  ```

  Los deja en los asistentes que el proyecto ya usa. Para otro, agrega `--engine claude-code`, `--engine codex` o
  `--engine gemini-cli`. Para agregar solo un equipo o un agente: `encorelab agents install --only bugs` o
  `--only encore-docs`.
- `encorelab agents show <agente>` muestra las instrucciones completas de uno.

Lo que un agente te pregunta depende de [cómo elegiste trabajar](MANUAL.md#cómo-prefieres-trabajar). Donde una ficha dice
«en piloto automático», vale también para la etapa autónoma: en ninguno de los dos se te pregunta nada en el camino.

## En el flujo estándar

Estos 28 hacen el ciclo completo. 10 son comandos, que conducen el trabajo, y 18 son especialistas, que lo hacen.

| Etapa | Para qué | Comando | Especialistas, en orden |
|---|---|---|---|
| **Preflight** | Acordar el objetivo y el camino | `/encorelab` | [`encore-strategist`](#encore-strategist--la-brújula) |
| **Idea** | Solo si partes de una idea, sin sistema anterior (ruta `nuevo`) | `/encoreidea` | [`encore-inventor`](#encore-inventor--el-inventor) |
| **Forja** | Entender el sistema actual y dejarlo escrito con evidencia | `/encoreforge` | [`encore-scout`](#encore-scout--el-sapo), [`encore-visor`](#encore-visor), [`encore-archaeologist`](#encore-archaeologist--el-viejo), [`encore-detective`](#encore-detective--el-sabueso), [`encore-cartographer`](#encore-cartographer--el-topógrafo), [`encore-ux-researcher`](#encore-ux-researcher--el-copuchento), [`encore-dba`](#encore-dba--el-bodeguero), [`encore-writer`](#encore-writer--el-escribano), [`encore-reviewer`](#encore-reviewer--los-fiscales), [`encore-optimizer`](#encore-optimizer--el-segundo-de-los-fiscales), [`encore-sereno`](#encore-sereno--el-sereno) |
| **Giro** | Diseñar la versión nueva: arquitectura, tecnología, base de datos y plan | `/encoreshift` | [`encore-architect`](#encore-architect--el-maestro), [`encore-dba`](#encore-dba--el-bodeguero) |
| **Oficio** | Diseñar la experiencia y las pantallas, solo si hay interfaz | `/encorecraft` | [`encore-ux-researcher`](#encore-ux-researcher--el-copuchento), [`encore-design-system`](#encore-design-system), [`encore-ui-designer`](#encore-ui-designer--el-vitrinero), [`frontend-design`](#frontend-design) |
| **Obra** | Construir, revisar la seguridad y entregar | `/encorebuild` | [`encore-developer`](#encore-developer--el-maestro-técnico), [`encore-sereno`](#encore-sereno--el-sereno), [`encore-reviewer`](#encore-reviewer--los-fiscales) |
| **Encore** | La siguiente vuelta de mejora | `/encoreloop` | [`encore-strategist`](#encore-strategist--la-brújula) con `evolve`, [`encore-reviewer`](#encore-reviewer--los-fiscales) con `fiscales` |
| **Todas las etapas** | Correr el ciclo completo sin preguntas | `/encoreauto` | todos los anteriores |

La tabla nombra el comando que corre cada etapa. Los otros dos, `/encoredatos` y `/encoresereno`, conducen la base de datos
y la seguridad dentro de la Forja, el Giro y la Obra: no necesitas escribirlos.

Un especialista puede trabajar en más de una etapa: `encore-dba` entiende la base actual en la Forja y diseña la nueva en
el Giro; `encore-sereno` y `encore-reviewer` vuelven en la Obra. Su ficha está en la primera etapa donde aparece.

Algunos trabajan solo si hacen falta: `encore-dba` si hay base de datos, `encore-ux-researcher` y `encore-ui-designer` si
hay interfaz, `encore-visor` si hay capturas y `encore-design-system` si se conserva o evoluciona la marca.
`frontend-design` es la guía que sigue `encore-ui-designer`: viene en el paquete, aunque no se instale como comando.

### Preflight

Acordar el objetivo y el camino.

#### encorelab · El Director

Es la puerta de entrada y el orquestador: no analiza código, coordina a los demás agentes. Mira en qué fase está el ciclo con `encorelab resume` y, si el proyecto no está preparado, lo prepara él mismo con `encorelab init --yes`. Luego conduce el inicio con La Brújula y deriva cada fase al comando que corresponde. Nunca decide que una fase terminó: se lo pide al programa con `encorelab state advance` y, si lo rechaza, te muestra las razones y vuelve al agente. Si pides algo puntual, o no sabes por dónde empezar, te ofrece una [ruta a la medida](RUTAS.md#la-ruta-a-la-medida): te hace unas preguntas simples, te propone una ruta corta y la recorre contigo, siguiendo paso a paso lo que dicta `encorelab medida next`.

- **Fase:** init y preflight.
- **Cuándo se usa:** Cuando quieres empezar o retomar el trabajo sobre un sistema y no sabes qué comando toca. También cuando quieres algo puntual o no sabes por dónde empezar: ahí te arma una ruta a la medida.
- **Qué necesita:** El programa `encorelab` instalado en el computador. Si falta la carpeta `.encorelab/`, la crea él.
- **Qué deja:** La carpeta `.encorelab/` preparada, si no existía, y la fase avanzada en `.encorelab/state.json`. Con La Brújula quedan `.encorelab/brief.json` y `_encore_sdd/brief.md`. En una ruta a la medida quedan `.encorelab/assisted-route.json` y la copia para leer, `_encore_sdd/ruta-a-la-medida.md`.
- **Quién lo llama:** tú, con `/encorelab`.

#### encore-strategist · La Brújula

Define qué vale la pena hacer, para qué y cómo se sabrá que funcionó, antes de tocar código. Si todavía no dijiste cómo prefieres trabajar, es lo primero que te pregunta. En paso a paso te pregunta solo lo decisivo: el objetivo, el camino y si se reconstruye o no; lo demás te lo propone resuelto y lo confirmas de una vez. Usa lo que ya respondiste en `encorelab init` y no lo vuelve a preguntar. En los modos sin preguntas completa el brief solo y registra cada decisión.

- **Fase:** preflight.
- **Cuándo se usa:** Al comienzo de cada ciclo, cuando hay que acordar el objetivo y el camino.
- **Qué necesita:** El proyecto preparado con EncoreLab. Si existen, aprovecha `.encorelab/setup.json` y `_encore_sdd/inputs/contexto.md`.
- **Qué deja:** `.encorelab/brief.json`, validado por el programa, y `_encore_sdd/brief.md`, una página legible para el negocio.
- **Quién lo llama:** `/encorelab`, `/encoreidea`, `/encoreforge`, `/encoreauto` o `/encoreloop`.

### Idea

Solo si partes de una idea, sin sistema anterior (ruta `nuevo`).

#### encoreidea

Abre la ruta `nuevo`, para cuando no hay un sistema que entender sino una idea que convertir en producto. Si el proyecto no está preparado, lo prepara con la idea que escribiste. Hace el brief con La Brújula y pasa la idea a El Inventor, que la convierte en especificaciones. Después sigue con arquitectura, diseño de la base de datos si la necesita, diseño de pantallas si las hay, construcción, control de seguridad y entrega, cada fase con su agente.

- **Fase:** ideacion.
- **Cuándo se usa:** Cuando quieres construir algo nuevo desde una idea, sin un sistema anterior.
- **Qué necesita:** Una idea escrita, en el mensaje, en la configuración inicial o en `_encore_sdd/inputs/contexto.md`.
- **Qué deja:** En la fase de ideación, `_encore_sdd/esencia.md`, el encuadre de la idea y las especificaciones en `_encore_sdd/units/`. Más adelante, el código nuevo en `_encore_next/`.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encoreidea`.

#### encore-inventor · El Inventor

Convierte una idea en especificaciones que otro agente pueda construir. Primero escribe el problema, para quién es y qué significa que funcione. Luego desafía la idea con las tres suposiciones de mayor riesgo y una forma barata de probar cada una. Después redacta la esencia del producto, con un máximo de siete capacidades centrales, y las especificaciones de cada unidad. Lo que él propone queda como supuesto hasta que tú lo confirmes.

- **Fase:** ideacion.
- **Cuándo se usa:** En la ruta `nuevo`, después del brief y antes de diseñar la arquitectura.
- **Qué necesita:** El brief cerrado con la idea, el objetivo y las métricas en `.encorelab/brief.json`.
- **Qué deja:** `_encore_sdd/ideacion/encuadre.md`, `_encore_sdd/esencia.md`, las especificaciones en `_encore_sdd/units/` y sus afirmaciones en `_encore_sdd/claims/encore-inventor.jsonl`.
- **Quién lo llama:** `/encoreidea` o `/encoreauto`.

### Forja

Entender el sistema actual y dejarlo escrito con evidencia.

#### encoreforge

Conduce la etapa que entiende el sistema actual y lo deja escrito en especificaciones con evidencia. Va por fases: primero el inventario, después el análisis del código por unidad, luego las reglas y la arquitectura, la base de datos si existe, la redacción de las especificaciones y la revisión de Los Fiscales. Cierra con la ronda de seguridad de El Sereno, que solo alerta y no toca el sistema. En la ruta `mejora` se limita a la parte del sistema que indica el brief.

- **Fase:** reconocimiento, excavacion, interpretacion, generacion y revision; también lleva los pasos por datos y ronda.
- **Cuándo se usa:** Cuando necesitas entender, documentar o especificar un sistema que ya existe, antes de cambiarlo.
- **Qué necesita:** Un sistema existente en la carpeta del proyecto. Si el brief todavía no está hecho, lo hace primero con La Brújula.
- **Qué deja:** `_encore_sdd/inventory.md`, `_encore_sdd/code-analysis.md`, `_encore_sdd/domain.md`, `_encore_sdd/architecture.md`, `_encore_sdd/esencia.md`, `_encore_sdd/units/`, `_encore_sdd/confidence-report.md` y `_encore_sdd/seguridad/legado.md`. Si hay base de datos, también `_encore_sdd/datos/`.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encoreforge`.

#### encore-scout · El Sapo

Hace el primer recorrido por el sistema. No cuenta archivos, porque eso ya lo hizo el comando `encorelab facts`: interpreta ese resultado y responde qué tipo de sistema es, qué dependencias son riesgosas, con qué servicios se conecta, dónde guarda los datos, si tiene pruebas y qué módulos son el núcleo. Registra entre 8 y 25 afirmaciones con su evidencia, propone en qué unidades dividir el análisis y señala hasta cinco riesgos tempranos. Lo que no puede sostener queda como inferido o como pregunta.

- **Fase:** reconocimiento.
- **Cuándo se usa:** Al comienzo del análisis de un sistema existente, cuando necesitas una vista general antes de entrar al detalle del código.
- **Qué necesita:** El brief cerrado y `.encorelab/facts.json` con el inventario automático; si falta, se genera con `encorelab facts`.
- **Qué deja:** Una sección `## Lectura del Scout` al final de `_encore_sdd/inventory.md`, con la tabla de unidades, sus afirmaciones en `_encore_sdd/claims/encore-scout.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encoreforge`.

#### encore-visor

Documenta la interfaz del sistema a partir de capturas de pantalla, sin que el sistema esté corriendo. Para cada pantalla anota su propósito, su estado (vacía, con datos, con error), los formularios, las tablas, los menús y los mensajes. Después arma el mapa de navegación y asigna cada pantalla a la parte del sistema que le corresponde. Nunca borra ni reemplaza capturas o documentos que ya existían.

- **Fase:** reconocimiento, solo si hay capturas de pantalla.
- **Cuándo se usa:** Cuando tienes capturas del sistema y quieres documentar sus pantallas sin entrar a él.
- **Qué necesita:** Capturas de pantalla, enviadas en el chat o guardadas en `_encore_sdd/inputs/screens/`. En piloto automático, si no hay capturas, se omite.
- **Qué deja:** `_encore_sdd/ui/inventory.md` y `_encore_sdd/ui/flow.md`; por cada parte del sistema, `_encore_sdd/<unidad>/screens.md` y la carpeta `_encore_sdd/<unidad>/screenshots/`. Sus afirmaciones van en `_encore_sdd/claims/encore-visor.jsonl`.
- **Quién lo llama:** `/encoreforge` o tú, con `/encore-visor`.

#### encore-archaeologist · El Viejo

Lee el código de verdad, una unidad a la vez, y anota funciones, reglas de negocio, validaciones, entidades, manejo de errores, parámetros y tareas que quedaron sin implementar. Cada hallazgo queda como una afirmación con su archivo y su línea, entre 10 y 60 por unidad. Solo la marca como confirmada si la línea citada lo dice; un nombre sugerente queda como inferido y lo que depende de un `.env`, una tabla o un servicio externo queda como pregunta. Al cerrar cada unidad corre `encorelab verify --stamp` y guarda el avance, para poder seguir otro día.

- **Fase:** excavacion.
- **Cuándo se usa:** Cuando ya tienes el inventario del sistema y necesitas saber en detalle qué hace el código, unidad por unidad.
- **Qué necesita:** La fase `reconocimiento` cerrada: `.encorelab/facts.json`, las afirmaciones de `encore-scout` y la lista de unidades por revisar.
- **Qué deja:** `_encore_sdd/code-analysis.md` con un apartado por unidad, `_encore_sdd/claims/encore-archaeologist.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`. Con nivel de documentación `completo` o `detallado` agrega diagramas de flujo en `_encore_sdd/flowcharts/`.
- **Quién lo llama:** `/encoreforge`.

#### encore-detective · El Sabueso

Busca el porqué del sistema y lo que no se puede romper. Revisa el historial de git, las constantes sin explicación, las condiciones compuestas, los estados por los que pasa cada entidad y los permisos de cada rol. Si dos lugares del código contradicen la misma regla, registra ambas y abre una pregunta sobre cuál rige; en piloto automático lo decide él según la evidencia. Casi todo lo suyo queda como inferido, y no inventa un motivo que ni el código ni un commit sostengan.

- **Fase:** interpretacion.
- **Cuándo se usa:** Después de leer el código, cuando necesitas entender las reglas de negocio que nadie dejó escritas y las decisiones que hay detrás.
- **Qué necesita:** La fase `excavacion` cerrada: las afirmaciones anteriores, `_encore_sdd/code-analysis.md` y `.encorelab/facts.json`; el historial de git ayuda, si existe.
- **Qué deja:** `_encore_sdd/domain.md` con glosario, reglas, estados y permisos, `_encore_sdd/claims/encore-detective.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`. Con nivel `completo` o `detallado`, la tabla de permisos por rol va en `_encore_sdd/permissions.md`, y agrega un archivo por cada decisión de arquitectura en `_encore_sdd/adrs/`.
- **Quién lo llama:** `/encoreforge`.

#### encore-cartographer · El Topógrafo

Dibuja el mapa del sistema tal como es hoy, a partir de lo que ya encontraron los agentes anteriores. Hace diagramas de contexto y de componentes, el diagrama de entidades de datos, la lista de integraciones y la deuda técnica, como los ciclos entre módulos o las partes sin pruebas. Cada caja y cada flecha debe poder rastrearse a un hecho o a una afirmación registrada; si algo parece evidente pero no está respaldado, lo marca como inferido y lo dice. La arquitectura futura no es suya: la diseña `encore-architect`.

- **Fase:** interpretacion.
- **Cuándo se usa:** Cuando ya se conocen el código y las reglas de negocio, y necesitas ver el sistema completo en diagramas.
- **Qué necesita:** `.encorelab/facts.json`, las afirmaciones de `encore-scout`, `encore-archaeologist` y `encore-detective`, y `_encore_sdd/domain.md`.
- **Qué deja:** `_encore_sdd/architecture.md`, `_encore_sdd/c4-context.md`, `_encore_sdd/claims/encore-cartographer.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`. Con nivel `completo` agrega `c4-containers.md`, `c4-components.md` y `erd.md`; con `detallado`, también `deployment.md` si hay archivos de despliegue.
- **Quién lo llama:** `/encoreforge`.

#### encore-ux-researcher · El Copuchento

Reconstruye la experiencia que esconde el código: quién usa el sistema, para qué, por qué pantallas pasa y dónde se traba. Durante el análisis registra pantallas, roles, recorridos y problemas de uso, con archivo y línea; lo que solo un usuario real puede decir queda como pregunta. En la etapa de diseño convierte eso y las propuestas aceptadas en una guía para la interfaz nueva: tareas principales, recorridos antes y después, textos y qué pasos hace la IA, la persona o ambos.

- **Fase:** interpretacion y diseno.
- **Cuándo se usa:** Cuando el sistema tiene interfaz y necesitas saber cómo se usa hoy o cómo debería usarse en la versión nueva.
- **Qué necesita:** En el análisis, que el brief indique que hay interfaz y las afirmaciones de `encore-archaeologist` y `encore-detective`; las capturas en `_encore_sdd/inputs/screens/` son opcionales. En el diseño, `_encore_sdd/target/architecture.md` y `_encore_sdd/target/plan.md`.
- **Qué deja:** En el análisis, `screens.md`, `journeys.md` y `heuristics.md` en `_encore_sdd/ux/`, sus afirmaciones en `_encore_sdd/claims/encore-ux-researcher.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`. En el diseño, `_encore_sdd/target/design/ux-brief.md`, sin informe propio.
- **Quién lo llama:** `/encoreforge` o `/encorecraft`.

#### encoredatos

Conduce la parte de base de datos con El Bodeguero y hace algo distinto según la fase. En `datos` entiende la base actual, y en paso a paso te pide lo que falte si no hay ninguna pista de ella, siempre solo la estructura. En `datos-objetivo` diseña la base nueva, el destino de los datos antiguos y la migración con su vuelta atrás. En la entrega revisa el esquema construido. Nunca se conecta a una base real ni usa datos reales.

- **Fase:** datos y datos-objetivo.
- **Cuándo se usa:** Cuando toca la fase de base de datos, o cuando quieres revisar la base en cualquier momento sin cerrar una fase.
- **Qué necesita:** Un sistema con base de datos; si no hay, el programa omite estas fases. Para diseñar la base nueva, la arquitectura ya definida.
- **Qué deja:** `_encore_sdd/datos/esquema.md` y `_encore_sdd/datos/diagnostico.md` sobre la base actual. Para la nueva, `_encore_sdd/datos/modelo-objetivo.md`, `_encore_sdd/datos/mapeo.json` y `_encore_sdd/datos/migracion.md`.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encoredatos`.

#### encore-dba · El Bodeguero

Es el experto en bases de datos y trabaja en dos momentos. En la fase `datos` entiende la base actual: tablas, reglas que viven en ella, qué parte del código usa cada una, datos sensibles, qué está bien y qué duele. En la fase `datos-objetivo` diseña la base nueva, define el destino de cada tabla antigua y prepara la migración con sus validaciones y su vuelta atrás. Nunca se conecta a una base ni usa datos reales: trabaja solo con la estructura, y no ejecuta la migración de datos reales.

- **Fase:** datos y datos-objetivo.
- **Cuándo se usa:** Cuando el sistema tiene base de datos y necesitas documentarla, diagnosticarla o diseñar la nueva; si no hay base, estas fases se omiten.
- **Qué necesita:** Para la base actual, la estructura en el repositorio o en `_encore_sdd/inputs/db/`; para la nueva, `_encore_sdd/target/architecture.md` y `_encore_sdd/target/plan.md`, además de su propio diagnóstico si hay sistema anterior.
- **Qué deja:** En `datos`, `_encore_sdd/datos/esquema.md` y `_encore_sdd/datos/diagnostico.md`. En `datos-objetivo`, `_encore_sdd/datos/modelo-objetivo.md`, `_encore_sdd/datos/mapeo.json` y `_encore_sdd/datos/migracion.md`. También sus afirmaciones en `_encore_sdd/claims/encore-dba.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encoredatos`, `/encoreforge` o `/encoreshift`.

#### encore-writer · El Escribano

Convierte las afirmaciones verificadas en especificaciones por unidad, escritas para que un agente pueda reconstruir esa parte sin leer el código original. Por cada unidad escribe qué debe hacer, cómo está armada y qué tareas pide reimplementarla, y cada requisito cita las afirmaciones que lo sostienen. También escribe la esencia del sistema: para qué existe, sus capacidades centrales, sus datos, qué se debe conservar y qué se puede mejorar. Muestra el plan, genera un archivo a la vez y guarda el avance, sin esperar que escribas nada entre uno y otro.

- **Fase:** generacion.
- **Cuándo se usa:** Cuando el análisis del sistema está listo y necesitas especificaciones que sirvan para reconstruirlo o mejorarlo.
- **Qué necesita:** Las afirmaciones verificadas, `_encore_sdd/domain.md`, `_encore_sdd/architecture.md` y `_encore_sdd/code-analysis.md`, y tener decidido cómo se organizan las especificaciones.
- **Qué deja:** `requirements.md`, `design.md` y `tasks.md` dentro de `_encore_sdd/units/<unidad>/`, `_encore_sdd/esencia.md`, `_encore_sdd/claims/encore-writer.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`. Según el nivel de documentación agrega `contracts.md`, `edge-cases.md` y archivos en `_encore_sdd/openapi/`.
- **Quién lo llama:** `/encoreforge`.

#### encore-reviewer · Los Fiscales

Es el auditor. Al cerrar el análisis vuelve al código, toma al menos el 20 % de las afirmaciones confirmadas y comprueba que la línea citada de verdad diga eso; si solo lo sugiere, les baja la confianza. También busca contradicciones entre unidades, reúne las preguntas para ti y, si el brief pide revisión `dual`, cruza su juicio con el de otro modelo de IA. En la entrega revisa la versión nueva: corre todas las pruebas, comprueba que las tareas tengan evidencia, mide la calidad antes y después, y escribe un veredicto.

- **Fase:** revision y entrega.
- **Cuándo se usa:** Antes de diseñar sobre las especificaciones, para saber cuánto confiar en ellas, y al final, para decidir si la versión nueva se puede entregar.
- **Qué necesita:** En la revisión, las afirmaciones y las especificaciones de `_encore_sdd/units/`; en la entrega, el código nuevo, `_encore_sdd/target/plan.md` y `_encore_sdd/build/delivery-report.md`.
- **Qué deja:** En la revisión, `_encore_sdd/confidence-report.md`, `_encore_sdd/questions.md`, `_encore_sdd/gaps.md`, `_encore_sdd/claims/encore-reviewer.jsonl` y, si la revisión fue `dual`, `_encore_sdd/fiscales-report.md`. En la entrega, el veredicto dentro de `_encore_sdd/build/delivery-report.md`, además de `_encore_sdd/quality-report.md` y `_encore_sdd/hipotesis.md`.
- **Quién lo llama:** `/encoreforge`, `/encorebuild`, `/encoreidea` o `/encoreloop`.

#### encore-optimizer · el segundo de Los Fiscales

Busca qué conviene mejorar antes de diseñar la versión nueva. Trabaja sobre afirmaciones ya auditadas y, si se puede, con un modelo de IA distinto al del primer fiscal. Presenta como máximo siete propuestas: descarta las que no mueven una métrica del brief, las que contradicen una restricción y las cosméticas. En paso a paso, las que cambian lo que se construirá las decides tú, todas juntas, al cerrar la Forja. Las menores, y todas en los modos sin preguntas, las decide él con el criterio del brief y lo deja escrito.

- **Fase:** revision.
- **Cuándo se usa:** Después de la auditoría de las especificaciones, cuando quieres decidir qué mejoras entran en la versión nueva.
- **Qué necesita:** Las afirmaciones ya auditadas, `.encorelab/brief.json` y el paquete de revisión `.encorelab/review/packet.json`; si falta el paquete, se crea con `encorelab review pack`.
- **Qué deja:** `.encorelab/review/proposals.json` con las propuestas y su decisión, `_encore_sdd/fiscales-report.md` y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encoreforge`.

#### encoresereno

Conduce la parte de seguridad con El Sereno, en dos momentos. En la `ronda` revisa el sistema actual y solo deja alertas, sin tocarlo. En el `control` revisa el código nuevo antes de la entrega y, si hay hallazgos críticos o altos, lo devuelve a El Maestro Técnico para que los corrija. Te muestra cuántos hallazgos hay por gravedad y el más urgente con su archivo y línea. Aceptar un riesgo es solo decisión tuya.

- **Fase:** ronda y control.
- **Cuándo se usa:** Cuando toca la fase de seguridad, o cuando quieres un escaneo informativo en cualquier momento sin cerrar una fase.
- **Qué necesita:** Para la `ronda`, el sistema actual ya documentado y revisado. Para el `control`, el código nuevo construido.
- **Qué deja:** `_encore_sdd/seguridad/legado.md` con las alertas del sistema actual y `_encore_sdd/seguridad/entrega.md` con la revisión del código nuevo.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encoresereno`.

#### encore-sereno · El Sereno

Cuida la seguridad en dos momentos. En la `ronda` revisa el sistema actual sin tocarlo: corre `encorelab security`, confirma o descarta cada hallazgo en su línea, agrega su propio análisis y convierte cada riesgo en un requisito para la versión nueva. En el `control` revisa el código nuevo, comprueba que los riesgos anteriores quedaron resueltos y devuelve a corrección lo crítico o alto. Aceptar un riesgo es decisión tuya: el agente nunca lo hace por ti.

- **Fase:** ronda y control.
- **Cuándo se usa:** Al terminar de documentar el sistema actual y otra vez antes de entregar el código nuevo.
- **Qué necesita:** Para la `ronda`, el análisis del sistema cerrado, y lee `_encore_sdd/esencia.md`, `_encore_sdd/architecture.md` y `_encore_sdd/datos/diagnostico.md` si existen. Para el `control`, el código nuevo ya construido y, si partiste de un sistema anterior, `_encore_sdd/seguridad/legado.md`.
- **Qué deja:** En la `ronda`, `_encore_sdd/seguridad/legado.md`, `_encore_sdd/seguridad/escaneo-legado.md` y `.encorelab/security-legacy.json`. En el `control`, `_encore_sdd/seguridad/entrega.md` y `.encorelab/security-target.json`. También sus afirmaciones en `_encore_sdd/claims/encore-sereno.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encoresereno`, `/encoreforge`, `/encorebuild` o `/encoreidea`.

### Giro

Diseñar la versión nueva: arquitectura, tecnología, base de datos y plan.

#### encoreshift

Conduce la fase donde se diseña el sistema futuro, con El Maestro. Antes comprueba que las especificaciones ya pasaron por Los Fiscales, revisa las dudas que bloquean y toma solo las propuestas de mejora aceptadas. Después produce la arquitectura, la tecnología recomendada con dos alternativas, la estrategia de migración y el plan de trabajo por partes. En paso a paso, la tecnología, la estrategia y la carpeta de la versión nueva las decides tú.

- **Fase:** arquitectura; también lleva el paso por datos-objetivo si hay base de datos.
- **Cuándo se usa:** Cuando el sistema ya está documentado y revisado, y toca definir la tecnología, la arquitectura o la forma de migrar.
- **Qué necesita:** La fase `arquitectura` abierta. Si partes de un sistema existente, las especificaciones ya revisadas por Los Fiscales. Si partes de una idea (ruta `nuevo`), las especificaciones que escribió El Inventor.
- **Qué deja:** En `_encore_sdd/target/`: `architecture.md`, `stack.md`, `migration.md`, `ownership.md`, `plan.md` y la carpeta `adrs/`.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encoreshift`.

#### encore-architect · El Maestro

Diseña la versión nueva sobre especificaciones ya auditadas. Se pregunta qué pasos deberían seguir existiendo, recomienda una tecnología con dos alternativas y propone cómo migrar, con el riesgo de cada opción. Después escribe el plan de construcción por partes, donde cada parte cita lo que implementa y cómo se comprobará, y registra al menos una hipótesis que se pueda medir. En paso a paso la tecnología la decides tú; en piloto automático adopta su recomendación y la deja escrita.

- **Fase:** arquitectura.
- **Cuándo se usa:** Cuando el sistema ya está documentado y auditado, o la idea ya tiene sus especificaciones, y toca decidir qué se construye y en qué orden.
- **Qué necesita:** El brief, las especificaciones de `_encore_sdd/units/` y `_encore_sdd/esencia.md`. Si hay sistema anterior, también las propuestas de mejora aceptadas, `_encore_sdd/architecture.md` y `_encore_sdd/seguridad/legado.md`.
- **Qué deja:** En `_encore_sdd/target/`: `architecture.md`, `stack.md`, `migration.md`, `plan.md`, las decisiones en `adrs/` y `ownership.md` cuando el brief apunta a mejorar la calidad o a un sistema nuevo. También sus afirmaciones en `_encore_sdd/claims/encore-architect.jsonl` y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encoreshift` o `/encoreidea`.

### Oficio

Diseñar la experiencia y las pantallas, solo si hay interfaz.

#### encorecraft

Conduce el diseño de la versión nueva con dos agentes. Primero El Copuchento define la experiencia: tareas principales, recorridos, y qué hace la IA y qué hace la persona. Después El Vitrinero hace el plan visual, los colores y tipografías, y un prototipo de las pantallas clave. En paso a paso te muestra el prototipo para que elijas o ajustes una dirección antes de construir.

- **Fase:** diseno.
- **Cuándo se usa:** Cuando la arquitectura está lista y el sistema tiene pantallas que diseñar o rediseñar.
- **Qué necesita:** La fase `diseno` abierta, que solo existe si el brief dice que hay interfaz, y los archivos `_encore_sdd/target/architecture.md` y `_encore_sdd/target/plan.md`.
- **Qué deja:** En `_encore_sdd/target/design/`: `ux-brief.md`, `design-plan.md`, `tokens.json` y el prototipo navegable.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encorecraft`.

#### encore-ui-designer · El Vitrinero

Diseña la interfaz de la versión nueva. Primero escribe un plan con colores, tipografía, distribución de las pantallas y principios, lo compara con el brief y corrige lo que se vea genérico. Después define los valores de estilo que usará todo el sistema y arma un prototipo navegable de dos a cuatro pantallas clave, que revisa con capturas si hay navegador. Exige un mínimo de calidad: que funcione en móvil, con teclado, con buen contraste y con mensajes claros de vacío, carga y error. En paso a paso tú eliges la dirección visual.

- **Fase:** diseno.
- **Cuándo se usa:** Cuando la versión nueva tiene interfaz y quieres ver y ajustar el diseño antes de construirla.
- **Qué necesita:** El brief con la decisión de marca (`keep`, `evolve` o `new`), `_encore_sdd/target/design/ux-brief.md` y `_encore_sdd/target/architecture.md`. Si existen, ayudan las capturas y las reglas visuales del sistema actual: `_encore_sdd/design-system/design-system.md`, que las reúne, y `_encore_sdd/design-system/tokens.md`, con los valores.
- **Qué deja:** `design-plan.md`, `tokens.json` y `prototype/index.html` en `_encore_sdd/target/design/`, y su informe de entrega en `_encore_sdd/handoffs/`.
- **Quién lo llama:** `/encorecraft` o `/encoreidea`.

#### encore-design-system

Extrae las reglas visuales del sistema actual: colores, tipografía, espaciados, bordes, sombras y componentes propios. Las busca en los estilos, en los archivos de tema y, si hay, en capturas de pantalla. Marca cada dato según su respaldo: verde si salió de un archivo de configuración, amarillo si lo dedujo del uso y rojo si el código nombra un valor que nadie definió.

- **Fase:** diseno, solo si la marca se mantiene o evoluciona y `_encore_sdd/design-system/design-system.md` todavía no existe. `/encorecraft` lo corre sin preguntarte, porque solo lee el sistema actual.
- **Cuándo se usa:** Cuando vas a mantener o evolucionar la imagen del sistema actual y necesitas saber cuál es.
- **Qué necesita:** Un sistema con estilos, archivos de tema o capturas de su interfaz.
- **Qué deja:** La carpeta `_encore_sdd/design-system/` con `color-palette.md`, `typography.md`, `spacing.md`, `tokens.md` y `design-system.md`, más sus afirmaciones con evidencia en `_encore_sdd/claims/encore-design-system.jsonl`. El Vitrinero parte de esos archivos.
- **Quién lo llama:** `/encorecraft` o tú, con `/encore-design-system`.

#### frontend-design

Es una guía de diseño visual creada por Anthropic, no un agente que entregue archivos. Pide partir del tema real del producto, armar un plan breve de colores, tipografía y distribución, y compararlo con el brief antes de escribir código. Enumera los rasgos que delatan un diseño genérico hecho por IA para no caer en ellos. También da criterios para escribir los textos de la pantalla y para criticar el propio trabajo con capturas.

- **Fase:** diseno.
- **Cuándo se usa:** Cuando se diseña una interfaz nueva o se rehace una existente y quieres que no parezca una plantilla.
- **Qué necesita:** Un brief con el producto, el público y el objetivo; si no viene, propone uno y lo confirma contigo.
- **Qué deja:** No deja archivos propios; el resultado lo escribe quien la usa, que en el ciclo es `encore-ui-designer` en `_encore_sdd/target/design/`.
- **Quién lo llama:** `/encorecraft` (a través de `encore-ui-designer`) o tú, con `/frontend-design`.

### Obra

Construir, revisar la seguridad y entregar.

#### encorebuild

Conduce la construcción de la versión nueva por partes, siguiendo el plan. El Maestro Técnico implementa cada tarea y la marca como hecha solo si hay una prueba observada. Después pasa el control de seguridad de El Sereno, y Los Fiscales revisan la entrega con las pruebas completas y la calidad de antes y después. En las rutas `shift` y `evoluciona` también exige paridad, es decir, que la versión nueva se comporte igual que la antigua. El sistema original nunca se modifica.

- **Fase:** construccion y entrega; también lleva el paso por control.
- **Cuándo se usa:** Cuando el plan está listo y toca escribir el código. Con `/encorebuild` y el nombre de una parte, construye solo esa parte.
- **Qué necesita:** El archivo `_encore_sdd/target/plan.md` y, si hubo diseño, la carpeta `_encore_sdd/target/design/`.
- **Qué deja:** El código nuevo en `_encore_next/` o en la carpeta que fije el brief, las tareas con su evidencia en `_encore_sdd/build/tasks/` y el acta en `_encore_sdd/build/delivery-report.md`.
- **Quién lo llama:** `/encorelab`, `/encoreauto` o tú, con `/encorebuild`.

#### encore-developer · El Maestro Técnico

Construye la versión nueva tarea por tarea, siguiendo el plan de `encore-architect`. Por cada parte del plan abre un documento de tareas, explora, implementa y prueba según el riesgo; marca una tarea como hecha solo si vio el resultado de un comando, y `encorelab odd check` lo verifica. Cada tarea cita la afirmación que la justifica. Nunca modifica el sistema original. En las rutas `evoluciona` y `shift`, además corre `encorelab parity` hasta comprobar que la versión nueva se comporta igual que la antigua.

- **Fase:** construccion.
- **Cuándo se usa:** Cuando el plan está listo y quieres generar el código de la versión nueva.
- **Qué necesita:** `_encore_sdd/target/plan.md`, las especificaciones de `_encore_sdd/units/` y el brief; usa también el diseño, el plan de migración de la base y los requisitos de seguridad si existen.
- **Qué deja:** El código en `_encore_next/` (o en la carpeta que fije el brief), un documento por parte en `_encore_sdd/build/tasks/`, `_encore_sdd/build/delivery-report.md` con lo que se construyó y las pruebas que se corrieron, y su informe de entrega para el agente siguiente en `_encore_sdd/handoffs/`. En las rutas `evoluciona` y `shift` agrega `_encore_sdd/migration/parity.json`.
- **Quién lo llama:** `/encorebuild` o `/encoreidea`.

### Encore

La siguiente vuelta de mejora.

#### encoreloop

Mantiene vigente lo aprendido y abre la siguiente vuelta de mejora. Tiene tres modos. `check` compara las especificaciones con el código actual, pone al día las afirmaciones que cambiaron y te dice qué especificaciones quedaron afectadas, sin tocar el código. `fiscales` hace otra revisión sobre una muestra nueva y la compara con la anterior. `evolve` aplica las respuestas que dejaste en el archivo de decisiones, archiva el ciclo terminado y abre uno nuevo que parte de lo ya sabido.

- **Fase:** concluido.
- **Cuándo se usa:** Cuando terminó un ciclo y quieres otra mejora, o cuando el código cambió y quieres saber si las especificaciones siguen siendo ciertas.
- **Qué necesita:** Un trabajo previo de EncoreLab en el proyecto. Para `evolve`, el ciclo tiene que estar en la fase `concluido`.
- **Qué deja:** Con `check`, las afirmaciones y métricas al día. Con `fiscales`, un `_encore_sdd/fiscales-report.md` nuevo. Con `evolve`, el ciclo anterior en `.encorelab/cycles/` y lo aprendido en `_encore_sdd/memoria/aprendizajes.md`.
- **Quién lo llama:** tú, con `/encoreloop`.

### Todas las etapas

Correr el ciclo completo sin preguntas.

#### encoreauto · El Director en piloto automático

Corre todas las fases de la ruta, una tras otra, sin preguntarte ni esperar un sí. Ante cada duda elige la opción que mejor sirve al objetivo y a las métricas del brief (el documento que fija qué se quiere lograr). En seguridad, dinero y datos elige la opción conservadora. Registra cada decisión con `encorelab decide add` para que la revises al final. Se detiene solo ante un tope que nadie puede decidir por ti, por ejemplo una fase que sigue rechazada después de dos intentos o un riesgo de seguridad que no pudo corregir.

- **Fase:** todas las de la ruta.
- **Cuándo se usa:** Cuando quieres que el ciclo avance solo, completo o hasta una fase (`/encoreauto hasta arquitectura`), y revisar las decisiones después.
- **Qué necesita:** El programa `encorelab` instalado. Si partes de cero con algo nuevo, al menos una idea escrita en una frase.
- **Qué deja:** Los archivos de cada fase, las decisiones en `_encore_sdd/memoria/decisiones-piloto.md` para que las respondas ahí mismo, y un resumen final en pantalla. Si se detiene antes, un informe en `_encore_sdd/handoffs/` con lo que lo frenó.
- **Quién lo llama:** `/encorelab`, `/encoreidea`, `/encoreresume`, `/encoreloop` o tú, con `/encoreauto`.

## De apoyo

No cierran ninguna etapa, pero ayudan dentro del ciclo.

#### encoreresume

Recupera el hilo cuando abres una conversación nueva. Corre `encorelab resume`, lee la bitácora y las respuestas que ya diste, y te muestra en pocas líneas qué se hizo, qué quedó pendiente y qué sigue. Si escribiste `/encoreresume`, «continuar» o «sigue», continúa de inmediato desde el último avance registrado, en los tres modos y sin repetir lo que ya está cerrado. Si solo preguntaste dónde quedó el trabajo, por etapas te lo muestra y espera a que escribas «continuar»; en piloto automático sigue igual. Si el proyecto lleva una ruta a la medida, retoma esa ruta donde quedó: la pregunta que faltaba, la propuesta sin responder o la etapa en curso.

- **Cuándo se usa:** Cuando vuelves después de `/clear` o de otro día, o cuando no recuerdas en qué quedó el trabajo.
- **Qué necesita:** Un proyecto que ya tenga la carpeta `.encorelab/`.
- **Qué deja:** No crea archivos propios. Entrega un resumen en pantalla y continúa con el comando de la fase que toca.
- **Quién lo llama:** tú, con `/encoreresume`.

#### encore-agents-help

Te muestra en el chat una guía fija que parte por lo que tú escribes: el comando de cada etapa del ciclo, quién trabaja en ella y qué deja. Sigue con la ruta que conviene según lo que tienes y lo que quieres (las mismas seis de `encorelab rutas`, más la ruta a la medida), lo que se puede hacer después del ciclo y las tres formas de trabajar. Después explica con analogías a cada especialista y cierra con los equipos a pedido y el momento en que conviene llamarlos. Presenta el texto tal cual y, si la carpeta ya es un proyecto, agrega la ruta que lleva y el comando que toca.

- **Cuándo se usa:** Cuando no sabes qué agente o comando usar.
- **Qué necesita:** Nada.
- **Qué deja:** La guía en el chat. No genera documentos propios.
- **Quién lo llama:** tú, con `/encore-agents-help`.

#### impeccable

Es un director de diseño para interfaces, creado por Paul Bakaus, con 24 comandos. Sirve para planificar una pantalla, criticarla con puntaje, auditar accesibilidad y rendimiento, pulirla antes de entregar o cambiarle el carácter, por ejemplo más audaz o más sobria. Antes de trabajar carga el contexto del producto y del diseño, y después revisa el resultado mirando la pantalla ya dibujada. Si lo llamas sin indicar un comando, te muestra un menú con recomendaciones y no ejecuta nada por su cuenta.

- **Fase:** diseno.
- **Cuándo se usa:** Cuando quieres diseñar, revisar o mejorar una pantalla concreta; en el ciclo se usa para criticar, auditar o pulir el prototipo.
- **Qué necesita:** No viene con `encorelab init`: agrégalo con `encorelab agents install --only impeccable`. Después, una interfaz o una idea de pantalla; conviene correr `/impeccable init` una vez por proyecto para crear `PRODUCT.md`.
- **Qué deja:** Depende del comando: `init` escribe `PRODUCT.md`, `document` escribe `DESIGN.md`, `critique` guarda su informe en `.impeccable/critique/` y otros comandos editan la interfaz.
- **Quién lo llama:** `/encorecraft` (opcional; en piloto automático lo corre con nivel `completo` o `detallado`) o tú, con `/impeccable`.

## A pedido

Estos 65 no forman parte del ciclo: no se llaman solos y el ciclo no los espera. La excepción es la
[ruta a la medida](RUTAS.md#la-ruta-a-la-medida): ahí El Director llama a algunos como etapa de tu ruta. Los equipos
tienen una puerta de entrada, que es el agente que conviene llamar primero.

| Equipo | Para qué | Agentes |
|---|---|---|
| [Resumen y reconstrucción](#resumen-y-reconstrucción) | Dos agentes sueltos que ninguna etapa del ciclo llama | [`encore-extract-soul`](#encore-extract-soul), [`encore-reconstructor`](#encore-reconstructor) |
| [Errores](#errores) | Para registrar, entender y corregir errores del sistema | [`encore-debugger`](#encore-debugger), [`encore-debugger-fix`](#encore-debugger-fix), [`encore-debugger-debate`](#encore-debugger-debate), [`encore-debugger-graph`](#encore-debugger-graph), [`encore-depth-inspection`](#encore-depth-inspection) |
| [Calidad del código](#calidad-del-código) | Para mejorar código que ya funciona, sin cambiar lo que hace | [`encore-refactor`](#encore-refactor), [`encore-simplify`](#encore-simplify), [`encore-restructure`](#encore-restructure), [`encore-modularize`](#encore-modularize), [`encore-decouple`](#encore-decouple), [`encore-standardize`](#encore-standardize), [`encore-performance`](#encore-performance), [`encore-prune`](#encore-prune) |
| [Funciones nuevas](#funciones-nuevas) | Para agregar o cambiar una función en un sistema que ya tienes, una a la vez | [`encore-forward`](#encore-forward), [`encore-forward-autonomous`](#encore-forward-autonomous), [`encore-requirements`](#encore-requirements), [`encore-clarify`](#encore-clarify), [`encore-requirements-quality`](#encore-requirements-quality), [`encore-plan`](#encore-plan), [`encore-to-do`](#encore-to-do), [`encore-audit`](#encore-audit), [`encore-coding`](#encore-coding), [`encore-sync`](#encore-sync), [`encore-add`](#encore-add), [`encore-code-express`](#encore-code-express), [`encore-principles`](#encore-principles), [`encore-forward-resume`](#encore-forward-resume) |
| [Ideas](#ideas) | Para aclarar una idea y decidir un camino antes de construir | [`encore-brainstorm`](#encore-brainstorm), [`encore-framer`](#encore-framer), [`encore-explorer`](#encore-explorer), [`encore-challenger`](#encore-challenger), [`encore-arbiter`](#encore-arbiter), [`encore-pre-spec`](#encore-pre-spec) |
| [Producto nuevo paso a paso](#producto-nuevo-paso-a-paso) | Una alternativa a `/encoreidea` más conversada, que llega hasta las especificaciones | [`encore-greenfield`](#encore-greenfield), [`encore-ideator`](#encore-ideator), [`encore-persona-researcher`](#encore-persona-researcher), [`encore-drafter`](#encore-drafter), [`encore-spec-sdd`](#encore-spec-sdd) |
| [Migración](#migración) | Para planificar el paso de un sistema antiguo a otra tecnología | [`encore-migrate`](#encore-migrate), [`encore-paradigm-advisor`](#encore-paradigm-advisor), [`encore-curator`](#encore-curator), [`encore-migration-strategist`](#encore-migration-strategist), [`encore-migration-designer`](#encore-migration-designer), [`encore-screen-translator`](#encore-screen-translator), [`encore-inspector`](#encore-inspector) |
| [Documentación visual](#documentación-visual) | Para mostrar el sistema en un mini-sitio, con mapas y gráficos | [`encore-docs`](#encore-docs), [`encore-docs-mapper`](#encore-docs-mapper), [`encore-docs-analyst`](#encore-docs-analyst), [`encore-docs-storyteller`](#encore-docs-storyteller), [`encore-docs-publisher`](#encore-docs-publisher), [`encore-arquitectura-3d`](#encore-arquitectura-3d), [`encore-especialista-d3`](#encore-especialista-d3), [`encore-highcharts-visualizer`](#encore-highcharts-visualizer), [`encore-sello-generativo`](#encore-sello-generativo), [`encore-image-prompt-json`](#encore-image-prompt-json) |
| [Precios](#precios) | Para saber cuánto cobrar por el software o por una función | [`encore-pricing`](#encore-pricing), [`encore-pricing-advisor`](#encore-pricing-advisor), [`encore-pricing-profile`](#encore-pricing-profile), [`encore-pricing-research`](#encore-pricing-research), [`encore-pricing-size`](#encore-pricing-size), [`encore-pricing-estimate`](#encore-pricing-estimate), [`encore-pricing-product`](#encore-pricing-product) |
| [Traductores](#traductores) | Para llevar un flujo de otra herramienta a especificaciones | [`encore-n8n`](#encore-n8n) |

### Resumen y reconstrucción

Dos agentes sueltos que ninguna etapa del ciclo llama. `encore-extract-soul` se instala siempre; `encore-reconstructor`
viene con los extendidos, en el equipo de migración. Dentro del ciclo, la esencia la escribe `encore-writer` y la
versión nueva la construye `encore-developer` en `/encorebuild`. En una ruta a la medida, `encore-extract-soul` puede
ser una etapa.

#### encore-extract-soul

Resume el sistema existente en un solo documento corto: qué hace y para quién, sus entidades centrales (5 a 10) y las 3 a 7 decisiones que le dieron forma. Lee el README, una muestra de 3 a 5 archivos representativos y el historial de git, sin revisar todo el código. Cada afirmación lleva su nivel de confianza, y lo que no tiene señal clara queda como pregunta para ti. Lo que escribe es un **borrador exprés de `esencia.md`**, el mismo documento que `encore-writer` completa con evidencia al cerrar la Forja: lo marca como borrador en la primera línea, y el kernel no cierra esa fase mientras la marca siga ahí. Si el documento ya existe, no lo sobrescribe.

- **Cuándo se usa:** Cuando quieres una visión ejecutiva rápida del sistema sin esperar el análisis completo, por lo general justo después de `encore-scout`.
- **Qué necesita:** El archivo `.encorelab/facts.json`, que genera el comando `encorelab facts`.
- **Qué deja:** `_encore_sdd/esencia.md` como borrador (o `_encore_sdd/esencia.<fecha-hora>.md` si ya había uno), más sus afirmaciones con evidencia en `_encore_sdd/claims/encore-extract-soul.jsonl`.
- **Quién lo llama:** tú, con `/encore-extract-soul`.

#### encore-reconstructor

Convierte las especificaciones en un plan de tareas ordenado desde la base hacia arriba: primero la base de datos, después las entidades, los módulos, la API y los flujos de usuario. Luego programa las tareas de a una, leyendo solo los archivos que cada una necesita. En paso a paso se detiene al terminar cada tarea y espera que escribas CONTINUAR. Si hay una migración terminada, te pregunta si reconstruye el sistema original o el nuevo.

- **Cuándo se usa:** Cuando ya tienes las especificaciones y quieres reconstruir el sistema de a poco, con un plan que puedes pausar y retomar.
- **Qué necesita:** La carpeta `_encore_sdd/` con las especificaciones ya generadas, y que `.encorelab/config.json` permita escribir en la ruta donde irá el código nuevo.
- **Qué deja:** `_encore_sdd/reconstruction-plan.md`, actualizado con cada tarea, y el código implementado. En piloto automático, si el destino no está permitido, construye en `_encore_next/`.
- **Quién lo llama:** tú, con `/encore-reconstructor`.

### Errores

Para registrar, entender y corregir errores del sistema.

#### encore-debugger

Registra los errores que reportas, pero no los corrige. Primero identifica el área del problema, anota tu relato con tus palabras y guarda las capturas. Después busca si el error ya estaba registrado y crea una ficha por cada defecto, con gravedad, prioridad, código sospechoso y la especificación que dice cómo debería funcionar. Si es un solo defecto pequeño y pediste arreglarlo, ofrece una ruta exprés que registra lo mínimo y pasa de inmediato a `encore-debugger-fix`.

- **Cuándo se usa:** Cuando algo falla y quieres dejarlo registrado, ordenado y listo para corregir. Es la puerta de entrada del equipo de bugs.
- **Qué necesita:** Tu relato del problema. Si ya hay especificaciones en `_encore_sdd/`, las usa para vincular el error.
- **Qué deja:** `_encore_bugs/README.md` y `_encore_bugs/taxonomy.yaml` la primera vez. Por área, el relato en `_encore_bugs/<contexto>/intake/`, una carpeta por error con su `bug.md` en `_encore_bugs/<contexto>/bugs/` y las vistas en `_encore_bugs/<contexto>/generated/`. También actualiza `_encore_sdd/traceability/bugs.md`.
- **Quién lo llama:** tú, con `/encore-debugger`.

#### encore-debugger-fix

Corrige un error registrado. Primero lo reproduce y busca la causa de origen con evidencia. En paso a paso te pide aprobar el plan, después las pruebas que demuestran el error y al final la corrección, que es la más pequeña posible. Luego te pide decidir si la especificación estaba bien, estaba desactualizada o no existía, y cierra el error solo cuando se cumple la regla de cierre del proyecto. En piloto automático no espera tu aprobación: aplica solo en las rutas que liberaste y con las pruebas en verde, y deja el error abierto hasta que revises lo que decidió sobre la especificación.

- **Cuándo se usa:** Cuando ya tienes un error registrado y quieres corregirlo con pruebas y dejar constancia del porqué.
- **Qué necesita:** Un error registrado en `_encore_bugs/`. Para aplicar cambios en tu código, además debes liberar tú las rutas en `.encorelab/config.json`; si no, la corrección queda guardada como propuesta.
- **Qué deja:** En `_encore_bugs/<contexto>/bugs/<ID>/`: `evidence/reproduction.md`, `fix/plan.html` (salvo en la ruta exprés), los cambios en `fix/CHG-NNN.diff` y `DONE.md` al cerrar. En tu código, las pruebas y la corrección. Si la especificación cambia, un anexo en `_encore_sdd/addenda/`.
- **Quién lo llama:** `/encore-debugger` o tú, con `/encore-debugger-fix`.

#### encore-debugger-debate

Hace que varios agentes (3 por defecto) propongan por separado cómo resolver una duda sobre un error, y que después critiquen a los demás y reescriban su propuesta durante 2 rondas. Un juez que no participó evalúa las propuestas finales sin saber de quién es cada una, con criterios fijados de antemano, y entrega una sola recomendación. Sirve para decidir la causa del error, la forma de corregirlo o si la razón la tiene el código o la especificación. En paso a paso te muestra antes cuántas llamadas costará y parte solo si aceptas. No aplica la corrección.

- **Cuándo se usa:** Cuando hay varias causas posibles, varias formas riesgosas de corregir, o el código y la especificación no coinciden.
- **Qué necesita:** Un error ya registrado con `/encore-debugger`.
- **Qué deja:** La carpeta `_encore_bugs/<contexto>/bugs/<ID>/debate/` con `problema.md`, las propuestas de cada ronda, `convergencia.md` y la recomendación del juez en `respuesta-final.md`.
- **Quién lo llama:** `/encore-debugger-fix` o tú, con `/encore-debugger-debate`.

#### encore-debugger-graph

Lee todas las fichas de errores, revisa que no tengan contradicciones y genera de nuevo los resúmenes. Arma un índice, un catálogo, una tabla de relaciones entre errores, una tabla que cruza errores con especificaciones y una página web con el grafo, donde cada error es un enlace a su ficha. También calcula un puntaje de impacto para sugerir cuál corregir primero. Si encuentra una inconsistencia la informa, pero nunca edita una ficha.

- **Cuándo se usa:** Cuando quieres ver el panorama completo de los errores y cómo se relacionan.
- **Qué necesita:** Errores ya registrados en `_encore_bugs/<contexto>/bugs/`.
- **Qué deja:** En `_encore_bugs/<contexto>/generated/`: `index.md`, `catalog.jsonl`, `matrix.md`, `graph.md`, `graph.html` y `spec-matrix.md`. Además, `_encore_sdd/traceability/bugs.md`.
- **Quién lo llama:** `/encore-debugger`, `/encore-debugger-fix`, `/encore-depth-inspection` o tú, con `/encore-debugger-graph`.

#### encore-depth-inspection

Revisa a fondo una funcionalidad completa que falla seguido. Primero arma un mapa con sus especificaciones, código, pruebas y datos, y después la recorre desde seis ángulos: si cumple la especificación, cómo se mueven los datos, las conexiones con otros sistemas, los casos de error, la cobertura de pruebas y los problemas de concurrencia. Junta los hallazgos, quita los repetidos y te pregunta cuáles de los confirmados registrar como errores. Solo diagnostica, nunca corrige.

- **Cuándo se usa:** Cuando una parte del sistema vive dando problemas y arreglar un error puntual no basta.
- **Qué necesita:** Que indiques la funcionalidad a revisar. Si el registro de errores no existe, crea lo mínimo (`_encore_bugs/README.md` y `_encore_bugs/taxonomy.yaml`).
- **Qué deja:** El informe en `_encore_bugs/<contexto>/inspections/<barrido>/report.md`, los errores aceptados en `_encore_bugs/<contexto>/bugs/` y las vistas actualizadas en `_encore_bugs/<contexto>/generated/`. Sus afirmaciones van en `_encore_sdd/claims/encore-depth-inspection.jsonl`.
- **Quién lo llama:** tú, con `/encore-depth-inspection`.

### Calidad del código

Para mejorar código que ya funciona, sin cambiar lo que hace. Se parte por `/encore-refactor`, que hace la lista y dice a quién llamar.

#### encore-refactor

Revisa código que ya funciona y hace una lista de mejoras posibles, sin aplicar ninguna. Clasifica cada una según el especialista que la resolvería y las ordena por conveniencia real: impacto, costo y riesgo, con prioridad para el código que más se ejecuta o más cambia. Después te muestra un menú para elegir y pasa la elegida al especialista, de a uno por vez. En piloto automático elige solo, con un tope de 3 mejoras por ciclo.

- **Cuándo se usa:** Cuando quieres mejorar el código por dentro y no sabes por dónde empezar. Es la puerta de entrada del equipo de calidad.
- **Qué necesita:** Código existente y el área que quieres revisar. Si existen `_encore_sdd/esencia.md` y las especificaciones, las usa para saber qué no puede cambiar.
- **Qué deja:** `_encore_refactor/README.md` la primera vez, una ficha por mejora en `_encore_refactor/<contexto>/opportunities/` y las vistas en `_encore_refactor/<contexto>/generated/`.
- **Quién lo llama:** tú, con `/encore-refactor`.

#### encore-simplify

Cambia una lógica enredada por una más simple que da el mismo resultado. Primero distingue si la complejidad sobra o si una regla del negocio la exige; en el segundo caso no la toca y la documenta. Te muestra el plan con una tabla de casos, entrada y salida, que prueba que ambas versiones responden igual, incluso en casos límite. En paso a paso aplica el cambio solo con tu aprobación. En piloto automático no la espera: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. Si las pruebas fallan, revierte.

- **Cuándo se usa:** Cuando una lógica cuesta de entender y quieres claridad. Si lo que buscas es velocidad, corresponde `encore-performance`.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`, y pruebas que fijen el resultado actual (si faltan, ofrece crearlas). Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md`, `CHG-NNN.diff` y las evidencias en `before-after/` y `safety-net/`. El cambio queda en tu código si se aprueba.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-simplify`.

#### encore-restructure

Ordena por dentro una función o clase sin cambiar lo que hace. Aplica cambios conocidos y pequeños, como separar una función larga, mejorar un nombre, quitar duplicación o aclarar una condición enredada. Cada paso se puede deshacer, y te muestra el plan y los cambios para que los apruebes. En piloto automático no espera tu aprobación: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. Al final corre las pruebas y, si fallan, revierte.

- **Cuándo se usa:** Cuando una función o clase es larga, repetitiva o difícil de leer.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`, y pruebas que fijen el comportamiento actual (si faltan, ofrece crearlas). Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md`, `CHG-NNN.diff` y la evidencia de las pruebas en `safety-net/`. El cambio queda en tu código si se aprueba.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-restructure`.

#### encore-modularize

Divide un archivo o una parte del código que hace demasiadas cosas en módulos más pequeños, cada uno con una responsabilidad clara. Muestra cómo están repartidas hoy las responsabilidades y cómo quedarían, y en paso a paso mueve el código solo después de tu aprobación. En piloto automático no la espera: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. Respeta las divisiones del negocio descritas en `esencia.md` y en las especificaciones confirmadas. Al final corre las pruebas y, si fallan, revierte.

- **Cuándo se usa:** Cuando un archivo o carpeta mezcla varias responsabilidades y cuesta ubicarse en él.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`, y pruebas que cubran lo que se va a separar (si faltan, ofrece crearlas). Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md`, `CHG-NNN.diff` y la evidencia de las pruebas en `safety-net/`. Los módulos nuevos quedan en tu código si se aprueba.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-modularize`.

#### encore-decouple

Reduce las dependencias directas entre partes del código para que sea más fácil cambiarlas y probarlas por separado. Cuenta las dependencias antes, propone cómo cortarlas (por ejemplo, romper un círculo en que dos partes dependen una de la otra) y te muestra el plan y los cambios para que los apruebes. Después vuelve a contar y corre las pruebas; si fallan, revierte. En piloto automático no espera tu aprobación: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. No reparte responsabilidades entre módulos ni toca la lógica interna.

- **Cuándo se usa:** Cuando cambiar una parte del código obliga a tocar otras, o no puedes probar un componente por separado.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`, y pruebas que fijen el comportamiento actual (si faltan, ofrece crearlas). Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md` con la medición antes y después, `CHG-NNN.diff` y las evidencias. El cambio queda en tu código si se aprueba.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-decouple`.

#### encore-standardize

Unifica los nombres, el formato y la organización del código según el estilo que el proyecto ya usa. Primero detecta ese estilo; si no hay uno claro, te muestra las opciones y tú eliges. Agrupa los cambios en lotes fáciles de revisar y, en paso a paso, aplica cada uno con tu aprobación. En piloto automático no la espera: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. No cambia lo que hace el código, y antes de renombrar algo busca todos los lugares donde se usa.

- **Cuándo se usa:** Cuando el código mezcla estilos y quieres que se vea parejo.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`. Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `transformation.md` y un `CHG-NNN.diff` por lote. Los cambios quedan en tu código si se aprueban.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-standardize`.

#### encore-performance

Hace que una parte del código use menos tiempo, memoria o recursos, sin cambiar el resultado. Mide antes, ubica el punto lento con evidencia, propone la mejora y, en paso a paso, la aplica solo con tu aprobación. En piloto automático no la espera: aplica solo en las rutas que liberaste y solo si las pruebas pasan antes y después. Luego comprueba que las mismas entradas dan las mismas salidas y vuelve a medir. Si el número no mejoró, deshace el cambio.

- **Cuándo se usa:** Cuando una parte del sistema es lenta o gasta demasiado y quieres una mejora comprobada con números.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`, y pruebas que fijen el resultado actual (si faltan, ofrece crearlas). Para aplicar cambios, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md` con la medición antes y después, `CHG-NNN.diff` y las evidencias en `before-after/` y `safety-net/`. El cambio queda en tu código si se aprueba.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-performance`.

#### encore-prune

Elimina código que ya nadie usa, pero solo si puede demostrarlo. Exige dos pruebas: que ninguna parte del código lo llame y que tampoco se active de otra forma, como una ruta, un evento, una configuración o una tarea programada. Si queda una duda, o si el código cumple una regla de negocio confirmada, no lo borra y lo deja anotado como sospechoso. Siempre te pide aprobación antes de eliminar, y en piloto automático nunca elimina: deja la propuesta preparada.

- **Cuándo se usa:** Cuando sospechas que hay código abandonado y quieres limpiarlo sin riesgo.
- **Qué necesita:** El registro `_encore_refactor/`, que crea `/encore-refactor`. Para eliminar en tu código, debes liberar las rutas en `.encorelab/config.json`.
- **Qué deja:** En `_encore_refactor/<contexto>/transformations/OPP-.../`: `plan.html`, `transformation.md`, la prueba de que el código no se usa en `before-after/` y `CHG-NNN.diff`, que permite deshacer la eliminación.
- **Quién lo llama:** `/encore-refactor` o tú, con `/encore-prune`.

### Funciones nuevas

Para agregar o cambiar una función en un sistema que ya tienes, una a la vez. Se parte por `/encore-forward`.

#### encore-forward

Es la puerta de entrada para construir o cambiar una función de tu sistema (una feature). Mira qué archivos existen en la carpeta de la feature activa y con eso deduce en qué paso vas: requisitos, plan, lista de tareas, código o cierre. Te dice cuál es el agente siguiente y por qué, y espera que escribas CONTINUAR. En piloto automático no espera: sigue las instrucciones de `encore-forward-autonomous`.

- **Cuándo se usa:** Cuando quieres agregar o cambiar una función, de a una, y que el sistema te vaya diciendo qué paso sigue.
- **Qué necesita:** Nada. Si no hay análisis previo del sistema, trabaja como proyecto nuevo.
- **Qué deja:** No escribe documentos de la feature. Solo crea `_encore_sdd/` y `_encore_forward/` si faltan, y guarda en `.encorelab/state.json` cómo quieres organizar las especificaciones.
- **Quién lo llama:** `/encore-greenfield`, `/encore-pricing` o tú, con `/encore-forward`.

#### encore-forward-autonomous

Toma una lista de features y las desarrolla una tras otra, desde los requisitos hasta el cierre, sin detenerse entre pasos. Hace una sola entrevista al inicio: qué features, hasta dónde llegar, qué hacer con las dudas y qué hacer si algo falla. Antes de partir revisa los permisos y el contexto que necesitará. Después solo se detiene por una lista cerrada de motivos, y nunca publica, sube cambios ni borra archivos que ya existían.

- **Cuándo se usa:** Cuando tienes varias features en lista, o quieres dejar una corriendo sin supervisión.
- **Qué necesita:** Una lista de features (carpetas que ya existen o descripciones). Para escribir código también necesita contexto en `_encore_sdd/`: el análisis del sistema (`architecture.md` con `domain.md`) o, si es un proyecto nuevo, `prd.md` con especificaciones en `sdd/`. Además necesita tu permiso de edición en `.encorelab/config.json`.
- **Qué deja:** El avance en `.encorelab/forward-autonomous.json`, los archivos de cada paso en `_encore_forward/<NNN>-<nombre>/`, el código en las rutas que liberaste y un informe final en el chat.
- **Quién lo llama:** `/encore-forward` o tú, con `/encore-forward-autonomous`.

#### encore-requirements

Convierte una idea escrita en una frase o un párrafo en un documento de requisitos completo. Antes de escribir lee lo que ya se sabe del sistema en `_encore_sdd/` y cita esas fuentes. Marca con `[DUDA]` lo que falta o es ambiguo, con un máximo de tres marcas, y revisa su propio texto hasta tres veces. Si ya había otra feature en curso, te pregunta si la continúas, abres una en paralelo o la abandonas.

- **Cuándo se usa:** Cuando empiezas una feature nueva. Es el primer paso del ciclo forward.
- **Qué necesita:** Una descripción de lo que quieres construir. El análisis en `_encore_sdd/` ayuda, pero no es obligatorio.
- **Qué deja:** `_encore_forward/<NNN>-<nombre>/requirements.md` y la feature activa anotada en `.encorelab/active-requirements.json`.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous`, `/encore-greenfield` o tú, con `/encore-requirements`.

#### encore-clarify

Busca en los requisitos las marcas `[DUDA]`, las frases vagas, los términos sin definir y los casos que nadie consideró. Elige como máximo cinco preguntas, ordenadas por cuánto afectan al plan, y te las presenta con alternativas o con respuesta corta. Luego incorpora tus respuestas en el mismo documento y borra las dudas resueltas.

- **Cuándo se usa:** Cuando los requisitos quedaron con dudas y quieres resolverlas antes de planificar. Es un paso opcional.
- **Qué necesita:** Una feature activa con su `requirements.md`.
- **Qué deja:** El mismo `_encore_forward/<NNN>-<nombre>/requirements.md`, con una sección `## Aclaraciones` y las dudas resueltas.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous` o tú, con `/encore-clarify`.

#### encore-requirements-quality

Revisa si los requisitos están bien escritos, no si el código funciona. Hace entre diez y treinta preguntas sobre claridad, secciones completas, términos consistentes, casos límite y ausencia de jerga. Al final da un veredicto: aprobado, aprobado con reservas o reprobado, con el motivo de cada punto fallido. No modifica los requisitos.

- **Cuándo se usa:** Cuando quieres comprobar que los requisitos se entienden sin ambigüedad. Es un paso opcional.
- **Qué necesita:** Una feature activa con su `requirements.md`.
- **Qué deja:** `_encore_forward/<NNN>-<nombre>/audit/requirements-audit.md`.
- **Quién lo llama:** `/encore-forward-autonomous` o tú, con `/encore-requirements-quality`.

#### encore-plan

Traduce los requisitos en una propuesta técnica. Describe solo lo que cambia respecto de lo que ya existe, sin volver a explicar todo el sistema. Compara alternativas, anota cambios de datos y de conexiones con otros sistemas, y marca cuánta confianza tiene cada decisión. Si quedan dudas sin resolver y decides seguir, las convierte en supuestos visibles.

- **Cuándo se usa:** Cuando los requisitos están listos y hay que decidir cómo se va a construir.
- **Qué necesita:** Una feature activa con su `requirements.md`.
- **Qué deja:** En `_encore_forward/<NNN>-<nombre>/`: `roadmap.md`, `investigation.md`, `data-delta.md`, `onboarding.md` y, solo si cambian conexiones externas, `interfaces/<nombre>.md`.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous`, `/encore-greenfield` o tú, con `/encore-plan`.

#### encore-to-do

Divide el plan en tareas pequeñas, cada una terminable de una vez y sin preguntas a mitad de camino. Las ordena en cinco grupos: preparación, pruebas, núcleo, integración y pulido. A cada una le pone un número fijo (`T001`, `T002`), de qué otras depende, qué archivo toca y si puede hacerse en paralelo.

- **Cuándo se usa:** Cuando el plan está listo y falta convertirlo en una lista de trabajo.
- **Qué necesita:** Una feature activa con su `roadmap.md`.
- **Qué deja:** `_encore_forward/<NNN>-<nombre>/actions.md`, con todas las tareas sin marcar.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous`, `/encore-greenfield` o tú, con `/encore-to-do`.

#### encore-audit

Compara los requisitos, el plan y la lista de tareas para encontrar contradicciones y vacíos. Revisa, por ejemplo, que cada requisito tenga una decisión, que cada decisión tenga una tarea y que nada contradiga las reglas confirmadas del sistema actual. Clasifica cada hallazgo en cuatro niveles de gravedad, de crítico a bajo. Nunca corrige los documentos: solo informa y te dice con qué agente corregir.

- **Cuándo se usa:** Antes de escribir código, si desconfías de que los tres documentos calcen entre sí. Es un paso opcional.
- **Qué necesita:** Una feature activa con `requirements.md`, `roadmap.md` y `actions.md`.
- **Qué deja:** `_encore_forward/<NNN>-<nombre>/audit/cross-check.md`.
- **Quién lo llama:** `/encore-forward-autonomous` o tú, con `/encore-audit`.

#### encore-coding

Escribe el código siguiendo la lista de tareas, grupo por grupo y respetando las dependencias. Marca cada tarea terminada y, si una falla, se detiene y te avisa. Solo toca archivos de tu proyecto si tú lo permitiste en `.encorelab/config.json`, y nunca cambia ese permiso por su cuenta. Al final deja escrito qué partes del sistema tocó y qué reglas hay que vigilar en el futuro.

- **Cuándo se usa:** Cuando la lista de tareas está lista y quieres pasar al código.
- **Qué necesita:** El `actions.md` de la feature, tu permiso de edición y contexto en `_encore_sdd/`: `architecture.md` con `domain.md`, o `prd.md` con al menos una especificación en `sdd/`.
- **Qué deja:** El código en tu proyecto y, en `_encore_forward/<NNN>-<nombre>/`: `actions.md` con las tareas marcadas, `progress.jsonl`, `legacy-impact.md` y `regression-watch.md`.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous`, `/encore-greenfield` o tú, con `/encore-coding`.

#### encore-sync

Pone al día la documentación del sistema después de entregar una feature. Resume lo que cambió en un documento anexo (una adenda) que dice qué parte de la documentación hay que leer distinto. No corrige los documentos originales. El anexo vale hasta que vuelvas a analizar el sistema completo con `/encorelab`.

- **Cuándo se usa:** Después de terminar el código de una feature, para que la documentación no quede atrasada.
- **Qué necesita:** Una feature activa que ya pasó por el código y tiene su `legacy-impact.md`.
- **Qué deja:** `_encore_sdd/addenda/<NNN>-<nombre>.md`.
- **Quién lo llama:** `/encore-forward`, `/encore-forward-autonomous` o tú, con `/encore-sync`.

#### encore-add

Aplica un ajuste corto sobre una feature ya entregada, como agrandar un título o cambiar un texto. Primero anota el ajuste en los requisitos y después lo implementa, para que el documento no quede atrás del código. Rechaza el pedido si exige una librería nueva, un cambio en la estructura de los datos, una pantalla o un comando nuevos, o cualquier cambio en el acceso, los permisos o los pagos. También lo rechaza si no trata de lo que esa feature entregó.

- **Cuándo se usa:** Cuando la feature ya está entregada y aparece un detalle pequeño. Puedes usarlo varias veces.
- **Qué necesita:** Una feature activa que ya pasó por el código (con `legacy-impact.md`) y tu permiso de edición.
- **Qué deja:** El ajuste en el código y líneas nuevas en `requirements.md`, `actions.md`, `legacy-impact.md` y `progress.jsonl`, dentro de `_encore_forward/<NNN>-<nombre>/`.
- **Quién lo llama:** tú, con `/encore-add`.

#### encore-code-express

Hace en una sola pasada lo que el ciclo completo hace en varios pasos: tres preguntas, una especificación breve, el código y el registro de lo que tocó. No se detiene entre la especificación y el código. Antes de partir mide el tamaño del cambio y lo rechaza si toca más de tres módulos, migra datos, cambia algo público que otros ya usan, altera el acceso, los permisos o los pagos que ya existen, o exige más de doce tareas. Si no tiene permiso para editar, igual deja lista la especificación.

- **Cuándo se usa:** Cuando el cambio es pequeño y el sistema ya fue analizado antes.
- **Qué necesita:** Contexto en `_encore_sdd/` (`architecture.md` con `domain.md`, o `prd.md` con especificaciones en `sdd/`) y tu permiso de edición para escribir el código.
- **Qué deja:** El código y, en `_encore_forward/<NNN>-<nombre>/`: `requirements.md`, `roadmap.md`, `actions.md`, `progress.jsonl`, `legacy-impact.md` y `regression-watch.md`.
- **Quién lo llama:** tú, con `/encore-code-express`.

#### encore-principles

Crea o actualiza las reglas permanentes del proyecto, esas que valen para todas las features. Te pide cada principio con un título corto, una descripción y un ejemplo, y los numera. Si retiras uno, no lo borra: lo marca con la fecha. También sugiere qué plantillas convendría ajustar, pero no las cambia.

- **Cuándo se usa:** Cuando quieres fijar o cambiar una regla duradera del proyecto. Se usa pocas veces, incluso antes de la primera feature.
- **Qué necesita:** Nada. Tú aportas los principios.
- **Qué deja:** `.encorelab/principles.md` y un informe con fecha en `.encorelab/principles-impact-YYYYMMDD.md`.
- **Quién lo llama:** tú, con `/encore-principles`.

#### encore-forward-resume

Retoma una feature que dejaste en pausa y la vuelve la activa. Te muestra la lista de pausadas, con la etapa y el avance de cada una, y tú eliges. La feature que estaba activa pasa a la lista de pausadas si no estaba terminada. No crea features ni borra carpetas.

- **Cuándo se usa:** Cuando dejaste una feature a medias y quieres volver a ella.
- **Qué necesita:** Una feature activa y al menos una pausada en `.encorelab/active-requirements.json`.
- **Qué deja:** `.encorelab/active-requirements.json` actualizado con la feature elegida.
- **Quién lo llama:** tú, con `/encore-forward-resume`.

### Ideas

Para aclarar una idea y decidir un camino antes de construir. Se parte por `/encore-brainstorm`.

#### encore-brainstorm

Conduce una conversación ordenada para aclarar una idea antes de escribir código. Abre una sesión con su propia carpeta, guarda tu idea tal como la dijiste y mira qué documentos ya existen para saber en qué etapa vas. Después pasa por cinco agentes en orden: `encore-framer`, `encore-explorer`, `encore-challenger`, `encore-arbiter` y `encore-pre-spec`. En paso a paso te pide escribir CONTINUAR entre uno y otro; en piloto automático los encadena solo. Al terminar te dice con qué seguir: `/encoreidea` si es un producto nuevo, que toma la decisión y el paquete mínimo como la idea ya enmarcada, o `/encorelab` con la ruta `mejora` si la idea toca un sistema que ya existe.

- **Cuándo se usa:** Cuando tienes una idea todavía en bruto, para un proyecto nuevo o para un sistema que ya existe, y quieres pensarla antes de construir.
- **Qué necesita:** Solo la idea en una o dos frases; si ya hay documentación del sistema en `_encore_sdd/`, la usa como apoyo, y si no la hay, sigue igual.
- **Qué deja:** La carpeta `_encore_sdd/brainstorms/<NNN>-<nombre-corto>/` con `idea.md`, y el estado de la sesión en `.encorelab/active-ideation.json`. En esa misma carpeta sus cinco agentes dejan `framing.md`, `options.md`, `risks.md`, `decision.md` y `pre-spec.md`.
- **Quién lo llama:** tú, con `/encore-brainstorm`.

#### encore-framer

Separa el problema de la solución. Primero revisa si lo que trajiste es un problema concreto o una solución ya pensada, y te lo dice sin rodeos. Luego te hace cinco preguntas, de a una: cuándo ocurrió de verdad, quién lo sufre, en qué momento, qué pasa si nadie hace nada en 12 meses y qué resultado buscas. Lo que no sabes queda marcado como indefinido, nunca inventado.

- **Cuándo se usa:** Al empezar a aclarar una idea, sobre todo si llegaste pidiendo una herramienta y no contando un problema.
- **Qué necesita:** Una sesión abierta con `/encore-brainstorm`, es decir, `.encorelab/active-ideation.json` y el archivo `idea.md` de esa sesión.
- **Qué deja:** `_encore_sdd/brainstorms/<sesión>/framing.md`, y la sesión lista para la etapa de opciones.
- **Quién lo llama:** `/encore-brainstorm` o tú, con `/encore-framer`.

#### encore-explorer

Abre entre tres y cinco caminos realmente distintos para resolver el problema. Siempre incluye dos: no construir nada y usar algo que ya existe. Para cada camino anota cómo resuelve el problema, el esfuerzo, qué cambia en el sistema actual, qué tan fácil es echarse atrás y qué tiene que ser cierto para que funcione. Tiene prohibido recomendar uno, porque eso le toca a `encore-arbiter`.

- **Cuándo se usa:** Cuando el problema ya está claro y quieres ver todas las alternativas antes de encariñarte con una.
- **Qué necesita:** El archivo `framing.md` de la sesión de ideación, que escribe `encore-framer`.
- **Qué deja:** `_encore_sdd/brainstorms/<sesión>/options.md`, con las opciones y ninguna elegida.
- **Quién lo llama:** `/encore-brainstorm` o tú, con `/encore-explorer`.

#### encore-challenger

Intenta botar cada opción mientras todavía es barato hacerlo. Imagina que pasaron 12 meses y el proyecto fracasó, escribe de dos a cuatro titulares de ese fracaso y te pregunta cuál te asusta más. Después, para cada opción, anota el supuesto que la mata si resulta falso, cómo probarlo barato, el costo que nadie presupuestó y el momento desde el que arrepentirse sale caro. Trata a todas con el mismo rigor, también a la de no construir.

- **Cuándo se usa:** Cuando ya tienes las opciones sobre la mesa y quieres conocer sus riesgos antes de elegir.
- **Qué necesita:** Los archivos `framing.md` y `options.md` de la sesión de ideación.
- **Qué deja:** `_encore_sdd/brainstorms/<sesión>/risks.md`, con los riesgos por opción y hasta cinco preguntas que hay que responder antes de decidir.
- **Quién lo llama:** `/encore-brainstorm` o tú, con `/encore-challenger`.

#### encore-arbiter

Pone nota de 1 a 5 a cada opción en cuatro criterios: cuánto resuelve el problema, esfuerzo, riesgo que queda y costo en el sistema actual. Suma las notas, recomienda una opción y dice qué pierdes al elegirla y en qué caso cambiaría la recomendación. La decisión es tuya: en paso a paso no escribe el documento hasta que respondas, y si eliges otra cosa deja anotada la diferencia. En piloto automático toma la recomendada, o la más fácil de deshacer si hay empate, y la deja pendiente de tu revisión.

- **Cuándo se usa:** Cuando ya conoces las opciones y sus riesgos, y toca elegir una.
- **Qué necesita:** Los archivos `framing.md`, `options.md` y `risks.md` de la sesión de ideación.
- **Qué deja:** `_encore_sdd/brainstorms/<sesión>/decision.md`, con las notas, la recomendación, tu elección y los riesgos que aceptas.
- **Quién lo llama:** `/encore-brainstorm` o tú, con `/encore-arbiter`.

#### encore-pre-spec

Toma la decisión y arma el paquete mínimo para que el paso siguiente parta bien. Escribe en frases cortas el problema, el camino elegido, la primera entrega más pequeña que ya sirve, lo que queda fuera, las restricciones y cómo sabrás que está listo. Te hace como máximo tres preguntas, y lo que sigue abierto queda marcado como `[DUDA]`. No escribe requisitos ni diseña la solución técnica.

- **Cuándo se usa:** Cuando ya decidiste el camino y quieres pasar de la conversación al desarrollo sin perder lo conversado.
- **Qué necesita:** Los archivos `framing.md`, `options.md`, `risks.md` y `decision.md` de la sesión de ideación.
- **Qué deja:** `_encore_sdd/brainstorms/<sesión>/pre-spec.md` y la sesión marcada como terminada. También te sugiere el comando que sigue: `/encoreidea` para un producto nuevo (o `/encore-greenfield` si solo quieres el PRD, sin el ciclo), `/encorelab` con la ruta `mejora` para un sistema existente (o `/encore-requirements` para una función suelta) y `/encore-migrate` para profundizar una migración.
- **Quién lo llama:** `/encore-brainstorm` o tú, con `/encore-pre-spec`.

### Producto nuevo paso a paso

Una alternativa a `/encoreidea` más conversada, que llega hasta las especificaciones. Se parte por `/encore-greenfield`.

#### encore-greenfield

Lleva una idea desde una frase hasta las especificaciones de un producto nuevo. Guarda tu idea y ejecuta en orden `encore-ideator`, `encore-persona-researcher`, `encore-drafter` y `encore-spec-sdd`. En modo guiado te pide CONTINUAR entre uno y otro, y termina en las especificaciones. En modo exprés te entrevista una sola vez al inicio y sigue hasta el código con `encore-requirements`, `encore-plan`, `encore-to-do` y `encore-coding`.

- **Cuándo se usa:** Cuando partes un proyecto desde cero y quieres personas tipo, documento de producto y especificaciones con nota; no es lo mismo que `/encoreidea`, el comando del ciclo estándar para una idea nueva.
- **Qué necesita:** Una idea en una frase o un párrafo corto. Si el proyecto todavía no está preparado, el propio agente lo prepara con `encorelab init --yes`. El modo exprés usa además cuatro agentes del equipo forward (`encore-requirements`, `encore-plan`, `encore-to-do` y `encore-coding`), que también son extendidos y deben estar instalados.
- **Qué deja:** En `_encore_sdd/`: `newproject-brief.md`, y por medio de sus agentes `ideation.md`, `personas.md`, `prd.md` y `sdd/<componente>.md`. En modo exprés también deja los documentos de la función en `_encore_forward/<NNN>-<nombre>/` y el código nuevo.
- **Quién lo llama:** tú, con `/encore-greenfield`.

#### encore-ideator

Explora la idea en bruto con seis preguntas, de a una: qué problema resuelve, qué valor entrega, qué alternativas existen, para quién es, cómo medirás el éxito y qué supuestos podrían matar el proyecto. Si ya terminaste una sesión de `/encore-brainstorm`, aprovecha esas respuestas y solo pregunta lo que falta. Resume todo en un documento y marca como indefinido lo que no respondiste.

- **Cuándo se usa:** Como primer paso de un proyecto nuevo, cuando solo tienes la idea escrita en una frase.
- **Qué necesita:** El archivo `_encore_sdd/newproject-brief.md`, que crea `/encore-greenfield`.
- **Qué deja:** `_encore_sdd/ideation.md`, con problema, valor, alternativas, público, métricas de éxito y supuestos por validar.
- **Quién lo llama:** `/encore-greenfield` o tú, con `/encore-ideator`.

#### encore-persona-researcher

Convierte el público objetivo en una, dos o tres personas tipo, según lo que elijas. Para cada una te pregunta su contexto diario, su nivel técnico y su objetivo de fondo. Luego propone su recorrido con el producto en cinco a siete pasos y lo ajusta contigo hasta dos veces.

- **Cuándo se usa:** Cuando la idea ya está explorada y necesitas saber con más detalle para quién es el producto.
- **Qué necesita:** El archivo `_encore_sdd/ideation.md`, que escribe `encore-ideator`.
- **Qué deja:** `_encore_sdd/personas.md`, con el perfil y el recorrido de cada persona tipo.
- **Quién lo llama:** `/encore-greenfield` o tú, con `/encore-persona-researcher`.

#### encore-drafter

Junta la exploración de la idea y las personas tipo en un PRD, el documento que describe qué producto se va a construir. Escribe nueve secciones: problema, personas, métricas de éxito, alcance, lo que queda fuera, restricciones, dependencias externas, riesgos y criterios de aceptación. Te hace como máximo dos preguntas sobre los vacíos más importantes. Lo que siga faltando queda marcado como indefinido y listado al final.

- **Cuándo se usa:** Cuando ya tienes la idea explorada y las personas tipo, y quieres un solo documento que explique el producto.
- **Qué necesita:** Los archivos `_encore_sdd/ideation.md` y `_encore_sdd/personas.md`; los dos son obligatorios.
- **Qué deja:** `_encore_sdd/prd.md`.
- **Quién lo llama:** `/encore-greenfield` o tú, con `/encore-drafter`.

#### encore-spec-sdd

Divide el PRD (el documento del producto) en componentes y te pide confirmar esa división. Escribe una especificación por componente, con requisitos que se pueden probar, casos de error y criterios de aceptación. Le pone nota de 0 a 100 a cada una y, si queda bajo 80, la corrige y la vuelve a medir, con un máximo de tres vueltas. También sirve por separado para evaluar una especificación que ya tengas.

- **Cuándo se usa:** Cuando el documento del producto está listo y hay que bajarlo a especificaciones que se puedan programar, o cuando quieres saber qué tan buena es una especificación existente.
- **Qué necesita:** El archivo `_encore_sdd/prd.md`; para evaluar una especificación suelta basta con la ruta de ese archivo.
- **Qué deja:** Un archivo `_encore_sdd/sdd/<componente>.md` por componente, con su nota, vacíos y sugerencias al final.
- **Quién lo llama:** `/encore-greenfield` o tú, con `/encore-spec-sdd`.

### Migración

Para planificar el paso de un sistema antiguo a otra tecnología. Se parte por `/encore-migrate`.

#### encore-migrate

Dirige la planificación del paso de un sistema antiguo a una tecnología nueva, sin tocar el código antiguo ni escribir el nuevo. Revisa que exista la documentación del sistema y te hace una entrevista corta sobre objetivo, métricas, plazos, riesgos, tecnología de destino y alcance. Luego ejecuta en orden `encore-paradigm-advisor`, `encore-curator`, `encore-migration-strategist`, `encore-migration-designer`, `encore-screen-translator` y `encore-inspector`, y se detiene contigo en cada decisión grande. Con `--auto` o en piloto automático usa valores por defecto y los deja anotados para que los revises.

- **Cuándo se usa:** Cuando el sistema actual ya está documentado y quieres un plan completo para reconstruirlo en otra tecnología.
- **Qué necesita:** La documentación del sistema en `_encore_sdd/`: son obligatorios `code-analysis.md`, `domain.md`, `architecture.md`, `dependencies.md`, `inventory.md`, `gaps.md` y `confidence-report.md`.
- **Qué deja:** En `_encore_sdd/migration/`: `migration_brief.md`, `ambiguity_log.md` (dudas y cómo se resolvieron), `handoff.md` (entrega para quien programe), `.state.json` y la carpeta `.logs/`. Ahí quedan también los documentos de sus seis agentes, incluidas las especificaciones de las pantallas. En `_encore_sdd/screens/` van solo la lista de pantallas (`inventory.json`) y la carpeta `golden/`, con las referencias para compararlas con las originales.
- **Quién lo llama:** tú, con `/encore-migrate`.

#### encore-paradigm-advisor

Te avisa cuando cambiar de tecnología también cambia la forma de pensar el sistema. Con la documentación detecta el paradigma actual, que es la manera de organizar el código (pasos en orden, objetos, eventos, entre otras), y cuál es el natural en la tecnología de destino. Si son distintos, te muestra al menos cuatro consecuencias con ejemplos de tu propio sistema. Después presenta tres opciones, que son adoptar el nuevo, forzar uno parecido al actual o mezclar, y registra tu elección con su razón.

- **Cuándo se usa:** Al comienzo de una migración, antes de decidir qué reglas se llevan y cómo se diseña el sistema nuevo.
- **Qué necesita:** El archivo `_encore_sdd/migration/migration_brief.md` con la tecnología de destino escrita, y la documentación del sistema actual en `_encore_sdd/`.
- **Qué deja:** `_encore_sdd/migration/paradigm_decision.md`, que todos los agentes siguientes de la migración deben leer.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-paradigm-advisor`.

#### encore-curator

Revisa una por una las reglas de negocio del sistema actual y les da destino: migrar, descartar o dejar para que decidas tú. Las reglas ambiguas o sin respaldo pasan a tu decisión, con una recomendación. En piloto automático se aplica esa recomendación y queda anotada para que la revises. Las que solo se dedujeron del código se migran con un aviso para validarlas al programar. Descarta las que chocan con el alcance o las que solo existían por la forma antigua de programar, y explica por qué. Cada regla queda con la fuente de donde salió.

- **Cuándo se usa:** Cuando ya se eligió el paradigma del sistema nuevo y hay que decidir qué reglas se llevan y cuáles no.
- **Qué necesita:** Los archivos `migration_brief.md` y `paradigm_decision.md` en `_encore_sdd/migration/`, además de la documentación del sistema actual.
- **Qué deja:** `target_business_rules.md` y `discard_log.md` en `_encore_sdd/migration/`, con `ambiguity_log.md` al día. También registra sus afirmaciones con evidencia en `_encore_sdd/claims/encore-curator.jsonl`.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-curator`.

#### encore-migration-strategist

Compara al menos dos maneras de pasar del sistema antiguo al nuevo, por ejemplo cambiar todo de una vez o ir reemplazando por partes. Las pesa según el tamaño del sistema, las restricciones, el cambio de paradigma y cuánto cambio estás dispuesto a asumir. Recomienda una con su razón, pero la elección es tuya. También arma la lista de riesgos con responsables y el plan del día del cambio, con los pasos para volver atrás.

- **Cuándo se usa:** Cuando ya sabes qué reglas se migran y hay que decidir cómo y en qué orden se hace el cambio.
- **Qué necesita:** Los archivos `migration_brief.md`, `paradigm_decision.md` y `target_business_rules.md` en `_encore_sdd/migration/`.
- **Qué deja:** `migration_strategy.md`, `risk_register.md` y `cutover_plan.md` en `_encore_sdd/migration/`.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-migration-strategist`.

#### encore-migration-designer

Diseña el sistema nuevo en dos fases. Primero mira cómo está organizado el código actual, propone una organización moderna y te deja elegir entre conservar, modernizar o mezclar. Con esa decisión aprobada, escribe la arquitectura, el modelo del negocio, el modelo de datos y el plan para mover los datos. Cada pieza nueva debe decir de qué parte del sistema antiguo viene.

- **Cuándo se usa:** Cuando ya se eligió la estrategia de migración y hace falta el diseño del sistema nuevo.
- **Qué necesita:** Los archivos `migration_brief.md`, `paradigm_decision.md`, `target_business_rules.md` y `migration_strategy.md` en `_encore_sdd/migration/`, con la estrategia ya confirmada por ti.
- **Qué deja:** En `_encore_sdd/migration/`: `topology_decision.md` en la primera fase, y `target_architecture.md`, `target_domain_model.md`, `target_data_model.md` y `data_migration_plan.md` en la segunda.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-migration-designer`.

#### encore-screen-translator

Convierte cada pantalla del sistema antiguo en una descripción precisa para quien programe la nueva. Primero detecta la plataforma de origen y la de destino, hace la lista de pantallas y te pide elegir el modo: literal (igual al original), modernizado o híbrido (unas pantallas de cada forma). Después escribe la especificación de cada pantalla, conserva los textos tal cual y anota las diferencias para que las apruebes. Si el sistema no tiene pantallas, lo deja escrito y se salta el trabajo.

- **Cuándo se usa:** Cuando el sistema que vas a migrar tiene pantallas y no quieres que quien programe las invente.
- **Qué necesita:** Dentro de la migración, `migration_brief.md`, `paradigm_decision.md`, `topology_decision.md` aprobado y `target_architecture.md`; si lo llamas aparte, te pregunta la plataforma de destino.
- **Qué deja:** `screen_modernization_decision.md`, `target_screens.md` y `screen_deviation_log.md` en `_encore_sdd/migration/`. En `_encore_sdd/screens/` deja `inventory.json` y `golden/manifest.yaml`, que lista los comandos sugeridos para capturar las pantallas originales. Si falta un color o medida en el sistema de diseño, lo agrega en `_encore_sdd/design-system/tokens-derived.md`.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-screen-translator`.

#### encore-inspector

Define cómo demostrar que el sistema nuevo se comporta igual que el antiguo en lo que importa. Elige los métodos de comparación y el criterio para aceptar la igualdad, y escribe un archivo de escenarios por cada flujo crítico, en frases del tipo Dado, Cuando y Entonces. Si cambió el paradigma, agrega comprobaciones extra, como el orden de los mensajes. También deja una versión que el comando `encorelab parity` puede ejecutar, y la prueba contra el sistema antiguo antes de terminar.

- **Cuándo se usa:** Al final de la planificación de una migración, cuando el diseño está aprobado y hay que fijar cómo se comprobará que nada se perdió.
- **Qué necesita:** Los archivos `paradigm_decision.md`, `migration_strategy.md`, `target_architecture.md` aprobado y `screen_modernization_decision.md`, y que no queden diferencias de pantallas sin aprobar en `screen_deviation_log.md`.
- **Qué deja:** `parity_specs.md`, `parity_tests/*.feature` y `parity.json` en `_encore_sdd/migration/`. También registra sus afirmaciones con evidencia en `_encore_sdd/claims/encore-inspector.jsonl`.
- **Quién lo llama:** `/encore-migrate` o tú, con `/encore-inspector`.

### Documentación visual

Para mostrar el sistema en un mini-sitio, con mapas y gráficos. Se parte por `/encore-docs`.

#### encore-docs

Dirige al equipo de documentación visual y arma un mini-sitio web que se abre con doble clic, sin servidor ni internet. Primero revisa qué fuentes hay (specs, alma del proyecto, historial y código) y te hace tres preguntas: quién lo va a leer, qué profundidad quieres y qué estilo visual prefieres. Después te muestra el plan y ejecuta en orden a `encore-docs-mapper`, `encore-docs-analyst`, `encore-docs-storyteller` y `encore-docs-publisher`, con una pausa entre cada uno. Con `--auto` o en piloto automático no pregunta, y en piloto nunca regenera un sitio que ya existe.

- **Cuándo se usa:** Cuando quieres mostrarle el sistema a alguien nuevo, a una persona no técnica o a un auditor en páginas navegables, y no solo en archivos de texto.
- **Qué necesita:** Conviene haber corrido antes `/encorelab` para que existan las specs en `_encore_sdd/`; sin ninguna fuente solo genera una portada mínima.
- **Qué deja:** El mini-sitio en `_encore_docs/`, con entrada en `_encore_docs/index.html`, tus respuestas en `_encore_docs/.config.json` y el avance en `_encore_docs/.state.json`.
- **Quién lo llama:** tú, con `/encore-docs`.

#### encore-docs-mapper

Dibuja cómo está organizado el sistema por dentro. Mide los módulos y sus dependencias, y con eso genera un mapa 3D con forma de ciudad y un mapa 2D de módulos conectados, donde los ciclos de dependencias quedan en rojo. Si `_encore_sdd/architecture.md` describe la topología, agrega una página que compara lado a lado el sistema legado, el moderno y, si existe, el híbrido. Si falta una fuente, omite esa página y lo deja anotado.

- **Cuándo se usa:** Cuando quieres ver de un vistazo el tamaño, la complejidad y las conexiones de los módulos, o regenerar solo esas páginas del mini-sitio.
- **Qué necesita:** El código fuente del proyecto y la skill `encore-arquitectura-3d` instalada; `_encore_sdd/architecture.md` es opcional.
- **Qué deja:** `_encore_docs/arquitetura.html`, `_encore_docs/modulos.html`, `_encore_docs/topologia.html` (solo si hay topología) y los datos `_encore_docs/assets/data/modules.json` y `_encore_docs/assets/data/deps.json`.
- **Quién lo llama:** `/encore-docs` o tú, con `/encore-docs-mapper`.

#### encore-docs-analyst

Convierte los números del código en gráficos. Con los datos que dejó `encore-docs-mapper` arma un tablero con cuatro gráficos: líneas de código por carpeta, los 20 módulos más complejos, distribución de tamaños y flujo de dependencias. Si existe `.encorelab/chronicle.md`, crea también una línea de tiempo donde cada evento se abre con un clic. Si faltan los datos de módulos, los extrae antes de seguir.

- **Cuándo se usa:** Cuando necesitas métricas del código fáciles de leer, por ejemplo para una auditoría, o quieres regenerar solo esas páginas.
- **Qué necesita:** Los archivos `modules.json` y `deps.json` de `encore-docs-mapper` (si faltan, los genera) y la skill `encore-highcharts-visualizer` instalada.
- **Qué deja:** `_encore_docs/metricas.html`, `_encore_docs/assets/data/metrics.json` y, solo si hay historial, `_encore_docs/timeline.html` con `_encore_docs/assets/data/timeline.json`.
- **Quién lo llama:** `/encore-docs` o tú, con `/encore-docs-analyst`.

#### encore-docs-storyteller

Cuenta el sistema para personas que recién llegan. Crea un glosario con buscador a partir de `_encore_sdd/esencia.md`, una presentación navegable de 6 a 10 láminas y una página por cada funcionalidad que tenga specs. La presentación se adapta: si falta una página o una fuente, salta esa lámina. Si no hay nada, deja una presentación mínima de portada y cierre.

- **Cuándo se usa:** Cuando quieres que alguien entienda de qué se trata el proyecto en pocos minutos, o regenerar solo el glosario, la presentación o las páginas por funcionalidad.
- **Qué necesita:** Idealmente `_encore_sdd/esencia.md` y specs con `requirements.md` en `_encore_sdd/`; ninguna es obligatoria, pero sin ellas omite el glosario y las páginas por funcionalidad.
- **Qué deja:** `_encore_docs/glossario.html`, `_encore_docs/deck.html`, una página por spec en `_encore_docs/features/` y los datos `_encore_docs/assets/data/soul.json` y `_encore_docs/assets/data/features-index.json`.
- **Quién lo llama:** `/encore-docs` o tú, con `/encore-docs-storyteller`.

#### encore-docs-publisher

Une el trabajo de los otros tres agentes en un solo sitio. Descarga las bibliotecas de gráficos para que todo funcione sin internet, crea el sello visual del proyecto, arma la portada con el índice y pone el menú y el sello pequeño en cada página. También busca páginas HTML que hayan dejado otros agentes y las enlaza sin modificarlas. Antes de terminar revisa los enlaces y hace una prueba de carga de cada página, y te avisa si algo falla.

- **Cuándo se usa:** Al final de la documentación visual, o cuando regeneraste una página suelta y quieres volver a integrar el índice y el menú.
- **Qué necesita:** Las páginas ya generadas en `_encore_docs/` (sin ninguna, crea solo una portada mínima) e internet la primera vez para descargar las bibliotecas.
- **Qué deja:** `_encore_docs/index.html`, los sellos `_encore_docs/assets/img/seal.svg` y `_encore_docs/assets/img/seal-mini.svg`, los datos en `_encore_docs/assets/js/data.js`, las bibliotecas en `_encore_docs/assets/vendor/` y el resultado de las pruebas en `_encore_docs/.state.json`.
- **Quién lo llama:** `/encore-docs` o tú, con `/encore-docs-publisher`.

#### encore-arquitectura-3d

Crea una escena 3D del software que puedes recorrer con el mouse, en un solo archivo HTML. Tiene cinco vistas: ciudad de código, grafo de dependencias, capas apiladas, árbol de llamadas y un recorrido guiado con cámara animada. Si no eliges una, te sugiere dos o tres según los datos. Con más de 500 elementos los agrupa por carpeta y te avisa, y siempre incluye un botón para exportar la imagen.

- **Cuándo se usa:** Cuando quieres una vista 3D de la arquitectura, dentro del mini-sitio o como archivo suelto.
- **Qué necesita:** Los datos de módulos o dependencias en JSON (`modules.json`, `deps.json`); si no los tiene, te los pide.
- **Qué deja:** Un archivo HTML en la ruta que le indique quien lo llama, normalmente dentro de `_encore_docs/`. Si lo llamas por tu cuenta, te pregunta el destino o lo guarda en la carpeta actual con el nombre de la vista y la fecha y hora.
- **Quién lo llama:** `/encore-docs` (a través de `encore-docs-mapper`) o tú, con `/encore-arquitectura-3d`.

#### encore-especialista-d3

Genera gráficos a medida con la biblioteca D3.js en una página HTML. Primero analiza si tus datos son categorías, fechas, cantidades o jerarquías, y con eso propone el tipo de gráfico. Después escribe el código completo, con colores accesibles, ejes limpios y etiquetas al pasar el mouse. También puede convertir la imagen o la descripción de un gráfico en código que funciona.

- **Cuándo se usa:** Cuando necesitas un gráfico a medida, como redes de nodos, árboles o flujos.
- **Qué necesita:** Los datos en JSON o CSV, o una imagen o descripción del gráfico que quieres.
- **Qué deja:** Código HTML con el gráfico. Dentro de `/encore-docs` termina en `_encore_docs/modulos.html`. Si lo llamas por tu cuenta no tiene una carpeta fija, así que indícale dónde guardarlo.
- **Quién lo llama:** `/encore-docs` (a través de `encore-docs-mapper`) o tú, con `/encore-especialista-d3`.

#### encore-highcharts-visualizer

Crea gráficos interactivos con la biblioteca Highcharts en un solo archivo HTML. Analiza cuántas series, categorías y puntos hay, y elige el gráfico según lo que quieres mostrar: tendencia, comparación, proporción, flujo, jerarquía u otros. Si no indicas el tipo, te sugiere dos o tres. Siempre incluye accesibilidad y la opción de exportar.

- **Cuándo se usa:** Cuando tienes una tabla, un CSV, un JSON o un Excel y quieres un gráfico o un tablero listo para abrir en el navegador.
- **Qué necesita:** Los datos, pegados en el chat, en un archivo o en una dirección web; también puede usar datos de ejemplo.
- **Qué deja:** Un archivo HTML en la carpeta de destino; dentro de `/encore-docs` alimenta `_encore_docs/metricas.html` y `_encore_docs/timeline.html`.
- **Quién lo llama:** `/encore-docs` (a través de `encore-docs-analyst`) o tú, con `/encore-highcharts-visualizer`.

#### encore-sello-generativo

Crea un sello visual único para el proyecto, como un logo abstracto hecho por un algoritmo. Parte de una semilla, que es un código calculado desde un texto o un archivo: la misma semilla siempre da el mismo sello. La semilla decide cuál de los cinco patrones se usa, y los colores salen del estilo visual elegido. Lo hace en tamaño grande, mediano o mini, y nunca pone texto dentro del dibujo.

- **Cuándo se usa:** Cuando quieres una marca visual propia para la portada, el encabezado o las láminas de la documentación.
- **Qué necesita:** Una semilla: un texto, el nombre del proyecto o un archivo como `_encore_sdd/esencia.md`; sin ella usa la hora actual y el sello no se puede repetir.
- **Qué deja:** Una página HTML con el sello, exportable como SVG o PNG; dentro de `/encore-docs` queda en `_encore_docs/assets/img/seal.svg` y `_encore_docs/assets/img/seal-mini.svg`.
- **Quién lo llama:** `/encore-docs` (a través de `encore-docs-publisher`) o tú, con `/encore-sello-generativo`.

#### encore-image-prompt-json

Te ayuda a escribir instrucciones para que una IA genere imágenes de productos con aspecto lujoso y de cine. Te entrevista en tres rondas: producto y escena, composición y movimiento, y luz, colores y formato. Luego te muestra un resumen y, cuando lo confirmas, arma un JSON pensado para el modelo Nano Banana 2 de Google. No genera la imagen, solo el texto para pedirla.

- **Cuándo se usa:** Cuando necesitas una foto publicitaria de un producto, comida, cosmético, joya o prenda y vas a crearla con un generador de imágenes.
- **Qué necesita:** Un producto identificable y tus respuestas a la entrevista; en piloto automático usa el brief, y si no hay un producto claro se omite.
- **Qué deja:** El JSON en el chat, dentro de un bloque listo para copiar y pegar en el generador de imágenes.
- **Quién lo llama:** `/encore-docs` (opcional, a través de `encore-docs-storyteller`) o tú, con `/encore-image-prompt-json`.

### Precios

Para saber cuánto cobrar por el software o por una función. Se parte por `/encore-pricing`.

#### encore-pricing

Es la puerta de entrada para saber cuánto cobrar. Mira qué archivos de precios ya existen y te dice en qué paso vas y cuál sigue. Cuando escribes CONTINUAR, ejecuta el agente que toca y vuelve a revisar el estado. Maneja dos caminos: cobrar a un cliente por construir una feature, o vender el software como producto. Nunca responde con un precio propio.

- **Cuándo se usa:** Cuando quieres saber cómo vender o cuánto cobrar y no sabes por dónde partir.
- **Qué necesita:** Nada para empezar. El camino de servicio necesita después una feature planificada hasta la lista de tareas.
- **Qué deja:** No escribe archivos de precios. Los dejan los agentes que ejecuta, en `_encore_sdd/_pricing/`.
- **Quién lo llama:** tú, con `/encore-pricing`.

#### encore-pricing-advisor

Te hace seis preguntas sobre el software: qué tipo es, para quién se hizo, quién paga, dónde se aloja, cuánto cuesta mantenerlo y cómo prefieres recibir el dinero. Con reglas fijas da puntos a cinco formas de venta: servicio a medida, licencia para siempre, alquiler, suscripción y tienda de apps. Te muestra las cinco ordenadas, con motivos y riesgos, y tú eliges una o varias.

- **Cuándo se usa:** Antes de hablar de números, cuando no tienes claro cómo vender el software. Es el primer paso del equipo de precios.
- **Qué necesita:** Nada. Parte de tus respuestas.
- **Qué deja:** `_encore_sdd/_pricing/advisor.json` y `_encore_sdd/_pricing/advisor.md`.
- **Quién lo llama:** `/encore-pricing` o tú, con `/encore-pricing-advisor`.

#### encore-pricing-profile

Registra cómo cobras: país, moneda, nivel de experiencia, tarifa por hora, recargo sobre el costo, régimen tributario y forma de cobro. Son hasta diez preguntas. Puedes escribir tus valores o pedir que investigue la tarifa por hora, y en ese caso tú confirmas el valor. Cada dato queda marcado como ingresado por ti, investigado o puesto por defecto.

- **Cuándo se usa:** Después de elegir cómo vender, y antes de calcular cualquier precio.
- **Qué necesita:** Tus respuestas. Recomienda tener antes `_encore_sdd/_pricing/advisor.json`, pero puede seguir sin él.
- **Qué deja:** `_encore_sdd/_pricing/profile.json` y `_encore_sdd/_pricing/profile.md`.
- **Quién lo llama:** `/encore-pricing` o tú, con `/encore-pricing-profile`.

#### encore-pricing-research

Busca en internet referencias de precio, con fuente y fecha. Investiga tres cosas: tarifa por hora según experiencia y lugar, precios de productos parecidos y comisiones de tiendas de apps. Hace como máximo seis búsquedas y entrega un rango (mínimo, mediana y máximo) con su nivel de confianza, nunca un número único. Si no encuentra fuentes válidas, lo dice y no inventa.

- **Cuándo se usa:** Cuando no sabes un valor y prefieres una referencia de mercado antes que escribirlo tú.
- **Qué necesita:** Que tu asistente tenga búsqueda en internet, y saber qué investigar: `hourly_rate`, `comparables` o `store_commission`.
- **Qué deja:** `_encore_sdd/_pricing/research/<tipo>.json` y `_encore_sdd/_pricing/research/<tipo>.md`.
- **Quién lo llama:** `/encore-pricing-profile`, `/encore-pricing-product` o tú, con `/encore-pricing-research`.

#### encore-pricing-size

Mide el tamaño de una feature leyendo su planificación, no su código. Cuenta las tareas y con eso le asigna una talla, de S a XXL. Después sube la talla si hay muchas dudas, un plan muy profundo o muchos principios involucrados. El cálculo usa reglas fijas: con los mismos datos da siempre el mismo resultado.

- **Cuándo se usa:** Cuando vas a cobrar por construir una feature y ya tienes su lista de tareas.
- **Qué necesita:** Una feature con requisitos, plan y lista de tareas en su carpeta.
- **Qué deja:** `_encore_sdd/_pricing/<feature>/size.json` y `_encore_sdd/_pricing/<feature>/size.md`.
- **Quién lo llama:** `/encore-pricing` o tú, con `/encore-pricing-size`.

#### encore-pricing-estimate

Calcula tres escenarios de precio para una feature y los muestra lado a lado. El primero parte de las horas de trabajo más impuesto y recargo. El segundo parte del valor que la feature le da al cliente, con tres preguntas cortas. El tercero usa una tabla de tarifas de mercado que solo trae Brasil, Estados Unidos, Portugal y México; para otro país, como Chile, ese escenario sale como no disponible. Nunca entrega un número único, y te explica cómo elegir entre los escenarios que haya.

- **Cuándo se usa:** Cuando ya mediste la feature y quieres armar un presupuesto para un cliente.
- **Qué necesita:** `_encore_sdd/_pricing/profile.json` y `_encore_sdd/_pricing/<feature>/size.json`.
- **Qué deja:** `_encore_sdd/_pricing/<feature>/estimate.json` y `_encore_sdd/_pricing/<feature>/estimate.md`.
- **Quién lo llama:** `/encore-pricing` o tú, con `/encore-pricing-estimate`.

#### encore-pricing-product

Calcula cuántos clientes que paguen necesitas con cada precio. Te pregunta el costo mensual, cuánto quieres ganar, cuánto invertiste y en cuántos meses quieres recuperarlo. Luego arma una lista de tres a cinco precios, investigados o escritos por ti. Para cada forma de venta muestra cuántos clientes que paguen, o cuántas licencias vendidas si es venta única, cubren el costo y cuántos alcanzan tu meta. No adivina cuántos clientes vas a conseguir.

- **Cuándo se usa:** Cuando quieres vender el software como producto: licencia, alquiler, suscripción o tienda de apps.
- **Qué necesita:** `_encore_sdd/_pricing/advisor.json` con la opción de producto marcada y `_encore_sdd/_pricing/profile.json`.
- **Qué deja:** `_encore_sdd/_pricing/product/product.json` y `_encore_sdd/_pricing/product/product.md`.
- **Quién lo llama:** `/encore-pricing` o tú, con `/encore-pricing-product`.

### Traductores

Para llevar un flujo de otra herramienta a especificaciones.

#### encore-n8n

Lee un flujo de automatización de N8N exportado en JSON y lo explica en documentos, para que puedas rehacerlo en Python u otro lenguaje. Recorre cada nodo desde el que inicia el flujo, describe qué hace en el negocio, qué servicios usa y qué credenciales necesita, sin mostrar nunca sus valores. Después redacta los requisitos y un diseño sugerido con bibliotecas de Python. Lo que no puede confirmar en el JSON lo marca como 🔴 y te lo pregunta.

- **Cuándo se usa:** Cuando tienes automatizaciones en N8N y quieres documentarlas o reemplazarlas por código propio.
- **Qué necesita:** Al menos un flujo exportado de N8N en la carpeta `n8n_json_workflows/`; si la carpeta no existe, la crea y te pide poner ahí los archivos.
- **Qué deja:** `workflow-overview.md`, `requirements.md` y `design.md` en una carpeta con el nombre del flujo dentro de `_encore_n8n/`. También deja el proyecto preparado en `.encorelab/` (`state.json` y `plan.md`) para seguir con `/encorelab`.
- **Quién lo llama:** tú, con `/encore-n8n`.

## Índice alfabético

| Agente | Uso | Qué hace, en una línea |
|---|---|---|
| [`encore-add`](#encore-add) | a pedido | Aplica un ajuste corto sobre una feature ya entregada, como agrandar un título o cambiar un texto |
| [`encore-agents-help`](#encore-agents-help) | apoyo | Te muestra en el chat los comandos del ciclo, la ruta que conviene y, con analogías, qué hace cada agente |
| [`encore-arbiter`](#encore-arbiter) | a pedido | Compara las opciones con nota y te recomienda una |
| [`encore-archaeologist`](#encore-archaeologist--el-viejo) | flujo | Lee el código de verdad, una unidad a la vez, y anota funciones, reglas de negocio, validaciones, entidades, manejo de errores, parámetros y tareas que quedaron sin implementar |
| [`encore-architect`](#encore-architect--el-maestro) | flujo | Diseña la versión nueva sobre especificaciones ya auditadas |
| [`encore-arquitectura-3d`](#encore-arquitectura-3d) | a pedido | Crea una escena 3D del software que puedes recorrer con el mouse, en un solo archivo HTML. Tiene cinco vistas: ciudad de código, grafo de dependencias, capas apiladas, árbol de llamadas y un recorrido guiado con cámara animada |
| [`encore-audit`](#encore-audit) | a pedido | Compara los requisitos, el plan y la lista de tareas para encontrar contradicciones y vacíos |
| [`encore-brainstorm`](#encore-brainstorm) | a pedido | Conduce una conversación ordenada para aclarar una idea antes de escribir código |
| [`encore-cartographer`](#encore-cartographer--el-topógrafo) | flujo | Dibuja el mapa del sistema tal como es hoy, a partir de lo que ya encontraron los agentes anteriores |
| [`encore-challenger`](#encore-challenger) | a pedido | Intenta botar cada opción mientras todavía es barato hacerlo |
| [`encore-clarify`](#encore-clarify) | a pedido | Busca en los requisitos las marcas `[DUDA]`, las frases vagas, los términos sin definir y los casos que nadie consideró |
| [`encore-code-express`](#encore-code-express) | a pedido | Hace en una sola pasada lo que el ciclo completo hace en varios pasos: tres preguntas, una especificación breve, el código y el registro de lo que tocó |
| [`encore-coding`](#encore-coding) | a pedido | Escribe el código siguiendo la lista de tareas, grupo por grupo y respetando las dependencias |
| [`encore-curator`](#encore-curator) | a pedido | Revisa una por una las reglas de negocio del sistema actual y les da destino: migrar, descartar o dejar para que decidas tú |
| [`encore-dba`](#encore-dba--el-bodeguero) | flujo | Entiende la base de datos actual y diseña la nueva con su migración |
| [`encore-debugger`](#encore-debugger) | a pedido | Registra los errores que reportas, pero no los corrige |
| [`encore-debugger-debate`](#encore-debugger-debate) | a pedido | Hace que varios agentes (3 por defecto) propongan por separado cómo resolver una duda sobre un error, y que después critiquen a los demás y reescriban su propuesta durante 2 rondas |
| [`encore-debugger-fix`](#encore-debugger-fix) | a pedido | Corrige un error registrado |
| [`encore-debugger-graph`](#encore-debugger-graph) | a pedido | Lee todas las fichas de errores, revisa que no tengan contradicciones y genera de nuevo los resúmenes |
| [`encore-decouple`](#encore-decouple) | a pedido | Reduce las dependencias directas entre partes del código para que sea más fácil cambiarlas y probarlas por separado |
| [`encore-depth-inspection`](#encore-depth-inspection) | a pedido | Revisa a fondo una funcionalidad completa que falla seguido |
| [`encore-design-system`](#encore-design-system) | flujo | Extrae las reglas visuales del sistema actual: colores, tipografía, espaciados, bordes, sombras y componentes propios |
| [`encore-migration-designer`](#encore-migration-designer) | a pedido | Diseña el sistema nuevo de una migración: arquitectura, datos y plan |
| [`encore-detective`](#encore-detective--el-sabueso) | flujo | Busca el porqué del sistema y lo que no se puede romper |
| [`encore-developer`](#encore-developer--el-maestro-técnico) | flujo | Construye la versión nueva tarea por tarea, siguiendo el plan de `encore-architect` |
| [`encore-docs`](#encore-docs) | a pedido | Dirige al equipo de documentación visual y arma un mini-sitio web que se abre con doble clic, sin servidor ni internet |
| [`encore-docs-analyst`](#encore-docs-analyst) | a pedido | Convierte los números del código en gráficos |
| [`encore-docs-mapper`](#encore-docs-mapper) | a pedido | Dibuja cómo está organizado el sistema por dentro |
| [`encore-docs-publisher`](#encore-docs-publisher) | a pedido | Une el trabajo de los otros tres agentes en un solo sitio |
| [`encore-docs-storyteller`](#encore-docs-storyteller) | a pedido | Cuenta el sistema para personas que recién llegan |
| [`encore-drafter`](#encore-drafter) | a pedido | Junta la exploración de la idea y las personas tipo en un PRD, el documento que describe qué producto se va a construir |
| [`encore-especialista-d3`](#encore-especialista-d3) | a pedido | Genera gráficos a medida con la biblioteca D3.js en una página HTML. Primero analiza si tus datos son categorías, fechas, cantidades o jerarquías, y con eso propone el tipo de gráfico |
| [`encore-explorer`](#encore-explorer) | a pedido | Abre entre tres y cinco caminos realmente distintos para resolver el problema |
| [`encore-extract-soul`](#encore-extract-soul) | a pedido | Resume el sistema existente en un borrador exprés de `esencia.md`: qué hace y para quién, sus entidades centrales (5 a 10) y las 3 a 7 decisiones que le dieron forma |
| [`encore-forward`](#encore-forward) | a pedido | Es la puerta de entrada para construir o cambiar una función de tu sistema (una feature) |
| [`encore-forward-autonomous`](#encore-forward-autonomous) | a pedido | Toma una lista de features y las desarrolla una tras otra, desde los requisitos hasta el cierre, sin detenerse entre pasos |
| [`encore-framer`](#encore-framer) | a pedido | Separa el problema de la solución |
| [`encore-highcharts-visualizer`](#encore-highcharts-visualizer) | a pedido | Crea gráficos interactivos con la biblioteca Highcharts en un solo archivo HTML. Analiza cuántas series, categorías y puntos hay, y elige el gráfico según lo que quieres mostrar: tendencia, comparación, proporción, flujo, jerarquía u otros |
| [`encore-ideator`](#encore-ideator) | a pedido | Explora la idea en bruto con seis preguntas, de a una: qué problema resuelve, qué valor entrega, qué alternativas existen, para quién es, cómo medirás el éxito y qué supuestos podrían matar el proyecto |
| [`encore-image-prompt-json`](#encore-image-prompt-json) | a pedido | Te ayuda a escribir instrucciones para que una IA genere imágenes de productos con aspecto lujoso y de cine |
| [`encore-inspector`](#encore-inspector) | a pedido | Define cómo demostrar que el sistema nuevo se comporta igual que el antiguo en lo que importa |
| [`encore-inventor`](#encore-inventor--el-inventor) | flujo | Convierte una idea en especificaciones que otro agente pueda construir |
| [`encore-migrate`](#encore-migrate) | a pedido | Dirige la planificación del paso de un sistema antiguo a una tecnología nueva, sin tocar el código antiguo ni escribir el nuevo |
| [`encore-migration-strategist`](#encore-migration-strategist) | a pedido | Compara al menos dos maneras de pasar del sistema antiguo al nuevo, por ejemplo cambiar todo de una vez o ir reemplazando por partes |
| [`encore-modularize`](#encore-modularize) | a pedido | Divide un archivo o una parte del código que hace demasiadas cosas en módulos más pequeños, cada uno con una responsabilidad clara |
| [`encore-n8n`](#encore-n8n) | a pedido | Lee un flujo de automatización de N8N exportado en JSON y lo explica en documentos, para que puedas rehacerlo en Python u otro lenguaje |
| [`encore-greenfield`](#encore-greenfield) | a pedido | Lleva una idea desde una frase hasta las especificaciones de un producto nuevo |
| [`encore-performance`](#encore-performance) | a pedido | Hace que una parte del código use menos tiempo, memoria o recursos, sin cambiar el resultado |
| [`encore-optimizer`](#encore-optimizer--el-segundo-de-los-fiscales) | flujo | Propone qué conviene mejorar antes de diseñar la versión nueva |
| [`encore-paradigm-advisor`](#encore-paradigm-advisor) | a pedido | Te avisa cuando cambiar de tecnología también cambia la forma de pensar el sistema |
| [`encore-plan`](#encore-plan) | a pedido | Traduce los requisitos en una propuesta técnica |
| [`encore-pre-spec`](#encore-pre-spec) | a pedido | Toma la decisión y arma el paquete mínimo para que el paso siguiente parta bien |
| [`encore-pricing`](#encore-pricing) | a pedido | Es la puerta de entrada para saber cuánto cobrar |
| [`encore-pricing-advisor`](#encore-pricing-advisor) | a pedido | Te hace seis preguntas sobre el software: qué tipo es, para quién se hizo, quién paga, dónde se aloja, cuánto cuesta mantenerlo y cómo prefieres recibir el dinero |
| [`encore-pricing-estimate`](#encore-pricing-estimate) | a pedido | Calcula tres escenarios de precio para una feature y los muestra lado a lado |
| [`encore-pricing-product`](#encore-pricing-product) | a pedido | Calcula cuántos clientes que paguen necesitas con cada precio |
| [`encore-pricing-profile`](#encore-pricing-profile) | a pedido | Registra cómo cobras: país, moneda, nivel de experiencia, tarifa por hora, recargo sobre el costo, régimen tributario y forma de cobro |
| [`encore-pricing-research`](#encore-pricing-research) | a pedido | Busca en internet referencias de precio, con fuente y fecha |
| [`encore-pricing-size`](#encore-pricing-size) | a pedido | Mide el tamaño de una feature leyendo su planificación, no su código |
| [`encore-principles`](#encore-principles) | a pedido | Crea o actualiza las reglas permanentes del proyecto, esas que valen para todas las features |
| [`encore-prune`](#encore-prune) | a pedido | Elimina código que ya nadie usa, pero solo si puede demostrarlo |
| [`encore-requirements-quality`](#encore-requirements-quality) | a pedido | Revisa si los requisitos están bien escritos, no si el código funciona |
| [`encore-reconstructor`](#encore-reconstructor) | a pedido | Convierte las especificaciones en un plan de tareas ordenado desde la base hacia arriba: primero la base de datos, después las entidades, los módulos, la API y los flujos de usuario |
| [`encore-refactor`](#encore-refactor) | a pedido | Revisa código que ya funciona y hace una lista de mejoras posibles, sin aplicar ninguna |
| [`encore-requirements`](#encore-requirements) | a pedido | Convierte una idea escrita en una frase o un párrafo en un documento de requisitos completo |
| [`encore-persona-researcher`](#encore-persona-researcher) | a pedido | Convierte el público objetivo en una, dos o tres personas tipo, según lo que elijas |
| [`encore-restructure`](#encore-restructure) | a pedido | Ordena por dentro una función o clase sin cambiar lo que hace |
| [`encore-forward-resume`](#encore-forward-resume) | a pedido | Retoma una feature que dejaste en pausa y la vuelve la activa |
| [`encore-reviewer`](#encore-reviewer--los-fiscales) | flujo | Audita: vuelve al código a comprobar lo que afirmaron los demás y, al final, revisa la entrega |
| [`encore-scout`](#encore-scout--el-sapo) | flujo | Hace el primer recorrido por el sistema |
| [`encore-screen-translator`](#encore-screen-translator) | a pedido | Convierte cada pantalla del sistema antiguo en una descripción precisa para quien programe la nueva |
| [`encore-sello-generativo`](#encore-sello-generativo) | a pedido | Crea un sello visual único para el proyecto, como un logo abstracto hecho por un algoritmo |
| [`encore-sereno`](#encore-sereno--el-sereno) | flujo | Revisa la seguridad del sistema actual y del código nuevo |
| [`encore-simplify`](#encore-simplify) | a pedido | Cambia una lógica enredada por una más simple que da el mismo resultado |
| [`encore-spec-sdd`](#encore-spec-sdd) | a pedido | Divide el PRD (el documento del producto) en componentes y te pide confirmar esa división |
| [`encore-standardize`](#encore-standardize) | a pedido | Unifica los nombres, el formato y la organización del código según el estilo que el proyecto ya usa |
| [`encore-strategist`](#encore-strategist--la-brújula) | flujo | Define qué vale la pena hacer, para qué y cómo se sabrá que funcionó, antes de tocar código |
| [`encore-sync`](#encore-sync) | a pedido | Pone al día la documentación del sistema después de entregar una feature |
| [`encore-to-do`](#encore-to-do) | a pedido | Divide el plan en tareas pequeñas, cada una terminable de una vez y sin preguntas a mitad de camino |
| [`encore-ui-designer`](#encore-ui-designer--el-vitrinero) | flujo | Diseña la interfaz de la versión nueva y arma un prototipo navegable |
| [`encore-ux-researcher`](#encore-ux-researcher--el-copuchento) | flujo | Reconstruye la experiencia que esconde el código: quién usa el sistema, para qué, por qué pantallas pasa y dónde se traba |
| [`encore-visor`](#encore-visor) | flujo | Documenta la interfaz del sistema a partir de capturas de pantalla, sin que el sistema esté corriendo |
| [`encore-writer`](#encore-writer--el-escribano) | flujo | Convierte las afirmaciones verificadas en especificaciones por unidad, escritas para que un agente pueda reconstruir esa parte sin leer el código original |
| [`encoreauto`](#encoreauto--el-director-en-piloto-automático) | flujo | Corre todas las fases de la ruta, una tras otra, sin preguntarte ni esperar un sí |
| [`encorebuild`](#encorebuild) | flujo | Conduce la construcción de la versión nueva por partes, siguiendo el plan |
| [`encorecraft`](#encorecraft) | flujo | Conduce el diseño de la versión nueva con dos agentes |
| [`encoredatos`](#encoredatos) | flujo | Conduce la parte de base de datos con El Bodeguero y hace algo distinto según la fase |
| [`encoreforge`](#encoreforge) | flujo | Conduce la etapa que entiende el sistema actual y lo deja escrito en especificaciones con evidencia |
| [`encorelab`](#encorelab--el-director) | flujo | Es la puerta de entrada y el orquestador: no analiza código, coordina a los demás agentes |
| [`encoreloop`](#encoreloop) | flujo | Mantiene vigente lo aprendido y abre la siguiente vuelta de mejora |
| [`encoreidea`](#encoreidea) | flujo | Abre la ruta `nuevo`, para cuando no hay un sistema que entender sino una idea que convertir en producto |
| [`encoreresume`](#encoreresume) | apoyo | Recupera el hilo cuando abres una conversación nueva |
| [`encoresereno`](#encoresereno) | flujo | Conduce la parte de seguridad con El Sereno, en dos momentos |
| [`encoreshift`](#encoreshift) | flujo | Conduce la fase donde se diseña el sistema futuro, con El Maestro |
| [`frontend-design`](#frontend-design) | flujo | Guía de diseño visual de Anthropic, para que una interfaz no parezca una plantilla |
| [`impeccable`](#impeccable) | apoyo | Director de diseño para interfaces, con 24 comandos para planificar, criticar y pulir |
