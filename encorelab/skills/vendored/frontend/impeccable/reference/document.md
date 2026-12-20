<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

Genera un archivo `DESIGN.md` en la raíz del proyecto que capture el design system visual actual, para que los agentes de IA que generen pantallas nuevas se mantengan fieles a la marca.

DESIGN.md sigue la [especificación oficial del formato DESIGN.md](https://raw.githubusercontent.com/google-labs-code/design.md/main/docs/spec.md): un frontmatter YAML opcional con design tokens legibles por máquina, seguido de hasta ocho secciones markdown en un orden fijo. **Los tokens son normativos; la prosa aporta contexto sobre cómo aplicarlos.** Se pueden omitir secciones cuando no son relevantes, pero las presentes conservan el orden especificado. Usa los encabezados canónicos de abajo (se conservan en inglés a propósito) para que el archivo siga siendo portable entre herramientas compatibles con DESIGN.md.

## El frontmatter: schema de tokens

El frontmatter YAML es la capa legible por máquina. Es lo que valida el linter de Stitch y a partir de lo cual el panel live renderiza los tiles. Mantenlo ajustado; cada entrada debe corresponder a un token que el proyecto realmente use.

```yaml
---
name: <título del proyecto>
description: <eslogan de una línea>
colors:
  primary: "#b8422e"
  neutral-bg: "#faf7f2"
  # ...una entrada por cada color extraído; clave = slug descriptivo
typography:
  display:
    fontFamily: "Cormorant Garamond, Georgia, serif"
    fontSize: "clamp(2.5rem, 7vw, 4.5rem)"
    fontWeight: 300
    lineHeight: 1
    letterSpacing: "normal"
  body:
    # ...
rounded:
  sm: "4px"
  md: "8px"
spacing:
  sm: "8px"
  md: "16px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.neutral-bg}"
    rounded: "{rounded.sm}"
    padding: "16px 48px"
  button-primary-hover:
    backgroundColor: "{colors.primary-deep}"
---
```

Reglas que importan:

- **Las referencias a tokens** usan `{path.to.token}` (p. ej. `{colors.primary}`, `{rounded.md}`). Los componentes pueden referenciar primitivas; las primitivas no pueden referenciarse entre sí.
- **Los colores aceptan cualquier string de color CSS válido.** Hex es el valor por defecto recomendado por portabilidad, pero preserva un valor vigente `rgb()`, `hsl()`, `oklch()`, wide-gamut o de color mixto cuando sea la fuente normativa del proyecto. Nunca dividas la fuente de verdad sin una razón explícita.
- **Los sub-tokens de componente** se limitan a 8 props: `backgroundColor`, `textColor`, `typography`, `rounded`, `padding`, `size`, `height`, `width`. Sombras, movimiento, anillos de foco, backdrop-filter: nada de eso cabe. Llévalos en el sidecar (Paso 4b).
- **Las claves de escala son abiertas.** Usa los nombres que el proyecto ya use (`oxblood-deep`, `surface-container-low`). No los renombres a los valores por defecto de Material.
- **Las variantes son una convención de nombres, no schema.** `button-primary` / `button-primary-hover` / `button-primary-active` como claves hermanas.

## El cuerpo markdown: ocho secciones (orden canónico)

1. `## Overview`
2. `## Colors`
3. `## Typography`
4. `## Layout`
5. `## Elevation & Depth`
6. `## Shapes`
7. `## Components`
8. `## Do's and Don'ts`

Omite las secciones irrelevantes en lugar de llenarlas con reglas inventadas. Pon el layout responsivo en Layout, la profundidad en Elevation & Depth, el radio y el lenguaje de formas en Shapes, y el comportamiento por componente en Components. El formato preserva las secciones desconocidas, pero la nueva guía visual debe usar la estructura canónica siempre que encaje.

## Cuándo ejecutarlo

- New-work encontró un sistema visual vigente coherente pero ningún `DESIGN.md`.
- La primera implementación de un mundo nuevo está completa y sus decisiones provisionales necesitan carbonizarse (quedar fijadas).
- Un `DESIGN.md` existente está desactualizado (el diseño derivó).
- Antes de un gran rediseño, para capturar el estado actual como referencia.

Si ya existe un `DESIGN.md`, **no lo sobrescribas en silencio**. Muestra primero el archivo existente al usuario. Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. La elección es refrescar, sobrescribir o fusionar.

## Dos caminos

- **Modo scan** (por defecto): el proyecto tiene design tokens, componentes o salida renderizada. Extrae y luego confirma el lenguaje descriptivo. Úsalo cuando haya código que analizar.
- **Modo seed**: el proyecto está en preimplementación. Asegura que PRODUCT.md exista, luego reutiliza el workshop de mundo visual de new-work y escribe su seed direccional de DESIGN.md. Vuelve a ejecutar en modo scan cuando haya código.

Decide escaneando primero (Paso 1 del modo scan). Si el escaneo no encuentra tokens, ni archivos de componentes, ni un sitio renderizado, ofrece el modo seed; no cambies en silencio. `/impeccable document --seed` solicita el workshop de mundo de new-work, pero no autoriza reemplazar código coherente: cuando existe un sistema vigente, ofrece el modo scan o enruta una petición explícita de reemplazo de identidad a través de new-work.

## Modo scan (enfoque C: extraer automáticamente y luego confirmar el lenguaje descriptivo)

### Paso 1: Encontrar los assets de diseño

Busca en el código en orden de prioridad:

1. **CSS custom properties**: haz grep de las declaraciones `--color-`, `--font-`, `--spacing-`, `--radius-`, `--shadow-`, `--ease-`, `--duration-` en archivos CSS (normalmente `src/styles/`, `public/css/`, `app/globals.css`, etc.). Registra el nombre, el valor y el archivo donde está definido.
2. **Config de Tailwind**: si existe `tailwind.config.{js,ts,mjs}`, lee el bloque `theme.extend` en busca de colors, fontFamily, spacing, borderRadius, boxShadow.
3. **Archivos de tema CSS-in-JS**: styled-components, emotion, vanilla-extract, stitches; busca `theme.ts`, `tokens.ts` o equivalente.
4. **Archivos de design tokens**: `tokens.json`, `design-tokens.json`, salida de Style Dictionary, formato del W3C token community group.
5. **Biblioteca de componentes**: escanea los componentes principales de botón, tarjeta, input, navegación y diálogo. Anota sus APIs de variantes y estilos por defecto.
6. **Hoja de estilo global**: el archivo CSS raíz suele tener la tipografía base y las asignaciones de color.
7. **Salida renderizada visible**: si hay herramientas de automatización de navegador disponibles, carga el sitio en vivo y muestrea los estilos calculados de elementos clave (body, h1, a, button, .card). Esto captura valores que los tokens no recogen.

### Paso 2: Extraer automáticamente lo que se pueda extraer

Construye un borrador estructurado a partir de los tokens descubiertos. Para cada clase de token:

- **Colores**: agrúpalos en Primary / Secondary / Tertiary / Neutral (los roles derivados de Material que usa Stitch). Si el proyecto solo tiene un acento, exprésalo como Primary + Neutral; omite Secondary y Tertiary en lugar de inventarlos.
- **Tipografía**: mapea los tamaños y pesos observados a la jerarquía de Material (display / headline / title / body / label). Anota los stacks de font-family y la razón de la escala.
- **Elevación**: cataloga el vocabulario de sombras. Si el proyecto es plano y usa capas tonales en su lugar, es una respuesta válida; decláralo explícitamente.
- **Componentes**: para cada componente común (botón, tarjeta, input, chip, ítem de lista, tooltip, nav), extrae la forma (radio), la asignación de color, el tratamiento de hover/focus y el padding interno.
- **Layout + espaciado**: extrae la grilla, el contenedor, los breakpoints, el ritmo y el comportamiento de densidad hacia Layout.
- **Formas**: extrae el radio, las esquinas, los bordes, el recorte y el comportamiento de formas recurrentes hacia Shapes.

### Paso 2b: Preparar el frontmatter

A partir de los tokens extraídos automáticamente, redacta ahora el frontmatter YAML (lo escribirás al inicio de DESIGN.md en el Paso 4). Esta es la capa legible por máquina: lo que consumen el panel live y el linter de Stitch.

- **Colores**: una entrada por cada color extraído. Clave = slug descriptivo (`oxblood-deep`, `editorial-magenta`, no `blue-800`). Valor = el formato que el proyecto trate como canónico (OKLCH o hex; ver las reglas del frontmatter arriba). No dividas la fuente de verdad: un solo formato en el frontmatter, no redefinas el mismo token en la prosa con otro valor.
- **Tipografía**: una entrada por rol (`display`, `headline`, `title`, `body`, `label`). La tipografía es un objeto; incluye solo las props que sean reales para el proyecto (`fontFamily`, `fontSize`, `fontWeight`, `lineHeight`, `letterSpacing`, `fontFeature`, `fontVariation`).
- **Rounded / Spacing**: los pasos de escala que el proyecto realmente use, con las claves del nombre de escala que el proyecto use (`sm` / `md` / `lg`, o `surface-sm`, o pasos numéricos).
- **Componentes**: una entrada por variante (`button-primary`, `button-primary-hover`, `button-ghost`). Referencia las primitivas con `{colors.X}`, `{rounded.Y}`. Si una variante necesita una propiedad que el conjunto de 8 props de Stitch no cubre (sombra, anillo de foco, backdrop-filter), lleva el snippet completo en el sidecar.

Omite todo lo que el proyecto no tenga. Las claves de escala vacías o los tokens fabricados contaminan la spec.

### Paso 3: Pedir al usuario el lenguaje cualitativo

Lo siguiente requiere aporte creativo que no se puede extraer automáticamente. Pregúntalo en dos rondas estructuradas de no más de tres preguntas cada una (o el límite menor del harness), esperando entre rondas:

- **Creative North Star**: una única metáfora con nombre para todo el sistema ("The Editorial Sanctuary", "The Golden State Curator", "The Lab Notebook"). Ofrece 2-3 opciones que respeten la personalidad de marca de PRODUCT.md.
- **Voz del Overview**: adjetivos de ánimo, filosofía estética en 2-3 oraciones y cualquier anti-referencia visual confirmada.
- **Carácter del color** (para los colores extraídos automáticamente): nombres descriptivos ("Deep Muted Teal-Navy", no "blue-800"). Sugiere 2-3 opciones por cada color clave según el tono/saturación.
- **Filosofía de elevación**: plana/en capas/elevada. Si hay sombras, ¿su rol es ambiental o estructural?
- **Filosofía de componentes**: la sensación de botones, tarjetas e inputs en una frase ("tactile and confident" vs. "refined and restrained").

Lleva una línea de PRODUCT.md solo cuando sea un compromiso de marca duradero que realmente restrinja el sistema visual. La estrategia de página y los conceptos de superficie no pertenecen aquí.

### Paso 4: Escribir DESIGN.md

El archivo abre con el frontmatter YAML preparado en el Paso 2b (schema documentado al inicio de esta referencia), y luego el cuerpo markdown con la estructura canónica de abajo.

```markdown
---
name: [Título del proyecto]
description: [eslogan de una línea]
colors:
  # ... frontmatter preparado en el Paso 2b
---

# Design System: [Título del proyecto]

## Overview

**Creative North Star: "[Metáfora con nombre entre comillas]"**

[Descripción holística de 2-3 párrafos: personalidad, densidad y filosofía estética. Parte del North Star y avanza hacia afuera. Declara solo rechazos visuales confirmados. Termina con una lista breve de viñetas **Key Characteristics:**.]

## Colors

[Describe el carácter de la paleta en una oración.]

### Primary
- **[Nombre descriptivo]** (#HEX / oklch(...)): [Dónde y por qué se usa este color. Sé específico sobre el contexto, no solo el rol.]

### Secondary (opcional; omítela si el proyecto solo tiene un acento)
- **[Nombre descriptivo]** (#HEX): [Rol.]

### Tertiary (opcional)
- **[Nombre descriptivo]** (#HEX): [Rol.]

### Neutral
- **[Nombre descriptivo]** (#HEX): [Rol de texto / fondo / borde / divisor.]
- [...]

### Named Rules (opcional, poderoso)
**The [Nombre de la regla] Rule.** [Prohibición o doctrina corta y contundente, p. ej. "The One Voice Rule. The primary accent is used on ≤10% of any given screen. Its rarity is the point."]

## Typography

**Display Font:** [Familia] (con [fallback])
**Body Font:** [Familia] (con [fallback])
**Label/Mono Font:** [Familia, si es distinta]

**Character:** [Descripción de la personalidad del par en 1-2 oraciones.]

### Hierarchy
- **Display** ([peso], [tamaño/clamp], [line-height]): [Propósito; dónde aparece.]
- **Headline** ([peso], [tamaño], [line-height]): [Propósito.]
- **Title** ([peso], [tamaño], [line-height]): [Propósito.]
- **Body** ([peso], [tamaño], [line-height]): [Propósito. Incluye la longitud máxima de línea, como 65–75ch, si es relevante.]
- **Label** ([peso], [tamaño], [letter-spacing], [mayúsculas si aplica]): [Propósito.]

### Named Rules (opcional)
**The [Nombre de la regla] Rule.** [Doctrina corta sobre el uso de la tipografía.]

## Layout

[Describe la grilla o el modelo espacial, el comportamiento del contenedor, la densidad, los cambios responsivos y el ritmo de espaciado. Incluye valores exactos solo cuando se hayan observado.]

## Elevation & Depth

[Un párrafo: ¿este sistema usa sombras, capas tonales o un híbrido? Si es "sin sombras", dilo explícitamente y describe cómo se transmite la profundidad en su lugar.]

### Shadow Vocabulary (si aplica)
- **[Nombre del rol]** (`box-shadow: [valor exacto]`): [Cuándo usarla.]
- [...]

### Named Rules (opcional)
**The [Nombre de la regla] Rule.** [p. ej. "The Flat-By-Default Rule. Surfaces are flat at rest. Shadows appear only as a response to state (hover, elevation, focus)."]

## Shapes

[Describe el lenguaje de formas: estrategia de esquinas/radio, bordes, recorte y cualquier silueta o geometría recurrente.]

## Components

Para cada componente, abre con una línea breve de carácter y luego especifica la forma, la asignación de color, los estados y cualquier comportamiento distintivo.

### Buttons
- **Shape:** [radio descrito, valor exacto entre paréntesis]
- **Primary:** [asignación de color + padding, en términos semánticos y exactos]
- **Hover / Focus:** [transiciones, tratamientos]
- **Secondary / Ghost / Tertiary (si aplica):** [descripción breve]

### Chips (si se usan)
- **Style:** [fondo, color de texto, tratamiento del borde]
- **State:** [seleccionado / no seleccionado, variantes de filtro / acción]

### Cards / Containers
- **Corner Style:** [radio]
- **Background:** [colores usados]
- **Shadow Strategy:** [referencia a la sección Elevation]
- **Border:** [si lo hay]
- **Internal Padding:** [escala]

### Inputs / Fields
- **Style:** [trazo, fondo, radio]
- **Focus:** [tratamiento, p. ej. glow, cambio de borde, etc.]
- **Error / Disabled:** [si aplica]

### Navigation
- **Estilo, tipografía, estados default/hover/active, tratamiento en móvil.**

### [Componente distintivo] (opcional; si el proyecto tiene un componente personalizado distintivo que valga la pena documentar)
[Descripción.]

## Do's and Don'ts

Guardarraíles visuales concretos, basados en la implementación vigente o en el mundo elegido por el usuario. Abre cada uno con "Do" o "Don't" e incluye valores exactos solo cuando estén establecidos. No conviertas un concepto específico de una tarea ni una estrategia de superficie en una prohibición de todo el sistema.

### Do:
- **Do** [prescripción específica con valores exactos / regla con nombre].
- **Do** [...]

### Don't:
- **Don't** [prohibición específica confirmada por el sistema vigente o por el usuario].
- **Don't** [...]
- **Don't** [...]
```

### Paso 4b: Escribir el sidecar .impeccable/design.json (solo extensiones)

El frontmatter es dueño de las primitivas de tokens (colors, typography, rounded, spacing, components). El sidecar en `.impeccable/design.json` lleva **lo que el schema de Stitch no puede contener**: rampas tonales por color, tokens de sombra/elevación, tokens de movimiento, breakpoints, snippets completos de HTML/CSS de componentes (el panel los renderiza dentro de un shadow DOM) y narrativa (north star, reglas, do's/don'ts). Extiende el frontmatter, no lo duplica.

Regenera el sidecar cada vez que regeneres el `DESIGN.md` raíz. Si el usuario solo pide refrescar el sidecar (p. ej., desde la pista de desactualizado del panel live), preserva `DESIGN.md` y escribe solo `.impeccable/design.json`.

#### Schema

```json
{
  "schemaVersion": 2,
  "generatedAt": "string ISO-8601",
  "title": "Design System: [Título del proyecto]",
  "extensions": {
    "colorMeta": {
      "primary":        { "role": "primary",  "displayName": "Editorial Magenta", "canonical": "oklch(60% 0.25 350)", "tonalRamp": ["...", "...", "..."] },
      "cool-paper": { "role": "neutral",  "displayName": "Cool Paper",    "canonical": "oklch(96% 0.005 230)", "tonalRamp": ["...", "...", "..."] }
    },
    "typographyMeta": {
      "display": { "displayName": "Display", "purpose": "Solo titulares hero." }
    },
    "shadows": [
      { "name": "ambient-low", "value": "0 4px 24px rgba(0,0,0,0.12)", "purpose": "Resplandor difuso en hover bajo los elementos de acento." }
    ],
    "motion": [
      { "name": "ease-standard", "value": "cubic-bezier(0.4, 0, 0.2, 1)", "purpose": "Easing por defecto para las transiciones de estado." }
    ],
    "breakpoints": [
      { "name": "sm", "value": "640px" }
    ]
  },
  "components": [
    {
      "name": "Primary Button",
      "kind": "button | input | nav | chip | card | custom",
      "refersTo": "button-primary",
      "description": "Qué es y cuándo, en una línea.",
      "html": "<button class=\"ds-btn-primary\">SAVE CHANGES</button>",
      "css": ".ds-btn-primary { background: #191c1d; color: #fff; padding: 16px 48px; letter-spacing: 0.05em; text-transform: uppercase; font-weight: 500; border: none; border-radius: 0; transition: background 0.2s, transform 0.2s; } .ds-btn-primary:hover { background: oklch(60% 0.25 350); transform: translateY(-2px); }"
    }
  ],
  "narrative": {
    "northStar": "The Editorial Sanctuary",
    "overview": "2-3 párrafos de la filosofía, tomados de la sección Overview de DESIGN.md.",
    "keyCharacteristics": ["...", "..."],
    "rules": [{ "name": "The One Voice Rule", "body": "...", "section": "colors|typography|elevation" }],
    "dos":   ["Do use ..."],
    "donts": ["Don't use ..."]
  }
}
```

**Qué cambió respecto de schemaVersion 1.** El sidecar antiguo llevaba arrays de primitivas de tokens (`tokens.colors[]`, `tokens.typography[]`, etc.). Esos valores ahora viven en el frontmatter. El sidecar solo lleva metadatos que no caben en el frontmatter (rampas tonales, OKLCH canónico cuando el hex es una aproximación, nombres de visualización, pistas de rol), con la clave del nombre del token del frontmatter (`colorMeta.<token-name>`, `typographyMeta.<token-name>`). Los componentes siguen llevando HTML/CSS completo porque el conjunto de 8 props de Stitch no puede contenerlos.

#### Reglas de traducción de componentes

Los campos `html` y `css` deben ser **snippets autocontenidos y listos para insertar** que se rendericen correctamente al inyectarse en un shadow DOM. El panel los aplica directamente: sin posprocesamiento, sin runtime de framework.

1. **Expansión de Tailwind.** Si la fuente usa Tailwind (className="bg-primary text-white rounded-lg px-6 py-3"), expande cada utilidad a propiedades CSS literales en el string `css`. **No** referencies clases de Tailwind; **no** asumas que hay un bundle CSS de Tailwind cargado. Cada componente es autocontenido.
2. **Resolución de tokens.** Si el proyecto expone tokens como CSS custom properties en `:root` (p. ej. `--color-primary`, `--radius-md`), referéncialos con `var(--color-primary)`; se heredan a través del shadow DOM y se mantienen enlazados en vivo. Si los tokens viven solo en objetos de tema JS (styled-components, CSS-in-JS), resuélvelos a valores literales al momento de generar.
3. **Íconos.** En línea como SVG. No referencies paquetes Lucide/Heroicons, fuentes de íconos ni `<img src="...">`. Un ícono típico mide 16-24px; copia directamente los datos del path del SVG.
4. **Estados.** Incluye reglas `:hover`, `:focus-visible` y (si es significativo) `:active` en línea. Un snapshot estático solo del estado por defecto hace que el panel se sienta muerto. Las reglas de hover + focus en el CSS lo hacen sentir vivo.
5. **Exceso de resets.** Extrae solo el CSS *distintivo* del componente (background, color, padding, border-radius, typography, transition). Omite los resets universales (`box-sizing: border-box`, `line-height: inherit`, `-webkit-font-smoothing`). El panel ya tiene un lienzo neutro; no vuelvas a enviar resets.
6. **Nombres de clase con alcance.** Prefija cada clase con `ds-` (p. ej. `ds-btn-primary`, `ds-input-search`) para que el CSS del componente no colisione con el CSS de otros componentes en el mismo shadow DOM.

#### Qué incluir

Apunta a un conjunto ajustado de **5-10 componentes** que mejor representen el sistema visual:

- **Primitivas canónicas (inclúyelas siempre que el proyecto las tenga):** botón (cada variante como una entrada de componente separada), input/campo de texto, navegación, chip/tag, tarjeta.
- **Componentes distintivos (inclúyelos si son distintivos):** los patrones personalizados recurrentes que realmente definen el sistema implementado.
- **Omite el resto.** Componentes utilitarios, bloques de construcción de formularios, layouts contenedores: no vale la pena documentarlos salvo que sean visualmente distintivos.

Si el proyecto **aún no tiene biblioteca de componentes** (landing page básica, proyecto nuevo), sintetiza las primitivas canónicas a partir de los tokens usando valores por defecto de buenas prácticas, coherentes con las reglas del DESIGN.md. Todo `.impeccable/design.json` tiene *algo* que renderizar, incluso el día cero.

#### Rampas tonales

Para cada token de color, genera un array `tonalRamp` de 8 pasos: de oscuro a claro, mismo tono y croma, con luminosidad escalonada de ~15% a ~95%. El panel lo renderiza como una tira bajo la muestra. Si el proyecto ya define una escala tonal (la familia `surface-container-low` de Material, `blue-50..blue-900` al estilo Tailwind), usa esos valores. Si no, sintetiza en OKLCH.

#### Mapeo de la narrativa

Toma directamente del DESIGN.md que acabas de escribir:

- `narrative.northStar` → la línea `**Creative North Star: "..."**` del Overview
- `narrative.overview` → los párrafos de filosofía del Overview
- `narrative.keyCharacteristics` → la lista de viñetas `**Key Characteristics:**`
- `narrative.rules` → cada `**The [Name] Rule.** [body]` de todas las secciones, etiquetada con `section`
- `narrative.dos` / `narrative.donts` → las listas de viñetas de Do's and Don'ts textualmente

No reformules. El panel las muestra como contexto secundario plegable; la misma voz que está en el Markdown se mantiene.

### Paso 5: Confirmar y refinar

1. Muestra al usuario el DESIGN.md completo que escribiste. Destaca brevemente las decisiones creativas no obvias (nombres descriptivos de color, lenguaje de atmósfera, reglas con nombre).
2. Menciona que también se escribió `.impeccable/design.json` junto a él; el panel live ahora renderizará las primitivas reales de botón/input/nav de este proyecto en lugar de aproximaciones genéricas.
3. Ofrece refinar cualquier sección: "¿Quieres que revise una sección, agregue patrones de componentes que se me pasaron o ajuste el lenguaje de atmósfera?"

Tu propia escritura es la fuente más fresca; los comandos posteriores de esta sesión no necesitan recargar.

## Modo seed

Para proyectos que aún no tienen un sistema visual que extraer. Produce un andamiaje de mundo visual elegido por el usuario, no una spec de tokens fabricada.

### Paso 1: Pasar por el workshop de new-work

PRODUCT.md es el prerrequisito. Si falta, carga [init.md](init.md) y completa primero su entrevista de producto. No crees una identidad visual sin contexto de producto duradero.

Si PRODUCT.md existe, carga [new-work.md](new-work.md) y resuelve la autoridad visual. El modo seed requiere una primera superficie concreta: usa el objetivo que nombró el usuario, o pregunta qué quiere hacer primero. Ejecuta el flujo **Create or replace the visual world** de new-work y luego **Commit the world**, de modo que el mundo visual y su primera expresión se elijan juntos. Detente después del seed direccional de DESIGN.md y el brief de superficie; no implementes. Un usuario simulado estructurado cuenta como el usuario y debe recibir la misma elección.

Si new-work ya completó el workshop en esta sesión, usa directamente su dirección elegida. No vuelvas a preguntar.

### Paso 2: Escribir el DESIGN.md seed

Usa el orden canónico de secciones del modo scan. Completa la dirección elegida en el workshop y deja los hechos de implementación sin resolver como placeholders honestos. El seed compromete un mundo y sus invariantes; no finge que ya existen tokens de implementación.

Abre el archivo con:

```markdown
<!-- SEED: establecido con el usuario antes de la implementación; vuelve a ejecutar /impeccable document cuando haya código para capturar los tokens y componentes reales. -->
```

Guía por sección en modo seed:

- **Overview**: la tesis de diseño elegida, el comportamiento del layout, el carácter del material, la postura sobre la imaginería, la gramática de movimiento y la firma reutilizable. Mantén la expresión de la primera superficie elegida en su brief de superficie; no promuevas su composición al mundo global.
- **Colors**: la estrategia de paleta elegida y los roles. Incluye valores solo cuando los hayan establecido el usuario, un asset existente o la exploración de new-work; si no, márcalos `[por resolver durante la implementación]`.
- **Typography**: el carácter tipográfico elegido y la relación entre roles. Incluye nombres de fuentes solo cuando estén establecidos; si no, marca el par `[por resolver durante la implementación]`.
- **Layout**: la gramática espacial elegida y el comportamiento responsivo, sin fingir que las medidas exactas están resueltas.
- **Elevation & Depth**: el material y el comportamiento de profundidad elegidos, enunciados como un invariante y no inferidos de un preset genérico.
- **Shapes**: el lenguaje de formas y esquinas elegido.
- **Components**: omítela por completo; aún no existen componentes.
- **Do's and Don'ts**: registra los guardarraíles duraderos confirmados durante la elección del mundo, no los rechazos locales de la tarea.

El modo seed escribe un frontmatter mínimo con solo `name` y `description`; aún sin colors, typography, rounded, spacing ni components. Los tokens reales llegan en la siguiente ejecución en modo scan. Omite el sidecar `.impeccable/design.json` en modo seed por la misma razón: no hay nada que renderizar.

### Paso 3: Confirmar

1. Muestra el DESIGN.md seed. Señala que es un seed (el marcador es el compromiso literal).
2. Dile al usuario: "Vuelve a ejecutar `/impeccable document` cuando tengas algo de código. Esa pasada extraerá los tokens reales y generará el sidecar."

Tu propia escritura es la fuente más fresca; no hace falta recargar.

## Guías de estilo

- **Frontmatter primero, prosa después.** Los tokens van en el frontmatter YAML; la prosa los contextualiza. No redefinas el valor de un token en dos lugares; el frontmatter es normativo.
- **Lleva solo restricciones de producto duraderas.** Un logo vinculante, un asset de identidad, una necesidad de accesibilidad o un compromiso de marca de PRODUCT.md pueden restringir DESIGN.md. La estrategia de superficie se queda en su brief de superficie.
- **Respeta la spec.** Usa sus ocho secciones canónicas en orden y omite las que sean irrelevantes. Pon la guía de movimiento junto al mundo o componente al que afecta en lugar de crear un grupo de tokens que el schema no soporta.
- **Descriptivo > técnico**: "Gently curved edges (8px radius)" > "rounded-lg". Incluye el valor técnico entre paréntesis, abre con la descripción.
- **Funcional > decorativo**: para cada token, explica DÓNDE y POR QUÉ se usa, no solo QUÉ es.
- **Valores exactos entre paréntesis**: códigos hex, valores px/rem, pesos de fuente; siempre el número entre paréntesis junto a la descripción.
- **Usa Named Rules**: `**The [Name] Rule.** [doctrina corta]`. Son memorables, citables y mucho más pegajosas para los consumidores de IA que las listas de viñetas. Las propias salidas de Stitch las usan mucho ("The No-Line Rule", "The Ghost Border Fallback"). Apunta a 1-3 por sección.
