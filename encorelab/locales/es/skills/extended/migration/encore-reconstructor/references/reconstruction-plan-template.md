# Reconstruction Plan — {{PROJECT_NAME}}

**Stack:** {{STACK}}
**Generado en:** {{DATE}}
**Estado:** {{TOTAL}} tareas | {{DONE}} concluidas | {{PENDING}} pendientes

---

## Alertas de pre-vuelo

> Revisa estos puntos antes de iniciar. Los gaps marcados con ⚠️ bloquean la tarea asociada.

<!-- Piloto automático: los gaps no bloquean. Escribe en lugar de la línea de arriba
     «> Resueltos por supuesto en piloto automático. Revísalos después con `encorelab decide list`.»
     y agrega al final de cada alerta «Supuesto adoptado: …» -->

{{#each PREFLIGHT_ALERTS}}
- ⚠️ **{{this.gap}}** — bloquea la Tarea {{this.task_number}} ({{this.task_name}})
{{/each}}

{{#if NO_ALERTS}}
Ningún gap crítico identificado. Puedes iniciar con seguridad.
<!-- Piloto automático: escribe en su lugar «Ningún gap crítico: ejecución iniciada.» -->
{{/if}}

---

## Tareas

### Tarea 01 — Schema de la Base de Datos
**Estado:** pending
**Lee:** `_encore_sdd/erd-complete.md`, `_encore_sdd/data-dictionary.md`
**Construye:** migrations, schema, modelos ORM (según el stack detectado)
**Listo cuando:** Todas las tablas del ERD existen con tipos, constraints y foreign keys correctos

---

### Tarea 02 — Entidades de Dominio
**Estado:** pending
**Lee:** `_encore_sdd/domain.md`, `_encore_sdd/data-dictionary.md`
**Construye:** entidades, value objects, validaciones de dominio
**Listo cuando:** Todas las entidades implementadas con las reglas de negocio descritas

---

### Tarea 03 — Máquinas de Estado
**Estado:** pending
**Lee:** `_encore_sdd/state-machines.md`
**Construye:** implementación de los flujos de estado de cada entidad
**Listo cuando:** Todos los estados y transiciones documentados están implementados
**Obs:** Omitir esta tarea si `_encore_sdd/state-machines.md` no existe

---

<!-- COMPONENT_TASKS_START -->
<!-- El Reconstructor inserta aquí una tarea por unit, en el orden bottom-up determinado por dependencies.md -->
<!-- Ejemplo de tarea de unit: -->

### Tarea 04 — [Nombre de la Unit]
**Estado:** pending
**Lee:** `_encore_sdd/[unit]/requirements.md`, `_encore_sdd/[unit]/design.md`, `_encore_sdd/[unit]/tasks.md`, `_encore_sdd/dependencies.md`
**Construye:** [ruta del módulo según el stack]
**Listo cuando:** [criterio de aceptación extraído de requirements.md, campo "Dado/Cuando/Entonces"]
**Alerta:** [si hay un gap asociado, descríbelo aquí]

<!-- COMPONENT_TASKS_END -->

---

### Tarea {{API_N}} — Capa de API
**Estado:** pending
**Lee:** `_encore_sdd/openapi/[lista de archivos]`
**Construye:** endpoints, controllers, middlewares, autenticación
**Listo cuando:** Todos los endpoints responden conforme a los contratos OpenAPI

---

### Tarea {{STORIES_N}} — Flujos de Usuario
**Estado:** pending
**Lee:** `_encore_sdd/user-stories/[lista de archivos]`
**Construye:** integración end-to-end, flujos completos de usuario
**Listo cuando:** Todos los criterios de aceptación de las user stories están satisfechos
