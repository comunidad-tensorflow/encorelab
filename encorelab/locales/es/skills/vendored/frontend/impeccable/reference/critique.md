<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
### Propósito

Resuelve un único objetivo estable, ejecuta dos evaluaciones independientes, sintetiza una crítica de diseño, persiste una instantánea y pregunta al usuario qué mejorar a continuación. La respuesta en el chat es el entregable principal; la instantánea es un archivo de esa ejecución.

### Invariantes estrictas

- La Evaluación A (revisión de diseño) y la Evaluación B (evidencia del detector/navegador) son ambas obligatorias, salvo en una plataforma nativa (ver Orquestación de evaluaciones).
- Las Evaluaciones A y B DEBEN ejecutarse como dos sub-agentes aislados siempre que haya una herramienta de sub-agentes/Task disponible. Ejecutarlas en línea en este contexto es "posible", pero NO está permitido; es una ejecución degradada. Ejecutar en línea solo se permite cuando NO existe ninguna herramienta de sub-agentes (o el usuario lo rechazó, en los harnesses que preguntan). Las plataformas nativas ejecutan solo la A (ver Orquestación de evaluaciones).
- Si degradas por cualquier motivo, la primera línea del informe DEBE ser un banner: `⚠️ DEGRADADO: contexto único (<motivo>)`. Una crítica degradada en silencio es una crítica fallida.
- La Evaluación A debe terminar antes de que los hallazgos del detector entren en el contexto de síntesis del agente principal. La salida del detector es determinista, pero aun así ancla el juicio.
- Un detector omitido es una ejecución de crítica fallida, salvo que `impeccable detect` falte o se caiga tras un intento real, o que la plataforma sea nativa (ver Orquestación de evaluaciones).
- Los objetivos visualizables requieren inspección en el navegador cuando esté disponible.
- Cualquier servidor local iniciado solo para la visualización de la crítica debe correr en segundo plano, tener un método de detención registrado y detenerse antes del informe final, salvo que el usuario pida mantenerlo.
- No afirmes que existe un overlay visible para el usuario a menos que la inyección del script haya tenido éxito y el detector se haya ejecutado en la página.
- La pregunta es lo ÚLTIMO de la respuesta. Escribe primero el informe completo y luego pregunta; nada va después de la pregunta. La prosa emitida después de una pregunta estructurada queda retenida hasta que el usuario la responda, así que un informe escrito después de la pregunta parece como si la crítica nunca se hubiera ejecutado.
- Una ejecución que termina sin las preguntas dirigidas ni una línea literal `Preguntas omitidas: <motivo>` es una ejecución incompleta. El informe no es el final; el cierre sí.

### Preparación

1. **Resuelve el objetivo** a una ruta de archivo o URL concreta. Prefiere una ruta de código fuente a una URL de servidor de desarrollo cuando ambas identifican la misma superficie; los puertos cambian, las rutas no.
   - "la página de inicio" -> `site/pages/index.astro` o `index.html`
   - "el modal de configuración" -> el archivo del componente principal
   - "esta página" -> la URL actual o el archivo fuente
2. **Confirma que el objetivo genera un slug limpio**:
   ```bash
   .claude/skills/impeccable/scripts/impeccable critique-storage slug "<resolved-path-or-url>"
   ```
   Todo comando posterior también acepta directamente el objetivo resuelto y deriva internamente el mismo slug; nunca escribas un slug a mano. Si esto termina con un código distinto de cero, omite la persistencia y la tendencia en esta ejecución, pero continúa con la crítica.
3. **Lee `.impeccable/critique/ignore.md`** si existe. Descarta en silencio los hallazgos que coincidan; es la única entrada de ejecuciones previas que consume la crítica.

### Orquestación de evaluaciones

**Plataformas nativas** (`ios` / `android` / `adaptive`): la Evaluación B no aplica, porque `impeccable detect` y el overlay del navegador solo leen marcado web. Ejecuta la Evaluación A sola en este contexto y omite las dos compuertas de sub-agentes de abajo, incluida la pregunta de permiso de Codex: sin B no hay nada de lo cual aislar a A, así que este es el método nativo completo y no lleva banner de degradación. No ejecutes `impeccable detect` sobre código fuente nativo; su resultado vacío se lee como limpio.

Delega la Evaluación A y la Evaluación B a sub-agentes separados. No deben ver la salida del otro. No muestres hallazgos al usuario hasta la síntesis.

Compuerta de sub-agentes (todos los harnesses):
- Salvo que una compuerta específica del harness más abajo lo anule, lanza A y B como dos sub-agentes aislados y en paralelo siempre que haya una herramienta de sub-agentes/Task disponible. Este es el valor por defecto y es obligatorio; no las ejecutes en línea porque sea más rápido.
- Las apps de escritorio (ver **Apps de escritorio** en la Evaluación B) son la única excepción al paralelismo: ambos sub-agentes manejarían la única ventana de la app a la vez. Siembra la ventana, lanza A, espera a que termine y deja la ventana como estaba, y luego lanza B. Siguen siendo dos sub-agentes aislados, así que este no es el camino degradado.
- "No disponible" significa exactamente una cosa: no hay ninguna herramienta de sub-agentes/Task disponible en esta sesión (o, en los harnesses que preguntan, el usuario lo rechazó). No significa que sea incómodo.
- Si y solo si los sub-agentes no están disponibles, recurre al modo secuencial: termina y registra la Evaluación A, luego ejecuta la Evaluación B, luego sintetiza y emite el banner de degradación.
- Cualquiera sea el camino que tomes, decláralo en el encabezado del informe (ver Procedencia en el encabezado del informe). Omitir los sub-agentes sin el banner es la falla más común de este comando.

Si hay automatización del navegador disponible, cada evaluación crea su propia pestaña nueva. Nunca reutilices una pestaña existente, aunque ya esté en la URL correcta. Las apps de escritorio son la excepción (ver **Apps de escritorio** en la Evaluación B).

### Evaluación A: Revisión de diseño

Lee los archivos fuente relevantes e inspecciona visualmente la página en vivo cuando haya automatización del navegador disponible. Piensa como un director de diseño.

