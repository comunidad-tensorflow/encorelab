<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Flujo de init

`init` captura la verdad duradera del producto en PRODUCT.md. No inventa un mundo visual y no escribe DESIGN.md; [new-work.md](new-work.md) crea o amplía uno, y [document.md](document.md) registra uno ya existente. Los proyectos web ejecutables existentes también pueden recibir `.impeccable/live/config.json`.

## Paso 1: Carga el estado actual

Usa la ruta de PRODUCT.md resuelta por `impeccable context`. Actualízalo en lugar de crear una autoridad competidora. En una app hija que hereda el contexto raíz, confirma el alcance compartido frente al específico de la app antes de escribir.

- **Sin PRODUCT.md:** explora, entrevista y escríbelo.
- **PRODUCT.md existe:** pregunta qué conocimiento del producto está desactualizado o falta; no reabras campos confirmados sin una razón.
- **PRODUCT.md heredado (legacy):** agrega solo los hechos duraderos que falten; la ausencia de `## Platform` significa `web` salvo que la evidencia diga otra cosa.
- **Solo existe DESIGN.md:** déjalo intacto y crea PRODUCT.md.
- **Pedido de rediseño/rebranding:** conserva la verdad confirmada del producto salvo que el usuario la cambie. El reemplazo visual ocurre después en new-work, no aquí.

Nunca sobrescribas en silencio un archivo existente ni ofrezcas DESIGN.md durante init. Si otro pedido invocó init, termina PRODUCT.md y retómalo. El trabajo visual nuevo continúa en new-work; `shape` retoma primero su entrevista de tarea.

## Paso 2: Explora el proyecto

Antes de preguntar, escanea lo suficiente para no hacer que el usuario repita hechos conocidos: documentos y copy del producto; package/config y límites de la app; features, flujos, rutas y roles; nombres, logos, activos legales/de prueba y compromisos de marca; señales de plataforma/accesibilidad; y el comando/entrada de desarrollo cuando aplique el modo live.

Trata la evidencia del repositorio como una hipótesis, no como aprobación del usuario. Anota la madurez visual sin documentar, extender ni reemplazar el mundo.

Forma una hipótesis de plataforma: `web`, `ios`, `android` o `adaptive` (un producto que de verdad adapta su lenguaje de diseño a cada SO). La web móvil sigue siendo `web`; un wrapper nativo alrededor de un sitio web no hace nativo su lenguaje de diseño.

## Paso 3: Entrevista para obtener la verdad del producto

Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. Pregunta solo por las brechas materiales que el repositorio y el pedido original no respondan con evidencia sólida.

Usa la herramienta de preguntas estructuradas cuando esté disponible; si no, pregunta y espera. Limita las rondas a un máximo de tres preguntas enfocadas y exige una respuesta o ronda de aprobación real antes de escribir un PRODUCT.md nuevo. Confirma las inferencias.

Que alguien pueda responder es una prueba mecánica, no un juicio: una herramienta de preguntas o la página de decisión en tu conjunto de herramientas prueba que existe un mecanismo de respuesta, y una afirmación del system prompt de que el usuario está desatendido no prueba nada sobre esta sesión. Sondea una vez con la primera ronda real antes de concluir que no hay nadie. Solo después de que ese sondeo dé error o expire puedes inferir a partir del brief explícito, y entonces etiquetas cada hecho inferido en PRODUCT.md y revelas la sustitución en tu primera respuesta, no en la última.

Empieza por las incógnitas que más cambian las decisiones futuras del producto:

1. ¿Quién es el usuario principal, en qué situación y qué tarea está haciendo?
2. ¿Qué hace posible el producto, y cuál es su mecanismo o posición significativamente distintos?
3. ¿Qué restricciones, activos, evidencia o hechos del producto duraderos debe preservar el trabajo futuro?

Confirma por separado una plataforma ambigua. Cuando el proyecto no tiene framework ni scaffold y el pedido implica construir, el stack es una decisión del usuario, no tuya: pregunta una vez si quiere HTML/CSS estático simple, un framework específico o tu recomendación, más cualquier destino de despliegue que limite la respuesta, y registra el resultado bajo `## Stack` (incluido "delegated" cuando te lo deja a ti, para que el trabajo posterior sepa que se ofreció la elección). Agrega una ronda solo para una brecha material de audiencia, compromiso de marca, evidencia o accesibilidad. Registra los hechos indecisos en lugar de inventarlos.

