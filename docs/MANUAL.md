# Manual de uso · EncoreLab

Guía práctica para correr EncoreLab sobre un sistema real con Claude Code (y Codex como segundo fiscal). Para el
porqué del framework, lee `entregables/EncoreLab-explicado.md`.

## 0. Antes de empezar (10 minutos)

| Necesitas | Para qué | Cómo comprobarlo |
|---|---|---|
| El comando `encorelab` | El kernel. Se instala con una línea en macOS, Windows y Linux: mira la [guía de instalación](INSTALACION.md) | `encorelab doctor` |
| Claude Code con sesión iniciada | Los agentes y el fiscal A | `claude` abre sin pedir login · `claude -p "hola"` responde |
| Codex CLI con sesión iniciada (opcional) | Fiscal B (cruzado y optimizador) | `codex exec --skip-git-repo-check "hola"` responde |
| git en el legado | Red de seguridad | `git status` limpio antes de empezar |
| node, java, etc. (opcional) | Correr el legado en la paridad | el comando con que se ejecuta el sistema |

Trabaja sobre **una copia** del sistema o una rama nueva. EncoreLab no modifica el legado, pero así comparas con
`git diff` al final.

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh    # macOS y Linux
cd /ruta/al/sistema
git init -q 2>/dev/null; git add -A; git commit -qm "legado" || true
encorelab init                         # asistente en modo texto (opcional: /encorelab prepara el proyecto solo)
```

En Windows, el instalador es
`powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"`.
El instalador deja `/encorelab`, `/encoreauto` y `/encorenew` disponibles en todos tus proyectos (`encorelab setup`).
Si instalas a mano con `pipx install encorelab` o `uv tool install encorelab`, corre después `encorelab setup` una vez.

El asistente pregunta en siete pasos: proyecto, **desde dónde partes** (los cinco caminos de abajo, más la idea si
partes de una), empresa (rubro, país, objetivo), modelo primario, modelo secundario opcional, nivel (`ligero` ·
`completo` · `detallado`) y modo (paso a paso o piloto automático). Luego crea
`.encorelab/` (estado, config, manifiesto y `setup.json`), copia 31 agentes a `.claude/skills/` y `.agents/skills/`,
añade un bloque a `CLAUDE.md` y `AGENTS.md` (sin borrar lo tuyo), activa el hook que bloquea escrituras fuera de las
carpetas de EncoreLab y deja `_encore_sdd/inputs/contexto.md` para el primer agente. Para todos los agentes (96),
responde que sí a los extendidos. Sin preguntas (scripts, CI):
`encorelab init --yes --project mi-sistema --primary claude --secondary codex --level completo --route rebuild`.

**Cinco caminos de entrada** (la ruta del brief):

| Partes de | Quieres | Ruta | Secuencia |
|---|---|---|---|
| Una idea | Algo nuevo | `nuevo` · `/encorenew` | brief → ideación (El Inventor) → arquitectura → diseño → construcción → control → entrega |
| Una idea | Mejorar un sistema existente | `mejora` | brief → Forja **acotada al `scope`** → ronda → arquitectura → … → entrega, siempre en copia aparte |
| Un sistema | Entenderlo | `forge` · `/encoreforge` | brief → Forja (con `esencia.md`) → ronda de El Sereno |
| Un sistema | Evolucionarlo en su tecnología | `evoluciona` | Forja → ronda → arquitectura → … → entrega, con paridad obligatoria |
| Un sistema | Reconstruirlo con tecnología mejor | `rebuild` (`shift` si debe comportarse igual) | Forja → ronda → arquitectura → … → entrega |

`encorelab resume` muestra tu secuencia exacta con el agente y el comando de cada fase.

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
mejor sirve al objetivo y a las métricas del brief, la registra con `encorelab decide add` (qué se preguntaba, qué
opciones había, cuál eligió y por qué) y sigue. Todo queda en `_encore_sdd/memoria/decisiones-piloto.md`.

