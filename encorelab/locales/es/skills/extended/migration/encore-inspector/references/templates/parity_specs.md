---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: parity_specs
producedBy: inspector
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Parity Specs

> Estrategia de validación de equivalencia de comportamiento entre el legado y el sistema nuevo, adaptada al paradigma elegido en `paradigm_decision.md`.

## Estrategia general
- **Modos de validación aplicables** (marcar los usados):
  - [ ] Shadow mode (espejado de tráfico con comparación asíncrona)
  - [ ] Characterization tests (suite derivada del comportamiento actual del legado)
  - [ ] Contract tests (interfaces externas)
  - [ ] Data parity (snapshots y checksums)
  - [ ] Otro: <especificar>

## Criterios de "paridad aceptada"
- **Métrica primaria**: <ej: índice de divergencia funcional < 0,01% en N días consecutivos>
- **Ventana de observación**: <período de evaluación>
- **Criterio de bloqueo**: <cuándo una paridad insuficiente bloquea el cutover>

## Cobertura adaptada al paradigma

> Esta sección cambia según el paradigma destino confirmado en `paradigm_decision.md`.

### Sin cambio de paradigma
- Equivalencia funcional estándar: misma entrada → misma salida → mismo efecto colateral observable.

### Cambio síncrono → event-driven
- **Orden de mensajes**: <criterio de aceptación por canal / partición>
- **Idempotencia**: <prueba de que el reprocesamiento no duplica el efecto>
- **Consistencia eventual**: <ventana máxima de propagación aceptada>
- **Comportamiento ante falla de cola**: <retry, DLQ, replay>

### Cambio procedural → OO
- **Invariantes en aggregates**: <conjunto a validar>
- **Validación en factories / constructores**: <casos críticos>

### Cambio OO → funcional
- **Inmutabilidad**: <puntos críticos a observar>
- **Ausencia de side effects esperados**: <dónde el legado tenía efecto colateral implícito>
- **Equivalencia bajo composición**: <las funciones compuestas equivalen al flujo legado>

## Tipos de prueba a aplicar
- **Funcionales**: <descripción, herramienta>
- **Contrato**: <descripción, herramienta>
- **Carga / performance**: <descripción, objetivos>
- **Resiliencia** (si aplica): <falla de cola, dependencia externa no disponible>

## Reuso de characterization_specs del equipo de descubrimiento
- **Origen**: `_encore_sdd/characterization_specs/` o equivalente disponible.
- **Adaptaciones necesarias para el sistema nuevo**: <texto>

## Excepciones
> Solo cuando hay pantallas: las deviations aprobadas en `screen_deviation_log.md`.

- <DEV-XXX>: <qué diverge y cómo cambia la prueba de paridad>

## Salidas
- `parity_tests/*.feature`: escenarios en Gherkin para los flujos críticos.

## Notas
<Observaciones adicionales.>
