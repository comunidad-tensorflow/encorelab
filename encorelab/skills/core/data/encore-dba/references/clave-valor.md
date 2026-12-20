# Clave-valor y caché (Redis, Memcached, Valkey)

## Qué mirar
- Para qué se usa: caché, sesiones, colas, contadores, bloqueos, pub/sub. Cada uso tiene otro riesgo.
- Patrones de llaves (`usuario:<id>:carro`) y su tiempo de vida (TTL); llaves sin TTL que crecen para siempre.
- Si es **fuente de verdad** o solo copia: si se pierde, ¿se pierde negocio? (persistencia RDB/AOF).
- Invalidación de caché: quién la borra cuando cambia el dato original.

## Buenas prácticas para la versión nueva
- Convención de llaves documentada, con prefijo por dominio y versión.
- TTL en todo lo que es caché; política de expulsión explícita (`maxmemory-policy`).
- Nunca como única fuente de verdad sin persistencia y respaldo.
- Colas: considerar un broker dedicado si se necesitan reintentos y garantías.
- Credenciales y TLS; nada de datos personales en llaves.
