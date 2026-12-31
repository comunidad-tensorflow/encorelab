# Plantilla: _encore_sdd/questions.md

Este archivo lo escribe `encorelab render` a partir de los cachos 🔴 y lo completa la persona. El Revisor no lo
escribe a mano: registra las claims y el kernel genera el archivo, porque el kernel también lo lee.
En piloto automático nadie espera a que se complete: cada pregunta se resuelve por supuesto con
`encorelab decide add --claim <id>` y la respuesta de la persona es opcional y posterior.

---

## Cómo se crea este archivo

Para cada laguna 🔴 que solo la persona puede resolver, deja una claim `gap` con su `question` (y `blocking: true` si
frena la reimplementación). `encorelab render` escribe una entrada por claim, con las bloqueantes primero:

```markdown
## <id de la claim> ⛔ bloqueante

- **Unidad:** `<unidad>` · **Tipo:** <kind> · **Estado:** <status>
- **Afirmación:** <statement de la claim>
- **Pregunta:** <question de la claim: directa, sin ambigüedad>
- **Evidencia parcial:** `<archivo:línea>`
- **Respuesta:**
```

La marca `⛔ bloqueante` va solo en las claims con `blocking: true`. El kernel encuentra cada entrada por su encabezado
(`## C-…`) y lee lo que sigue a `- **Respuesta:**`: no le agregues campos ni le cambies el encabezado o los rótulos. Para
sumar una pregunta no edites el archivo: registra la claim y corre `encorelab render`, que lo reescribe entero y conserva
lo que la persona ya respondió.

En piloto automático la entrada no bloquea el ciclo: el cacho se resuelve por supuesto y `questions.md` queda como
lo genera `encorelab render`, solo con las 🔴 que siguen abiertas. Los cachos ya resueltos se leen, con su supuesto y su
decisión `D-00N`, en `memoria/decisiones-piloto.md`, que el kernel genera siempre, y además en `gaps.md` cuando
`doc_level` es `completo` o `detallado`.

---

## Cómo responde la persona

La persona:
1. Escribe su respuesta después de `- **Respuesta:**`, en esa misma línea (puede seguir en las líneas de abajo). No
   necesita tocar nada más. Si marca el encabezado (por ejemplo `## ✅ C-auth-001`), su respuesta se lee igual.
2. Avisa cuando termine (escribe `encorelab` o "respondí las preguntas"). Si no avisa, `encorelab resume` lo muestra.

Un «no sé», un «pendiente» o una pregunta de vuelta no es una respuesta: el cacho sigue abierto.

En piloto automático no hay aviso ni espera: la persona revisa cada supuesto cuando quiera, con
`encorelab decide review <id> --ok` o `--change "…"`. Si además escribe en `questions.md`, su respuesta manda.

---

## Cómo procesa el Revisor las respuestas

Después del aviso de la persona (paso a paso), o cuando `encorelab resume` muestra respuestas sin aplicar:
1. Lee el archivo completo
2. Para cada pregunta con respuesta:
   - Aplícala con `encorelab claims answer <id> --confidence confirmed|inferred --by human --note "<su texto literal>"`:
     la claim se reclasifica (🔴→🟢 o 🔴→🟡), la respuesta queda como evidencia `kind: user` y la entrada sale de
     `questions.md`. No marques nada a mano en el archivo
   - Actualiza la spec correspondiente
3. Las preguntas sin respuesta siguen como 🔴: quedan en `questions.md` y en el informe final
4. Corre `encorelab metrics` y `encorelab render`: `confidence-report.md` sale con los nuevos porcentajes

Una respuesta escrita para un cacho que ya no está abierto (se resolvió por supuesto) no se pierde: `encorelab render`
la deja al final del archivo, bajo `# Respuestas sin aplicar`, hasta que se aplique.

En piloto automático y en etapa autónoma este proceso nunca es un estado de espera: el trabajo sigue con los supuestos, y
la persona los corrige en `memoria/decisiones-piloto.md`. En piloto automático lo que cambie se aplica en el siguiente
encore (`/encoreloop evolve`); en etapa autónoma, al empezar la etapa siguiente.

---

## Ejemplo de archivo generado

Así queda `questions.md` con dos cachos, el primero bloqueante. Es lo que escribe `encorelab render`:

```markdown
# Preguntas para validación humana

> Una por cacho 🔴. Responda en el campo **Respuesta**; luego `encorelab claims answer <id> --confidence firme|ojimetro --note "..."`.
> En piloto automático y en etapa autónoma nadie espera estas respuestas: cada cacho se resuelve por supuesto y queda anotado en `memoria/decisiones-piloto.md`, donde se puede responder. Si escribes aquí, tu respuesta manda.

## C-auth-001 ⛔ bloqueante

- **Unidad:** `auth` · **Tipo:** business_rule · **Estado:** open
- **Afirmación:** La sesión guarda `lastActivity`, pero no hay lógica de expiración visible
- **Pregunta:** ¿La sesión expira por inactividad o solo por tiempo absoluto?
- **Evidencia parcial:** `src/auth/session.ts:47`
- **Respuesta:**

## C-orders-001

- **Unidad:** `orders` · **Tipo:** business_rule · **Estado:** open
- **Afirmación:** El pedido acepta hasta 50 ítems (`MAX_ITEMS_PER_ORDER`), sin explicación del límite
- **Pregunta:** ¿El límite de 50 ítems por pedido es una regla de negocio o un límite técnico temporal?
- **Evidencia parcial:** `src/orders/constants.ts:12`
- **Respuesta:**
```
