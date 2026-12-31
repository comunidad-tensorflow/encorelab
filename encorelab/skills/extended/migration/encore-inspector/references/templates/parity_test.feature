# Plantilla de escenario Gherkin para parity_tests/.
# Cada archivo debe cubrir un flujo crítico identificado en process_flows del legado.
# Adaptar los criterios al paradigma destino según `parity_specs.md`.

# language: es
# spec-id: PT-001
# trazabilidad:
#   process_flows: <ref al flujo en _encore_sdd>
#   target_architecture: <ref a un componente en target_architecture.md>
#   paradigma_destino: <de paradigm_decision.md>

Característica: <Nombre del flujo>
  Como <actor>
  Quiero <acción>
  Para <objetivo>

  # Criterio general de paridad aplicado a este escenario.
  # Cuando el paradigma destino es event-driven, expresar aquí la tolerancia de consistencia eventual.
  @paridad @critico
  Escenario: <descripción>
    Dado <precondición observable>
    Y <precondición secundaria>
    Cuando <acción ejecutada vía API / comando / evento de entrada>
    Entonces <efecto observable en el sistema nuevo>
    Y <efecto observable persiste después de <ventana de propagación>>

  # Escenario específico para validar idempotencia (event-driven, retry seguro).
  @paridad @idempotencia
  Escenario: El reprocesamiento no duplica el efecto
    Dado <precondición>
    Cuando <acción> se procesa una vez
    Y <acción> se reentrega por retry
    Entonces el efecto observable es idéntico al de la primera entrega

  # Escenario específico para validar el orden en paradigma event-driven.
  @paridad @orden
  Escenario: El orden de los eventos se respeta por clave
    Dado <clave de particionamiento>
    Cuando <evento A> se publica antes de <evento B> con la misma clave
    Entonces <efecto observable> refleja el orden A → B