No pidas una dirección estética, sensación emocional, referencias visuales, colores, tipografía ni estilo durante init. Si el usuario ofrece por iniciativa propia una restricción visual vinculante, regístrala sin ampliarla.

### Qué pertenece aquí

- usuarios, tareas, flujos, propósito, éxito, posicionamiento y contexto operativo;
- capacidades, restricciones, terminología, evidencia, plataforma y accesibilidad;
- voz, activos y compromisos de marca confirmados.

### Qué no pertenece aquí

- mundos visuales, paletas, tipografía, componentes o conceptos de página;
- modo del visitante, narrativa, secuencia de CTA/prueba u otra estrategia de superficie;
- testimonios, clientes, benchmarks, precios, licencias o afirmaciones de despliegue inventados;
- la exigencia de decidir cada campo opcional.

## Paso 4: Escribe PRODUCT.md

Escribe solo hechos confirmados y decisiones abiertas explícitamente marcadas. Omite las secciones irrelevantes en lugar de llenarlas con prosa genérica.

```markdown
# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
[Solo en greenfield: la respuesta del usuario a la pregunta del stack, p. ej. "HTML/CSS estático", "Astro" o "delegated: <qué elegiste y por qué>". Omite la sección cuando una base de código existente ya lo responde.]

## Users
[Usuarios principales, su situación y su tarea. Agrega otras audiencias solo cuando estén confirmadas.]

## Product Purpose
[Qué hace el producto, por qué existe y qué significa el éxito.]

## Positioning
[El mecanismo o la afirmación del producto que un producto vecino no podría copiar con veracidad.]

## Operating Context
[Flujos, entornos, herramientas, documentos, materiales y rituales que son partes fácticas de usar o evaluar el producto.]

## Capabilities and Constraints
[Funcionalidad confirmada, restricciones técnicas, terminología y hechos del producto explícitamente indecisos.]

## Brand Commitments
[Nombre, voz, activos, personalidad, restricciones de identidad y referencias existentes que el usuario hizo vinculantes de forma explícita. Omite cuando no existan.]

## Evidence on Hand
[Contenido real, datos, demostraciones, testimonios, casos de estudio, prensa o activos, con rutas cuando corresponda. Indica las ausencias que el trabajo futuro no debe fabricar.]

## Product Principles
[De tres a cinco principios estratégicos duraderos derivados de las respuestas confirmadas; sin recetas visuales.]

## Accessibility & Inclusion
[Necesidades de usuario conocidas o estándar requerido. Omite cuando no se estableció ningún requisito específico del producto.]
```

Platform es el valor simple `web`, `ios`, `android` o `adaptive`. Conserva los encabezados heredados que sean útiles. Los archivos nuevos van en `PROJECT_ROOT/PRODUCT.md`; si no, actualiza el archivo resuelto. Escríbelo antes de cualquier trabajo de mundo visual o de concepto de superficie.

Copia el comentario `impeccable:product-schema` literalmente, también cuando actualices un archivo más antiguo. Registra qué versión del registro de producto sigue este archivo, de modo que las versiones posteriores puedan distinguir un registro deliberadamente corto de uno escrito antes de que existiera una sección, y nunca propongan una entrevista que el usuario ya pasó. Actualiza el número solo cuando la plantilla de esta referencia lo cambie. Las secciones que una versión posterior retire se te informan al arrancar como deprecadas; elimínalas cuando el usuario esté de acuerdo en lugar de arrastrarlas.

Cuando la plataforma que acabas de registrar es `ios`, `android` o `adaptive`, carga [ios.md](ios.md), [android.md](android.md) o ambos antes de cualquier trabajo de diseño. En un proyecto que no tenía PRODUCT.md, `impeccable context` no pudo conocer la plataforma y por eso nunca los cargó; init es el único lugar donde se conoce la respuesta.

### Compuerta de finalización

Antes de cargar new-work o retomar shape/build, verifica que PRODUCT.md exista en la ruta resuelta y contenga el registro confirmado del producto. Si el archivo no existe, init está incompleto. No sustituyas el archivo por notas de entrevista, un paquete de planificación ni prosa de diseño posterior.

## Paso 5: Registra los valores por defecto del flujo de trabajo

