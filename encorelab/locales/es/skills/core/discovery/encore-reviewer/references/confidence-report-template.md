# Plantilla: `_encore_sdd/confidence-report.md`

El informe lo escribe el kernel, no tú. `encorelab metrics` y `encorelab render` lo calculan con las claims y lo escriben
entero cada vez que corren. No copies números a mano ni cambies lo que el kernel escribió. Tu parte es una sola sección, al
final del archivo: `## Lectura del Reviewer`.

## Ejemplo de archivo generado

Así lo deja el kernel en un proyecto de ejemplo. Los rótulos salen en el idioma del proyecto.

```markdown
# Informe de confianza — Tienda Demo

> Generado por `encorelab metrics`. El índice resume la clasificación interna, **no** la precisión factual.

## Resumen

| Nivel | Cantidad | % |
|---|---:|---:|
| 🟢 FIRME | 26 | 53.1% |
| 🟡 AL OJÍMETRO | 16 | 32.7% |
| 🔴 CACHO | 7 | 14.3% |
| **Total** | 49 | 100% |

**Índice de confianza interno:** 69.4% (🟢 = 1.0, 🟡 = 0.5)
**Densidad de trazabilidad:** 1.0 evidencias/claim
**Cachos bloqueantes:** 3 · **Preguntas abiertas:** 7
**Precisión validada por humano:** 90.0% (9 aceptadas / 1 rechazada)

## Cobertura

- Archivos de código con evidencia: 15/18 (83.3%)
- Módulos con al menos una claim: 3/4 (75.0%)
- Módulos sin claims: `src/notifications`

## Verificación de evidencia

- Resultado: ✅ aprobada
- Evidencias: ok 49 · sin sello 0 · desplazadas 0 · faltantes 0
- Violaciones: 0 · Sugerencias de reclasificación: 2

## Por unidad

| Unidad | Claims | 🟢 | 🟡 | 🔴 | Índice | Bloqueantes |
|---|---:|---:|---:|---:|---:|---:|
| `auth` | 12 | 8 | 3 | 1 | 79.2% | 0 |
| `orders` | 19 | 12 | 5 | 2 | 76.3% | 1 |
| `payments` | 18 | 6 | 8 | 4 | 55.6% | 2 |
```

Tres partes salen solo cuando hay con qué llenarlas:

- **Precisión validada por humano**: cuando una persona ya aceptó o rechazó alguna claim.
- **Módulos sin claims**: cuando quedó alguno.
- **Verificación de evidencia**: cuando ya corrió `encorelab verify`.

## Cómo se calcula el índice

```
índice = (total 🟢 + total 🟡 * 0.5) / total de claims * 100
```

En el ejemplo: 26 🟢 + 16 🟡 + 7 🔴 = 49 claims. (26 + 8) / 49 = 69.4%. Cada unidad usa la misma cuenta con sus claims.

## Lo que agregas tú

Agrégalo al final, después del último `encorelab metrics` y `encorelab render`: si vuelven a correr, el archivo se escribe
de nuevo sin tu sección y tienes que ponerla otra vez.

```markdown
## Lectura del Reviewer

**Reclasificaciones:** [N] de 🔴 a 🟢, [N] de 🟡 a 🟢, [N] de 🟢 a 🟡

| Claim | De | A | Por qué |
|---|---|---|---|
| `C-auth-004` | 🔴 | 🟢 | [archivo:línea que lo confirma] |
| `C-orders-011` | 🟢 | 🟡 | [lo que el código no dice] |

**Contradicciones abiertas:** [las dos claims, y qué dato las resolvería; o «ninguna»]

**Merecen una segunda extracción:** `payments` ([por qué])

**Por validar:** [N] supuestos del piloto automático (`encorelab decide list --pending`)
```

Las 🔴 que siguen abiertas no se repiten aquí: están en `questions.md` y en `gaps.md`.
