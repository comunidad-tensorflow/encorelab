# Cambios

## 1.5.0 · 2026-12-21

- **Instalación en macOS, Windows y Linux, probada en los tres.**
  - Instalador de una línea: `install.sh` (macOS y Linux) e `install.ps1` (Windows). Usa pipx si lo tienes y, si no,
    uv, que trae su propio Python. No pide permisos de administrador y sirve también para actualizar.
  - Nueva [guía de instalación](docs/INSTALACION.md): requisitos, paso a paso por sistema, actualizar, desinstalar y
    problemas frecuentes. El README trae los requisitos y la tabla de sistemas y versiones probadas.
  - Las pruebas y una instalación real del paquete corren en Linux, macOS y Windows en cada cambio (GitHub Actions),
    con pipx y con uv, en PowerShell 7 y Windows PowerShell 5.1.
- **`/encorelab` disponible en todos tus proyectos: `encorelab setup`.**
  - Se corre una vez por equipo (el instalador lo hace por ti) y deja `/encorelab`, `/encoreauto` y `/encorenew` en
    `~/.claude/skills/` y `~/.agents/skills/`. Antes había que correr `encorelab init` en cada proyecto para que el
    asistente reconociera el comando.
  - La primera vez que se usan en un proyecto, lo preparan solos (estado, agentes y bloqueo). `encorelab init` sigue
    existiendo para quien quiera responder el asistente de siete pasos.
  - `encorelab init` sin terminal interactiva (un agente, CI, Git Bash) ahora instala todo con los valores por
    defecto; el init mínimo queda en `--bare`. Nuevo `--secondary auto`: usa el segundo modelo instalado, si hay.
  - `encorelab update` pone al día los agentes y el bloqueo de un proyecto ya preparado, sin tocar el ciclo ni lo que
    editaste. Las puertas de usuario se renuevan solas al cambiar la versión del paquete.
  - `encorelab doctor` ahora describe el equipo: sistema, Python, dónde está el comando, asistentes encontrados y
    estado de los comandos de usuario. `encorelab agents show <agente>` muestra las instrucciones de un agente.
- **Piloto automático que no pregunta.**
  - En `/encoreauto` el agente ya no se detiene a consultar. Cuando falta un dato lo busca en lo escrito y en la
    evidencia; si no está, elige la opción que mejor sirve al objetivo y a las métricas del brief, y sigue.
  - Cada decisión queda registrada con `encorelab decide add` (pregunta, opciones, elegida y motivo) en
    `_encore_sdd/memoria/decisiones-piloto.md`. Se revisan con `encorelab decide list` y
    `encorelab decide review <id> --ok` o `--change "…"`.
  - Lo irreversible nunca se decide por la persona: escribir fuera de las carpetas de EncoreLab, datos o bases
    reales, aceptar riesgos de seguridad o de base de datos, `--force`. Queda preparado y anotado.
  - `encorelab mode paso|piloto` cambia de modo en cualquier momento. En paso a paso los agentes preguntan como antes.
  - En Claude Code el hook bloquea `AskUserQuestion` mientras el piloto está activo, y la regla está en los 96 agentes
    y en el bloque de `CLAUDE.md` y `AGENTS.md`.
  - El Bodeguero ya no pide datos de la base en piloto automático: lo que la persona puede aportar queda como
    opcional. Las hipótesis manuales abiertas no frenan la entrega en piloto; quedan a la vista para revisarlas.
