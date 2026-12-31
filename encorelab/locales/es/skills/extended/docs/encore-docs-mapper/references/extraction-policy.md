# Política de extracción de datos (Mapper)

Define cuándo invocar los scripts de extracción y cuándo reutilizar la caché en `_encore_docs/assets/data/`.

## Cache hit (reutilizar)

Usa el JSON existente cuando se cumplan **todas** estas condiciones:

1. El archivo existe en `_encore_docs/assets/data/<nombre>.json`.
2. El `mtime` del JSON es mayor que el `mtime` máximo entre todos los archivos fuente relevantes:
   - Para `modules.json`: mayor `mtime` dentro del código fuente (excluyendo `.encorelab/`, `_encore_sdd/`, `node_modules/`, `.git/`).
   - Para `deps.json`: mayor `mtime` del código fuente Y de `modules.json`.
3. El `schemaVersion` del JSON es compatible con la versión actual (1).

## Cache miss (regenerar)

En cualquier otro caso, invoca el script Python correspondiente:

```bash
python templates/documentation/scripts/extract_modules.py \
    --root . \
    --out _encore_docs/assets/data/modules.json

python templates/documentation/scripts/extract_deps.py \
    --modules _encore_docs/assets/data/modules.json \
    --out _encore_docs/assets/data/deps.json
```

## Python no disponible

Haz la extracción inline en el motor de IA:

1. Usa Glob para listar archivos por extensión (`*.py`, `*.js`, `*.ts`, `*.go`, `*.java`).
2. Usa Read para contar las líneas no vacías de cada archivo.
3. Arma una estructura idéntica al schema de `modules.json` (ver `specs/encore-docs/design.md`).
4. Para `deps.json`, a falta de un parser AST, empieza con `nodes` poblado y `edges: []`. Marca en `.config.json.pagesPlanned` que las dependencias no fueron extraídas.

## Forzar regeneración

Si el usuario pasa `--force-extract` a `/encore-docs-mapper`, ignora la caché y regenera. Respaldo del JSON anterior en `.backup-<timestamp>/assets/data/`.

## Cuando el Analyst invoca de forma aislada

Si el `Analyst` corre antes que el Mapper o en modo aislado y no encuentra `modules.json`/`deps.json`, debe invocar los **mismos scripts** siguiendo esta misma política. El resultado se comparte: el Mapper posterior usará la caché.
