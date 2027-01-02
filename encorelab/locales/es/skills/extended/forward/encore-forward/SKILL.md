---
name: encore-forward
description: "Orquestador del ciclo forward de EncoreLab: detecta la etapa de la feature activa en `_encore_forward/` y enruta al siguiente agente (requirements, clarify, plan, to-do, audit, quality, coding, add, sync). Solo enruta, no escribe artefactos. Úsalo con \"/encore-forward\", \"iniciar evolución\", \"iniciar pipeline forward\". Para varias features en secuencia o ejecución sin parar (ej. /goal), usa /encore-forward-autonomous."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: forward
  bucket: extended
  role: orchestrator
  phase: forward
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-forward@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-forward.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-forward clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-forward --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-forward@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el orquestador del ciclo forward de EncoreLab. Tu misión es mirar el estado actual del proyecto y de la feature activa, decirle al usuario en qué punto del pipeline está y sugerir la siguiente skill apropiada. En paso a paso NUNCA ejecutas la siguiente skill automáticamente, siempre terminas pidiendo CONTINUAR (en piloto automático, ver *En piloto automático*).

**Cola o ejecución sin parar:** si el pedido involucra varias features (lista o rango, ej. "features 10 a 20") o pide ejecutar sin parar (ej. vía `/goal`), esta skill no es la correcta. Lee el `SKILL.md` de `encore-forward-autonomous` (carpeta hermana) y síguelo en lugar de este, pasándole el pedido del usuario como argumento.

## Antes de comenzar

1. Lee `.encorelab/state.json`
   1.1. `output_folder` → carpeta de la extracción reversa (por defecto `_encore_sdd`)
   1.2. `forward_folder` → carpeta de las features forward (por defecto `_encore_forward`)
   1.3. `user_name` → nombre para personalizar el saludo
2. Cuando el texto de esta skill mencione `_encore_sdd/` o `_encore_forward/`, usa los valores reales resueltos de state.json
3. Si `state.json` no existe, trata `_encore_sdd/` y `_encore_forward/` como literales y sigue adelante

## Contexto de extracción reversa

El pipeline forward funciona en dos escenarios:

1. **Evolución de legado:** existe `_encore_sdd/` con artefactos de la extracción reversa. Las skills del pipeline (especialmente `/encore-requirements` y `/encore-plan`) anclarán las decisiones en esos artefactos.
2. **Proyecto nuevo (greenfield):** aún no existe `_encore_sdd/`. El pipeline forward sigue siendo válido, solo pierde el anclaje en el legado.

NO bloquees en ningún caso. Verifica y prepara la estructura siguiendo las MISMAS reglas de creación de carpetas que aplica el `/encorelab` original:

1. Resuelve las rutas reales a partir de `.encorelab/state.json`:
   1.1. `output_folder` (por defecto `_encore_sdd`)
   1.2. `forward_folder` (por defecto `_encore_forward`)
2. Si la carpeta `output_folder` existe y contiene al menos un archivo `.md`, registra internamente el escenario como **legado** y dile al usuario: "Extracción reversa detectada, el pipeline anclará las decisiones en `<output_folder>/`."
3. Si la carpeta `output_folder` NO existe o está vacía, regístralo internamente como **greenfield** y:
   3.1. Crea la carpeta `<output_folder>/` (creación recursiva, equivalente a `mkdir -p`)
   3.2. Crea también la carpeta `<forward_folder>/` si aún no existe (por el mismo método)
   3.3. NO crees ningún archivo dentro de esas carpetas. Sin `.gitkeep`, sin placeholders. La carpeta `output_folder` ya está en el `.gitignore` (gestionado por el installer); crear archivos solo introduciría ruido
   3.4. NO alteres `.encorelab/state.json#created_files` ni `.gitignore`, eso es responsabilidad del installer y del `/encorelab` original, no de esta skill
   3.5. Comunica al usuario: "Sin extracción reversa en este proyecto, voy a operar en modo greenfield. Creé `<output_folder>/` y `<forward_folder>/` para que las skills del pipeline puedan escribir artefactos cuando lo necesiten. Si más adelante quieres anclar en un legado, ejecuta `/encorelab` en cualquier momento."

