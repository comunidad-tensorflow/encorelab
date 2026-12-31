# Reconstruction Plan — {{PROJECT_NAME}}

**Fuente:** migración
**Paradigma objetivo:** {{PARADIGM}}
**Topología:** {{TOPOLOGY}}
**Stack:** {{STACK}}
**Estrategia:** {{STRATEGY}}
**Generado en:** {{DATE}}
**Estado:** {{TOTAL}} tareas | {{DONE}} concluidas | {{PENDING}} pendientes

---

## Alertas de pre-vuelo

> Revisa antes de iniciar. Los ítems REFERIDOS A CODIFICACIÓN en `ambiguity_log.md` que afectan tareas específicas están marcados.

<!-- Piloto automático: es informativo y la ejecución empieza sin esta revisión. Escribe en lugar de la línea de arriba
     «> Resueltos por supuesto en piloto automático. Revísalos después con `encorelab decide list`.»
     y agrega al final de cada ítem marcado «Supuesto adoptado: …» -->

{{#each PREFLIGHT_ALERTS}}
- ⚠️ **{{this.item}}** — afecta la Tarea {{this.task_number}} ({{this.task_name}}). Origen: `_encore_sdd/migration/ambiguity_log.md`
{{/each}}

{{#if NO_ALERTS}}
Ningún ítem bloqueante. Puedes iniciar.
<!-- Piloto automático: escribe en su lugar «Ningún ítem bloqueante: ejecución iniciada.» -->
{{/if}}

---

## Tareas

### Tarea 01 — Setup del Proyecto Nuevo
**Estado:** pending
**Lee:** `_encore_sdd/migration/topology_decision.md`, `_encore_sdd/migration/paradigm_decision.md`
**Construye:** estructura inicial de carpetas/módulos, configuración base, dependencias mínimas
**Listo cuando:** El esqueleto del repositorio nuevo coincide con la topología aprobada y el paradigma elegido

---

### Tarea 02 — Schema de la Base de Datos Objetivo
**Estado:** pending
**Lee:** `_encore_sdd/migration/target_data_model.md`
**Construye:** migrations, schema, modelos ORM (según el stack)
**Listo cuando:** Todas las tablas/colecciones del modelo de datos objetivo existen con tipos, constraints y relaciones correctos

---

### Tarea 03 — Plan de Migración de Datos
**Estado:** pending
**Lee:** `_encore_sdd/migration/data_migration_plan.md`, `_encore_sdd/migration/target_data_model.md`
**Construye:** scripts/jobs de ETL, validaciones de integridad, rollback
**Listo cuando:** Scripts de migración probados en un volumen representativo; las validaciones coinciden con el plan
**Tope:** Se prueba solo con datos sintéticos o fixtures en una base local o efímera; nunca contra la base real ni con datos reales, y tampoco se piden (vale en paso a paso y en piloto automático)
**Obs:** Omitir si la estrategia en `migration_strategy.md` no implica migración de datos (ej: sistema nuevo desde cero sin datos legados)

---

### Tarea 04 — Entidades de Dominio Objetivo
**Estado:** pending
**Lee:** `_encore_sdd/migration/target_domain_model.md`, `_encore_sdd/migration/target_business_rules.md`
**Construye:** entidades, value objects, agregados, reglas de negocio
**Listo cuando:** Dominio implementado según el modelo objetivo, reglas de negocio cubiertas por tests

---

<!-- MODULE_TASKS_START -->
<!-- El Reconstructor inserta aquí una tarea por módulo identificado en target_architecture.md, en orden de dependencia. -->
<!-- Ejemplo: -->

### Tarea 05 — [Nombre del Módulo]
**Estado:** pending
**Lee:** `_encore_sdd/migration/target_architecture.md` (sección `[módulo]`), `_encore_sdd/migration/target_domain_model.md`, `_encore_sdd/migration/target_business_rules.md`
**Construye:** [ruta del módulo según la topología aprobada]
**Listo cuando:** [criterio de paridad extraído de parity_specs.md, si aplica; si no, criterio en target_architecture.md]
**Alerta:** [si hay un ítem REFERIDO A CODIFICACIÓN asociado]

<!-- MODULE_TASKS_END -->

---

### Tarea {{CUTOVER_N}} — Cutover
**Estado:** pending
**Lee:** `_encore_sdd/migration/cutover_plan.md`
**Construye:** scripts/checklists de cutover, switch de tráfico, plan de rollback ejecutable
**Listo cuando:** El sistema nuevo recibe tráfico según el plan y el legado puede apagarse/congelarse según lo decidido
**Tope:** El switch de tráfico y el apagado o congelamiento del legado no los decide ni los ejecuta el Reconstructor por su cuenta: son de la persona. Los scripts, el checklist y el rollback se construyen y se verifican en dry-run. En piloto automático la tarea queda `done` con eso y con la nota «ejecución pendiente de la persona» (también en `risks` del handoff y en una decisión de impacto `alto`)

---

### Tarea {{PARITY_N}} — Validación de Paridad
**Estado:** pending
**Lee:** `_encore_sdd/migration/parity_specs.md`, `_encore_sdd/migration/parity_tests/[lista de archivos .feature]`
**Construye:** suite de tests de paridad corriendo contra el legado y el nuevo, informe de divergencias
**Listo cuando:** Todos los flujos críticos definidos en parity_specs.md pasan en los dos sistemas con resultados equivalentes
