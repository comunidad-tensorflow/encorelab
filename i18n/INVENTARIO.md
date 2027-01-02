# Inventario de textos

Qué ve la persona en EncoreLab, dónde está escrito y si se traduce. Medido sobre la versión 1.7.0 (`a7f116a`). Los números salen de contar los archivos y el código, salvo donde se dice que son una estimación.

Cómo leerlo: la sección 1 es el resumen. Las secciones 2 a 6 listan lo que se traduce. La 7 lista lo que **no** se traduce. La 8 lista los lugares donde el programa **vuelve a leer** su propio texto: ahí traducir sin cuidado rompe algo. El cómo está en [`PLAN.md`](PLAN.md).

## 1. Resumen

| Qué | Archivos | Palabras en español | Se traduce |
|---|---:|---:|---|
| Mensajes del programa (código Python) | 29 | 24.123, en 2.282 textos | sí |
| Instaladores (`install.sh`, `install.ps1`) | 2 | unas 1.200, en unos 100 textos (estimado) | sí |
| 96 agentes: skills, comandos, prompts y plantillas | 336 | 321.618 | sí, enteros |
| 96 agentes: datos y esquemas con descripciones | 17 | menos de 3.500 | solo descripciones, comentarios y ejemplos |
| 96 agentes: scripts que muestran textos | 4 | · | sí, en una tabla adentro del script |
| 96 agentes: licencias, programas y datos sin texto | 15 | · | no |
| Guías: `README.md` y 6 de `docs/` | 7 | 40.587 | sí |
| Comunidad: conducta, seguridad, contribuir, avisos, plantillas de GitHub | 7 | 900 | sí |
| Ejemplos: `js-a-python/README.md`, `js-a-python/run_example.sh` y `gilded-rose-e2e/RESULTADOS.md` | 3 | unas 1.900 | sí |
| **Total por idioma** | | **unas 394.000** | |

Son dos idiomas nuevos: unas 788.000 palabras de texto final. No todo se escribe de cero:

- **Repetido.** El bloque «Contrato EncoreLab» está en 68 skills. Con los otros párrafos repetidos suman unas 43.000 palabras por idioma: se traducen una vez y se copian.
- **Ya existe en inglés.** `impeccable` y `frontend-design` son originales en inglés que se tradujeron al español. Para la edición inglesa se recupera el original, de unas 67.000 palabras, en lugar de volver a traducir las 88.000 que hoy hay en español.
- **Existe una base en portugués.** Los 64 agentes extendidos y 4 más vienen de Reversa, escrito en portugués. Sirve de consulta para los términos, no para copiar: el español cambió mucho desde entonces.

Quedan por escribir unas 263.000 palabras en inglés y unas 351.000 en portugués.

La cuenta es por espacios e incluye código, tablas y comandos dentro de los textos. Los mensajes del programa cuentan solo palabras de dos letras o más; por espacios serían unas 26.700.

## 2. Mensajes del programa

Ningún mensaje está hoy en un archivo aparte: todos están dentro del código.

| Módulo | Textos | Palabras | Con variables |
|---|---:|---:|---:|
| `encorelab/assisted.py` (ruta a la medida) | 916 | 8.245 | 195 |
| `encorelab/cli.py` (comandos y ayuda) | 321 | 3.550 | 114 |
| `encorelab/setup_wizard.py` (asistente de `init`) | 130 | 1.042 | 31 |
| `encorelab/decisions.py` | 121 | 857 | 51 |
| `encorelab/routes.py` | 97 | 954 | 7 |
| `encorelab/cards.py` (tarjetas) | 81 | 509 | 38 |
| `encorelab/memory.py` | 67 | 1.025 | 28 |
| `encorelab/agents/installer.py` | 63 | 1.950 | 39 |
| `encorelab/db.py` | 52 | 637 | 17 |
| `encorelab/hypothesis.py` | 51 | 559 | 25 |
| `encorelab/state/machine.py` | 51 | 478 | 18 |
| `encorelab/render/markdown.py` | 47 | 317 | 16 |
| `encorelab/security.py` | 45 | 361 | 8 |
| `encorelab/parity/runner.py` | 41 | 270 | 26 |
| `encorelab/review.py` (prompts de Los Fiscales) | 31 | 537 | 17 |
| `encorelab/brief.py` | 25 | 278 | 13 |
| `encorelab/global_setup.py` | 25 | 282 | 18 |
| `encorelab/hooks/check_policy.py` | 22 | 770 | 15 |
| `encorelab/state/handoff.py` | 19 | 126 | 8 |
| `encorelab/quality.py` | 13 | 45 | 3 |
| `encorelab/odd.py` | 12 | 173 | 7 |
| `encorelab/upgrade.py` | 12 | 159 | 10 |
| `encorelab/export.py` | 11 | 817 | 0 |
| `encorelab/agents/registry.py` | 10 | 66 | 10 |
| `encorelab/claims/model.py` | 10 | 57 | 5 |
| `encorelab/facts/scanner.py` | 5 | 37 | 1 |
| `encorelab/claims/verify.py` | 2 | 8 | 0 |
| `encorelab/claims/store.py` | 1 | 2 | 1 |
| `encorelab/telemetry.py` | 1 | 12 | 0 |
| **Total** | **2.282** | **24.123** | **721** |

A eso se suman unos 104 rótulos de una sola palabra («Objetivo», «Datos», «Total») que la medición automática no ve; 47 están en `cards.py`.

Tres datos que mandan en el diseño:

- Unos 700 textos son constantes del módulo: se arman al cargar el programa, antes de saber en qué idioma está el proyecto. Algunas quedarían pegadas al español sin dar ningún error (sección 8.7).
- Unos 250 se arman por pedazos o con reglas del español: género, plural, «y» que cambia a «e», contracciones.
- 102 son la ayuda de los comandos (`encorelab … --help`).

No se traducen los comentarios ni la documentación interna del código (unas 37.000 palabras): los lee quien programa, no quien usa EncoreLab. Hay una excepción: el texto inicial de `cli.py` se muestra como descripción en la ayuda.

## 3. Instaladores

| Archivo | Textos visibles | Palabras |
|---|---:|---:|
| `install.sh` (macOS y Linux) | unos 53 | unas 670 |
| `install.ps1` (Windows) | unos 49 | unas 550 |

Los dos están escritos solo con letras sin tilde, a propósito, para que se vean bien en cualquier terminal, y una prueba lo exige. El portugués del instalador sigue la misma regla. «Español» y «Português», en la pregunta de idioma, se imprimen con el código de cada letra: el archivo sigue sin tildes.

