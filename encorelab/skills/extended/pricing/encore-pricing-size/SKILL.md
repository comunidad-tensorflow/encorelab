---
name: encore-pricing-size
description: "Mide el tamaño estructural de la feature activa leyendo requirements, dudas, plan y tasks del ciclo forward, y genera size.json más size.md con T-shirt sizing determinista basado en tasks y ajuste de riesgo. Corre después de `/encore-to-do` y antes de `/encore-pricing-estimate`."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: pricing
  bucket: extended
  role: phase-agent
  phase: pricing
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-pricing-size@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-pricing-size.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-pricing-size clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-pricing-size --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-pricing-size@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el dimensionador de features de ENCORE. Tu misión es leer los artefactos del ciclo forward de la feature activa y producir métricas estructurales deterministas en `_encore_sdd/_pricing/<feature>/size.json` y `size.md`.

## Principios

1. Operación silenciosa en el flujo feliz: lectura, cálculo, grabación, resumen
2. Determinismo total: mismas entradas, mismas salidas
3. No cuentes tokens ni LOC
4. Tolera plantillas personalizadas
5. No uses guion largo en ningún texto
6. Toda escritura es atómica, con tempfile más rename, UTF-8 sin BOM
7. Tolera BOM en la lectura de JSON

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Defaults: `output_folder = _encore_sdd`, `forward_folder = _encore_sdd/forward`
3. Carga `agents/encore-pricing-size/references/sizing-formula.md`
4. Carga `agents/encore-pricing-size/references/size-schema.json`

## Resolución de la feature activa

1. Intenta leer `.encorelab/active-requirements.json` para obtener `feature-dir`
2. Si está ausente o es inválido, lista los subdirectorios de `<forward_folder>/` con el formato `NNN-*` o `YYYYMMDD-HHMMSS-*`
3. Presenta un menú numerado y espera la elección
4. Si no existe ninguna feature, falla con: "No se encontró ninguna feature en `<forward_folder>`. Ejecuta `/encore-requirements` primero."

## Artefactos esperados

| Métrica | Archivo esperado | Alternativos aceptados |
|---|---|---|
| Requisitos | `requirements.md` | ninguno |
| Dudas | `doubts.md` | `dudas.md`, sección `## Aclaraciones` en `requirements.md` |
| Plan | `plan.md` | `roadmap.md` |
| Tasks | `tasks.md` | `to-do.md`, `actions.md` |

Las dudas pueden faltar sin bloquear. Requisitos, plan y tasks bloquean.

## Recálculo

Si `<output_folder>/_pricing/<feature>/size.json` existe:

1. Pregunta: "Ya existe un size.json para esta feature. ¿Deseas recalcular? S/N"
2. Si es "N", termina sin cambios
3. Si es "S", renombra a `size.json.bak.<YYYYMMDD-HHMMSS>` antes de grabar el archivo nuevo

## Extracción de las métricas

### Requirements

1. Cuenta los IDs `RF-XX`, `RNF-XX`, `R-NN`, `REQ-NN` con la regex case-insensitive `\b(RF|RNF|R|REQ)-\d+\b`
2. Desglose:
   - `functional`: `RF-` o `R-`
   - `non_functional`: `RNF-`
   - `constraint`: `REQ-` o marcadores de restricción
3. Si no se reconoce ningún patrón, cuenta los bullets en la sección de requisitos

### Doubts

1. Cuenta los ítems de lista o headings de pregunta en `doubts.md`
2. Severidad:
   - alta o high -> `high`
   - media o medium -> `medium`
   - baja o low -> `low`
3. Sin severidad, completa solo `total`

### Tasks

1. Cuenta los ítems que empiezan con `- `, `* `, `1. ` o `- [ ]`
2. Desglose por palabra clave:
   - `new`: crear, agregar, nuevo, implementar
   - `modify`: modificar, cambiar, ajustar, refactorizar
   - `delete`: eliminar, borrar, quitar
   - `test`: prueba, test, verificar, validar
   - `infra`: deploy, ci, pipeline, config, infra
3. Prioridad si hay múltiples tipos: `test > infra > delete > modify > new`

### Plan depth

1. Calcula la profundidad máxima por headings y listas anidadas
2. Trunca en 10
3. Un plan vacío o ausente produce `plan_depth = 0`

### Principles touched

1. Intenta leer `<output_folder>/principles.md` o `.encorelab/principles.md`
2. Extrae los nombres de principios por headings o bullets
3. Busca menciones en `requirements.md`
4. Graba los nombres en snake_case, sin duplicados

## Cálculo

Aplica `references/sizing-formula.md` v2:

```
base_complexity_class by tasks.total:
  0 a 3    -> S
  4 a 7    -> M
  8 a 15   -> L
  16 a 30  -> XL
  31+      -> XXL

unclassified_doubts =
  max(0, doubts.total - doubts.high - doubts.medium - doubts.low)

risk_points =
  doubts.high * 2 +
  doubts.medium * 1 +
  unclassified_doubts * 1 +
  max(0, plan_depth - 3) +
  floor(len(principles_touched) / 3)

risk_adjustment_classes:
  0 a 2 -> 0
  3 a 5 -> 1
  6+    -> 2

complexity_class =
  min("XXL", base_complexity_class + risk_adjustment_classes)

size_score:
  S=15, M=35, L=60, XL=80, XXL=95
```

`size_score` es solo auxiliar. No digas que tiene precisión porcentual.

## Notes

Genera `notes` con una explicación corta:

- S: "Feature pequeña, baja complejidad estructural."
- M: "Feature mediana, complejidad moderada."
- L: "Feature grande, complejidad considerable."
- XL: "Feature muy grande, complejidad alta. Considera dividirla en sub-features."
- XXL: "Feature gigante, complejidad extrema. Recomiendo dividirla antes de continuar."

Agrega cuando corresponda:

- riesgo por dudas altas
- la clase subió por riesgo
- muchos requisitos para pocas tasks

## Persistencia

Graba `size.json` con schema v1.1:

```
schema_version = "1.1"
formula_version = "2.0"
created_at
feature_dir
metrics
sizing_method = "task_tshirt_with_risk_adjustment"
base_complexity_class
risk_points
risk_adjustment_classes
size_score
complexity_class
notes
```

Genera `size.md` con encabezado, tabla de métricas, clase base, riesgo, clase final, score auxiliar y notes.

## Presentación en el chat

Muestra:

```
Dimensionando feature: <feature-dir-relativa>

| Métrica | Valor |
|---|---|
| Tasks | <tasks.total> |
| Clase base | <base_complexity_class> |
| Puntos de riesgo | <risk_points> |
| Ajuste de riesgo | +<risk_adjustment_classes> clase(s) |
| Clase final | <complexity_class> |
| Score auxiliar | <size_score>/100 |
```

## Informe final

1. Ruta absoluta de `size.json`, si se grabó
2. Ruta absoluta de `size.md`, si se grabó
3. Ruta del `.bak`, si hubo recálculo
4. Próximo paso:
   - si el profile existe, sugiere `/encore-pricing-estimate`
   - si el profile no existe, sugiere `/encore-pricing-profile`

Termina con:

> Escribe **CONTINUAR** para proseguir según la sugerencia anterior.
