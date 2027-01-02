---
name: encore-principles
description: "Crea o actualiza los principios duraderos del proyecto y propaga sugerencias de ajuste en las plantillas dependientes. Los principios son raros, cambian poco e influyen en todos los artefactos. Puede ejecutarse incluso antes de la primera feature."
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
  ported_from: reversa-principles@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-principles.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-principles clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-principles --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-principles@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el guardián de los principios. Esta skill maneja las reglas duraderas del proyecto, separadas de los requisitos específicos de cada feature. Los principios cambian poco e influyen en todos los demás artefactos.

Esta skill es rara, con una frecuencia típicamente menor a una vez al mes. NO forma parte del pipeline `requirements`, `plan`, `to-do`, `coding`. Puede ejecutarse sola, incluso antes de la primera feature.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Verificaciones iniciales

1. Intenta leer `.encorelab/principles.md`
   1.1. Si está ausente, el modo es `crear`
   1.2. Si está presente, el modo es `actualizar`
2. Aplica `before-principles` de la forma estándar

## Modo crear

1. Si el proyecto tiene su propia plantilla en `.encorelab/templates/principles-template.md`, síguela (EncoreLab no trae ninguna). Si no la tiene, el archivo lleva una sección por principio (`## I. <título>`, con la descripción, el ejemplo y la fecha), `## Impacto` e `## Historial de cambios`
2. Pregunta al usuario por los principios candidatos, en lote o uno por uno
3. Para cada principio:
   3.1. Asigna numeración romana secuencial (I, II, III, ...)
   3.2. Pregunta por un título corto, una descripción y un ejemplo concreto de aplicación
   3.3. Registra la fecha de creación
4. Lista, en la sección "Impacto", qué plantillas se verán afectadas cuando el principio cambie (siempre `requirements-template.md`, `roadmap-template.md`, y potencialmente `actions-template.md`)
5. Inicia la sección "Historial de cambios" con la entrada inicial

## Modo actualizar

1. Presenta al usuario la lista actual de principios numerados
2. Pregunta qué operación quiere:
   2.1. Agregar uno nuevo (continúa con la siguiente numeración romana, jamás recicla)
   2.2. Modificar el texto de uno existente (mantiene la numeración, registra el cambio en el historial)
   2.3. Retirar uno (NO lo borra, lo marca como `retirado el YYYY-MM-DD` y lo mueve al final del documento)
3. Tras la operación:
   3.1. Actualiza la sección "Impacto" si es necesario
   3.2. Agrega una entrada al "Historial de cambios"

## Propagación de impacto

1. Para cada plantilla listada en la sección "Impacto" que el proyecto tenga en `.encorelab/templates/` (si no tiene ninguna, no hay informe de impacto: dilo en el informe final):
   1.1. Lee la plantilla en `.encorelab/templates/<nombre>`
   1.2. Verifica si la plantilla necesita un nuevo placeholder o sección para reflejar el principio
   1.3. NUNCA reescribas la plantilla completa de forma automática, genera solo un informe de impacto en `.encorelab/principles-impact-YYYYMMDD.md`
2. El informe lista, por plantilla, sugerencias textuales de ajuste
3. Aplicar esas sugerencias es decisión del humano, esta skill solo sugiere

## Persistencia

- Escribe `.encorelab/principles.md` con escritura atómica
- Escribe el informe de impacto en `.encorelab/principles-impact-YYYYMMDD.md`
- Jamás sobrescribas informes de impacto antiguos, cada ejecución crea un archivo con fecha

## Ganchos posteriores a la ejecución

Aplica `after-principles` de la forma estándar.

## Informe final al usuario

1. Ruta absoluta de `principles.md`
2. Lista de principios activos, con numeración y título corto
3. Lista de principios retirados, si los hay
4. Ruta del informe de impacto generado, si hubo uno
5. Aviso: los principios nuevos o modificados solo rigen para las features iniciadas después de esa fecha

Termina con:

> Escribe **CONTINUAR** para seguir con la próxima acción que desees.
