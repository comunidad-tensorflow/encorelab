# Manual de uso · EncoreLab

Guía práctica para correr EncoreLab sobre un sistema real con Claude Code (y Codex como segundo fiscal). Para el
porqué del framework, lee el [Método Encore](METODO-ENCORE.md).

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
El instalador deja `/encorelab`, `/encoreauto` y `/encorenew` disponibles en todos tus proyectos (`encorelab setup`,
una vez por computador). Si instalas a mano con `pipx install encorelab` o `uv tool install encorelab`, corre después
`encorelab setup` una vez.

El asistente pregunta en siete pasos: proyecto, **desde dónde partes** (los cinco caminos de abajo, más la idea si
partes de una), empresa (rubro, país, objetivo), modelo primario, modelo secundario opcional, nivel (`ligero` ·
`completo` · `detallado`) y modo (paso a paso o piloto automático). Luego crea
`.encorelab/` (estado, config, manifiesto y `setup.json`), copia 31 agentes a las carpetas de skills de tus asistentes
(`.claude/skills/`, `.agents/skills/`), añade un bloque a `CLAUDE.md`, `AGENTS.md` o `GEMINI.md` según tus asistentes
(sin borrar lo tuyo) y deja `_encore_sdd/inputs/contexto.md` para el primer agente. Para todos los agentes (96),
responde que sí a los extendidos. Sin preguntas (scripts, CI):
`encorelab init --yes --project mi-sistema --primary claude --secondary codex --level completo --route rebuild`.

Si Claude Code es uno de tus asistentes, `init` registra además el hook que bloquea escrituras fuera de las carpetas
de EncoreLab (`.claude/settings.json`). Si ese archivo ya existía, EncoreLab no lo modifica: `init` te muestra la
entrada para pegar y `encorelab doctor` marca el bloqueo como pendiente. En Codex y Gemini CLI no hay hook: la regla
va escrita en `AGENTS.md` o `GEMINI.md`.

`encorelab init` se niega en tu carpeta de usuario y dentro de otro proyecto que ya tiene EncoreLab (para un proyecto
aparte dentro de otro: `--nested`). En un proyecto ya preparado te manda a `encorelab update`; `encorelab init --force`
reinstala los agentes y conserva el ciclo.

**Cinco caminos de entrada** (la ruta del brief):

| Partes de | Quieres | Ruta | Secuencia |
|---|---|---|---|
| Una idea | Algo nuevo | `nuevo` · `/encorenew` | brief → ideación (El Inventor) → arquitectura → diseño → construcción → control → entrega |
| Una idea | Mejorar un sistema existente | `mejora` | brief → Forja **acotada al `scope`** → ronda → arquitectura → … → entrega, siempre en copia aparte |
| Un sistema | Entenderlo | `forge` | brief → Forja (con `esencia.md`) → ronda de El Sereno |
| Un sistema | Evolucionarlo en su tecnología | `evoluciona` | Forja → ronda → arquitectura → … → entrega, con paridad obligatoria |
| Un sistema | Reconstruirlo con tecnología mejor | `rebuild` (`shift` si debe comportarse igual) | Forja → ronda → arquitectura → … → entrega |

Todas se empiezan con `/encorelab`, o con `/encorenew` si partes de una idea nueva. `/encoreforge` y los comandos de
los demás actos existen cuando el proyecto ya está preparado. `encorelab resume` muestra tu secuencia exacta con el
agente y el comando de cada fase.

**Memoria y `/clear`:** cada cambio de fase deja una entrada en `_encore_sdd/memoria/bitacora.md` (qué hizo el agente,
sus decisiones, preguntas y riesgos abiertos, quién sigue y con qué comando) y en `decisiones.md`. Todo agente la lee
al entrar. El avance a mitad de una fase larga y cada cacho que respondes también quedan anotados
(`memoria/respuestas.md`). Puedes hacer `/clear` cuando quieras y escribir solo **continuar**: el agente corre
`encorelab resume`, ve en qué fase y en qué parte quedó, qué respondiste y qué falta, y sigue. `/encoreresume` hace
lo mismo y te muestra el mapa antes de seguir.

**Confianza de cada dato:** 🟢 **Firme** (el kernel comprobó la evidencia) · 🟡 **Al ojímetro** (deducido) ·
🔴 **Cacho** (falta información; lo responde una persona).

**Piloto automático:** escribe `/encoreauto` en vez de `/encorelab`. El ciclo corre solo y **no te hace preguntas**.
Cuando falta un dato, el agente lo busca en lo que ya está escrito y en la evidencia; si no está, elige la opción que
mejor sirve al objetivo y a las métricas del brief (en seguridad, dinero y datos, la conservadora), la registra con
`encorelab decide add` (qué se preguntaba, qué opciones había, cuál eligió y por qué) y sigue. Todo queda en
`_encore_sdd/memoria/decisiones-piloto.md`.

