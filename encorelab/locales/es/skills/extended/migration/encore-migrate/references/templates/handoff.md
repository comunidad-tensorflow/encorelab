---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: handoff
producedBy: orchestrator
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

# Handoff para el Agente de Codificación

> Este documento es la puerta de entrada para el agente de codificación (Claude Code, Codex, Cursor, Antigravity, etc.) que va a escribir el sistema nuevo a partir de las specs.

## ⚠️ Lectura obligatoria primero

1. **`paradigm_decision.md`**, lectura innegociable. El paradigma objetivo moldea cómo debe ocurrir toda la codificación.
2. **`topology_decision.md`**, lectura innegociable. La topología elegida (preservar / modernizar / híbrido) define el árbol de carpetas y la frontera entre módulos.
3. **`screen_modernization_decision.md`**, lectura innegociable cuando el legado tiene UI. El modo elegido (literal / modernizado / híbrido) define cómo el codificador materializará las pantallas.

## Orden de lectura recomendado

1. `paradigm_decision.md` (obligatorio, primero)
2. `topology_decision.md` (obligatorio, segundo)
3. `screen_modernization_decision.md` (obligatorio cuando hay UI; omitir si el Screen Translator corrió en modo skipped)
4. `migration_brief.md`
5. `target_business_rules.md`
6. `migration_strategy.md`
7. `target_architecture.md`
8. `target_domain_model.md`
9. `target_data_model.md`
10. `data_migration_plan.md`
11. `target_screens.md` (cuando hay UI)
12. `parity_specs.md` + `parity_tests/`
13. `screen_deviation_log.md` (consultivo, cuando hay UI)
14. `risk_register.md` + `cutover_plan.md`
15. `discard_log.md` (consultivo)
16. `ambiguity_log.md` (consultivo)

## Lista de artefactos producidos

| Artefacto | Producido por | Estado |
|---|---|---|
| migration_brief.md | orchestrator | creado |
| paradigm_decision.md | paradigm_advisor | creado |
| target_business_rules.md | curator | creado |
| discard_log.md | curator | creado |
| migration_strategy.md | strategist | creado |
| risk_register.md | strategist | creado |
| cutover_plan.md | strategist | creado |
| topology_decision.md | designer (Fase 1) | creado |
| target_architecture.md | designer | creado |
| target_domain_model.md | designer | creado |
| target_data_model.md | designer | creado |
| data_migration_plan.md | designer | creado |
| screen_modernization_decision.md | screen_translator (Fase 1) | creado / skipped |
| target_screens.md | screen_translator | creado / skipped |
| screen_deviation_log.md | screen_translator | creado / vacío |
| _encore_sdd/screens/inventory.json | screen_translator | creado / vacío |
| _encore_sdd/screens/golden/manifest.yaml | screen_translator | creado / opcional |
| parity_specs.md | inspector | creado |
| parity_tests/*.feature | inspector | <N> archivos |
| ambiguity_log.md | orchestrator | consolidado |

## Bloqueadores para empezar la implementación
> Ítems que necesitan una decisión humana antes de que el agente de codificación comience.

- <AMB-XXX: descripción corta + dónde decidir>
- <o: ningún bloqueador, continuar>

## Ítems derivados a codificación
> Ítems de `ambiguity_log.md` con estado `DERIVADO A CODIFICACIÓN`: no bloquean, pero el agente de codificación tiene que resolverlos en la tarea que tocan.

- <AMB-XXX: descripción corta + módulo o contexto que afecta>
- <o: ningún ítem derivado>

## Próximos pasos para el agente de codificación

1. **Leer `paradigm_decision.md` e internalizarlo**: el paradigma objetivo es <del paradigm_decision>. Toda elección de código debe honrar ese paradigma.
2. **Leer `topology_decision.md` e internalizarlo**: la topología elegida es <preservar | modernizar | híbrido>. Usa el esbozo del árbol registrado en ese artefacto como base para crear la estructura de carpetas del nuevo repositorio.
3. **Leer `screen_modernization_decision.md` e internalizarlo** (cuando hay UI): el modo de traducción de pantallas es <literal | modernizado | híbrido>. En literal, materializa byte a byte (o pixel-equivalente) lo que está en `target_screens.md`; en modernizado, honra la jerarquía de componentes, los tokens y los 4 estados (idle, loading, error, success).
4. **Configurar el repositorio nuevo** con el stack declarado en `migration_brief.md` y la topología decidida.
5. **Implementar bottom-up** siguiendo `target_architecture.md` y `target_domain_model.md`:
   - infraestructura → datos → dominio → aplicación → bordes.
6. **Implementar las pantallas** consumiendo `target_screens.md` como contrato literal. En modo literal con golden files presentes en `_encore_sdd/screens/golden/`, el resultado de la implementación debe coincidir con el golden file dentro de las `normalizationRules` declaradas en el `manifest.yaml`.
7. **Escribir las pruebas** a partir de `parity_specs.md` y `parity_tests/*.feature` desde el inicio. Honrar la sección § Excepciones, que refleja las deviations aprobadas en `screen_deviation_log.md`.
8. **Para cada componente**, validar que respete el paradigma elegido (señales explícitas en `target_architecture.md § Respeto al paradigma elegido`) y la topología elegida (señales explícitas en `target_architecture.md § Respeto a la topología elegida`).
9. **Para la migración de datos**, seguir `data_migration_plan.md`.
10. **Para el cutover**, seguir `cutover_plan.md` y los criterios go/no-go.

## Ítems autodecididos (solo si se ejecutó en --auto)
> Listar aquí los ítems cuyo default se aplicó sin confirmación humana. Se recomienda revisarlos antes del cutover.

- <o: pipeline ejecutado en modo interactivo, ningún ítem autodecidido>

## Notas finales
<Observaciones del orquestador para el agente de codificación.>
