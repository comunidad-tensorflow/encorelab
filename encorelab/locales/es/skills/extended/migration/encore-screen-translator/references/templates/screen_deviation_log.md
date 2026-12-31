---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: screen_deviation_log
producedBy: screen-translator
mode: append-only
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

# Screen Deviation Log

> Registro de toda divergencia entre el legado y la spec generada en `target_screens.md`. Append-only. Las deviations pendientes bloquean el handoff al Inspector.
> Las deviations aprobadas se propagan a `parity_specs.md § Excepciones` cuando el Inspector se ejecute.

## Convenciones

- **ID**: `DEV-NNN` (secuencial, tres dígitos).
- **Tipo**:
  - `tecnica`: limitación técnica del destino (ej.: terminal Windows sin UTF-8 sin `chcp 65201`).
  - `modernizacion`: divergencia intencional derivada del modo modernizado.
  - `plataforma`: divergencia forzada por incompatibilidad de plataforma (ej.: Win16 → web).
  - `correccion`: bug visual del legado que el destino corrige (ej.: typo en un label).
- **Aprobación**: `pendiente` | `aprobado` | `rechazado`.
- Deviation `aprobado` → también listada en `parity_specs.md § Excepciones`.
- Deviation `pendiente` → bloquea el handoff al Inspector.
- Deviation `rechazado` → archivada con una nota explícita; el agente regenera la pantalla en modo conforme.

## Resumen

- **Total**: <N>
- **Pendientes**: <N>
- **Aprobadas**: <N>
- **Rechazadas**: <N>

## Entradas

### DEV-001

| Campo | Valor |
|---|---|
| Pantalla afectada | <nombre-canonico> |
| Tipo | `tecnica` \| `modernizacion` \| `plataforma` \| `correccion` |
| Descripción | <qué diverge entre el legado y el nuevo> |
| Motivo | <por qué la divergencia es necesaria o aceptable> |
| Origen en el legado | <archivo:línea> |
| Implicación para parity tests | <ej.: comparación byte a byte falsa, usar comparación semántica> |
| Aprobación | `pendiente` \| `aprobado` \| `rechazado` |
| Aprobado por | <nombre o identificador, cuando está aprobado> |
| Aprobado el | <ISO-8601, cuando está aprobado> |
| Se propaga a `parity_specs.md § Excepciones` | sí \| no |

### DEV-002

(repetir el bloque anterior para cada deviation)

## Pantallas con más de una deviation

| Pantalla | IDs |
|---|---|
| <pantalla X> | DEV-001, DEV-007 |

## Notas

<Observaciones generales sobre el conjunto de deviations: patrones, aprendizajes válidos para futuras migraciones en el mismo par origen→destino, sugerencias de un adapter mejorado para v2.>
