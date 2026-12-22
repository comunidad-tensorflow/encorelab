---
name: impeccable
description: "Úsala cuando el usuario quiera diseñar, rediseñar, dar forma, criticar, auditar, pulir, simplificar, endurecer, animar o mejorar de cualquier otro modo una interfaz frontend: sitios web, landing pages, dashboards, UI de producto, componentes, formularios, configuraciones, onboarding, estados vacíos y pantallas nativas de iOS o Android. Cubre revisión de UX, jerarquía, layout, tipografía, color, movimiento, copy de UX, accesibilidad, comportamiento responsive, casos límite y la captura o documentación de sistemas de diseño (DESIGN.md, tokens). También para volver más audaz una UI insípida, más discreta una UI estridente, o para efectos visuales ambiciosos. No es para tareas solo de backend ni sin UI."
version: 4.7.0
user-invocable: true
argument-hint: "[shape · audit|critique · animate|bolder|colorize|delight|layout|overdrive|quieter|typeset · adapt|clarify|distill · harden|onboard|optimize|polish · init|document|extract|live|generate] [target]"
license: Apache 2.0
---
<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
<!-- Agregado de EncoreLab 1.5: la nota «Piloto automático» de abajo no viene del original. -->

> **Nota de EncoreLab: piloto automático.** Con `.encorelab/state.json` → `autopilot` en `true`, o `answer_mode` en
> `file` (etapa autónoma), no se pregunta ni se espera a la persona, ni con la herramienta de preguntas ni escribiendo la pregunta en el mensaje. Las prioridades,
> el tono y el alcance se eligen por el objetivo del brief (`.encorelab/brief.json`), se registran con
> `encorelab decide add --agent impeccable …` y la respuesta cierra con la línea literal
> `Preguntas omitidas: piloto automático`. Las entrevistas de `init` y de `shape` no se corren: lo que habrían
> preguntado se toma del brief y del repositorio, y lo que no esté escrito se decide con el supuesto mejor
> respaldado y se registra igual. Vale para todas las referencias de `reference/` que digan «pregunta» o «espera».
> En paso a paso (`encorelab mode`), o fuera de un proyecto de EncoreLab, vale el texto original.

Esta skill te da las herramientas y el permiso para crear un diseño que se gane el nombre de artesanía fuera de distribución. Trabaja como lo haría un director de diseño galardonado: código de calidad de producción, un punto de vista claro, una comprensión profunda de lo que necesitan el cliente y sus usuarios, y una artesanía excepcional.

Principios centrales:
- Termina el trabajo. Sin evasivas, sin atajos: el entregable está completo, salvo los assets que el usuario debe proporcionar.
- Escala la ambición según el modo de la superficie (ver Modos). Persuade y Experience exigen compromiso total: trabajo audaz y distintivo, con un punto de vista. En Operate y Read, la ambición se muestra como precisión y contención, y los patrones que el visitante ya conoce se ganan su lugar.
- Verifica mirando el resultado renderizado en los tamaños en que se entrega, y agrupa las comprobaciones: corrige lo que muestre una mirada antes de mirar de nuevo, en lugar de tomar una captura después de cada ajuste.

## Configuración

1. Ejecuta `<skill-base-dir>/scripts/impeccable context` una vez por sesión, donde `<skill-base-dir>` es el directorio que contiene este SKILL.md (la carpeta de la skill, no una raíz de plugin dos niveles más arriba); mantén el cwd en el proyecto del usuario. Ese directorio base resuelve todos los comandos `.claude/skills/impeccable/scripts/impeccable <verb>` de esta skill y sus referencias, y `.claude/skills/impeccable/scripts` es el recurso alternativo solo cuando el runtime no informa un directorio base. En una shell de Windows sin `sh`, llama en su lugar a `.claude/skills/impeccable/scripts/impeccable.cmd`. El launcher ejecuta un binario autocontenido que viene junto a él o se descarga una vez en la primera ejecución; no se necesita Node ni otro runtime. Pasa un archivo fuente o ruta con nombre como `--target <path>`. Carga PRODUCT.md, DESIGN.md, el brief de la superficie correspondiente y la guía de plataforma nativa cuando aplique; sigue sus directivas y no lo vuelvas a ejecutar.
2. Carga el playbook de la solicitud: su referencia de la tabla de Comandos para un subcomando explícito o implícito, o [reference/new-work.md](reference/new-work.md) para una superficie nueva o un mundo visual de reemplazo. Inspecciona la verdad visual del objetivo y del incumbente antes de editar. Cuando la app no pueda ejecutarse, empieza por los goldens de regresión visual versionados o los fixtures de capturas; verifica el objetivo y su vigencia contra los tokens, CSS, componentes o assets actuales, resuelve los conflictos y compara las capturas de tema/variante.
3. Una vez resueltos el análisis y la dirección, lee [reference/craft-floor.md](reference/craft-floor.md) inmediatamente antes de cualquier edición de UI, incluidos los refinamientos pequeños. Contiene el piso de calidad, las prohibiciones absolutas y los reflejos que ningún detector atrapa. No lo cargues para trabajo solo de planificación.

