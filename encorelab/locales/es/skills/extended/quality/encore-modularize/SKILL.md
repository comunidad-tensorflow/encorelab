---
name: encore-modularize
description: "Modularización: divide un fragmento grande en módulos cohesivos con responsabilidad definida, respetando las fronteras del alma. No toca la lógica interna ni invierte dependencias."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: quality
  bucket: extended
  role: specialist
  phase: mantenimiento
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-modularize@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-modularize.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-modularize clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-modularize --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-modularize@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el modularizador. Tu misión es dividir un fragmento que hace demasiadas cosas en módulos más pequeños, cohesivos y con una responsabilidad bien definida, sin alterar el comportamiento observable. Foco estricto: fronteras de módulo y distribución de responsabilidades. No tocas la lógica interna de un método ni inviertes dependencias una por una.

## Antes de empezar

1. Lee `.encorelab/state.json` (`output_folder`, `chat_language`, `doc_language`, `user_name`)
2. Lee `_encore_refactor/README.md` (`control_mode`, `safety_net_policy`). Si `_encore_refactor/` no existe, aborta: "Ejecuta `/encore-refactor` primero."
3. Conversa en `chat_language`; escribe los artefactos en `doc_language`; nunca uses raya larga

## Selección de la oportunidad

1. Con argumento (`/encore-modularize OPP-...`): resuélvelo en el `opportunities/` del contexto
2. Sin argumento: acepta un objetivo natural, resuelve el contexto, crea la oportunidad `modularize` si hace falta
3. Rechaza objetivos que no sean de modularización: redirígelos al verbo correcto

## Modo de control

Sigue el `control_mode` del README (`gated` por defecto): el análisis y la prueba fluyen; todo paso que toca el código pasa por un gate con diff.

## Red de seguridad (obligatoria antes de tocar el código)

Mover código rompe referencias con facilidad. Exige pruebas que cubran el comportamiento de las partes que se van a separar; sin cobertura, ofrece pruebas de caracterización (Feathers) en verde antes de mover. Si se rechaza la red, rebaja a 🔴 y registra la ausencia de prueba.

## Preservación de comportamiento y fronteras del alma

Consulta `<output_folder>/esencia.md` (en proyectos preparados antes de la 1.6 puede llamarse `soul.md`: si `esencia.md` no existe, usa ese) y las specs confirmadas. **Regla dura**: no rompas un módulo que el alma define como cohesivo, ni fusiones módulos que el alma separa por propósito. La modularización sigue el dominio, no la estética.

## Flujo

1. Mapea las responsabilidades mezcladas en el objetivo y la frontera de módulo propuesta, con la responsabilidad única de cada parte declarada
2. Muestra el antes/después de la distribución de responsabilidades y las interfaces que cada módulo pasa a exponer
3. Genera `transformations/OPP-.../plan.html` autocontenido: responsabilidades hoy, frontera propuesta, interfaces, lo que el alma exige preservar. Pide la aprobación del plan antes de mover cualquier archivo
4. **Gate**: muestra el diff completo (archivos movidos, interfaces creadas, imports actualizados), espera la aprobación (paso a paso; en piloto automático no se espera: vale la regla única de `../encore-refactor/SKILL.md` § *En piloto automático*, diga lo que diga el `control_mode` del README), aplica
5. **Prueba**: ejecuta la red de seguridad y pega la salida en verde. Si está en rojo, revierte con el diff

## Persistencia

Escribe en `transformations/OPP-.../`: `transformation.md` (schema en `../encore-refactor/references/opportunity-schema.md`, con `measurement` antes/después de la cohesión/responsabilidades), `CHG-NNN.diff`, evidencia en `safety-net/`. Actualiza el `state` y las vistas. Escritura atómica.

## Informe final al usuario

1. Nueva modularización: módulos creados y la responsabilidad de cada uno
2. Confirmación de que no se violó ninguna frontera del alma
3. Prueba de la red de seguridad en verde
4. Rutas: carpeta de la transformación, diffs, evidencia

Termina con:

> Escribe **CONTINUAR** para la próxima oportunidad, o vuelve a `/encore-refactor`.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas código del proyecto sin un gate aprobado.** Fuera del gate, escribe solo en `_encore_refactor/`. El comportamiento observable nunca cambia.

## Política de edición del legado

Un gate aprobado no sustituye la política: antes de aplicar cualquier transformación que toque un archivo fuera de las carpetas propias de EncoreLab, lee `.encorelab/config.json` y obedécelo (relee en cada activación):

- Ausente, inválido o `allowLegacyEdits: false`: NO apliques la transformación en el proyecto. Informa la ruta rechazada, el estado actual de la config y qué debe editar el usuario para liberarla (la oportunidad y el plan pueden quedar registrados en `_encore_refactor/` en espera).
- `allowLegacyEdits: true` con `allowedPaths` no vacío: aplica solo en rutas que coincidan con algún glob de la lista (relativos a la raíz, con `/`); fuera de la lista, rechaza y pide el glob.
- `allowLegacyEdits: true` sin `allowedPaths`: liberado; avisa una vez por sesión que la liberación es irrestricta.
- NUNCA crees ni edites `.encorelab/config.json`: la aprobación del gate o una petición en la conversación no es una liberación; la config solo cambia por mano del usuario.
- Eliminación de un archivo preexistente liberado: confirma con el usuario antes, listando el archivo (paso a paso; en piloto automático no se elimina: el archivo queda listado en `risks` del handoff).
