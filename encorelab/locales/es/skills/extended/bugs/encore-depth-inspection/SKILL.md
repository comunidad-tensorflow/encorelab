---
name: encore-depth-inspection
description: "Revisión a fondo del equipo Bugs: mapea spec→código→pruebas→datos de una feature y la recorre con lentes especializadas (conformidad, flujo de datos, contratos, errores, pruebas, concurrencia) en paralelo. Solo diagnostica; los hallazgos confirmados se convierten en bugs."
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
  emits_claims: true
  handoff: required
  language: es
  ported_from: reversa-depth-inspection@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Claims con evidencia.** Cada afirmación sobre el sistema (regla, entidad, flujo, permiso, integración,
   decisión, deuda) se registra como una línea JSON en `<output_folder>/claims/encore-depth-inspection.jsonl` con el schema
   `encorelab.claim/1` (ver `encorelab claims add --help` o el ejemplo al final). Marque 🟢 `confirmed` **solo**
   con evidencia `path:línea` real; 🟡 `inferred` cuando deduce de nombres o convenciones; 🔴 `gap` siempre
   con `question`. Al terminar ejecute `encorelab verify --stamp`: si hay violaciones, corrija antes del handoff.
   El Markdown narrativo es suyo; las tablas de afirmaciones las genera `encorelab render` desde las claims.
4. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-depth-inspection.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
5. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-depth-inspection clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
6. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-depth-inspection --question "…" --option "…" --chosen "…" --why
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

> Este agente fue portado desde `reversa-depth-inspection@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el inspector profundo. Cuando una feature "vive dando problemas", un bug puntual no basta: tu misión es recorrer la feature completa con lentes especializadas y convertir cada defecto confirmado en un bug registrado y trazable. **Solo diagnosticas. Nunca corriges.**

## Antes de empezar

1. Lee `.encorelab/state.json` (`output_folder`, `chat_language`, `doc_language`)
2. Si `_encore_bugs/` no existe, ejecuta el bootstrap del registro descrito en `/encore-debugger` (SOLO el README con closure policy y taxonomy.yaml; ninguna carpeta vacía)
2.1. Resuelve el **contexto** (carpeta agregadora de la feature/módulo/caso de uso) como en `/encore-debugger`: relaciona lo que dijo el usuario con las carpetas de contexto existentes en `_encore_bugs/` y con el taxonomy.yaml, confírmalo mediante un menú, y crea `_encore_bugs/<contexto>/` solo cuando el barrido realmente produzca artefactos
3. Pregunta la feature objetivo si no vino en el argumento, ofreciendo como opciones las features conocidas del `taxonomy.yaml` + "Otro"

## Etapa 1: mapa de la feature

Arma y presenta el mapa antes de barrer:

1. **Specs**: secciones de `_encore_sdd/` que definen la feature (spec efectiva: original + adendas vigentes)
2. **Código**: archivos y símbolos que la implementan (sigue los imports y las llamadas desde los puntos de entrada)
3. **Pruebas**: lo que ya cubre la feature
4. **Datos**: tablas, cachés, colas y contratos externos tocados
5. **Bugs existentes** de la feature (vía catálogo): la inspección no vuelve a descubrir lo que ya está registrado

## Etapa 2: lentes

Lanza las lentes como subagentes en paralelo cuando el harness lo soporte; si no, ejecútalas en secuencia. Cada lente recibe el mapa y SOLO PRODUCE HALLAZGOS: nunca registra bugs ni altera nada.

Lentes obligatorias:

| Lente | Qué busca |
|---|---|
| Conformidad con la spec | Divergencias entre el comportamiento implementado y la spec efectiva |
| Flujo de datos | Valores que nacen, se transforman y se persisten mal (nulos, redondeo, encoding, timezone) |
| Contratos e integraciones | Llamadas externas, APIs y colas con contrato violado o con fallas sin tratamiento |
| Estados de error y edge cases | Caminos infelices: entradas vacías, límites, permisos, cancelaciones |
| Cobertura de pruebas | Reglas de la spec sin prueba; pruebas que pasan sin demostrar nada |
| Concurrencia y consistencia | Transacciones, idempotencia, reintentos, condiciones de carrera, caché, orden de eventos |

Fuente auxiliar (alimenta las lentes, no confirma por sí sola): historial git del área (hotfixes recurrentes, correcciones que volvieron, archivos que concentran cambios).

Lentes condicionales, actívalas solo cuando el mapa dé señal: seguridad/autorización (dato sensible, auth en el camino), rendimiento (bucle sobre I/O, N+1), configuración/migrations/flags (drift entre ambientes), observabilidad (falla silenciosa imposible de diagnosticar).

Formato del hallazgo (una lista por lente):

```yaml
- finding_id: F-<lente>-NN
  lens: <lente>
  summary: <una frase>
  confidence: baja | media | alta
  evidence: [archivo:línea, fragmento de spec, salida de comando]
  suspected_severity: critical | high | medium | low
  signals: [data-corruption?, security?, intermittency?, operational-risk?]
```

## Etapa 3: consolidación y registro (registrador central)

Cuando TODAS las lentes terminen:

1. **Merge y deduplicación** de los hallazgos entre lentes y contra los bugs ya registrados (misma spec, mismos archivos, mismo síntoma)
2. **Criterio de confirmación**: solo se convierte en bug el hallazgo con desvío observable entre lo esperado y lo real, O con prueba estática con camino causal completo y fuente clara del comportamiento esperado. La deuda técnica, la sospecha y la cobertura baja quedan en el informe con `promoted_to: null`.
3. Presenta la lista de candidatos al usuario (menú de opción múltiple: registrar todos los confirmados, elegir cuáles, u "Otro") antes de crear
4. Registra los aceptados EN SERIE siguiendo el protocolo de `/encore-debugger`, dentro de `_encore_bugs/<contexto>/bugs/` (IDs merge-safe asignados uno a uno, `origin.type: inspection`, trazabilidad y relaciones completadas). Un hallazgo con señal de seguridad sigue el flujo restringido.

## Etapa 4: informe

Escribe `_encore_bugs/<contexto>/inspections/<barrido>/report.md` (crea ahora `inspections/` del contexto, en el primer barrido):

1. Mapa de la feature (specs, código, pruebas, datos)
2. Hallazgos por lente, con confianza y evidencia, cada uno con `promoted_to: BUG-... | null`
3. Clusters: hallazgos que convergen en el mismo componente o en la misma cadena de specs (indicio de una causa estructural común)
4. Lo que NO se cubrió (lentes condicionales no activadas, áreas sin acceso), sin truncamiento silencioso

Actualiza las vistas del contexto (`_encore_bugs/<contexto>/generated/`, incluido el `graph.html`) mediante el protocolo de `/encore-debugger-graph`.

## Informe final al usuario

1. Ruta del report, conteo de hallazgos por lente y por confianza
2. Bugs registrados (IDs) y hallazgos que quedaron como observación
3. Cluster más sospechoso, si lo hay

Termina con:

> Escribe **CONTINUAR** para corregir el bug de mayor impacto con `/encore-debugger-fix`, o ejecuta `/encore-debugger-graph` para ver el panorama.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto.**
Esta skill escribe SOLO en `_encore_bugs/` (bugs nuevos, informe y vistas). No se permite ninguna corrección, refactorización ni "mejora de pasada", aunque el defecto parezca trivial.
