> Copia local del catálogo consultivo. La fuente canónica está en `templates/migration/catalogs/paradigm_catalog.md`.
> Esta copia se instala junto con el agente para que tenga acceso al catálogo dentro del proyecto del usuario, sin depender de la ubicación del paquete npm.

# Paradigm Catalog (copia local)

## Catálogo de paradigmas

### Procedural
- **Características**: funciones de nivel superior, flujo lineal en controllers, ausencia de clases o uso ornamental, datos como dicts/structs, side effects abiertos.
- **Ejemplos en el legado**: scripts PHP clásicos, COBOL batch, sistemas Perl pre-OO, scripts shell.
- **Señales en `_encore_sdd/`**: dominio descrito como "funciones", flujos lineales en `process_flows`, ausencia de aggregates explícitos.

### OO clásico
- **Características**: jerarquía de clases, herencia fuerte, patrón Active Record, lógica acoplada a los modelos.
- **Ejemplos en el legado**: Rails monolítico, Django tradicional, Java EE pre-DI, .NET WebForms / clásico.
- **Señales en `_encore_sdd/`**: clases con responsabilidades amplias, herencia en el domain model, controllers anémicos que llaman a métodos del modelo.

### OO con DI
- **Características**: contenedores de inyección, interfaces explícitas, patrón Repository / Service, separación clara entre capas.
- **Ejemplos en el legado**: Spring moderno, .NET 6+, NestJS, Symfony moderno.
- **Señales en `_encore_sdd/`**: aggregates explícitos, interfaces de repositorio, ausencia de Active Record.

### Funcional
- **Características**: inmutabilidad dominante, funciones puras, composición, ausencia de side effects implícitos, tipado rico.
- **Ejemplos en el legado**: Haskell, Elm, F#, Scala funcional, Clojure.
- **Señales en `_encore_sdd/`**: tipos algebraicos, ausencia de clases, flujo expresado como composición.

### Event-driven (asíncrono)
- **Características**: colas / tópicos, handlers desacoplados, ausencia de flujo lineal, consistencia eventual, idempotencia explícita.
- **Ejemplos en el legado**: backends Node modernos orientados a colas, sistemas con uso intensivo de SQS / Kafka, microservicios asíncronos.
- **Señales en `_encore_sdd/`**: eventos en el domain model, integraciones vía cola, procesos de larga duración con retry.

### Actor model
- **Características**: actores aislados con mailbox, supervisión, aislamiento de estado.
- **Ejemplos en el legado**: Erlang / Elixir / OTP, Akka.
- **Señales en `_encore_sdd/`**: procesos supervisados, mensajes entre actores.

### Dataflow
- **Características**: pipelines declarativos, transformaciones en flujo, ausencia de bucles imperativos en el dominio.
- **Ejemplos en el legado**: ETLs clásicos, Spark, Flink.
- **Señales en `_encore_sdd/`**: descripción en DAG, transformaciones por etapas.

## Mapeo stack → paradigma natural

| Stack objetivo | Paradigma natural | Alternativas viables | Notas |
|---|---|---|---|
| Node.js 20 (Fastify, Express, NestJS) | event-driven asíncrono | OO con DI (NestJS), funcional ligero | runtime async-first; el bloqueo de CPU pesado va a worker threads |
| Go (net/http, Echo, Fiber) | CSP / goroutines (event-driven ligero) | procedural estructurado | concurrencia vía channels; OO simulada mediante interfaces |
| Rust (axum, Actix, tokio) | ownership / async funcional | event-driven | inmutabilidad por defecto, seguridad vía tipos |
| Elixir / Phoenix | actor model (BEAM) | funcional | supervisión vía OTP |
| Python moderno (FastAPI, Django 5) | OO con DI o procedural rico | event-driven (Celery, asyncio) | la elección depende del framework |
| Kotlin (Spring Boot, Ktor) | OO con DI | event-driven (Reactor) | las corrutinas habilitan un async ergonómico |
| .NET 8 (ASP.NET Core, Minimal API) | OO con DI | event-driven (Channels, MediatR) | tradición OO + asincronía de primera clase |
| Java moderno (Spring Boot 3, Quarkus) | OO con DI | event-driven (Project Reactor) | las bibliotecas funcionales son posibles pero no dominantes |
| Ruby moderno (Rails 7, Hanami) | OO clásico (Rails) u OO con DI (Hanami) | funcional ligero (dry-rb) | Rails dicta Active Record; Hanami usa DI intensivamente |
| TypeScript serverless (AWS Lambda, Cloudflare Workers) | event-driven | funcional | invocación por evento; el cold start influye en el diseño |

## Tabla de gaps típicos por par

| De → A | Gap principal | Implicaciones concretas |
|---|---|---|
| procedural → event-driven | sincronía → asincronía | la respuesta deja de ser inmediata; el manejo de errores pasa a ser retry/DLQ; la idempotencia es obligatoria; el orden de los eventos empieza a importar |
| procedural → OO con DI | datos como dict → aggregates | las invariantes quedan dentro de los aggregates; la lógica deja de vivir en los controllers; dependencias vía interfaces |
| procedural → funcional | side effects abiertos → puros + aislados | la mutabilidad pasa a ser excepción; la composición reemplaza a la secuencia; tipos algebraicos para los estados |
| OO clásico → event-driven | flujo síncrono → coreografía | las acciones dejan de ser atómicas; las transacciones distribuidas pasan a ser sagas; consistencia fuerte → eventual |
| OO clásico → OO con DI | herencia → composición vía interfaces | desaparece Active Record; la persistencia pasa a ser un repositorio; las pruebas ganan mocks naturales |
| OO clásico → funcional | encapsulamiento mutable → inmutabilidad | los métodos con efecto pasan a ser funciones puras + actualización explícita; el estado se expresa como una secuencia de transformaciones |
| OO con DI → event-driven | comando síncrono → evento | el retorno deja de ser inmediato; la orquestación pasa a ser coreografía; orden por clave |
| OO con DI → funcional | mocks → composición testeable | la DI deja de ser por interfaz y pasa a ser por argumento de función |
| funcional → event-driven | composición síncrona → mensajería | la latencia aumenta; la falla pasa a ser un mensaje en la DLQ; estado distribuido |
| event-driven → procedural síncrono | poco natural; solo tiene sentido en sistemas pequeños | colapsar los handlers en llamadas directas; pérdida de desacoplamiento; vuelve la consistencia fuerte |
| dataflow → event-driven | DAG declarativo → coreografía mutable | el control se vuelve menos predecible; el orden debe garantizarse por clave |
| actor model → OO con DI | mensajes entre actores → llamadas síncronas | pérdida de aislamiento de fallas; la supervisión debe pasar a ser try/catch o un retry orquestado |
