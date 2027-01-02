<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/MANUAL.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/MANUAL.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/MANUAL.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Manual de uso · EncoreLab

Guía práctica para correr EncoreLab sobre un sistema real con Claude Code (y Codex como segundo fiscal). Si es tu
primera vez, parte por [EncoreLab en 4 pasos](EN-4-PASOS.md). Qué hace cada agente está en la
[guía de los 96 agentes](AGENTES.md), y el porqué del framework, en el [Método Encore](METODO-ENCORE.md).

## 0. Antes de empezar (10 minutos)

| Necesitas | Para qué | Cómo comprobarlo |
|---|---|---|
| El comando `encorelab` | El kernel. Se instala con una línea en macOS, Windows y Linux: mira la [guía de instalación](INSTALACION.md) | `encorelab doctor` |
| Claude Code con sesión iniciada | Los agentes y el fiscal A | `claude` abre sin pedir login · `claude -p "hola"` responde |
| Codex CLI con sesión iniciada (opcional) | Fiscal B (cruzado y optimizador) | `codex exec --skip-git-repo-check "hola"` responde |
| git en el legado | Red de seguridad | `git status` limpio antes de empezar |
| El programa que ejecuta tu legado (node, java, etc.) | Correr el legado en la paridad. En las rutas `shift` y `evoluciona` la entrega lo exige: si un lado no se puede ejecutar, la paridad queda en rojo | el comando con que se ejecuta el sistema |

Trabaja sobre **una copia** del sistema o una rama nueva. EncoreLab no modifica el legado, pero así comparas con
`git diff` al final.

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh    # macOS y Linux
# si el instalador termina con «Abre una terminal nueva», ábrela y sigue ahí
cd /ruta/al/sistema
git init -q 2>/dev/null; git add -A; git commit -qm "legado" || true
encorelab init                         # asistente en modo texto (opcional: /encorelab prepara el proyecto solo)
```

En Windows, el instalador es
`powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"`.
El instalador deja `/encorelab`, `/encoreauto` y `/encoreidea` disponibles en todos tus proyectos (`encorelab setup`,
una vez por computador). Si instalas a mano con `pipx install encorelab` o `uv tool install encorelab`, corre después
`encorelab setup` una vez.