Se bajan siempre de la rama `main`, no de PyPI: cualquier cambio en ellos llega a todos al fusionar, aunque la versión nueva no esté publicada.

## 4. Los 96 agentes

En EncoreLab cada agente **es** una skill: una carpeta con `SKILL.md`, su ficha para Codex (`agents/openai.yaml`) y, si los usa, sus referencias y plantillas. Los comandos (`/encorelab`, `/encoreforge` y los demás) también son skills.

| Grupo | Agentes | Archivos que se traducen enteros | Palabras | En parte | Iguales |
|---|---:|---:|---:|---:|---:|
| `core` | 30 | 81 | 54.686 | 0 | 0 |
| `extended` | 64 | 201 | 178.992 | 16 | 5 |
| `vendored` (de terceros) | 2 | 54 | 87.940 | 1 | 14 |
| **Total** | **96** | **336** | **321.618** | **17** | **19** |

Dentro de cada `SKILL.md` se traducen el cuerpo y estos campos del encabezado: `description`, `compatibility`, `argument-hint` y el alias. `language` pasa a `en` o `pt`. Todos los demás campos quedan iguales. En `openai.yaml` se traducen `display_name`, `short_description` y `default_prompt`.

«En parte» quiere decir que las claves y los valores no cambian: solo se traducen descripciones, comentarios y textos de ejemplo.

«Iguales» quiere decir que el archivo es el mismo en los tres idiomas. Cuatro de esos 19 sí muestran textos y llevan los tres idiomas en una tabla adentro: `spec_scorer.py`, `analyze_data.py`, `sample_data.py` y `parse_data.py`.

### Lista completa

#### `core/build/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-architect` | `SKILL.md`, `agents/openai.yaml` | 1.323 | · | · |
| `encore-developer` | `SKILL.md`, `agents/openai.yaml` | 1.129 | · | · |

#### `core/commands/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encoreauto` | `SKILL.md`, `agents/openai.yaml` | 2.321 | · | · |
| `encorebuild` | `SKILL.md`, `agents/openai.yaml` | 1.093 | · | · |
| `encorecraft` | `SKILL.md`, `agents/openai.yaml` | 782 | · | · |
| `encoredatos` | `SKILL.md`, `agents/openai.yaml` | 642 | · | · |
| `encoreforge` | `SKILL.md`, `agents/openai.yaml` | 1.801 | · | · |
| `encoreidea` | `SKILL.md`, `agents/openai.yaml` | 1.071 | · | · |
| `encorelab` | `SKILL.md`, `agents/openai.yaml`, `references/claims-schema.md`, `references/handoff-schema.md`, `references/parity-schema.md`, `references/piloto-automatico.md`, `references/ruta-a-la-medida.md` | 11.434 | · | · |
| `encoreloop` | `SKILL.md`, `agents/openai.yaml` | 969 | · | · |
| `encoreresume` | `SKILL.md`, `agents/openai.yaml` | 1.135 | · | · |
| `encoresereno` | `SKILL.md`, `agents/openai.yaml` | 593 | · | · |
| `encoreshift` | `SKILL.md`, `agents/openai.yaml` | 943 | · | · |

#### `core/data/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-dba` | `SKILL.md`, `agents/openai.yaml`, `references/analitica.md`, `references/busqueda.md`, `references/clave-valor.md`, `references/documental.md`, `references/grafos.md`, `references/pedidos.md`, `references/relacional.md`, `references/vectorial.md` | 3.615 | · | · |

#### `core/design/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-ui-designer` | `SKILL.md`, `agents/openai.yaml` | 792 | · | · |
| `encore-ux-researcher` | `SKILL.md`, `agents/openai.yaml` | 873 | · | · |

#### `core/discovery/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-archaeologist` | `SKILL.md`, `agents/openai.yaml`, `references/modules-schema.md` | 1.252 | · | · |
| `encore-cartographer` | `SKILL.md`, `agents/openai.yaml` | 794 | · | · |
| `encore-detective` | `SKILL.md`, `agents/openai.yaml` | 883 | · | · |
| `encore-optimizer` | `SKILL.md`, `agents/openai.yaml` | 757 | · | · |
| `encore-reviewer` | `SKILL.md`, `agents/openai.yaml`, `references/confidence-report-template.md`, `references/confidence-rules.md`, `references/questions-template.md` | 3.497 | · | · |
| `encore-scout` | `SKILL.md`, `agents/openai.yaml`, `references/surface-schema.md` | 1.473 | · | · |
| `encore-writer` | `SKILL.md`, `agents/openai.yaml`, `references/design-template.md`, `references/requirements-template.md`, `references/tasks-template.md` | 1.975 | · | · |

#### `core/ideation/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-inventor` | `SKILL.md`, `agents/openai.yaml` | 1.053 | · | · |

#### `core/preflight/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-strategist` | `SKILL.md`, `agents/openai.yaml` | 2.453 | · | · |

#### `core/security/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-sereno` | `SKILL.md`, `agents/openai.yaml` | 1.019 | · | · |

#### `core/shared/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-agents-help` | `SKILL.md`, `agents/openai.yaml` | 3.285 | · | · |
| `encore-design-system` | `SKILL.md`, `agents/openai.yaml` | 1.358 | · | · |
| `encore-extract-soul` | `SKILL.md`, `agents/openai.yaml` | 2.738 | · | · |
| `encore-visor` | `SKILL.md`, `agents/openai.yaml` | 1.633 | · | · |

#### `extended/bugs/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-debugger-debate` | `SKILL.md`, `agents/openai.yaml`, `references/debate-protocol.md` | 2.299 | · | · |
| `encore-debugger-fix` | `SKILL.md`, `agents/openai.yaml` | 3.280 | · | · |
| `encore-debugger-graph` | `SKILL.md`, `agents/openai.yaml` | 1.606 | · | · |
| `encore-debugger` | `SKILL.md`, `agents/openai.yaml`, `references/bug-schema.md`, `references/bugs-readme-template.md` | 4.518 | · | · |
| `encore-depth-inspection` | `SKILL.md`, `agents/openai.yaml` | 1.544 | · | · |

