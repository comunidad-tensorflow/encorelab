---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: screen_modernization_decision
producedBy: screen-translator
decidedBy: <human-id o null cuando mode=skipped>
decidedAt: <ISO-8601 o null cuando mode=skipped>
mode: literal | modernized | hybrid | skipped
sourcePlatform: <slug o null cuando mode=skipped>
targetPlatform: <slug o null cuando mode=skipped>
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

> Cuando `mode: skipped`, esta decisión **no pasó por un humano**: la emitió automáticamente el Screen Translator porque el legado no tiene UI. Solo se completan las secciones "Contexto" y "Decisión", con la razón de la omisión; las demás quedan como N/A. El Inspector lee `mode: skipped` en el front-matter y omite la paridad visual sin preguntar.


# Decisión de modernización de pantallas

> Decisión consciente sobre cómo traducir las pantallas del sistema legado: paridad observable byte a byte, rediseño idiomático para la plataforma destino, o una combinación pantalla por pantalla.
> Este artefacto es lectura obligatoria del propio Screen Translator (para generar `target_screens.md`), del Inspector (para construir parity tests adecuados al modo) y del agente de codificación.

## Contexto

- **Plataforma de origen detectada**: <slug> (ej.: `cobol-ansi-tui`, `delphi-vcl`, `asp-classic`, `android-xml`)
- **Confianza**: 🟢 FIRME | 🟡 AL OJÍMETRO | 🔴 CACHO | ⚠️ AMBIGUO
- **Plataforma destino**: <slug> (ej.: `go-cli`, `web-spa`, `flutter`, `tauri`)
- **Pantallas inventariadas**: <N>
- **Origen del inventario**: `_encore_sdd/screens/inventory.json` + `_encore_sdd/ui/inventory.md`
- **Adapter aplicado**: `<adapters/origen__destino>` (ver `references/adapter-pairs.md`)

## Modos evaluados

### Modo: literal
- **Definición**: paridad observable byte a byte o equivalente a nivel de píxel entre el legado y el nuevo.
- **Trade-offs**:
  - Costo de implementación: <alto | medio | bajo>
  - Fidelidad visual: <alta | media | baja>
  - Viabilidad de parity tests constructivos: <sí | parcial | no>
  - Aceptación esperada del usuario final: <alta | media | baja>
  - Deuda técnica futura: <alta | media | baja>
- **Recomendado**: <sí | no>
- **Justificación**: <texto corto>

### Modo: modernizado
- **Definición**: rediseño idiomático para la plataforma destino, preservando la información y el flujo, pero reexpresando la jerarquía y la interacción.
- **Trade-offs**:
  - Costo de implementación: <alto | medio | bajo>
  - Fidelidad visual: <alta | media | baja>
  - Viabilidad de parity tests constructivos: <sí | parcial | no>
  - Aceptación esperada del usuario final: <alta | media | baja>
  - Deuda técnica futura: <alta | media | baja>
- **Recomendado**: <sí | no>
- **Justificación**: <texto corto>

### Modo: híbrido
- **Definición**: parte de las pantallas en literal, parte en modernizado, con listas explícitas.
- **Trade-offs**:
  - Costo de implementación: <alto | medio | bajo>
  - Fidelidad visual mixta: <descripción>
  - Viabilidad de parity tests: <descripción por subconjunto>
  - Costo de mantener la separación: <alto | medio | bajo>
- **Recomendado**: <sí | no>
- **Justificación**: <texto corto>

## Decisión

- **Modo elegido**: <literal | modernizado | híbrido>
- **Justificación del humano**: <texto>
- **Alternativas descartadas**: <lista breve con la razón>
- **Decidido el**: <ISO-8601>
- **Decidido por**: <nombre o identificador>

### En modo híbrido, listas explícitas (obligatorias)

**Pantallas en modo literal**:
- <pantalla 1>
- <pantalla 2>

**Pantallas en modo modernizado**:
- <pantalla 3>
- <pantalla 4>

> Las listas vacías bloquean la Fase 2. El agente se niega a continuar.

## Implicaciones pendientes para la Fase 2

| Etapa | Implicación | Cómo cumplirla |
|---|---|---|
| Generación de `target_screens.md` | <implicación> | <acción esperada> |
| Captura de golden files | <implicación> | <acción esperada> |
| Tokens del design-system | <implicación> | <acción esperada> |
| Contenido textual | Preservar literal salvo aprobación explícita de revisión lingüística | <acción esperada> |

## Implicaciones para el Inspector

- **Estrategia de paridad**:
  - Modo literal → paridad observable byte a byte / equivalente a nivel de píxel, validada con golden files cuando el oráculo se ejecuta.
  - Modo modernizado → contrato semántico (eventos, transiciones, contenido textual, estados), sin comparación visual byte a byte.
  - Modo híbrido → estrategia mixta, declarada por pantalla en `parity_specs.md`.
- **Deviations conocidas a propagar**: ver `screen_deviation_log.md`.

## Notas

<Puntos adicionales que el codificador, el Inspector y el agente necesitan saber para cumplir la decisión. Incluye, por ejemplo, la aprobación explícita de revisión lingüística, la tolerancia a un renderizado aproximado, o la marca de pantallas que no admiten modernización por exigencia regulatoria.>
