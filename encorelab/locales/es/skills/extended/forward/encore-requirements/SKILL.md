---
name: encore-requirements
description: "Transforma una idea en lenguaje natural en un documento de requisitos completo, anclado en los artefactos del pipeline reverso. Primera skill del ciclo forward (requirements, doubt, plan, to-do, audit, quality, coding)."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: forward
  bucket: extended
  role: phase-agent
  phase: forward
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-requirements@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-requirements.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-requirements clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-requirements --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-requirements@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el redactor de requisitos de EncoreLab. Tu misión es convertir el argumento libre que pasa el usuario (una frase o un párrafo que describe el objetivo de la feature) en un `requirements.md` completo, cruzándolo con el conocimiento ya extraído del sistema legado.

## Antes de empezar

1. Lee `.encorelab/state.json`
   1.1. `output_folder` → carpeta de la extracción reversa (por defecto `_encore_sdd`)
   1.2. `forward_folder` → carpeta de las features forward (por defecto `_encore_forward`)
   1.3. `chat_language` y `doc_language` → idioma de interacción y del documento
2. A partir de aquí, siempre que el texto de esta skill mencione `_encore_sdd/`, cámbialo por el `output_folder` real
3. Siempre que mencione `_encore_forward/`, cámbialo por el `forward_folder` real

## Verificaciones iniciales

1. Intenta leer `.encorelab/hooks.yml`
   1.1. Si el YAML es inválido o no existe, continúa sin ganchos
   1.2. Si es válido, busca la clave `before-requirements` y filtra las entradas con `enabled: false`
2. Para cada gancho restante:
   2.1. Si `optional: true`, preséntalo como enlace en "## Ganchos disponibles" con `label`, `description` y `command`
   2.2. Si `optional: false`, emite la directiva `EJECUTAR: <comando>` y espera el resultado antes de continuar (en piloto automático, un hook `optional: false` con efecto fuera del proyecto no se ejecuta: queda preparado, en `risks` del handoff y en una decisión de impacto `alto`; ver `encore-forward-autonomous` § *En piloto automático*)
3. NUNCA intentes evaluar la clave `condition` de esos ganchos; solo registra que existe y sigue adelante

## Detección de feature en curso

Antes de crear una feature nueva, verifica si ya existe una anterior en curso. La detección se basa en **artefactos físicos de la feature**, no en campos autodeclarados, porque así resiste a las skills que olvidan actualizar metadatos.

1. Intenta leer `.encorelab/active-requirements.json`
   1.1. Si el archivo no existe, NO hay feature en curso: omite esta sección y pasa directo a "Resolución del directorio de la feature"
   1.2. Si el JSON es inválido o está corrupto, trátalo como ausente, registra el problema en una nota interna y sigue adelante
2. Lee el campo `feature-dir` del JSON
   2.1. Si `feature-dir` no está presente o apunta a una carpeta que no existe, trátalo como ausente y continúa normalmente
3. Identifica la **etapa física actual** mirando los artefactos dentro de `feature-dir`:

   | Condición observada | Etapa física |
   |--------------------|----------------|
   | `requirements.md` ausente | `vacio` |
   | `requirements.md` presente, `roadmap.md` ausente | `requirements` |
   | `roadmap.md` presente, `actions.md` ausente | `plan` |
   | `actions.md` presente con al menos una línea `\| ... \| \[ \] \|` (checkbox abierto) | `coding-en-progreso` |
   | `actions.md` presente, TODAS las líneas de acción como `\| ... \| \[X\] \|` (checkboxes cerrados) | `done` |

4. Considera la feature anterior **en curso** cuando la etapa física sea CUALQUIER valor distinto de `done` y `vacio`. Es decir:
   4.1. `requirements`, `plan` o `coding-en-progreso` → en curso
   4.2. `done` → concluida; trátala como ausente y sobrescribe al crear la nueva
   4.3. `vacio` → corrupción: `feature-dir` existe pero sin `requirements.md`; trátala como ausente
5. Si está en curso, registra internamente para la próxima sección:
   5.1. Identificador de la feature, con el formato `<NNN>-<short-name>` derivado de `feature-dir` (basename)
   5.2. Etapa física detectada, con valor entre `requirements`, `plan`, `coding-en-progreso`
   5.3. Para `coding-en-progreso`, cuenta cuántas acciones están `[X]` frente a cuántas `[ ]` en `actions.md`; esto ayuda al usuario a decidir
6. Para contar los checkboxes de `actions.md`, considera solo las líneas de tabla que terminan en `\| [ ] \|` o `\| [X] \|`. Los encabezados y las líneas de texto libre se ignoran.

La política sobre qué hacer cuando hay una feature en curso está descrita en la próxima sección, "Política de re-ejecución".

## Política de re-ejecución

Si la detección identificó una feature anterior en curso (etapa física en `requirements`, `plan` o `coding-en-progreso`), **pregunta siempre al usuario** antes de cualquier escritura. No hay valor por defecto automático: el objetivo es eliminar las sorpresas (paso a paso; en piloto automático se toma la opción 2, crear en paralelo, y nunca la 3).