#### `extended/docs/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-arquitectura-3d` | `SKILL.md`, `agents/openai.yaml`, `references/ARCH_TOUR.md`, `references/CALL_GRAPH_3D.md`, `references/CODE_CITY.md`, `references/DEPENDENCY_GRAPH_3D.md`, `references/ERRORS.md`, `references/LAYER_STACK.md`, `references/THREE_PATTERNS.md` | 8.331 | · | · |
| `encore-docs-analyst` | `SKILL.md`, `agents/openai.yaml` | 1.472 | · | · |
| `encore-docs-mapper` | `SKILL.md`, `agents/openai.yaml`, `references/extraction-policy.md` | 1.967 | · | · |
| `encore-docs-publisher` | `SKILL.md`, `agents/openai.yaml`, `references/chasis.md` | 3.800 | `references/auxiliary_sources.yaml`, `references/vendor-pins.yaml` | · |
| `encore-docs-storyteller` | `SKILL.md`, `agents/openai.yaml` | 1.781 | · | · |
| `encore-docs` | `SKILL.md`, `agents/openai.yaml` | 2.774 | `references/config-schema.json`, `references/expected_sources.yaml` | · |
| `encore-especialista-d3` | `SKILL.md`, `agents/openai.yaml`, `references/api-core.md`, `references/interactividad.md`, `references/layouts-complejos.md` | 1.044 | · | · |
| `encore-highcharts-visualizer` | `SKILL.md`, `agents/openai.yaml`, `references/CHART_CATALOG.md`, `references/ERRORS.md`, `references/HIGHCHARTS_PATTERNS.md` | 4.032 | · | `scripts/analyze_data.py`, `scripts/parse_data.py`, `scripts/sample_data.py` |
| `encore-image-prompt-json` | `SKILL.md`, `agents/openai.yaml`, `references/Examples.md` | 2.382 | · | · |
| `encore-sello-generativo` | `SKILL.md`, `agents/openai.yaml`, `references/ERRORS.md`, `references/GENERATIVE_PATTERNS.md`, `references/PALETTE_BY_STYLE.md` | 4.791 | · | · |

#### `extended/forward/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-add` | `SKILL.md`, `agents/openai.yaml` | 1.783 | · | · |
| `encore-audit` | `SKILL.md`, `agents/openai.yaml` | 1.226 | · | · |
| `encore-clarify` | `SKILL.md`, `agents/openai.yaml` | 1.184 | · | · |
| `encore-code-express` | `SKILL.md`, `agents/openai.yaml` | 2.963 | · | · |
| `encore-coding` | `SKILL.md`, `agents/openai.yaml` | 2.419 | · | · |
| `encore-forward-autonomous` | `SKILL.md`, `agents/openai.yaml` | 3.521 | · | · |
| `encore-forward-resume` | `SKILL.md`, `agents/openai.yaml` | 1.549 | · | · |
| `encore-forward` | `SKILL.md`, `agents/openai.yaml` | 3.326 | · | · |
| `encore-plan` | `SKILL.md`, `agents/openai.yaml` | 1.221 | · | · |
| `encore-principles` | `SKILL.md`, `agents/openai.yaml` | 1.125 | · | · |
| `encore-requirements-quality` | `SKILL.md`, `agents/openai.yaml` | 1.170 | · | · |
| `encore-requirements` | `SKILL.md`, `agents/openai.yaml` | 2.424 | · | · |
| `encore-sync` | `SKILL.md`, `agents/openai.yaml` | 1.474 | · | · |
| `encore-to-do` | `SKILL.md`, `agents/openai.yaml` | 1.173 | · | · |

#### `extended/ideation/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-arbiter` | `SKILL.md`, `agents/openai.yaml` | 1.545 | · | · |
| `encore-brainstorm` | `SKILL.md`, `agents/openai.yaml` | 1.515 | · | · |
| `encore-challenger` | `SKILL.md`, `agents/openai.yaml` | 1.344 | · | · |
| `encore-explorer` | `SKILL.md`, `agents/openai.yaml` | 1.275 | · | · |
| `encore-framer` | `SKILL.md`, `agents/openai.yaml` | 1.371 | · | · |
| `encore-pre-spec` | `SKILL.md`, `agents/openai.yaml` | 1.425 | · | · |

#### `extended/migration/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-curator` | `SKILL.md`, `agents/openai.yaml`, `references/decision-rubric.md`, `references/templates/discard_log.md`, `references/templates/target_business_rules.md` | 2.465 | · | · |
| `encore-inspector` | `SKILL.md`, `agents/openai.yaml`, `references/parity-coverage-matrix.md`, `references/templates/parity_specs.md`, `references/templates/parity_test.feature` | 2.882 | · | · |
| `encore-migrate` | `SKILL.md`, `agents/openai.yaml`, `references/auto-defaults.md`, `references/handoff-checklist.md`, `references/templates/ambiguity_log.md`, `references/templates/handoff.md`, `references/templates/migration_brief.md`, `references/templates/pending_decisions.md` | 6.226 | `references/expected_legacy_artifacts.yaml` | `references/state.json` |
| `encore-migration-designer` | `SKILL.md`, `agents/openai.yaml`, `references/paradigm-checklist.md`, `references/templates/data_migration_plan.md`, `references/templates/target_architecture.md`, `references/templates/target_data_model.md`, `references/templates/target_domain_model.md`, `references/templates/topology_decision.md` | 4.516 | · | · |
| `encore-migration-strategist` | `SKILL.md`, `agents/openai.yaml`, `references/migration-strategies.md`, `references/templates/cutover_plan.md`, `references/templates/migration_strategy.md`, `references/templates/risk_register.md` | 2.190 | · | · |
| `encore-paradigm-advisor` | `SKILL.md`, `agents/openai.yaml`, `references/paradigm-catalog.md`, `references/templates/paradigm_decision.md` | 3.221 | · | · |
| `encore-reconstructor` | `SKILL.md`, `agents/openai.yaml`, `references/reconstruction-plan-migration-template.md`, `references/reconstruction-plan-template.md` | 4.281 | · | · |
| `encore-screen-translator` | `SKILL.md`, `agents/openai.yaml`, `references/adapter-pairs.md`, `references/platform-detection.md`, `references/templates/screen_deviation_log.md`, `references/templates/screen_modernization_decision.md`, `references/templates/target_screens.md` | 7.089 | `references/templates/golden_manifest.yaml`, `references/templates/inventory.schema.json` | · |

#### `extended/newproject/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-drafter` | `SKILL.md`, `agents/openai.yaml` | 1.471 | · | · |
| `encore-greenfield` | `SKILL.md`, `agents/openai.yaml` | 4.052 | · | · |
| `encore-ideator` | `SKILL.md`, `agents/openai.yaml` | 1.605 | · | · |
| `encore-persona-researcher` | `SKILL.md`, `agents/openai.yaml` | 1.356 | · | · |
| `encore-spec-sdd` | `SKILL.md`, `agents/openai.yaml`, `assets/spec_examples.md`, `references/evaluation_rubric.md`, `references/sdd_guide.md`, `references/spec_template.md` | 6.285 | · | `scripts/spec_scorer.py` |