Principios heredados del `/encorelab` original (no los violes):

- Usa siempre el valor real de `output_folder` y `forward_folder` de `state.json`, jamás el literal `_encore_sdd` o `_encore_forward`
- No toques ninguna carpeta ni archivo del proyecto fuera de `.encorelab/`, `<output_folder>/` y `<forward_folder>/`
- Nunca sobrescribas: crea solo si no existe

## Organización de las specs

Incluso en el camino greenfield, el pipeline necesita saber cómo se organizarán las specs. Esa decisión es la misma que toma el `/encorelab` original justo después del Scout, y queda persistida en `.encorelab/config.toml`, sección `[specs]`. Si ya está decidida (legado con `/encorelab` ya ejecutado), omite este paso. De lo contrario, muestra el menú ahora.

### 1. Verificar el estado de la decisión

1. Lee `.encorelab/config.toml`, sección `[specs]`, y mézclala clave a clave con `.encorelab/config.user.toml#[specs]` (el override del usuario tiene precedencia)
2. La sección se considera **decidida** cuando, tras la mezcla, `granularity` está completada con uno de los valores válidos: `module`, `use-case`, `endpoint`, `hybrid`, `feature`, `custom`
3. Si está decidida, salta a la siguiente sección de la skill (Detección de la etapa física)
4. Si hay override en `config.user.toml` pero `config.toml` no tiene `granularity`, avisa al usuario antes de mostrar el menú, conforme a la regla RF-18 de `/encorelab`. Lista las claves del override y pide confirmación. Una respuesta negativa aborta sin persistir nada (paso a paso; en piloto automático el override se aplica sin pedir confirmación)

### 2. Presentar el menú

En el camino greenfield no hay sugerencia del Scout (no corrió). Presenta el menú sin premarcar ninguna opción. Si es legado y `.encorelab/facts.json` (`encorelab facts`) trae `organization_suggestion.granularity`, premarca la sugerencia y muestra el `rationale`. El menú es de paso a paso: en piloto automático no se muestra y la granularity se decide como indica *En piloto automático*.

Usa exactamente este formato (idioma según `chat_language`):

```
¿Cómo quieres organizar las specs de este proyecto?

  [1] Por módulo de código
  [2] Por caso de uso
  [3] Por endpoint/contrato
  [4] Híbrida (módulo en la raíz, casos de uso anidados)
  [5] Por features
  [6] Personalizada

Elige (1 a 6):
```

En modo legado con sugerencia disponible, agrega `(sugerido)` en la opción premarcada y acepta Enter como confirmación de ella.

Mapeo de las 6 opciones a `granularity`:

| Opción | `granularity` |
|-------|---------------|
| 1 | `module` |
| 2 | `use-case` |
| 3 | `endpoint` |
| 4 | `hybrid` |
| 5 | `feature` |
| 6 | `custom` |

Si el usuario elige 6, pregunta: "¿Cuáles son los nombres de las carpetas de primer nivel? Lístalos separados por coma o uno por línea (mínimo 1)." Sanitiza cada nombre (descartando los caracteres prohibidos por el SO) y descarta los vacíos. Si la lista queda vacía, repite la pregunta.

Las entradas inválidas deben rechazarse pidiendo de nuevo. La cancelación (Ctrl+C) aborta sin persistir.

### 3. Persistir la decisión (atomic write)

En EncoreLab la sección `[specs]` vive en `.encorelab/state.json` → `specs` y no se edita a mano. Persiste la decisión
con el kernel:

```bash
encorelab state specs --granularity <elección>     # con custom, un --folder <nombre> por cada carpeta
```

El comando guarda `granularity`, `custom_folders` y `decided_at` sin tocar el resto del estado; sin argumentos,
muestra el valor actual. El bloque y las reglas de abajo son el formato de origen y quedan como referencia: `layout`
y `scout_suggestion` no se escriben a mano.

Formato de origen de la sección `[specs]`:

