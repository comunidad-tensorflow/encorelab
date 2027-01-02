# Política de investigación (research-policy.md)

**Versión de la política:** 1.0
**Fecha de referencia:** 2026-05

Documenta las reglas que el agente `encore-pricing-research` sigue para buscar referencias de precio en la web. Es el único agente del equipo de fijación de precios con acceso a internet; todos los demás leen el resultado guardado en `_pricing/research/<kind>.json`.

## Disclaimer obligatorio

El resultado de la investigación es referencia de mercado, no recomendación de precio. Las fuentes públicas traen con frecuencia salario mensual o anual, no tarifa freelance directa; cuando la línea deriva una tarifa por hora a partir de un salario, el campo `derived` debe ser `true` y la `note` debe mostrar la cuenta. Aquí no se suma ningún markup, impuesto ni comisión. El valor solo entra en el profile o en el product después de que el usuario lo confirma en el agente llamador.

## 1. Herramienta de búsqueda por engine

| Engine | Herramienta de búsqueda | Herramienta de lectura de página | Cómo detectar |
|---|---|---|---|
| Claude Code | `WebSearch` | `WebFetch` | aparece en la lista de herramientas de la sesión; puede estar diferida (deferred) y necesitar cargarse antes del uso |
| Codex | búsqueda web nativa de Codex | lectura de URL de Codex | la sesión expone una herramienta de búsqueda en la web; si el entorno no tiene red, no aparece o falla |
| Gemini CLI | `google_web_search` | `web_fetch` | aparece en la lista de herramientas de la sesión |
| Cursor | `@web` | abrir la URL con el propio `@web` | el contexto acepta la mención `@web` |
| Otro engine | cualquier herramienta cuya función sea buscar en la web | cualquier herramienta que abra una URL | verificar la lista de herramientas; el nombre distinto no importa, importa la función |

Reglas:

1. La lectura de página sin búsqueda no cuenta como búsqueda. Sirve solo para abrir la URL encontrada y confirmar el número
2. Sin herramienta de búsqueda en la sesión: guardar `available = false`, `reason = "engine_sin_busqueda"`, avisar "Este engine no tiene búsqueda en la web. Informa el valor manualmente en el agente llamador." y terminar
3. Herramienta presente pero todas las búsquedas con error: guardar `available = false`, `reason = "busca_falhou"`, mantener `queries_run` con las consultas intentadas
4. Nunca inventar fuente, URL, número ni fecha. Un número de memoria no sustituye una búsqueda

## 2. Límite de búsquedas

| Regla | Valor |
|---|---|
| Búsquedas por ejecución | hasta 6 |
| Búsquedas por nivel geográfico (`hourly_rate`) | hasta 2 |
| Registro | toda consulta ejecutada va en `queries_run`, con o sin resultado útil |

La lectura de página (abrir una URL encontrada) no cuenta en el límite de 6, pero abre solo páginas que aparecieron en una búsqueda registrada.

## 3. Cadena geográfica (solo `hourly_rate`)

| Orden | Nivel | Cuándo intentar | Aceptar cuando |
|---|---|---|---|
| 1 | `cidade` | `region.city` informado | al menos 2 fuentes aceptadas con número |
| 2 | `estado` | `region.state` informado | al menos 2 fuentes aceptadas con número |
| 3 | `pais` | siempre | al menos 2 fuentes aceptadas con número |

Reglas:

1. En cada nivel, hasta 2 búsquedas. Al alcanzar 2 fuentes aceptadas, detenerse y guardar `level_used` con ese nivel
2. El nivel que no alcanzó 2 fuentes entra en `levels_tried` y las fuentes aceptadas que produjo quedan guardadas, con `note` indicando el nivel ("nivel ciudad")
3. Si ningún nivel alcanzó 2 fuentes, `level_used` es el nivel más específico que produjo al menos 1 fuente aceptada, y `weak = true`
4. Si ningún nivel produjo fuente aceptada, `available = false`, `reason = "sin_fuentes_aceptadas"`
5. Avisar al usuario antes de comenzar que el dato por ciudad es escaso y que el país suele ser el nivel que funciona
6. `comparables` y `store_commission` no usan la cadena: `level_used = null`, `levels_tried = []`

## 4. Fuentes aceptadas y rechazadas

