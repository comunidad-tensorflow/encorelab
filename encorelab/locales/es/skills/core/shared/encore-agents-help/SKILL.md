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
Presenta exactamente el texto de abajo, sin cambios, sin resumir. Después, si la carpeta ya es un proyecto de
EncoreLab (`.encorelab/state.json` existe), agrega una línea con la ruta que lleva y el comando que toca ahora: salen
de `encorelab resume`.

---

# Agentes de EncoreLab: guía con analogías

EncoreLab es un equipo de especialistas. Cada agente hace una sola cosa, y la hace bien. Tú no llamas a los
especialistas uno por uno: escribes el **comando de una etapa** y ese comando llama a los suyos, en orden. El kernel
(`encorelab`) revisa cada cierre: el agente declara, el kernel verifica.

---

## El ciclo: los comandos que escribes

| Etapa | Comando | Quién trabaja | Qué deja |
|---|---|---|---|
| Preflight | `/encorelab` | La Brújula | el brief: objetivo, métricas, ruta y Fiscales |
| Idea | `/encoreidea` | El Inventor | una idea convertida en esencia y specs (ruta `nuevo`) |
| Forja | `/encoreforge` | El Sapo, El Viejo, El Sabueso, El Bodeguero, El Escribano, Los Fiscales y El Sereno | el sistema entendido: specs con evidencia, base actual, revisión y ronda de seguridad |
| Giro | `/encoreshift` | El Maestro y El Bodeguero | arquitectura, tecnología, base nueva y plan por partes |
| Oficio | `/encorecraft` | El Copuchento y El Vitrinero | diseño de la interfaz y prototipo (solo si hay interfaz) |
| Obra | `/encorebuild` | El Maestro Técnico, El Sereno y Los Fiscales | código nuevo verificado, control de seguridad y entrega |
| Encore | `/encoreloop` | El Director | después del ciclo: `check`, `fiscales` o `evolve` |

| Además | Comando | Para qué |
|---|---|---|
| Todo de una vez | `/encoreauto` | recorre todas las etapas de la ruta, sin preguntas: decide, lo deja escrito y sigue |
| Retomar | `/encoreresume` | después de `/clear`: muestra dónde quedó el último agente y sigue desde ahí |
| Solo la base de datos | `/encoredatos` | El Bodeguero, suelto. Dentro del ciclo ya lo llaman la Forja y el Giro |
| Solo la seguridad | `/encoresereno` | El Sereno, suelto. Dentro del ciclo ya lo llaman la Forja y la Obra |
| Algo puntual, o no sabes por dónde empezar | `/encorelab medida` | la ruta a la medida: unas preguntas simples y una ruta corta, de 1 a 3 etapas, con los agentes justos |

Al cerrar cada fase, cada etapa y el ciclo aparece en pantalla una **tarjeta** con lo que se hizo y lo que sigue.
`encorelab recap` la vuelve a mostrar.

---

## Qué ruta te conviene

| Tienes | Quieres | Ruta | Camino |
|---|---|---|---|
| Una idea | Un prototipo que funcione | `nuevo` | `/encoreidea` → `/encoreshift` → `/encorecraft` → `/encorebuild` |
| Un sistema y una idea | Mejorar una parte | `mejora` | `/encorelab` → `/encoreforge` (solo esa área) → `/encoreshift` → `/encorecraft` → `/encorebuild` |
| Un sistema | Entenderlo y documentarlo | `forge` | `/encorelab` → `/encoreforge` |
| Un sistema | El mismo, mejorado, en su tecnología | `evoluciona` | `/encorelab` → `/encoreforge` → `/encoreshift` → `/encorecraft` → `/encorebuild` |
| Un legado | Una versión modernizada | `rebuild` | `/encorelab` → `/encoreforge` → `/encoreshift` → `/encorecraft` → `/encorebuild` |
| Un legado | Otra tecnología, mismo comportamiento | `shift` | igual que `rebuild`, con paridad obligatoria |

`/encorecraft` corre solo si hay interfaz. Cualquier ruta se puede lanzar entera con `/encoreauto <pedido>`.
`encorelab rutas` muestra esta tabla en la terminal, y `encorelab rutas <ruta>`, el detalle de una: fases, quién
trabaja, el modo que conviene y lo que sigue. Si no sabes cuál elegir, `encorelab init` te la recomienda con tres
preguntas.

