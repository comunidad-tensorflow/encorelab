# Cambios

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
