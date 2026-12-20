# proyecto — Requisitos

_Prosa del Writer arriba de este bloque; afirmaciones verificadas abajo._

<!-- encorelab:claims:begin -->
> Bloque generado por `encorelab render` a partir de `claims/`. No editar a mano: edite las claims.

### Requisitos no funcionales
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-proyecto-002 | Los tests existentes no protegen el comportamiento: el único test de Jest espera el nombre 'fixme' para un ítem 'foo', así que falla, y el resto es un fixture de texto (texttest) sin salida esperada versionada. | 🟡 INFERIDO | `test/gilded_rose.test.js:4-8`, `test/texttest_fixture.js:1-28` |

### Lagunas (validación humana)
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-proyecto-008 | Se desconoce quién consume la biblioteca (qué sistema llama a updateQuality y cada cuánto). — **Pregunta:** ¿Qué sistema o proceso llama a updateQuality, y se ejecuta una vez al día? | 🔴 LAGUNA | — |

_Resumen de la unidad `proyecto`: 🟢 1 · 🟡 7 · 🔴 1_
<!-- encorelab:claims:end -->
