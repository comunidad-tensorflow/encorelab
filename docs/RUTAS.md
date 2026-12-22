# Rutas recomendadas de EncoreLab

Qué comandos usar, en qué orden y en qué modo, según lo que tienes y lo que quieres tener al final. Esta página es el
mapa; el detalle de cada etapa está en el [manual](MANUAL.md) y el de cada agente, en la [guía de agentes](AGENTES.md).

Lo mismo se ve en la terminal, sin abrir un asistente y en cualquier carpeta:

```bash
encorelab rutas             # los seis escenarios y lo que se puede hacer después del ciclo
encorelab rutas rebuild     # una ruta en detalle: etapas, comandos, fases, quién trabaja, modo y lo que sigue
```

Dentro de un proyecto, `encorelab rutas` marca la ruta que lleva y quita lo que el brief ya descartó.

## Cómo elegir

Tres preguntas alcanzan. `encorelab init` las hace si en «¿Desde dónde partes?» eliges **No sé: recomiéndame una ruta**.

1. **¿Ya existe un sistema, con código, del que partir?** Si no, la ruta es `nuevo`.
2. **¿Qué quieres tener al final?**

   | Quieres | Ruta |
   |---|---|
   | Entenderlo y dejarlo documentado, sin cambiarlo | `forge` |
   | Mejorar o agregar una parte, a partir de una idea | `mejora` |
   | El mismo sistema, mejorado, en la tecnología que ya tiene | `evoluciona` |
   | Reconstruirlo en una tecnología mejor | `rebuild` o `shift` |
   | Algo que hoy no existe | `nuevo` |

3. **Si lo reconstruyes: ¿la versión nueva tiene que hacer exactamente lo mismo?** Si sí, `shift`. Si puede cambiar lo
   que el negocio ya no necesita, `rebuild`.

La Brújula confirma la ruta en el brief, contra lo que el kernel midió del repositorio, y te muestra el camino por
etapas antes de empezar. Al terminar la entrevista, `encorelab init` muestra ese mismo camino con sus comandos.

## Los seis escenarios

| Escenario | Ruta | Camino por etapas | Paridad | Modo que conviene |
|---|---|---|---|---|
| De una idea a un prototipo | `nuevo` | Preflight → Idea → Giro → Oficio* → Obra → Encore | no aplica | piloto automático, nivel ligero |
| De una idea a mejorar un sistema que ya existe | `mejora` | Preflight → Forja → Giro → Oficio* → Obra → Encore | no exigida | por etapas |
| Entender y documentar un sistema | `forge` | Preflight → Forja → Encore | no aplica | etapa autónoma o piloto automático |
| Evolucionar un sistema en su misma tecnología | `evoluciona` | Preflight → Forja → Giro → Oficio* → Obra → Encore | obligatoria | por etapas hasta el Giro |
| De un legado a una versión modernizada | `rebuild` | Preflight → Forja → Giro → Oficio* → Obra → Encore | recomendada | por etapas hasta el Giro, después piloto |
| Migrar conservando el comportamiento exacto | `shift` | Preflight → Forja → Giro → Oficio* → Obra → Encore | obligatoria | por etapas hasta el Giro, después piloto |

\* Oficio corre solo si hay interfaz. Las fases de base de datos (`datos` en la Forja y `datos-objetivo` en el Giro)
corren solo si hay base.

Cada etapa es un comando, y es el que nombran `encorelab resume` y las tarjetas:

| Etapa | Comando | Qué deja |
|---|---|---|
| Preflight | `/encorelab` | el brief: objetivo, métricas, ruta y Fiscales. En la ruta `nuevo` lo hace `/encoreidea` |
| Idea | `/encoreidea` | la idea convertida en esencia y specs por unidad |
| Forja | `/encoreforge` | el sistema entendido: specs con evidencia, la base actual, Fiscales y ronda de seguridad |
| Giro | `/encoreshift` | arquitectura, tecnología, base nueva y plan por partes |
| Oficio | `/encorecraft` | diseño de la interfaz y prototipo |
| Obra | `/encorebuild` | construcción verificada, control de seguridad y entrega |
| Encore | `/encoreloop` | después del ciclo: revisar si sigue vigente o abrir otra vuelta |