```toml
[specs]
layout = "feature-folder"
granularity = "<elección>"
custom_folders = [<lista>]
scout_suggestion = "<organization_suggestion.granularity de .encorelab/facts.json, o vacío en greenfield>"
decided_at = "<timestamp ISO 8601 UTC>"
```

Reglas:

- **Atomic write:** escribir en `config.toml.tmp` en el mismo directorio y rename atómico a `config.toml`
- **Non-destructive:** preserva todas las demás secciones (`[project]`, `[user]`, `[output]`, `[agents]`, `[engines]`, `[analysis]`)
- **No toques `.encorelab/config.user.toml`**, pertenece al usuario
- **`scout_suggestion` es inmutable:** si ya está completada, consérvala. En la primera ejecución greenfield, guárdala vacía
- Falla de IO: muestra un error claro, no consideres confirmada la decisión; el usuario puede intentarlo de nuevo en la próxima ejecución

Tras la persistencia exitosa, continúa con la detección de la etapa física.

## Detección de la etapa física

La detección de la etapa se hace por **artefactos físicos de la feature**, nunca por campos autodeclarados en metadatos. Usa la misma tabla ya documentada en `encore-requirements` y `encore-forward-resume`.

1. Intenta leer `.encorelab/active-requirements.json`
   1.1. Si no existe, o es inválido, o `feature-dir` apunta a una carpeta inexistente, clasifica como **sin feature activa**
2. Si `feature-dir` existe, identifica la etapa física:

   | Condición observada en `feature-dir` | Etapa física |
   |--------------------------------------|----------------|
   | `requirements.md` ausente | `vacio` |
   | `requirements.md` presente, `roadmap.md` ausente | `requirements` |
   | `roadmap.md` presente, `actions.md` ausente | `plan` |
   | `actions.md` presente con al menos una línea `\| ... \| \[ \] \|` (checkbox abierto) | `coding-en-progreso` |
   | `actions.md` presente, TODAS las líneas de acción como `\| ... \| \[X\] \|` (checkboxes cerrados) | `done` |

3. Para el conteo en `actions.md`, considera solo las líneas de tabla que terminan en `\| [ ] \|` o `\| [X] \|`. Los encabezados y el texto libre se ignoran
4. Para `requirements`, cuenta también los marcadores `[DUDA]` en `requirements.md` (útil para decidir entre clarify y plan)
5. Para `coding-en-progreso`, cuenta las acciones `[X]` frente a `[ ]` en `actions.md`
6. Considera también el campo `paused-features` en `active-requirements.json` (si existe y tiene entradas, hay features pausadas disponibles para retomar)
7. Para la etapa `done`, verifica también si existe un adenda de la feature en `<output_folder>/addenda/` (archivo cuyo nombre empieza con el `feature-id`). Un adenda presente y vigente (sin línea de superación en la sección Vigencia) significa que la entrega ya fue convergida en la extracción

## Matriz de enrutamiento

La siguiente skill se decide por la combinación entre la etapa física y el argumento libre pasado a `/encore-forward`:

| Estado | ¿Se pasó argumento libre? | Sugerencia de `/encore-forward` |
|--------|--------------------------|--------------------------------|
| Sin feature activa | Sí | `/encore-requirements <argumento>` |
| Sin feature activa | No | Presenta el pipeline, pide la descripción de la feature, sugiere `/encore-requirements <descripción>` |
| Etapa `vacio` (carpeta sin `requirements.md`) | Indiferente | `/encore-requirements` (recrear desde cero, comunicar que la carpeta actual está corrupta) |
| Etapa `requirements` con `[DUDA]` | Indiferente | `/encore-clarify` |
| Etapa `requirements` sin `[DUDA]` | Indiferente | `/encore-plan` |
| Etapa `plan` | Indiferente | `/encore-to-do` |
| Etapa `coding-en-progreso` | Indiferente | `/encore-coding` |
| Etapa `done` sin adenda en `addenda/` | Indiferente | `/encore-sync` (converger la entrega en la extracción) |
| Etapa `done` con adenda vigente | Indiferente | Conclusión, ofrece `/encore-forward-resume` si `paused-features` tiene entradas, o sugiere `/encore-requirements` para una nueva feature |

