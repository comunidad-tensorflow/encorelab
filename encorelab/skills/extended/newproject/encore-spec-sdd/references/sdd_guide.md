# Guía de Metodología — Spec-Driven Development

## ¿Qué es SDD?

Spec-Driven Development es la práctica de escribir una especificación detallada del comportamiento **antes** de escribir cualquier código. La spec responde **qué** debe hacer el sistema — no **cómo** implementarlo.

No confundir con:
- **TDD** (Test-Driven Development): escribe los tests antes del código — complementario al SDD
- **DDD** (Domain-Driven Design): patrón arquitectónico — independiente del SDD
- **BDD** (Behavior-Driven Development): foco en comportamientos con Gherkin — un subconjunto de SDD

---

## Principios Fundamentales

### 1. Behavior, not Implementation

La spec describe el comportamiento observable, no la implementación interna.

❌ Malo: "El sistema debe usar Redis para cachear las sesiones"
✅ Bueno: "El sistema debe mantener la sesión del usuario activa por 30 días en los dispositivos donde marcó 'recordarme'"

La implementación (Redis, JWT, base de datos) es una decisión técnica de quien implementa — no de la spec.

### 2. Ambigüedad = Bug Futuro

Toda ambigüedad en la spec se convierte en un bug, una reunión de alineación o una discusión en un PR en el futuro. Haz explícitas las ambigüedades con `⚠️ ABIERTO:` — es mejor un ítem abierto visible que una suposición silenciosa.

### 3. Los Non-Goals son tan importantes como los Goals

"Lo que no vamos a hacer" previene el scope creep, alinea expectativas y acelera decisiones. Una feature sin non-goals tiende a crecer indefinidamente.

### 4. La Spec es un Contrato Vivo

La spec cambia a medida que evoluciona el entendimiento — y eso es saludable. Lo que importa es que los cambios queden registrados (Decision Log) y que todos los stakeholders estén alineados con la versión actual.

### 5. LLM-Readiness

Una buena spec moderna debe ser legible por los LLMs que ayudarán a implementar. Esto significa:
- Requisitos numerados (IDs rastreables)
- Comportamientos explícitos, no implícitos
- Edge cases documentados (los LLMs no adivinan casos extremos)
- Contexto de negocio incluido (el "por qué" ayuda a tomar buenas decisiones de implementación)

---

## El Ciclo SDD

```
Idea/Problema
      ↓
  Entrevista  ←──────────────────────┐
      ↓                              │
  Borrador de la Spec                │
      ↓                              │
  Evaluación (Score)                 │
      ↓                              │
  ¿Score < 80? ──── Sí ──── Identificar gaps
      ↓ No
  Spec Aprobada
      ↓
  Implementación
      ↓
  Spec vs. Código (validación final)
```

---

## Cuándo Escribir la Spec

| Tamaño de la feature | Recomendación |
|-------------------|--------------|
| Fix de bug | No necesita spec |
| Mejora pequeña (< 1 día dev) | Spec mínima: goals + requisitos principales |
| Feature nueva (1–5 días) | Spec completa, pero concisa |
| Feature compleja (> 5 días) | Spec completa + revisión por 2+ personas |
| Sistema nuevo | Spec de arquitectura + specs por feature |

---

## Prioridades de Requisitos (MoSCoW)

| Prioridad | Significado | Decisión si no cabe en el plazo |
|-----------|-------------|-------------------------------|
| **Must** | Obligatorio — sin esto no se lanza | Bloquea el lanzamiento |
| **Should** | Importante — pero hay workaround | Se pospone a la próxima versión |
| **Could** | Nice-to-have | Se descarta si es necesario |
| **Won't** | Conscientemente fuera del alcance | Se documenta como Non-Goal |

---

## Antipatrones Comunes

### "Spec como PRD de gran empresa"
Specs de 50 páginas que nadie lee. Prefiere specs concisas que cubran lo esencial con claridad.

### "Spec como lista de tareas técnicas"
"Crear tabla users, agregar endpoint POST /auth, integrar con OAuth..." — eso es un plan de implementación, no una spec. La spec habla de comportamiento.

### "Spec verbal / en Slack"
Las decisiones tomadas en una conversación sin registro se pierden y generan conflictos. Toda spec debe existir como documento escrito.

### "Spec que nunca cambia"
Specs congeladas que no reflejan la realidad de lo que se implementó. La spec debe actualizarse cuando la implementación diverja intencionalmente.

### "Open Questions silenciosas"
Asumir respuestas a preguntas sin responder. Usa siempre `⚠️ ABIERTO:` y resuélvelas antes de implementar.

---

## Vocabulario del SDD

| Término | Definición |
|-------|-----------|
| **Spec** | Documento que describe el comportamiento esperado de una feature |
| **RF** | Requisito Funcional — lo que el sistema debe hacer |
| **RNF** | Requisito No Funcional — cómo debe comportarse el sistema (performance, seguridad...) |
| **Goal** | Objetivo que la feature debe alcanzar |
| **Non-Goal** | Lo que está explícitamente fuera del alcance |
| **Edge Case** | Caso límite o no obvio que el sistema debe tratar correctamente |
| **Happy Path** | El flujo principal y más común de uso |
| **Criterio de Aceptación** | Condición verificable que define cuándo un requisito está implementado |
| **Open Question** | Duda no resuelta que puede impactar el diseño |
| **Decision Log** | Registro de decisiones importantes y por qué se tomaron |