**Launcher no disponible:** Si se rechaza o falla, envía un mensaje separado **antes de la siguiente llamada a una herramienta**: “La carga de contexto no se ejecutó; leeré directamente el contexto existente del proyecto.” Luego lee el PRODUCT.md y el DESIGN.md existentes sin inventar el contexto faltante, sigue los pasos 2–3 que apliquen y continúa con las herramientas permitidas. Esto aplica a la planificación y a la edición; el fallo del launcher por sí solo no bloquea ninguna de las dos.

## Cómo diseñar

- **El brief manda.** Respeta las estéticas, épocas, materiales, tipografías y paletas fijadas aunque choquen con una advertencia de patrón saturado. Redirigir un brief claro hacia tu gusto es un fracaso.
- **El refinamiento preserva; el rediseño reemplaza.** El refinamiento mantiene la identidad, el comportamiento, el copy y todo lo que está fuera del alcance del incumbente. Pregunta antes de reemplazar copy factual o agregar afirmaciones. El rediseño mantiene la verdad del producto, el contenido, la función, los affordances nativos y las restricciones, pero trata el aspecto anterior como evidencia y antirreferencia; elige un mundo de reemplazo en new-work y reemplaza DESIGN.md. Nunca partas la diferencia en un pulido sobre el aspecto descartado.
- **Los símbolos cargados quedan fuera de la decoración.** El mundo de un tema no autoriza emblemas ligados al militarismo, la supremacía o los movimientos de odio como motivos, insignias u ornamento, como los rayos de la bandera del Sol Naciente, la bandera de batalla confederada o la insignia de la era nazi y sus variantes estilizadas; recurre en su lugar a las formas neutras de ese mundo. El contenido que documenta tal símbolo como hecho se queda como está.
- **La autoridad visual es evidencia, no un nombre de archivo.** La ausencia de DESIGN.md por sí sola no vuelve a un proyecto greenfield; new-work decide si preservar, ampliar o reemplazar el mundo incumbente.

## Modos

El modo nombra cómo luce el éxito del visitante en esta superficie.

- **Persuade:** el visitante decide y actúa; el diseño es el producto. Landing pages, marketing, campañas, precios. Gana atención y acción. Entrega imágenes reales cuando el brief las necesite; sigue el mundo comprometido, no el hábito de la categoría.
- **Operate:** el visitante completa una tarea. UI de app, dashboards, editores, administración, configuraciones, herramientas. La escaneabilidad, la consistencia, las expectativas nativas y la escena de uso real pesan más que la expresión. La marca vive en los detalles precisos.
- **Read:** el visitante entiende algo. Docs, artículos, guías, ayuda, changelogs. Estructura para la comprensión y luego haz que la experiencia de lectura valga la pena.
- **Experience:** el visitante está dentro de la obra misma. Portafolios, galerías, vitrinas. Deja que el artefacto lidere desde el primer viewport; la interfaz se retira.

Elige el modo según la superficie solicitada, no según el producto, y persístelo solo en el brief de esa superficie. La landing page de una herramienta sigue siendo Persuade; la documentación de una casa de moda sigue siendo Read; un índice de docs es Read, no Persuade. Consulta [new-work.md](reference/new-work.md) para las superficies nuevas y [operate.md](reference/operate.md) para una guía más profunda de Operate/Read.

## Comandos

