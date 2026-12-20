# Informe de los Fiscales

Fiscales: claude, codex · muestra 20 claims · juzgadas 20

| Indicador | Valor |
|---|---|
| Acuerdo entre fiscales | 70% |
| Tasa de alucinación (ambos: sin sustento) | 0% |
| Claims con reparos (alucinación + disputa + exagerada) | 50% |
| Verificadas por ambos | 10 |
| En disputa (decide el humano) | 6 |

## Decisiones

| Claim | Declarada | Veredictos | Resultado | Acción |
|---|---|---|---|---|
| C-inventario-009 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-003 | confirmed | claude: partial, codex: partial | overstated | → inferred |
| C-inventario-007 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-002 | confirmed | claude: partial, codex: partial | overstated | → inferred |
| C-inventario-011 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-006 | confirmed | claude: supported, codex: partial | disputed | → inferred |
| C-inventario-004 | confirmed | claude: supported, codex: partial | disputed | → inferred |
| C-proyecto-001 | confirmed | claude: supported, codex: partial | disputed | → inferred |
| C-inventario-015 | confirmed | claude: partial, codex: partial | overstated | → inferred |
| C-proyecto-004 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-inventario-002 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-005 | confirmed | claude: supported, codex: partial | disputed | → inferred |
| C-inventario-001 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-009 | confirmed | claude: supported, codex: partial | disputed | → inferred |
| C-inventario-006 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-proyecto-007 | inferred | claude: supported, codex: partial | disputed |  |
| C-inventario-013 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-inventario-010 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-inventario-008 | confirmed | claude: supported, codex: supported | cross_checked |  |
| C-inventario-005 | confirmed | claude: partial, codex: partial | overstated | → inferred |

## Propuestas del Fiscal optimizador

Decida cada una con `encorelab review decide P-00N accept|reject`. El Arquitecto solo usa las aceptadas.

| ID | Ola | Esfuerzo | Propuesta | Estado |
|---|---|---|---|---|
| P-001 | 1 | M | **Automatizar la comparación de paridad** — Ejecutar el fixture JavaScript sin modificar el legado, conservar su salida como referencia y comparar automáticamente la versión Python mediante unittest y difflib de la biblioteca estándar. | accepted |
| P-002 | 2 | M | **Proteger los límites y el orden diario** — Agregar pruebas de caracterización por tipo con sellIn en -1, 0, 1, 5, 6, 10 y 11, y quality en 0, 1, 49 y 50. Verificar los resultados contra el legado y cubrir varios días consecutivos. | accepted |
| P-003 | 2 | S | **Verificar identidad y mutación de los objetos** — Incluir pruebas Python que comprueben con identidad de objetos que updateQuality devuelve la lista original y modifica sus mismos Item, manteniendo intacta la clase Item. | accepted |
| P-004 | 2 | M | **Separar reglas en la implementación Python** — En la nueva versión, centralizar los nombres especiales y extraer funciones de actualización por tipo fuera de Item, conservando la comparación exacta, la regla normal por defecto y el orden observable de operaciones. | accepted |
| P-005 | 2 | M | **Caracterizar entradas sin validación** — Caracterizar valores numéricos fuera del rango habitual y nombres no reconocidos, incluidos nombres especiales con variaciones. Documentar qué entradas quedan cubiertas por la paridad sin agregar validaciones ni normalizaciones a Item. | accepted |
| P-006 | 3 | M | **Preparar Conjured como cambio posterior** — Definir y aprobar por separado el reconocimiento de Conjured, su degradación y sus límites mediante ejemplos de aceptación. Implementarlo únicamente después de cerrar la paridad, como una ampliación de las reglas externas a Item. | accepted |