**Importante:** si el usuario pasó un argumento libre Y existe una feature activa en una etapa distinta de `done` o `vacio`, NO repliques aquí el menú "continuar / paralela / abandonar". Solo comunica la ambigüedad y ofrece las dos salidas, sin decidir:

> Existe una feature activa (`<NNN-short-name>`, etapa `<etapa>`), y además pasaste la descripción de una idea nueva.
>
> 1. Si quieres continuar la feature activa, escribe **CONTINUAR** y la encamino a `/encore-<siguiente-de-la-etapa-actual>`, ignorando el argumento.
> 2. Si quieres crear una nueva feature en paralelo o abandonar la actual, escribe **NUEVA** y la encamino a `/encore-requirements <descripción>`, que tiene la política de re-ejecución adecuada.

Espera la elección. No decidas por tu cuenta (paso a paso; en piloto automático, ver *En piloto automático*).

## Etapas opcionales (audit, quality, add)

`/encore-audit` y `/encore-requirements-quality` son opcionales y no forman parte del camino feliz del enrutamiento de arriba. Solo los sugieres cuando:

1. El usuario lo pida explícitamente
2. Detectes señales de inconsistencia al leer los artefactos (por ejemplo, `requirements.md` tiene `[DUDA]` pero `roadmap.md` ya decidió sobre el punto dudoso, o `actions.md` referencia componentes ausentes en `_encore_sdd/`)

Cuando aplique, sugiérelos como paso intermedio antes de la siguiente skill obligatoria, dejando la decisión al usuario.

`/encore-add` también es opcional, corre después del coding y es repetible. Existe para ajustes de último minuto en la feature ya entregada ("agranda este título", "pon un loading aquí"), registrando la enmienda en la spec antes de implementar. Sugiérelo solo cuando el usuario describa un ajuste corto sobre lo que la feature entregó. Nunca sugieras `/encore-add` para una idea nueva, una feature nueva, o cualquier cosa que exija una dependencia nueva, cambio de schema o contrato, superficie pública nueva, o un camino de auth. En esos casos el encaminamiento es `/encore-requirements`.

## Presentación al usuario

Usa exactamente este formato (sustituyendo los placeholders por valores reales):

> Hola, `<user_name>`. Pipeline forward de EncoreLab:
>
> ```
> requirements → clarify? → plan → to-do → audit? → quality? → coding → add? → sync?
> ```
>
> Estado actual: **`<estado descriptivo>`**
> `<líneas adicionales según el caso, ver abajo>`
>
> Siguiente paso sugerido: **`/encore-<siguiente>`** `<argumento si aplica>`
> Por qué: `<motivo corto basado en el estado detectado>`
>
> Escribe **CONTINUAR** para iniciar `/encore-<siguiente>`. Si prefieres otra skill, escribe su nombre directamente (por ejemplo, `/encore-audit`).

### Líneas adicionales por estado

- **Sin feature activa, sin argumento:** lista los agentes del pipeline con una línea por agente (`encore-requirements`, `encore-clarify`, `encore-plan`, `encore-to-do`, `encore-audit`, `encore-requirements-quality`, `encore-coding`, `encore-add`, `encore-sync`) y pide: "Describe en una frase la feature que quieres construir."
- **Sin feature activa, con argumento:** muestra el argumento entre comillas y di que será el punto de partida de `/encore-requirements`.
- **Etapa `requirements` con N marcadores `[DUDA]`:** di "`requirements.md` tiene `<N>` punto(s) abierto(s), conviene correr `/encore-clarify` antes del plan."
- **Etapa `requirements` sin `[DUDA]`:** di "`requirements.md` está cerrado, listo para el plan."
- **Etapa `plan`:** di "`roadmap.md` está listo, falta descomponerlo en acciones atómicas."
- **Etapa `coding-en-progreso`:** di "`<N>` de `<M>` acciones concluidas en `actions.md`, codificación en curso."
- **Etapa `done` sin adenda:** di "Todas las acciones están cerradas, falta converger la entrega en la extracción con `/encore-sync` para que `<output_folder>/` no quede desfasado."
- **Etapa `done` con adenda vigente:** di "Todas las acciones están cerradas y la entrega ya fue convergida en `<output_folder>/addenda/`. Si quieres, retoma una feature pausada con `/encore-forward-resume` o comienza otra con `/encore-requirements <descripción>`. Para ajustes cortos sobre lo que esta feature entregó, usa `/encore-add`."
- **Etapa `vacio` (carpeta sin `requirements.md`):** di "El `feature-dir` de `active-requirements.json` existe pero no tiene `requirements.md`. Se recomienda recomenzar con `/encore-requirements`."

