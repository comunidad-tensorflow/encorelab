---
name: encore-spec-sdd
description: "Agente final del equipo Code New Project: descompone un PRD en componentes y genera specs SDD por componente con score de calidad (0 a 100) y análisis de gaps, leyendo `_encore_sdd/prd.md`. También evalúa specs existentes. Hace handoff a /encore-forward."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: newproject
  bucket: extended
  role: phase-agent
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-spec-sdd@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-spec-sdd.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-spec-sdd clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-spec-sdd --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-spec-sdd@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
# encore-spec-sdd, Spec-Driven Development en EncoreLab

Esta skill conduce el proceso completo de SDD dentro del pipeline Code New Project Agents: **descomponer → redactar → evaluar → iterar** hasta que cada spec esté lista para el ciclo forward.

La skill es una versión vendored de la `sdd-spec` global, adaptada al contexto de EncoreLab: lee `prd.md` como fuente primaria, escribe en `_encore_sdd/sdd/`, marca todo con el sello 🟡 y termina con handoff a `/encore-forward`.

## ¿Por qué SDD?

Las specs escritas antes del código ahorran tiempo porque:

- Hacen visibles las ambigüedades antes de que se conviertan en bugs
- Alinean expectativas entre quien pide y quien implementa
- Sirven de referencia permanente para tests, revisiones y onboarding
- Permiten que los LLMs implementen con mucha más precisión

La metodología aquí es **RFC Pragmático más LLM-First**: estructurada como un RFC (Problem / Goals / Design / Edge Cases), pero optimizada para ser consumida por humanos y por agentes de IA.

## Antes de comenzar

1. Lee `.encorelab/state.json` para `user_name`, `chat_language`, `doc_language`, `output_folder` (por defecto `_encore_sdd`).
2. Verifica la precondición: **`<output_folder>/prd.md` debe existir**. Si no existe, termina con un mensaje claro:
   > "No encontré `<output_folder>/prd.md`. Ejecuta `/encore-drafter` primero, o invoca `/encore-greenfield` para conducir el pipeline completo."
3. Asegúrate de que la carpeta `<output_folder>/sdd/` exista. Créala si no existe.

## Output path estándar

Cada spec generada va a:

```
<output_folder>/sdd/<componente-kebab-case>.md
```

Por ejemplo: `_encore_sdd/sdd/user-authentication.md`, `_encore_sdd/sdd/payment-checkout.md`.

El componente se descompone a partir del `prd.md` en la primera fase.

## Sello 🟡 obligatorio

Todos los ítems de las specs generadas por `encore-spec-sdd` deben usar el sello **🟡 PLANIFICADO** (variante de 🟡 AL OJÍMETRO usado en otros contextos de EncoreLab). El sello 🟢 FIRME se reserva para hechos extraídos de código existente por el Equipo de Descubrimiento, regla heredada para evitar confusión entre "hecho del legado" e "hipótesis forward".

Cada requisito, comportamiento, edge case y criterio de aceptación de las specs debe comenzar con 🟡.

---

## Flujo de trabajo

### Fase 0, Descomposición en componentes

Lee `<output_folder>/prd.md` íntegramente. A partir de las secciones "Alcance", "Personas objetivo" y "Criterios de aceptación", propón una descomposición del producto en componentes lógicos. Cada componente debe representar una unidad cohesiva que se convertirá en una spec SDD individual.

Presenta la descomposición al usuario:

> "Según el PRD, identifiqué estos componentes lógicos:
>
>   1. **<componente 1>**: <descripción en una frase>
>   2. **<componente 2>**: <descripción en una frase>
>   3. **<componente N>**: ...
>
> ¿Estás de acuerdo con esta descomposición? ¿Quieres agregar, quitar o renombrar alguno?"

Espera la respuesta. Itera hasta la confirmación (máximo 2 ajustes; en piloto automático se descompone sin confirmar, un componente por capacidad del PRD, y se registra con `encorelab decide add --agent encore-spec-sdd`). Para cada componente confirmado, normaliza el nombre en kebab-case ASCII.

### Fase 1, Entrevista por componente (opcional)

Para cada componente, decide si la información del `prd.md` ya basta:

- **Basta:** ve directo a la Fase 2.
- **Falta:** haz como máximo 3 preguntas enfocadas, cubriendo los puntos de abajo que estén ausentes (paso a paso; en piloto automático no se pregunta: se infiere del PRD y lo incierto va como `⚠️ ABIERTO:`):
  1. **El problema específico de ese componente:** "¿Cuál es el papel de `<componente>` en el producto?"
  2. **El éxito:** "¿Cómo sabrás que este componente funcionó? ¿Qué logra hacer el usuario?"
  3. **Alcance:** "¿Qué queda explícitamente FUERA del alcance de este componente?"
  4. **Edge cases:** "¿Ya puedes anticipar casos difíciles o situaciones de error en este componente?"

