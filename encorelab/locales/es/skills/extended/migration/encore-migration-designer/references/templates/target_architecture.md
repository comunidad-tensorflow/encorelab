---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: target_architecture
producedBy: designer
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Target Architecture

> Arquitectura objetivo del sistema nuevo, respetando el paradigma elegido en `paradigm_decision.md` y la estrategia confirmada en `migration_strategy.md`.

## Visión general
<Resumen en 3 a 6 líneas: qué es el sistema nuevo, qué paradigma sigue, qué bordes tiene con el legado durante la migración.>

## Diagrama (Mermaid)

```mermaid
flowchart LR
    %% Reemplazar por el diagrama real
    Cliente -->|HTTP| API
    API --> Servicio
    Servicio --> Base[(DB)]
    Servicio -.eventos.-> Cola[[Mensajería]]
```

## Componentes

| Componente | Tipo | Responsabilidad | Origen (legado / nuevo / fusionado) |
|---|---|---|---|
| <nombre> | API / Servicio / Worker / DB / Cola | <texto> | <ref al legado o "nuevo"> |

## Bounded contexts

### BC-01: <nombre>
- **Responsabilidad**: <texto>
- **Justificación de la agrupación / separación**: <por qué este contexto no se descompuso 1 a 1 a partir del legado>
- **Componentes internos**: <lista>
- **Eventos publicados** (si el paradigma es event-driven): <lista>
- **Eventos consumidos**: <lista>

<repetir por contexto>

## Decisiones arquitectónicas (ADR-style resumido)

### AD-01: <título>
- **Decisión**: <texto>
- **Alternativas descartadas**: <lista>
- **Justificación**: <texto, vinculando paradigma, estrategia y apetito>
- **Trazabilidad**: <referencia al legado o al discard_log>

## Respeto al paradigma elegido

> Sección obligatoria cuando hay cambio de paradigma. Demuestra que la arquitectura respeta la decisión de `paradigm_decision.md`.

- **Paradigma objetivo**: <del `paradigm_decision.md`>
- **Cómo la arquitectura respeta ese paradigma**:
  - <ej.: event-driven → eventos explícitos, schemas de mensajes, estrategia de consistencia eventual>
  - <ej.: OO con DI → interfaces, contenedor de inyección, bordes claros entre capas>
  - <ej.: funcional → tipos inmutables, composición, ausencia de side effects en el dominio>

## Respeto a la topología elegida

> Sección obligatoria. Demuestra que el árbol de carpetas y módulos materializa la opción de `topology_decision.md`.

- **Topología elegida**: <preservar | modernizar | híbrido, de `topology_decision.md`>
- **Cómo la arquitectura respeta esa topología**: <texto corto>
- **Esbozo final del árbol**:

```text
<carpetas y módulos del sistema nuevo>
```

## Bordes con el legado durante la migración
- <ej.: durante el Strangler Fig, la API nueva reenruta las llamadas del legado X hasta la fase Y>

## Notas
<Observaciones de diseño adicionales.>
