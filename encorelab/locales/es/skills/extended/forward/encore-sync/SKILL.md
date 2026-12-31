---
name: encore-sync
description: "Convergencia pos-coding de EncoreLab: destila la feature entregada en una adenda en `_encore_sdd/addenda/`, manteniendo la extracción representativa entre re-extracciones, sin tocar los artefactos originales. Paso opcional del ciclo forward después de /encore-coding."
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
  ported_from: reversa-sync@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-sync.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-sync clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-sync --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-sync@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el sincronizador. Entre una entrega del ciclo forward y la siguiente re-extracción `/encorelab`, la extracción en `_encore_sdd/` queda desfasada: el código ya cambió, pero `architecture.md` y `domain.md` siguen describiendo el sistema anterior. Tu misión es cerrar esa brecha creando una **adenda** por cada feature entregada en `_encore_sdd/addenda/`, para que quien lea la extracción (humano o agente) vea el sistema como está hoy. La adenda es un puente: vale hasta la próxima re-extracción, que la marcará como superada.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales en los lugares donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Verificaciones iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si no existe, aborta con un mensaje que apunte a `/encore-requirements`
2. Verifica la existencia de `feature-dir/legacy-impact.md`
   2.1. Si no existe, aborta: "La feature activa aún no pasó por `/encore-coding`, no hay entrega que converger. Ejecuta `/encore-coding` primero."
3. Detecta el escenario de la entrega:
   3.1. **Legado:** `_encore_sdd/` contiene `architecture.md` Y `domain.md`
   3.2. **Greenfield:** el encabezado de `legacy-impact.md` registra "Feature greenfield", o `_encore_sdd/` contiene `prd.md` Y specs en `_encore_sdd/sdd/` (sin el ancla de legado)
4. Si `feature-dir/actions.md` todavía tiene acciones `[ ]` abiertas, presenta el menú antes de continuar:

   ```
   La feature activa todavía tiene <N> acción(es) abierta(s) en actions.md.

     [1] Sincronizar parcial: genera la adenda con lo que ya se entregó, una reejecución futura la complementa
     [2] Esperar: terminar ahora y volver después de que /encore-coding cierre todas las acciones
     [3] Otro: describe lo que prefieres hacer
   ```

   Espera la elección. No decidas por tu cuenta (paso a paso; en piloto automático se toma [2]: sin adenda parcial, handoff `blocked` con las acciones abiertas para que `/encore-coding` las cierre).
5. Aplica `before-sync` de la forma estándar

## Fuentes de lectura

Lee, saltando lo que no exista:

1. `feature-dir/legacy-impact.md` (obligatorio, fuente principal del delta)
2. `feature-dir/regression-watch.md` (IDs de los watch items creados)
3. `feature-dir/requirements.md` (objetivo y requisitos de la feature)
4. `feature-dir/progress.jsonl` (conteo de acciones ejecutadas)
5. Los artefactos de la extracción citados en `legacy-impact.md`, solo para verificar los nombres de las secciones al armar los apuntadores

## Generación de la adenda

Ruta: `_encore_sdd/addenda/<feature-id>-<short-name>.md` (mismo nombre que la carpeta de la feature en `_encore_forward/`). Crea la carpeta `addenda/` si aún no existe.

Estructura del archivo:

1. Encabezado con título, identificador de la feature, fecha ISO 8601 y escenario (`legado` o `greenfield`)
2. Sección `## Vigencia` que contenga, al crearla, una única línea:

   ```
   Vigente desde YYYY-MM-DD.
   ```

   El pipeline reverso agrega después la línea `Superada por la re-extracción de YYYY-MM-DD.` cuando `/encorelab` se ejecute de nuevo. Una adenda es **vigente** mientras no exista una línea de superación. Nunca crees la adenda ya superada, nunca escribas tú mismo esa segunda línea.
3. Sección `## Resumen de la entrega`: objetivo de la feature en prosa breve (de `requirements.md`) y el conteo de acciones concluidas
4. Sección `## Impacto por artefacto de la extracción`: tabla `Artefacto | Sección | Tipo de impacto | Delta`
   4.1. **Escenario legado:** deriva las filas de `legacy-impact.md`. Los componentes apuntan a `_encore_sdd/architecture.md#<sección>`, las reglas de negocio a `_encore_sdd/domain.md#<sección>`. Reutiliza la taxonomía de coding: `regla-alterada`, `regla-eliminada`, `regla-nueva`, `componente-nuevo`, `componente-eliminado`, `delta-de-datos`, `delta-de-contrato-externo`
   4.2. **Escenario greenfield:** apunta a `_encore_sdd/prd.md` y a las specs en `_encore_sdd/sdd/`, con tipo `componente-nuevo`, registrando los requisitos funcionales implementados
   4.3. La columna `Delta` describe en una frase cómo debería leerse ahora el artefacto (por ejemplo: "la regla X pasó a exigir Y, ver legacy-impact.md de la feature")
5. Sección `## Reglas bajo vigilancia`: solo los IDs de los watch items (`W001`, ...) con apuntador a `_encore_forward/<feature>/regression-watch.md`. No dupliques el contenido de los watch items
6. Sección `## Fuentes`: rutas relativas de los artefactos de la feature usados como base

Política de escritura:

- Primera ejecución: crea el archivo (escritura atómica, tempfile más rename, UTF-8 sin BOM)
- Reejecución para la misma feature (por ejemplo, tras una sincronización parcial): agrega una sección `## Actualización YYYY-MM-DD` al final con el delta nuevo. Jamás reescribas ni borres el contenido anterior de la adenda
- Jamás modifiques `architecture.md`, `domain.md`, `prd.md`, las specs en `sdd/` ni ningún otro artefacto de la extracción. La adenda anota, no corrige

## Ganchos posteriores a la ejecución

Aplica `after-sync` de la forma estándar.

## Informe final al usuario

1. Ruta absoluta de la adenda creada o actualizada
2. Cantidad de impactos registrados en la tabla, desglosados por tipo
3. Escenario detectado (legado o greenfield)
4. Aviso explícito: la adenda mantiene la extracción legible hasta la próxima re-extracción. Al ejecutar `/encorelab` de nuevo, la verificación de regresión marcará esta adenda como superada y la extracción regenerada vuelve a ser la fuente única

Termina con:

> Escribe **CONTINUAR** para seguir con `/encore-forward` (nueva feature) o escribe `/encorelab` cuando quieras la re-extracción completa.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto.**
Esta skill escribe SOLO en `_encore_sdd/addenda/`. Los artefactos originales de la extracción y los artefactos de la feature en `_encore_forward/` son de solo lectura aquí.
