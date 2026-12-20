# Feature: conjured

> Documento ODD de EncoreLab. Una sola fuente para objetivo, tareas, evidencia y siguiente paso.
> Regla: una tarea solo se marca `[x]` con `evidencia:` observada (comando → resultado, commit).

## Objetivo
Los artículos Conjured degradan el doble que los normales, sin romper el resto.

## Problema y por qué

## Alcance
- Incluye:
- No incluye:

## Restricciones
- Claims que gobiernan esta feature: C-inventario-017, C-inventario-026, C-inventario-005
- Supuesto desafiado: "basta con aplicar normal dos veces". Falso: descontaría sellIn dos veces; se duplica solo la degradación.
- TDD: on · runner: `python3 -m unittest discover -s _encore_next/tests`
- Entrega: rebanadas de ~400 líneas de cambio por commit; una unidad de alto riesgo va sola.

## Tareas
- [x] T-001 Regla Conjured por prefijo, doble degradación con piso 0 · claims: C-inventario-017, C-inventario-026 · acepta: P-021…P-024 en verde solo-Python; resto de paridad intacta · evidencia: unittest rojo (1 failure) → verde (9 OK); `encorelab parity` → 25/25 · commit: ee3b78e · riesgo: medio
- [x] T-002 Piso estricto para Conjured y nombres no textuales tratados como normales (2 hallazgos medios del fiscal Codex en la entrega) · claims: C-inventario-026, C-inventario-013 · acepta: quality 2.5 vencida → 0; nombre None → normal · evidencia: unittest → 10 OK; `encorelab parity` → 25/25 · commit: be19ef8 · riesgo: bajo

## Verificación
(comandos ejecutados y su resultado; suite completa al cierre)

## Progreso
- Siguiente paso: T-001

## Log
