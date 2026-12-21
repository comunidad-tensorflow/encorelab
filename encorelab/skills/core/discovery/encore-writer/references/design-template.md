# [Nombre de la unit], Diseño técnico

> Plantilla del archivo `design.md`. Se centra en el CÓMO se construye la unit, con base en el código legado leído.

## Interfaz
[Entradas, salidas, parámetros, tipos de datos]

Para endpoints HTTP:

| Método | Ruta | Entrada | Salida | Status codes |
|--------|------|---------|--------|--------------|
| GET | `/recurso/:id` | `id: string` | `Recurso` | 200, 404 |
| POST | `/recurso` | `RecursoCreate` | `Recurso` | 201, 400, 409 |

Para clases/funciones:

| Símbolo | Firma | Retorno | Observación |
|---------|-------|---------|-------------|
| `NombreDeLaClase.metodo` | `(arg1: T, arg2: U)` | `V` | [Detalle relevante] |

## Flujo principal
1. [Paso 1, con referencia al archivo legado cuando aplique]
2. [Paso 2]
3. [Paso N]

## Flujos alternativos
- **[Condición especial]:** [comportamiento]
- **[Caso de error]:** [comportamiento]

## Dependencias
- [Componente X], [motivo, cómo lo usa]
- [Servicio Y], [motivo, cómo lo usa]

## Decisiones de diseño identificadas

| Decisión | Evidencia en el código | Confianza |
|----------|------------------------|-----------|
| [ej.: persistencia vía Prisma con soft-delete] | `prisma/schema.prisma:42` | 🟢 |
| [ej.: caché en memoria con TTL de 5 min] | `cache/store.ts:18` | 🟡 |

## Estado interno
[Si la unit mantiene estado, describir qué campos, dónde se almacenan y cómo evolucionan]

## Observabilidad
[Logs, métricas y trazas que emite la unit, con referencia al código]

## Riesgos y lagunas
- 🔴 [Comportamiento que no fue posible inferir del código, requiere validación humana]
- 🟡 [Suposición que puede estar equivocada]
- 🟡 [En piloto automático: cada 🔴 resuelto por supuesto, con el supuesto adoptado y su decisión `D-00N`; el diseño se usa sin esperar la validación, que queda para la revisión final]
