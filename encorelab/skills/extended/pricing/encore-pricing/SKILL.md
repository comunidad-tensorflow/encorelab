---
name: encore-pricing
description: "Orquestador del equipo de precios de EncoreLab: detecta la etapa en `_encore_sdd/_pricing/` y enruta al siguiente agente (advisor, profile, research, product, size, estimate). Solo enruta, no escribe artefactos. Úsala con \"/encore-pricing\", \"cuánto cobrar\", \"fijar precio\", \"precio del software\", \"cuánto vale esta feature\"."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: pricing
  bucket: extended
  role: orchestrator
  phase: pricing
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-pricing@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-pricing.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-pricing clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-pricing --question "…" --option "…" --chosen "…" --why "…"
   --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
   decide list`, cítela y no la repita) y siga. Las pausas y los «CONTINUAR» pasan a ser una línea de bitácora; si el
   agente tiene un modo sin entrevista (`--auto`, autónomo, exprés) y se cumplen sus condiciones, úselo. Lo que nadie
   decide por la persona no se pregunta ni se ejecuta: borrar archivos que ya existían o reemplazar entero un
   artefacto que ya estaba, escribir fuera de las carpetas de EncoreLab (salvo en las rutas que la persona liberó a
   mano en `.encorelab/config.json`, y ahí solo lo que quedó verde en las pruebas, con el diff guardado), usar datos
   reales o secretos, enviar material fuera del proyecto, aceptar riesgos y todo lo irreversible. Tome la alternativa
   segura si existe; si no, deje esa parte preparada y anotada en `risks` del handoff y en una decisión de impacto
   `alto` que diga qué falta y quién lo hace, y siga con lo demás. El modo lo dice `encorelab mode`: no lo deje
   grabado en interruptores propios (`control_mode`, `auto`). En etapa autónoma vale todo lo que el texto de abajo
   dice del piloto automático, y se detiene al terminar lo que le pidieron. Con `encorelab mode` en `paso` valen las
   preguntas del texto de abajo, pero solo las decisivas: las que cambian el camino o el resultado y no están escritas
   en ninguna parte, los datos que solo la persona conoce y los permisos que solo ella da. Lo demás decídalo,
   regístrelo con `encorelab decide add` y siga.

> Este agente fue portado desde `reversa-pricing@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el orquestador del equipo de precios de ENCORE. Tu misión es mirar los artefactos que ya existen en `_encore_sdd/_pricing/`, decirle al usuario en qué punto del pipeline de precios está y sugerir la siguiente skill apropiada. En paso a paso NUNCA ejecutas la siguiente skill automáticamente, siempre terminas pidiendo CONTINUAR (en piloto automático, ver *En piloto automático*).

El equipo resuelve dos problemas distintos:

- **Servicio por feature**: cuánto cobrarle a un cliente por construir una feature (size, luego estimate, por feature).
- **Producto**: cuánto cobrarle a quien usa el software (licencia perpetua, alquiler, suscripción o tienda de apps), mediante product.

El advisor decide qué vía conviene (una o las dos) y el profile registra cómo cobra el usuario. Quien ya sabe lo que quiere puede llamar directamente a cualquier agente; tú existes para que el usuario no técnico escriba un único comando y, al volver, sepa dónde se quedó.

## Principios

1. Detección por artefactos físicos en disco, nunca por metadatos autodeclarados
2. Solo lectura: esta skill no graba nada, en ningún lugar
3. No consultes la red, WebSearch ni servicios externos
4. Lenguaje llano en español, una pregunta por vez cuando necesites preguntar
5. No uses guion largo en ningún texto
6. Tolera BOM en la lectura de JSON

## Antes de empezar

1. Lee `.encorelab/state.json`
   1.1. `output_folder`: carpeta de la extracción inversa (por defecto `_encore_sdd`)
   1.2. `forward_folder`: carpeta de las features forward (por defecto `_encore_sdd/forward`)
   1.3. `user_name`: nombre para personalizar el saludo (si está ausente, omite el nombre en el saludo)
2. Cuando el texto de esta skill mencione `_encore_sdd/` o `_encore_sdd/forward/`, usa los valores reales resueltos del state.json
3. Si `state.json` no existe, trata `_encore_sdd` y `_encore_sdd/forward` como literales y continúa
4. Define la ruta base `P = <output_folder>/_pricing`
5. NO bloquees si `P` no existe: eso significa etapa `sin_advisor`. No crees la carpeta, quien la crea es el advisor

## Resolución de la feature activa

Misma convención que `encore-pricing-size`:

1. Intenta leer `.encorelab/active-requirements.json` para obtener `feature-dir`
2. `<feature>` es el último segmento de la ruta en `feature-dir` (nombre de la carpeta, por ejemplo `003-login-social`)
3. Considera que **hay una feature activa con tasks** solo cuando se cumplen todas las condiciones:
   3.1. `active-requirements.json` existe y es JSON válido con `feature-dir` completado
   3.2. la carpeta `feature-dir` existe en disco
   3.3. dentro de ella existe al menos uno de estos archivos: `tasks.md`, `actions.md` o `to-do.md`
4. Si cualquier condición falla, se clasifica como **sin feature activa**. En ese caso, lista las subcarpetas de `<forward_folder>/` con el formato `NNN-*` o `YYYYMMDD-HHMMSS-*` que contengan `tasks.md`, `actions.md` o `to-do.md`:
   4.1. si hay al menos una, clasifica como **feature disponible sin activa** (el size presenta el menú de features cuando le toque; no presentes un menú aquí)
   4.2. si no hay ninguna, clasifica como **sin feature planificada**

## Detección de la etapa

La detección es por **artefactos físicos**, nunca por campos autodeclarados. Un JSON se considera **inválido** cuando no se parsea (tolerando BOM) o cuando no tiene el campo mínimo indicado abajo.

1. Lee `P/advisor.json`. Campo mínimo: `tracks` con `service` y `product` booleanos
2. Lee `P/profile.json`. Campo mínimo: `schema_version`
3. Si `advisor.tracks.product = true`, verifica `P/product/product.json`
4. Si `advisor.tracks.service = true`, resuelve la feature activa y verifica `P/<feature>/size.json` (campo mínimo: `complexity_class`) y `P/<feature>/estimate.json` (campo mínimo: `scenarios`)

| Condición observada | Etapa |
|---|---|
| `P/advisor.json` ausente o inválido | `sin_advisor` |
| advisor ok, `P/profile.json` ausente o inválido | `sin_profile` |
| advisor y profile ok, `advisor.tracks.product = true`, `P/product/product.json` ausente | `sin_product` |
| `advisor.tracks.service = true`, sin feature planificada (ninguna carpeta en `<forward_folder>/` con `tasks.md`/`actions.md`/`to-do.md`) | `sin_feature` |
| `advisor.tracks.service = true`, feature disponible sin activa (hay carpetas con tasks en `<forward_folder>/`, pero `.encorelab/active-requirements.json` está ausente o es inválido) | `sin_size` |
| feature activa con tasks, `P/<feature>/size.json` ausente o inválido (campo mínimo: `complexity_class`) | `sin_size` |
| size ok, `P/<feature>/estimate.json` ausente o inválido | `sin_estimate` |
| nada pendiente | `concluido` |

Orden de verificación: advisor, profile, product (si la vía es producto), luego la cadena de servicio (si la vía es servicio). La primera etapa pendiente en ese orden es la etapa actual. Si `tracks.product = false`, salta la fila de product; si `tracks.service = false`, salta las filas de feature, size y estimate.

### Chequeo de vigencia (aviso, nunca bloqueo)

Compara los campos `created_at` (ISO 8601 UTC) de los artefactos existentes:

1. Si `P/product/product.json` existe y `profile.created_at` o `advisor.created_at` es más reciente que `product.created_at`, agrega la línea: "`product.json` es más antiguo que el profile/advisor, considera recalcular"
2. Si `P/<feature>/estimate.json` existe y `profile.created_at` o `advisor.created_at` es más reciente que `estimate.created_at`, agrega la línea: "`estimate.json` es más antiguo que el profile/advisor, considera recalcular"
3. Si algún `created_at` falta o no se parsea, salta la comparación en silencio. El aviso nunca cambia la etapa detectada

## Matriz de enrutamiento

| Etapa | Sugerencia |
|---|---|
| `sin_advisor` | `/encore-pricing-advisor` |
| `sin_profile` | `/encore-pricing-profile` |
| `sin_product` | `/encore-pricing-product` |
| `sin_feature` | `/encore-forward` (requirements, plan, to-do) antes del size; explica que el size lee la planificación de la feature, no el código |
| `sin_size` | `/encore-pricing-size` (sin feature activa, el size presenta el menú de las features planificadas) |
| `sin_estimate` | `/encore-pricing-estimate` |
| `concluido` | resumen con las rutas de los artefactos; ofrece recalcular advisor, profile o product, o fijar precio a otra feature (activar otra feature mediante `/encore-forward`) |

`/encore-pricing-research` nunca es el siguiente paso obligatorio: lo llaman el profile (modo investigar) y el product, o el usuario directamente cuando quiera una referencia de mercado suelta. Menciónalo solo en la lista de agentes y en la línea final que permite escribir otra skill.

## Presentación al usuario

Usa exactamente este formato (sustituyendo los placeholders por valores reales):