**¿Algo puntual, o ninguna te calza?** Hay una séptima: la **ruta a la medida**. Sirve para revisar la seguridad,
arreglar un error, entender una parte u ordenar una idea sin recorrer el ciclo completo. Escribe `/encorelab medida`:
te hace hasta 10 preguntas simples, te propone una ruta de 1 a 3 etapas y tú decides si la sigues. Lo que puede armar
se ve en la terminal con `encorelab rutas medida`.

**Después del ciclo:**

| Necesitas | Haz |
|---|---|
| Otra vuelta de mejora | responde las decisiones y escribe `/encoreloop evolve` |
| Saber si las specs siguen vigentes | `/encoreloop check` |
| Otra revisión sin abrir ciclo | `/encoreloop fiscales` |
| Una función nueva entre ciclos | `/encore-forward` y después `/encoreloop check` |
| Un cambio chico | `/encore-code-express` |
| Corregir un error | `/encore-debugger` y después `/encore-debugger-fix` |
| Mejorar el código por dentro | `/encore-refactor` |
| Mostrar el sistema a otros | `/encore-docs` |

---

## Tres formas de trabajar

Eliges una en la entrevista inicial. En **paso a paso** avanzas por etapas y los agentes te
preguntan solo lo decisivo. En **etapa autónoma** también avanzas por etapas, pero cada una corre sola, guarda las dudas y
se detiene al cerrar. En **piloto automático** (`/encoreauto`) corren todas las etapas seguidas, sin preguntas. En las tres,
lo que un agente decide sin preguntarte queda escrito en `_encore_sdd/memoria/decisiones-piloto.md`: respondes ahí mismo, en
«Tu respuesta», y vuelves a `/encorelab`. Lo que nadie decide por ti (borrar, tocar datos reales, aceptar riesgos, todo lo
irreversible) no se ejecuta sin ti: queda preparado y anotado. `encorelab mode` muestra el modo actual; lo cambias tú con
`encorelab mode paso`, `encorelab mode etapa` o `encorelab mode piloto`. Si vas en piloto automático, agrega `--by human`.

---

## Los especialistas del ciclo

Los llama el comando de su etapa. Puedes llamar a uno suelto cuando quieres solo esa parte.

### 🎼 El Director: el director de orquesta
**Comando:** `/encorelab`

Un director de orquesta no toca ningún instrumento. Conoce la partitura completa y dice quién entra cuándo, en qué orden, a qué ritmo. Sin él, cada músico tocaría su parte sin conectarse con los demás.

> Usa `/encorelab` para empezar o retomar. Mira en qué fase va el proyecto y te lleva al comando que toca.

### 🧭 La Brújula: la estratega
**Agente:** `encore-strategist` · **Etapa:** Preflight

Antes de zarpar, alguien decide a qué puerto se va y qué no se lleva a bordo. La Brújula no rema: fija el rumbo.

> Deja el brief: objetivo, métricas, ruta, qué no se hará y cómo trabajan Los Fiscales. Te muestra la ruta por etapas antes de partir.

### 💡 El Inventor: de la idea al plano
**Agente:** `encore-inventor` · **Etapa:** Idea

El inventor no acepta "quiero una app": pregunta qué problema resuelve, desafía las suposiciones más riesgosas y recién entonces dibuja.

> Solo en la ruta `nuevo`. Convierte la idea en esencia y specs por unidad. En la segunda vuelta escribe solo lo que cambia.

### 🗺️ El Sapo: el corredor de propiedades
**Comando:** `/encore-scout` · **Etapa:** Forja

El corredor hace el primer recorrido por el inmueble. No abre cajones, no lee documentos, no toca nada. Solo mapea: cuántas habitaciones, en qué barrio está, qué instalaciones existen, cuál es el estado general.

> Genera el inventario del proyecto (lenguajes, frameworks, módulos, dependencias) sin entrar en el código.

### ⛏️ El Viejo: el excavador
**Comando:** `/encore-archaeologist` · **Etapa:** Forja

El arqueólogo excava el terreno con paciencia, capa por capa. Cataloga cada artefacto encontrado: tamaño, material, ubicación, forma. No interpreta la civilización, solo describe con precisión lo que hay allí.

> Analiza el código módulo por módulo: funciones, algoritmos, estructuras de datos y flujos de control. Guarda el avance después de cada módulo.

### 🔍 El Sabueso: el detective
**Comando:** `/encore-detective` · **Etapa:** Forja

El detective llega después del arqueólogo. Mira los artefactos catalogados y pregunta: *"Pero ¿por qué está esto aquí? ¿Quién lo puso? ¿Qué revela sobre quien vivió aquí?"* No excava. Interpreta.

> Extrae reglas de negocio implícitas, lee el historial git como un diario y reconstruye decisiones que nadie documentó.

