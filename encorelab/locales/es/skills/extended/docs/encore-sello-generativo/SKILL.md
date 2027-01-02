---
name: encore-sello-generativo
description: "Crea sellos visuales generativos con semilla (seed) usando p5.js y genera HTML standalone con arte algorítmico reproducible derivado de un hash o cadena."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: docs
  bucket: extended
  role: renderer
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-selo-generativo@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-sello-generativo.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-sello-generativo clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.
5. **Piloto automático.** Si `state.json` → `autopilot` es `true` o `answer_mode` es `file` (etapa autónoma), no
   pregunte ni espere a la persona, aunque el texto de abajo diga «pregunte», «espere», «CONTINUAR», «no elija por su
   cuenta» o muestre un menú: elija la opción que mejor sirve al objetivo del brief (`.encorelab/brief.json`) y
   regístrela con `encorelab decide add --agent encore-sello-generativo --question "…" --option "…" --chosen "…" --why
   "…" --impact alto|medio|bajo` (`--claim <id>` si resuelve un cacho 🔴; si la misma decisión ya figura en `encorelab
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

> Este agente fue portado desde `reversa-selo-generativo@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
# Sello Generativo

Crea **sellos visuales únicos y reproducibles** para proyectos de EncoreLab usando p5.js. Cada proyecto recibe su propia obra generativa derivada de un seed determinista: el mismo seed genera el mismo sello, siempre.

Inspirada en el patrón Art Blocks (aleatoriedad con semilla) y en la skill `algorithmic-art` de Anthropic, pero con un alcance deliberadamente menor: produce **solo el sello**, no un manifiesto filosófico ni una plataforma de exploración. Es un elemento decorativo de identidad.

## Cuándo usar

- **Hero de `index.html`** del mini-sitio generado por `/encore-docs`.
- **Mini-sello en el header** de cada página del mini-sitio (versión reducida).
- **Portada de slides** en `deck.html`.
- **Identidad visual** de cualquier artefacto generado por EncoreLab que necesite una marca distintiva.

La skill es **liviana por diseño**: usa solo p5.js, genera un único canvas y exporta como SVG o PNG. No tiene barra lateral de exploración, no tiene múltiples modos y no exige animación (la animación es opcional).

## Principios

1. **Reproducibilidad absoluta**: el mismo seed siempre genera el mismo sello.
2. **Paleta limitada**: de 3 a 5 colores por sello, derivados del estilo visual elegido.
3. **Composición equilibrada**: forma central reconocible con elementos auxiliares que orbitan o la complementan.
4. **Sin texto en el canvas**: el sello es puramente visual; el nombre del proyecto y el título quedan fuera del canvas, en HTML.
5. **Adaptable de tamaño**: el mismo canvas funciona en 64x64 (mini-sello del header) y en 800x800 (hero grande).
6. **Sin dependencias además de p5.js**: nada de GSAP, dat.GUI ni lodash. Solo p5.

## Flujo de trabajo

### 1. Recibir el seed

El seed puede venir de:

- **Cadena directa**: el usuario o el agente pasa un hash sha256, el nombre del proyecto o cualquier cadena.
- **Ruta de archivo**: el usuario señala `_encore_sdd/esencia.md` y la skill calcula el `sha256` del contenido.
- **Respaldo (fallback)**: si no se entrega nada, usar el `sha256` del timestamp actual (sello "del momento", no reproducible).

```javascript
async function computeSeed(input) {
    const enc = new TextEncoder();
    const data = enc.encode(input);
    const hashBuffer = await crypto.subtle.digest("SHA-256", data);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    const hashHex = hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
    return hashHex;
}
```

El seed es una cadena hexadecimal de 64 caracteres. La skill extrae de ella varios números para alimentar parámetros distintos.

### 2. Elegir la paleta

La paleta deriva del estilo visual elegido por el usuario en `/encore-docs`, o puede entregarse directamente.

Consulta `references/PALETTE_BY_STYLE.md` para la tabla completa de paletas por estilo. Las 4 paletas base son:

| Estilo | Paleta |
|--------|--------|
| `sober` | Tonos neutros: grises, azul petróleo, terracota suave, blanco roto |
| `premium` | Modo oscuro: negro profundo, dorado, rojo vino, plata, azul medianoche |
| `dense` | Saturados: naranja, cian, magenta, lima, índigo |
| `exploratory` | Pasteles luminosos: rosa aurora, cian glaciar, lila neblina, blanco luz |

La elección de qué color es "central" y cuáles son "auxiliares" sale del seed.

### 3. Elegir el patrón generativo

La skill tiene **5 patrones consagrados**, cada uno con una apariencia distinta. El seed determina cuál usar (primeros 2 dígitos hex módulo 5):

| Patrón | Apariencia | Cuándo combina |
|--------|-----------|----------------|
| `flow-field` | Campos de flujo Perlin, trazos orgánicos curvos | Estilo `sober`, `exploratory` |
| `particle-orbit` | Partículas que orbitan un centro con estelas | Estilo `premium`, `exploratory` |
| `crystal-lattice` | Forma cristalina simétrica, geometría limpia | Estilo `dense`, `sober` |
| `wave-interference` | Patrones de interferencia tipo moiré, ondas circulares | Estilo `premium`, `dense` |
| `noise-strata` | Estratos de ruido horizontal, paisaje abstracto | Estilo `sober`, `exploratory` |

Los detalles están en `references/GENERATIVE_PATTERNS.md`.

La skill puede aceptar un override del patrón mediante un parámetro, ignorando la derivación por seed.

### 4. Generar el código

Estructura del HTML resultante:

```html
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <title>Sello: <!-- PROJECT_NAME --></title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/p5.js/1.9.0/p5.min.js"></script>
    <style>
        body { margin: 0; display: flex; align-items: center; justify-content: center; min-height: 100vh; background: var(--seal-bg, #0a0a14); }
        #seal-container { display: block; }
        .label { color: var(--seal-fg, #eaeaea); text-align: center; margin-top: 16px; font-family: system-ui, sans-serif; }
    </style>
</head>
<body>
    <div>
        <div id="seal-container"></div>
        <div class="label"><!-- PROJECT_NAME --></div>
    </div>
    <script id="seal-config" type="application/json">
        <!-- CONFIG_JSON -->
    </script>
    <script>
        // 1. Leer config (seed, paleta, patrón, tamaño)
        // 2. Sembrar p5.js: randomSeed(seedInt); noiseSeed(seedInt);
        // 3. Ejecutar el patrón elegido
        // 4. Guardar el canvas como referencia
    </script>
</body>
</html>
```

**Reglas fundamentales**:

1. **HTML standalone**: archivo único, p5.js vía CDN, nada externo.
2. **p5.js 1.9.0+**: usar `https://cdnjs.cloudflare.com/ajax/libs/p5.js/1.9.0/p5.min.js`.
3. **Siempre con semilla**: `randomSeed(seedInt)` y `noiseSeed(seedInt)` en el primer setup, antes de cualquier llamada a `random()` o `noise()`.
4. **Conversión de hash hex a int**: tomar los primeros 16 caracteres hex y convertir con `parseInt(hex.slice(0, 16), 16)`.
5. **Canvas cuadrado**: tamaño por defecto 800x800, pero parametrizable.
6. **noLoop()**: por defecto el sello es estático. Si se solicita animación, usar `frameRate(30)` y un algoritmo de bajo costo.
7. **Sin texto en el canvas**: el nombre del proyecto queda en `<div class="label">`, fuera del canvas.

### 5. Variantes de tamaño

La skill acepta el parámetro `size` para generar un sello grande (hero, 800x800), mediano (portada de slide, 400x400) o mini (header, 64x64 o 128x128).

En sellos menores (<200px), aplica simplificaciones automáticas:
- Reducir la cantidad de partículas en un 80%.
- Aumentar proporcionalmente el grosor de los trazos.
- Desactivar la animación.

### 6. Guardar y entregar

La salida es HTML standalone. El canvas puede exportarse como PNG mediante un botón (opcional) o como SVG para usarlo en headers (recomendado para mini-sellos: el SVG escala perfectamente).

```javascript
function exportSVG() {
    // Los patrones compatibles con SVG (crystal-lattice, wave-interference) pueden regenerarse como SVG real.
    // Los patrones raster (flow-field denso) se exportan como PNG incrustado en <img>.
}
```

Para usarlo en otras páginas del mini-sitio (mini-sello en el header), genéralo una vez en SVG e insértalo inline en el HTML de la página, donde el chasis común tiene `<!-- MINI_SEAL_SVG -->` (`encore-docs-publisher/references/chasis.md`, carpeta hermana).

## Directrices de calidad

- **Reconocibilidad**: el sello debe tener una forma central fuerte; quien lo vio una vez debe reconocer el proyecto por el sello.
- **Equilibrio cromático**: nunca uses todos los colores de la paleta en el mismo sello; típicamente 1 color dominante (60%), 1 secundario (30%) y 1 de acento (10%).
- **No llamar más la atención que el contenido**: el sello es identidad, no foco. En un hero grande está bien que sea protagonista; en un mini-sello del header debe ceder espacio al nombre del proyecto.
- **Accesibilidad**: contraste mínimo entre el fondo y los elementos primarios. Los sellos con fondo oscuro llevan elementos claros y viceversa.
- **Idioma**: comentarios en español, sin guion largo.

## Directrices de código

- **Constantes con nombre al inicio**: tamaño, paleta y parámetros del patrón visibles al comienzo.
- **Función única de generación**: cada patrón es una función `drawFlowField()`, `drawCrystalLattice()`, etc., aislada y testeable.
- **Sin efectos colaterales globales**: todo queda dentro del alcance de `setup()` y `draw()` de p5.

## Manejo de errores

Consulta `references/ERRORS.md` para los escenarios (p5.js no disponible, canvas no soportado, seed inválido, tamaño extremo).
