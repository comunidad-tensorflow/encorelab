# Motores de búsqueda (Elasticsearch, OpenSearch, Solr, Meilisearch, Typesense)

## Qué mirar
- Índices y mapeos: campos `text` vs `keyword`, analizadores (idioma español, sinónimos), mapeos dinámicos que crecen
  sin control.
- De dónde vienen los datos (sincronización con la base principal) y cuánto atraso se tolera.
- Alias, réplicas y shards; tamaño por shard.

## Buenas prácticas
- Es un índice derivado, no la fuente de verdad: debe poder reconstruirse desde la base principal.
- Mapeos explícitos (desactivar el dinámico en producción); analizador en español cuando corresponde.
- Reindexado con alias (sin corte); versión del mapeo en el nombre del índice.
- Sincronización con eventos o CDC, con monitoreo de atraso.
