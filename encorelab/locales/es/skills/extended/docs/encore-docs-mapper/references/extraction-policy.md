# Política de extracción de datos (Mapper)

Define cuándo extraer los datos del código y cuándo reutilizar la caché en `_encore_docs/assets/data/`. El paquete no trae
scripts de extracción: la haces tú, leyendo.

## Cache hit (reutilizar)

Usa el JSON existente cuando se cumplan **todas** estas condiciones:

1. El archivo existe en `_encore_docs/assets/data/<nombre>.json`.
2. El `mtime` del JSON es mayor que el `mtime` máximo entre todos los archivos fuente relevantes:
   - Para `modules.json`: mayor `mtime` dentro del código fuente (excluyendo `.encorelab/`, `_encore_sdd/`, `node_modules/`, `.git/`).
   - Para `deps.json`: mayor `mtime` del código fuente Y de `modules.json`.
3. El JSON tiene la forma actual (ver abajo). Si trae `schemaVersion`, vale `1`.

## Cache miss (regenerar)

En cualquier otro caso, haz la extracción:

1. Si existe `.encorelab/facts.json`, toma de ahí la lista de archivos (`files[].path`), su lenguaje (`files[].lang`) y sus
   líneas (`files[].loc`). Si no existe, usa Glob para listar archivos por extensión (`*.py`, `*.js`, `*.ts`, `*.go`,
   `*.java`) y Read para contar las líneas no vacías de cada archivo.
2. Arma `modules.json` con la forma que enseña `encore-arquitectura-3d/SKILL.md` (carpeta hermana), § *1. Recibir los
   datos*, más `language` en cada módulo.
3. Arma `deps.json` leyendo los imports de cada archivo: `nodes`, `edges` y `cycles`. Si no puedes leer los imports, deja
   `nodes` poblado y `edges: []`, y marca en `.config.json.pagesPlanned` que las dependencias no fueron extraídas.

## Forzar regeneración

Si el usuario pasa `--force-extract` a `/encore-docs-mapper`, ignora la caché y regenera. Respaldo del JSON anterior en `.backup-<timestamp>/assets/data/`.

## Cuando el Analyst invoca de forma aislada

Si el `Analyst` corre antes que el Mapper o en modo aislado y no encuentra `modules.json`/`deps.json`, debe hacer la **misma extracción** siguiendo esta misma política. El resultado se comparte: el Mapper posterior usará la caché.