- **Windows.**
  - El hook se registra como `encorelab hook policy`: el mismo comando en bash, Git Bash y PowerShell, sin depender
    de `python3`. Los proyectos de la 1.4 siguen funcionando y se renuevan con `encorelab update`.
  - Salida en UTF-8 al redirigir a un archivo o a otra herramienta, colores solo cuando la consola los entiende,
    rutas guardadas siempre con `/`, y huellas del instalador que no cambian con el fin de línea (CRLF).
  - Los Fiscales reciben el prompt por la entrada estándar y se lanzan con la ruta real del ejecutable (`codex.cmd`,
    `claude.cmd`). `encorelab review prompt --out <archivo>` evita depender de redirecciones y de `/tmp`.
  - `claims add --evidence` acepta rutas con letra de unidad y con `\`.
- **Correcciones.**
  - `encorelab agents uninstall` ya no borra lo que escribiste después del bloque de EncoreLab en `CLAUDE.md` o
    `AGENTS.md`.
  - La paridad ya no sale en verde cuando uno de los dos lados no se pudo ejecutar.

## 1.4.0 · 2026-12-20

- **Todo en español.** Las 63 skills heredadas de Reversa (portugués) y las skills de diseño Impeccable y
  frontend-design (inglés) están traducidas: instrucciones, referencias, plantillas, schemas y prompts de agentes.
  - Carpetas y archivos renombrados: `encore-arquitectura-3d`, `encore-sello-generativo`, `interactividad.md`,
    `layouts-complejos.md`.
  - Marcadores y valores internos unificados en español: `[DUDA]`, `🟡 PLANIFICADO`, la escala 🟢 FIRME ·
    🟡 AL OJÍMETRO · 🔴 CACHO, etapas (`coding-en-progreso`), estados y los campos del equipo de precios
    (`precio_minimo`, `costo_directo`, `suscripcion`…).
  - Las skills vendorizadas indican al inicio de cada archivo que fueron traducidas (Apache-2.0); su código no cambia.
- **Hipótesis verificables** (Método Encore, tiempo 2): `encorelab hypothesis add|list|check|close`.
  - Cada cambio importante se declara como "si hacemos X, entonces Y", con una métrica y un objetivo.
  - El kernel mide solo `quality.*` (con objetivo relativo al legado, como `-30%`), `parity.ratio`,
    `security.open_blocking` y `db.open_high`. Lo que vive fuera del sistema es `manual` y lo cierra una persona
    con `--note`.
  - Compuertas: `arquitectura` no cierra sin al menos una hipótesis (salvo ruta `forge`); `entrega` no cierra con
    hipótesis abiertas o inconclusas y vuelve a medirlas en vez de confiar en el estado guardado. Una **refutada sí
    entrega**: es aprendizaje.
  - Las tareas ODD pueden citar `· hipotesis: H-001` y `odd check` comprueba que exista.
  - El hook bloquea que un agente edite `.encorelab/hypotheses.json` a mano.
  - Al abrir un encore, las hipótesis del ciclo se archivan y quedan en `memoria/aprendizajes.md`.
  - El ejemplo `js-a-python` declara dos hipótesis: una se confirma (paridad 29/29) y otra se refuta (la complejidad
    por función subió 21,5 %), para mostrar que refutar también es resultado.

## 1.3.0 · 2026-12-20

- **El Bodeguero** (`encore-dba`, `/encoredatos`), DBA experto que reemplaza a `encore-data-master`:
  - fase `datos` en la Forja: motor, esquema, diagrama, diccionario, reglas que viven en la base y diagnóstico de lo
    bueno y lo malo; pide a la persona el esquema **sin datos** con el comando exacto de su motor;
  - fase `datos-objetivo` después de la arquitectura: modelo nuevo con buenas prácticas, `mapeo.json` con destino para
    cada tabla antigua, migración como código, validación y vuelta atrás;
  - guías por familia: relacional, documental, clave-valor, búsqueda, analítica, vectorial y grafos.
  - `encorelab db [--target]` y `encorelab db accept`: detecta motores y ORMs, lee DDL y migraciones, marca problemas
    típicos (tablas sin clave primaria, claves foráneas sin índice, dinero en `float`, datos sensibles) y hace las
    compuertas. Ambas fases se omiten si el sistema no tiene base (brief `database: false` o sin indicios).
- **Memoria para retomar con «continuar»**: el avance a mitad de fase (`state checkpoint`) queda en la bitácora; las
  respuestas a los cachos quedan en `memoria/respuestas.md`; `encorelab resume` muestra el avance en curso, los cachos
  pendientes y respondidos, y el modo (piloto o paso a paso). Los agentes retoman cuando la persona escribe solo
  «continuar» o «sigue».

## 1.2.0 · 2026-12-20

- **Cinco caminos de entrada** (`route` del brief y pregunta del asistente): `nuevo` (idea → producto nuevo, con
  `/encorenew` y El Inventor), `mejora` (idea sobre un sistema existente, acotada a un `scope` y siempre en una copia
  aparte), `forge` (entender y especificar), `evoluciona` (misma tecnología, paridad obligatoria) y `rebuild`
  (tecnología mejor; `shift` sigue disponible). `encorelab init --route … --idea …`.
- **Esencia del sistema**: `_encore_sdd/esencia.md` (propósito, usuarios, capacidades, datos, decisiones fundadoras,
  qué conservar) es obligatoria para cerrar la generación o la ideación.
- **El Sereno**, agente y etapa de ciberseguridad (`/encoresereno`): `ronda` revisa el legado y alerta sin tocarlo;
  `control` revisa el código nuevo y bloquea la entrega con hallazgos críticos o altos abiertos.
  `encorelab security [--target]` y `encorelab security accept <id> --note …` (solo una persona acepta un riesgo).
- **Memoria compartida**: el kernel escribe `_encore_sdd/memoria/bitacora.md`, `decisiones.md` y
  `.encorelab/resume.json` en cada cambio de fase; los handoffs aceptan `decisions`. `encorelab resume` y
  `/encoreresume` retoman después de `/clear`.
- Instalación limpia: el agente obsoleto sale del paquete (queda en `archive/` del repositorio) y una prueba impide
  que el paquete lleve histórico, ejemplos o documentos.

## 1.1.2 · 2026-12-20

- Identidad en verde: logo, banner, captura, imagen para redes y el color del asistente `encorelab init`.

## 1.1.1 · 2026-12-20

- Identidad visual: logo, banner, captura del asistente e imagen para redes (`docs/assets/`).
- README rediseñado para GitHub y PyPI: beneficios, instalación en dos líneas, preguntas frecuentes y hoja de ruta.

## 1.1.0 · 2026-12-20 (primera versión en PyPI)

- `encorelab init`: asistente de instalación en modo texto (proyecto, empresa, modelo primario y secundario,
  nivel ligero/completo/detallado, paso a paso o piloto automático). `encorelab` sin argumentos muestra el menú.
- `/encoreauto`: piloto automático que corre el ciclo completo y solo se detiene si algo bloquea.
- Niveles de confianza con nombre chileno: 🟢 Firme · 🟡 Al ojímetro · 🔴 Cacho (los valores internos no cambian;
  la CLI acepta `firme`, `ojimetro`, `cacho`).
- Los Fiscales se complementan: ronda de complemento en ambos sentidos tras la reconciliación.
- `encorelab usage`: tiempo por fase, llamadas y tokens de los fiscales y, con `--claude`, tokens reales de las
  sesiones locales de Claude Code. `handoff.usage` opcional para otros harness.
- Ejemplo real `examples/gilded-rose-e2e` (dos ciclos, Claude + Codex).

## 1.0.0 · 2026-12-19

- EncoreLab nace de Reverso 2: cuatro actos y un encore (`/encorelab`, `/encoreforge`, `/encoreshift`,
  `/encorecraft`, `/encorebuild`, `/encoreloop`), brief con BOI, Fiscales duales, ODD verificado, paridad, calidad
  antes/después, plugin de Claude Code y skill para claude.ai.