- **Revisar lo decidido.** `encorelab decide list` las muestra. Confirmas con `encorelab decide review D-001 --ok`
  (varias a la vez: `encorelab decide review D-001 D-002 --ok`; todas las que faltan:
  `encorelab decide review --ok --pending`) y corriges con `encorelab decide review D-001 --change "lo que corresponde"`.
  Lo que corriges no rehace el ciclo: se aplica en el siguiente encore (`/encoreloop`) y queda «por aplicar» durante
  todo ese ciclo. Lo ves con `encorelab decide list --to-apply`, y `encorelab resume` se lo recuerda al agente.
- **Quién firma.** Con el piloto encendido y el ciclo en marcha, los comandos que son solo tuyos exigen decir quién
  firma: `decide review`, `claims answer`, `hypothesis close`, `review decide`, `security accept` y `db accept`.
  Agrega `--by human`, por ejemplo `encorelab decide review D-001 --ok --by human`. Sin `--by`, el kernel responde «en
  piloto automático indica quién firma» y no hace nada. Paso a paso no hace falta.
- **Lo que el piloto nunca decide por ti:** escribir fuera de las carpetas de EncoreLab, tocar datos o bases reales,
  aceptar un riesgo de seguridad o de base de datos, forzar una compuerta (`encorelab state advance --force` se
  rechaza con el piloto en marcha), cambiar el modo, ni nada irreversible. Eso queda preparado y anotado para que lo
  resuelvas tú.
- **Aterrizaje.** Solo aterriza si el ciclo no puede avanzar (una compuerta rechaza dos veces o la paridad falla), y
  lo hace con un informe, no con una pregunta.
- **Cambiar de modo.** `encorelab mode` dice en cuál estás. `encorelab mode piloto` lo enciende. Volver a paso a
  paso lo decides tú: `encorelab mode paso --by human` (un agente no puede apagar el piloto por ti). Escribir `/encorelab` en un proyecto que está en
  piloto no cambia el modo.
- **El bloqueo, solo en Claude Code.** Mientras el piloto está activo, el hook bloquea la herramienta de preguntas.
  Y si el agente intenta terminar el turno a medio ciclo sin haber aterrizado, le pide una vez que siga. En Codex y
  Gemini CLI no hay bloqueo: la regla la sostienen las instrucciones que leen los agentes.

## 1. Acto 0 · `/encorelab` (brief)

Abre `claude` en la carpeta y escribe `/encorelab`. La Brújula hace **dos rondas cortas** de preguntas:

1. Objetivo del ciclo, ola (1 eficiencia · 2 mejor calidad · 3 sistema nuevo) y 2-3 métricas de éxito.
2. Re-ingeniería o crear desde cero (cuatro criterios), camino (`nuevo` · `mejora` · `forge` · `evoluciona` ·
   `rebuild` · `shift`; con `nuevo` y `mejora`, la idea; con `mejora`, el área que toca), si hay interfaz y qué
   hacer con la marca (`keep` · `evolve` · `new`), stack deseado, Fiscales (detecta `claude`/`codex`) y TDD.

Ten a mano lo que el código no cuenta: capturas de pantalla, dump de la base de datos, documentos, quién conoce las
reglas. Van a `_encore_sdd/inputs/`. Puedes responder por audio (dictado) si te acomoda.

Resultado: `.encorelab/brief.json` validado por el kernel y `_encore_sdd/brief.md`, una página para el negocio.

## 2. Acto I · `/encoreforge` (entender con evidencia)

Corre solo, fase por fase, y para cuando te necesita:

| Fase | Agente | Te pregunta |
|---|---|---|
| Reconocimiento | El Sapo (Scout) | nivel de documentación y cómo organizar las specs |
| Excavación | El Viejo (Archaeologist) | nada; si el sistema es grande, ofrece pausar (`/clear` y `/encorelab` retoma) |
| Interpretación | El Sabueso + El Topógrafo (+ El Copuchento si hay UI) | nada |
| Generación | El Escribano | nada |
| Revisión | Los Fiscales | responder los cachos 🔴 y aceptar o rechazar las propuestas del optimizador |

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

El Maestro solo trabaja sobre lo auditado. Te pide tres decisiones: **stack** (recomienda uno y dos alternativas),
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
`target/design/prototype/index.html` y autocrítica con capturas. Tú eliges la dirección antes de construir.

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
| `evolve` | Nuevo ciclo: archiva el actual en `.encorelab/cycles/NN/` y abre el preflight. Con `reuse_forge: true` en el brief salta directo a arquitectura si las claims siguen verificadas |

## 7. Comandos de terminal (sin agente)