- Revisar lo decidido: `encorelab decide list` · confirmar una decisión: `encorelab decide review D-001 --ok` · corregirla: `encorelab decide review D-001 --change "lo que corresponde"`.
- Lo que el piloto nunca decide por ti: escribir fuera de las carpetas de EncoreLab, tocar datos o bases reales,
  aceptar un riesgo de seguridad o de base de datos, usar `--force`, ni nada irreversible. Eso queda preparado y
  anotado para que lo resuelvas tú.
- Solo aterriza si el ciclo no puede avanzar (una compuerta rechaza dos veces o la paridad falla), y lo hace con un
  informe, no con una pregunta.
- Cambiar de modo cuando quieras: `encorelab mode paso` (pregunta en cada punto de control) · `encorelab mode piloto`.
  En Claude Code, el hook bloquea las preguntas mientras el piloto está activo.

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
el brief usa `single` o `cross: human`. Los comandos de cada engine se cambian en `.encorelab/config.json` →
`review_engines`.

## 3. Acto II · `/encoreshift` (decidir la versión nueva)

El Maestro solo trabaja sobre lo auditado. Te pide tres decisiones: **stack** (recomienda uno y dos alternativas),
**estrategia de migración** (Strangler Fig, Big Bang, Parallel Run, Branch by Abstraction) y **carpeta** de la nueva
versión (por defecto `_encore_next/`). Produce `target/architecture.md`, `stack.md`, `migration.md`, `adrs/`,
`ownership.md` (IA, humano o híbrido) y `plan.md`, que es el contrato con EncoreBuild.

Antes de cerrar, el Maestro declara las **hipótesis** del plan (Método Encore, tiempo 2), al menos una:
`encorelab hypothesis add --si "…" --entonces "…" --metric quality.cc_per_function --op "<=" --target -30%`.

En ruta `shift` también deja los escenarios de paridad en `_encore_sdd/migration/parity.json`, que deben pasar
contra el legado **antes** de escribir código nuevo: `encorelab parity --side legacy`.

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
`pg_dump --schema-only` o `mysqldump --no-data`) y que lo dejes en `_encore_sdd/inputs/db/`. Nunca se conecta a la
base ni pide datos reales. Sin base de datos, las dos fases se omiten.

```bash
encorelab db                 # base actual → _encore_sdd/datos/esquema-detectado.md
encorelab db --target        # esquema de la versión nueva; sale con 1 si hay problemas altos
encorelab db accept D-no-pk-log_temporal --note "tabla de paso que se elimina tras la migración"
```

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

Aceptar un riesgo es decisión de una persona y queda registrada con su motivo. Para silenciar un falso positivo en el
código, agrega `encorelab: ignore` en esa línea. Si El Sereno encuentra un secreto real en el legado, rótalo ya.

## 5. Acto IV · `/encorebuild` (construir por partes)

Un documento ODD por paquete del plan (`encorelab odd new "<paquete>"`). Cada tarea cita claims y criterio de
aceptación, y solo se marca `[x]` con evidencia: el comando que corrió y su resultado. Con TDD, el test va primero.

```bash
encorelab odd check     # ninguna tarea marcada sin evidencia, claims citadas existen
encorelab parity        # legado ↔ nueva versión
encorelab quality       # antes vs. después → quality-report.md
encorelab hypothesis check   # mide cada hipótesis: confirmada, refutada o inconclusa → hipotesis.md
encorelab review delivery --engine codex   # el segundo modelo revisa el código nuevo contra las claims
```

Antes de la entrega pasa por `control` (El Sereno). La fase `entrega` exige ODD íntegro, hipótesis medidas (una refutada sí entrega:
es aprendizaje) y, en `shift` y
`evoluciona`, paridad en verde. Cierra con `delivery-report.md` y el veredicto
de Los Fiscales.

## 6. Encore · `/encoreloop`

