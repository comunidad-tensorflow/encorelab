# Feature: cotizacion

> Documento ODD de EncoreLab. Una sola fuente para objetivo, tareas, evidencia y siguiente paso.

## Objetivo
Cotizar pedidos en Python con el mismo resultado que el legado, peso por peso.

## Restricciones
- Claims que gobiernan esta feature: C-pricing-001 … C-pricing-009
- Supuesto desafiado: "Python redondea igual que JavaScript". Falso: `round(2.5) == 2`. Se usa `floor(x + 0.5)` (C-pricing-007).

## Tareas
- [x] T-001 Contrato CLI quote/place/transition/validate_rut · claims: C-proyecto-001 · acepta: responde JSON a las 4 operaciones · evidencia: `encorelab parity --side target` → 29/29 · riesgo: bajo
- [x] T-002 IVA, tramos, mayorista y cupón · claims: C-pricing-001, C-pricing-002, C-pricing-003, C-pricing-005 · acepta: escenarios P-001…P-008 en verde · evidencia: `encorelab parity` → 29/29 ambos lados · riesgo: medio
- [x] T-003 Redondeo half-up y despacho · claims: C-pricing-006, C-pricing-007, C-pricing-008 · acepta: P-009 y P-010 en verde (fallan con round()) · evidencia: `encorelab parity` → 29/29; con round() fallan P-009/P-010 · riesgo: alto
- [x] T-004 Validación de pedidos, estados y RUT · claims: C-orders-001, C-orders-002, C-orders-003, C-orders-004, C-orders-005, C-orders-006, C-customers-001, C-customers-002 · acepta: escenarios de validación y transiciones en verde · evidencia: `encorelab parity` → 29/29 · riesgo: medio

## Verificación
`encorelab parity` → legado 29/29 · nuevo 29/29 · cobertura 17/18 claims de comportamiento.

## Progreso
- Siguiente paso: entrega (Los Fiscales)