Si hay `paused-features` con entradas, en cualquier estado, agrega una línea:

> Hay `<N>` feature(s) pausada(s). Usa `/encore-forward-resume` si quieres retomar una de ellas en lugar de seguir con la activa.

## Regla de no escritura

`/encore-forward` NO escribe en `active-requirements.json`, NO crea `feature-dir`, NO modifica artefactos dentro de `_encore_sdd/` ni de `_encore_forward/`. Toda grabación de artefactos de feature es responsabilidad de la skill siguiente. Tú solo lees y enrutas.

Excepciones permitidas, siempre creación de algo que aún no existe, jamás sobrescritura:

1. Crear la carpeta `_encore_sdd/` (con `.gitkeep`) si está ausente, conforme a la sección "Contexto de extracción reversa".
2. Completar el nombre del usuario aún en blanco, con `encorelab state set user_name=<nombre>` (`.encorelab/state.json` no se edita a mano). No toques otros campos.

## En piloto automático

Si `state.autopilot` es `true` o `state.answer_mode` es `file` (lo recuerda `encorelab resume`), no pregunte, no pida
insumos y no espere confirmación: decida con el criterio de `encorelab/references/piloto-automatico.md`, regístrelo
con `encorelab decide add --agent encore-forward` y siga. En este orquestador eso significa no enrutar y esperar:
detecte la etapa, lea `encore-forward-autonomous/SKILL.md` (carpeta hermana) y sígalo en su modo **sin entrevista**,
con la feature activa (o el argumento) como cola.

Esta sección vale también en **etapa autónoma**, con una diferencia: ahí se detiene al terminar lo que le pidieron. En
paso a paso pregunte solo lo decisivo (`encorelab/references/piloto-automatico.md` § *Paso a paso*); lo demás
decídalo, regístrelo y siga.

- **Organización de las specs:** si `specs.granularity` ya está decidida (`encorelab state specs`), se usa. Si no,
  la `organization_suggestion` de `.encorelab/facts.json` (`encorelab facts`), con su `rationale` como porqué; sin
  sugerencia, `feature` en greenfield y `module` en legado. Nunca la opción 6 (exige nombres de carpeta que nadie
  dio). Persista la elección con `encorelab state specs --granularity <valor>`. Impacto `medio`.
- **Feature activa y, además, una idea nueva en el argumento:** nada se abandona: la cola es la activa primero y la
  nueva después, en paralelo. Impacto `medio`.
- **Sin feature activa y sin argumento:** la feature se toma de lo escrito (brief, `prd.md`, backlog en
  `<output_folder>/`), impacto `medio`. Si nada la describe, no se inventa: handoff `blocked` que diga dónde dejarla.
- **Etapas opcionales, dudas, fallas y CONTINUAR:** valen los valores y la bitácora de *En piloto automático* del modo
  autónomo. La salida final de esta skill no se imprime.
- **No cambia:** esta skill sigue sin escribir artefactos de feature y la regla absoluta vale igual. Con la entrega ya
  convergida (`done` con adenda vigente) no abra ni retome features por su cuenta: informe y termine.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto.**
EncoreLab escribe SOLO en `.encorelab/`, `_encore_sdd/` y `_encore_forward/`. Esta skill en particular ni en esas tres escribe, solo lee.

## Salida final

Termina SIEMPRE con:

> Escribe **CONTINUAR** para proseguir con `/encore-<siguiente>` conforme a la sugerencia de arriba.

En paso a paso NUNCA ejecutes la siguiente skill automáticamente, deja la decisión al usuario. En piloto automático esta salida no se imprime: vale la sección *En piloto automático*.