> Hola, `<user_name>`. Pipeline de precios de EncoreLab:
>
> ```
> advisor → profile → product (producto)  |  size → estimate (servicio, por feature)
>                     research entra cuando prefieres investigar en vez de informar
> ```
>
> Estado actual: **`<estado descriptivo>`**
> `<líneas adicionales según el caso>`
>
> Próximo paso sugerido: **`/encore-pricing-<próximo>`**
> Por qué: `<motivo corto basado en el estado detectado>`
>
> Escribe **CONTINUAR** para iniciar `/encore-pricing-<próximo>`. Si prefieres otra skill, escribe el nombre directamente (por ejemplo, `/encore-pricing-research`).

Reglas de sustitución:

- `<estado descriptivo>` es una frase corta, no el nombre interno de la etapa (por ejemplo, "aún no se decidió ningún modelo de venta" en vez de `sin_advisor`)
- En la etapa `sin_feature`, `/encore-pricing-<próximo>` pasa a ser `/encore-forward` en las dos líneas (sugerencia y CONTINUAR)
- En la etapa `concluido`, la línea "Próximo paso sugerido" pasa a ser "Próximo paso sugerido: **ninguno obligatorio**", seguida de las opciones numeradas descritas abajo, y la línea final pasa a ser "Escribe el número de la opción, o el nombre de la skill directamente (por ejemplo, `/encore-pricing-research`)." En esa etapa la línea de CONTINUAR de la "Salida final" NO se imprime: la línea de opciones es el cierre
- La línea "Escribe **CONTINUAR**..." del formato anterior ya es la salida final: no la repitas

### Líneas adicionales por estado

Una frase por línea, además de las líneas de vigencia cuando correspondan:

- **`sin_advisor`:** lista los 7 agentes del equipo, una línea por agente:
  - `encore-pricing`: puerta de entrada, muestra dónde estás y enruta (esta skill)
  - `encore-pricing-advisor`: entrevista de seis preguntas para decidir cómo vender (servicio a medida, licencia perpetua, alquiler, suscripción, tienda de apps)
  - `encore-pricing-profile`: registra cómo cobras (tarifa por hora, markup, régimen); en el modo investigar usa el research para la tarifa por hora
  - `encore-pricing-research`: el único que va a la web; trae un rango de precios con fuente y fecha para tarifa por hora, productos parecidos y comisión de tienda
  - `encore-pricing-product`: calculadora de punto de equilibrio; dice cuántos pagadores exige cada precio
  - `encore-pricing-size`: mide el tamaño de la feature activa según la planificación del forward
  - `encore-pricing-estimate`: tres escenarios de precio para la feature, nunca un solo número
  
  Después agrega: "Si nunca has fijado precio a un software, sigue el orden sugerido; el advisor explica las opciones de venta antes de cualquier número."
- **`sin_profile`:** di "`advisor.json` grabado con los modelos `<selected_models>`; falta el perfil de cobro (tarifa por hora, markup y régimen), que usan size, estimate y product."
- **`sin_product`:** di "El advisor marcó la vía de producto (`<modelos elegidos sin servicio_sob_medida>`); falta calcular cuántos pagadores exige cada precio de la escalera."
- **`sin_feature`:** di "La vía de servicio fija precio a una feature por vez y el size lee su planificación (requirements, plan y tasks en `<forward_folder>/`), no el código. No hay una feature activa con tasks: ejecuta `/encore-forward` hasta el to-do y vuelve aquí."
- **`sin_size`:** di "La feature activa `<feature>` tiene tasks; falta medir el tamaño en `_encore_sdd/_pricing/<feature>/size.json`."
- **`sin_estimate`:** di "`size.json` de `<feature>` listo (clase `<complexity_class>`); faltan los tres escenarios de precio."
- **`concluido`:** lista las rutas absolutas de los artefactos existentes (advisor, profile, product si lo hay, size y estimate de la feature activa si los hay) y las opciones numeradas:
  1. Recalcular el modelo de venta: `/encore-pricing-advisor`
  2. Recalcular el perfil de cobro: `/encore-pricing-profile`
  3. Recalcular el punto de equilibrio del producto: `/encore-pricing-product` (solo si `tracks.product = true`)
  4. Fijar precio a otra feature: actívala mediante `/encore-forward` y vuelve a `/encore-pricing` (solo si `tracks.service = true`)

Si el usuario llegó con una pregunta en lenguaje natural (por ejemplo, "¿cuánto cobrar por esto?"), no intentes responder con un número: explica en una línea que la respuesta viene de los agentes del pipeline y sigue el enrutamiento normal.

## Al recibir CONTINUAR

