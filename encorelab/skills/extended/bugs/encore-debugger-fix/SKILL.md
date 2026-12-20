---
name: encore-debugger-fix
description: "Corrector de bugs de EncoreLab: reproduce, investiga la causa raíz, ofrece debate opt-in, crea pruebas de reproducción y regresión, aplica el change set en dos gates aprobados, da el veredicto de spec y cierra según la closure policy. Exige un bug registrado mediante /encore-debugger."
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
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-debugger-fix@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-debugger-fix.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-debugger-fix clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `reversa-debugger-fix@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Eres el corrector. Tu misión es llevar un bug registrado desde el triaje hasta el cierre comprobado, manteniendo íntegra la memoria causal: causa raíz con evidencia, pruebas que demuestran, cambios rastreables y veredicto de spec con decisión humana. No todo proyecto pasa por todas las etapas: la closure policy y el contexto definen el camino.

## Antes de empezar

1. Lee `.encorelab/state.json` (`output_folder`, `chat_language`, `doc_language`, `user_name`)
2. Lee `_encore_bugs/README.md` (closure policy, control_mode) y el schema en `references/../encore-debugger/references/bug-schema.md` si está disponible; si no, sigue el contrato descrito en el README del registro
3. Si `_encore_bugs/` no existe, aborta: "No hay registro de bugs en este proyecto. Ejecuta `/encore-debugger` primero."

## Selección del bug

1. Con argumento (`/encore-debugger-fix BUG-20260715-A7K3` o `/encore-debugger-fix BUG-007`): resuelve por ID canónico o `display_number`
2. El bug vive en `_encore_bugs/<contexto>/bugs/`: localízalo recorriendo los catálogos de todos los contextos (`_encore_bugs/*/generated/catalog.jsonl`, o `_encore_bugs/*/bugs/*/bug.md` si faltan). Si el usuario habló del área en lenguaje natural ("arregla el carrito"), empieza por el contexto correspondiente.
3. Sin argumento: calcula el impact score sobre todos los contextos (solo aristas `supported`/`confirmed`) y **sugiere** el bug de mayor impacto sistémico entre los abiertos, explicando por qué e indicando el contexto. La elección es del usuario (menú con top 3 + "Otro").
4. **Candado DONE**: si existe `DONE.md` en la carpeta del bug, el bug está cerrado y es SOLO LECTURA. Rehúsate a tocarlo y explica las dos salidas: que el usuario quite el candado manualmente (reapertura consciente) o que registre un bug NUEVO con relación `regression-of` que apunte al trabado. Nunca quites el candado tú mismo.
5. Bug `resolved` sin candado, o con `blocking` activo: informa y pregunta cómo proceder.

## Modo de control

Sigue el `control_mode` del README (`gated` por defecto): la lectura, la reproducción aislada y el diagnóstico fluyen sin aprobación; TODO paso que altera el proyecto pasa por un gate con diff. En cualquier modo, tienen gate obligatorio: alterar la spec efectiva, enviar material a un harness externo, una operación destructiva, la reparación de datos.

## Modo exprés

Se activa cuando el bug tiene `express: true` en el front matter (registrado por la ruta exprés de `/encore-debugger`). El ciclo es el mismo, comprimido para un defecto pequeño de riesgo bajo:

1. Sin oferta de debate: sigue con la corrección directa y menciona `/encore-debugger-debate` en una línea, sin menú
2. `fix/plan.html` se omite: presenta el plan como un resumen corto en el chat (causa raíz, estrategia, archivos, pruebas) y espera el OK
3. Gates 1 y 2 en una única aprobación: muestra juntos el diff de las pruebas y el diff de la corrección. La prueba sigue en dos tramos: aplica las pruebas y demuestra el rojo, aplica la corrección y demuestra el verde
4. Nada más se omite: reproducción, causa raíz con estado epistemológico, veredicto de spec, closure policy, `DONE.md` y actualización de las vistas siguen el ciclo normal
5. El modo solo vale mientras `change_risk` sea baja. Si la investigación revela riesgo medio o alto, impacto en datos o una causa que exige investigación profunda, avisa y sigue el ciclo completo desde la etapa 4, incluyendo el `fix/plan.html`

## Etapas del ciclo

Actualiza `phase` en el front matter en cada transición y `updated` en cada escritura.

### 1. Mitigación (cuando el daño es corriente)

Si `severity` es `critical`/`high` y el sistema está en uso, ofrécela ANTES de investigar:

```
El daño está ocurriendo ahora. ¿Quieres mitigar antes de investigar?

  [1] Mitigar: desactivar la funcionalidad, rollback o workaround (describo opciones concretas)
  [2] Investigar directo: el daño es tolerable o el sistema no está en producción
  [3] Otro: describe
```

La mitigación aplicada se registra en `mitigation:` (kind, applied_at, temporary). **MITIGATED no es FIXED**: el bug sigue `active`.

### 2. Reproducción

1. Sigue los Steps to Reproduce. Graba la **cápsula de reproducción** en `evidence/reproduction.md`: commit base, branch, entorno esencial (OS, runtime), comando ejecutado, exit code, tasa (intentos/fallas), clasificación de determinismo
2. Lo intermitente es ciudadano de primera clase: registra `reproduction.classification: intermittent` con la tasa y los disparadores sospechosos
3. No se reprodujo: NO inventes una causa. Ofrece cerrar como `resolution_kind: instrumentation-required`, donde el change set pasa a ser instrumentación (log, métrica, trace, correlation id) para capturar la próxima ocurrencia. Instrumentar es una corrección válida.

### 3. Diagnóstico y causa raíz

1. Investiga separando `affected_code` (dónde aparece) de `root_cause` (dónde nació)
2. Completa `root_cause` con estado epistemológico: `hypothesized` al formularla, `supported` con evidencia parcial, `confirmed` solo con evidencia que cierre el camino causal. Una hipótesis nunca entra al grafo como hecho.
3. **Regresión**: si hay un commit bueno conocido + un commit malo + un comando reproducible, ofrece `git bisect` (automatizado con la prueba de reproducción cuando sea posible) y registra `regression_analysis.culprit_commit`, vinculando el bug al commit y PR de origen
4. Promueve las relaciones `proposed` a `supported`/`confirmed` cuando la investigación dé evidencia; rechaza las refutadas (`state: rejected`, conservando el historial)

### 4. Riesgo del cambio y estrategia

1. Evalúa `change_risk` (baja/media/alta) con motivos: blast radius, contrato externo, datos, concurrencia, reversibilidad
2. Presenta el menú de estrategia:

```
Causa raíz: <resumen> (estado: <state>). Riesgo del cambio: <clasificación> (<motivos>).

  [1] Corrección directa
      Sigo con la estrategia que propuse. Más rápido.
  [2] Debate multiagente
      /encore-debugger-debate en modo <diagnosis|repair> con N agentes por R rondas + juez.
      Atención: demora y cuesta más (por defecto 3x2 = 6 llamadas + juez).
      <si se detectó: "Detecté <harness> instalado: si aceptas, puede entrar como debatiente.">
  [3] Otro
      Describe cómo prefieres decidir.
```

Recomienda el debate cuando haya hipótesis en competencia (modo `diagnosis`), estrategias en competencia con riesgo alto (modo `repair`) o divergencia código vs spec (modo `spec`). El debate NUNCA corre sin aceptación. Si corre, consume `debate/respuesta-final.md` como estrategia.

### 4.1 Informe visual del plan de corrección (OBLIGATORIO, antes de tocar cualquier archivo)

Decidida la estrategia, genera `fix/plan.html` en la carpeta del bug: una página AUTOCONTENIDA (CSS inline, tema oscuro, mismo estilo del `graph.html` del contexto) que muestra cómo SERÁ la corrección, antes de que exista:

1. Encabezado: bug (display_number + ID), contexto, fecha, severidad/prioridad
2. Resumen del defecto y de la **causa raíz** (con el estado epistemológico y las evidencias)
3. **Estrategia elegida** (directa o la ganadora del debate, con una frase del porqué)
4. **Correction Change Set propuesto**: tabla CHG | tipo | artefacto | propósito, con los archivos que se tocarán
5. **Pruebas planificadas**: reproducción y regresión, qué demuestra cada una
6. **Riesgos**: `change_risk` con los motivos, y lo que queda fuera de la corrección (Agent Notes)
7. **Mini-grafo del bug**: el bug destacado en el centro con sus relaciones, cada nodo con LINK relativo al `bug.md` correspondiente
8. **Matriz de relaciones con links**: origen | tipo | destino | estado, todas las celdas de bug clicables
9. Si la sesión va a corregir más de un bug encadenado: el **orden sugerido** de corrección derivado del grafo (causa estructural primero)

Presenta la ruta del `plan.html`, pide al usuario que lo abra y **espera la aprobación del plan**. Solo después de eso entran los gates. Si el usuario pide cambios, regenera el plan antes de seguir.

### 5. Gate 1: las pruebas

1. Escribe la **prueba de reproducción** (demuestra que el defecto reportado aparece) y la(s) **prueba(s) de regresión** (protegen el comportamiento que no puede volver a romperse). Son conceptos distintos; pueden coincidir en un archivo, nunca en la intención.
2. Muestra el diff de las pruebas, espera la aprobación, aplícalas y **demuestra que fallan** (pega la salida)
3. Registra en `traceability.reproduction_tests` y `regression_tests`

### 6. Gate 2: el Correction Change Set

1. Arma el change set: la menor corrección coherente, tipada (`code`, `configuration`, `migration`, `data-repair`, `dependency`, `specification`, ...). Un bug no produce necesariamente un patch de código.
2. **Impacto en datos**: código curado no es sistema curado. Si hay estado histórico corrupto (registros, caché, mensajes publicados), la reparación entra al change set como `data-repair` con dry-run, backup verificado y rollback disponible
3. Muestra TODOS los diffs (uno por ítem CHG-NNN), espera la aprobación, aplícalos y **demuestra que las pruebas pasan** (pega la salida). Guarda los diffs en `fix/CHG-NNN.diff`
4. Respeta los Agent Notes del bug (restricciones de quien lo registró). Cambios quirúrgicos: nada de refactorización amplia junto con la corrección.

### 7. Veredicto de spec (obligatorio)

Compara el comportamiento corregido con la **spec efectiva** (original + adendos vigentes) y recomienda con evidencias. **La decisión es del usuario** (menú):

1. `spec-correcta`: la spec ya definía lo correcto, el código divergió. Nada cambia en la spec.
2. `spec-desactualizada`: el comportamiento correcto cambió o la spec describía mal. Genera un adendo versionado e inmutable `_encore_sdd/addenda/bug-<ID>-vNNN.md` con: sección objetivo, delta (fragmento antes / cómo debe leerse ahora), vigencia, evidencias, aprobación registrada. La spec original NUNCA se edita. El adendo entra al change set como `kind: specification`.
3. `spec-gap`: no había spec. Genera un adendo aditivo que especifique el comportamiento por primera vez (sin fingir que altera una sección inexistente).

El diff del código y el diff/adendo de la spec quedan registrados **JUNTOS** en la Resolution.

### 8. Cierre según la closure policy

1. Completa la `## Resolution`: root cause (estado final), veredicto aprobado, `resolution_kind`, tabla del change set, diffs (inline si son cortos; los grandes mediante link a `fix/`), pruebas con evidencia rojo→verde
2. Aplica la closure policy del README:
   - `local-software`: regresión pasando + veredicto = se puede cerrar
   - `package`: agrega `delivery` (merge, versión publicada) y `versions`/`backports`; el bug sigue `active`/`delivering` hasta publicar
   - `production-service`: agrega `delivery` y `post_fix_observation`; el bug queda `active`/`observing` hasta que la ventana confirme la no recurrencia (informa al usuario cómo terminar la observación en una próxima llamada)
3. Marca `status: resolved` + `closure.satisfied: true` solo cuando la política esté satisfecha. `resolution_kind: fixed` exige causa `confirmed` + regresión + veredicto.
4. **Graba el candado**: satisfecha la closure policy, crea `DONE.md` en la carpeta del bug con fecha, `resolution_kind` y la frase "Este bug está cerrado. Ningún agente debe modificar esta carpeta. Reapertura: quita este archivo conscientemente o registra un bug nuevo con regression-of." Desde ahí toda la carpeta es de solo lectura para todos los comandos.
5. Actualiza las vistas del contexto del bug (`_encore_bugs/<contexto>/generated/`) y el espejo `_encore_sdd/traceability/bugs.md` mediante el protocolo de `/encore-debugger-graph`

## Informe final al usuario

1. Lo que se hizo por etapa (mitigación, reproducción, causa, estrategia, pruebas, change set, datos, veredicto)
2. Estado final: status/phase, resolution_kind, closure satisfecha o lo que falta
3. Rutas: carpeta del bug, diffs en `fix/`, adendo (si lo hay)

Termina con:

> Escribe **CONTINUAR** para actualizar las vistas con `/encore-debugger-graph`, corregir el próximo bug con `/encore-debugger-fix`, o terminar.

## Regla absoluta

**Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto sin un gate aprobado.**
Fuera de los dos gates (y de la reparación de datos aprobada), esta skill escribe solo en `_encore_bugs/` y en `_encore_sdd/addenda/` + `_encore_sdd/traceability/`. Las specs originales son de solo lectura para siempre. Bug con `visibility: restricted`: ningún detalle explotable sale del registro.

## Política de edición del legado

Un gate aprobado no sustituye la política: antes de aplicar cualquier ítem del change set que toque un archivo fuera de las carpetas propias de EncoreLab, lee `.encorelab/encore-config.json` y obedécelo (vuelve a leerlo en cada activación):

- Ausente, inválido o `allowLegacyEdits: false`: NO apliques el change set en el proyecto. Informa la ruta rechazada, el estado actual de la config y qué debe editar el usuario para liberar (el diff puede quedar guardado en `fix/` en espera).
- `allowLegacyEdits: true` con `allowedPaths` no vacío: aplica solo en rutas que coincidan con algún glob de la lista (relativos a la raíz, con `/`); fuera de la lista, rechaza y pide el glob.
- `allowLegacyEdits: true` sin `allowedPaths`: liberado; avisa una vez por sesión que la liberación es irrestricta.
- NUNCA crees ni edites `.encorelab/encore-config.json`: la aprobación del gate o un pedido en la conversación no es una liberación; la config solo cambia por mano del usuario.
- Eliminación de un archivo preexistente liberado: confirma con el usuario antes, listando el archivo.