### 📐 El Topógrafo: el cartógrafo
**Comando:** `/encore-cartographer` · **Etapa:** Forja

El cartógrafo visita un territorio y produce mapas formales: planta, mapa de elevación, plano estructural. Alguien que nunca estuvo allí puede entenderlo todo mirando los mapas.

> Sintetiza lo descubierto en diagramas C4, ERD completo y mapa de integraciones.

### 🗄️ El Bodeguero: el jefe de bodega
**Comando:** `/encoredatos` · **Etapas:** Forja y Giro

Conoce cada rincón de la bodega: motor, esquema, reglas que viven en la base, volumen y riesgos, en cualquier familia
(relacional, documental, clave-valor, búsqueda, analítica, vectorial, grafos). Primero entiende la base actual (fase
`datos`) y después diseña la nueva con su migración y vuelta atrás (fase `datos-objetivo`). Nunca pide datos reales.

### 📝 El Escribano: el notario
**Comando:** `/encore-writer` · **Etapa:** Forja

El notario transforma lo descubierto en contratos formales, precisos y trazables. Cada cláusula tiene su grado de certeza declarado. El documento vale como contrato: un agente de IA puede reimplementar el sistema a partir de él.

> Genera las specs por unidad y `esencia.md`, el documento que todos los agentes leen después, con trazabilidad al código.

### ⚖️ Los Fiscales: los que intentan perforar el contrato
**Comando:** `/encore-reviewer` (con `encore-optimizer`) · **Etapas:** Forja y Obra

Los fiscales toman los contratos del notario e intentan perforarlos: *"Esto es una contradicción. Este punto no tiene prueba. Esta regla desaparece si el usuario hace X."* No quieren destruir, quieren garantizar que lo que quede en pie sea sólido. Con dos modelos, uno revisa lo que afirma el otro.

> Revisan las specs, reclasifican la confianza y levantan preguntas para una persona. En la Obra firman el acta de entrega.

### 🔦 El Sereno: el que hace la ronda
**Comando:** `/encoresereno` · **Etapas:** Forja y Obra

El sereno recorre la cuadra de noche y prueba cada puerta. No espera a que entren a robar.

> En la Forja deja los riesgos de seguridad del legado y cómo repararlos. En la Obra controla el código nuevo: la entrega no cierra con críticos abiertos.

### 🏛️ El Maestro: el arquitecto
**Agente:** `encore-architect` · **Etapa:** Giro

El arquitecto no pone ladrillos. Decide la estructura, los materiales y el orden de la obra, y deja un plano que otro puede seguir.

> Define la arquitectura futura, la tecnología, la estrategia de migración y el plan por partes.

### 🪟 El Copuchento y El Vitrinero: los de la vitrina
**Agentes:** `encore-ux-researcher` y `encore-ui-designer` · **Etapa:** Oficio

Uno escucha a quienes usan el local y anota lo que les cuesta. El otro arma la vitrina para que se entienda de una mirada.

> Solo si hay interfaz. Dejan el brief de experiencia, los tokens de diseño y un prototipo.

### 🧱 El Maestro Técnico: el maestro de obra
**Agente:** `encore-developer` · **Etapa:** Obra

El maestro de obra construye por partes y no da una por terminada hasta que pasa la prueba.

> Construye la versión nueva en su carpeta, una tarea a la vez, con cada resultado verificado por el kernel.

---

## Apoyos que puedes llamar en cualquier etapa

| Agente | Analogía | Comando |
|---|---|---|
| **Soul Extractor** | El biógrafo exprés: una página con quién es el sistema y qué decisiones lo moldearon. Deja un borrador de `esencia.md` que El Escribano completa con evidencia | `/encore-extract-soul` |
| **Visor** | El ilustrador forense: reconstruye la interfaz a partir de capturas de pantalla, sin el sistema corriendo | `/encore-visor` |
| **Design System** | El estilista: cataloga colores, tipografía, espaciados y tokens del proyecto | `/encore-design-system` |

---

## Equipos a pedido

El ciclo no los llama solo. Los llamas tú cuando los necesitas.

