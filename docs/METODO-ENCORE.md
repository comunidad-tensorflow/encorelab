# El Método Encore: vibe coding con rumbo

> Programar por intención y flujo con IA, con rumbo: los objetivos y las hipótesis los ponen las personas, los agentes
> trabajan con autonomía y el kernel verifica cada paso.

## El problema

El *vibe coding* entrega velocidad: describes lo que quieres y la IA lo escribe. Pero sin rumbo esa velocidad se
pierde. Nadie recuerda por qué se decidió algo, nadie sabe si el cambio mejoró lo que importaba y el código que "funciona"
no se entiende cuando hay que volver a tocarlo.

Las prácticas disciplinadas que ya existen (la ingeniería con agentes, el desarrollo guiado por especificaciones)
ponen orden en el código. El Método Encore pone orden también en **la intención**: para qué se construye, qué se
espera lograr y cómo se sabrá si se logró.

## Los cuatro tiempos

| Tiempo | Quién manda | Qué se hace | Cómo lo hace EncoreLab |
|---|---|---|---|
| **1. Intención** · desarrollo guiado por objetivos | la persona | Se declara para qué existe el sistema, para quién y qué resultado de negocio se busca | brief con olas BOI, métricas de éxito, `esencia.md` |
| **2. Hipótesis** · HDD | la persona, con apoyo de la IA | Cada cambio importante se escribe como apuesta que se puede refutar: "si hacemos X, esperamos Y, medido con Z" | pre-mortem, propuestas *go big or kill* del Fiscal B, métricas antes y después |
| **3. Flujo** · agentes autónomos | los agentes | Los agentes exploran, interpretan, diseñan y construyen por partes, sin pedir permiso a cada paso | 96 agentes con nombre propio, `/encoreauto`, tareas ODD |
| **4. Evidencia** · el kernel verifica | una herramienta determinista | Nada se da por cierto sin prueba: citas `ruta:línea` con hash, compuertas, paridad, seguridad | `encorelab verify`, `state advance`, `parity`, `security`, `db` |

Y después, **encore**: con lo aprendido se vuelve a empezar, otra vez y mejor.

## Las reglas

1. **La intención va primero.** Sin objetivo escrito no hay ciclo.
2. **Toda apuesta se puede refutar.** Una hipótesis sin métrica es una opinión.
3. **Los agentes tienen autonomía, no autoridad.** Proponen y construyen. Aceptar un riesgo, descartar una tabla o
   cambiar un objetivo lo decide una persona.
4. **El agente declara, el kernel verifica.** Lo que no se puede comprobar queda 🟡 al ojímetro o 🔴 cacho, nunca
   🟢 firme.
5. **La memoria es del proyecto, no de la conversación.** Todo queda en disco y basta escribir «continuar».
6. **Rehacer es parte del plan.** Cada ciclo deja lo necesario para el siguiente.

## Cómo se relaciona con lo que ya existe

- **ODD (Organic Driven Development**, de Gentleman Programming) es la forma en que EncoreLab construye cada tarea:
  explorar, implementar y comprobar en proporción al riesgo. Vive en el tiempo 3.
- **HDD (Hypothesis-Driven Development)** es una práctica conocida de producto: cada cambio se plantea como una
  hipótesis que se puede comprobar. El Método Encore la lleva al trabajo con agentes.
- **Vibe engineering** y **agentic engineering** ponen disciplina de ingeniería al uso de agentes. El Método Encore
  comparte ese espíritu y suma la intención de negocio y la verificación determinista.