Evalúa:
- **Especificidad del diseño**: ¿la composición, la interacción y el lenguaje visual están enraizados en este producto, o podría usarlos sin cambios un producto sin relación? Emite este juicio antes de ver la salida del detector.
- **Diseño holístico**: jerarquía, IA, ajuste emocional, descubribilidad, composición, tipografía, color, accesibilidad, estados, copy y casos extremos.
- **Carga cognitiva**: consulta la sección [Evaluación de carga cognitiva](#evaluación-de-carga-cognitiva) de más abajo; reporta las fallas de la checklist y los puntos de decisión con >4 opciones visibles.
- **Recorrido emocional**: regla del pico-final, valles emocionales, tranquilidad en momentos de alto riesgo.
- **Heurísticas de Nielsen**: consulta la sección [Guía de puntuación de heurísticas](#guía-de-puntuación-de-heurísticas) de más abajo; puntúa las 10 heurísticas de 0 a 4 y marca como `n/a` cualquier heurística que la regla de aplicabilidad por modo permita, en lugar de forzar un número.

Devuelve: veredicto de especificidad del diseño, puntajes de heurísticas, carga cognitiva, recorrido emocional, 2-3 fortalezas, 3-5 problemas prioritarios, alertas por persona, observaciones menores y preguntas provocadoras.

### Evaluación B: Detector + evidencia del navegador

Ejecuta el detector incluido y la evidencia de visualización en el navegador. En web, la Evaluación B es obligatoria y debe permanecer aislada de la Evaluación A hasta que ambas estén completas.

Escaneo por CLI:
```bash
.claude/skills/impeccable/scripts/impeccable detect --json [target]
```

- Pasa archivos/directorios de marcado como `[target]`; no pases archivos solo de CSS.
- Para URL, omite el escaneo por CLI y usa la visualización en el navegador.
- Para árboles muy grandes (500+ archivos escaneables), acota el alcance o pregunta.
- Código de salida 0 = limpio; 2 = hay hallazgos.
- Si el punto de entrada del detector falta o no carga, reporta que el escaneo determinista no está disponible y continúa con la revisión en el navegador/manual.

La visualización en el navegador es obligatoria para un objetivo visualizable cuando haya automatización del navegador disponible. Usa una URL localhost de desarrollo/estática para los archivos locales; evita `file://` salvo que el navegador disponible admita explícitamente este flujo. Flujo del overlay:

1. Crea una pestaña nueva y navega. Prefiere la vía nativa de captura de pantalla del harness/canvas del navegador antes de armar a mano un script de Playwright/Puppeteer; recurre a un script propio solo cuando no haya ninguna herramienta nativa de navegador.
2. Haz una verificación previa de la inyección mutable estableciendo `document.title` y agregando una etiqueta `<script>`. Las APIs de evaluación de solo lectura no cuentan.
3. Si la mutación no está disponible, omite el servidor en vivo, la presentación en el navegador y la inyección; reporta la señal de respaldo.
4. Si la mutación está disponible, inicia `.claude/skills/impeccable/scripts/impeccable live-server --background`, presenta el navegador si es compatible, etiqueta `[Human]`, desplázate al inicio, inyecta `http://localhost:PORT/detect.js`, espera 2-3 segundos, lee los mensajes de consola de `impeccable` y luego ejecuta `.claude/skills/impeccable/scripts/impeccable live-server stop --keep-inject`. El overlay entró a través del navegador, así que el HTML del proyecto no tiene ninguna etiqueta script que quitar; un `stop` a secas también ejecuta `live-inject --remove` sobre el archivo de entrada del proyecto, una edición que una crítica de solo lectura no debería hacer.
5. Para objetivos con varias vistas, inyecta en 3-5 páginas representativas.

**Apps de escritorio** (Electron, NW.js, CEF, WebView2): no hay una URL que abrir, así que la Evaluación B se conecta a la app en ejecución.

1. Lanza la app con un puerto local de DevTools: `--remote-debugging-port=9222` (Electron, NW.js, CEF), o `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9222` para WebView2. Mantén el puerto en 127.0.0.1 y nunca lo expongas fuera de esta máquina; prefiere un perfil de prueba y datos de prueba.
2. Siembra el estado bajo revisión (ruta, panel abierto, tema, datos). El escaneo lee la ventana tal como está. Mantén la ventana en pantalla: una ventana minimizada u oculta se escanea sin las lecturas de contraste por píxeles.
3. Ejecuta `.claude/skills/impeccable/scripts/impeccable detect --cdp 9222 --target <parte de la URL o del título de la página> --json`. Devuelve el mismo JSON que un escaneo de URL y deja la página como la encontró. Con varias páginas abiertas falla y las enumera; vuelve a ejecutar con un `--target` que nombre una sola.
4. Toma las capturas de pantalla con las herramientas CDP del harness (`Page.captureScreenshot` sobre el mismo target). Omite el overlay del servidor en vivo: no hay pestaña `[Human]`.

La app tiene una sola ventana, así que las evaluaciones se turnan en ella en lugar de abrir pestañas (primero A, luego B; ver la compuerta de sub-agentes), y cada una debe dejarla como la encontró: restituye cualquier ruta, scroll, tema o panel que haya cambiado. Tauri en macOS (WKWebView) y en Linux (WebKitGTK) no exponen CDP: ejecuta solo la Evaluación A y el escaneo del código fuente, y dilo en las Notas de ejecución.

Devuelve: JSON/conteos de hallazgos del CLI, hallazgos de la consola del navegador si aplica, falsos positivos y pasos del navegador omitidos o fallidos con motivos concretos.

Cuando la Evaluación B devuelva hallazgos utilizables del CLI, reutilízalos. No vuelvas a ejecutar `impeccable detect` en el agente principal salvo que la Evaluación B haya fallado, haya quedado truncada u omita el conteo, los nombres de las reglas o las ubicaciones de los archivos.

### Genera el informe de crítica combinado

Sintetiza ambas evaluaciones en un único informe. No te limites a concatenarlas. Entreteje los hallazgos, señalando dónde coinciden la revisión del LLM y el detector, dónde el detector captó problemas que el LLM pasó por alto y dónde los hallazgos del detector son falsos positivos.

La respuesta en el chat es el entregable principal de cara al usuario. Presenta en el chat la crítica estructurada completa de abajo; no la reemplaces con un resumen y un enlace. La instantánea persistida es un archivo de esa ejecución.

Estructura tu retroalimentación como lo haría un director de diseño:

#### Procedencia en el encabezado del informe

La primera línea del informe DEBE declarar cómo se ejecutaron las evaluaciones, para que una ejecución degradada nunca sea silenciosa:
- Doble agente: `Método: doble agente (A: <agent-id> · B: <agent-id>)`
- Degradada: `⚠️ DEGRADADO: contexto único (<motivo, p. ej. no hay herramienta de sub-agentes disponible>)`
- Nativa: `Método: solo revisión de diseño (detector no aplicable, plataforma nativa)`

#### Puntaje de salud del diseño
> *Consulta la sección [Guía de puntuación de heurísticas](#guía-de-puntuación-de-heurísticas) de más abajo.*

Presenta los puntajes de las 10 heurísticas de Nielsen en una tabla:

| # | Heurística | Puntaje | Problema clave |
|---|-----------|-------|-----------|
| 1 | Visibilidad del estado del sistema | ? | [hallazgo específico o "n/a" si es sólido] |
| 2 | Correspondencia entre el sistema y el mundo real | ? | |
| 3 | Control y libertad del usuario | ? | |
| 4 | Consistencia y estándares | ? | |
| 5 | Prevención de errores | ? | |
| 6 | Reconocimiento antes que recuerdo | ? | |
| 7 | Flexibilidad y eficiencia de uso | ? | |
| 8 | Diseño estético y minimalista | ? | |
| 9 | Recuperación de errores | ? | |
| 10 | Ayuda y documentación | ? | |
| **Total** | | **??/[máximo aplicable]** | **[Banda de calificación]** |

El máximo aplicable es 4 veces el número de heurísticas que realmente puntuaste: **/40** cuando aplican las diez, **/32** cuando dos son `n/a`. Nunca imprimas `/40` sobre un conjunto parcial.

Sé honesto con los puntajes. Un 4 significa genuinamente excelente. La mayoría de las interfaces reales puntúan 20-32 de 40.

**Aplicabilidad por modo**: las heurísticas 7 (Flexibilidad y eficiencia de uso) y 10 (Ayuda y documentación) pueden puntuarse como `n/a` en superficies de Persuadir y Experiencia (landing pages, campañas, portafolios, conjuntos de obra), igual que cualquier otra heurística que genuinamente no pueda aplicarse a la superficie bajo revisión. Escribe `n/a` en la celda de Puntaje con una razón de una línea y renormaliza el total al máximo aplicable (p. ej., **24/32** cuando dos heurísticas son n/a) para que la banda de calificación siga siendo proporcional. La instantánea persistida debe registrar el máximo aplicable y qué heurísticas se puntuaron como n/a.

#### Veredicto de especificidad del diseño

**Empieza aquí.** ¿El resultado se siente hecho a medida para este producto o intercambiable con los de su categoría?

**Evaluación del LLM**: tu evaluación no anclada de la especificidad del diseño. Cubre la coherencia general, la uniformidad estructural, las decisiones intercambiables con las de la categoría y las oportunidades perdidas de dar carácter al producto.

**Escaneo determinista**: resume lo que encontró el detector automatizado, con conteos y ubicaciones de archivos. Anota los problemas adicionales que el detector captó y que a ti se te pasaron, y señala los falsos positivos. En una plataforma nativa, escribe `no aplicable (plataforma nativa)` en su lugar.

**Overlays visuales** (si la inyección tuvo éxito): dile al usuario que los overlays ya son visibles en la pestaña **[Human]** de su navegador, resaltando los problemas detectados. Resume lo que reportó la salida de la consola. Si se intentó la visualización en el navegador pero la inyección falló, di que no hay un overlay confiable visible para el usuario y reporta la señal de respaldo.

#### Impresión general
Una reacción instintiva breve: qué funciona, qué no y la mayor oportunidad.

#### Lo que funciona
Destaca 2-3 cosas bien hechas. Sé específico sobre por qué funcionan.

#### Problemas prioritarios
Los 3-5 problemas de diseño de mayor impacto, ordenados por importancia.

Para cada problema, etiquétalo con una **severidad P0-P3** (ver [Severidad de los problemas](#severidad-de-los-problemas-p0p3) más abajo para las definiciones):
- **[P?] Qué**: nombra el problema con claridad
- **Por qué importa**: cómo perjudica a los usuarios o socava los objetivos
- **Solución**: qué hacer al respecto (sé concreto)
- **Comando sugerido**: qué comando podría abordarlo (de: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset)

#### Alertas por persona
> *Consulta la [referencia de Personas](#pruebas-de-diseño-basadas-en-personas) de más abajo.*

Selecciona automáticamente 2-3 personas, las más relevantes para este tipo de interfaz (usa la tabla de selección de la referencia). Si `CLAUDE.md` contiene una sección `## Design Context` de `impeccable init`, genera también 1-2 personas específicas del proyecto a partir de la información de audiencia/marca.

Para cada persona seleccionada, recorre la acción principal del usuario y enumera las alertas específicas encontradas:

**Alex (usuario avanzado)**: no se detectaron atajos de teclado. El formulario requiere 8 clics para la acción principal. Onboarding modal forzado. Alto riesgo de abandono.

**Jordan (primerizo)**: navegación lateral solo con íconos. Jerga técnica en los mensajes de error ("404 Not Found"). Sin ayuda visible. Abandonará en el paso 2.

Sé específico. Nombra los elementos e interacciones exactos que fallan para cada persona. No escribas descripciones genéricas de personas; escribe qué se rompió para ellas.

#### Observaciones menores
Notas rápidas sobre problemas más pequeños que vale la pena atender.

#### Preguntas para considerar
Preguntas provocadoras que podrían desbloquear mejores soluciones:
- "¿Y si la acción principal fuera más prominente?"
- "¿Esto necesita sentirse así de complejo?"
- "¿Cómo se vería una versión segura de sí misma de esto?"

**Recuerda**:
- Sé directo. La retroalimentación vaga hace perder el tiempo a todos.
- Sé específico. "El botón de enviar", no "algunos elementos".
- Di qué está mal Y por qué le importa a los usuarios.
- Da sugerencias concretas. Elimina por completo el "considera explorar...".
- Prioriza sin piedad. Si todo es importante, nada lo es.
- No suavices la crítica. Los desarrolladores necesitan retroalimentación honesta para lanzar un gran diseño.

### Entrega el informe

Escribe ahora el informe completo en la respuesta del chat, antes de cualquier trabajo de persistencia. Este es el entregable; todo lo que viene después es contabilidad.

Haz esto primero porque la alternativa es la forma más común en que falla este comando: el informe se compone una sola vez, directo en el heredoc de persistencia, y la ejecución termina con un archivo perfecto que nadie ha leído. Componerlo en un archivo no es entregarlo. Si el informe existe solo en `.impeccable/critique/`, la ejecución no produjo nada.

La persistencia no es el final de la ejecución. Después de ella, la respuesta continúa con la línea de tendencia y el cierre.

### Persiste la instantánea

Una vez finalizado el informe de arriba, escríbelo en `.impeccable/critique/` para que el usuario pueda consultarlo después y para que `/impeccable polish` pueda recoger los problemas prioritarios sin copiar y pegar.

Omite este paso si el slug de la Preparación fue nulo (objetivo vago o de nivel raíz).

1. **Escribe el cuerpo en un archivo temporal** para poder pasarlo por tubería al helper. Usa el informe de crítica completo (tabla de heurísticas, veredicto de especificidad del diseño, problemas prioritarios, alertas por persona, observaciones menores y preguntas), pero detente antes de las secciones "Pregunta al usuario" / "Acciones recomendadas" que vienen más adelante.

   Esta es una copia del informe que ya entregaste arriba, para que la lean comandos posteriores. No es la entrega. Si te encuentras componiendo el informe por primera vez dentro de este heredoc, te saltaste Entrega el informe; vuelve y envíalo.

2. **Pasa los metadatos estructurados** mediante `IMPECCABLE_CRITIQUE_META` (JSON) y luego ejecuta el comando de escritura:
   ```bash
   IMPECCABLE_CRITIQUE_META='{"target":"<user phrasing>","total_score":<n>,"max_score":<n>,"na_heuristics":"<comma-separated numbers, or empty>","p0_count":<n>,"p1_count":<n>}' \
     .claude/skills/impeccable/scripts/impeccable critique-storage write "<resolved target>" <body-file>
   ```
   `max_score` es el máximo aplicable de la tabla de heurísticas (40 cuando aplicó cada heurística), de modo que una ejecución posterior pueda distinguir un total renormalizado de uno completo. Para un objetivo de archivo local, el helper también registra una huella exacta del contenido para que polish pueda distinguir los bytes evaluados de ediciones posteriores sin depender del estado de Git ni de marcas de tiempo. El helper imprime la ruta absoluta que escribió. Deja ese archivo en disco. Polish lo cierra; esta ejecución no.

3. **Elimina el archivo temporal del cuerpo** una vez que termine el intento de escritura, haya tenido éxito o no. Si la eliminación falla, menciona brevemente `limpieza del archivo temporal fallida: <motivo>` en la salida final, pero no bloquees la crítica.

4. **Lee la tendencia** para tener contexto:
   ```bash
   .claude/skills/impeccable/scripts/impeccable critique-storage trend "<resolved target>" 5
   ```
   Esto devuelve un arreglo JSON con las últimas 5 entradas de frontmatter (incluida la que acabas de escribir).

5. **Agrega una sola línea a la salida visible para el usuario**, después del informe y antes de las preguntas:

   > **Tendencia para `<slug>` (últimas 5 ejecuciones): 24 → 28 → 32 → 29 → 32 (sobre 40)**
   > Se escribió `.impeccable/critique/<filename>`.

   Lee `max_score` en cada entrada de la tendencia. Cuando todas las entradas comparten un mismo máximo, indícalo una sola vez como arriba. Cuando difieren, imprime cada puntaje con su propio denominador (`24/32 → 30/40`) y anota que las ejecuciones puntuaron conjuntos de heurísticas distintos, por lo que la línea no es una comparación equivalente. Trata un `max_score` ausente en una entrada antigua como 40.

   Si es la primera ejecución para el slug, la tendencia es solo un puntaje; dilo: "Primera ejecución para este objetivo, aún sin tendencia."

6. **Cierra la ejecución.** Ve a Pregunta al usuario más abajo y emite las preguntas, o la línea `Preguntas omitidas: <motivo>` cuando el conteo lo permita. La ejecución no está completa hasta que lo hagas. La persistencia es contabilidad y la limpieza no es un final; detenerte aquí deja al usuario con un informe y sin camino a seguir, y deja a `/impeccable polish` sin prioridades que heredar.

Esto es "dispara y olvida". No muestres al usuario la salida JSON del helper; solo la línea de tendencia legible y la ruta escrita. Las fallas aquí no deben bloquear el resto del flujo; imprime el error y sigue adelante.

### Pregunta al usuario

<!-- Agregado de EncoreLab 1.5: la nota «Piloto automático» de abajo no viene del original. -->

> **Nota de EncoreLab: piloto automático.** Con `.encorelab/state.json` → `autopilot` en `true`, o `answer_mode` en
> `file` (etapa autónoma), esta sección no pregunta ni espera, aunque el informe enumere 3 o más Problemas prioritarios:
> la dirección prioritaria, el tono y el alcance se eligen por el objetivo del brief (`.encorelab/brief.json`), se
> registran con `encorelab decide add --agent impeccable …` y la respuesta cierra con la línea literal
> `Preguntas omitidas: piloto automático`, que cumple la compuerta de la pregunta final. El resumen de acciones se presenta con
> esas elecciones, sin esperar respuestas. En paso a paso (`encorelab mode`), o fuera de un proyecto de EncoreLab, vale
> el texto de abajo.

**Después de presentar los hallazgos**, usa preguntas dirigidas según lo que realmente se encontró. Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. Estas respuestas darán forma al plan de acción.

Pregunta en el mismo mensaje que lleva el informe, con el informe escrito primero y la pregunta al final. No separes ambos en turnos distintos: un turno que termina en el informe es un turno que termina, y las preguntas nunca llegan. Lo que importa es el orden dentro del mensaje, porque la prosa emitida después de una pregunta estructurada queda retenida hasta que el usuario responda.

Haz preguntas en esta línea (adáptalas a los hallazgos específicos; no hagas preguntas genéricas):

1. **Dirección prioritaria**: según los problemas encontrados, pregunta qué categoría le importa más al usuario en este momento. Por ejemplo: "Encontré problemas de jerarquía visual, uso del color y sobrecarga de información. ¿Qué área abordamos primero?" Ofrece como opciones las 2-3 categorías de problemas principales.

2. **Intención de diseño**: si la crítica encontró un desajuste tonal, pregunta si fue intencional. Por ejemplo: "La interfaz se siente clínica y corporativa. ¿Es el tono buscado, o debería sentirse más cálida/audaz/lúdica?" Ofrece 2-3 direcciones tonales como opciones según lo que resolvería los problemas encontrados.

3. **Alcance**: pregunta cuánto quiere abarcar el usuario. Por ejemplo: "Encontré N problemas. ¿Quieres abordarlos todos o enfocarnos en los 3 principales?" Ofrece opciones de alcance como "Solo los 3 principales", "Todos los problemas", "Solo los problemas críticos".

4. **Restricciones** (opcional; pregunta solo si es relevante): si los hallazgos tocan muchas áreas, pregunta si algo está fuera de límites. Por ejemplo: "¿Alguna sección debe quedarse como está?" Esto evita que el plan toque cosas que el usuario considera terminadas.

**Reglas para las preguntas**:
- Cada pregunta debe referirse a hallazgos específicos del informe. Nunca hagas preguntas genéricas del tipo "¿quién es tu audiencia?".
- Limítate a 2-4 preguntas como máximo. Respeta el tiempo del usuario.
- Ofrece opciones concretas, no preguntas abiertas.
- Omitir está permitido solo cuando el informe enumeró **menos de 3 Problemas prioritarios**. Cuéntalos; no juzgues los hallazgos como "sencillos" por intuición. Con 3 o más, las preguntas son obligatorias.

**Compuerta de la pregunta final.** La respuesta visible para el usuario debe incluir las preguntas dirigidas o llevar la línea literal `Preguntas omitidas: <motivo>` que nombre el conteo que permitió la omisión. Cada pregunta debe incluir 2-3 opciones de respuesta concretas ligadas a los hallazgos reales de la crítica. No termines solo con preguntas abiertas, y no termines sin ninguna de las dos cosas: detenerte tras el informe, sin haber preguntado nada y sin imprimir la línea de omisión, es la forma más común en que falla este comando.

### Acciones recomendadas

**Tras recibir las respuestas del usuario**, presenta un resumen de acciones priorizado que refleje las prioridades y el alcance del usuario según Pregunta al usuario.

#### Resumen de acciones

Enumera los comandos recomendados en orden de prioridad, según las respuestas del usuario:

1. **`/command-name`**: descripción breve de qué corregir (contexto específico de los hallazgos de la crítica)
2. **`/command-name`**: descripción breve (contexto específico)
...

**Reglas para las recomendaciones**:
- Recomienda únicamente comandos de esta lista: /impeccable adapt, /impeccable animate, /impeccable audit, /impeccable bolder, /impeccable clarify, /impeccable colorize, /impeccable critique, /impeccable delight, /impeccable distill, /impeccable document, /impeccable harden, /impeccable layout, /impeccable onboard, /impeccable optimize, /impeccable overdrive, /impeccable polish, /impeccable quieter, /impeccable shape, /impeccable typeset
- Ordena primero por las prioridades declaradas del usuario y luego por impacto
- La descripción de cada ítem debe llevar suficiente contexto para que el comando sepa en qué enfocarse
- Asigna cada Problema prioritario al comando adecuado
- Omite los comandos que no abordarían ningún problema
- Si el usuario eligió un alcance limitado, incluye solo los ítems dentro de ese alcance
- Si el usuario marcó áreas como fuera de límites, excluye los comandos que tocarían esas áreas
- Termina con `/impeccable polish` como paso final si se recomendó alguna corrección

Tras presentar el resumen, dile al usuario:

> Puedes pedirme que los ejecute uno por uno, todos a la vez o en el orden que prefieras.
>
> Vuelve a ejecutar `/impeccable critique` después de las correcciones para ver cómo mejora tu puntaje.

---

## Material de referencia

Las secciones siguientes antes eran archivos de referencia separados (`cognitive-load.md`, `heuristics-scoring.md`, `personas.md`). Ahora viven en línea para que el flujo de crítica tenga todo su contexto profundo en un solo lugar.

### Evaluación de carga cognitiva

La carga cognitiva es el esfuerzo mental total que exige usar una interfaz. Los usuarios sobrecargados cometen errores, se frustran y se van. Esta referencia ayuda a identificar y corregir la sobrecarga cognitiva.

---

#### Tres tipos de carga cognitiva

##### Carga intrínseca: la tarea misma
Complejidad inherente a lo que el usuario intenta hacer. No puedes eliminarla, pero sí estructurarla.

**Gestiónala así**:
- Dividiendo las tareas complejas en pasos discretos
- Ofreciendo andamiaje (plantillas, valores por defecto, ejemplos)
- Divulgación progresiva: muestra lo que se necesita ahora y oculta el resto
- Agrupando las decisiones relacionadas

##### Carga extrínseca: mal diseño
Esfuerzo mental causado por malas decisiones de diseño. **Elimínala sin piedad.** Es puro desperdicio.

**Fuentes comunes**:
- Navegación confusa que exige un mapa mental
- Etiquetas poco claras que obligan a adivinar el significado
- Desorden visual que compite por la atención
- Patrones inconsistentes que impiden aprender
- Pasos innecesarios entre la intención del usuario y el resultado

##### Carga germana: esfuerzo de aprendizaje
Esfuerzo mental dedicado a construir comprensión. Esta es *buena* carga cognitiva; conduce a la maestría.

**Apóyala con**:
- Divulgación progresiva que revele la complejidad gradualmente
- Patrones consistentes que premien el aprendizaje
- Retroalimentación que confirme la comprensión correcta
- Onboarding que enseñe a través de la acción, no de muros de texto

---

#### Checklist de carga cognitiva

Evalúa la interfaz con estos 8 ítems:

- [ ] **Foco único**: ¿puede el usuario completar su tarea principal sin distracción de elementos que compiten?
- [ ] **Chunking**: ¿la información se presenta en grupos digeribles (≤4 ítems por grupo)?
- [ ] **Agrupación**: ¿los ítems relacionados están agrupados visualmente (proximidad, bordes, fondo compartido)?
- [ ] **Jerarquía visual**: ¿queda claro de inmediato qué es lo más importante en la pantalla?
- [ ] **Una cosa a la vez**: ¿puede el usuario concentrarse en una sola decisión antes de pasar a la siguiente?
- [ ] **Opciones mínimas**: ¿las decisiones están simplificadas (≤4 opciones visibles en cualquier punto de decisión)?
- [ ] **Memoria de trabajo**: ¿necesita el usuario recordar información de una pantalla anterior para actuar en la actual?
- [ ] **Divulgación progresiva**: ¿la complejidad se revela solo cuando el usuario la necesita?

**Puntaje**: cuenta los ítems fallidos. 0–1 fallas = carga cognitiva baja (buena). 2–3 = moderada (atender pronto). 4+ = carga cognitiva alta (corrección crítica necesaria).

---

#### La regla de la memoria de trabajo

**Los humanos pueden mantener ≤4 ítems en la memoria de trabajo a la vez** (la ley de Miller revisada por Cowan, 2001).

En cualquier punto de decisión, cuenta el número de opciones, acciones o piezas de información distintas que un usuario debe considerar simultáneamente:
- **≤4 ítems**: dentro de los límites de la memoria de trabajo, manejable
- **5–7 ítems**: rozando el límite; considera agrupar o usar divulgación progresiva
- **8+ ítems**: sobrecargado; los usuarios saltarán, se equivocarán al hacer clic o abandonarán

**Aplicaciones prácticas**:
- Botones de acción: 1 primario, 1–2 secundarios, agrupa el resto en un menú
- Menús de navegación: ≤5 ítems de primer nivel (agrupa el resto bajo categorías claras)
- Artículos largos: un solo camino de lectura; reúne los enlaces relacionados en un único bloque al final en lugar de dispersarlos a mitad del flujo
- Barras laterales de documentación: ≤4 opciones hermanas visibles por nivel antes de que entre la agrupación
- Índices de portafolios y galerías: una decisión por pantalla (qué pieza abrir), no controles de filtro, orden y etiquetas todos a la vez

---

#### Violaciones comunes de carga cognitiva

##### 1. El muro de opciones
**Problema**: presentar 10+ opciones a la vez sin jerarquía.
**Solución**: agrupa en categorías, destaca la recomendada, usa divulgación progresiva.

##### 2. El puente de memoria
**Problema**: el usuario debe recordar información del paso 1 para completar el paso 3.
**Solución**: mantén visible el contexto relevante, o repítelo donde se necesite.

##### 3. La navegación oculta
**Problema**: el usuario debe construir un mapa mental de dónde está cada cosa.
**Solución**: muestra siempre la ubicación actual (migas de pan, estados activos, indicadores de progreso).

##### 4. La barrera de la jerga
**Problema**: el lenguaje técnico o de dominio obliga a un esfuerzo de traducción.
**Solución**: usa lenguaje sencillo. Si los términos de dominio son inevitables, defínelos en línea.

##### 5. El piso de ruido visual
**Problema**: todos los elementos tienen el mismo peso visual; nada destaca.
**Solución**: establece una jerarquía clara: un elemento primario, 2–3 secundarios, todo lo demás atenuado.

##### 6. El patrón inconsistente
**Problema**: acciones similares funcionan distinto en distintos lugares.
**Solución**: estandariza los patrones de interacción. Mismo tipo de acción = mismo tipo de UI.

##### 7. La demanda multitarea
**Problema**: la interfaz exige procesar varias entradas simultáneas (leer + decidir + navegar).
**Solución**: secuencia los pasos. Deja que el usuario haga una cosa a la vez.

##### 8. El cambio de contexto
**Problema**: el usuario debe saltar entre pantallas/pestañas/modales para reunir información para una sola decisión.
**Solución**: coloca juntas las informaciones necesarias para cada decisión. Reduce el ir y venir.

---

### Guía de puntuación de heurísticas

Puntúa cada una de las 10 heurísticas de usabilidad de Nielsen en una escala de 0–4. Sé honesto: un 4 significa genuinamente excelente, no "suficientemente bueno".

#### Las 10 heurísticas de Nielsen

##### 1. Visibilidad del estado del sistema

Mantén informados a los usuarios sobre lo que sucede mediante retroalimentación oportuna y apropiada.

**Revisa**:
- Indicadores de carga durante las operaciones asíncronas
- Confirmación de las acciones del usuario (guardar, enviar, eliminar)
- Indicadores de progreso para procesos de varios pasos
- Ubicación actual en la navegación (migas de pan, estados activos)
- Retroalimentación de validación de formularios (en línea, no solo al enviar)

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Sin retroalimentación; el usuario adivina qué pasó |
| 1 | Retroalimentación rara; la mayoría de las acciones no produce respuesta visible |
| 2 | Parcial; se comunican algunos estados, quedan brechas importantes |
| 3 | Bueno; la mayoría de las operaciones da retroalimentación clara, brechas menores |
| 4 | Excelente; cada acción se confirma, el progreso siempre es visible |

##### 2. Correspondencia entre el sistema y el mundo real

Habla el idioma del usuario. Sigue las convenciones del mundo real. La información aparece en un orden natural y lógico.

**Revisa**:
- Terminología familiar (sin jerga sin explicar)
- Orden lógico de la información acorde a las expectativas del usuario
- Íconos y metáforas reconocibles
- Lenguaje apropiado al dominio para la audiencia objetivo
- Flujo de lectura natural (prioridad de izquierda a derecha, de arriba hacia abajo)

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Pura jerga técnica, ajena a los usuarios |
| 1 | Mayormente confuso; requiere experiencia en el dominio para navegar |
| 2 | Mixto; algo de lenguaje sencillo, algo de jerga que se cuela |
| 3 | Mayormente natural; algún término ocasional necesita contexto |
| 4 | Habla el idioma del usuario con fluidez en todo momento |

##### 3. Control y libertad del usuario

Los usuarios necesitan una "salida de emergencia" clara de los estados no deseados sin diálogos extensos.

**Revisa**:
- Funcionalidad de deshacer/rehacer
- Botones de cancelar en formularios y modales
- Navegación clara de vuelta a un lugar seguro (inicio, anterior)
- Forma fácil de limpiar filtros, búsqueda y selecciones
- Salida de procesos largos o de varios pasos

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Los usuarios quedan atrapados; no hay salida sin recargar |
| 1 | Salidas difíciles; hay que encontrar rutas oscuras para escapar |
| 2 | Algunas salidas; los flujos principales tienen escape, los casos extremos no |
| 3 | Buen control; los usuarios pueden salir y deshacer la mayoría de las acciones |
| 4 | Control total; deshacer, cancelar, volver y escapar en todas partes |

##### 4. Consistencia y estándares

Los usuarios no deberían preguntarse si palabras, situaciones o acciones distintas significan lo mismo.

**Revisa**:
- Terminología consistente en toda la interfaz
- Las mismas acciones producen los mismos resultados en todas partes
- Se siguen las convenciones de la plataforma (patrones de UI estándar)
- Consistencia visual (colores, tipografía, espaciado, componentes)
- Patrones de interacción consistentes (mismo gesto = mismo comportamiento)

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Inconsistente en todas partes; parece una mezcla de productos distintos |
| 1 | Muchas inconsistencias; cosas similares se ven/comportan distinto |
| 2 | Parcialmente consistente; los flujos principales coinciden, los detalles divergen |
| 3 | Mayormente consistente; alguna desviación ocasional, nada confuso |
| 4 | Totalmente consistente; sistema cohesivo, comportamiento predecible |

##### 5. Prevención de errores

Mejor que los buenos mensajes de error es un diseño que prevenga los problemas desde el principio.

**Revisa**:
- Confirmación antes de acciones destructivas (eliminar, sobrescribir)
- Restricciones que impiden entradas inválidas (selectores de fecha, listas desplegables)
- Valores por defecto inteligentes que reducen errores
- Etiquetas claras que evitan malentendidos
- Autoguardado y recuperación de borradores

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Es fácil cometer errores; sin barandillas en ninguna parte |
| 1 | Pocas salvaguardas; algunas entradas se validan, la mayoría no |
| 2 | Prevención parcial; se atrapan los errores comunes, los casos extremos se escapan |
| 3 | Buena prevención; la mayoría de las rutas de error se bloquea de forma proactiva |
| 4 | Excelente; los errores son casi imposibles gracias a restricciones inteligentes |

##### 6. Reconocimiento antes que recuerdo

Minimiza la carga de memoria. Haz que los objetos, acciones y opciones sean visibles o fáciles de recuperar.

**Revisa**:
- Opciones visibles (no enterradas en menús ocultos)
- Ayuda contextual cuando se necesita (tooltips, pistas en línea)
- Elementos recientes e historial
- Autocompletado y sugerencias
- Etiquetas en los íconos (no navegación solo con íconos)

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Mucha memorización; los usuarios deben recordar rutas y comandos |
| 1 | Mayormente recuerdo; muchas funciones ocultas, pocas pistas visibles |
| 2 | Algunas ayudas; acciones principales visibles, funciones secundarias ocultas |
| 3 | Buen reconocimiento; casi todo es descubrible, pocas exigencias de memoria |
| 4 | Todo es descubrible; los usuarios nunca necesitan memorizar |

##### 7. Flexibilidad y eficiencia de uso

Los aceleradores, invisibles para los novatos, agilizan la interacción de los expertos.

**Revisa**:
- Atajos de teclado para acciones comunes
- Elementos de interfaz personalizables
- Elementos recientes y favoritos
- Acciones masivas/por lotes
- Funciones para usuarios avanzados que no compliquen lo básico

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Un solo camino rígido; sin atajos ni alternativas |
| 1 | Flexibilidad limitada; pocas alternativas al camino principal |
| 2 | Algunos atajos; soporte básico de teclado, acciones masivas limitadas |
| 3 | Buenos aceleradores; navegación por teclado, algo de personalización |
| 4 | Muy flexible; múltiples caminos, funciones avanzadas, personalizable |

##### 8. Diseño estético y minimalista

Las interfaces no deberían contener información irrelevante o rara vez necesaria. Cada elemento debe cumplir un propósito.

**Revisa**:
- Solo la información necesaria visible en cada paso
- Jerarquía visual clara que dirige la atención
- Uso intencional del color y el énfasis
- Sin desorden decorativo que compita por la atención
- Layouts enfocados y despejados

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Abrumador; todo compite por igual por la atención |
| 1 | Recargado; demasiado ruido, cuesta encontrar lo que importa |
| 2 | Algo de desorden; el contenido principal es claro, la periferia ruidosa |
| 3 | Mayormente limpio; diseño enfocado, ruido visual menor |
| 4 | Perfectamente minimalista; cada elemento se gana su píxel |

##### 9. Ayudar a los usuarios a reconocer, diagnosticar y recuperarse de los errores

Los mensajes de error deben usar lenguaje sencillo, indicar con precisión el problema y sugerir una solución de forma constructiva.

**Revisa**:
- Mensajes de error en lenguaje sencillo (sin códigos de error para los usuarios)
- Identificación específica del problema ("Al correo le falta @" y no "Entrada inválida")
- Sugerencias de recuperación accionables
- Errores mostrados cerca del origen del problema
- Manejo de errores no bloqueante (no borres el formulario)

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | Errores crípticos; códigos, jerga o ningún mensaje |
| 1 | Errores vagos; "Algo salió mal" sin orientación |
| 2 | Claros pero poco útiles; nombran el problema pero no la solución |
| 3 | Claros con sugerencias; identifican el problema y ofrecen próximos pasos |
| 4 | Recuperación perfecta; señala el problema, sugiere la solución, preserva el trabajo del usuario |

##### 10. Ayuda y documentación

Aunque el sistema sea utilizable sin documentación, la ayuda debe ser fácil de encontrar, centrada en la tarea y concisa.

**Revisa**:
- Ayuda o documentación con búsqueda
- Ayuda contextual (tooltips, pistas en línea, recorridos guiados)
- Organización centrada en tareas (no organizada por funciones)
- Contenido conciso y escaneable
- Acceso fácil sin salir del contexto actual

**Puntuación**:
| Puntaje | Criterios |
|-------|----------|
| 0 | No hay ayuda disponible en ninguna parte |
| 1 | La ayuda existe pero es difícil de encontrar o irrelevante |
| 2 | Ayuda básica; hay FAQ o documentación, pero no contextual |
| 3 | Buena documentación; con búsqueda, mayormente centrada en tareas |
| 4 | Excelente ayuda contextual; la información correcta en el momento correcto |

---

#### Resumen de puntajes

**Total posible**: 40 puntos (10 heurísticas × 4 máx.)

| Rango de puntaje | Calificación | Qué significa |
|-------------|--------|---------------|
| 36–40 | Excelente | Solo pulido menor; lánzalo |
| 28–35 | Bueno | Atender las áreas débiles, base sólida |
| 20–27 | Aceptable | Se necesitan mejoras significativas antes de que los usuarios estén contentos |
| 12–19 | Deficiente | Se requiere una reforma mayor de UX; la experiencia central está rota |
| 0–11 | Crítico | Se necesita rediseño; inutilizable en su estado actual |

Cuando alguna heurística se puntuó como `n/a`, el máximo es menor que 40; lee la banda a partir del porcentaje en lugar del número bruto (90%+ Excelente, 70%+ Bueno, 50%+ Aceptable, 30%+ Deficiente, por debajo Crítico). 24/32 es 75%, así que Bueno.

---

#### Severidad de los problemas (P0–P3)

Etiqueta cada problema individual encontrado durante la puntuación con un nivel de prioridad:

| Prioridad | Nombre | Descripción | Acción |
|----------|------|-------------|--------|
| **P0** | Bloqueante | Impide por completo completar la tarea | Corrígelo de inmediato; es un obstáculo total |
| **P1** | Mayor | Causa dificultad o confusión significativa | Corrígelo antes del lanzamiento |
| **P2** | Menor | Molestia, pero existe un workaround | Corrígelo en la siguiente pasada |
| **P3** | Pulido | Conviene corregirlo, sin impacto real en el usuario | Corrígelo si hay tiempo |

**Consejo**: si dudas entre dos niveles, pregúntate: "¿Un usuario contactaría a soporte por esto?" Si la respuesta es sí, es al menos P1.

---

### Pruebas de diseño basadas en personas

Prueba la interfaz con los ojos de 5 arquetipos de usuario distintos. Cada persona expone modos de falla distintos que una única perspectiva de "director de diseño" pasaría por alto.

**Cómo usarlo**: selecciona 2–3 personas, las más relevantes para la interfaz que se critica. Recorre la acción principal del usuario como cada persona. Reporta alertas específicas, no inquietudes genéricas.

---

#### 1. Usuario avanzado impaciente: "Alex"

**Perfil**: experto en productos similares. Espera eficiencia, odia que lo lleven de la mano. Encontrará atajos o se irá.

**Comportamientos**:
- Se salta todo el onboarding y las instrucciones
- Busca atajos de teclado de inmediato
- Intenta seleccionar en bloque, editar por lotes y automatizar
- Se frustra con pasos obligatorios que le parecen innecesarios
- Abandona si algo se siente lento o condescendiente

**Preguntas de prueba**:
- ¿Puede Alex completar la tarea principal en menos de 60 segundos?
- ¿Hay atajos de teclado para las acciones comunes?
- ¿Se puede omitir por completo el onboarding?
- ¿Los modales se pueden cerrar con el teclado (Esc)?
- ¿Existe un camino para "usuario avanzado" (atajos, acciones masivas)?

**Alertas** (repórtalas de forma específica):
- Tutoriales forzados u onboarding que no se puede omitir
- Sin navegación por teclado para las acciones principales
- Animaciones lentas que no se pueden omitir
- Flujos de un ítem a la vez donde lo natural sería por lotes
- Pasos de confirmación redundantes para acciones de bajo riesgo

---

#### 2. Primerizo confundido: "Jordan"

**Perfil**: nunca ha usado este tipo de producto. Necesita orientación en cada paso. Abandonará en lugar de resolverlo.

**Comportamientos**:
- Lee con atención todas las instrucciones
- Duda antes de hacer clic en algo desconocido
- Busca ayuda o soporte constantemente
- Malinterpreta la jerga y las abreviaturas
- Toma la interpretación más literal de cualquier etiqueta

**Preguntas de prueba**:
- ¿La primera acción es obviamente clara en 5 segundos?
- ¿Todos los íconos tienen una etiqueta de texto?
- ¿Hay ayuda contextual en los puntos de decisión?
- ¿La terminología asume conocimiento previo?
- ¿Hay un "volver" o "deshacer" claro en cada paso?

**Alertas** (repórtalas de forma específica):
- Navegación solo con íconos y sin etiquetas
- Jerga técnica sin explicación
- Sin opción de ayuda ni orientación visible
- Próximos pasos ambiguos tras completar una acción
- Sin confirmación de que una acción tuvo éxito

---

#### 3. Usuario dependiente de la accesibilidad: "Sam"

**Perfil**: usa lector de pantalla (VoiceOver/NVDA) y navegación solo con teclado. Puede tener baja visión, discapacidad motriz o diferencias cognitivas.

**Comportamientos**:
- Recorre la interfaz linealmente con Tab
- Depende de las etiquetas ARIA y de la estructura de encabezados
- No puede ver estados hover ni indicadores solo visuales
- Necesita un contraste de color adecuado (4.5:1 como mínimo)
- Puede usar el zoom del navegador hasta el 200%

**Preguntas de prueba**:
- ¿Se puede completar todo el flujo principal solo con teclado?
- ¿Todos los elementos interactivos son enfocables con indicadores de foco visibles?
- ¿Las imágenes tienen texto alternativo significativo?
- ¿El contraste de color cumple WCAG AA (4.5:1 para texto)?
- ¿El lector de pantalla anuncia los cambios de estado (carga, éxito, errores)?

**Alertas** (repórtalas de forma específica):
- Interacciones solo con clic y sin alternativa de teclado
- Indicadores de foco ausentes o invisibles
- Significado transmitido solo por el color (rojo = error, verde = éxito)
- Campos de formulario o botones sin etiqueta
- Acciones con límite de tiempo sin opción de extensión
- Componentes personalizados que rompen el flujo del lector de pantalla

---

#### 4. Probador de estrés deliberado: "Riley"

**Perfil**: usuario metódico que empuja las interfaces más allá del camino feliz. Prueba casos extremos, intenta entradas inesperadas y sondea las brechas de la experiencia.

**Comportamientos**:
- Prueba casos extremos a propósito (estados vacíos, cadenas largas, caracteres especiales)
- Envía formularios con datos inesperados (emoji, texto RTL, valores muy largos)
- Intenta romper los flujos navegando hacia atrás, recargando a mitad del flujo o abriendo varias pestañas
- Busca inconsistencias entre lo que promete la UI y lo que realmente ocurre
- Documenta los problemas de forma metódica

**Preguntas de prueba**:
- ¿Qué pasa en los extremos (0 ítems, 1000 ítems, texto muy largo)?
- ¿Los estados de error se recuperan con elegancia o dejan la UI rota?
- ¿Qué pasa al recargar a mitad del flujo? ¿Se conserva el estado?
- ¿Hay funciones que parecen funcionar pero producen resultados rotos?
- ¿Cómo maneja la UI las entradas inesperadas (emoji, caracteres especiales, pegar desde Excel)?

**Alertas** (repórtalas de forma específica):
- Funciones que parecen funcionar pero fallan en silencio o producen resultados erróneos
- Manejo de errores que expone detalles técnicos o deja la UI rota
- Estados vacíos que no muestran nada útil ("Sin resultados" sin orientación)
- Flujos que pierden los datos del usuario al recargar o navegar
- Comportamiento inconsistente entre interacciones similares en distintas partes de la UI

---

#### 5. Usuario móvil distraído: "Casey"

**Perfil**: usa el teléfono con una sola mano en movimiento. Se le interrumpe con frecuencia. Posiblemente con conexión lenta.

**Comportamientos**:
- Usa solo el pulgar; prefiere acciones en la parte inferior de la pantalla
- Lo interrumpen a mitad del flujo y regresa más tarde
- Cambia de app con frecuencia
- Tiene poca atención y poca paciencia
- Escribe lo menos posible, prefiere toques y selecciones

**Preguntas de prueba**:
- ¿Las acciones principales están en la zona del pulgar (mitad inferior de la pantalla)?
- ¿Se conserva el estado si el usuario sale y regresa?
- ¿Funciona con conexiones lentas (3G)?
- ¿Los formularios pueden usar autocompletado y valores por defecto inteligentes?
- ¿Las áreas táctiles miden al menos 44×44pt?

**Alertas** (repórtalas de forma específica):
- Acciones importantes ubicadas en la parte superior de la pantalla (inalcanzables con el pulgar)
- Sin persistencia de estado; el progreso se pierde al cambiar de pestaña o al ser interrumpido
- Entradas de texto largas exigidas donde bastaría una selección
- Assets pesados cargándose en cada página (sin carga diferida)
- Áreas de toque diminutas o demasiado juntas

---

#### Selección de personas

Elige las personas según el tipo de interfaz:

| Tipo de interfaz | Personas principales | Por qué |
|---------------|-----------------|-----|
| Landing page / marketing | Jordan, Riley, Casey | Primeras impresiones, confianza, móvil |
| Dashboard / administración | Alex, Sam | Usuarios avanzados, accesibilidad |
| E-commerce / checkout | Casey, Riley, Jordan | Móvil, casos extremos, claridad |
| Flujo de onboarding | Jordan, Casey | Confusión, interrupción |
| Intensivo en datos / analítica | Alex, Sam | Eficiencia, navegación por teclado |
| Intensivo en formularios / wizard | Jordan, Sam, Casey | Claridad, accesibilidad, móvil |

---

#### Personas específicas del proyecto

Si `CLAUDE.md` contiene una sección `## Design Context` (generada por `impeccable init`), deriva 1–2 personas adicionales a partir de la información de audiencia y marca:

1. Lee la descripción de la audiencia objetivo
2. Identifica el arquetipo de usuario principal no cubierto por las 5 personas predefinidas
3. Crea una persona siguiendo esta plantilla:

```
##### [Rol]: "[Nombre]"

**Perfil**: [2-3 características clave derivadas del Design Context]

**Comportamientos**: [3-4 comportamientos específicos basados en la audiencia descrita]

**Alertas**: [3-4 cosas que alejarían a este tipo de usuario específico]
```

Genera personas específicas del proyecto solo cuando haya datos reales de Design Context. No inventes detalles de la audiencia; usa las 5 personas predefinidas cuando no exista contexto.