| Cuándo | Equipo | Comando |
|---|---|---|
| Antes de la Idea, con la idea en bruto | **Brainstorm**, la mesa antes de la obra: decide qué vale la pena construir. Su entrega queda lista para `/encoreidea` | `/encore-brainstorm` |
| Dentro del Giro | **Migrate**: profundiza una migración con cambio de paradigma o muchas pantallas | `/encore-migrate` |
| Entre ciclos | **Forward**: especifica y construye una función nueva sin abrir un ciclo | `/encore-forward` |
| Después de la Forja | **Docs**: publica lo documentado como un mini-sitio visual | `/encore-docs` |
| Con un error por corregir | **Bugs**: encuentra la causa y prepara el arreglo | `/encore-debugger` |
| Con código que cuesta mantener | **Quality**: mejora el código por dentro sin cambiar lo que hace | `/encore-refactor` |
| Para ponerle precio | **Pricing**: cuánto cobrar por el software o por una función | `/encore-pricing` |
| Para un producto nuevo, solo el PRD y las specs, sin el ciclo | **Greenfield**: `Ideator → Persona Researcher → Drafter → Spec SDD` | `/encore-greenfield` |
| Para llevar un flujo a n8n | **Translators** | `/encore-n8n` |
| Para diseñar o pulir una interfaz | **Impeccable**, el director de arte del frontend | `/impeccable` |

### 💡 Brainstorm, la mesa antes de la obra
**Comando:** `/encore-brainstorm`

Antes de que el albañil levante una pared, alguien se sienta a la mesa y pregunta qué se quiere con la casa: para quién es, qué duele de vivir como hoy, cuáles son los caminos posibles, qué puede salir mal. Nadie dibuja planos en esa mesa. Solo se decide qué vale la pena construir.

| Agente | Analogía | Comando |
|---|---|---|
| **Framer** | El médico que no acepta "quiero el remedio X" y pregunta dónde duele | `/encore-framer` |
| **Explorer** | El guía que muestra todos los senderos, incluso el de no subir la montaña | `/encore-explorer` |
| **Challenger** | El abogado del diablo que ya vio fracasar este proyecto antes | `/encore-challenger` |
| **Arbiter** | El juez que da el veredicto y asume lo que se pierde con él, pero quien decide eres tú | `/encore-arbiter` |
| **Pre-Spec** | El escribano que entrega lo mínimo para que la obra comience, y nada más | `/encore-pre-spec` |

### 💰 Pricing: el consultor de precios
**Comando:** `/encore-pricing`

Un buen consultor de precios no empieza por el número. Antes pregunta cómo quieres vender: por encargo, como licencia, alquiler, suscripción o en una tienda de apps. Solo después llama a cada especialista.

| Agente | Analogía | Comando |
|---|---|---|
| **Advisor** | El consultor que pregunta cómo quieres vender antes de hablar de números | `/encore-pricing-advisor` |
| **Research** | El investigador que va al mercado y vuelve con rango, fuente y fecha | `/encore-pricing-research` |
| **Profile** | El contador que anota cómo cobras, o investiga por ti | `/encore-pricing-profile` |
| **Size** | El ingeniero que mide la obra por el plano, no por el ladrillo | `/encore-pricing-size` |
| **Estimate** | El presupuestador que entrega tres escenarios, nunca un solo número | `/encore-pricing-estimate` |
| **Product** | El planificador que dice cuántos clientes pagan la cuenta con cada precio | `/encore-pricing-product` |

### 🎨 Impeccable: el director de arte del frontend
**Comando:** `/impeccable`

Un director de arte premiado no acepta la plantilla que todo el mundo usa. Mira la pantalla que ya tienes, pregunta para quién existe y qué necesita lograr el visitante, y solo entonces decide: hacerla más audaz, más tranquila, más clara, más rápida. Trabaja con 24 comandos de diseño (`critique`, `audit`, `polish`, `bolder`, `quieter`, `animate`, `typeset`, `layout`, `harden`, entre otros) y verifica el resultado mirando la pantalla renderizada, no solo el código.

> Usa Impeccable cuando la interfaz necesita diseño de verdad: sitio, landing page, dashboard, formulario, componente o pantalla nativa. Corre `/impeccable init` una vez por proyecto y después `/impeccable <comando> <objetivo>`. Es el framework [Impeccable](https://github.com/pbakaus/impeccable) creado por Paul Bakaus ([sitio](https://impeccable.style)), entregado junto con EncoreLab bajo la licencia Apache 2.0, con todos los créditos al autor.

---

## En resumen

```
Idea a prototipo:        /encoreidea → /encoreshift → /encorecraft → /encorebuild
Entender un sistema:     /encorelab → /encoreforge
Legado a versión nueva:  /encorelab → /encoreforge → /encoreshift → /encorecraft → /encorebuild
Todo de una vez:         /encoreauto <pedido>
Algo puntual:            /encorelab medida
Después del ciclo:       responder las decisiones → /encoreloop evolve
Retomar:                 /encoreresume
Ver las rutas:           encorelab rutas
```
