# Feature: reglas-por-tipo

> Documento ODD de EncoreLab. Una sola fuente para objetivo, tareas, evidencia y siguiente paso.
> Regla: una tarea solo se marca `[x]` con `evidencia:` observada (comando → resultado, commit).

## Objetivo
Reimplementar en Python el paso de un día de Gilded Rose con el mismo comportamiento, reglas separadas por tipo.

## Problema y por qué
El legado concentra todo en un método con 5 niveles de if (C-inventario-015); agregar Conjured es riesgoso.

## Alcance
- Incluye: Item, Shop, reglas por tipo, adaptador de paridad.
- No incluye: Conjured (ciclo 2, C-inventario-017).

## Restricciones
- Claims que gobiernan esta feature: C-inventario-001…014, 022, 024
- Supuesto desafiado: "el orden de las reglas no importa". Falso: Backstage sube con el sellIn previo y vence con el nuevo (C-inventario-014); se conserva el orden del legado.
- TDD: on · runner: `python3 -m unittest discover -s _encore_next/tests`
- Entrega: rebanadas de ~400 líneas de cambio por commit; una unidad de alto riesgo va sola.

## Tareas
- [x] T-001 Item y Shop con el mismo contrato · claims: C-inventario-001, C-inventario-002, C-inventario-022 · acepta: misma lista y objetos, Item sin cambios · evidencia: `python3 -m unittest discover -s tests` → 8 tests OK (rojo previo: ImportError) · commit: 34b384d · riesgo: bajo
- [x] T-002 Reglas normal y Aged Brie · claims: C-inventario-003, C-inventario-004, C-inventario-005, C-inventario-006, C-inventario-007 · acepta: P-001…P-007 en verde ambos lados · evidencia: `encorelab parity` → 20/20 legacy, target · commit: 34b384d · riesgo: medio
- [x] T-003 Backstage y Sulfuras con el orden del día · claims: C-inventario-008, C-inventario-009, C-inventario-010, C-inventario-011, C-inventario-014 · acepta: P-008…P-013 y grilla P-019 en verde · evidencia: `encorelab parity` → 20/20; grilla 112 casos idéntica · commit: 34b384d · riesgo: alto
- [x] T-004 Nombres no reconocidos y valores fuera de rango replicados · claims: C-inventario-012, C-inventario-013, C-inventario-024 · acepta: P-014…P-017 y golden master 30 días P-020 · evidencia: `encorelab parity` → 20/20 · commit: 34b384d · riesgo: medio
- [x] T-005 Item conserva la propiedad sellIn (hallazgo del fiscal Codex en la entrega: el port la había renombrado a sell_in) · claims: C-inventario-022 · acepta: `vars(Item)` con name, sellIn, quality · evidencia: `python3 -m unittest discover -s tests` → 8 OK; `encorelab parity` → 20/20; `review delivery --engine codex` → 0 hallazgos · commit: dd939a1 · riesgo: medio

## Verificación
`python3 -m unittest discover -s tests` → Ran 8 tests OK · `encorelab parity` → 20/20 legacy y target, cobertura 16/18.

## Progreso
- Siguiente paso: entrega (Los Fiscales)

## Log
- La prueba TDD de T-001 fijaba `sell_in`: el test codificó el error. Lo detectó el segundo modelo, no los tests.
