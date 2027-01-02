<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/RUTAS.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/RUTAS.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/RUTAS.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Rutas recomendadas de EncoreLab

Qué comandos usar, en qué orden y en qué modo, según lo que tienes y lo que quieres tener al final. Esta página es el
mapa; el detalle de cada etapa está en el [manual](MANUAL.md) y el de cada agente, en la [guía de agentes](AGENTES.md).

Lo mismo se ve en la terminal, sin abrir un asistente y en cualquier carpeta:

```bash
encorelab rutas             # los seis escenarios y lo que se puede hacer después del ciclo
encorelab rutas rebuild     # una ruta en detalle: etapas, comandos, fases, quién trabaja, modo y lo que sigue
encorelab rutas medida      # la séptima ruta, a la medida: qué puede armar y sus límites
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

**¿Ninguna calza, o quieres algo puntual?** No hace falta elegir una de las seis. La
[ruta a la medida](#la-ruta-a-la-medida) arma el camino para lo que necesitas: se empieza en tu asistente con
`/encorelab medida`.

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

## La ruta a la medida

Es la séptima ruta y no es un escenario fijo: EncoreLab la arma para lo que necesitas. Sirve cuando quieres algo
puntual, como saber si tu sistema es seguro, arreglar un error o entender una parte. También cuando no sabes cuál de
las seis tomar ni qué agentes usar.

**Cómo se empieza.** Abre tu asistente en la carpeta del proyecto y escribe `/encorelab` con lo que necesitas, o
`/encorelab medida`. En Codex se escribe `$encorelab medida`. Si la carpeta no está preparada, EncoreLab la prepara
solo y no toca tu código. Para trabajar con un sistema, sus archivos tienen que estar en esa carpeta. Si no están,
EncoreLab te pide copiarlos y, mientras tanto, te ofrece ordenar la idea de lo que quieres lograr.

**Qué pasa después**

1. **Preguntas.** Hasta 10, simples y de a una. Algunas tienen una segunda parte corta, como «¿Cuál?». Lo que ya
   dijiste no se vuelve a preguntar: en el ejemplo de más abajo quedan a lo más cuatro.
2. **«Esto entendí».** Ves en tres líneas lo que EncoreLab entendió y corriges lo que no calce.
3. **La propuesta.** Una ruta corta, de 1 a 3 etapas, con una tabla: quién hace cada etapa, por qué está, qué recibe
   y qué entrega.
4. **Tú decides.** La aceptas, pides otra o la dejas. Nada se ejecuta antes de que aceptes.
5. **Se recorre.** Antes de las etapas que lo necesitan, EncoreLab revisa tu sistema con un programa, sin IA: hace
   la lista de lo que hay (el inventario) y busca riesgos de seguridad conocidos (el escaneo). Al cerrar cada etapa
   ves un resumen con lo que se hizo y los archivos que dejó.
6. **El cierre.** Ves el resumen de la ruta y te pregunta si se cumplió lo que querías. Con tu respuesta la ruta queda
   cerrada.

### Un ejemplo: «tengo código fuente y solo quiero revisar la seguridad»

Escribes `/encorelab tengo código fuente y solo quiero revisar la seguridad`. EncoreLab te ofrece armar una ruta a tu
medida y, si aceptas, pregunta solo lo que falta. Con ese pedido quedan a lo más cuatro preguntas cortas. Si tu
asistente ve que ya respondiste alguna al pedir (por ejemplo, que el sistema está en esta carpeta), se la salta:

```text
Encontré un sistema en esta carpeta. ¿Trabajamos con eso?
¿Lo vemos completo o solo una parte?
¿Cómo vas a saber que quedó bien? Te propongo: «saber qué riesgos graves hay y cómo se arreglan»
¿Cómo prefieres que te lo explique?
```

Si respondes que sí, que completo, que ese criterio te sirve y que lo quieres en simple, ves esto:

> Esto entendí:
>
> 1. Pediste: «tengo código fuente y solo quiero revisar la seguridad».
> 2. Tienes un sistema en esta carpeta y necesitas revisar si es seguro. Recibes un informe.
> 3. Cómo vas a saber que quedó bien: «saber qué riesgos graves hay y cómo se arreglan».
>
> No te pregunté esto, lo deduje de lo que dijiste: necesitas revisar si es seguro.
>
> ¿Está bien así, o cambio algo?

La línea «No te pregunté esto…» dice todo lo que EncoreLab entendió sin preguntártelo. Si tu asistente se saltó más
preguntas, esa línea es más larga. Cuando dices que está bien, llega la propuesta:

> Te propongo esta ruta:
>
> Una etapa: El Sereno revisa qué riesgos de seguridad tiene el sistema. Al final recibes un informe con los riesgos, qué tan graves son y cómo se arreglan.
>
> Objetivo: «tengo código fuente y solo quiero revisar la seguridad».
>
> Alcance: todo el sistema.
>
> | Etapa | Quién la hace | Por qué está | Qué recibe | Qué entrega |
> |---|---|---|---|---|
> | 1 | El Sereno | revisa qué riesgos de seguridad tiene el sistema | tu sistema y el escaneo de seguridad que corre EncoreLab | un informe con los riesgos, qué tan graves son y cómo se arreglan |
>
> Antes de empezar, EncoreLab revisa tu sistema con un programa, sin IA: hace la lista de lo que hay y busca riesgos de seguridad conocidos.
>
> ¿La aceptas, quieres que la cambie, o la dejamos?

Si la aceptas, El Sereno hace su ronda y deja el informe en `_encore_sdd/seguridad/legado.md`. Es una sola etapa. La
base de datos se revisa solo si la pides, al contar lo que quieres o al pedir otra propuesta: en ese caso la ruta
tiene dos etapas, El Bodeguero y después El Sereno.

Al terminar ves el resumen de la ruta: lo que hizo El Sereno, los riesgos que encontró, lo que quedó abierto, lo que
decidió sin preguntarte y dónde quedó el informe. El resumen termina con esta pregunta:

> Al empezar dijimos cómo ibas a saber que quedó bien: «saber qué riesgos graves hay y cómo se arreglan». ¿Se cumplió?

Respondes sí, en parte o no. Si respondes que sí, EncoreLab se despide así:

> Anotado: se cumplió. La ruta quedó cerrada.
>
> Si quieres otra ruta a tu medida, escribe /encorelab medida.

Si respondes «en parte» o «no», también queda anotado, y te ofrece armar otra ruta con lo que faltó.

### Lo que puede armar hoy

| Necesitas | Lo arma con | Corrida real |
|---|---|---|
| Revisar si es seguro | El Sereno | sí |
| Revisar la base de datos | El Bodeguero (si hay una base de datos) | sin corrida real |
| Entender qué hace | El Sapo y la esencia del sistema | sin corrida real |
| Entender una parte | El Sapo, El Viejo y El Sabueso, solo en esa parte | sin corrida real |
| Ordenar el código por dentro | el inventario de calidad, y un especialista si pides los cambios | sin corrida real |
| Que funcione más rápido | el inventario de calidad y el especialista en velocidad | sin corrida real |
| Arreglar algo que falla | el registro de la falla, y su arreglo si pides los cambios | sí |
| Saber qué tan probado está (solo diagnóstico) | El Sapo, y una inspección a fondo si es una parte | sin corrida real |
| Ordenar la idea | el equipo de ideas | sí |
| Dejar escrito qué debe hacer | el equipo de proyecto nuevo | sin corrida real |

«Sin corrida real» quiere decir que esa ruta pasó las pruebas automáticas de EncoreLab, pero todavía no se recorrió
entera con agentes de IA de verdad. Puede necesitar ajustes. Si una etapa no logra cerrar, la ruta se detiene y te
dice por qué.

Hay trabajos que la ruta a la medida no arma, porque una de las seis rutas los hace mejor. En esos casos la
entrevista termina con una recomendación:

| Necesitas | Te recomienda |
|---|---|
| Dejarlo documentado | `forge` |
| Agregarle algo nuevo | `mejora` |
| Construirlo | `nuevo` |
| Renovarlo o pasarlo a otra tecnología | `evoluciona`, `rebuild` o `shift` |

Si lo que pides no calza con nada de lo anterior, responde «para esto todavía no tengo una ruta» y no inventa una.

### Aceptar, pedir otra o dejarla

- **Aceptar.** Dilo con tus palabras: «la acepto», «dale». Queda anotado que la aceptaste tú. EncoreLab instala los
  agentes que falten y empieza la primera etapa.
- **Pedir otra.** Cuenta qué no te sirve. Te hace unas pocas preguntas más, de a una (por ejemplo «¿Qué más quieres
  que revise?»), y propone una ruta distinta, con una línea que dice qué cambió respecto de la anterior. Puedes pedir
  otra las veces que quieras. La propuesta que rechazaste queda guardada con tu motivo.
- **Si la ruta sale igual.** Puede pasar que, con tus respuestas, la ruta salga igual a la que rechazaste. EncoreLab
  te lo dice y te da a elegir. Puedes dejarla con las mismas etapas: los agentes trabajan tomando en cuenta lo que
  pediste al rechazarla. Puedes cambiar algo, como ver solo una parte o partir de nuevo desde lo que quieres lograr.
  O puedes dejarla. Sin que tú lo elijas, una propuesta rechazada no se vuelve a proponer igual.
- **Dejarla.** Dilo en cualquier momento, también a mitad de camino. Lo que ya se hizo se conserva y el proyecto queda
  libre para el ciclo normal.

Tu asistente no debe aceptar, pedir otra ni dejar la ruta por su cuenta: son decisiones tuyas. EncoreLab le rechaza
ese paso si no declara que lo pediste tú.

### Dos formas de recorrerla

Si la ruta tiene más de una etapa, la última pregunta es cómo recorrerla.

| Forma | Qué pasa |
|---|---|
| **Por etapas** (recomendada) | Al cerrar cada etapa ves su resumen. Sigue cuando escribes «continuar» |
| **Todas las etapas seguidas** | No te pregunta nada en el camino: al cerrar cada etapa ves su resumen y sigue sola. Lo que los agentes deciden solos queda anotado y lo revisas al final |

Puedes cambiar de forma a mitad de ruta: pídeselo a tu asistente, o en la terminal corre
`encorelab medida mode por-etapas --by human` o `encorelab medida mode seguidas --by human` (`--by human` deja anotado
que lo pediste tú). La forma de recorrer la ruta no cambia el modo de tu proyecto: al terminar, tu proyecto sigue en
el modo que tenía.

En «Dejar escrito qué debe hacer», la etapa tiene varias partes y te pide «continuar» entre una y otra, dentro de la
misma etapa.

Si una etapa no puede terminar, la ruta se detiene en las dos formas y te dice qué falta. Tú decides si se resuelve y
sigue, o si la dejas. Si la detuvo un error de EncoreLab, el mensaje lo dice: no tienes que resolver nada, y puedes
pedir que lo intente de nuevo.

### Retomar

Escribe `/encorelab` o «continuar» en tu asistente, ese día u otro. Tu asistente te cuenta dónde va la ruta y retoma
donde quedó: en la pregunta que faltaba, en la propuesta sin responder o en la etapa en curso. Si la ruta va por
etapas y quedó entre dos, `/encorelab` te muestra el resumen de la etapa cerrada y espera: la etapa siguiente empieza
cuando escribes «continuar».

En la terminal, `encorelab medida` muestra en qué va: cada etapa con quien la hace, y una línea que dice qué falta
o cómo seguir. `encorelab resume` también dice en qué va. Cuando la ruta ya terminó, `encorelab resume` lo cuenta en
una línea: cuándo terminó, qué pediste, si se cumplió y dónde está el detalle. Si quedaron cambios preparados y sin
aplicar, dice dónde están. Esa línea sale hasta que empieces un ciclo u otra ruta.

### Qué queda guardado y dónde

| Qué | Dónde |
|---|---|
| Lo que entrega cada etapa | En las carpetas de EncoreLab. El informe de seguridad, por ejemplo, queda en `_encore_sdd/seguridad/legado.md`. El resumen de cada etapa nombra sus archivos |
| La ruta, para leer | `_encore_sdd/ruta-a-la-medida.md`: lo que entendió, las propuestas, las etapas, los riesgos y lo que quedó abierto en cada una, y una bitácora de lo que fue pasando. Es la de la última ruta: se reemplaza cuando la siguiente llega a su primera propuesta |
| La ruta, como la guarda EncoreLab | `.encorelab/assisted-route.json`: tus respuestas, cada propuesta (también las que rechazaste, con tu motivo), las etapas y sus resúmenes. Solo lo escribe EncoreLab |
| Lo que dijiste en la entrevista, para los agentes | Un bloque «Ruta a la medida» al final de `_encore_sdd/inputs/contexto.md`. Aparece cuando aceptas la ruta y se quita si la dejas |
| Lo que los agentes decidieron sin preguntarte | Lo ves en el resumen de cada etapa y en el resumen final. Si una decisión no te calza, díselo a tu asistente. El registro completo queda en `_encore_sdd/memoria/decisiones-piloto.md`, y ahí también puedes responder |
| Las rutas anteriores | `.encorelab/assisted/`, numeradas. Se archivan cuando empiezas otra |

### Límites de esta versión

- **Los cambios quedan preparados, no aplicados.** Si pides cambios en tu código, recibes el plan y los cambios
  propuestos en archivos aparte, y el resumen final dice en qué archivo quedó cada uno. EncoreLab no los aplica
  después: los revisa y los aplica quien mantiene el sistema. Para que los aplique un agente tienes que permitirlo
  tú, a mano y antes de que empiece la etapa que hace los cambios: la
  [sección 8 del manual](MANUAL.md#8-permitir-escribir-fuera-de-las-carpetas-de-encorelab) dice cómo. Un agente no
  debe darse ese permiso, y en Claude Code el bloqueo de EncoreLab se lo impide.
- **«Ordenar el código por dentro» con cambios prepara un solo cambio:** el primero de la lista que arma el
  inventario. La propuesta lo dice antes de que aceptes.
- **«Qué tan probado está» es solo diagnóstico.** Ningún agente escribe pruebas.
- **«Que funcione más rápido» no siempre mide la mejora.** La mide solo si el proyecto se puede ejecutar en esa
  carpeta. Si no, deja dicho cuánto espera mejorar, sin medirlo.
- **Se arma antes de empezar un ciclo, o cuando el ciclo concluye.** Con un ciclo a medio camino no está disponible.
- **Una ruta a la vez.** Para armar otra, termina la que llevas o déjala. Al empezar la nueva, la anterior se
  archiva.
- **Una ruta a medio armar no frena el ciclo.** Si la dejas sin aceptar y empiezas el ciclo, se archiva sola. Una
  ruta aceptada sí lo frena: el ciclo no se abre hasta que termine o la dejes.
- **No viene en el paquete para claude.ai** (el que arma `encorelab export claude-ai`). Ahí responde que no está
  disponible y recomienda una de las seis.
- **Que decidiste tú queda anotado, no comprobado.** EncoreLab exige que aceptar, pedir otra, dejar la ruta, elegir
  cómo se recorre y decir al final si quedó bien vengan de ti. Dentro de un asistente no puede comprobar quién
  escribió: lo anota tu asistente y queda registrado.
- **«Aplicado» es una comprobación gruesa.** Cuando un agente dice que aplicó cambios, EncoreLab revisa que algún
  archivo del proyecto cambió desde que empezó la etapa. No distingue tu código de un archivo temporal, como
  `.DS_Store` o un registro que se escribe al correr pruebas. Tampoco cuenta los cambios dentro de carpetas como
  `vendor/`, `build/`, `dist/`, `env/` o `coverage/`. Revisa tú lo que cambió: pídele a tu asistente la lista de
  archivos que cambiaron, o usa `git status` si usas git.
- **La carpeta de salida va dentro del proyecto.** `encorelab init --output` acepta hoy una carpeta de fuera, como
  `../otra`, y entonces todo se escribe fuera del proyecto, también `ruta-a-la-medida.md`. Usa un nombre simple.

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
