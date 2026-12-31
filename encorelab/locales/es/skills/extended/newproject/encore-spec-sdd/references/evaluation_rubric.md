# Rúbrica de Evaluación de Specs

La usa `scripts/spec_scorer.py` y sirve como guía de revisión manual.

Score total: **0–100 puntos**

---

## Dimensión 1: Completitud (30 puntos)

Evalúa si todas las secciones esenciales están presentes y completas.

| Criterio | Puntos | Cómo verificar |
|----------|--------|----------------|
| Secciones 1–6 todas presentes y completas (no solo los headers) | 10 | Cada sección tiene ≥ 2 frases o 1 ítem de lista |
| Requisitos funcionales con IDs (RF-XX) | 8 | Al menos 3 requisitos numerados |
| Criterios de aceptación definidos para cada RF Must | 7 | Columna "Criterio de Aceptación" completa |
| Non-Goals explícitos (sección 4) | 5 | Al menos 2 non-goals listados |

**Penalizaciones:**
- Sección obligatoria completamente ausente: -5 por sección
- Sección con placeholder sin completar (`[corchetes]`): -2 por ocurrencia

---

## Dimensión 2: Testabilidad (25 puntos)

Evalúa si un QA puede escribir tests a partir de la spec sin hacer preguntas.

| Criterio | Puntos | Cómo verificar |
|----------|--------|----------------|
| Los requisitos usan verbos concretos y medibles | 10 | Ausencia de "debe ser bueno", "debe ser rápido", "debe ser intuitivo" |
| Flujo principal (happy path) descrito paso a paso | 8 | Sección 6.2 con ≥ 3 pasos |
| Métricas de éxito con valores numéricos | 7 | La sección 3 tiene al menos 1 métrica con target numérico |

**Penalizaciones:**
- Requisito no testeable ("el sistema debe ser fácil de usar"): -3 por ocurrencia
- Happy path ausente: -8

---

## Dimensión 3: Claridad (20 puntos)

Evalúa si el lenguaje es preciso y no ambiguo.

| Criterio | Puntos | Cómo verificar |
|----------|--------|----------------|
| Ausencia de términos vagos sin definición | 8 | "rápidamente", "pronto", "muchos", "algunos" sin valor — -2 cada uno |
| Open Questions señaladas con ⚠️ o en la sección 14 | 6 | Las ambigüedades son explícitas, no silenciosas |
| Sujeto claro en cada requisito ("el sistema", "el usuario") | 6 | No hay requisitos sin sujeto identificado |

**Penalizaciones:**
- Contradicción entre requisitos: -5 por contradicción
- Término técnico sin definición para una audiencia no técnica: -2 por ocurrencia

---

## Dimensión 4: Alcance (15 puntos)

Evalúa si los límites de la feature están claros.

| Criterio | Puntos | Cómo verificar |
|----------|--------|----------------|
| Sección de Non-Goals (4) clara y útil | 7 | Al menos 2 non-goals que previenen scope creep real |
| Dependencias e integraciones mapeadas (sección 10) | 5 | Toda dependencia externa está listada |
| Plan de rollout / rollback presente (sección 13) | 3 | Estrategia y cómo revertir definidos |

**Penalizaciones:**
- Non-goals vagos ("funcionalidades futuras"): -2 por ocurrencia
- Dependencia crítica sin mapear: -3

---

## Dimensión 5: Edge Cases (10 puntos)

Evalúa si se anticiparon los casos difíciles.

| Criterio | Puntos | Cómo verificar |
|----------|--------|----------------|
| Al menos 3 edge cases listados (sección 11) | 5 | Tabla con ≥ 3 filas completas |
| Manejo de errores con mensaje/comportamiento definido | 3 | Cada error tiene un comportamiento esperado |
| Casos de falla de dependencias externas cubiertos | 2 | Al menos 1 EC para timeout/indisponibilidad |

**Penalizaciones:**
- Cero edge cases: -10 (esta sección se anula)
- Edge case sin comportamiento definido: -1 por ocurrencia

---

## Clasificación por Score

| Score | Clasificación | Significado |
|-------|--------------|-------------|
| 90–100 | ⭐ Excelente | Lista para implementación inmediata |
| 80–89 | ✅ Buena | Lista con ajustes menores |
| 65–79 | ⚠️ Adecuada | Implementable pero con riesgos |
| 50–64 | 🔶 Incompleta | Necesita revisión antes de implementar |
| < 50 | ❌ Insuficiente | Volver a la entrevista / borrador |

---

## Checklist Rápido de Revisión

Antes de marcar una spec como "Aprobada", confirma:

- [ ] ¿Cualquier dev puede implementarla sin preguntar nada?
- [ ] ¿Cualquier QA puede escribir tests sin preguntar nada?
- [ ] ¿Los non-goals están tan claros como los goals?
- [ ] ¿Todo caso de error tiene un comportamiento definido?
- [ ] ¿Todos los requisitos tienen IDs rastreables?
- [ ] ¿No hay contradicciones entre requisitos?
- [ ] ¿Las open questions están documentadas (no silenciosas)?
- [ ] ¿Las métricas de éxito son numéricas y verificables?