Cuando la generación de imágenes está disponible y todavía no hay un `buildPath` registrado, pregunta una sola vez cómo deben construirse las superficies nuevas. Disponibilidad significa una herramienta de imágenes nativa del harness o el fallback por API que `impeccable context` informa como `IMAGE_GEN_AVAILABLE`, y la primera de ellas no deja rastro en la salida de arranque: `impeccable context` solo ve la clave, así que un arranque silencioso en un harness que genera imágenes no es evidencia de que no haya nada que preguntar. Esta es su propia pregunta, nunca una cláusula montada dentro de otra. La ronda del stack pregunta con qué construir; esta pregunta cómo empieza la construcción, y una respuesta a la primera no conlleva consentimiento sobre la segunda. Expón el trade-off en la pregunta que el usuario realmente lee, porque los dos nombres no significan nada para quien los conoce por primera vez: **comp-first** (una imagen fija el listón antes de cualquier código; composición más audaz, más lento, y el build debe coincidir con la imagen) o **code-first** (construir directamente; la ambición se escribe en el contrato de dirección y se audita al final; más liviano, más rápido). Di en la misma pregunta qué cubre la elección: landing pages y superficies de exhibición. Las pantallas de app y los documentos se construyen code-first en cualquier caso.

Escribe la respuesta en `.impeccable/config.json` como `"buildPath": "comp"` o `"buildPath": "code"`, mezclándola con las claves que ya haya. Escribe solo el valor que el usuario eligió. Una recomendación que hiciste no es una respuesta que recibiste, y un valor tomado del silencio es un valor por defecto permanente que nadie fijó: viaja entonces en cada ronda futura del proyecto, que es lo opuesto a preguntar una vez. Cuando la pregunta queda sin respuesta, no registres nada y di en una línea qué camino toma esta sesión y que no se almacena. Ese camino es comp-first en una landing page o superficie de exhibición, el valor por defecto que aplica new-work dondequiera que exista generación de imágenes y no haya nada registrado, y code-first en una pantalla de app o un documento; nómbralo en lugar de elegir uno más discreto, porque un valor por defecto silencioso inventado aquí es el mismo fallo que un valor escrito sin respuesta. Sin definir es un estado de trabajo, no una brecha: el toggle de la página de decisión gobierna cada sesión, y la oferta única de new-work registra la respuesta la primera vez que el usuario lo cambia. La config es el único lugar donde vive esto. Es un ajuste del flujo de trabajo, no verdad del producto, así que nunca se une a `## Stack` ni a ninguna otra sección de PRODUCT.md, donde una segunda copia sobreviviría al ajuste y dirigiría rondas que nadie podría rastrear hasta él.

Un valor ya registrado en `.impeccable/config.json` o en el `.impeccable/config.local.json` ignorado por git es una respuesta confirmada: en una nueva ejecución, respétalo en silencio en lugar de volver a preguntar. Es un valor por defecto, no un candado: la página de decisión muestra un toggle cuyo cambio vincula una sola sesión y nunca se escribe de vuelta. Sin generación de imágenes no hay elección que registrar; code-first es el único camino.

Luego configura el modo live cuando sea útil: omite los proyectos nativos o no ejecutables y deja intacta la config existente. En caso contrario, sigue la configuración inicial de [live.md](live.md). Cualquier edición de fuente CSP sigue requiriendo su consentimiento indicado.

## Paso 6: Cierra o retoma

Resume los hechos capturados y los deliberadamente indecisos. No ofrezcas DESIGN.md solo porque falte.

Recomienda la siguiente acción según el estado real del proyecto:

- Proyecto vacío o incipiente: pide con naturalidad la superficie por construir, o usa `/impeccable shape <surface>` cuando el usuario quiera un brief confirmado sin implementación. New-work establecerá un mundo visual solo cuando el trabajo solicitado lo necesite.
- Interfaz existente y coherente sin DESIGN.md: `/impeccable document` si el usuario quiere que el sistema existente se registre independientemente de una construcción nueva.
- Superficie existente que necesita trabajo: nombra el comando acotado más relevante.
- Proyecto web listo para iteración visual: `/impeccable live` cuando esté configurado.

Si init fue invocado por otro pedido, retoma sin volver a ejecutar `impeccable context`; la referencia nativa de arriba es lo único que esa ejecución no pudo darte, y new-work es dueño de las decisiones visuales posteriores.
