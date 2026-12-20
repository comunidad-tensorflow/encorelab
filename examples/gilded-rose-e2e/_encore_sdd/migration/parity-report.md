# Informe de paridad

> Generado por `encorelab parity` el 2026-12-19T17:15:49+00:00.

**Resultado:** ✅ 25/25 escenarios pasan en legacy, target.

## Cobertura de claims de comportamiento

- Cubiertas por algún escenario: 16/18 (89%)
- Sin escenario: `C-inventario-019`, `C-inventario-021`

## Escenarios

| ID | Escenario | Claims | legacy | target |
|---|---|---|---|---|
| P-001 | Normal antes de la fecha: −1 | C-inventario-003, C-inventario-011 | ✅ | ✅ |
| P-002 | Normal vencido: −2 | C-inventario-004 | ✅ | ✅ |
| P-003 | Normal nunca negativo | C-inventario-005 | ✅ | ✅ |
| P-004 | Normal vencido con quality 1: solo −1 | C-inventario-004, C-inventario-005 | ✅ | ✅ |
| P-005 | Aged Brie +1 | C-inventario-006 | ✅ | ✅ |
| P-006 | Aged Brie vencido +2 | C-inventario-007 | ✅ | ✅ |
| P-007 | Aged Brie tope 50 | C-inventario-006, C-inventario-007 | ✅ | ✅ |
| P-008 | Backstage a 15 días: +1 | C-inventario-008 | ✅ | ✅ |
| P-009 | Backstage a 10 días: +2 | C-inventario-008 | ✅ | ✅ |
| P-010 | Backstage a 5 días: +3 | C-inventario-008 | ✅ | ✅ |
| P-011 | Backstage el día del concierto cae a 0 | C-inventario-009, C-inventario-014 | ✅ | ✅ |
| P-012 | Backstage tope 50 por aumentos | C-inventario-008 | ✅ | ✅ |
| P-013 | Sulfuras inmutable | C-inventario-010 | ✅ | ✅ |
| P-014 | Conjured se trata como normal (comportamiento actual) (solo legado: comportamiento reemplazado en ciclo 2) | C-inventario-013, C-inventario-017 | ✅ | ❌ |
| P-015 | Otro concierto se trata como normal | C-inventario-013 | ✅ | ✅ |
| P-016 | Quality sobre 50 se conserva | C-inventario-012, C-inventario-018 | ✅ | ✅ |
| P-017 | Quality fraccionaria puede quedar negativa (se replica) | C-inventario-024 | ✅ | ✅ |
| P-018 | Devuelve la misma lista (identidad) | C-inventario-002 | ✅ | ✅ |
| P-019 | Grilla de bordes (112 casos, capturada del legado) | C-inventario-003, C-inventario-004, C-inventario-006, C-inventario-007, C-inventario-008, C-inventario-009, C-inventario-010, C-inventario-014 | ✅ | ✅ |
| P-020 | Golden master: fixture texttest 30 días (solo legado: comportamiento reemplazado en ciclo 2) | C-proyecto-003, C-inventario-011 | ✅ | ❌ |
| P-021 | Conjured antes de la fecha: −2 | C-inventario-017, C-inventario-026 | ❌ | ✅ |
| P-022 | Conjured vencido: −4 | C-inventario-017, C-inventario-026 | ❌ | ✅ |
| P-023 | Conjured nunca negativo | C-inventario-017, C-inventario-026 | ❌ | ✅ |
| P-024 | Conjured con quality 1: queda en 0 | C-inventario-017, C-inventario-026 | ❌ | ✅ |
| P-025 | Golden master 30 días sin Conjured (ambos lados) | C-proyecto-003, C-inventario-011 | ✅ | ✅ |
