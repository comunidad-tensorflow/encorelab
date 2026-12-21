<p align="center">
  <img src="https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/docs/assets/banner.png" alt="EncoreLab: otra vez, y mejor. El agente declara, el kernel verifica." width="100%">
</p>

<p align="center">
  <a href="https://github.com/comunidad-tensorflow/encorelab/actions/workflows/verify.yml"><img src="https://img.shields.io/github/actions/workflow/status/comunidad-tensorflow/encorelab/verify.yml?branch=main&label=pruebas&style=flat-square" alt="pruebas"></a>
  <a href="https://pypi.org/project/encorelab/"><img src="https://img.shields.io/pypi/v/encorelab?style=flat-square&color=22C55E&label=pypi" alt="PyPI"></a>
  <a href="https://pypi.org/project/encorelab/"><img src="https://img.shields.io/pypi/pyversions/encorelab?style=flat-square" alt="Python"></a>
  <img src="https://img.shields.io/badge/dependencias-0-success?style=flat-square" alt="cero dependencias">
  <img src="https://img.shields.io/badge/agentes-96-22C55E?style=flat-square" alt="96 agentes">
  <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-blue?style=flat-square" alt="MIT"></a>
  <img src="https://img.shields.io/badge/hecho%20en-Chile%20🇨🇱-D52B1E?style=flat-square" alt="Hecho en Chile">
</p>

<p align="center">
  <b><a href="#-instalar-en-un-minuto">Instalar</a></b> ·
  <b><a href="#-cuatro-actos-y-un-encore">Cómo funciona</a></b> ·
  <b><a href="#-probado-en-un-legado-real">Prueba real</a></b> ·
  <b><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/MANUAL.md">Manual</a></b> ·
  <b><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/EncoreLab-presentacion.pdf">Presentación</a></b>
</p>

---

**Construir software ya es barato. Lo difícil es decidir qué construir y poder rehacerlo una y otra vez sin perder
el control.**

EncoreLab toma cualquier sistema, legado o hecho por IA, y lo vuelve a desarrollar con un equipo de agentes que
**entienden con evidencia, deciden con el negocio, construyen por partes y vuelven a mejorar** en cada ciclo. Como
el artista que vuelve al escenario para el *encore*: otra vez, y mejor.

Está pensado para desarrolladores y, sobre todo, para equipos: cada etapa deja evidencia y se valida antes de
avanzar.

> [!IMPORTANT]
> **El agente declara, el kernel verifica.** Ninguna afirmación sobre tu sistema se da por buena si una herramienta
> determinista no puede abrir el archivo, contar las líneas y comprobar que el código citado sigue ahí.

## 🧭 El Método Encore: vibe coding con rumbo

EncoreLab aplica una forma de trabajar con IA en cuatro tiempos: **intención** (objetivos que pone la persona),
**hipótesis** (cada cambio es una apuesta que se puede refutar), **flujo** (agentes autónomos que construyen por
partes) y **evidencia** (el kernel verifica cada paso). Después, encore: otra vez, y mejor.
Desde la 1.4, `encorelab hypothesis` mide cada apuesta con números del kernel y la marca confirmada o refutada.
[Lee el método completo](https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/METODO-ENCORE.md).

## ✨ Por qué EncoreLab

<table>
<tr>
<td width="33%" valign="top">

### 🔍 Evidencia, no fe
Cada afirmación lleva `ruta:línea` y un hash. Si el código cambia o la IA inventó la cita, el kernel la atrapa.

</td>
<td width="33%" valign="top">

### 🤝 Dos modelos que se complementan
**Los Fiscales**: Claude y Codex (o Gemini) se revisan entre sí y uno ayuda al otro a mejorar. Tú desempatas.

</td>
<td width="33%" valign="top">

### 🛡️ Gobierno de verdad
Compuertas por fase, paridad con el legado, calidad antes/después y un hook que no deja tocar tu código original.