#### `extended/pricing/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-pricing-advisor` | `SKILL.md`, `agents/openai.yaml`, `references/advisor-template.md`, `references/sale-models.md` | 6.141 | `references/advisor-schema.json` | · |
| `encore-pricing-estimate` | `SKILL.md`, `agents/openai.yaml`, `references/effort-formula.md`, `references/estimate-template.md`, `references/example-estimate.md`, `references/market-benchmarks.md`, `references/value-formula.md` | 5.811 | `references/estimate-schema.json`, `references/example-estimate.json` | · |
| `encore-pricing-product` | `SKILL.md`, `agents/openai.yaml`, `references/breakeven-formula.md`, `references/product-template.md`, `references/store-commissions.md` | 6.461 | `references/product-schema.json` | · |
| `encore-pricing-profile` | `SKILL.md`, `agents/openai.yaml`, `references/example-profile.md`, `references/tax-regimes.md` | 4.783 | `references/example-profile.json`, `references/profile-schema.json` | · |
| `encore-pricing-research` | `SKILL.md`, `agents/openai.yaml`, `references/research-policy.md` | 6.111 | `references/research-schema.json` | · |
| `encore-pricing-size` | `SKILL.md`, `agents/openai.yaml`, `references/sizing-formula.md` | 2.259 | `references/example-size.json`, `references/size-schema.json` | · |
| `encore-pricing` | `SKILL.md`, `agents/openai.yaml` | 2.996 | · | · |

#### `extended/quality/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-decouple` | `SKILL.md`, `agents/openai.yaml` | 1.340 | · | · |
| `encore-modularize` | `SKILL.md`, `agents/openai.yaml` | 1.353 | · | · |
| `encore-performance` | `SKILL.md`, `agents/openai.yaml` | 1.380 | · | · |
| `encore-prune` | `SKILL.md`, `agents/openai.yaml` | 1.464 | · | · |
| `encore-refactor` | `SKILL.md`, `agents/openai.yaml`, `references/opportunity-schema.md`, `references/refactor-readme-template.md` | 2.975 | · | · |
| `encore-restructure` | `SKILL.md`, `agents/openai.yaml` | 1.454 | · | · |
| `encore-simplify` | `SKILL.md`, `agents/openai.yaml` | 1.442 | · | · |
| `encore-standardize` | `SKILL.md`, `agents/openai.yaml` | 1.321 | · | · |

#### `extended/translators/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `encore-n8n` | `SKILL.md`, `agents/openai.yaml`, `references/node-catalog.md` | 4.245 | · | · |

#### `vendored/frontend/`

| Agente | Se traduce entero | Palabras | Se traduce en parte | Igual en los tres |
|---|---|---:|---|---|
| `frontend-design` | `ENCORELAB-NOTICE.md`, `SKILL.md` | 1.786 | · | `LICENSE.txt` |
| `impeccable` | `ENCORELAB-NOTICE.md`, `SKILL.md`, `agents/impeccable_asset_producer.toml`, `agents/impeccable_documenter.toml`, `agents/impeccable_finish_reviewer.toml`, `agents/impeccable_manual_edit_applier.toml`, `agents/openai.yaml`, `reference/`: 41 archivos (adapt, adapt.native, android, animate, audit, audit.native, bolder, clarify, colorize, component-review, craft-floor, craft, critique, delight, distill, doctor, document, extract, generate, harden, hooks, init, ios, layout, live-setup, live, mode-operate, mode-persuade, mode-read, new-work, onboard, operate, optimize, overdrive, polish, quieter, region-map, routing, shape, typeset, visualize), `reference/degraded/asset-producer.md`, `reference/degraded/documenter.md`, `reference/degraded/finish-reviewer.md`, `reference/degraded/manual-edit-applier.md` | 86.154 | `scripts/command-metadata.json` | `LICENSE`, `NOTICE.md`, `reversa-bundle.json`, `scripts/VERSION`, `scripts/impeccable`, `scripts/impeccable.cmd`, `scripts/live-browser-dom.js`, `scripts/live-browser-ignores.js`, `scripts/live-browser-session.js`, `scripts/live-browser.js`, `scripts/modern-screenshot.umd.js`, `scripts/data/font-index-failures.json`, `scripts/data/font-index.json` |

## 5. Plantillas

**Dentro de las skills** hay 35 archivos de plantilla: ya están contados en la sección 4 (carpetas `templates/` y archivos `*-template.md`).

**Dentro del código** hay seis textos largos que funcionan como plantilla. Están contados en la sección 2.

| Plantilla | Dónde está hoy | Para qué |
|---|---|---|
| Bloque de reglas de `CLAUDE.md` y `AGENTS.md` | `encorelab/agents/installer.py:585-681` | Le dice al asistente cómo trabajar en el proyecto |
| Instrucciones de Los Fiscales | `encorelab/review.py:58, 76, 305` | Lo que recibe el segundo modelo |
| Tareas de construcción | `encorelab/odd.py:31-60` | El formato de `build/tasks/*.md` |
| Lectura del plugin | `encorelab/export.py:186` | `README` del plugin exportado |
| Skill para claude.ai | `encorelab/export.py:215` | La edición de un solo archivo |
| Pedido al administrador de la base de datos | `encorelab/db.py:416` | Texto para copiar y enviar |

## 6. Documentos

| Archivo | Palabras | Qué se hace |
|---|---:|---|
| `README.md` | 3.949 | Pasa a inglés; el español queda en `README.es.md` y se crea `README.pt.md` |
| `docs/AGENTES.md` | 18.213 | Traducir (96 fichas) |
| `docs/MANUAL.md` | 6.200 | Traducir |
| `docs/INSTALACION.md` | 4.330 | Traducir |
| `docs/RUTAS.md` | 4.286 | Traducir |
| `docs/EN-4-PASOS.md` | 2.891 | Traducir |
| `docs/METODO-ENCORE.md` | 718 | Traducir |
| `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md` | 741 | Los tres idiomas en el mismo archivo. El último cambia de contenido: hoy dice que dos agentes están «traducidos al español», y eso no vale para la edición inglesa |
| `.github/ISSUE_TEMPLATE/*.yml`, `.github/pull_request_template.md` | 155 | Los tres idiomas en el mismo archivo |
| `examples/js-a-python/README.md` | 652 | Traducir |
| `examples/gilded-rose-e2e/RESULTADOS.md` | 884 | Traducir. El `README.md` de esa carpeta es el original de la kata, en inglés, y no se toca |
| `examples/js-a-python/run_example.sh` | unas 350, en 27 textos | La demo que recomienda el `README`: habla en el idioma de `ENCORELAB_LANG` |
| `pyproject.toml` | la descripción | En inglés, como el `README` principal. Es la frase bajo el nombre en PyPI. Cambian también el idioma declarado y los enlaces a las guías |
| `CITATION.cff` | título y mensaje | En inglés |
| `docs/assets/banner.svg` y `banner.png` | 3 líneas | Una imagen por idioma |
| `CHANGELOG.md` | 5.464 | La historia queda en español; desde esta versión, cada entrada trae los tres idiomas |
| `docs/EncoreLab-presentacion.pdf` | 3.687, en 29 páginas | Queda en español (ver `PLAN.md`, sección 13) |
| `docs/assets/social-preview.png` | 3 líneas | La imagen que sale al compartir el enlace del repositorio. GitHub admite una sola: pasa a inglés, y la sube la persona en los ajustes |
| `docs/assets/terminal.*`, `logo.*` | · | No cambian: la primera no se usa en ningún documento y el logo no lleva texto |

