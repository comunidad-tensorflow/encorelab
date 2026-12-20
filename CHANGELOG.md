# Cambios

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