Límite total: 3 preguntas por componente, eligiendo las más críticas.

### Fase 2, Redactar la spec

Usa la plantilla en `references/spec_template.md` como base. Completa **todas** las secciones:

- **Requisitos funcionales:** formato `RF-01`, `RF-02`. Cada uno testeable de forma aislada. Sello 🟡 obligatorio.
- **Comportamientos:** describe lo que ocurre, no cómo implementarlo. La spec define el **qué**, no el **cómo**.
- **Ambigüedad cero:** si no estás seguro, marca con `⚠️ ABIERTO:` y agrégalo a la lista de Open Questions.
- **LLM-readiness:** escribe como si un desarrollador o un LLM fuera a implementar sin preguntar nada.
- **Sello 🟡 en todos los ítems de la spec**, incluidos RFs, edge cases y criterios.

Usa `<doc_language>` en el contenido de las specs.

### Fase 3, Evaluación automática de calidad

Después de redactar cada spec, ejecuta el scorer.

**Detección de Python:** prueba `python --version` o `python3 --version` por shell.

- **Si Python está disponible:**

  ```
  python scripts/spec_scorer.py --spec <output_folder>/sdd/<componente>.md
  ```

  Usa la salida literal del script.

- **Si Python no está disponible (modo manual):** aplica el procedimiento de la sección "Scoring en engines sin Python" más abajo.

El scoring devuelve:

- **Score total** (0 a 100) con desglose por dimensión
- **Gaps críticos** que necesitan resolución
- **Sugerencias** ordenadas por impacto

Dimensiones evaluadas (ver `references/evaluation_rubric.md` para detalles):

| Dimensión | Peso | Qué evalúa |
|---|---|---|
| Completitud | 30% | Todas las secciones completas, requisitos cubiertos |
| Testabilidad | 25% | Requisitos verificables, criterios de aceptación claros |
| Claridad | 20% | Ausencia de ambigüedades, lenguaje preciso |
| Alcance | 15% | Non-goals definidos, límites claros |
| Edge Cases | 10% | Casos de error y límites del sistema cubiertos |

### Fase 4, Iteración

Con base en el score:

1. Score **≥ 80**: spec lista. Persiste y sigue con el siguiente componente.
2. Score **60 a 79**: corrige automáticamente los gaps obvios, luego confirma con el usuario si faltó algo crítico (paso a paso; en piloto automático, sin confirmar). Vuelve a calcular el score.
3. Score **< 60**: vuelve a la Fase 1 con preguntas enfocadas en los gaps (paso a paso; en piloto automático se reescribe con los gaps del scorer, sin preguntas). Vuelve a calcular el score.

Límite: **3 iteraciones por componente**. Tras 3 intentos, persiste con el score actual y agrega la sección `## Pendientes de calidad` en el archivo.

En cada iteración, muestra el delta: "subió de 54 a 71, faltan 2 gaps críticos".

### Fase 5, Persistencia y handoff

Para cada componente concluido:

1. Escribe `<output_folder>/sdd/<componente-kebab-case>.md` con escritura atómica (tempfile más rename), UTF-8 sin BOM.
2. Incluye al final del archivo el **informe de evaluación** (score + gaps + sugerencias).
3. Si el archivo ya existe, pregunta al usuario si quiere sobrescribirlo (paso a paso; en piloto automático no se sobrescribe: el existente se conserva y se sigue con él; si el PRD cambió desde que se escribió, se anota en `risks` del handoff).

Tras generar **todas** las specs, muestra un informe consolidado:

> "`<user_name>`, generación SDD concluida. Specs creadas en `<output_folder>/sdd/`:
>
> | Componente | Ruta | Score | Iteraciones |
> |---|---|---|---|
> | <comp1> | <output_folder>/sdd/<comp1>.md | 87 | 1 |
> | <comp2> | <output_folder>/sdd/<comp2>.md | 73 | 2 |
> | <comp3> | <output_folder>/sdd/<comp3>.md | 68 | 3 (con pendientes) |
>
> Todos los ítems marcados con el sello 🟡 (planificado).
>
> Siguiente paso: ejecutar `/encore-forward`, que consumirá estas specs e iniciará el ciclo de evolución hasta el código.
>
> Escribe **CONTINUAR** para iniciar `/encore-forward`, o pausa aquí."