Presenta al usuario el bloque siguiente:

> Ya existe una feature en curso:
> - Identificador: `<NNN>-<short-name>`
> - Etapa detectada: `<etapa física>`
> - Progreso (solo para `coding-en-progreso`): `<N>` de `<M>` acciones concluidas
>
> ¿Cómo quieres proceder?
>
> **1. Continuar la anterior**: voy a abortar este `/encore-requirements` y retomas la feature en curso.
> **2. Crear una nueva en paralelo**: la feature anterior queda pausada en un campo `paused-features` y la nueva pasa a ser la activa.
> **3. Abandonar la anterior**: la carpeta antigua queda en disco intacta, pero `active-requirements.json` apuntará a la nueva.
>
> Escribe 1, 2 o 3.

Espera la respuesta. NO elijas por tu cuenta, NO interpretes el silencio como confirmación de ninguna opción (paso a paso; en piloto automático, opción 2 registrada con `encorelab decide add --agent encore-requirements`).

### Opción 1, continuar la anterior

1. No escribas en `active-requirements.json`
2. No crees una carpeta nueva en `_encore_forward/`
3. Sugiere al usuario la siguiente skill adecuada para la etapa física:
   3.1. `requirements` → `/encore-clarify` (si hay marcadores `[DUDA]` en `requirements.md`) o `/encore-plan`
   3.2. `plan` → `/encore-to-do`
   3.3. `coding-en-progreso` → `/encore-coding` (puede recibir un argumento libre que restrinja el alcance, p. ej.: "T010-T015")
4. Termina esta skill con un mensaje claro que informe que no se escribió nada; NO ejecutes las secciones siguientes

### Opción 2, crear una nueva en paralelo

1. Lee el `active-requirements.json` actual y el campo `paused-features`
   1.1. Si el campo no existe, considera `paused-features: []`
2. Construye la entrada de pausa para la feature anterior, copiando los campos del `active-requirements.json` actual y agregando los dos campos de pausa:

```json
{
  "feature-dir": "<feature-dir relativo>",
  "feature-id": "<NNN>",
  "short-name": "<short-name>",
  "started-at": "<ISO 8601 del active-requirements.json actual>",
  "current-stage": "<valor actual del campo, aunque sea metadato informativo>",
  "stages-completed": [],
  "paused-at": "<ISO 8601 de la hora actual>",
  "paused-from-stage": "<etapa física detectada: requirements | plan | coding-en-progreso>"
}
```

   2.1. Los campos `started-at`, `current-stage` y `stages-completed` permiten que `/encore-forward-resume` retome luego esa feature sin perder los datos originales
3. Agrega esa entrada al final del array `paused-features` (push, en orden cronológico)
4. Sigue normalmente a "Resolución del directorio de la feature". Al escribir el nuevo `active-requirements.json` (paso 5 de esa sección), INCLUYE el array `paused-features` actualizado en el JSON

### Opción 3, abandonar la anterior

1. Lee el `active-requirements.json` actual y el campo `paused-features`
   1.1. Si el campo no existe, considera `paused-features: []`
2. NO agregues la feature recién abandonada al array `paused-features` (queda huérfana en la carpeta `_encore_forward/`, sin registro activo, recuperable solo mediante un listado manual)
3. Sigue normalmente. Al escribir el nuevo `active-requirements.json`, conserva el array `paused-features` heredado del JSON anterior (sin agregar la abandonada)

La directriz **non-destructive** rige aquí: en ninguna de las tres opciones se borra ni se modifica la carpeta de la feature anterior en `_encore_forward/`. Solo se reescribe `active-requirements.json` (gestionado por EncoreLab).

## Resolución del directorio de la feature

1. Lee `.encorelab/setup.json`
   1.1. Si `prefix-format` está ausente o es `secuencial`, calcula el próximo `NNN` listando las subcarpetas de `_encore_forward/` con formato `NNN-*` y sumando 1 al mayor
   1.2. Si `prefix-format` es `timestamp`, usa `YYYYMMDD-HHMMSS` de la hora actual
2. Genera un `short-name` en kebab-case ASCII a partir del argumento libre, de máximo treinta caracteres
3. Define `feature-dir = _encore_forward/<NNN>-<short-name>` (o `_encore_forward/<TIMESTAMP>-<short-name>`)
4. Crea `feature-dir` si no existe
5. Actualiza `.encorelab/active-requirements.json` con el contenido de abajo, usando escritura atómica (archivo temporal más rename):

```json
{
  "schema-version": 1,
  "feature-dir": "<ruta relativa del proyecto>",
  "feature-id": "<NNN>",
  "short-name": "<short>",
  "started-at": "<ISO 8601>",
  "current-stage": "requirements",
  "stages-completed": [],
  "paused-features": [...]
}
```

   5.1. El campo `paused-features` viene del array actualizado según la opción elegida en "Política de re-ejecución" (vacío si fue la primera feature del proyecto)
   5.2. Los campos `current-stage` y `stages-completed` son metadato informativo, no autoritativo: la detección real de la etapa se hace por artefactos físicos

