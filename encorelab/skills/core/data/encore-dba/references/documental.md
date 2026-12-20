# Bases documentales (MongoDB, DynamoDB, Firestore, Couchbase)

## Qué mirar
- Colecciones y la **forma real** de sus documentos: el esquema vive en el código (modelos Mongoose, clases, validadores
  `$jsonSchema`). Cuando la forma varía entre documentos, documenta las variantes y desde cuándo.
- Embebido vs. referencia: arreglos que crecen sin límite (riesgo de 16 MB en Mongo), datos duplicados entre colecciones
  y quién los mantiene sincronizados.
- Índices (incluido TTL, compuestos y de texto) contra las consultas del código.
- DynamoDB: clave de partición y de orden, índices secundarios, patrones de acceso (single-table design) y particiones
  calientes.
- Transacciones: dónde el negocio necesita atomicidad entre documentos.

## Buenas prácticas para la base nueva
- Diseñar por patrones de acceso, no por entidades; escribirlos primero.
- Validadores de esquema (`$jsonSchema`) o esquema en el código con versión de documento (`schema_version`).
- Embeber lo que se lee junto y es acotado; referenciar lo que crece o se comparte.
- Índices que cubran las consultas frecuentes; TTL para datos temporales.
- Si el modelo resulta muy relacional (muchos joins `$lookup`), evaluar migrar a relacional y decirlo con evidencia.
