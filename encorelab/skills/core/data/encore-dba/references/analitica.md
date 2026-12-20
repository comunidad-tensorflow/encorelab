# Bases analíticas (BigQuery, Snowflake, Redshift, ClickHouse, DuckDB)

## Qué mirar
- Modelo: estrella o copo (hechos y dimensiones), tablas anchas, historia lenta de dimensiones (SCD).
- Particionado y clustering contra los filtros reales (fecha casi siempre); costo de las consultas.
- Cargas: ETL/ELT, frecuencia, dependencias entre transformaciones (dbt, Airflow) y calidad de datos.

## Buenas prácticas
- Capas claras: crudo → limpio → modelado para el negocio.
- Transformaciones como código versionado (por ejemplo dbt) con pruebas de calidad (únicos, no nulos, relaciones).
- Particionar por fecha y agrupar por los filtros frecuentes; controlar costo por consulta.
- Datos personales seudonimizados en las capas de análisis.
