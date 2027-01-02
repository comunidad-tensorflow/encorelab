<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/METODO-ENCORE.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/METODO-ENCORE.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/METODO-ENCORE.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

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
| **2. Hipótesis** · HDD | la persona, con apoyo de la IA | Cada cambio importante se escribe como apuesta que se puede refutar: "si hacemos X, esperamos Y, medido con Z" | `encorelab hypothesis`: el kernel mide cada apuesta (complejidad, paridad, seguridad, base de datos) y la marca confirmada o refutada; pre-mortem y propuestas *go big or kill* del Fiscal B |
| **3. Flujo** · agentes autónomos | los agentes | Los agentes exploran, interpretan, diseñan y construyen por partes, sin pedir permiso a cada paso | 96 agentes con nombre propio, `/encoreauto`, tareas ODD |
| **4. Evidencia** · el kernel verifica | una herramienta determinista | Nada se da por cierto sin prueba: citas `ruta:línea` con hash, compuertas, paridad, seguridad | `encorelab verify`, `state advance`, `parity`, `security`, `db` |

Y después, **encore**: con lo aprendido se vuelve a empezar, otra vez y mejor.

## Una hipótesis, de punta a punta

```bash
# El Maestro la declara al cerrar la arquitectura (la compuerta no cierra sin al menos una)
encorelab hypothesis add --si "separamos la cotización en funciones puras" \
  --entonces "la complejidad por función baja al menos 30 %" \
  --metric quality.cc_per_function --op "<=" --target -30%

# El Maestro Técnico cita la hipótesis en la tarea que la pone a prueba
- [ ] T-002 Reglas de precio · claims: C-pricing-001 · acepta: P-001…P-008 en verde · hipotesis: H-001

# Los Fiscales la miden antes de entregar
encorelab quality && encorelab hypothesis check
#  🔴 H-001 [refutada] cambio +21.5% (legado 3.77 → nueva 4.58); objetivo <= -30%
```

Una hipótesis **refutada no bloquea la entrega**: queda escrita en `memoria/aprendizajes.md` y es el punto de partida
del siguiente encore. Lo que bloquea es dejarla sin medir. Lo que el kernel no puede medir (ventas, tiempo de un
proceso, una encuesta) se declara `--metric manual` y lo cierra una persona con `hypothesis close … --note`.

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