### Aceptadas

| Categoría | Ejemplos | Sirve para | Unidad típica |
|---|---|---|---|
| Portal de salarios | Glassdoor, salario.com.br, Indeed, Payscale | `hourly_rate` | `mes` o año, normalizar a `hora` |
| Plataforma freelance | Upwork, Workana, 99freelas | `hourly_rate` | `hora` |
| Estadística oficial | CAGED (BR), BLS (US), INE (PT, ES) y equivalentes del país | `hourly_rate` | `mes`, año u `hora` |
| Documentación oficial de la tienda | Google Play Console Help, Apple Developer, Microsoft Learn, Steamworks Documentation | `store_commission` | `percentual` |
| Página de precios de producto | página de "precios" o "planes" del propio producto, tienda del producto | `comparables` | `mes` o `licencia` |

Toda fuente aceptada necesita nombre, URL, número, unidad, fecha de acceso y, cuando exista, fecha de publicación o actualización en `note`.

### Rechazadas

| Situación | `reason` en `skipped_sources` | Regla |
|---|---|---|
| Foro, comentario o pregunta sin número | `sin_numero` | registrar y seguir |
| Texto generado por IA sin fuente identificable | `texto_generado_sin_fuente` | registrar y seguir |
| Página sin fecha identificable (sin fecha de publicación, actualización ni referencia de año) | `sin_data` | registrar y seguir |
| Fuente en moneda distinta de `currency` | `moeda_diferente` | registrar, nunca convertir |
| Unidad incompatible con el modelo pedido en `comparables` | `unidade_diferente` | mantener la unidad de la mayoría de las fuentes |
| Fuera del alcance (otra seniority, otro país, otra categoría de producto, otra tienda) | `fora_do_alcance` | registrar y seguir |
| Noticia, blog o foro con porcentaje de comisión | `fora_do_alcance` | en `store_commission` solo cuenta la página oficial |

## 5. Normalización

| Entrada de la fuente | Cuenta | `derived` | Dónde vale |
|---|---|---|---|
| tarifa por hora directa | ninguna | `false` | `hourly_rate` |
| salario mensual | dividir entre 160 (160 h/mes) | `true` | `hourly_rate` |
| salario anual | dividir entre 1920 (1920 h/año) | `true` | `hourly_rate` |
| plan anual | dividir entre 12 | `true` | `comparables` |
| precio mensual, por licencia o porcentaje | ninguna | `false` | `comparables`, `store_commission` |

Reglas:

1. Redondear a 2 decimales
2. Escribir la cuenta en `note` ("salario mensual 8000 / 160")
3. Nunca sumar markup, impuesto, cargas ni comisión. Eso es papel del profile, del estimate y del product
4. Nunca convertir moneda. Una fuente en otra moneda se rechaza
5. Una fuente con un único número guarda `value_min = value_max`
6. Una fuente cuyo valor sea 0 (plan gratuito, "a convenir") no se acepta: va a `skipped_sources` con `reason = "sin_numero"`. Así el ratio de la confianza nunca divide por cero

## 6. Confianza

```
punto_medio(fuente) = (value_min + value_max) / 2
ratio               = mayor punto_medio / menor punto_medio   (entre las fuentes aceptadas)
```

| Condición | `confidence` | `weak` |
|---|---|---|
| 2 o más fuentes y ratio menor que 2 | `high` | `false` |
| 2 o más fuentes y ratio de 2 a 3 | `medium` | `false` |
| 2 o más fuentes y ratio mayor que 3 | `low` | `false` |
| 1 fuente aceptada | `low` | `true` |
| 0 fuentes aceptadas | `null` (con `available = false`) | `true` |

Rango:

```
rango_min     = menor value_min entre las fuentes aceptadas
rango_max     = mayor value_max entre las fuentes aceptadas
rango_mediana = mediana de los puntos medios
```

## 7. Fecha de acceso

`accessed_at` es la fecha de hoy conocida por la sesión, en el formato `AAAA-MM-DD`, igual en todas las fuentes de la ejecución. Si la sesión no sabe la fecha, preguntar al usuario: "¿Cuál es la fecha de hoy? Formato AAAA-MM-DD." La fecha de publicación de la fuente, cuando exista, va en `note`, nunca en `accessed_at`.

