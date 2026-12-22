# Cómo pedirle el esquema a la persona (sin datos)

**En piloto automático y en etapa autónoma** (`encorelab mode`) esto no es un pedido: no lo escribes en el chat ni
esperas respuesta.
El mismo contenido queda como nota opcional en `_encore_sdd/datos/diagnostico.md`, sección «Lo que la persona puede
aportar después», dirigido a quien administre la base y sin el «y me avisas» ni la pregunta final. El ciclo sigue sin
esperarlo; si el archivo aparece en `_encore_sdd/inputs/db/`, lo toma el siguiente `encorelab db`.

En paso a paso: un solo mensaje, en su idioma, con este formato, y sigues sin esperar. Hazlo aunque el brief ya haya
avisado que se podía dejar el esquema, porque aquí va el comando del motor. No lo repitas si ya diste el comando o si el
volcado ya está en `_encore_sdd/inputs/db/`:

> Para entender la base de datos necesito **solo su estructura**, sin ningún dato de clientes ni registros. Es seguro
> compartirlo: describe tablas y columnas, no su contenido. Déjalo en `_encore_sdd/inputs/db/` y me avisas.
>
> 1. **Esquema** (obligatorio): `<comando del motor>`
> 2. **Tamaño de las tablas** (opcional, ayuda a planificar la migración): `<consulta del motor>`
> 3. **Consultas lentas** (opcional): `<fuente del motor>`
>
> Si no tienes acceso, dime quién lo administra y le preparo el pedido.

## Comandos por motor

`encorelab db` imprime los comandos de esquema ya con la carpeta de entradas del proyecto (`<output>/inputs/db/`,
entre comillas si tiene espacios): copia esos. Ninguno usa `>` ni tuberías, así que sirven igual en PowerShell, cmd
y bash. La primera línea de esa lista dice para quién es: en paso a paso se le pide a la persona, en los
modos sin preguntas queda como nota opcional. En ningún modo los ejecutas tú.

| Motor | Esquema (solo estructura) | Tamaño | Consultas lentas |
|---|---|---|---|
| PostgreSQL | `pg_dump --schema-only --no-owner --no-privileges -d <base> -f _encore_sdd/inputs/db/schema.sql` | `SELECT relname, n_live_tup, pg_total_relation_size(relid) FROM pg_stat_user_tables ORDER BY 3 DESC;` | `pg_stat_statements` (top 20 por `total_exec_time`) |
| MySQL / MariaDB | `mysqldump --no-data --routines --triggers --events --result-file=_encore_sdd/inputs/db/schema.sql <base>` | `SELECT table_name, table_rows, data_length+index_length FROM information_schema.tables WHERE table_schema='<base>';` | `performance_schema.events_statements_summary_by_digest` o el slow log |
| SQL Server | SSMS › Tareas › Generar scripts › *Solo esquema* (incluir índices, triggers, procedimientos) · `sqlpackage /Action:Extract /p:ExtractAllTableData=false` | `sp_spaceused` por tabla o `sys.dm_db_partition_stats` | Query Store (top consultas por duración) |
| Oracle | `expdp … CONTENT=METADATA_ONLY` o `DBMS_METADATA.GET_DDL` sobre `USER_OBJECTS` | `USER_SEGMENTS` (bytes) y `USER_TABLES.NUM_ROWS` | AWR / `V$SQL` ordenado por `ELAPSED_TIME` |
| SQLite | `sqlite3 <archivo.db> ".output _encore_sdd/inputs/db/schema.sql" ".schema"` | `SELECT name, (SELECT count(*) FROM …)` por tabla | — |
| MongoDB | `mongosh`: `db.getCollectionInfos()` (validadores) y `db.<col>.getIndexes()` → `_encore_sdd/inputs/db/mongo.json` | `db.<col>.stats()` (count, size) | profiler (`db.system.profile`) |
| Redis | dos comandos sueltos: `redis-cli INFO keyspace` y `redis-cli --scan --count 1000`; su salida va en `_encore_sdd/inputs/db/redis.txt` (son nombres de llaves, sin valores; basta una muestra por patrón, con `<id>` en lugar de cualquier dato de una persona) | `INFO memory` | `SLOWLOG GET 50` |
| Elasticsearch / OpenSearch | `GET /<índice>/_mapping` y `GET /<índice>/_settings` | `GET _cat/indices?v` | slow log del índice |
| Vectoriales | Configuración del índice: dimensiones, métrica, tipo de índice (HNSW, IVF), campos de metadatos, modelo de embeddings y su versión | número de vectores por colección | latencia p95 de búsqueda si la miden |
| Neo4j | `SHOW CONSTRAINTS`, `SHOW INDEXES`, `CALL db.schema.visualization()` | `MATCH (n) RETURN labels(n), count(*)` | `dbms.listQueries` / query log |
| BigQuery / Snowflake / ClickHouse | `INFORMATION_SCHEMA.COLUMNS` del dataset/esquema exportado a CSV | `INFORMATION_SCHEMA.TABLE_STORAGE` / `TABLES` | historial de consultas del motor |

Con ORM o migraciones versionadas en el repositorio, el esquema ya suele estar ahí: en paso a paso, pide el volcado solo
si dudas de que la base real coincida con las migraciones (pasa mucho en sistemas viejos con cambios hechos a mano en
producción). En los modos sin preguntas no lo pidas: toma las migraciones como verdad, registra el riesgo de deriva con
`encorelab decide add` (impacto alto) y agrega en `datos/migracion.md` un paso de validación que compare el esquema
real antes de migrar.