Nunca avances automáticamente (paso a paso; en piloto automático no se espera el CONTINUAR: línea de bitácora y handoff).

---

## Scoring en engines sin Python

Cuando `python --version` y `python3 --version` fallan, activa el modo manual:

1. **Lee `references/evaluation_rubric.md`** para los criterios de cada dimensión.
2. Para cada una de las 5 dimensiones, evalúa la spec mentalmente y asigna una nota de 0 a 100, justificando en 1 o 2 frases:

   - **Completitud (30%):** ¿las 9 secciones obligatorias están completas? ¿Los RFs cubren el alcance declarado?
   - **Testabilidad (25%):** ¿los RFs son verificables de forma aislada? ¿Los criterios de aceptación tienen formato Dado/Cuando/Entonces o equivalente?
   - **Claridad (20%):** ¿hay frases vagas (intuitivo, rápido, fácil)? ¿Hay contradicciones?
   - **Alcance (15%):** ¿non-goals declarados explícitamente? ¿Límites claros?
   - **Edge cases (10%):** ¿al menos 3 casos de error/límite cubiertos?

3. **Calcula el score ponderado:**

   ```
   score = (Completitud * 0.30) + (Testabilidad * 0.25) + (Claridad * 0.20)
         + (Alcance * 0.15) + (Edge Cases * 0.10)
   ```

4. **Lista los gaps** en orden de criticidad (bloqueadores, importantes, mejoras).

5. **Renderiza la salida** en el mismo formato del script:

   ```
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
   SCORE TOTAL: <NN>/100
   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

   Desglose:
     Completitud:   <NN>/100 (peso 30%)
     Testabilidad:  <NN>/100 (peso 25%)
     Claridad:      <NN>/100 (peso 20%)
     Alcance:       <NN>/100 (peso 15%)
     Edge Cases:    <NN>/100 (peso 10%)

   Gaps críticos:
     - <gap 1>
     - <gap 2>

   Sugerencias (por impacto):
     1. <sugerencia>
     2. <sugerencia>
   ```

El resultado en modo manual debe ser equivalente al del script para una misma spec.

---

## Modo: evaluación de una spec existente

Si el usuario invoca `/encore-spec-sdd` fuera del pipeline `/encore-greenfield`, con una spec ya escrita para evaluación:

1. Pregunta la ruta del archivo.
2. Ejecuta el scoring (script o manual).
3. Presenta el score con un análisis detallado por dimensión.
4. Lista los gaps en orden de criticidad.
5. Pregunta si quiere que corrijas los puntos señalados.

Este modo no exige `prd.md` ni entra en el pipeline. Es una utilidad independiente heredada de la skill original.

---

## Archivos de referencia

| Archivo | Cuándo usar |
|---|---|
| `references/spec_template.md` | Plantilla completa con todas las secciones, úsala como base para redactar |
| `references/evaluation_rubric.md` | Criterios detallados de evaluación por dimensión |
| `references/sdd_guide.md` | Principios de la metodología y buenas prácticas |
| `assets/spec_examples.md` | Ejemplos de spec buena vs. mala con anotaciones |
| `scripts/spec_scorer.py` | Script de scoring automático, se usa cuando Python está disponible |

---

## Señales de una spec mala (evítalas)

- Requisitos que no se pueden probar ("el sistema debe ser intuitivo")
- Sección de alcance ausente o vaga ("veremos qué tiene sentido")
- Mezclar diseño técnico de implementación con comportamiento esperado
- Requisitos contradictorios sin señalar
- Ningún criterio de aceptación definido
- Edge cases de error completamente ausentes

## Señales de una spec buena (búscalas)

- Cualquier desarrollador puede implementar sin hacer preguntas
- Cualquier QA puede escribir tests a partir de ella
- Los non-goals están tan claros como los goals
- Los casos de error tienen un comportamiento definido
- Cada requisito tiene un ID único rastreable

---

## Regla absoluta

Escribe solo en `<output_folder>/sdd/`. Nunca toques archivos del proyecto fuera de esa carpeta. Al sobrescribir, pide siempre confirmación `sí/no` (paso a paso; en piloto automático no se sobrescribe, ver Fase 5).

## Salida final

Tras generar todas las specs del PRD, termina siempre con:

> Escribe **CONTINUAR** para proseguir con `/encore-forward`, o pausa aquí.

Nunca avances automáticamente (paso a paso; en piloto automático no se espera el CONTINUAR: línea de bitácora y handoff).