`/encoredatos` y `/encoresereno` siguen existiendo para correr sueltas la base de datos y la seguridad. Dentro del
ciclo no hace falta escribirlos: la Forja, el Giro y la Obra los incluyen.

### De una idea a un prototipo (`nuevo`)

- **Empieza con** `/encoreidea <la idea>`, o en piloto automático con `/encoreauto <la idea>`.
- **No hay Forja:** no existe un sistema que entender. El Inventor convierte la idea en esencia y specs, y de ahí se
  pasa al Giro.
- **Antes, si la idea está en bruto:** `/encore-brainstorm` (equipo a pedido) separa el problema de la solución y deja
  la idea lista para `/encoreidea`.
- **Después:** prueba el producto, responde las decisiones y escribe `/encoreloop evolve`. Abre **otra vuelta de la
  idea** sobre lo ya construido, como se explica [más abajo](#la-segunda-vuelta-de-una-idea).

### De una idea a mejorar un sistema que ya existe (`mejora`)

- **Empieza con** `/encorelab`. El brief lleva la idea y el área que toca (`scope`).
- **La Forja se limita a esa área:** no recorre todo el sistema.
- **Se construye en una copia aparte.** Tu sistema no se toca.
- **Para una función suelta, sin abrir un ciclo:** `/encore-forward` (equipo a pedido).

### Entender y documentar un sistema (`forge`)

- **Empieza con** `/encorelab`, que hace el brief, y sigue con `/encoreforge`.
- **No construye nada.** Deja esencia, specs por unidad e informe de confianza, todo con evidencia.
- **Después:** si solo buscabas la documentación, el trabajo termina ahí, y `/encoreloop check` la pone al día cuando
  el código cambie. Si quieres construir, `/encoreloop evolve` abre el ciclo que parte de esa documentación: ahí eliges
  evolucionar, reconstruir o migrar, y con `reuse_forge: true` la Forja no se repite.
- **Para mostrar el sistema a otros:** `/encore-docs` (equipo a pedido) arma un mini-sitio con lo documentado.

### Evolucionar un sistema en su misma tecnología (`evoluciona`)

- **Empieza con** `/encorelab`.
- **Paridad obligatoria:** la entrega no cierra sin `encorelab parity` en verde en los dos lados.
- **Por etapas hasta el Giro:** los cachos bloqueantes y el plan por partes cambian todo lo que viene después.

### De un legado a una versión modernizada (`rebuild` o `shift`)

`rebuild` conserva lo que el negocio necesita y puede cambiar el resto. `shift` conserva el comportamiento exacto: lo
que hace el original es la referencia y la paridad es obligatoria. Las dos se pueden recorrer de tres formas:

| Forma | Cómo | Cuándo conviene |
|---|---|---|
| **Directa** | Un solo ciclo: `/encorelab` → `/encoreforge` → `/encoreshift` → `/encorecraft` → `/encorebuild` | El sistema es chico o ya lo conoces |
| **Conservadora** | Dos ciclos. Primero la ruta `forge`, para entender. Después `/encoreloop evolve` con `rebuild` o `shift` y `reuse_forge: true`: se salta la Forja y parte en `/encoreshift` | El sistema es grande o nadie lo conoce bien: decides qué hacer con la documentación en la mano |
| **Mixta, con piloto** | `/encoreauto hasta arquitectura` corre el brief y la Forja y se detiene antes del Giro. Revisas y vuelves a escribir `/encoreauto` | Quieres velocidad, pero revisar lo que se entendió antes de decidir la tecnología |

Si la migración cambia de paradigma o tiene muchas pantallas, `/encore-migrate` (equipo a pedido) profundiza dentro del
Giro en el destino de cada regla.

## Lo que ves en pantalla

Al cerrar cada fase, cada etapa y el ciclo, el kernel muestra una **tarjeta** con lo que se hizo: archivos, claims,
decisiones, lo pendiente, la duración y lo que sigue. En piloto automático la tarjeta de etapa es además el aviso de
que se pasa a la siguiente.

- `encorelab recap` vuelve a mostrar la última tarjeta. Con `--stage Forja`, la de una etapa. Con `--cycle`, el ciclo
  completo, con una fila por etapa.
- Todas quedan en `_encore_sdd/memoria/resumen-etapas.md`.
- La tarjeta del ciclo nombra **el siguiente paso de tu ruta** y por qué. Después de una ruta que construye no vuelve a
  recomendar `/encoreforge`: el sistema ya está forjado.

## Después del ciclo

| Necesitas | Haz |
|---|---|
| Otra vuelta de mejora | Responde las decisiones y escribe `/encoreloop evolve` |
| Saber si las specs siguen vigentes | `/encoreloop check`, cada vez que el código cambie |
| Otra revisión sin abrir ciclo | `/encoreloop fiscales`, por ejemplo al cambiar de modelo |
| Una función nueva entre ciclos | `/encore-forward` y después `/encoreloop check` |
| Un cambio chico | `/encore-code-express` y después `/encoreloop check` |
| Corregir un error | `/encore-debugger` y después `/encore-debugger-fix` |
| Mejorar el código por dentro | `/encore-refactor` |
| Mostrar el sistema a otros | `/encore-docs` |

## La segunda vuelta de una idea

En la ruta `nuevo` no hay un sistema anterior que forjar, así que mejorar el producto es dar otra vuelta a la idea.

1. Prueba el producto y responde las decisiones que quedaron por revisar.
2. Escribe `/encoreloop evolve`. El ciclo nuevo sigue en la ruta `nuevo` y trabaja sobre lo ya construido.
3. El Inventor no parte de cero: escribe en `ideacion/vuelta-NN.md` qué cambia en esta vuelta y actualiza solo las
   specs que toca. El kernel no deja cerrar la Idea sin ese documento.
4. El Giro, el Oficio y la Obra trabajan sobre lo que cambia.

Si prefieres tratar lo construido como un sistema, hay dos caminos: la ruta `forge` lo documenta con evidencia, y las
rutas `rebuild`, `shift`, `evoluciona` o `mejora` lo rehacen en otra carpeta (`target_path`). El kernel no deja que una
de esas rutas construya encima del único código del proyecto.

## Equipos a pedido que se conectan con el ciclo

El ciclo no los llama solo. Los llamas tú, en estos momentos:

| Momento | Equipo | Para qué |
|---|---|---|
| Antes de la Idea | `/encore-brainstorm` | Ordenar una idea en bruto. Su entrega queda lista para `/encoreidea` |
| Dentro del Giro | `/encore-migrate` | Profundizar una migración con cambio de paradigma o muchas pantallas |
| Entre ciclos | `/encore-forward` | Especificar y construir una función nueva sin abrir un ciclo |
| Después de la Forja | `/encore-docs` | Publicar lo documentado como un mini-sitio |

Los demás agentes a pedido están en la [guía de agentes](AGENTES.md#a-pedido).

## Quién llama a quién

- **Tú** escribes un comando de etapa (`/encoreforge`, `/encoreshift`…) o `/encoreauto`.
- **`/encoreauto`** recorre los comandos de etapa, uno tras otro, sin detenerse.
- **Un comando de etapa** llama a sus especialistas, fase por fase: El Sapo, El Viejo, El Sabueso, El Bodeguero, El
  Escribano, Los Fiscales, El Sereno, El Maestro, El Vitrinero y El Maestro Técnico.
- **`/encorelab` y `/encoreresume`** miran dónde va el proyecto y derivan al comando que corresponde.
- **Un especialista nunca llama a un comando.** Termina su fase, entrega y el kernel decide si la compuerta abre.
