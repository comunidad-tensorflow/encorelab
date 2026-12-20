# Bases relacionales (PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, SQLite)

## Qué mirar al entender la base actual
- Claves primarias en todas las tablas; tipo (serial/identity, UUID, natural) y si son estables.
- Integridad referencial: claves foráneas declaradas o solo "por convención" en el código (búscalas en los joins).
- Índices: los que sirven a las consultas reales, los duplicados (mismo prefijo) y los que faltan en claves foráneas.
- Tipos: dinero en `NUMERIC/DECIMAL` (nunca `float`), fechas con zona horaria (`timestamptz`), textos con largo razonable,
  booleanos reales, enumeraciones como `CHECK` o tabla de catálogo.
- Normalización: grupos repetidos (`telefono1`, `telefono2`), columnas que mezclan conceptos, datos derivados guardados
  sin control, tablas de más de 40 columnas.
- Lógica en la base: triggers, procedimientos y vistas. Son reglas de negocio: documéntalas como claims.
- Seguridad: usuarios con más privilegios de los necesarios, datos personales sin clasificar, contraseñas sin hash.
- Particularidades del motor: `AUTO_INCREMENT` y collation en MySQL (usar `utf8mb4`), `IDENTITY` y `NOLOCK` en SQL
  Server, secuencias y `NUMBER` sin precisión en Oracle, tipos dinámicos en SQLite.

## Buenas prácticas para la base nueva
- Convención única de nombres (recomendado `snake_case`, tablas en plural o singular pero siempre igual).
- Clave primaria en todas las tablas; claves foráneas declaradas con índice; `ON DELETE` explícito.
- `NOT NULL` en todo lo obligatorio; `CHECK` para reglas simples; `UNIQUE` para identificadores de negocio (RUT, SKU).
- Dinero en `NUMERIC(p,s)` o entero en la unidad mínima; fechas en UTC con zona.
- `created_at` / `updated_at` y, si el negocio lo pide, tabla de auditoría.
- Migraciones versionadas como código; nunca cambios a mano en producción.
- Índices según las consultas (no "por si acaso"); revisar con `EXPLAIN`.
- Datos sensibles: mínimo necesario, cifrado de columnas críticas, roles con mínimo privilegio, retención definida.
- Particionar solo con volumen que lo justifique (decenas de millones de filas o datos por fecha).