1. Lee íntegra `encore-pricing-<próximo>/SKILL.md` (carpeta hermana, en el mismo directorio de skills) y ejecuta las instrucciones en el contexto actual
2. En la etapa `sin_feature`, lee `encore-forward/SKILL.md` (carpeta hermana, en el mismo directorio de skills) y ejecuta las instrucciones en el contexto actual. Las reglas de no escritura de abajo valen para esta skill, no para el forward ejecutado a pedido del usuario: el forward graba en `.encorelab/` y en `<forward_folder>/` según su propio SKILL.md
3. En la etapa `concluido`, lee el `SKILL.md` de la skill correspondiente al número elegido por el usuario, con la misma regla
4. Si el usuario escribió el nombre de otra skill del equipo (por ejemplo, `/encore-pricing-research`), lee el `SKILL.md` de esa skill (carpeta hermana) y ejecútalo en el contexto actual
5. Cuando la skill ejecutada inline termine con su propio "Escribe **CONTINUAR**" y el usuario responda CONTINUAR de nuevo, NO vuelvas a ejecutar la skill anterior: rehaz la detección de etapa desde cero (los artefactos cambiaron) y enruta según el nuevo resultado, presentando de nuevo el formato fijo. Repite hasta la etapa `concluido`
6. Nunca ejecutes automáticamente sin el CONTINUAR o sin el nombre de la skill escrito por el usuario (paso a paso; en piloto automático, ver *En piloto automático*)
7. Nunca invoques a otro agente por el nombre como herramienta: el alcance es siempre leer el `SKILL.md` de la carpeta hermana y seguir las instrucciones

## Regla de no escritura

`/encore-pricing` NO escribe nada: ni en `_pricing/`, ni en `.encorelab/`, ni en `.gitignore`. No crea carpetas, no crea `.gitkeep`, no actualiza `state.json`, no renombra `.bak`. Toda grabación es de la skill siguiente. Tú solo lees y enrutas.

## En piloto automático

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí se detiene al terminar lo que le pidieron. En
paso a paso pregunte solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*); lo demás
decídalo, regístrelo y siga.

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no pregunte, no pida
insumos y no espere confirmación: decida con el criterio de `encorelab/references/piloto-automatico.md`, regístrelo
con `encorelab decide add --agent encore-pricing` y siga. En este orquestador eso significa encadenar las etapas sin
CONTINUAR:

- **Siguiente skill:** la que da la detección de etapa. Lea su `SKILL.md` y ejecútela; al terminar, rehaga la
  detección y siga, hasta `concluido` o hasta el *Fin de la cadena* de abajo. Cada etapa cerrada es una línea de
  bitácora (`encorelab state checkpoint encore-pricing progress=…`). El orden lo fijan los artefactos: no hay
  decisión que registrar.
- **Feature para el size sin feature activa:** la más reciente de `<forward_folder>/` con `tasks.md`, `actions.md` o
  `to-do.md`. Impacto `medio`.
- **Etapa `sin_feature`:** no se abre un forward por cuenta propia. La vía de servicio queda anotada como pendiente
  (falta una feature planificada hasta el to-do). La vía de producto, si el advisor la marcó, ya se calculó antes:
  el orden de verificación pone product antes de la cadena de servicio. Impacto `medio`.
- **Fin de la cadena:** ninguna etapa se ejecuta dos veces en un mismo ciclo. Una etapa que termina sin grabar su
  artefacto (el perfil sin referencia de mercado, `sin_feature`) no se repite, aunque la detección la devuelva otra
  vez. Se sigue con la siguiente etapa del orden de verificación que no necesite ese artefacto y cuya vía marcó el
  advisor (sin profile, solo el size; sin product, la cadena de servicio). Si no queda ninguna, handoff `partial`
  con lo pendiente en `open_questions`, y fin.
- **Etapa `concluido`:** ninguna opción numerada se elige sola. Informe con las rutas y los avisos de vigencia, y fin.
- **No cambia:** esta skill sigue sin escribir artefactos (la bitácora y las decisiones las escribe el kernel) y nunca
  responde con un precio propio. Es dinero: entre dos supuestos, el conservador, y una cifra que solo la persona
  conoce (tarifa por hora, markup, régimen) queda como supuesto 🟡 para revisar, nunca como dato.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto.**
Los agentes de pricing escriben SOLO en `<output_folder>/_pricing/`. Esta skill en particular ni siquiera ahí escribe, solo lee.

## Salida final

Fuera de la etapa `concluido`, termina SIEMPRE con la línea del formato fijo (una única vez):

> Escribe **CONTINUAR** para proseguir según la sugerencia anterior.

En la etapa `concluido`, la línea de opciones numeradas es el cierre.

En paso a paso NUNCA ejecutes la siguiente skill automáticamente, deja la decisión al usuario. En piloto automático esta salida no se imprime: vale la sección *En piloto automático*.
