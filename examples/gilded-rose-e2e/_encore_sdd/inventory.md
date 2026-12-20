# Inventario — gilded-rose

> Generado por `encorelab facts` el 2026-12-19T17:03:14+00:00. Hechos observados, no inferencias.

## Totales

- Archivos: 7 · Código (sin tests): 1 · Tests: 2 · LOC: 3788
- Lenguaje principal: **JavaScript**
- Git: 1 commits · 1 autores · 2026-12-19 → 2026-12-19

## Lenguajes

| Lenguaje | Archivos | LOC | Tipo |
|---|---:|---:|---|
| JavaScript | 3 | 104 | code |
| JSON | 2 | 3637 | config |
| Markdown | 1 | 47 | other |

## Dependencias

### `package.json` (npm, 1 deps)

- jest `^29.7.0` _dev_

## Puntos de entrada


## Pistas de base de datos

- ninguna

## Tests

- Archivos de test: 2 (ratio 2.0) · Frameworks: jest

## Módulos (por carpeta)

| Módulo | Archivos | LOC | Depende de | Usado por |
|---|---:|---:|---|---|
| `src` | 1 | 67 | — | — |

## Sugerencia de organización de specs

- Granularidad sugerida: **feature** — Sin señal clara; organizar por features descubiertas por el agente.

## Lectura del Scout

Sistema mínimo: una biblioteca JS (`src/gilded_rose.js`, 67 líneas) con toda la lógica en `Shop.updateQuality`.
Sin persistencia, sin integraciones, sin UI. Los tests no protegen nada (C-proyecto-002); el fixture de texttest
sirve de *golden master* (C-proyecto-003). Hay un documento de requisitos de 2006 en `inputs/`: el Detective debe
contrastarlo con el código.

| Unidad | Ruta | Archivos | LOC | Por qué |
|---|---|---:|---:|---|
| inventario | `src/gilded_rose.js` | 1 | 67 | Única unidad de negocio: reglas de calidad y días de venta por tipo de artículo |

Riesgos tempranos: reglas codificadas por nombre literal de artículo; un artículo nuevo (Conjured) cae en la rama
genérica sin aviso.
