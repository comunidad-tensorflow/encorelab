# Reglas de Clasificación de Confianza

Usa esta escala en **toda** afirmación de las specs. Sin excepciones.

## Definiciones

| Símbolo | Nombre | Significado |
|---------|--------|-------------|
| 🟢 | FIRME | Extraído directamente del código — se puede citar con archivo y línea |
| 🟡 | AL OJÍMETRO | Deducido de patrones, nombres, convenciones o contexto — puede estar equivocado |
| 🔴 | CACHO | No fue posible determinarlo a partir del código — requiere validación humana |

En piloto automático un 🔴 no detiene el trabajo: el agente adopta un supuesto de trabajo, lo registra con
`encorelab decide add --claim <id>` y la claim pasa a 🟡 por supuesto. La validación humana llega en la revisión de
fin de ciclo.

## Cuándo usar cada nivel

### 🟢 FIRME
- El comportamiento está explícito en el código (if/else, return, throw)
- El valor es una constante o enum definido en el código
- La regla está en un comentario descriptivo junto al código relevante
- Existe una prueba automatizada que cubre exactamente ese comportamiento
- El DDL/migration define la constraint directamente

### 🟡 AL OJÍMETRO
- El nombre de la función/variable sugiere el comportamiento, pero no hay lógica explícita
- El comportamiento es consistente con las convenciones del framework (ej.: soft delete en Eloquent)
- Hay indicios en el código, pero la lógica completa no es visible en el alcance analizado
- La regla se infirió de varios ejemplos semejantes, no de una definición única
- Comentario antiguo o TODO que puede no reflejar el estado actual

### 🔴 CACHO
- La funcionalidad se menciona pero no está implementada en el código visible
- La lógica depende de configuración externa no accesible (variable de entorno, base de datos, API)
- El comportamiento esperado contradice lo que hay en el código (posible bug o lógica oculta)
- Código generado o compilado sin acceso al source original
- Regla de negocio que solo existe en la cabeza de los stakeholders

---

## Reclasificación durante la revisión

### Ascenso: 🟡 → 🟢
Condiciones: encontrar evidencia directa en el código que confirme la afirmación.
Acción: anota la evidencia (archivo + línea) en la spec.

### Ascenso: 🔴 → 🟡
Condiciones: encontrar indicios suficientes para una inferencia razonable.
Acción: reformula la afirmación como inferencia, no como certeza.

### Ascenso: 🔴 → 🟢
Condiciones: el usuario confirma con evidencia concreta (ej.: "sí, esa es la regla").
Acción: actualiza la spec y registra la confirmación.
Vale igual en piloto automático: nadie espera esa confirmación, pero un supuesto del agente nunca llega a 🟢
(su techo es 🔴 → 🟡).

### Descenso: 🟢 → 🟡
Condiciones: encontrar una contradicción entre la spec y el código real.
Acción: señala la contradicción y reclasifica.

### Descenso: 🟡 → 🔴
Condiciones: encontrar evidencia de que la inferencia era errónea.
Acción: reclasifica y crea una pregunta para el usuario si es necesario (en piloto automático la pregunta queda
escrita y se resuelve por supuesto; no se hace en vivo).

---

## Regla de oro

**Ante la duda, usa el nivel más bajo.**
Un 🔴 honesto es más útil que un 🟡 engañoso.