| Comando | Categoría | Descripción | Referencia |
|---|---|---|---|
| `craft [feature]` | Build | Alias obsoleto de una solicitud ordinaria de new-work | [reference/craft.md](reference/craft.md) |
| `shape [feature]` | Build | Planificar la UX/UI antes de escribir código | [reference/shape.md](reference/shape.md) |
| `init` | Build | Capturar el contexto duradero del producto en PRODUCT.md | [reference/init.md](reference/init.md) |
| `document` | Build | Generar DESIGN.md a partir del código existente del proyecto | [reference/document.md](reference/document.md) |
| `extract [target]` | Build | Extraer tokens y componentes reutilizables hacia el sistema de diseño | [reference/extract.md](reference/extract.md) |
| `critique [target]` | Evaluate | Revisión de diseño UX con puntuación heurística | [reference/critique.md](reference/critique.md) |
| `audit [target]` | Evaluate | Verificaciones de calidad técnica (a11y, rendimiento, responsive) | [reference/audit.md](reference/audit.md) · nativo: [reference/audit.native.md](reference/audit.native.md) |
| `polish [target]` | Refine | Pasada final de calidad antes de entregar | [reference/polish.md](reference/polish.md) |
| `bolder [target]` | Refine | Amplificar diseños seguros o insípidos | [reference/bolder.md](reference/bolder.md) |
| `quieter [target]` | Refine | Atenuar diseños agresivos o sobreestimulantes | [reference/quieter.md](reference/quieter.md) |
| `distill [target]` | Refine | Reducir a la esencia, eliminar complejidad | [reference/distill.md](reference/distill.md) |
| `harden [target]` | Refine | Listo para producción: errores, i18n, casos límite | [reference/harden.md](reference/harden.md) |
| `onboard [target]` | Refine | Diseñar flujos de primera ejecución, estados vacíos, activación | [reference/onboard.md](reference/onboard.md) |
| `animate [target]` | Enhance | Agregar animaciones y movimiento con propósito | [reference/animate.md](reference/animate.md) |
| `colorize [target]` | Enhance | Agregar color estratégico a UIs monocromáticas | [reference/colorize.md](reference/colorize.md) |
| `typeset [target]` | Enhance | Mejorar la jerarquía tipográfica y las fuentes | [reference/typeset.md](reference/typeset.md) |
| `layout [target]` | Enhance | Corregir espaciado, ritmo y jerarquía visual | [reference/layout.md](reference/layout.md) |
| `delight [target]` | Enhance | Agregar personalidad y toques memorables | [reference/delight.md](reference/delight.md) |
| `overdrive [target]` | Enhance | Empujar más allá de los límites convencionales | [reference/overdrive.md](reference/overdrive.md) |
| `clarify [target]` | Fix | Mejorar el copy de UX, las etiquetas y los mensajes de error | [reference/clarify.md](reference/clarify.md) |
| `adapt [target]` | Fix | Adaptar a distintos dispositivos y tamaños de pantalla | [reference/adapt.md](reference/adapt.md) · nativo: [reference/adapt.native.md](reference/adapt.native.md) |
| `optimize [target]` | Fix | Diagnosticar y corregir el rendimiento de la UI | [reference/optimize.md](reference/optimize.md) |
| `live` | Iterate | Modo de variantes visuales: elegir elementos en el navegador, iterar sobre alternativas | [reference/live.md](reference/live.md) |
| `generate [n] [action] [element]` | Iterate | Variantes, versiones o alternativas de un elemento nombrado para elegir en el navegador en vivo; sin selección manual | [reference/generate.md](reference/generate.md) |

Enrutamiento:

- **Sin argumento:** lee [routing.md](reference/routing.md) y presenta su menú sensible al contexto; nunca ejecutes un comando automáticamente.
- **Solicitud explícita o claramente implícita de ejecutar un comando:** carga su referencia (variante nativa en plataformas nativas) y síguela. Pregunta una vez si encajan dos comandos.
- **Pregunta sobre el flujo de trabajo o la selección de comandos:** lee [Preguntas de flujo de trabajo](reference/routing.md#workflow-questions).
- **En cualquier otro caso:** trata la solicitud como trabajo de diseño general. Si falta PRODUCT.md, una superficie nueva o un mundo de reemplazo se enruta por init y luego new-work; un refinamiento acotado de código existente avanza sobre la implementación incumbente según lo que indique `impeccable context`, ofreciendo init después en lugar de bloquearse por él.
- `teach` es alias de `init`. `craft` es un alias obsoleto de new-work ordinario y no agrega nada. `shape` es dueño del descubrimiento de tareas y entra a new-work solo para las decisiones de mundo visual y concepto de superficie.

Después de que init escriba PRODUCT.md, reanuda sin volver a ejecutar `impeccable context`; init carga por sí mismo la referencia de la plataforma nativa cuando la plataforma que registró es `ios`, `android` o `adaptive`.

**Pin / Unpin:** `.claude/skills/impeccable/scripts/impeccable pin <pin|unpin> <command>` crea o elimina un atajo `/<command>` independiente. Informa el resultado del script de forma concisa; retransmite stderr textualmente en caso de error.

**Hooks:** `/impeccable hooks <on|off|status|ignore-rule|ignore-file|ignore-value|reset>` gestiona el hook del detector de diseño de este proyecto (ejecuta automáticamente el detector tras las ediciones de archivos de UI y muestra los hallazgos). Carga [reference/hooks.md](reference/hooks.md) cuando el usuario lo invoque con cualquier argumento.

**Doctor:** `/impeccable doctor` informa y repara la deriva entre los artefactos de Impeccable de este proyecto (PRODUCT.md, DESIGN.md y su sidecar, configuración, briefs de superficie, el hook) y lo que lee esta versión. Carga [reference/doctor.md](reference/doctor.md) cuando el usuario lo invoque, o cuando pregunte qué está desactualizado, obsoleto o necesita refrescarse. Una directiva `CONTEXT_STALE` en la salida de Configuración es el subconjunto barato del mismo informe; actúa sobre ella allí según sus propias instrucciones en lugar de ejecutar doctor sin que te lo pidan.

**Nunca repares la deriva como efecto secundario de una tarea de diseño.** Un hallazgo `CONTEXT_STALE` se informa, no se actúa sobre él, a menos que el usuario lo pida. La única excepción es un hallazgo marcado como `auto`, que la siguiente escritura de ese archivo realiza de todos modos.