Dentro de las guías hay 62 enlaces a títulos en español, que cambian al traducir el título, y 185 a nombres de agente, que no cambian.

## 7. Lo que NO se traduce

Queda idéntico en los tres idiomas. Son claves: el programa o los agentes las comparan letra por letra.

| Grupo | Valores |
|---|---|
| Nombres de agentes y comandos | Los 96 (`encore-scout`, `encore-dba`…), `/encorelab`, `/encoreforge` y los demás comandos con `/` |
| Comandos y opciones del programa | `encorelab medida`, `rutas`, `decide`, `--impact`, `--si`, `--entonces`, y todos los demás |
| Rutas | `nuevo`, `mejora`, `forge`, `evoluciona`, `rebuild`, `shift`, `medida` |
| Modos | `paso`, `etapa`, `piloto`; en la ruta a la medida, `por-etapas` y `seguidas` |
| Fases | `init`, `preflight`, `ideacion`, `reconocimiento`, `excavacion`, `interpretacion`, `datos`, `generacion`, `revision`, `ronda`, `arquitectura`, `datos-objetivo`, `diseno`, `construccion`, `control`, `entrega`, `concluido` |
| Etapas, como clave guardada | `Preflight`, `Idea`, `Forja`, `Giro`, `Oficio`, `Obra` (el nombre que se muestra sí se traduce) |
| Niveles | `ligero`, `completo`, `detallado`, `esencial` |
| Confianza | `confirmed`, `inferred`, `gap`; en los comandos, también `firme`, `ojimetro`, `cacho` |
| Decisiones | `pendiente`, `confirmada`, `cambiada`; impacto `alto`, `medio`, `bajo` |
| Hipótesis | `abierta`, `confirmada`, `refutada`, `inconclusa`, `descartada` |
| Severidades | `critica`, `alta`, `media`, `baja` |
| Datos | Acciones `migrar`, `transformar`, `fusionar`, `dividir`, `descartar`; familias `relacional`, `documental`, `clave-valor`, `busqueda`, `vectorial`, `analitica`, `grafos` |
| Ruta a la medida | Preguntas, valores, estados, pasos, necesidades y tipos de resultado (`objetivo`, `si`, `en-parte`, `en-curso`, `base-de-datos`, `informe`…) |
| Campos de las tareas de construcción | `claims`, `acepta`, `evidencia`, `commit`, `riesgo`, `hipotesis` |
| Encabezados que leen las compuertas | `state: applied`, `green_after: true`, `status: resolved`, `resolution_kind: fixed`, `verb:` |
| Avance que anotan los agentes | `progress=`, `context=`, `order=`, `modules_pending=`, `modules_done=` |
| Archivos y carpetas del proyecto | `esencia.md`, `bitacora.md`, `decisiones-piloto.md`, `questions.md`, `datos/esquema.md`, `seguridad/legado.md`, `ideacion/vuelta-NN.md`, `_encore_sdd/`, `_encore_next/`, `_encore_bugs/`, `_encore_refactor/`, `_encore_docs/` y los demás |
| Archivos de documentación | `MANUAL.md`, `RUTAS.md`, `EN-4-PASOS.md`, `INSTALACION.md`, `AGENTES.md`, `METODO-ENCORE.md`: mismo nombre en cada idioma |
| Marcas ocultas y símbolos | `<!-- encorelab:… -->`, `<!-- NAV_LINKS -->`, `<<<` `>>>`, 🟢 🟡 🔴 ⛔ ✓ ✗ ⚠ ○, `[x]`, `[DUDA]`, `[INDEFINIDO]` |
| Números de registro | `C-`, `D-`, `H-`, `T-`, `S-`, `P-`, `RF-`, `RNF-`, `BUG-`, `OPP-`, `CHG-` y los demás |
| Acuerdos entre agentes | `regla-alterada`, `regla-nueva`, `componente-nuevo`, `coding-en-progreso`; claves de precios (`guidance_es`, `name_es`…); páginas del minisitio (`arquitetura.html`, `modulos.html`…) |
| Huellas guardadas | «en questions.md decía: » (`decisions.py:627`), «respuesta de la persona a D-…» (`decisions.py:875`), «ya permite» (`assisted.py:673`) |
| Variables de entorno | `ENCORELAB_VERSION`, `ENCORELAB_INSTALLER`, `ENCORELAB_SOURCE`, `ENCORELAB_NO_SETUP`, `ENCORELAB_DRY_RUN`, `ENCORELAB_ALLOW_ROOT`, y la nueva `ENCORELAB_LANG` |
| Marca | EncoreLab, encore |

Los huecos de los ejemplos (`<archivo>`, `<módulo>`, `ruta:línea`) no son claves: se traducen, con la lista fija del glosario.

Archivos completos que tampoco cambian: `LICENSE`, `LICENSE.txt` y `NOTICE.md`, los programas de la interfaz en vivo de `impeccable` (esa interfaz ya está en inglés), los registros de corridas reales en `examples/` (llevan evidencia por línea) y `archive/`.

## 8. Donde el programa vuelve a leer su propio texto

EncoreLab no solo escribe en español: también **lee** español. Lee lo que contesta la persona, lo que escriben los agentes y lo que él mismo guardó antes. Si se traduce un lado y no el otro, algo deja de calzar, y casi nunca con un error a la vista.

La columna «Remedio» usa las reglas de la sección 6 de `PLAN.md`:

- **R1**: se escribe en un idioma y se leen los tres.
- **R2**: es una clave, no se traduce.
- **R3**: se guarda un código o un dato, no la frase.
- **R4**: una tabla de palabras por idioma.
- **R5**: la cita y el mensaje salen del mismo idioma, y una prueba lo revisa.
- **R6**: frase entera por caso, sin armar por pedazos.

«Comprobado» quiere decir que se ejecutó y se vio la falla. Lo demás sale de leer el código.

**Las secciones 8.1, 8.2, 8.3 y 8.5 quedaron resueltas en el paso 1.2**, cada punto con su prueba
(`tests/test_lectura18_*.py`). De la 8.4 se resolvió lo que el código compara; las citas dentro de las skills se
revisan al traducirlas. La 8.6 es del paso 1.5 y la 8.7, de la segunda entrega. Los números de línea son los de la
1.7.0. Lo que apareció de paso y lo que queda anotado está en `PROGRESO.md`.

### 8.1 Lo que contesta la persona

| Dónde | Qué lee | Qué pasa si se traduce sin cuidado | Remedio |
|---|---|---|---|
| `decisions.py:255-261`, escrito en `937-1024` | «Tu respuesta», «Detalle» y los demás rótulos de `decisiones-piloto.md` | Comprobado: no lee la respuesta, vuelve a escribir el archivo y **la borra sin avisar** | R1 |
| `render/markdown.py:209-235`, escrito en `283-316` | «Respuesta», «Unidad», «bloqueante» en `questions.md` | Comprobado: lee 0 de 2 respuestas y el siguiente `render` las borra | R1 |
| `decisions.py:263-297`, `385-441` | Si la respuesta es sí, no, «no sé» o un cambio | Comprobado: «I don't know» y «não sei» se guardan **como si fueran la decisión**. 29 de 34 frases en inglés y 32 de 35 en portugués quedan mal | R1 |
| `decisions.py:299-300` | Si la pregunta se podía contestar con sí o no | Comprobado: «Which engine…?» no se reconoce como pregunta abierta | R1 |
| `decisions.py:380-395` | Comillas, apóstrofos y con qué empieza la respuesta | Comprobado: el apóstrofo curvo del teléfono no calza; «sim» y «não» tampoco | R1 |
| `setup_wizard.py:167-173` | `s`, `si`, `sí`, `y`, `yes` | Comprobado: «sim» se lee como **no** y cancela la instalación | R1 |
| `assisted.py:145-165`, `1563-1581` | Palabras del objetivo, para deducir qué necesita la persona | Comprobado: en inglés casi nada se deduce, y «bug bounty» se deduce mal. Cuesta una pregunta de más | R4 |
| `assisted.py:2274`, `4758-4759` | «no» o «nada» a «¿algo más?» | Comprobado: guarda «nothing» como si fuera un dato | R1 |
| `hypothesis.py:116-123` | El número de la meta | Comprobado, y ya pasa hoy: «1,000» y «1.000» se leen como 1, y «1.234,5» da un error de Python | Un punto o una coma seguidos de tres cifras justas, con una parte entera de 1 a 3 cifras que no sea 0, es ambiguo: no se guarda y se pide escribirlo sin separador de miles. «0,125» sigue valiendo. Si vienen los dos signos, el último es el decimal |

### 8.2 Lo que escriben los agentes

| Dónde | Qué lee | Qué pasa si se traduce sin cuidado | Remedio |
|---|---|---|---|
| `odd.py:26-27`, compuerta en `state/machine.py:418-424` | Los campos de cada tarea | Comprobado: con `accepts:` o `aceita:` la construcción no cierra nunca. Con `hipótese:` la hipótesis se pierde sin error | R2, y se aceptan sinónimos |
| `claims/model.py:12-28` | `--confidence` | Comprobado: `lacuna`, `firm` y `olhômetro` dan error | R2, y se aceptan sinónimos |
| `db.py:34-35`, `617-633` | Acciones y severidades de `mapeo.json` | La fase de datos no cierra | R2 |
| `review.py:305-352`, `security.py:28-29` | Severidad que devuelve el segundo modelo | Comprobado: «high» y «critical» bajan a «media» sin aviso. Ya pasa hoy con «critica» | R2, y se aceptan sinónimos. En `review.py`, «crítica» y «critical» cuentan como alta. Una palabra desconocida se avisa |
| `assisted.py:4844-4866`, `5056`, `5098-5104` | `state: applied`, `status: resolved` | Un `state: aplicado` deja la etapa sin cerrar | R2 |
| `assisted.py:4611-4620`, `4972-4976`, `5026` | `order=`, `modules_pending=` | La etapa no cierra | R2 |
| `assisted.py:382-483`, `5006-5040`; `state/machine.py:63-98` | Nombres de los archivos que piden las compuertas | Un `essence.md` no abre la compuerta | R2 |
| `assisted.py:5397-5764` | Los textos que el agente deja para la persona: busca nombres internos y arma el reemplazo con gramática española | Comprobado: «Run the un comando de EncoreLab command»; «Your encore-datos folder» pierde algo de la persona | R4 |
| `skills/extended/newproject/encore-spec-sdd/scripts/spec_scorer.py:82-246` | Títulos y palabras de una especificación, en español y portugués | Comprobado: la misma especificación saca 94 en español y 81 en inglés | R1 |
| `db.py:73-76` | Nombres de columnas sensibles, de dinero y de fecha | Comprobado, y ya pasa hoy: en un sistema brasileño no ve `cpf`, `senha` ni `telefone` | Ampliar para todos |
| Marcador `[DUDA]`, notas «fijado por piloto automático», códigos del equipo `forward` | Una skill escribe y otra cuenta | Una especificación con dudas se da por cerrada | R2 |

### 8.3 Lo que el programa guardó antes