| Modo | Para qué |
|---|---|
| `check` | El legado cambió: `encorelab verify` muestra qué claims se desplazaron o rompieron |
| `fiscales` | Otra ronda de revisión dual sin abrir un ciclo |
| `evolve` | Nuevo ciclo: archiva el actual en `.encorelab/cycles/NN/` y abre el preflight. Con `reuse_forge: true` en el brief salta directo a arquitectura si las claims siguen verificadas |

## 7. Comandos de terminal (sin agente)

| Comando | Qué hace |
|---|---|
| `encorelab setup` · `setup --status` · `setup --uninstall` | una vez por equipo: deja los comandos de EncoreLab disponibles en todos tus proyectos |
| `encorelab doctor` | revisa la instalación: sistema, Python, asistentes encontrados, comandos de usuario y proyecto |
| `encorelab update` | pone al día los agentes y el bloqueo de un proyecto después de actualizar el paquete; no toca el ciclo |
| `encorelab mode paso\|piloto` | cambia entre paso a paso y piloto automático |
| `encorelab decide list` · `decide review <id> --ok` · `decide review <id> --change "…"` | piloto automático: ver, confirmar o corregir lo que decidió sin preguntar |
| `encorelab resume` | dónde quedó el trabajo: mapa de la ruta, último agente, preguntas abiertas y comando para seguir |
| `encorelab state show` | fase, ruta, plan y qué falta para cerrar |
| `encorelab db [--target]` · `db accept <id> --note "…"` | El Bodeguero: motores, esquema y problemas de la base actual o de la nueva |
| `encorelab security [--target]` · `security accept <id> --note "…"` | El Sereno: escaneo del legado o del código nuevo · aceptar un riesgo |
| `encorelab facts` · `slice <módulo>` | hechos deterministas · recorte por módulo |
| `encorelab claims list --confidence cacho` | cachos abiertos |
| `encorelab claims answer <id> --confidence firme --note "…"` | responder un cacho |
| `encorelab usage --claude` | costo: tiempo por fase, llamadas y tokens (incluye Claude Code) |
| `encorelab verify --stamp` · `metrics` · `render` | verificar, medir, regenerar specs |
| `encorelab brief validate` · `odd check` · `parity` · `quality` | compuertas a mano |
| `encorelab hypothesis [list\|add\|check\|close]` | Método Encore: apuestas con métrica que el kernel mide · una persona cierra las manuales |
| `encorelab loop status` | ciclos y métricas por ciclo |
| `encorelab export plugin` · `export claude-ai` | empaquetar para Claude Code o claude.ai/API |
| `encorelab agents status` · `uninstall` · `show <agente>` | manifiesto · desinstalar (conserva lo que tú editaste) · leer las instrucciones de un agente |

## 8. Permitir escribir fuera de las carpetas de EncoreLab

Solo tú editas `.encorelab/config.json`:

```json
{"version": 1, "allowLegacyEdits": true, "allowedPaths": ["src/nuevo-modulo/**"]}
```

## 9. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `transición rechazada: falta informe de verificación` | Corre `encorelab verify --stamp` antes de `state advance` |
| `evidence_missing` en una claim | La cita apunta a líneas que no existen: el agente se equivocó. Corrige la cita o baja la claim a 🟡 |
| `modo Fiscales dual: solo 1 fiscal` | Falta correr el segundo fiscal o `review reconcile` |
| `codex` o `claude -p` no responde | Sesión vencida: `codex login` / `claude` y vuelve a iniciar sesión |
| El hook bloquea una escritura | Es lo esperado fuera de `_encore_*`; autoriza la ruta en `config.json` si corresponde |
| `/encorelab` no aparece en el asistente | Falta `encorelab setup` (una vez por equipo). Mira [INSTALACION.md](INSTALACION.md#problemas-frecuentes) |
| El proyecto sigue con agentes de la versión anterior | `encorelab update` en la carpeta del proyecto |
| El piloto automático decidió algo que no compartes | `encorelab decide review <id> --change "lo que corresponde"`; se aplica en el siguiente encore (`/encoreloop`) |
| Contexto del modelo degradado en sistemas grandes | `/clear` y `/encorelab`: el estado y las claims están en disco |