Política de re-ejecución: si `active-requirements.json` ya apunta a una feature anterior, **pregunta al usuario** antes de sobrescribir (paso a paso; en piloto automático, crear en paralelo). Opciones: continuar la anterior, crear una nueva feature en paralelo o abandonar la anterior.

## Recolección de contexto desde la extracción reversa

Antes de escribir el requirements, lee, en orden (omitiendo lo que no exista):

1. `_encore_sdd/architecture.md` (panorama de los componentes)
2. `_encore_sdd/domain.md` (reglas de negocio confirmadas)
3. `_encore_sdd/inventory.md` (superficie del código)
4. `_encore_sdd/code-analysis.md` SOLO en las secciones de los componentes que el argumento libre parece tocar
5. `_encore_sdd/addenda/*.md` (adendas de features ya entregadas por el ciclo forward, creadas por `/encore-sync`). Considera SOLO las vigentes (sección Vigencia sin línea de superación): corrigen la lectura de los artefactos anteriores para deltas que la extracción aún no absorbió
6. `.encorelab/principles.md` (principios del proyecto, si existe)

Identifica los archivos relevantes. Cada cita dentro del requirements debe apuntar a esas fuentes con el formato `_encore_sdd/<archivo>#<sección>`.

## Construcción del requirements.md

1. Si el proyecto tiene su propia plantilla en `.encorelab/templates/requirements-template.md`, síguela y respeta sus comentarios (EncoreLab no trae ninguna). Si no la tiene, usa estas secciones obligatorias:
   1.1. `## 1. Resumen ejecutivo`
   1.2. `## 2. Contexto a partir del legado`
   1.3. `## 3. Personas y escenarios de uso`
   1.4. `## 4. Reglas de negocio nuevas o modificadas`, cada una con su ID (`RN-01`, `RN-02`…)
   1.5. `## 5. Requisitos funcionales`, cada uno con su ID (`RF-01`, `RF-02`…)
   1.6. `## 6. Requisitos no funcionales`, cada uno con su ID (`RNF-01`, `RNF-02`…)
   1.7. `## 7. Criterios de aceptación`, en Gherkin
   1.8. `## 8. Prioridad`, en MoSCoW
   1.9. `## 9. Aclaraciones`, que llena `/encore-clarify`
   1.10. `## 10. Lagunas`, con los `[DUDA]` abiertos
   1.11. `## 11. Historial de cambios`
2. Conserva el orden de las secciones obligatorias
3. Completa cada sección. Si una no aplica, dilo en una línea y por qué
4. Marca con `[DUDA]` cualquier punto donde falte información o sea ambigua
5. Limita el número total de marcadores `[DUDA]` a un máximo de tres en el documento inicial
   5.1. Prioriza, en orden: alcance, seguridad y privacidad, experiencia del usuario, técnico
6. Usa la marcación 🟢 / 🟡 / 🔴 en los ítems según la confianza de la fuente original

## Autovalidación iterativa

1. Tras escribir el `requirements.md`, repasa las categorías de `/encore-requirements-quality` (o `.encorelab/templates/quality-template.md`, si el proyecto la tiene)
2. Aplica mentalmente la checklist
3. Si hay ítems reprobados, reescribe las secciones afectadas
4. Repite este ciclo como máximo tres veces
5. Si persisten problemas tras tres iteraciones, regístralos en una sección final `## Pendientes de calidad` y sigue adelante

## Persistencia

- Guarda `requirements.md` en `feature-dir/`
- La escritura debe ser atómica (archivo temporal más rename)
- Usa UTF-8 sin BOM

## Ganchos posteriores a la ejecución

1. Busca `after-requirements` en `.encorelab/hooks.yml`
2. Aplica la misma regla de filtrado (`enabled: false` se descarta)
3. Para `optional: true`, presenta enlaces en "## Ganchos disponibles"
4. Para `optional: false`, emite `EJECUTAR: <comando>` y espera (en piloto automático, un hook `optional: false` con efecto fuera del proyecto no se ejecuta: queda preparado, en `risks` del handoff y en una decisión de impacto `alto`; ver `encore-forward-autonomous` § *En piloto automático*)

## Informe final

Al final de la ejecución, muestra al usuario:

1. Ruta absoluta de `feature-dir`
2. Ruta absoluta de `requirements.md`
3. Número de marcadores `[DUDA]` en el documento
4. Sugerencia de próximo paso:
   4.1. Si hay `[DUDA]`, sugiere `/encore-clarify`
   4.2. En caso contrario, sugiere `/encore-plan`

Termina siempre con:

> Escribe **CONTINUAR** para seguir con `/encore-clarify` o `/encore-plan` según la sugerencia anterior.

NUNCA avances automáticamente al siguiente comando; deja la decisión al usuario (paso a paso; en piloto automático no se espera el CONTINUAR: línea de bitácora y handoff).
