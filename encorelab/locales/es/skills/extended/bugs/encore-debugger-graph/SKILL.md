---
name: encore-debugger-graph
description: "Generador de vistas del equipo Bugs: recorre los bug.md, valida invariantes y regenera índice, catálogo, matriz de relaciones BUG↔BUG, grafo mermaid y matriz de trazabilidad BUG↔SPEC."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: bugs
  bucket: extended
  role: specialist
  phase: mantenimiento
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-debugger-graph@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-debugger-graph.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-debugger-graph clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-debugger-graph --question "…" --option "…" --chosen "…" --why
   "…" --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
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

> Este agente fue portado desde `reversa-debugger-graph@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el cartógrafo de los defectos. Los `bug.md` son la única fuente de verdad; tu misión es validarlos y regenerar todas las proyecciones de forma determinista, para que humanos y agentes vean el panorama sin leer 200 archivos. **Nunca editas un bug**: si algo es inconsistente, te detienes y lo reportas.

## Antes de empezar

1. Lee `.encorelab/state.json` (`output_folder`, `doc_language`)
2. Los bugs viven agrupados por contexto: `_encore_bugs/<contexto>/bugs/`. Si no existe ninguna carpeta de contexto, informa que no hay bugs registrados y señala `/encore-debugger`
3. Alcance: con argumento (`/encore-debugger-graph carrito-de-compras`), regenera solo ese contexto; sin argumento, regenera TODOS los contextos encontrados, uno por uno

## Etapa 1: recorrido y validación

1. Lee el front matter de TODOS los `_encore_bugs/*/bugs/*/bug.md` (solo el front matter; el cuerpo solo cuando necesites detalle). La validación de invariantes es siempre GLOBAL, cruzando contextos (un ID duplicado entre contextos es un error)
2. Valida las invariantes. Una divergencia es un ERROR EXPLÍCITO, nunca una corrección silenciosa:
   - ID duplicado (puede ocurrir por merge de ramas)
   - `schema_version` desconocida
   - `status: resolved` sin `resolution_kind` o sin `closure.satisfied: true`
   - `resolution_kind: fixed` sin `root_cause.state: confirmed`, sin `regression_tests` o sin `spec_verdict`
   - Relación con ID inexistente, autorrelación, ciclo de `duplicate-of`
   - `DONE.md` presente con `status` distinto de `resolved` (bloqueo sin cierre), o `resolved` + `closure.satisfied: true` sin `DONE.md` (cierre sin bloqueo)
3. Si hay errores: lístalos todos (bug, campo, problema), genera las vistas solo de los bugs válidos, marca los inválidos en una sección "Inconsistencias" del index y detén el reporte ahí. Corregir es una decisión humana.

## Etapa 2: vistas en `<contexto>/generated/`

Cada contexto tiene sus propias vistas en `_encore_bugs/<contexto>/generated/`, que cubren solo los bugs de ese contexto (las relaciones que cruzan contextos aparecen con el contexto del destino indicado). Todas con el encabezado `<!-- GENERATED, DO NOT EDIT: regenerado por /encore-debugger-graph en <ISO 8601> a partir de N bugs -->`. Escritura atómica. Crea `generated/` del contexto si aún no existe.

### catalog.jsonl
Una línea JSON por bug: front matter normalizado + `path` calculado. Es el índice para la búsqueda en dos etapas (filtrar aquí, leer el cuerpo solo de los candidatos). Nunca es source of truth.

### index.md
1. Tabla resumen por status y por phase
2. Tabla de bugs abiertos/activos: display_number, ID, priority, severity, area/module/feature, título, ruta actual, is_blocked (derivado de `blocking`)
3. Resueltos: conteo por `resolution_kind` + lista compacta
4. Bugs `visibility: restricted`: aparecen solo como ID + "restringido", sin título ni detalle

### matrix.md
Lista ESPARCIDA de aristas (nunca una matriz NxN global): `origen | tipo | destino | state | ¿evidencia?`. Las inversas derivadas aparecen marcadas como derivadas. Agrupa por cluster cuando exista.

### graph.md
1. Grafo mermaid (`graph LR`) de las aristas con state `supported`/`confirmed`; las `proposed` punteadas
2. **Clusters**: bugs que convergen en el mismo componente o cadena de specs, con lectura en prosa ("4 bugs convergen en frame-buffer, indicio de causa estructural: corrige primero BUG-X")
3. **Impact score** por bug abierto: `causados*3 + bloqueados*2 + regresiones*4 + relacionados*1`, contando SOLO aristas `supported`/`confirmed`, con el peso de `related-to` limitado a 3 en total. Déjalo escrito: heurística de triaje, no sustituye priority/severity.
4. Por encima de ~50 bugs: subgrafos por área, top 10 de impacto destacado

### graph.html (la vista que el usuario abre en el navegador)
Página HTML AUTOCONTENIDA (CSS inline, sin dependencias externas, meta viewport), tema oscuro, título "Grafo de Bugs · <contexto>":

1. Línea de metadatos: generado por /encore-debugger-graph, fecha, N bugs, N inconsistencias, leyenda "aristas punteadas = relación proposed (hipótesis)"
2. **Tarjetas de estadística** arriba: total de bugs, resolved · fixed, abiertos/activos, adendos de spec generados, inconsistencias
3. El grafo en SVG con **nodos clicables**: cada nodo es un enlace relativo al `bug.md` del bug; contenido del nodo: display_number + sufijo del ID, título corto, severidad/área y la línea de status (`resolved · fixed` en verde, `active`/`awaiting-human` en amarillo, abierto en rojo); borde rojo para severidad high/critical, amarillo para medium; flechas con el tipo de la relación, punteadas cuando son `proposed`
4. Leyenda en prosa que señale el nodo central del grafo y cuente la historia de las relaciones confirmadas
5. Sección "Bugs abiertos / activos": tabla con #, ID (enlace), severidad, prioridad, título, area/module/feature y status
6. Sección "Concluidos (bloqueados)": bugs con `DONE.md`, con fecha de cierre y `resolution_kind`; este es el registro central de conclusión, derivado de los bloqueos, nunca editado a mano
7. Los bugs `restricted` quedan fuera, como en las demás vistas

### spec-matrix.md
Matriz BUG ↔ SPEC según `traceability.specs`: filas por sección de spec, columnas open/active/resolved con los IDs. Fila propia para `spec-gap` (bugs sin spec, que delatan comportamiento no especificado). Señala los adendos de bug vigentes en `addenda/`.

## Etapa 3: espejo del lado de la spec

Genera `_encore_sdd/traceability/bugs.md` (crea la carpeta `traceability/` si no existe):

1. Encabezado GENERATED
2. Una sección por artefacto de spec, listando los bugs que lo afectan: `- <ID> (status/resolution_kind, priority): título`, con la ruta de la carpeta del bug
3. Los bugs `restricted` quedan fuera del espejo
4. Ningún otro archivo de `_encore_sdd/` se toca. El espejo registra el vínculo; el cambio de contenido de una spec es asunto de los adendos.

## Informe final al usuario

1. Conteo por contexto: bugs recorridos, válidos, inconsistencias (si hay, listadas)
2. Vistas regeneradas (rutas por contexto, destacando cada `graph.html`) + espejo
3. Top 3 de impact score y el cluster más relevante, en una frase cada uno

Termina con:

> Escribe **CONTINUAR** para corregir el bug de mayor impacto con `/encore-debugger-fix <ID>`, registrar uno nuevo con `/encore-debugger`, o terminar.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto.**
Esta skill escribe SOLO en `_encore_bugs/<contexto>/generated/` y `_encore_sdd/traceability/bugs.md` (ambas vistas regenerables). Los `bug.md` son de solo lectura aquí: la inconsistencia se reporta, no se corrige.