El asistente pregunta en siete pasos: proyecto, **desde dónde partes** (los cinco caminos de abajo, más la idea si
partes de una; si no sabes cuál, elige «No sé: recomiéndame una ruta» y te la propone con tres preguntas), empresa (rubro, país, objetivo), modelo primario, modelo secundario opcional, nivel (`ligero` ·
`completo` · `detallado`) y [cómo prefieres trabajar](#cómo-prefieres-trabajar). Luego crea
`.encorelab/` (estado, config, manifiesto y `setup.json`), copia 30 agentes a las carpetas de skills de tus asistentes
(`.claude/skills/`, `.agents/skills/`), añade un bloque a `CLAUDE.md`, `AGENTS.md` o `GEMINI.md` según tus asistentes
(sin borrar lo tuyo) y deja `_encore_sdd/inputs/contexto.md` para el primer agente. Para todos los agentes (96),
responde que sí a los extendidos. Sin preguntas (scripts, CI):
`encorelab init --yes --project mi-sistema --primary claude --secondary codex --level completo --route rebuild`
(agrega `--mode etapa` o `--mode piloto` para que no te pregunte). Al terminar, `init` muestra **tu ruta completa**:
las etapas que vienen, el comando de cada una y con cuál se empieza.

Si Claude Code es uno de tus asistentes, `init` registra además el hook que bloquea escrituras fuera de las carpetas
de EncoreLab (`.claude/settings.json`). Si ese archivo ya existía, EncoreLab no lo modifica: `init` te muestra la
entrada para pegar y `encorelab doctor` marca el bloqueo como pendiente. En Codex y Gemini CLI no hay hook: la regla
va escrita en `AGENTS.md` o `GEMINI.md`.

`encorelab init` se niega en tu carpeta de usuario y dentro de otro proyecto que ya tiene EncoreLab (para un proyecto
aparte dentro de otro: `--nested`). En un proyecto ya preparado te manda a `encorelab update`.

**Cambiar lo que respondiste:** `encorelab init --force` reinstala los agentes, conserva el ciclo y te propone lo que ya
habías respondido. El nivel y la forma de trabajar cambian de inmediato. El camino, la idea, el objetivo y los modelos los
fija el brief: si ya está cerrado, lo nuevo queda anotado y La Brújula lo toma en el ciclo siguiente
(`/encoreloop evolve`). Salir del piloto automático con un ciclo en curso se hace aparte, con
`encorelab mode paso --by human` o `encorelab mode etapa --by human`.

**Cinco caminos de entrada** (la ruta del brief):

| Partes de | Quieres | Ruta | Secuencia |
|---|---|---|---|
| Una idea | Algo nuevo | `nuevo` · `/encoreidea` | brief → ideación (El Inventor) → arquitectura → diseño → construcción → control → entrega |
| Una idea | Mejorar un sistema existente | `mejora` | brief → Forja **acotada al `scope`** → ronda → arquitectura → … → entrega, siempre en copia aparte |
| Un sistema | Entenderlo | `forge` | brief → Forja (con `esencia.md`) → ronda de El Sereno. No construye |
| Un sistema | Evolucionarlo en su tecnología | `evoluciona` | Forja → ronda → arquitectura → … → entrega, con paridad obligatoria |
| Un sistema | Reconstruirlo con tecnología mejor | `rebuild` (`shift` si debe comportarse igual) | Forja → ronda → arquitectura → … → entrega |

Todas se empiezan con `/encorelab`, que hace el brief, o con `/encoreidea` si partes de una idea nueva. La ruta `forge`
también: primero `/encorelab` y después `/encoreforge`. Los comandos de los demás actos existen cuando el proyecto ya
está preparado. `encorelab resume` muestra tu secuencia exacta con el agente de cada fase y el comando de su etapa.

**Rutas recomendadas.** `encorelab rutas` muestra los seis escenarios con su camino por etapas, y
`encorelab rutas <ruta>`, el detalle de una: comandos, quién trabaja, el modo que conviene y lo que sigue. La página
[Rutas recomendadas](RUTAS.md) lo explica con ejemplos: de una idea a un prototipo, de un legado a una versión
modernizada en uno o dos ciclos, y qué hacer después de cada ciclo. Para algo puntual, o si no sabes cuál tomar, hay
una séptima: la [ruta a la medida](#6a-ruta-a-la-medida--encorelab-medida), que se empieza con `/encorelab medida`.

**Memoria y `/clear`:** cada cambio de fase deja una entrada en `_encore_sdd/memoria/bitacora.md` (qué hizo el agente,
sus decisiones, preguntas y riesgos abiertos, quién sigue y con qué comando) y en `decisiones.md`. Todo agente la lee
al entrar. El avance a mitad de una fase larga y cada cacho que respondes también quedan anotados
(`memoria/respuestas.md`). Puedes hacer `/clear` cuando quieras y escribir solo **continuar**: el agente corre
`encorelab resume`, ve en qué fase y en qué parte quedó, qué respondiste y qué falta, y sigue. `/encoreresume` hace
lo mismo y te muestra el mapa antes de seguir.

**Confianza de cada dato:** 🟢 **Firme** (el kernel comprobó la evidencia) · 🟡 **Al ojímetro** (deducido) ·
🔴 **Cacho** (falta información; lo responde una persona).

### Cómo prefieres trabajar

Es la última pregunta de `encorelab init`. Si el proyecto se preparó solo, te la hace La Brújula al empezar.

| | Paso a paso (`paso`) | Etapa autónoma (`etapa`) | Piloto automático (`piloto`) |
|---|---|---|---|
| **Avanza** | Una etapa y se detiene | Una etapa y se detiene | Todas las etapas seguidas |
| **Te pregunta** | Solo lo decisivo | Nada | Nada |
| **Se elige con** | `encorelab mode paso` | `encorelab mode etapa` | `/encoreauto` o `encorelab mode piloto` |

Una **etapa** es lo que corre un comando: Preflight, Idea, Forja (con datos y ronda), Giro (con la base nueva), Oficio y
Obra (con control y entrega). Por etapas, al cerrar la última fase de una, `encorelab state advance` dice que la etapa
cerró y con qué comando se corre la siguiente, y `encorelab resume` lo recuerda. La siguiente parte cuando tú lo pides.

### Lo que ves en pantalla

En los tres modos, el kernel arma una **tarjeta** cada vez que algo cierra, y el agente la muestra tal cual:

| Cierra | Tarjeta | Qué trae |
|---|---|---|
| Una fase | de fase | qué hizo, archivos, claims, decisiones, lo pendiente, la duración y lo que sigue |
| Una etapa | de etapa | lo mismo para toda la etapa, más lo que midió el kernel: Fiscales, base de datos, seguridad |
| El ciclo | de ciclo | una fila por etapa, el total, dónde quedó el producto y cómo ejecutarlo, y el siguiente paso de tu ruta |

En piloto automático nadie se detiene entre etapas, pero la tarjeta de etapa aparece igual: es el aviso de que se
pasó de una a otra. `encorelab recap` vuelve a mostrar la última (`--stage Forja` para una etapa, `--cycle` para el
ciclo, también a mitad de camino), y todas quedan en `_encore_sdd/memoria/resumen-etapas.md`.

Una duda es **decisiva** si cumple las tres: cambia lo que se va a construir, no está escrita ni en la evidencia, y
equivocarse obliga a rehacer. También se te pregunta lo que solo tú sabes y los permisos que solo tú das.

Todo lo demás se decide en los tres modos. El agente busca el dato en lo que ya está escrito y en la evidencia; si no
está, elige la opción que mejor sirve al objetivo y a las métricas del brief (en seguridad, dinero y datos, la
conservadora), la registra con `encorelab decide add` (qué se preguntaba, qué opciones había, cuál eligió y por qué) y
sigue. Todo queda en `_encore_sdd/memoria/decisiones-piloto.md`.

- **Responder en el archivo.** Abre `decisiones-piloto.md` y escribe en «Tu respuesta» de cada decisión: `ok` la
  confirma y cualquier otro texto es lo que corresponde, con las líneas, listas y títulos que necesites. Vacía, o con
  «no sé» o «pendiente», sigue pendiente. Guarda y escribe `/encorelab` en tu asistente, o corre
  `encorelab decide review --from-file --by human`. Una respuesta que no se entiende, como un «no» a secas donde falta
  decir qué corresponde, no se aplica: queda en el archivo y te lo dice. Ese archivo lo respondes solo tú: en Claude
  Code, el hook no deja que un agente escriba en él.
- **O por comando.** `encorelab decide list` las muestra. Confirmas con `encorelab decide review D-001 --ok`
  (varias a la vez: `encorelab decide review D-001 D-002 --ok`; todas las que faltan:
  `encorelab decide review --ok --pending`) y corriges con `encorelab decide review D-001 --change "lo que corresponde"`.
  Al confirmar todas de una vez, el kernel deja fuera las que ya tienen en el archivo una respuesta tuya distinta de un
  «ok», y te avisa cuáles son.
- **Los cachos, en `questions.md`.** También puedes responderlos ahí. `encorelab resume` avisa si hay respuestas sin
  aplicar, y ningún agente puede resolver por supuesto un cacho que ya respondiste. Con un «no sé» el cacho sigue
  abierto y sí se puede suponer. Si respondes ahí algo que ya se había supuesto, esa decisión queda cambiada y lo que
  dependía de ella se corrige igual que lo demás. Si escribes algo distinto en cada archivo, no se aplica ninguna de las
  dos y el agente te pide dejar una sola.
- **Cuándo se aplica lo que corriges.** Por etapas, en el mismo ciclo y antes de seguir con la etapa siguiente. Cuando
  termina de corregirlo, el agente lo marca con `encorelab decide applied D-001 --note "qué se corrigió"`. Mientras
  falte esa marca en algo que toca aplicar en este ciclo, la compuerta de `entrega` no deja cerrarlo. En piloto
  automático no se rehace el ciclo: se aplica en el siguiente encore. `/encoreloop evolve` toma primero lo que
  escribiste en el archivo, y lo cambiado que no tenga la marca pasa al ciclo nuevo. Lo que falta lo ves con
  `encorelab decide list --to-apply`, y `encorelab resume` se lo recuerda al agente.
- **Quién firma.** Hay comandos que son solo tuyos: `decide review`, `claims answer`, `hypothesis close`,
  `review decide`, `security accept` y `db accept`. En los modos sin preguntas exigen decir quién firma: agrega
  `--by human`, por ejemplo `encorelab decide review D-001 --ok --by human`. Sin `--by`, el kernel responde «indica quién
  firma» y no hace nada. Si escribes tú en la terminal, hace falta solo en piloto automático con el ciclo en marcha. Paso
  a paso no hace falta, salvo en `decide review` cuando lo corre un asistente: ahí se exige en los tres modos.
- **Lo que ningún modo decide por ti:** escribir fuera de las carpetas de EncoreLab, tocar datos o bases reales,
  aceptar un riesgo de seguridad o de base de datos, forzar una compuerta (`encorelab state advance --force` se
  rechaza en los modos sin preguntas), cambiar el modo, ni nada irreversible. Eso queda preparado y anotado para que lo
  resuelvas tú.
- **Aterrizaje.** Solo aterriza si el ciclo no puede avanzar (una compuerta rechaza dos veces o la paridad falla), y
  lo hace con un informe, no con una pregunta.
- **Cambiar de modo.** `encorelab mode` dice en cuál estás. `encorelab mode etapa` y `encorelab mode piloto` cambian a
  uno sin preguntas. Volver a paso a paso lo decides tú: `encorelab mode paso --by human` (un agente no puede hacerlo por
  ti). Para salir del piloto automático con un ciclo en curso, a `paso` o a `etapa`, agrega `--by human`. Escribir
  `/encorelab` en un proyecto que está en piloto no cambia el modo.
- **El bloqueo, solo en Claude Code.** En los modos sin preguntas, el hook bloquea la herramienta de preguntas. Además,
  si el agente intenta terminar el turno a medio ciclo (piloto) o a media etapa (etapa autónoma), le pide una vez que
  siga. En etapa autónoma ese aviso actúa solo cuando la etapa ya empezó: cuando cerró una de sus fases o el agente de la
  fase anotó un avance con `encorelab state checkpoint`. En Codex y Gemini CLI no hay bloqueo: la regla la sostienen las
  instrucciones que leen los agentes.

## 1. Acto 0 · `/encorelab` (brief)

Abre `claude` en la carpeta y escribe `/encorelab`. En paso a paso, La Brújula pregunta **solo lo decisivo** que no se
puede deducir; lo demás te lo propone y lo confirmas de una vez. Sin preguntas, completa todo esto sola y lo deja anotado:

1. Objetivo del ciclo, ola (1 eficiencia · 2 mejor calidad · 3 sistema nuevo) y 2-3 métricas de éxito.
2. Re-ingeniería o crear desde cero (cuatro criterios), camino (`nuevo` · `mejora` · `forge` · `evoluciona` ·
   `rebuild` · `shift`; con `nuevo` y `mejora`, la idea; con `mejora`, el área que toca), si hay interfaz y qué
   hacer con la marca (`keep` · `evolve` · `new`), stack deseado, Fiscales (detecta `claude`/`codex`) y TDD.

Ten a mano lo que el código no cuenta: capturas de pantalla, dump de la base de datos, documentos, quién conoce las
reglas. Van a `_encore_sdd/inputs/`. Puedes responder por audio (dictado) si te acomoda.

Resultado: `.encorelab/brief.json` validado por el kernel y `_encore_sdd/brief.md`, una página para el negocio.

## 2. Acto I · `/encoreforge` (entender con evidencia)

Corre sola, fase por fase, hasta cerrar la etapa. En paso a paso se detiene solo si aparece algo decisivo:

| Fase | Agente | Qué puede preguntarte en paso a paso |
|---|---|---|
| Reconocimiento | El Sapo (Scout) | cómo organizar las specs, solo si dos opciones quedan parejas |
| Excavación | El Viejo (Archaeologist) | nada |
| Interpretación | El Sabueso + El Topógrafo (+ El Copuchento si hay UI) | nada |
| Generación | El Escribano | nada |
| Revisión | Los Fiscales | los cachos 🔴 que bloquean y las propuestas del optimizador que cambian lo que se construirá, todo junto al cerrar la Forja |

Cada fase cierra con `encorelab state advance`, que **rechaza** la transición si falta un artefacto, el handoff es
inválido o hay claims 🟢 sin evidencia real. Si ves "transición rechazada", lee las razones: son la lista de tareas.

Lo que obtienes en `_encore_sdd/`: `inventory.md`, `code-analysis.md`, `domain.md`, `architecture.md`,
`units/<unidad>/requirements.md` (prosa + bloque verificado), `questions.md`, `confidence-report.md`,
`fiscales-report.md`.

### Los Fiscales, en concreto

```bash
encorelab review pack                               # muestra estratificada de 20 claims (configurable en el brief)
encorelab review run --engine codex --role critic   # fiscal cruzado
encorelab review reconcile --apply                  # acuerdo, alucinación, disputas → reclasifica
encorelab review run --engine codex --role optimizer
encorelab review decide P-001 accept                # tú decides cada propuesta
```

El fiscal A es la sesión de Claude Code (o `--engine claude`, que usa `claude -p`). Si no hay segundo proveedor,
el brief usa `single` o `cross: human`.

Cada fiscal recibe el prompt por la entrada estándar. Los comandos por defecto son `claude -p …`, `codex exec … -` y
`gemini`. Para cambiar uno, agrega `review_engines` a `.encorelab/config.json` con el comando como una lista:

```json
{"version": 1, "allowLegacyEdits": false, "allowedPaths": [],
 "review_engines": {"codex": ["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check", "-"]}}
```

Si un elemento de la lista es exactamente `"{prompt}"`, el prompt va ahí como argumento, igual que en la 1.4. En
Windows eso no sirve cuando el comando es un `.cmd` o un `.bat`, que es todo lo que instala npm (`codex.cmd`,
`claude.cmd`): el kernel lo rechaza y te lo dice. Quita `"{prompt}"` de la lista y el prompt vuelve a ir por la
entrada estándar. Para pasarle el prompt a mano a otro modelo, guárdalo en un archivo:
`encorelab review prompt --role critic --out .encorelab/review/prompt-critic.txt`.

## 3. Acto II · `/encoreshift` (decidir la versión nueva)

El Maestro solo trabaja sobre lo auditado. En paso a paso te pide tres decisiones: **stack** (recomienda uno y dos alternativas),
**estrategia de migración** (Strangler Fig, Big Bang, Parallel Run, Branch by Abstraction) y **carpeta** de la nueva
versión (por defecto `_encore_next/`). Produce `target/architecture.md`, `stack.md`, `migration.md`, `adrs/`,
`ownership.md` (IA, humano o híbrido) y `plan.md`, que es el contrato con EncoreBuild.

Antes de cerrar, el Maestro declara las **hipótesis** del plan (Método Encore, tiempo 2), al menos una:
`encorelab hypothesis add --si "…" --entonces "…" --metric quality.cc_per_function --op "<=" --target -30%`.
Un objetivo relativo como `-30%` se compara con el legado. En la ruta `nuevo` no hay legado y el kernel lo rechaza:
ahí usa un objetivo absoluto, como `--target 2.5`. En piloto automático la compuerta de arquitectura pide al menos una
hipótesis con una métrica que el kernel mide (una `manual` sola no alcanza).

En ruta `shift` también deja los escenarios de paridad en `_encore_sdd/migration/parity.json`, que deben pasar
contra el legado **antes** de escribir código nuevo: `encorelab parity --side legacy`. Esa corrida es una
comprobación parcial (`✓ parcial`): sirve para avanzar, pero la entrega exige `encorelab parity` sin `--side`, con
los dos lados.

## 4. Acto III · `/encorecraft` (solo si hay interfaz)

El Copuchento escribe el `ux-brief.md` (tareas, recorridos antes y después, qué hace la IA y qué la persona) y
El Vitrinero aplica el método frontend-design de Anthropic: plan de diseño, tokens, prototipo navegable en
`target/design/prototype/index.html` y autocrítica con capturas. En paso a paso, tú eliges la dirección antes de construir.

## 4a. El Bodeguero · `/encoredatos` (base de datos)

DBA experto en cualquier familia de motor: relacional (PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, SQLite),
documental (MongoDB, DynamoDB), clave-valor (Redis), búsqueda (Elasticsearch), analítica (BigQuery, Snowflake,
ClickHouse), vectorial (pgvector, Pinecone, Qdrant, Chroma, Weaviate) y grafos (Neo4j).

| Fase | Cuándo | Qué deja | Compuerta |
|---|---|---|---|
| `datos` | En la Forja, después de El Sabueso | `datos/esquema.md` (motor, dominios, diagrama, diccionario, reglas en la base) y `datos/diagnostico.md` (lo bueno, lo malo, datos sensibles) | `encorelab db` corrido y ambos archivos |
| `datos-objetivo` | Después de la arquitectura | `datos/modelo-objetivo.md`, `datos/mapeo.json` y `datos/migracion.md` (estrategia, migraciones como código, validación, vuelta atrás) | Cada tabla antigua con destino o descartada con motivo |
| entrega | Antes de cerrar | esquema nuevo revisado | `encorelab db --target` sin problemas altos abiertos |

Si no encuentra el esquema, te pide **solo la estructura** con el comando de tu motor (por ejemplo
`pg_dump --schema-only` o `mysqldump --no-data`) y que lo dejes en `_encore_sdd/inputs/db/`. `encorelab db` imprime
los comandos listos para copiar, sin tuberías ni redirecciones, así que sirven igual en PowerShell, cmd y bash. Nunca
se conecta a la base ni pide datos reales. En piloto automático no te lo pide: sigue con lo que muestra el código y
deja el pedido anotado como opcional. Sin base de datos, las dos fases se omiten.

```bash
encorelab db                 # base actual → _encore_sdd/datos/esquema-detectado.md
encorelab db --target        # esquema de la versión nueva; sale con 1 si hay problemas altos
encorelab db accept D-no-pk-log_temporal --note "tabla de paso que se elimina tras la migración"
```

Aceptar un problema es decisión de una persona. Con el piloto automático en marcha, agrega `--by human`.

## 4b. El Sereno · `/encoresereno` (ciberseguridad)

El Sereno trabaja dos veces en el ciclo:

| Fase | Cuándo | Qué hace | Compuerta |
|---|---|---|---|
| `ronda` | Al cerrar la Forja | Revisa el legado (escaneo + análisis OWASP) y deja `seguridad/legado.md` con cada riesgo y cómo repararlo en la versión nueva. No toca el legado | Escaneo y reporte presentes |
| `control` | Después de construir | Revisa el código nuevo, cruza con los riesgos del legado y deja `seguridad/entrega.md` | Sin hallazgos críticos ni altos abiertos |

```bash
encorelab security                    # legado: solo alerta → _encore_sdd/seguridad/escaneo-legado.md
encorelab security --target           # código nuevo: sale con 1 si hay críticos o altos abiertos
encorelab security accept S-1a2b3c4d --note "valor de prueba, no es un secreto real"
```

Aceptar un riesgo es decisión de una persona y queda registrada con su motivo y con quién firmó. Con el piloto
automático en marcha, agrega `--by human`; el piloto nunca acepta un riesgo, corrige el hallazgo y vuelve a escanear.
Para silenciar un falso positivo en el código, agrega `encorelab: ignore` en esa línea. Si El Sereno encuentra un
secreto real en el legado, rótalo ya.

## 5. Acto IV · `/encorebuild` (construir por partes)

Un documento ODD por paquete del plan (`encorelab odd new "<paquete>"`). Cada tarea cita claims y criterio de
aceptación, y solo se marca `[x]` con evidencia: el comando que corrió y su resultado. Con TDD, el test va primero.

```bash
encorelab odd check     # ninguna tarea marcada sin evidencia, claims citadas existen
encorelab parity        # legado ↔ nueva versión, los dos lados
encorelab quality       # antes vs. después → quality-report.md
encorelab hypothesis check   # mide cada hipótesis: confirmada, refutada o inconclusa → hipotesis.md
encorelab review delivery --engine codex   # el segundo modelo revisa el código nuevo contra las claims
```

Antes de la entrega pasa por `control` (El Sereno). La fase `entrega` exige ODD íntegro, hipótesis medidas (una
refutada sí entrega: es aprendizaje) y, en `shift` y `evoluciona`, paridad en verde. Cierra con `delivery-report.md`
y el veredicto de Los Fiscales.

La paridad que cuenta para la entrega es la corrida completa, `encorelab parity` sin `--side`:

- Queda en verde solo si corrieron todos los lados y pasan todos los escenarios. Si un lado no se puede ejecutar
  (falta `node`, falta `java`), queda en rojo aunque el otro pase todo, y la última línea dice qué lado faltó.
- `encorelab parity --side legacy` o `--side target` es una comprobación parcial para avanzar tarea a tarea. Los
  escenarios que son solo del otro lado se listan como no aplicables. La compuerta de entrega la rechaza.
- Un `parity.json` mal escrito da una sola línea con el motivo y código de salida 2, sin informe.

En piloto automático, las hipótesis `manual` abiertas no frenan la entrega: `encorelab hypothesis check` las lista
como «Quedan para la persona» y tú las cierras después con
`encorelab hypothesis close <id> --result confirmada --note "qué mediste" --by human`.

## 6. Encore · `/encoreloop`

| Modo | Para qué |
|---|---|
| `check` | El legado cambió: `encorelab verify` muestra qué claims se desplazaron o rompieron |
| `fiscales` | Otra ronda de revisión dual sin abrir un ciclo |
| `evolve` | Nuevo ciclo: aplica lo que respondiste en el archivo de decisiones, archiva el actual en `.encorelab/cycles/NN/` y abre el preflight. Con `reuse_forge: true` en el brief salta directo a arquitectura si las claims siguen verificadas |

Con el ciclo concluido, la tarjeta del ciclo y `encorelab resume` nombran el siguiente paso **según tu ruta**. Después
de `forge`, `/encoreloop evolve` abre el ciclo que construye a partir de la documentación. Después de una ruta que
construye, abre el siguiente encore y la Forja se reutiliza: `/encoreforge` no hace falta otra vez.

**Otra vuelta de una idea.** En la ruta `nuevo`, `/encoreloop evolve` abre la siguiente vuelta sobre lo ya construido.
El Inventor escribe qué cambia en `ideacion/vuelta-NN.md` y actualiza solo las specs que toca; el kernel no cierra la
Idea sin ese documento. Si prefieres tratar lo construido como un sistema, la ruta `forge` lo documenta, y las que
construyen (`rebuild`, `shift`, `evoluciona`, `mejora`) piden otra carpeta en `target_path`.

## 6a. Ruta a la medida · `/encorelab medida`

Para algo puntual, o cuando no sabes qué ruta tomar. No recorre el ciclo: EncoreLab te hace hasta 10 preguntas
simples, te propone una ruta corta (de 1 a 3 etapas) con los agentes justos y la recorre contigo. Ejemplo: escribes
`/encorelab tengo código fuente y solo quiero revisar la seguridad` y la ruta es una sola etapa, la ronda de El
Sereno. Antes de empezar, EncoreLab revisa tu sistema con un programa, sin IA: hace la lista de lo que hay (el
inventario) y busca riesgos de seguridad conocidos (el escaneo).

| Momento | Qué ves | Qué haces |
|---|---|---|
| Entrevista | Preguntas de a una y, al final, «Esto entendí» en tres líneas | Respondes y corriges lo que no calce |
| Propuesta | La ruta con su tabla: etapa, quién la hace, por qué está, qué recibe y qué entrega | La aceptas, pides otra o la dejas |
| Cada etapa | El resumen de la etapa: qué hizo y qué archivos dejó | Por etapas, escribes «continuar». Con todas las etapas seguidas, nada |
| Cierre | El resumen de la ruta y la pregunta de si se cumplió lo que querías | Respondes sí, en parte o no. Con eso la ruta queda cerrada |

- **Retomar:** `/encorelab` o «continuar». Sigue donde quedó, también a media entrevista. En una ruta por etapas,
  entre dos etapas, `/encorelab` te muestra el resumen y espera tu «continuar». En la terminal, `encorelab resume`
  dice en qué va y, cuando ya terminó, cómo terminó.
- **Dónde queda todo:** las entregas, en las carpetas de EncoreLab. La ruta para leer, en
  `_encore_sdd/ruta-a-la-medida.md`.
- **Cómo convive con el ciclo:** se arma antes de empezar un ciclo o cuando concluye. Con la ruta aceptada el ciclo no
  se abre: termina la ruta o déjala con `encorelab medida leave --by human`.
- **Los cambios en tu código quedan preparados y sin aplicar,** salvo que lo permitas tú antes de que empiece la
  etapa que los hace, con `"allowLegacyEdits": true` en `.encorelab/config.json`
  ([sección 8](#8-permitir-escribir-fuera-de-las-carpetas-de-encorelab)).

Qué puede armar, las dos formas de recorrerla y los límites de esta versión están en
[Rutas recomendadas](RUTAS.md#la-ruta-a-la-medida). Esa guía dice además, ruta por ruta, si ya se recorrió entera con
agentes de IA de verdad o si todavía figura «sin corrida real».

## 7. Comandos de terminal (sin agente)

| Comando | Qué hace |
|---|---|
| `encorelab setup` · `setup --status` · `setup --force` · `setup --uninstall` | una vez por computador: deja `/encorelab`, `/encoreauto` y `/encoreidea` disponibles en todos tus proyectos. `--force` reemplaza también lo que modificaste y guarda antes una copia |
| `encorelab lang` · `lang en` · `lang en --project-only` | el [idioma](INSTALACION.md#elegir-el-idioma) del proyecto y de tu computador: ver · cambiar los dos · cambiar solo el proyecto. Los códigos son `en`, `es` y `pt` |
| `encorelab doctor` | revisa la instalación: sistema, Python, asistentes encontrados, comandos de usuario y proyecto. Marca con ✗ lo que hay que arreglar y termina con código 1 si hay alguno |
| `encorelab upgrade` · `upgrade --check` | busca una versión nueva del programa y la instala · solo revisa si hay |
| `encorelab update` · `update --claude-hook` · `update --no-claude-hook` · `update --downgrade` | pone al día los agentes, el bloqueo y las reglas de un proyecto después de actualizar el paquete, y agrega «Tu respuesta» a un `decisiones-piloto.md` anterior; no toca el ciclo. Mira [Actualizar](INSTALACION.md#actualizar) |
| `encorelab mode` · `mode etapa` · `mode piloto` · `mode paso --by human` | ver o cambiar [cómo prefieres trabajar](#cómo-prefieres-trabajar). Volver a `paso`, o salir del piloto automático con un ciclo en curso, se pide con `--by human` |
| `encorelab decide review --from-file --by human` | aplica lo que escribiste en «Tu respuesta» de `decisiones-piloto.md` |
| `encorelab decide list` · `decide list --to-apply` · `decide review <id> --ok` · `decide review --ok --pending` · `decide review <id> --change "…"` | ver, confirmar (una, varias o todas las que faltan) o corregir lo que se decidió sin preguntar |
| `encorelab decide applied <id> --note "…"` | lo corre el agente cuando ya aplicó un cambio que pediste. Acepta varias decisiones a la vez |
| `encorelab resume` | dónde quedó el trabajo: mapa de la ruta, último agente, preguntas abiertas y comando para seguir |
| `encorelab rutas` · `rutas <ruta>` · `rutas medida` | las [rutas recomendadas](RUTAS.md): los seis escenarios · una ruta en detalle · qué arma la ruta a la medida. Funciona en cualquier carpeta |
| `encorelab medida` · `medida next` | la [ruta a la medida](RUTAS.md#la-ruta-a-la-medida): en qué va · el paso que toca, que es lo que sigue tu asistente |
| `encorelab medida mode por-etapas --by human` · `medida mode seguidas --by human` | cambiar cómo se recorre una ruta a la medida ya aceptada |
| `encorelab medida leave --by human` | dejar la ruta a la medida. Lo hecho se conserva y el proyecto queda libre para el ciclo |
| `encorelab recap` · `recap --stage [etapa]` · `recap --cycle` | vuelve a mostrar las tarjetas de resumen: la última · la de una etapa · el ciclo, con una fila por etapa |
| `encorelab state show` · `state set-next <carpeta>` · `state set campo=valor` | fase, ruta, plan y qué falta para cerrar · carpeta de la versión nueva (la del brief o `_encore_next`) · datos del proyecto: `project`, `user_name`, `chat_language`, `doc_language`, `answer_mode` |
| `encorelab db [--target]` · `db accept <id> --note "…"` | El Bodeguero: motores, esquema y problemas de la base actual o de la nueva · aceptar un problema |
| `encorelab security [--target]` · `security accept <id> --note "…"` | El Sereno: escaneo del legado o del código nuevo · aceptar un riesgo |
| `encorelab facts` · `slice <módulo>` | hechos deterministas (sin contar la carpeta de la versión nueva, salvo que sea el único código) · recorte por módulo |
| `encorelab claims list --confidence cacho` | cachos abiertos |
| `encorelab claims answer <id> --confidence firme --note "…"` | responder un cacho |
| `encorelab usage --claude` | costo: tiempo por fase, llamadas y tokens (incluye Claude Code) |
| `encorelab verify --stamp` · `metrics` · `render` | verificar, medir, regenerar specs |
| `encorelab brief validate` · `odd check` · `parity` · `quality` | compuertas a mano. `parity --side <lado>` es una comprobación parcial y no cuenta para la entrega |
| `encorelab hypothesis [list\|add\|check\|close]` | Método Encore: apuestas con métrica que el kernel mide · una persona cierra las manuales |
| `encorelab loop status` | ciclos y métricas por ciclo |
| `encorelab export plugin` · `export claude-ai` | empaquetar para Claude Code o claude.ai/API. En Windows el plugin necesita Git para Windows (Git Bash); sin él, usa el bloqueo por proyecto de `encorelab init` |
| `encorelab agents install` · `install --only <equipo o agente>` · `install --engine <asistente>` | agregar al proyecto los agentes que faltan, en los asistentes que ya usa · solo algunos · en otro asistente |
| `encorelab agents status` · `uninstall` · `show <agente>` | manifiesto · quitar EncoreLab del proyecto (conserva lo que tú editaste y tus carpetas `_encore_*`; borra `.encorelab/`) · leer las instrucciones de un agente |

En los modos sin preguntas, los comandos que firman por ti piden `--by human`: `decide review`,
`claims answer`, `hypothesis close`, `review decide`, `security accept` y `db accept`. Desde un asistente,
`decide review` lo pide también en paso a paso. El detalle está en [Cómo prefieres trabajar](#cómo-prefieres-trabajar).
En la ruta a la medida, aceptar, pedir otra propuesta, dejarla, cambiar cómo se recorre y decir al final si quedó bien
también son solo tuyos: desde un asistente van siempre con `--by human`.

## 8. Permitir escribir fuera de las carpetas de EncoreLab

Solo tú editas `.encorelab/config.json`:

```json
{"version": 1, "allowLegacyEdits": true, "allowedPaths": ["src/nuevo-modulo/**"]}
```

En Claude Code, el hook hace cumplir esa política y además impide que un agente escriba a mano los registros de
EncoreLab: `config.json`, `state.json`, `decisions.json`, `hypotheses.json`, `security-accepted.json`,
`db-accepted.json` y, desde la 1.7, `assisted-route.json` (la ruta a la medida), todos en `.encorelab/`. Cada uno
cambia con su comando (`encorelab state …`, `decide`, `hypothesis`, `security accept`, `db accept`, `medida`), y el
motivo del bloqueo dice cuál. `.encorelab/brief.json` sí se puede escribir.

El hook compara las rutas como las compara el disco: en macOS y Windows no distingue mayúsculas de minúsculas, y en
Windows entiende también las rutas al estilo Git Bash (`/c/Users/…`) y los patrones escritos con `\`. No revisa los
comandos de shell (`sed -i`, `>`): para eso, mira `git status` al cerrar cada fase. En una carpeta sin `.encorelab/`
no bloquea nada.

## 9. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `transición rechazada: falta informe de verificación` | Corre `encorelab verify --stamp` antes de `state advance` |
| `evidence_missing` en una claim | La cita apunta a líneas que no existen: el agente se equivocó. Corrige la cita o baja la claim a 🟡 |
| `modo Fiscales dual: solo 1 fiscal` | Falta correr el segundo fiscal o `review reconcile` |
| `codex` o `claude -p` no responde | Sesión vencida: `codex login` / `claude` y vuelve a iniciar sesión |
| En Windows, el fiscal falla con «el prompt no puede ir como argumento» | Tu `review_engines` usa `"{prompt}"` con un `.cmd` o `.bat`. Quita `"{prompt}"` de la lista: el prompt va por la entrada estándar |
| El hook bloquea una escritura | Es lo esperado fuera de `_encore_*`; autoriza la ruta en `config.json` si corresponde |
| `/encorelab` no aparece en el asistente | Falta `encorelab setup` (una vez por computador). Mira [INSTALACION.md](INSTALACION.md#problemas-frecuentes) |
| ¿Hay una versión nueva? | `encorelab upgrade --check`. Para instalarla, `encorelab upgrade` |
| El proyecto sigue con agentes de la versión anterior | `encorelab update` en la carpeta del proyecto |
| El kernel responde «… indica quién firma» | Ese comando es solo tuyo: repítelo con `--by human` |
| Escribiste tus respuestas y no se aplicaron | Guarda el archivo y corre `encorelab decide review --from-file --by human`: dice cuáles aplicó y cuáles no entendió |
| Al cerrar la entrega: «la persona cambió D-001 y no hay constancia de que se aplicó» | `encorelab decide list --to-apply` las muestra. Pídele al agente que las corrija y las marque con `encorelab decide applied <id> --note "qué se corrigió"` |
| `encorelab mode paso` o `encorelab mode etapa` responde que el modo solo lo cambia la persona | Repite el comando con `--by human` |
| EncoreLab decidió algo que no compartes | Escríbelo en «Tu respuesta» de esa decisión, o `encorelab decide review <id> --change "lo que corresponde"`. En piloto automático se aplica en el siguiente encore (`/encoreloop evolve`); por etapas, antes de la etapa siguiente |
| La paridad sale en rojo aunque todos los escenarios pasan | Un lado no se pudo ejecutar (falta `node`, `java` u otro programa). La última línea dice cuál: instálalo y repite |
| La entrega dice que la última paridad «corrió solo en» un lado | Era una corrida con `--side`, o `parity.json` define un solo lado. Corre `encorelab parity` sin `--side`; si falta un lado, agrégalo antes en `sides` |
| «decisions.json está dañado y no lo sobrescribo» | Copia `.encorelab/decisions.json.bak` sobre `.encorelab/decisions.json` |
| Contexto del modelo degradado en sistemas grandes | `/clear` y `/encorelab`: el estado y las claims están en disco |
| Una etapa de la ruta a la medida quedó detenida, o no pudo empezar | El mensaje dice por qué. Resuélvelo y escribe «continuar», o deja la ruta con `encorelab medida leave --by human`. Si dice que fue un error de EncoreLab, no tienes que resolver nada: pídele a tu asistente que lo intente de nuevo |
| «otro comando de la ruta a la medida está escribiendo» | Espera unos segundos y repite. Si un comando se cortó, el aviso puede durar hasta 5 minutos y se libera solo |
| «el archivo de la ruta a la medida está dañado» | `encorelab medida leave --by human` lo guarda aparte y libera el proyecto |
| `encorelab state advance` responde que el proyecto lleva una ruta a la medida aceptada | El ciclo no se abre con esa ruta en pie. Termínala, o déjala con `encorelab medida leave --by human` |
| Pides una ruta a la medida y responde «el ciclo de este proyecto ya empezó» | Se arma antes de empezar un ciclo o cuando concluye. Dentro de un ciclo, la seguridad y la base de datos se corren sueltas con `/encoresereno` y `/encoredatos` |
| `encorelab mode` responde que manda la ruta a la medida | Es lo esperado mientras dure. Para cambiar cómo se recorre: `encorelab medida mode por-etapas --by human` o `encorelab medida mode seguidas --by human` |