## 8. Presentación

Tabla de las fuentes aceptadas:

```
| Fuente | Valor | Unidad | Derivado | URL |
```

Después la línea:

```
Rango: <rango_min> a <rango_max> <currency>, mediana <rango_mediana>, nivel <level_used>, confianza <confidence>
```

En `store_commission`, `<currency>` pasa a ser `%`. `level_used` nulo pasa a ser `no aplica`. Con `weak = true`, agregar `(débil: menos de 2 fuentes)`. Cerrar recordando que es referencia, no recomendación.

## 9. Escritura

| Regla | Valor |
|---|---|
| Carpeta única de escritura | `<output_folder>/_pricing/research/` |
| Archivos | `<kind>.json` y `<kind>.md` |
| Recálculo | preguntar "Ya existe research/<kind>.json. ¿Deseas recalcular? S/N"; "N" termina sin cambios; "S" renombra a `<archivo>.bak.<YYYYMMDD-HHMMSS>` antes de guardar |
| Escritura | atómica (tempfile más rename), UTF-8 sin BOM |
| Prohibido | escribir en `profile.json`, `product.json`, `advisor.json`, código legado, Discovery, Forward ni `.encorelab/` |

## 10. Ejemplos de consultas por kind

Sustituir los campos entre `<>` por los inputs. Usar español para países de habla hispana y portuguesa y inglés para los demás o cuando la fuente sea internacional (Upwork, Payscale, BLS, documentación de tienda). Etiqueta coloquial de seniority en español: junior -> "junior", mid -> "semi senior", senior -> "senior", staff_lead -> "líder técnico", principal -> "principal". En inglés: junior -> "junior", mid -> "mid-level", senior -> "senior", staff_lead -> "staff" o "lead", principal -> "principal".

### `hourly_rate`

español:

1. `valor hora desarrollador <seniority coloquial> <ciudad> <estado> <año>`
2. `salario desarrollador <seniority coloquial> <estado> glassdoor OR salario.com.br`
3. `freelancer desarrollador <seniority coloquial> valor hora <país> workana OR 99freelas`

inglés:

1. `software developer hourly rate <city> <country> <seniority> <año>`
2. `<seniority> software developer salary <state> glassdoor OR payscale OR indeed`
3. `upwork software developer hourly rate <country> <seniority>`

Orden sugerido en la cadena: consulta 1 en el nivel ciudad, consulta 2 en el nivel estado, consulta 3 en el nivel país, completando cada nivel con la segunda búsqueda cuando la primera traiga menos de 2 fuentes.

### `comparables`

español:

1. `<descripción> precios planes suscripción mensual`
2. `software <descripción> cuánto cuesta licencia`
3. `alternativas a <descripción> precio <país>`

inglés:

1. `<description> pricing plans per month`
2. `<description> software one-time license price`
3. `<description> alternatives pricing <country>`

Para `tienda_de_apps`, agregar el nombre de la tienda a la consulta (`google play`, `app store`, `microsoft store`, `steam`) y preferir la página del producto dentro de la tienda.

### `store_commission`

español:

1. `comisión google play desarrollador porcentaje tarifa de servicio`
2. `tarifa app store small business program porcentaje`
3. `comisión microsoft store apps porcentaje`

inglés:

1. `google play service fee percentage developer`
2. `app store commission small business program`
3. `steam revenue share distribution agreement`

Para `otra`, usar `<nombre de la tienda> developer commission percentage` y `<nombre de la tienda> comisión desarrollador`. Solo cuenta la página oficial de la tienda.

## 11. Cómo extender

Para agregar un engine, una fuente o un kind:

1. Engine nuevo: agregar una línea a la tabla de la sección 1 con herramienta de búsqueda, herramienta de lectura y cómo detectar
2. Fuente nueva: agregar a la tabla de aceptadas con categoría, kind que atiende y unidad típica; una fuente sin número o sin fecha sigue siendo rechazada
3. Kind nuevo: definir inputs, unidad de salida, si usa cadena geográfica, ejemplos de consulta (3 en español y 3 en inglés) y agregar el valor al enum `kind` en `research-schema.json`
4. Cambio de regla de confianza, normalización o límite de búsquedas: subir la versión de la política y el `schema_version` cuando el JSON cambie