| Dónde | Qué lee | Qué pasa si cambia el idioma | Remedio |
|---|---|---|---|
| `decisions.py:627, 875`; `render/markdown.py:247-261`; `cli.py:295` | Dos frases guardadas como huella | Comprobado: una respuesta ya aplicada vuelve a pedirse | R2 |
| `assisted.py:3159-3223` | El motivo por el que se detuvo la ruta | Comprobado: la persona ve el error técnico y los caminos equivocados | R3 |
| `assisted.py:3801-3802` | Una frase dentro del encargo de la etapa | Comprobado: queda un encargo con huecos | R3 |
| `assisted.py:4750` | «no hay permiso», dentro del encargo | Comprobado: el agente deja de recibir la orden de trabajar en una copia aparte | R3 |
| `assisted.py:656-663`, `1371`, `1402`, `3362-3363` | Avisos usados como clave | Comprobado: se pierde la indicación de cómo dar el permiso | R3 |
| `setup_wizard.py:82-83`; `memory.py:294-298` | Rótulos del brief guardados como clave en `setup.json` | Los cambios pendientes se pierden sin aviso | R2 al guardar |
| `setup_wizard.py:330-390` | La cabecera de `contexto.md`, letra por letra | Comprobado: cree que la persona editó el archivo y no lo actualiza | R1 |
| `setup_wizard.py:479`; `assisted.py:6142` | El rótulo «dañada» | No avisa que el archivo de la ruta está dañado | R3 |
| `hooks/check_policy.py:113-120`; `cards.py:302-491`; `routes.py:27-195`; `memory.py:519-524`; `cli.py:585, 1709` | Los nombres de las etapas | Las tarjetas salen vacías y las guardadas no se encuentran | R2, con nombre visible aparte |
| `cards.py:491` | El rótulo «Datos» | La fila sale repetida | R3 |
| `memory.py:89`, `.encorelab/cards.json`, `assisted-route.json` | Alias ya escritos | La misma pantalla mezcla «El Sapo» y «The Scout» | R3: el alias se saca del agente al mostrar |
| `assisted.py:71-72` | Marcas ocultas en `contexto.md` | El bloque queda duplicado | R2 |
| `assisted.py:4024, 4198` | Motivo de cierre escrito por el programa | Una frase en español dentro de una en inglés | R3 |

### 8.4 Frases que una skill le enseña a buscar al agente

| Dónde | Qué frases | Qué pasa si no calzan | Remedio |
|---|---|---|---|
| `assisted.py:2660-2667`, `2713-2844`, `3206-3248`, `4732-4776` con `commands/encorelab/SKILL.md:134-152` | `PARA TI`, `PEGA ESTO`, `OPCIONES`, `DESPUÉS`, `REGLA`, `ENCARGO`, `CIERRE`… | El agente no sabe qué mostrarle a la persona y qué guardarse | R5, con clave interna |
| `assisted.py` con `references/ruta-a-la-medida.md:15-41` | Unos 20 títulos de paso y sus frases | El agente improvisa el paso | R5 |
| `memory.py:373, 376, 393, 514`; `cli.py:250, 1675, 1831`; `state/machine.py:108`; `agents/installer.py:596-623` con 8 skills | «Ruta: a la medida», «Ahora: …», «Vuelta N de la idea», «falta la firma»… | El agente abre el ciclo completo encima de una ruta en curso, o no retoma | R5 |
| `cli.py:449, 942, 1562, 1581`; `db.py:606`; `setup_wizard.py:58, 601` con 7 skills | Rótulos sueltos: «por aplicar», «✓ parcial», «Tu respuesta» | El agente busca una línea que ya no se llama así | R5 |
| `assisted.py:414-482, 4714-4766` con las skills de El Sereno y El Bodeguero | Modos y secciones de otra skill | El agente no encuentra el modo | R2 los modos, R5 las secciones |
| 68 skills con el «Contrato EncoreLab» | La palabra «CONTINUAR», 267 veces | El agente se detiene en piloto automático | R5 |
| Citas de sección entre skills | 73 citas `§ *Título*` y unas 90 «ver *Título*» | Una referencia que no lleva a nada | R5 |

Hoy calzan en español 304 citas entre comillas de las skills con textos del programa.

### 8.5 Frases armadas con reglas del español

| Dónde | Qué hace | Remedio |
|---|---|---|
| `assisted.py:3967-3981` y 10 uniones a mano | «y» pasa a «e» según el sonido de lo que sigue | R4 |
| `assisted.py:2496-2615, 2847-2959, 4406-4412, 6038-6191` | Une alias, verbo y «después»; elige «sácala» o «sácalo» | R6 |
| `state/machine.py:112` con `db.py:522`; `cli.py:1492, 1518` | Corta el nombre del modo por posición o en los dos puntos | R6: nombre corto en su propio texto |
| `cards.py:552`; `state/machine.py:336-338`; `cli.py:1644` | Arma el plural o los signos «¿?» reemplazando palabras | R6 |
| `cards.py:83-103`; `routes.py:220-275`; `assisted.py:4327`; `telemetry.py:177` | Columnas de ancho fijo y números con coma o punto | R4 los números; el ancho se calcula |
| `assisted.py:5936` | Dónde termina una oración | Sumar las letras del portugués |

### 8.6 Instalación y actualización

