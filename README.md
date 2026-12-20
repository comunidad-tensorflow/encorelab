# EncoreLab

[![PyPI](https://img.shields.io/pypi/v/encorelab)](https://pypi.org/project/encorelab/)
[![Python](https://img.shields.io/pypi/pyversions/encorelab)](https://pypi.org/project/encorelab/)
[![verify](https://github.com/comunidad-tensorflow/encorelab/actions/workflows/verify.yml/badge.svg)](https://github.com/comunidad-tensorflow/encorelab/actions/workflows/verify.yml)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-amber)](https://github.com/comunidad-tensorflow/encorelab/blob/main/LICENSE)

**Re-desarrollar software, otra vez y mejor, con gobierno.** *Encore*: cuando el artista vuelve al escenario para
dar lo mejor.

Construir software ya es barato; lo escaso es decidir **qué** construir y poder rehacerlo una y otra vez sin perder
el control. EncoreLab toma un sistema (legado o hecho por IA), lo entiende con evidencia, decide con el negocio qué
versión nueva vale la pena, la construye por partes y la vuelve a mejorar en el siguiente ciclo.

> **El agente declara, el kernel verifica.** Ninguna afirmación sobre un sistema se da por confirmada si una
> herramienta determinista no puede abrir el archivo, contar las líneas y comprobar que el código citado sigue ahí.

## Instalar en un minuto

```bash
pipx install encorelab        # o: uv tool install encorelab
cd /ruta/a/tu-sistema
encorelab init                # asistente: proyecto, empresa, modelos, nivel y modo
claude                        # y escribe /encorelab  (o /encoreauto en piloto automático)
```

¿Sin instalar nada? `uvx encorelab init` (es el `npx` de Python). Requisitos: Python ≥ 3.9, sin dependencias.
Para el segundo modelo, `codex` (o `gemini`) instalado y con sesión iniciada.

El asistente pregunta, a la antigua y por pasos:

```
 [3/6] MODELO PRIMARIO
 ──────────────────────────────────────────────────────────────────────────
   ¿Qué modelo hace el trabajo principal?
   1) Claude (Claude Code)     ✓ instalado
   2) Codex (OpenAI)           ✓ instalado
   3) Gemini CLI (Google)      no encontrado
   › [1]
```

Proyecto y qué hace el sistema · empresa, rubro y país · objetivo del ciclo · modelo primario · modelo secundario
(opcional) · nivel `ligero`, `completo` o `detallado` · modo paso a paso o piloto automático. Instala los agentes,
activa la protección del legado y deja el contexto para el primer agente. Tu código no se toca.

## El ciclo

```mermaid
flowchart LR
    A0["Acto 0 · /encorelab<br/>La Brújula: brief"] --> A1["Acto I · /encoreforge<br/>Forja: entender con evidencia"]
    A1 --> A2["Acto II · /encoreshift<br/>Giro: arquitectura y plan"]
    A2 --> A3["Acto III · /encorecraft<br/>Oficio: UX y UI"]
    A3 --> A4["Acto IV · /encorebuild<br/>Obra: construir con ODD"]
    A4 --> E["Encore · /encoreloop<br/>otra vez, y mejor"]
    E -.-> A0
    K{{"kernel encorelab<br/>verifica cada compuerta"}} -.- A1 & A2 & A4
```

| Acto | Comando | Quién | Qué deja |
|---|---|---|---|
| 0 · Preflight | `/encorelab` | La Brújula | brief: objetivo, ola (BOI), métricas, ruta, marca, Fiscales |
| I · Forja | `/encoreforge` | El Sapo → El Viejo → El Sabueso + El Topógrafo (+ El Copuchento) → El Escribano → Los Fiscales | claims con evidencia, specs, preguntas |
| II · Giro | `/encoreshift` | El Maestro | arquitectura futura, stack, migración, plan por partes |
| III · Oficio | `/encorecraft` | El Copuchento + El Vitrinero | ux-brief, tokens, prototipo (solo si hay interfaz) |
| IV · Obra | `/encorebuild` | El Maestro Técnico → Los Fiscales | código nuevo con ODD verificado y acta de entrega |
| Encore | `/encoreloop` | El Director | deriva, otra ronda de Fiscales o un ciclo nuevo |
| Piloto automático | `/encoreauto` | El Director | todo lo anterior de una vez; solo se detiene si algo bloquea |

Rutas que fija el brief: `forge` (entender y especificar) · `shift` (migrar sin cambiar comportamiento, paridad
obligatoria) · `rebuild` (re-desarrollar con mejoras).

## Qué tan seguro es cada dato

| | Nombre | Significa |
|---|---|---|
| 🟢 | **Firme** | el kernel abrió el archivo, el rango de líneas existe y el hash coincide |
| 🟡 | **Al ojímetro** | deducido, sin evidencia directa |
| 🔴 | **Cacho** | falta información: lo responde una persona |

## Qué lo hace distinto

| Pieza | Qué hace | Quién lo comprueba |
|---|---|---|
| **Hechos** | Inventario, lenguajes, dependencias, módulos, grafo de imports | `encorelab facts` (sin IA) |
| **Claims** | Cada afirmación con evidencia `ruta:línea` y hash | `encorelab verify` |
| **Compuertas** | Una fase no cierra sin handoff válido, artefactos y claims verificadas | `encorelab state advance` |
| **Los Fiscales** | Dos modelos distintos se complementan: uno revisa al otro y lo ayuda a mejorar, sobre una muestra | `encorelab review reconcile` |
| **ODD** | Cada tarea cita claims y solo se marca hecha con evidencia observada | `encorelab odd check` |
| **Paridad** | Escenarios legado ↔ nueva versión antes y después de construir | `encorelab parity` |
| **Calidad** | Líneas, funciones y complejidad antes vs. después | `encorelab quality` |
| **Costo** | Tiempo por fase, llamadas y tokens de cada modelo (incluye Claude Code) | `encorelab usage --claude` |

## Probado en un legado real

Gilded Rose (JavaScript → Python), dos ciclos, Claude + Codex: acuerdo entre fiscales de 35 % a 70 %, paridad
25/25, complejidad por función −67 % y el legado intacto. El kernel atrapó una cita inventada y Codex encontró un
error que los tests no veían. Todo el rastro en
[`examples/gilded-rose-e2e`](https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/gilded-rose-e2e/RESULTADOS.md).

Demo sin LLM en dos minutos: `bash examples/js-a-python/run_example.sh`.

## Otras formas de instalar

- **Plugin de Claude Code** (todos tus proyectos): `encorelab export plugin --dest ~/encorelab-dist`, luego en
  Claude Code `/plugin marketplace add ~/encorelab-dist` y `/plugin install encorelab@encorelab`.
- **claude.ai y API de Claude**: `encorelab export claude-ai --dest ~/encorelab-dist` y sube `encorelab.zip` como
  skill (Customize › Skills). Ahí no hay Codex: Los Fiscales trabajan con un modelo o con la persona.
- **A mano**: `encorelab agents install --engine claude-code --engine codex --claude-hook`.

Manual completo: [`docs/MANUAL.md`](https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/MANUAL.md) ·
presentación: [`docs/EncoreLab-presentacion.pdf`](https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/EncoreLab-presentacion.pdf).

## Estructura

```
encorelab/            kernel (CLI `encorelab`, solo biblioteca estándar)
  setup_wizard.py     asistente `encorelab init`
  state/ brief.py     máquina de estados con compuertas y rutas · brief del preflight
  claims/ facts/      claims con evidencia, verificación y métricas · hechos deterministas
  review.py           Los Fiscales (Claude, Codex, Gemini o humano)
  odd.py quality.py   ODD verificado · calidad antes/después
  telemetry.py        tiempo y tokens por fase
  parity/ render/     paridad legado ↔ nuevo · specs Markdown desde claims
  skills/             91 agentes (core 25 · extended 63 · vendored 2 · deprecated 1)
docs/                 manual y presentación
examples/             demo sin LLM y prueba real Gilded Rose
tests/                pruebas del kernel (pytest)
```

## Contribuir

Issues y pull requests son bienvenidos: lee [`CONTRIBUTING.md`](https://github.com/comunidad-tensorflow/encorelab/blob/main/CONTRIBUTING.md).

## Créditos y licencias

- EncoreLab: MIT, André Santiago. Cítalo con [`CITATION.cff`](https://github.com/comunidad-tensorflow/encorelab/blob/main/CITATION.cff).
- Origen: [Reversa](https://github.com/sandeco/reversa) (sandeco, MIT, arXiv:2605.18684); 63 agentes extendidos portados con contrato.
- `skills/vendored/frontend/frontend-design`: skill de Anthropic, Apache-2.0, sin modificar.
- `skills/vendored/frontend/impeccable`: Apache-2.0, sin modificar.
- ODD: Organic Driven Development de Gentleman Programming (gentle-shell).
- Marco estratégico: Board of Innovation (Three Waves, AI Strategy Framework, Playbook AI-first).
- Kata Gilded Rose: Emily Bache, MIT.
