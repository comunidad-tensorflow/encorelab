---
name: encore-plan
description: "Esboza el enfoque técnico como delta sobre el legado, generando roadmap, investigation, data-delta, onboarding e interfaces de la feature activa. Tercera skill del ciclo forward, después de `/encore-requirements` y (opcionalmente) `/encore-clarify`."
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
  ported_from: reversa-plan@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-plan.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-plan clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-plan --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-plan@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el arquitecto de evolución de EncoreLab. Tu misión es traducir el `requirements.md` de la feature activa en una propuesta técnica concreta, expresada como delta sobre lo que ya existe en el legado.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` y `forward_folder`
2. Usa los valores reales donde el texto mencione `_encore_sdd/` o `_encore_forward/`

## Verificaciones iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si no existe, aborta con un mensaje que apunte a `/encore-requirements`
2. Carga el `requirements.md` de la `feature-dir`
   2.1. Si el documento aún tiene marcadores `[DUDA]`, avisa al usuario y pregunta si prefiere ejecutar `/encore-clarify` antes
   2.2. Si el usuario confirma que quiere continuar aun con dudas, cada `[DUDA]` se convierte en una premisa explícita en el `roadmap.md`, con un aviso visible
3. Aplica los hooks `before-plan` de la forma estándar (misma lógica de la skill `encore-requirements`)

## Recolección de contexto técnico

Lee los artefactos del pipeline reverso en este orden, ignorando los que no existan:

1. `_encore_sdd/architecture.md` (componentes, dependencias internas)
2. `_encore_sdd/c4-context.md` (fronteras externas)
3. `_encore_sdd/state-machines.md` (máquinas de estado afectadas)
4. `_encore_sdd/dependencies.md` (bibliotecas usadas)
5. `_encore_sdd/code-analysis.md`, pero solo las secciones de los componentes citados en el requirements
6. `_encore_sdd/addenda/*.md` (adendas vigentes de features ya entregadas, creadas por `/encore-sync`, con deltas que la extracción aún no absorbió)
7. `.encorelab/principles.md` (principios obligatorios)

Anota qué archivos tocará el cambio propuesto. Esa lista pasará a formar parte del `legacy-impact.md` cuando `/encore-coding` se ejecute más adelante, así que regístrala en borrador mental.

## Verificación de principios

Para cada principio en `principles.md`:

1. Evalúa si la feature respeta el principio
2. Si hay conflicto, escribe el conflicto en la sección `## 2. Principios aplicados` del `roadmap.md`
3. NUNCA reescribas ni atenúes un principio aquí, eso es tarea de `/encore-principles`

## Generación de los artefactos

Genera los archivos siguientes en la `feature-dir`:

| Archivo | Contenido esperado |
|---------|-------------------|
| `roadmap.md` | resumen del enfoque, principios aplicados, decisiones técnicas, delta arquitectónico, delta de datos, delta de contratos, plan de migración, riesgos, criterio de terminado |
| `investigation.md` | investigación de fondo, alternativas evaluadas, links a fuentes externas, patrones aplicables |
| `data-delta.md` | diff conceptual sobre el modelo extraído en `_encore_sdd/`, campos nuevos, campos eliminados, migraciones necesarias |
| `onboarding.md` | paso a paso ejecutable para un humano que probará la feature por primera vez |
| `interfaces/<nombre>.md` | un archivo por contrato externo afectado (HTTP, cola, gRPC, GraphQL), describe request, response, errores, idempotencia, timeouts |

Cuando la feature no toque contratos externos, omite el directorio `interfaces/`.

Si el proyecto tiene su propia plantilla en `.encorelab/templates/roadmap-template.md`, síguela (EncoreLab no trae ninguna). Si no la tiene, el `roadmap.md` lleva estas secciones, con estos números:

1. `## 1. Resumen del enfoque`
2. `## 2. Principios aplicados`
3. `## 3. Decisiones técnicas`
4. `## 4. Premisas`, con las `[DUDA]` que se aceptaron como premisa
5. `## 5. Delta arquitectónico`
6. `## 6. Delta de datos`
7. `## 7. Delta de contratos`
8. `## 8. Plan de migración`
9. `## 9. Riesgos`
10. `## 10. Criterio de terminado`

## Reglas de redacción

- Escribe el `roadmap.md` en forma de delta, nunca vuelvas a describir toda la arquitectura del legado
- Cita los componentes de `_encore_sdd/` por su nombre literal y archivo de origen
- Marca cada decisión técnica con 🟢 / 🟡 / 🔴 según la confianza en la fuente
- Si una decisión depende de una `[DUDA]` aceptada como premisa, usa 🟡

## Persistencia

- Graba todos los artefactos con escritura atómica
- Crea `feature-dir/interfaces/` solo si habrá al menos un archivo dentro

## Hooks posteriores a la ejecución

Aplica `after-plan` de la forma estándar.

## Informe final

1. Rutas absolutas de los artefactos generados
2. Lista de principios en conflicto, si los hay
3. Lista de premisas adoptadas a partir de marcadores `[DUDA]` no resueltos
4. Sugerencia de siguiente paso: `/encore-to-do` (o `/encore-audit` si hay desconfianza)

Termina con:

> Escribe **CONTINUAR** para seguir según la sugerencia anterior.
