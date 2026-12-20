# Checklist de respeto al paradigma objetivo

Lista de verificación rápida que el Designer aplica antes de cerrar `target_architecture.md` y `target_domain_model.md`.

## Event-driven

- [ ] Los eventos tienen nombre en pasado (`PedidoCriado`, no `CriarPedido`).
- [ ] Cada evento tiene un schema explícito con versionado.
- [ ] Los comandos y los eventos son distintos.
- [ ] La idempotencia está garantizada por construcción (event ID, clave de deduplicación).
- [ ] El orden de los mensajes se maneja mediante una clave de particionamiento.
- [ ] Saga / orquestador para transacciones distribuidas, con compensación.
- [ ] Outbox table para garantizar at-least-once entre la BD y la cola.
- [ ] DLQ definida para fallas terminales.

## OO con DI

- [ ] Interfaces explícitas para las dependencias externas.
- [ ] Contenedor de inyección configurado por bounded context.
- [ ] Los aggregates no dependen de la infraestructura (sin persistencia dentro del aggregate).
- [ ] Los repositorios concretos viven en la capa de infraestructura.
- [ ] Active Record explícitamente prohibido.

## Funcional

- [ ] Tipos inmutables en el dominio.
- [ ] Funciones puras en el núcleo; side effects en el borde.
- [ ] El estado es una secuencia de transformaciones, no una mutación.
- [ ] Se usa composición para construir los flujos.
- [ ] Tipos algebraicos (sum types) para estados disjuntos.

## Actor model

- [ ] Cada actor tiene su mailbox y un estado aislado.
- [ ] Supervisión jerárquica definida.
- [ ] Los mensajes entre actores son inmutables.
- [ ] Persistencia mediante event sourcing o snapshot.

## Procedural / dataflow

- [ ] Flujo expresado como pipeline de transformaciones.
- [ ] Sin mutación compartida.
- [ ] Etapas independientes y testeables de forma aislada.

## General (cualquier paradigma)

- [ ] Cada elemento apunta a un origen en el legado o a `discard_log.md`.
- [ ] Bounded contexts justificados por cohesión, no por la estructura legada.
- [ ] El diagrama Mermaid se renderiza sin errores.
- [ ] Decisiones arquitectónicas documentadas en formato ADR resumido.
