<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
Configuración única del proyecto para el modo live. Se carga desde [live.md](live.md) solo cuando `impeccable live` informa `config_missing` / `config_invalid`, cuando hay que manejar `configDrift`, o cuando a la config le falta `cspChecked`. No forma parte de la ruta caliente de cada sesión.

## Escribir la config

Crea el archivo en el `path` que informó el boot (por defecto `.impeccable/live/config.json`):

```json
{
  "files": ["<path-or-glob>", "<path-or-glob>", ...],
  "exclude": ["<optional-glob>", ...],
  "insertBefore": "</body>",
  "commentSyntax": "html",
  "cspChecked": true
}
```

`files` es el objetivo de la inyección: **los archivos HTML que el navegador realmente carga**, no necesariamente el código fuente (aquí da igual si están versionados o generados; wrap tiene su propia protección contra archivos generados). Las entradas son rutas literales o globs. `exclude` (opcional) omite los archivos que un glob de `files` incluiría de otro modo (plantillas de correo, fixtures de demo). `cspChecked` registra que ya se ejecutó el paso de CSP descrito más abajo; está ausente en la primera configuración.

**Rutas excluidas de forma obligatoria (no se pueden anular):** `**/node_modules/**` y `**/.git/**`; inyectar ahí instrumentaría código de terceros.

**Sintaxis de glob:** `**` coincide con cualquier cantidad de segmentos (incluso cero), `*` coincide dentro de un segmento, `?` coincide con un carácter. Las rutas son relativas a la raíz del proyecto y usan barras diagonales.

| Framework | `files` | `insertBefore` | `commentSyntax` |
|-----------|---------|----------------|-----------------|
| SPA con un único shell (Vite / React / HTML simple) | `["index.html"]` | `</body>` | `html` |
| Next.js (App Router) | `["app/layout.tsx"]` | `</body>` | `jsx` |
| Next.js (Pages) | `["pages/_document.tsx"]` | `</body>` | `jsx` |
| Nuxt | `["app.vue"]` | `</body>` | `html` |
| Svelte / SvelteKit | `["src/app.html"]` | `</body>` | `html` |
| TanStack Router (SPA, Vite) | `["index.html"]` | `</body>` | `html` |
| TanStack Start (SSR) | `["src/routes/__root.tsx"]` | `<Scripts` | `jsx` |
| Astro | `[" <layout raíz .astro>"]` | `</body>` | `html` |
| Multipágina (un HTML separado por ruta) | `["public/**/*.html"]` glob sobre el directorio servido | `</body>` | `html` |

Elige un ancla que exista en todos los archivos (`</body>` casi siempre funciona); `insertAfter` coincide después de una línea en su lugar. Para sitios multipágina prefiere un glob, de modo que las páginas nuevas se recojan automáticamente. En sitios cuyas páginas se reconstruyen con un generador, la inyección sobrevive solo hasta la siguiente regeneración: vuelve a ejecutar `impeccable live` después de cada build (el accept no se ve afectado; escribe en el código fuente real mediante el flujo de respaldo).

**Adaptadores de framework (detectados automáticamente al inyectar).** Cada inyección registra lo que escribió en `.impeccable/live/inject-journal.json`; la siguiente inyección o eliminación repara los artefactos que dejó un fallo o una detención en el directorio equivocado. SvelteKit, Nuxt y TanStack Start renderizan en el servidor el shell del documento, así que un `<script>` en bruto en la plantilla de entrada no se ejecutará de forma fiable; `impeccable live-inject` los detecta y los enruta a un adaptador dedicado (SvelteKit: componente raíz solo para dev desde `+layout.svelte`; Nuxt: un plugin `.client.ts` solo para dev; TanStack Start: un componente `ImpeccableLiveRoot` generado solo para dev en `__root`). El valor de `files` sigue siendo una pista válida de detección/CSP, pero no es el sitio literal de inserción. Un SPA simple de TanStack Router toma la ruta base de Vite.

## Config drift

En cada boot se escanea el proyecto en busca de archivos HTML bajo las raíces de páginas comunes (`public/`, `src/`, `app/`, `pages/`) que la lista `files` resuelta no cubre; aparecen como `configDrift.orphans` con una pista. Dile al usuario una vez por sesión qué archivos quedan sin cubrir y ofrécele agregarlos o cambiar `files` por un glob. Nunca actualices la config automáticamente; decide el usuario. `configDrift` es `null` cuando no hay drift.

## Detección de CSP (solo la primera vez)

Mantén todas las excepciones de abajo solo para desarrollo, incluidas las ediciones manuales de middleware y de meta-tags. No cambies el CSP de un sitio de producción desplegado para cargar el helper de localhost; consulta [live.md](live.md) para alternativas de inspección en producción.

Si `config.cspChecked === true`, omite toda esta sección; ya se le preguntó una vez al usuario.

```bash
.claude/skills/impeccable/scripts/impeccable detect-csp
```

Salida `{ shape, signals }`; el shape nombra el *mecanismo de parche*, de modo que una plantilla cubre muchos frameworks:

- **`null`**: sin CSP; escribe la config con `cspChecked: true` y detente aquí.
- **`append-arrays`**: CSP como arrays de directivas estructurados; se puede parchear automáticamente (helpers de monorepo con `additionalScriptSrc`/`additionalConnectSrc`, SvelteKit `kit.csp.directives`, Nuxt `nuxt-security`).
- **`append-string`**: CSP como una cadena de valor literal; se puede parchear automáticamente (`headers()` en línea de `next.config.*`, Nuxt `routeRules`).
- **`middleware`** / **`meta-tag`**: detectados pero no se parchean automáticamente. Muéstrale al usuario los archivos detectados, pídele que agregue `http://localhost:8400` a `script-src` y `connect-src` manualmente, luego marca `cspChecked: true` y continúa.

### Mensaje de consentimiento (usa esta redacción)

> **Se necesita un parche de CSP.** Detecté una Content Security Policy en tu proyecto que bloquea `http://localhost:8400`: el selector live no cargará sin una excepción. Este es el cambio que haría:
>
> ```diff
> [file: <patchTarget>]
> [diff exacto, 2-5 líneas]
> ```
>
> Está protegido por `NODE_ENV === "development"`, así que la entrada extra solo aparece en dev y nunca llega a producción. Puedes quitarlo en cualquier momento revirtiendo este archivo. ¿Aplicar? [s/n]

Si responde "no": omite el parche, anota que live no funcionará hasta que se agregue la excepción manualmente, y escribe igualmente `cspChecked: true` (la pregunta ya se hizo). Si responde "sí": aplica el parche del shape que se indica a continuación y luego escribe `cspChecked: true`.

### append-arrays

Declara cerca del inicio del archivo que contiene los arrays del CSP y luego agrega `...__impeccableLiveDev` a los arrays de script-src y connect-src:

```ts
// Excepción solo para dev para que el modo live de impeccable pueda cargar. Protegida por NODE_ENV.
const __impeccableLiveDev =
  process.env.NODE_ENV === "development" ? ["http://localhost:8400"] : [];
```

Por framework: Next.js + helper de monorepo: edita el `next.config.*` de la *app* (no el helper compartido), agregando a `additionalScriptSrc` / `additionalConnectSrc`. SvelteKit: `svelte.config.js`, `kit.csp.directives['script-src']` y `['connect-src']`. Nuxt + nuxt-security: `nuxt.config.*`, `security.headers.contentSecurityPolicy['script-src']` y `['connect-src']`. Salidas de referencia: [nextjs-turborepo/expected-after-patch.ts](https://github.com/pbakaus/impeccable/blob/8dac6ae7e020c43ab10ce9b41939f6fd42627b96/tests/framework-fixtures/nextjs-turborepo/expected-after-patch.ts), [sveltekit-csp/expected-after-patch.js](https://github.com/pbakaus/impeccable/blob/8dac6ae7e020c43ab10ce9b41939f6fd42627b96/tests/framework-fixtures/sveltekit-csp/expected-after-patch.js). Idempotencia: si `__impeccableLiveDev` ya existe en el archivo, el parche está aplicado; solo marca `cspChecked: true`.

### append-string

Parche en dos puntos: declara una cadena solo para dev e interpólala en el valor del CSP en ambas directivas (con un espacio inicial para que se concatene limpiamente; convierte los literales en template strings como parte de la edición):

```ts
// Excepción solo para dev para que el modo live de impeccable pueda cargar.
const __impeccableLiveDev =
  process.env.NODE_ENV === "development" ? " http://localhost:8400" : "";
```

- `script-src 'self' 'unsafe-inline'` pasa a ser `` `script-src 'self' 'unsafe-inline'${__impeccableLiveDev}` ``
- `connect-src 'self'` pasa a ser `` `connect-src 'self'${__impeccableLiveDev}` ``

Por framework: `headers()` en línea de Next.js en `next.config.*`; Nuxt `routeRules['/**'].headers['Content-Security-Policy']` en `nuxt.config.*`. Salidas de referencia: [nextjs-inline-csp/expected-after-patch.js](https://github.com/pbakaus/impeccable/blob/8dac6ae7e020c43ab10ce9b41939f6fd42627b96/tests/framework-fixtures/nextjs-inline-csp/expected-after-patch.js), [nuxt-csp/expected-after-patch.ts](https://github.com/pbakaus/impeccable/blob/8dac6ae7e020c43ab10ce9b41939f6fd42627b96/tests/framework-fixtures/nuxt-csp/expected-after-patch.ts).

## Solución de problemas

Si el usuario dijo "no" al parche de CSP y luego informa que live no funciona: el CSP de su entorno de desarrollo bloquea `http://localhost:8400`. Elimina `cspChecked` de `.impeccable/live/config.json` y vuelve a ejecutar `impeccable live`; la configuración vuelve a preguntar.

Después de la configuración, vuelve a ejecutar `impeccable live`.