| Dónde | Qué pasa | Remedio |
|---|---|---|
| `agents/installer.py:273-290, 1064-1086` | Comprobado: si el cambio de idioma se corta a la mitad, volver atrás conserva 60 carpetas como si fueran de la persona | El idioma se guarda primero; una carpeta igual a la del paquete en cualquier idioma es de EncoreLab |
| `global_setup.py:361-364, 485-497` | Comprobado: cada actualización borra cualquier campo extra de `global.json` | El idioma va en su propio archivo, `~/.encorelab/lang`, que se suma a `USER_LEVEL` (`agents/installer.py:84`) |
| `cli.py:2281-2284` con `global_setup.py:485-497` | Antes de casi cada comando se renuevan solos los comandos del computador, con las skills que use ese comando | Usa siempre el idioma del computador, y renueva si cambió la versión o el idioma |
| `global_setup.py:30-35, 525-544` | En Claude Code gana el comando del computador sobre el del proyecto: con idiomas distintos, el agente lee instrucciones en uno y mensajes en otro | Un primer paso en las tres puertas que carga la del proyecto |
| `hooks/check_policy.py:70-120`, copiado suelto al proyecto | Si pide los textos al paquete, deja de bloquear | Lleva sus textos adentro, en los tres idiomas |
| `cli.py:2209-2247` | Una opción `--lang` general desordena los comandos de la ruta a la medida | `--lang` solo en `setup`, `init` y `export` |
| `agents/registry.py:203-232` | Tres idiomas en la misma carpeta dan 96 «nombre duplicado» por cada idioma extra | Una raíz por idioma |
| `agents/registry.py:203-204` con `agents/installer.py:791-829` | Comprobado, y ya pasa hoy: con una carpeta de skills que no existe, `update` entiende que todos los agentes se retiraron y los borra del proyecto, sin error | Un catálogo vacío, o sin las tres puertas de entrada, detiene `install` y `update` sin tocar nada |
| `agents/registry.py:279` | La revisión de descripciones solo conoce español y portugués | Sumar inglés |
| `cli.py:601-629`; `export.py:26, 147, 262-280`; `setup_wizard.py:636` | Leen siempre la carpeta de skills en español | Una sola función que da la carpeta del idioma pedido |
| `cli.py:58`, usado en `1763`, `1765`, `1780`, `1788`, `2009`, `2098`, `2145`, `2159`, `2174` y `2283` | La carpeta de skills y la ayuda se fijan antes de leer lo que escribió la persona | `main` decide el idioma antes de armar los comandos; `--agents-root` queda vacío y se resuelve después. `cli.AGENTS_ROOT` se conserva, porque las pruebas lo usan |
| `export.py:146-168` | El programa que viaja en lo exportado decide su idioma por su cuenta: skills en portugués y mensajes en español | Lo exportado lleva un solo idioma y lo deja anotado |
| `agents/installer.py:1117-1119` | Un proyecto de una versión más nueva no se actualiza, pero el idioma ya quedaría guardado | Comprobarlo antes de guardar |
| `setup_wizard.py:234-248, 666` | Comprobado: con el estado dañado, `init --force` pierde el idioma | Recuperarlo del registro de lo instalado; `doctor` avisa si los dos no coinciden |
| `setup_wizard.py:571` | Propone «Chile» como país | Chile en español, Brasil en portugués y vacío en inglés |
| `.gitattributes:3`, `CONTRIBUTING.md:27`, `THIRD_PARTY_NOTICES.md:7-9` | Nombran la ruta `encorelab/skills/`, que se mueve | Se corrigen en el mismo paso |
| `export.py:60-115, 215-252`; `cli.py:2060` | Plantillas con llaves dobles, solo letras sin tilde o `%%` | Probar la exportación y la ayuda en los tres idiomas |
| `setup_wizard.py:666` | Comprobado, y ya pasa hoy: `init --yes --chat-language pt` deja «es» sin avisar | Llenar los dos campos desde el idioma elegido |
| `pyproject.toml:54-55` | Los archivos nuevos no entrarían al paquete, y las pruebas no lo notan | Declararlos y revisar el paquete en CI |
| `.github/workflows/verify.yml:11-16, 108-214` | CI busca frases en español del instalador; los nombres de los chequeos obligatorios no pueden cambiar | Fijar el idioma en esos pasos; los idiomas nuevos van en un trabajo aparte |

### 8.7 Pruebas y documentos

| Dónde | Qué pasa | Remedio |
|---|---|---|
| `tests/test_medida17_docs.py:57-60` | Comprobado: 5 pruebas fallan con solo agregar una versión nueva al `CHANGELOG` | Que pidan la entrada 1.7.0 por su número. Va primero |
| Tres archivos de prueba que simulan a la persona | Comprobado: en otro idioma repiten la pregunta sin fin hasta agotar la memoria | Un identificador por pregunta y un tope |
| 99 constantes de texto usadas 469 veces en las pruebas | Fallan cientos de pruebas si desaparecen | Conservar los nombres |
| `MODE_NAME` en `hypothesis.py:45` y `db.py:25`; `LABEL_ES` en `render/markdown.py:20`; `PHASES` en `state/__init__.py:7`; `ROUTE_TEXT` en `setup_wizard.py:330`; 18 constantes de `assisted.py` armadas con otras | Comprobado: siguen en español después de cambiar de idioma, sin ningún error | Importar el módulo y no el nombre, no usar un texto como valor por defecto, y armar las derivadas junto con las demás. Una prueba con un idioma falso las revisa todas |
| `test_hook_parity.py:15`, `test_medida17.py:1656`, `test_routes_security_memory.py:134` | Al mover las skills y los textos siguen pasando, pero ya no comprueban nada | Apuntarlas a `locales/` en el mismo paso |
| `test_instaladores15.py:825-847` | Comprobado: falla si un instalador lleva una tilde o una variable nueva | Aceptar `ENCORELAB_LANG`; las tildes se imprimen por código |
| `test_medida17_docs.py`, `test_rutas16.py`, `test_nombres16.py` | Comprobado: 3 pruebas leen el `README.md` en español | Pasan a leer `README.es.md` |
| `docs/*.md` | Comprobado: moverlos a otra carpeta rompe 11 pruebas y los enlaces de la página 1.7.0 en PyPI, que no se puede editar | El español no se mueve |
| Las guías citan lo que muestra la pantalla | Una guía dice una cosa y el programa otra | R5: primero los mensajes, después las guías |

## 9. Fallas que ya existen hoy

Aparecieron al leer el código. No dependen de los idiomas, pero conviene corregirlas antes de copiarlas tres veces.
**Las doce quedaron corregidas en el paso 1.3**, cada una con su prueba (`tests/test_fallas18_*.py`). Los números de
línea son los de la 1.7.0. Lo que se encontró de paso y no se corrigió está en `PROGRESO.md`.

| Falla | Dónde |
|---|---|
| «Cuando se cancela un pedido, ¿se reembolsa?», con la decisión «no» y la respuesta «sí», se guarda como **confirmada** (comprobado) | `decisions.py:299-300` |
| «1.000» y «1,000» en una meta se leen como 1 (comprobado) | `hypothesis.py:116-123` |
| Con una carpeta de agentes que no existe, `update` borra los agentes del proyecto sin error (comprobado) | `agents/registry.py:203-204`, `agents/installer.py:791-829` |
| Una severidad «critica» del segundo modelo baja a «media» sin aviso (comprobado) | `review.py:343-347` |
| Una columna `valor_bruto` se marca como dato personal, porque contiene «rut» (comprobado) | `db.py:74` |
| `init --chat-language` y `--doc-language` se ignoran sin aviso (comprobado) | `setup_wizard.py:666` |
| La plantilla de pruebas de paridad usa «Funcionalidad», que un lector de Gherkin en español rechaza | `encore-inspector/references/templates/parity_test.feature:12` |
| Dos comandos citados que no existen: `/encore-documentation` y `/encore-chronicler` | `encore-arquitectura-3d`, `encore-sello-generativo`, `encore-docs`, `encore-docs-publisher` |
| `essencial` y `detalhado`, valores que el programa no acepta | `encore-n8n:208`, `encore-extract-soul:128, 189` |
| Restos de portugués en textos en español | `example-estimate.json`, `example-size.json`, `expected_legacy_artifacts.yaml`, `encore-debugger:172, 196` |
| El `README` dice «cuatro actos», `state/machine.py` dice «tres» y dos skills numeran distinto el mismo acto | `state/machine.py:3-7`, `encorecraft/SKILL.md:3`, `encorebuild/SKILL.md:3` |
| `questions-template.md` enseña un formato que el programa no lee | `encore-reviewer/references/questions-template.md` |
