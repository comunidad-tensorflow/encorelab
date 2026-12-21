# [Nombre de la unit], Tareas de implementación

> Plantilla del archivo `tasks.md`. Se centra en una secuencia de tareas ejecutables para reimplementar la unit a partir del legado, con trazabilidad al código original.

## Prerrequisitos
- [ ] Las dependencias de la unit listadas en `design.md` están disponibles
- [ ] Schema/migraciones de la base de datos compatibles (si aplica)
- [ ] Variables de entorno / configuraciones necesarias documentadas

## Tareas

> Cada tarea referencia el archivo del legado del que se extrajo el comportamiento.

- [ ] T-01, [Descripción de la tarea]
  - Origen en el legado: `ruta/archivo.ext:línea`
  - Criterio de terminado: [cómo validar]
  - Confianza: 🟢 / 🟡 / 🔴

- [ ] T-02, [Descripción de la tarea]
  - Origen en el legado: `ruta/archivo.ext:línea`
  - Criterio de terminado: [cómo validar]
  - Confianza: 🟢 / 🟡 / 🔴

## Tareas de prueba

- [ ] TT-01, Prueba del happy path del flujo principal (ver `requirements.md`, Criterios de aceptación)
- [ ] TT-02, Prueba del caso de error principal
- [ ] TT-03, [Otros escenarios relevantes]

## Tareas de migración de datos (si aplica)

- [ ] TM-01, [Migración de datos X, con referencia al schema legado]

## Orden sugerido
1. [Qué tareas deben hacerse primero y por qué]
2. [Bloqueos entre tareas]

## Lagunas pendientes (🔴)
[Lista aquí las decisiones que dependen de validación humana antes de la implementación]
[En piloto automático: cada laguna con el supuesto adoptado, su decisión `D-00N` y la prueba `TT-NN` que delataría el error; la implementación no espera la validación humana]
