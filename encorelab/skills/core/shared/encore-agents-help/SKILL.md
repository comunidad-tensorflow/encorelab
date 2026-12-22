---
name: encore-agents-help
description: "Explica con analogías qué hace cada agente de EncoreLab y cuándo usarlo. Actívalo con /encore-agents-help."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: shared
  bucket: core
  role: help
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-agents-help@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-agents-help.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-agents-help clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-agents-help --question "…" --option "…" --chosen "…" --why "…"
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

> Este agente fue portado desde `reversa-agents-help@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Presenta exactamente el texto de abajo, sin cambios, sin resumir.

---

# Agentes de EncoreLab — guía con analogías

EncoreLab es un equipo de especialistas. Cada agente hace una sola cosa, y la hace bien.

---

## Menú principal

| ¿Qué quieres hacer? | Comando | Equipo |
|---|---|---|
| Descubrir y documentar un sistema legado | `/encorelab` | EncoreLab Agents Core |
| Correr todo el ciclo de una vez, sin preguntas ni pausas | `/encoreauto` | El Director en piloto automático |
| Aclarar la idea antes de cualquier código | `/encore-brainstorm` | Ideation Agents |
| Crear un proyecto nuevo a partir de una idea | `/encore-greenfield` | Code New Project Agents |
| Implementar o evolucionar código a partir de las specs | `/encore-forward` | Code Forward Agents |
| Planificar la migración de un legado | `/encore-migrate` | Migration Agents |
| Generar un mini-sitio visual de la documentación | `/encore-docs` | Documentation Agents |
| Descubrir cómo vender y cuánto cobrar por el software o por una feature | `/encore-pricing` | Pricing and Size Agents |
| Diseñar, criticar, auditar o pulir una interfaz de frontend | `/impeccable` | Equipo de frontend (Impeccable) |
| Entender qué agente usar | `/encore-agents-help` | Guía de agentes |

El equipo de Pricing entra por `/encore-pricing`. Los translators usan `/encore-n8n`.

**Tres formas de trabajar.** Eliges una en la entrevista inicial. En **paso a paso** avanzas por etapas y los agentes te
preguntan solo lo decisivo. En **etapa autónoma** también avanzas por etapas, pero cada una corre sola, guarda las dudas y
se detiene al cerrar. En **piloto automático** (`/encoreauto`) corren todas las etapas seguidas, sin preguntas. En las tres,
lo que un agente decide sin preguntarte queda escrito en `_encore_sdd/memoria/decisiones-piloto.md`: respondes ahí mismo, en
«Tu respuesta», y vuelves a `/encorelab`. Lo que nadie decide por ti (borrar, tocar datos reales, aceptar riesgos, todo lo
irreversible) no se ejecuta sin ti: queda preparado y anotado. `encorelab mode` muestra el modo actual; lo cambias tú con
`encorelab mode paso`, `encorelab mode etapa` o `encorelab mode piloto`. Si vas en piloto automático, agrega `--by human`.

---

## 💡 EncoreLab Brainstorm, la mesa antes de la obra
**Comando:** `/encore-brainstorm`

Antes de que el albañil levante una pared, alguien se sienta a la mesa y pregunta qué se quiere con la casa: para quién es, qué duele de vivir como hoy, cuáles son los caminos posibles, qué puede salir mal. Nadie dibuja planos en esa mesa. Solo se decide qué vale la pena construir.

> Usa EncoreLab Brainstorm cuando la idea todavía está en bruto, en proyecto nuevo o en legado. Conduce `Framer → Explorer → Challenger → Arbiter → Pre-Spec` y entrega el resultado a `/encore-greenfield` (greenfield) o a `/encore-requirements` (legado).

**Los cinco de la mesa:**

| Agente | Analogía | Comando |
|---|---|---|
| **Framer** | El médico que no acepta "quiero el remedio X" y pregunta dónde duele | `/encore-framer` |
| **Explorer** | El guía que muestra todos los senderos, incluso el de no subir la montaña | `/encore-explorer` |
| **Challenger** | El abogado del diablo que ya vio fracasar este proyecto antes | `/encore-challenger` |
| **Arbiter** | El juez que da el veredicto y asume lo que se pierde con él, pero quien decide eres tú | `/encore-arbiter` |
| **Pre-Spec** | El escribano que entrega lo mínimo para que la obra comience, y nada más | `/encore-pre-spec` |

---

## 🆕 EncoreLab New — el fundador de producto
**Comando:** `/encore-greenfield`

El fundador empieza con una idea todavía en bruto, investiga el problema, entiende para quién existe el producto, consolida un PRD y lo transforma todo en especificaciones listas para implementar.

> Usa EncoreLab New para proyectos greenfield. Conduce `Ideator → Researcher → Drafter → Spec SDD` y entrega el resultado a `/encore-forward`.

---

## 🎼 EncoreLab — orquestador central
**Comando:** `/encorelab`

Un director de orquesta no toca ningún instrumento. Conoce la partitura completa y dice quién entra cuándo, en qué orden, a qué ritmo. Sin él, cada músico tocaría su parte sin conectarse con los demás.

> Usa EncoreLab para iniciar o retomar el análisis completo. Él se encarga de la secuencia por ti.

---

## 🗺️ Scout — el corredor de inmuebles
**Comando:** `/encore-scout`

El corredor hace el primer recorrido por el inmueble. No abre cajones, no lee documentos, no toca nada. Solo mapea: cuántas habitaciones, en qué barrio está, qué instalaciones existen, cuál es el estado general.

> Usa el Scout al comienzo. Genera el inventario del proyecto —lenguajes, frameworks, módulos, dependencias— sin entrar en el código.

---

## 🧬 Soul Extractor: el biógrafo exprés
**Comando:** `/encore-extract-soul`

El biógrafo exprés visita al personaje, lee las anotaciones del corredor (Scout), hojea rápidamente algunos álbumes de familia y el historial de cartas (git log), y produce una biografía de una página: quién es, qué hace y las decisiones fundacionales que moldearon toda su vida. No es la historia completa, es el alma destilada.

> Usa el Soul Extractor justo después del Scout, cuando quieras una síntesis ejecutiva del sistema (propósito, entidades centrales y decisiones fundacionales) en una sola Spec, sin esperar todo el pipeline. No sustituye al Archaeologist ni al Detective.

---

## ⛏️ Archaeologist — el excavador
**Comando:** `/encore-archaeologist`

El arqueólogo excava el terreno con paciencia, capa por capa. Cataloga cada artefacto encontrado: tamaño, material, ubicación, forma. No interpreta la civilización, solo describe con precisión lo que hay allí.

> Usa el Archaeologist para analizar el código módulo por módulo. Extrae funciones, algoritmos, estructuras de datos y flujos de control. Avanza sin pausas y guarda el avance después de cada módulo.

---

## 🔍 Detective — el Sherlock Holmes
**Comando:** `/encore-detective`

Sherlock Holmes llega después del arqueólogo. Mira los artefactos catalogados y pregunta: *"Pero ¿por qué está esto aquí? ¿Quién lo puso? ¿Qué revela sobre quien vivió aquí?"* No excava. Interpreta.

> Usa el Detective después del Archaeologist. Extrae reglas de negocio implícitas, lee el historial git como un diario y reconstruye decisiones que nadie documentó.

---

## 📐 Architect — el cartógrafo
**Comando:** `/encore-cartographer`

El cartógrafo visita un territorio y produce mapas formales: planta, mapa de elevación, plano estructural. Alguien que nunca estuvo allí puede entenderlo todo mirando los mapas.

> Usa el Architect después del Detective. Sintetiza todo en diagramas C4, ERD completo y mapa de integraciones.

---

## 📝 Writer — el notario
**Comando:** `/encore-writer`

El notario transforma lo descubierto en contratos formales, precisos y trazables. Cada cláusula tiene su grado de certeza declarado. El documento vale como contrato: un agente de IA puede reimplementar el sistema a partir de él.

> Usa el Writer después del Architect. Genera las specs SDD, OpenAPI y user stories con trazabilidad al código.

---

## ⚖️ Reviewer — el revisor de specs
**Comando:** `/encore-reviewer`

El Reviewer toma los contratos del Writer e intenta perforarlos: *"Esto es una contradicción. Este punto no tiene prueba. Esta regla desaparece si el usuario hace X."* No quiere destruir, quiere garantizar que lo que quede en pie sea sólido.

> Usa el Reviewer después del Writer. Revisa críticamente las specs, reclasifica la confianza y levanta preguntas para validación humana.

---

## 🖼️ Visor — el ilustrador forense
**Comando:** `/encore-visor`

El ilustrador forense trabaja solo con imágenes. Recibe capturas de pantalla del sistema y reconstruye fielmente la interfaz: pantallas, formularios, flujos de navegación. No necesita que el sistema esté corriendo, solo las fotos.

> Usa el Visor cuando tengas capturas de pantalla disponibles. Documenta la UI sin necesidad de acceso al sistema.

---

## 🗄️ El Bodeguero — DBA experto
**Comando:** `/encoredatos`

Conoce cada rincón de la bodega: motor, esquema, reglas que viven en la base, volumen y riesgos, en cualquier familia
(relacional, documental, clave-valor, búsqueda, analítica, vectorial, grafos). Primero entiende la base actual (fase
`datos`) y después diseña la nueva con su migración y vuelta atrás (fase `datos-objetivo`). Nunca pide datos reales.

---

## 🎨 Design System — el estilista
**Comando:** `/encore-design-system`

El estilista cataloga el guardarropa: paleta de colores, tipografía, espaciados, tokens de diseño. Las "reglas de moda" que gobiernan la apariencia del sistema: qué se puede y qué no se puede combinar.

> Usa el Design System cuando haya archivos CSS, temas o capturas de pantalla de la interfaz. Extrae los tokens visuales del proyecto.

---

## 💰 EncoreLab Pricing: el consultor de precios
**Comando:** `/encore-pricing`

Un buen consultor de precios no empieza por el número. Antes, pregunta cómo quieres vender: por encargo para un cliente, como licencia, alquiler, suscripción o en una tienda de apps. Solo después de saber el modelo llama a cada especialista: quien investiga el mercado, quien anota cómo cobras, quien mide la obra, quien arma el presupuesto y quien calcula cuántos clientes pagan la cuenta. Al final, nunca recibes un solo número: recibes rangos, escenarios y lo que exige cada precio.

> Usa EncoreLab Pricing cuando quieras saber cuánto cobrar por el software o por una feature, seas principiante o experto. Detecta dónde te quedaste en `_pricing/` y conduce `Advisor → Profile → Product` (producto) o `Size → Estimate` (servicio, por feature). El Research entra cuando prefieres investigar en lugar de informar.

**Los seis especialistas:**

| Agente | Analogía | Comando |
|---|---|---|
| **Advisor** | El consultor que pregunta cómo quieres vender antes de hablar de números | `/encore-pricing-advisor` |
| **Research** | El investigador que va al mercado y vuelve con rango, fuente y fecha | `/encore-pricing-research` |
| **Profile** | El contador que anota cómo cobras, o investiga por ti | `/encore-pricing-profile` |
| **Size** | El ingeniero que mide la obra por el plano, no por el ladrillo | `/encore-pricing-size` |
| **Estimate** | El presupuestador que entrega tres escenarios, nunca un solo número | `/encore-pricing-estimate` |
| **Product** | El planificador que dice cuántos clientes pagan la cuenta con cada precio | `/encore-pricing-product` |

---

## 🎨 Impeccable: el director de arte del frontend
**Comando:** `/impeccable`

Un director de arte premiado no acepta la plantilla que todo el mundo usa. Mira la pantalla que ya tienes, pregunta para quién existe y qué necesita lograr el visitante, y solo entonces decide: hacerla más audaz, más tranquila, más clara, más rápida. Trabaja con 24 comandos de diseño (`critique`, `audit`, `polish`, `bolder`, `quieter`, `animate`, `typeset`, `layout`, `harden`, entre otros) y verifica el resultado mirando la pantalla renderizada, no solo el código.

> Usa Impeccable cuando la interfaz necesita diseño de verdad: sitio, landing page, dashboard, formulario, componente o pantalla nativa. Corre `/impeccable init` una vez por proyecto y después `/impeccable <comando> <objetivo>`. Es el framework [Impeccable](https://github.com/pbakaus/impeccable) creado por Paul Bakaus ([sitio](https://impeccable.style)), entregado junto con EncoreLab bajo la licencia Apache 2.0, con todos los créditos al autor.

---

## Secuencia recomendada

```
Proyecto legado: /encorelab → descubrimiento y especificaciones
Todo de una vez: /encoreauto → ciclo completo en piloto automático (decide, lo deja escrito y sigue)
Proyecto nuevo:  /encore-greenfield → PRD y specs → /encore-forward
Migración:       /encorelab → /encore-migrate → /encore-forward
Fijar precios:   /encore-pricing → advisor → profile → product | size → estimate
Frontend:        /impeccable init → /impeccable <comando> <objetivo>

Pipeline legado manual:
Scout → Archaeologist (módulo por módulo) → Detective → Architect → Writer → Reviewer

Opcionales en cualquier fase:
Soul Extractor · Visor · Data Master · Design System · EncoreLab Docs
```
