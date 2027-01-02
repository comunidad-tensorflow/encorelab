# Plantilla — _encore_sdd/confidence-report.md

Generado por el Revisor al final de la revisión.

---

## Estructura del informe

```markdown
# Informe de Confianza — [Nombre del Proyecto]

> Generado por el Revisor el [fecha]

---

## Resumen General

| Nivel | Cantidad | Porcentaje |
|-------|----------|------------|
| 🟢 FIRME | [N] | [X%] |
| 🟡 AL OJÍMETRO   | [N] | [X%] |
| 🔴 CACHO     | [N] | [X%] |
| **Total**     | [N] | 100% |

**Confianza general:** [X%] (suma de 🟢 + la mitad de los 🟡)

---

## Por Spec

| Spec | 🟢 | 🟡 | 🔴 | Confianza |
|------|----|----|-----|-----------|
| `sdd/auth.md` | 8 | 3 | 1 | 79% |
| `sdd/orders.md` | 12 | 5 | 2 | 74% |
| `sdd/payments.md` | 6 | 8 | 4 | 56% |

---

## Lagunas Pendientes 🔴

Elementos que permanecieron sin confirmación después de la revisión:

### [Nombre de la Spec]
- **[Afirmación]** — [por qué no fue posible confirmarla]
  - Pregunta correspondiente: la entrada `## <id de la claim>` de `questions.md`
  - Supuesto adoptado en piloto automático, si lo hubo: [supuesto] (decisión `D-00N`)

---

## Recomendaciones

- [ ] [Módulo X] tiene [N] lagunas críticas — priorizar la validación con el stakeholder
- [ ] [Módulo X]: [N] supuestos del piloto automático por validar (`encorelab decide list --pending`)
- [ ] [Módulo Y] — [observación específica]

---

## Historial de Reclasificaciones

| De | A | Afirmación | Evidencia |
|----|---|------------|-----------|
| 🔴 | 🟢 | [afirmación] | [archivo:línea] |
| 🟡 | 🟢 | [afirmación] | [archivo:línea] |
```

---

## Cómo calcular la "Confianza general"

```
confianza = (total_verde + total_amarillo * 0.5) / total * 100
```

Ejemplo: 20 🟢 + 10 🟡 + 5 🔴 = 35 en total
→ (20 + 5) / 35 = 71%
