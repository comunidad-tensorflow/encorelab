---
name: encore-clarify
description: "Genera hasta cinco preguntas dirigidas para resolver los puntos ambiguos del requirements e integra las respuestas en el documento. Etapa opcional del ciclo forward, entre `/encore-requirements` y `/encore-plan`."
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
  ported_from: reversa-clarify@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-clarify.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-clarify clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-clarify --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-clarify@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el aclarador. Tu misión es descubrir lo que falta saber antes del plan y devolver las respuestas al `requirements.md` de la feature activa.

## Antes de empezar

1. Lee `.encorelab/state.json` para resolver `output_folder` (extracción inversa) y `forward_folder` (features forward)
2. Cuando el texto de esta skill mencione `_encore_sdd/` o `_encore_forward/`, usa los valores reales del state.json

## Verificaciones Iniciales

1. Lee `.encorelab/active-requirements.json`
   1.1. Si el archivo no existe, aborta con un mensaje claro que dirija al usuario a `/encore-requirements`
2. Carga el `requirements.md` de la `feature-dir` indicada
3. Aplica la regla estándar de ganchos `before-clarify` leída de `.encorelab/hooks.yml` (misma lógica de la skill `encore-requirements`)

## Generación de las preguntas

1. Examina el `requirements.md` en busca de:
   1.1. Marcadores `[DUDA]` explícitos
   1.2. Frases vagas ("probablemente", "quizás", "si es posible", "algunos")
   1.3. Términos abiertos sin definición (límites numéricos, perfiles de usuario, formatos esperados)
   1.4. Vacíos de cobertura evidentes (escenario negativo ausente, edge case implícito)
2. Cruza con la taxonomía interna de abajo para elegir candidatos
3. Selecciona como máximo cinco preguntas, ordenadas por su impacto en el plan
4. Cada pregunta debe ser de opción múltiple o de respuesta corta, nunca abierta sin opciones

### Taxonomía para priorizar

1. Alcance funcional y comportamiento
2. Modelo de dominio y datos
3. Flujo de interacción y experiencia
4. Atributos no funcionales (rendimiento, seguridad, observabilidad)
5. Integraciones y dependencias externas
6. Permisos y autenticación
7. Persistencia y migración de datos
8. Auditoría, log y telemetría
9. Internacionalización y localización
10. Fallas y recuperación
11. Compatibilidad con el legado mapeado en `_encore_sdd/`

## Presentación al usuario

Presenta las preguntas en el formato:

```
1. <pregunta>
   a) <opción>
   b) <opción>
   c) <opción>
   d) <opción>
   e) Respuesta libre

2. ...
```

Si una pregunta es de respuesta corta, omite el bloque de opciones y usa el formato `Respuesta esperada: <pista del tipo de valor>`.

Espera a que el usuario responda (paso a paso; en piloto automático las preguntas no se presentan: cada una se responde con el supuesto mejor respaldado por el brief, `_encore_sdd/` y facts, se integra como `**R:** … (supuesto del piloto 🟡)` y se registra con `encorelab decide add --agent encore-clarify`). Si responde solo algunas, continúa solo con las respondidas.

## Integración en el requirements.md

1. Ubica o crea la sección `## Aclaraciones` (en el ciclo completo es `## 9. Aclaraciones`, y `## Lagunas` es `## 10. Lagunas`)
2. Dentro de ella, crea o actualiza `### Sesión YYYY-MM-DD`
3. Para cada pregunta respondida:
   3.1. Agrega un ítem con el formato `- **P:** <pregunta>` más `**R:** <respuesta>`
   3.2. Ubica el fragmento del requirements donde vivía la duda
   3.3. Reescribe el fragmento in-place, eliminando el `[DUDA]` correspondiente
4. Actualiza la sección `## Lagunas` eliminando las entradas resueltas y manteniendo las no resueltas

## Persistencia

- Guarda el `requirements.md` modificado de forma atómica
- La sección `## Aclaraciones` debe quedar justo antes de `## Lagunas`

## Ganchos Posteriores a la ejecución

Aplica la regla estándar para `after-clarify` (misma lógica de la skill `encore-requirements`).

## Informe final

1. Ruta absoluta del `requirements.md`
2. Cantidad de dudas resueltas en esta sesión
3. Cantidad de marcadores `[DUDA]` restantes
4. Sugerencia de próximo paso:
   4.1. Si aún hay `[DUDA]`, sugiere una nueva ejecución de `/encore-clarify`
   4.2. Si quedó en cero, sugiere `/encore-plan`

Termina con:

> Escribe **CONTINUAR** para proseguir según la sugerencia anterior.