</td>
</tr>
<tr>
<td valign="top">

### ✈️ Piloto automático
`/encoreauto` corre el ciclo completo sin preguntarte: decide lo que mejor sirve al objetivo y deja cada decisión escrita para tu revisión.

</td>
<td valign="top">

### 🔦 El Sereno cuida la cuadra
Revisa la seguridad del legado (alerta sin tocarlo) y no deja entregar código nuevo con riesgos críticos o altos.

</td>
<td valign="top">

### 🧠 Memoria compartida
Cada agente deja su bitácora en disco. Haces `/clear` y `/encoreresume` te dice dónde quedó el último y qué sigue.

</td>
</tr>
</table>

## 🚀 Instalar en un minuto

**macOS y Linux** (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
```

**Windows** (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
```

Eso es todo. El instalador no pide permisos de administrador: instala el comando `encorelab` (con pipx si lo tienes
y, si no, con uv, que trae su propio Python) y deja los comandos de EncoreLab disponibles en **todos tus proyectos**.

Después entra a la carpeta de tu proyecto, abre `claude` y escribe **`/encorelab`** (paso a paso) o
**`/encoreauto`** (piloto automático). En Codex se escriben con `$`: `$encorelab`. La primera vez en cada proyecto,
EncoreLab lo prepara solo y no toca tu código.

<p align="center">
  <img src="https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/docs/assets/terminal.png" alt="Asistente encorelab init en la terminal" width="760">
</p>

### Requisitos

| Necesitas | Detalle |
|---|---|
| Un asistente de código con sesión iniciada | Claude Code, Codex CLI o Gemini CLI. No necesitas claves de API propias |
| uv o pipx | El instalador de una línea lo resuelve por ti. Si instalas a mano con pipx, antes necesitas Python 3.11 o superior |
| git (recomendado) | Para el historial de tu sistema y para comparar al final |

### Paso a paso, a mano

| Sistema | Preparar | Instalar |
|---|---|---|
| **macOS** | `brew install pipx && pipx ensurepath` | `pipx install encorelab && encorelab setup` |
| **Windows** | Instala Python desde [python.org](https://www.python.org/downloads/), luego `py -m pip install --user pipx` y `py -m pipx ensurepath` | `pipx install encorelab` y después `encorelab setup` |
| **Linux** | `sudo apt install pipx && pipx ensurepath` (Fedora: `dnf install pipx`) | `pipx install encorelab && encorelab setup` |
| **Cualquiera, sin Python** | Instala [uv](https://docs.astral.sh/uv/getting-started/installation/) | `uv tool install encorelab` y después `encorelab setup` |

Abre una terminal nueva después de `pipx ensurepath`. La
[guía de instalación](https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/INSTALACION.md) trae el
detalle de cada sistema, cómo actualizar, cómo desinstalar y los problemas frecuentes.

### ¿Por qué dos comandos?

`pipx install encorelab` solo deja el comando `encorelab` en tu terminal. Los asistentes buscan sus comandos en
carpetas de *skills*, y un paquete de Python no puede escribir ahí al instalarse. Por eso:

- **`encorelab setup`**, una vez por equipo: deja `/encorelab`, `/encoreauto` y `/encorenew` en tu carpeta de usuario.
  El instalador de una línea ya lo corre por ti.
- **`encorelab init`**, una vez por proyecto: crea el estado del ciclo, instala los agentes de ese proyecto y activa
  el bloqueo que protege tu código. No hace falta correrlo a mano: los comandos lo hacen solos la primera vez. Córrelo
  tú si quieres responder el asistente de siete pasos (empresa, modelos, nivel y modo).

`encorelab doctor` revisa la instalación completa y `encorelab update` pone al día un proyecto después de actualizar.

### Probado en

| Sistema | Python | Instalación |
|---|---|---|
| Linux (Ubuntu 24.04 y 26.04) | 3.9, 3.11, 3.13, 3.15 | pipx y uv |
| macOS 26 (Apple silicon) | 3.11, 3.13, 3.15 | pipx y uv |
| Windows Server 2025 | 3.11, 3.13, 3.15 | pipx y uv, en PowerShell 7 y 5.1 |

Cada cambio corre las pruebas y una instalación real en los tres sistemas. Funciona con Python 3.9 o superior y no
tiene dependencias.

<details>
<summary><b>Otras formas de instalar</b></summary>

- **Sin preguntas (CI, scripts):** `encorelab init --yes --project mi-sistema --primary claude --secondary codex --level completo`.
- **Plugin de Claude Code**: `encorelab export plugin --dest ~/encorelab-dist`, luego en
  Claude Code `/plugin marketplace add ~/encorelab-dist` y `/plugin install encorelab@encorelab`.
- **claude.ai y API de Claude**: `encorelab export claude-ai --dest ~/encorelab-dist` y sube `encorelab.zip` como
  skill (Customize › Skills). Ahí no hay Codex: Los Fiscales trabajan con un modelo o con la persona.
- **A mano**: `encorelab agents install --engine claude-code --engine codex --claude-hook`.

Para el segundo fiscal necesitas `codex` o `gemini` instalado y con sesión iniciada.
</details>

## 🧭 Cinco caminos de entrada

| Partes de | Quieres | Ruta | Empieza con |
|---|---|---|---|
| 💡 Una idea | Construir algo nuevo | `nuevo` | `/encorenew` |
| 💡 Una idea | Mejorar un sistema que ya tienes (siempre en una copia aparte) | `mejora` | `/encorelab` |
| 🏛️ Un sistema | Entenderlo: su esencia, propósito y specs | `forge` | `/encoreforge` |
| 🏛️ Un sistema | Evolucionarlo en su misma tecnología | `evoluciona` | `/encorelab` |
| 🏛️ Un sistema | Reconstruirlo con tecnología mejor (`shift` si debe conservar el comportamiento exacto) | `rebuild` | `/encorelab` |

El asistente `encorelab init` pregunta desde dónde partes, y `encorelab resume` muestra el mapa exacto de tu ruta:
cada fase con su agente y el comando que la llama. Toda ruta que construye trabaja en una carpeta aparte; tu sistema
original no se toca.

## 🎭 Cuatro actos y un encore

```mermaid
flowchart LR
    A0["Acto 0 · /encorelab<br/>La Brújula: brief"] --> A1["Acto I · /encoreforge<br/>Forja: entender con evidencia"]
    A2["Acto II · /encoreshift<br/>Giro: arquitectura y plan"]
    A1 --> S1["Ronda · /encoresereno<br/>El Sereno: seguridad del legado"]
    S1 --> A2
    A2 --> D2["Datos · /encoredatos<br/>El Bodeguero: base nueva y migración"]
    D2 --> A3
    A3["Acto III · /encorecraft<br/>Oficio: UX y UI"]
    A3 --> A4["Acto IV · /encorebuild<br/>Obra: construir con ODD"]
    A4 --> S2["Control · /encoresereno<br/>El Sereno: código nuevo seguro"]
    S2 --> E["Encore · /encoreloop<br/>otra vez, y mejor"]
    E -.-> A0
    K{{"kernel encorelab<br/>verifica cada compuerta"}} -.- A1 & A2 & A4
```

| Acto | Comando | Quién | Qué deja |
|---|---|---|---|
| 0 · Preflight | `/encorelab` | La Brújula | brief: objetivo, ola (BOI), métricas, ruta, marca, Fiscales |
| Idea | `/encorenew` | El Inventor | esencia y specs de un producto nuevo (ruta `nuevo`) |
| I · Forja | `/encoreforge` | El Sapo → El Viejo → El Sabueso + El Topógrafo (+ El Copuchento) → El Escribano → Los Fiscales | claims con evidencia, `esencia.md`, specs, preguntas |
| Datos | `/encoredatos` | El Bodeguero | la base actual entendida (motor, esquema, reglas, diagnóstico) y, tras la arquitectura, la base nueva con su migración y vuelta atrás |
| Ronda | `/encoresereno` | El Sereno | riesgos de seguridad del legado y cómo repararlos en la versión nueva |
| II · Giro | `/encoreshift` | El Maestro | arquitectura futura, stack, migración, plan por partes |
| III · Oficio | `/encorecraft` | El Copuchento + El Vitrinero | ux-brief, tokens, prototipo (solo si hay interfaz) |
| IV · Obra | `/encorebuild` | El Maestro Técnico → El Sereno → Los Fiscales | código nuevo con ODD verificado, control de seguridad y acta de entrega |
| Encore | `/encoreloop` | El Director | deriva, otra ronda de Fiscales o un ciclo nuevo |
| Piloto automático | `/encoreauto` | El Director | todo lo anterior de una vez y sin preguntas: decide, lo anota y sigue |
| Retomar | `/encoreresume` | El Director | tras `/clear`: dónde quedó el último agente y qué comando sigue |

Los agentes escriben su memoria en `_encore_sdd/memoria/`: `bitacora.md` (qué hizo cada uno, su avance a mitad de
fase, sus decisiones, lo que quedó abierto y quién sigue), `decisiones.md` y `respuestas.md` (cada cacho que
respondiste). El kernel la actualiza solo. Puedes hacer `/clear` cuando quieras y escribir **continuar**: el agente
retoma donde quedó, sin repetir lo hecho ni volver a preguntar lo respondido.

## 🚦 Qué tan seguro es cada dato

| | Nivel | Significa |
|:-:|---|---|
| 🟢 | **Firme** | el kernel abrió el archivo, el rango de líneas existe y el hash coincide |
| 🟡 | **Al ojímetro** | deducido, sin evidencia directa |
| 🔴 | **Cacho** | falta información: lo responde una persona |

## 🧰 Qué verifica el kernel (sin IA)

| Pieza | Qué hace | Comando |
|---|---|---|
| **Hechos** | Inventario, lenguajes, dependencias, módulos, grafo de imports | `encorelab facts` |
| **Claims** | Cada afirmación con evidencia `ruta:línea` y hash | `encorelab verify` |
| **Compuertas** | Una fase no cierra sin handoff válido, artefactos y claims verificadas | `encorelab state advance` |
| **Los Fiscales** | Reconcilia la revisión cruzada de dos modelos sobre una muestra | `encorelab review reconcile` |
| **ODD** | Cada tarea cita claims y solo se marca hecha con evidencia observada | `encorelab odd check` |
| **Paridad** | Escenarios legado ↔ versión nueva, antes y después de construir | `encorelab parity` |
| **Calidad** | Líneas, funciones y complejidad, antes vs. después | `encorelab quality` |
| **Hipótesis** | Cada apuesta del plan con métrica: el kernel la mide y la marca confirmada o refutada | `encorelab hypothesis check` |
| **Base de datos** | Motores, esquema desde DDL y migraciones, problemas típicos, destino de cada tabla y esquema nuevo sin problemas altos | `encorelab db [--target]` |
| **Seguridad** | Secretos, SQL armado a mano, `eval`, TLS apagado, XSS y más; bloquea la entrega con críticos o altos | `encorelab security [--target]` |
| **Memoria** | Mapa de la ruta, último agente y comando para seguir | `encorelab resume` |
| **Costo** | Tiempo por fase, llamadas y tokens de cada modelo | `encorelab usage --claude` |

## 🧪 Probado en un legado real

[Gilded Rose](https://github.com/emilybache/GildedRose-Refactoring-Kata) de JavaScript a Python, dos ciclos, Claude + Codex:

<table>
<tr>
<td align="center"><h3>25/25</h3>escenarios de paridad</td>
<td align="center"><h3>−67 %</h3>complejidad por función</td>
<td align="center"><h3>35 → 70 %</h3>acuerdo entre fiscales</td>
<td align="center"><h3>0</h3>líneas del legado tocadas</td>
</tr>
</table>

El kernel atrapó una cita inventada y Codex encontró un error que los tests no veían.
Todo el rastro, paso a paso: [`examples/gilded-rose-e2e`](https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/gilded-rose-e2e/RESULTADOS.md).
¿Sin LLM? Demo en dos minutos: `bash examples/js-a-python/run_example.sh`.

## ❓ Preguntas frecuentes

<details><summary><b>¿Modifica mi sistema?</b></summary>

No. Todo lo nuevo va a `_encore_sdd/` y `_encore_next/`, y un hook bloquea escrituras fuera de esas carpetas.
Incluso la ruta `mejora` trabaja sobre una copia aparte.
</details>

<details><summary><b>¿Necesito claves de API?</b></summary>

No. Usa las sesiones que ya tienes en Claude Code, Codex o Gemini CLI.
</details>

<details><summary><b>¿Funciona solo con un modelo?</b></summary>

Sí. Con un modelo, Los Fiscales trabajan en modo simple o contigo como segundo fiscal. Con dos, se complementan.
</details>

<details><summary><b>¿Y si no tengo sistema, solo una idea?</b></summary>

Ruta `nuevo` (`/encorenew`): El Inventor convierte la idea en esencia y specs, y el resto del ciclo construye con el
mismo gobierno, seguridad incluida.
</details>

<details><summary><b>¿Y mi base de datos?</b></summary>

El Bodeguero, un DBA experto en motores relacionales, documentales, de búsqueda, analíticos, vectoriales y de grafos,
la entiende y diseña la nueva con su migración. Nunca se conecta a ella ni pide datos reales: solo la estructura.
</details>

<details><summary><b>Instalé con pipx y no aparece <code>/encorelab</code>. ¿Qué falta?</b></summary>

Falta `encorelab setup`, una vez por equipo. El paquete solo trae el comando de terminal; `setup` deja los comandos
en la carpeta donde tu asistente los busca. Después, cada proyecto se prepara solo la primera vez que los usas.
`encorelab doctor` te muestra qué está instalado y dónde.
</details>

<details><summary><b>¿Funciona en Windows?</b></summary>

Sí. Desde la 1.5 las pruebas y la instalación corren en Windows, macOS y Linux en cada cambio. Mira la
[guía de instalación](https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/INSTALACION.md).
</details>

<details><summary><b>¿Qué hace exactamente el piloto automático?</b></summary>

Corre el ciclo completo sin hacerte preguntas. Cuando falta un dato, primero lo busca; si no está, elige la opción
que mejor sirve al objetivo del ciclo, la anota con su motivo y sigue. Todo queda en
`_encore_sdd/memoria/decisiones-piloto.md` y lo revisas con `encorelab decide list`. Nunca decide por ti lo
irreversible: no toca tu sistema, tus datos reales ni acepta riesgos de seguridad. Si quieres que te pregunte, usa
`/encorelab` (paso a paso) o cambia con `encorelab mode paso`.
</details>

<details><summary><b>¿Qué se instala en mi máquina?</b></summary>

Solo el kernel y sus agentes. El paquete no lleva histórico, ejemplos ni documentos de trabajo.
</details>

<details><summary><b>¿Sirve para sistemas hechos con IA, no solo legados?</b></summary>

Sí. Esa es la idea: lo que se construye barato se puede rehacer, siempre que haya gobierno.
</details>

## 🗺️ Hoja de ruta

- [x] **Etapa 1 · Fortalecer el framework:** kernel verificable, cuatro actos y un encore, Fiscales que se complementan, instalador, piloto automático, medición de costo, cinco caminos de entrada, El Sereno, El Bodeguero y memoria compartida
- [ ] **Etapa 2 · Validación experimental:** 2-3 sistemas reales de distinto tamaño contra una línea base de un solo modelo (horas, tokens, alucinaciones, paridad)
- [ ] **Etapa 3 · Publicación profesional:** ✅ GitHub y PyPI · ⏳ marketplace público del plugin y documentación en inglés
- [ ] **Etapa 4 · Difusión y comunidad:** early adopters en Chile y Latam
- [ ] **Etapa 5 · Paper académico** (cs.SE) con Gilded Rose como primer caso de estudio

## 🗂️ Estructura

```
encorelab/            kernel (CLI `encorelab`, solo biblioteca estándar)
  setup_wizard.py     asistente `encorelab init`
  global_setup.py     `encorelab setup`: comandos disponibles en todos tus proyectos
  decisions.py        piloto automático: registro de cada decisión tomada sin preguntar
  state/ brief.py     máquina de estados con compuertas y rutas · brief del preflight
  claims/ facts/      claims con evidencia, verificación y métricas · hechos deterministas
  review.py           Los Fiscales (Claude, Codex, Gemini o humano)
  odd.py quality.py   ODD verificado · calidad antes/después
  hypothesis.py       Método Encore: hipótesis con métrica y su compuerta
  telemetry.py        tiempo y tokens por fase
  security.py         El Sereno: escaneo de seguridad y su compuerta
  db.py               El Bodeguero: motores, esquema, revisión y mapeo de la base
  memory.py           bitácora compartida y `encorelab resume`
  parity/ render/     paridad legado ↔ nuevo · specs Markdown desde claims
  skills/             96 agentes (core 31 · extended 63 · vendored 2)
docs/                 manual, guía de instalación y presentación
install.sh install.ps1  instaladores de una línea (macOS y Linux · Windows)
examples/             demo sin LLM y prueba real Gilded Rose
tests/                pruebas del kernel (pytest)
archive/              agentes retirados (no se instalan ni viajan en el paquete)
```

## 🙌 Contribuir

Issues, ideas y pull requests son bienvenidos. Lee [`CONTRIBUTING.md`](https://github.com/comunidad-tensorflow/encorelab/blob/main/CONTRIBUTING.md) y el
[código de conducta](https://github.com/comunidad-tensorflow/encorelab/blob/main/CODE_OF_CONDUCT.md). ¿Encontraste una vulnerabilidad? Mira [`SECURITY.md`](https://github.com/comunidad-tensorflow/encorelab/blob/main/SECURITY.md).

Si EncoreLab te sirve, **dale una ⭐**: ayuda a que más equipos lo encuentren.

## 📜 Créditos y licencias

- EncoreLab: MIT, André Santiago. Cítalo con [`CITATION.cff`](https://github.com/comunidad-tensorflow/encorelab/blob/main/CITATION.cff).
- Origen: [Reversa](https://github.com/sandeco/reversa) (sandeco, MIT, arXiv:2605.18684); 63 agentes extendidos portados con contrato.
- `skills/vendored/frontend/frontend-design`: skill de Anthropic, Apache-2.0, sin modificar.
- `skills/vendored/frontend/impeccable`: Apache-2.0, sin modificar.
- ODD: Organic Driven Development de Gentleman Programming (gentle-shell).
- Marco estratégico: Board of Innovation (Three Waves, AI Strategy Framework, Playbook AI-first).
- Kata Gilded Rose: Emily Bache, MIT.
- Detalle de componentes de terceros y sus licencias: [`THIRD_PARTY_NOTICES.md`](https://github.com/comunidad-tensorflow/encorelab/blob/main/THIRD_PARTY_NOTICES.md).

---

<p align="center">
  <img src="https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/docs/assets/logo.png" width="56" alt="logo EncoreLab"><br>
  <sub>Hecho con ☕ en Chile · <b>Encore.</b> Otra vez, y mejor.</sub>
</p>
