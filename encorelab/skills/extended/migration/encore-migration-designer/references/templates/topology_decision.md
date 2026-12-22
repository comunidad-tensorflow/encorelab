---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: topology_decision
producedBy: designer
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Topology Decision

> Decisión consciente sobre cómo organizar el sistema nuevo: preservar la topología del legado, adoptar una topología moderna o aplicar un híbrido.
> Este artefacto es lectura obligatoria del propio Designer (para descomponer bounded contexts) y del agente de codificación (para crear el árbol de carpetas).

## Topología del legado detectada
- **Patrón organizacional**: <package-by-layer | package-by-feature | feature-sliced | módulos por dominio | DDD con bounded contexts | monorepo | monolito sin fronteras claras | híbrido: ...>
- **Confianza**: 🟢 FIRME | 🟡 AL OJÍMETRO | 🔴 CACHO | ⚠️ AMBIGUO
- **Evidencias**:
  - <evidencia 1, con referencia a un artefacto de `_encore_sdd/` (architecture.md, inventory.md, dependencies.md)>
  - <evidencia 2>
- **Mapa del árbol legado** (resumido):
  ```
  <árbol corto con las carpetas/módulos principales>
  ```

## Diagnóstico estructural
- **Acoplamiento**: <alto | medio | bajo, con evidencia>
- **Cohesión por módulo**: <alta | media | baja, con evidencia>
- **Módulos huérfanos / muertos**: <lista, o "ninguno">
- **Capas redundantes**: <lista, o "ninguna">
- **Violaciones de frontera**: <lista, o "ninguna">
- **Mezcla de paradigmas/estilos**: <descripción, o "homogéneo">
- **Evaluación general**: <saludable | problemática | parcialmente problemática>

## Topología moderna propuesta
- **Patrón**: <hexagonal | vertical slices | feature-sliced | DDD con bounded contexts | package-by-feature | modularización por capability | monorepo con pnpm/turborepo | ...>
- **Justificación**: <por qué este patrón encaja con el stack objetivo, el dominio, el tamaño del equipo y la estrategia de migración elegida>
- **Ganancias concretas esperadas**:
  - <ganancia 1: ej. testabilidad aislada por feature>
  - <ganancia 2: ej. deploy independiente por bounded context>
  - <ganancia 3: ej. onboarding más rápido>
- **Costo / riesgo**:
  - <costo 1: ej. curva de aprendizaje del equipo>
  - <costo 2: ej. esfuerzo de reorganización>
- **Esbozo del árbol propuesto**:
  ```
  <árbol corto con carpetas/módulos en el patrón moderno>
  ```

## Opciones presentadas al usuario
1. **Preservar la topología legada** (conservador)
   - Consecuencias: mantiene el mapa mental del equipo actual; perpetúa eventuales deudas estructurales; reduce el riesgo de migración.
2. **Adoptar la topología moderna propuesta** (transformacional)
   - Consecuencias: rompe con la deuda estructural; exige aprendizaje; maximiza las ganancias del stack objetivo.
3. **Híbrido** (equilibrado)
   - Consecuencias: <describir qué bordes preservan el legado y cuáles adoptan lo moderno, con justificación por borde>

## Decisión del usuario
- **Elección**: <1 | 2 | 3>
- **Justificación del usuario**: <texto libre>
- **Decidido en**: <ISO-8601>

## Mapeo legado → nuevo
| Módulo / carpeta legada | Bounded context nuevo | Tipo | Observaciones |
|---|---|---|---|
| <legado A> | <nuevo X> | preservado | <obs> |
| <legado B + C> | <nuevo Y> | fusionado | <justificación> |
| <legado D> | <nuevo Y1, Y2> | dividido | <justificación> |
| (vacío) | <nuevo Z> | nuevo | <justificación> |
| <legado E> | (descartado) | eliminado | ver `discard_log.md` |

## Implicaciones pendientes para los próximos pasos del Designer
| Etapa del Designer | Implicación | Cómo respetarla |
|---|---|---|
| Bounded contexts | <implicación> | <acción esperada> |
| target_architecture | <implicación> | <acción esperada> |
| target_domain_model | <implicación> | <acción esperada> |
| target_data_model | <implicación> | <acción esperada> |

## Notas
<Cualquier punto adicional que el agente de codificación necesite saber para crear el árbol de carpetas y respetar la topología elegida.>