| Comando | Qué hace |
|---|---|
| `encorelab setup` · `setup --status` · `setup --force` · `setup --uninstall` | una vez por computador: deja `/encorelab`, `/encoreauto` y `/encorenew` disponibles en todos tus proyectos. `--force` reemplaza también lo que modificaste y guarda antes una copia |
| `encorelab doctor` | revisa la instalación: sistema, Python, asistentes encontrados, comandos de usuario y proyecto. Marca con ✗ lo que hay que arreglar y termina con código 1 si hay alguno |
| `encorelab update` · `update --claude-hook` · `update --no-claude-hook` · `update --downgrade` | pone al día los agentes, el bloqueo y las reglas de un proyecto después de actualizar el paquete; no toca el ciclo. Mira [Actualizar](INSTALACION.md#actualizar) |
| `encorelab mode` · `mode piloto` · `mode paso --by human` | ver o cambiar el modo. Salir del piloto automático exige `--by human` |
| `encorelab decide list` · `decide list --to-apply` · `decide review <id> --ok` · `decide review --ok --pending` · `decide review <id> --change "…"` | piloto automático: ver, confirmar (una, varias o todas las que faltan) o corregir lo que decidió sin preguntar |
| `encorelab resume` | dónde quedó el trabajo: mapa de la ruta, último agente, preguntas abiertas y comando para seguir |
| `encorelab state show` · `state set-next <carpeta>` · `state set campo=valor` | fase, ruta, plan y qué falta para cerrar · carpeta de la versión nueva (la del brief o `_encore_next`) · datos del proyecto: `project`, `user_name`, `chat_language`, `doc_language`, `answer_mode` |
| `encorelab db [--target]` · `db accept <id> --note "…"` | El Bodeguero: motores, esquema y problemas de la base actual o de la nueva · aceptar un problema |
| `encorelab security [--target]` · `security accept <id> --note "…"` | El Sereno: escaneo del legado o del código nuevo · aceptar un riesgo |
| `encorelab facts` · `slice <módulo>` | hechos deterministas · recorte por módulo |
| `encorelab claims list --confidence cacho` | cachos abiertos |
| `encorelab claims answer <id> --confidence firme --note "…"` | responder un cacho |
| `encorelab usage --claude` | costo: tiempo por fase, llamadas y tokens (incluye Claude Code) |
| `encorelab verify --stamp` · `metrics` · `render` | verificar, medir, regenerar specs |
| `encorelab brief validate` · `odd check` · `parity` · `quality` | compuertas a mano. `parity --side <lado>` es una comprobación parcial y no cuenta para la entrega |
| `encorelab hypothesis [list\|add\|check\|close]` | Método Encore: apuestas con métrica que el kernel mide · una persona cierra las manuales |
| `encorelab loop status` | ciclos y métricas por ciclo |
| `encorelab export plugin` · `export claude-ai` | empaquetar para Claude Code o claude.ai/API. En Windows el plugin necesita Git para Windows (Git Bash); sin él, usa el bloqueo por proyecto de `encorelab init` |
| `encorelab agents status` · `uninstall` · `show <agente>` | manifiesto · quitar EncoreLab del proyecto (conserva lo que tú editaste y tus carpetas `_encore_*`; borra `.encorelab/`) · leer las instrucciones de un agente |

Con el piloto automático en marcha, los comandos que firman por ti piden `--by human`: `decide review`,
`claims answer`, `hypothesis close`, `review decide`, `security accept` y `db accept`.

## 8. Permitir escribir fuera de las carpetas de EncoreLab

Solo tú editas `.encorelab/config.json`:

```json
{"version": 1, "allowLegacyEdits": true, "allowedPaths": ["src/nuevo-modulo/**"]}
```

En Claude Code, el hook hace cumplir esa política y además impide que un agente escriba a mano los registros del
kernel: `config.json`, `state.json`, `decisions.json`, `hypotheses.json`, `security-accepted.json` y
`db-accepted.json`, todos en `.encorelab/`. Cada uno cambia con su comando (`encorelab state …`, `decide`,
`hypothesis`, `security accept`, `db accept`), y el motivo del bloqueo dice cuál. `.encorelab/brief.json` sí se puede
escribir.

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
| El proyecto sigue con agentes de la versión anterior | `encorelab update` en la carpeta del proyecto |
| «en piloto automático indica quién firma» | El piloto está en marcha y ese comando es solo tuyo: repítelo con `--by human` |
| `encorelab mode paso` responde que el modo solo lo cambia la persona | `encorelab mode paso --by human` |
| El piloto automático decidió algo que no compartes | `encorelab decide review <id> --change "lo que corresponde"`; se aplica en el siguiente encore (`/encoreloop`) |
| La paridad sale en rojo aunque todos los escenarios pasan | Un lado no se pudo ejecutar (falta `node`, `java` u otro programa). La última línea dice cuál: instálalo y repite |
| La entrega dice que la última paridad «corrió solo en» un lado | Era una corrida con `--side`, o `parity.json` define un solo lado. Corre `encorelab parity` sin `--side`; si falta un lado, agrégalo antes en `sides` |
| «decisions.json está dañado y no lo sobrescribo» | Copia `.encorelab/decisions.json.bak` sobre `.encorelab/decisions.json` |
| Contexto del modelo degradado en sistemas grandes | `/clear` y `/encorelab`: el estado y las claims están en disco |
