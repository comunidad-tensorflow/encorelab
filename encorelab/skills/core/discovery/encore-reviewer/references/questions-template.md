# Plantilla — _encore_sdd/questions.md

Este archivo lo genera el Revisor y lo completa el usuario.

---

## Cómo crea el Revisor este archivo

Para cada laguna 🔴 que solo el usuario puede resolver, crea una entrada:

```markdown
## Pregunta [N]

**Contexto:** [Dónde del sistema surgió esta duda — módulo, función, línea]
**Spec afectada:** [`_encore_sdd/<unit>/{requirements|design|tasks}.md`]
**Pregunta:** [Pregunta directa, sin ambigüedad]
**Impacto:** [Qué cambia en la spec según la respuesta]

**Respuesta:** <!-- completa aquí -->
```

---

## Cómo responde el usuario

El usuario debe:
1. Completar el campo `**Respuesta:**` de cada pregunta
2. Avisar al Revisor cuando termine (escribir `encorelab` o "respondí las preguntas")

---

## Cómo procesa el Revisor las respuestas

Después de recibir el aviso del usuario:
1. Lee el archivo completo
2. Para cada pregunta con respuesta completada:
   - Actualiza la spec correspondiente
   - Reclasifica el elemento según la respuesta (🔴→🟢 o 🔴→🟡)
   - Marca la pregunta como `✅ Respondida` encima del campo Respuesta
3. Para las preguntas sin respuesta: mantenlas como 🔴 en el informe final
4. Actualiza `confidence-report.md` con los nuevos porcentajes

---

## Ejemplo de archivo generado

```markdown
# Preguntas para Validación — [Nombre del Proyecto]

> Generado por el Revisor el [fecha]
> Responde cada pregunta y avísame cuando termines.

---

## Pregunta 1

**Contexto:** Módulo `auth` — función `validateSession()` en `src/auth/session.ts:47`
**Spec afectada:** [`_encore_sdd/auth/requirements.md`]
**Pregunta:** ¿La sesión expira por inactividad o solo por tiempo absoluto? El código usa `lastActivity`, pero no hay lógica de expiración visible.
**Impacto:** Si es por inactividad, la spec debe incluir el tiempo máximo de idle y el comportamiento al renovar la sesión.

**Respuesta:** <!-- completa aquí -->

---

## Pregunta 2

**Contexto:** Módulo `orders` — constante `MAX_ITEMS_PER_ORDER = 50` en `src/orders/constants.ts:12`
**Spec afectada:** [`_encore_sdd/orders/requirements.md`]
**Pregunta:** ¿El límite de 50 ítems por pedido es una regla de negocio o un límite técnico temporal? ¿Hay planes de aumentarlo?
**Impacto:** Si es una regla de negocio, debe constar como 🟢 en las restricciones. Si es técnico, debe ser 🟡 con una nota de revisión futura.

**Respuesta:** <!-- completa aquí -->
```
