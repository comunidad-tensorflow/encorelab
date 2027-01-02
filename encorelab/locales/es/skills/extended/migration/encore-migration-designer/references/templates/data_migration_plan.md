---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: data_migration_plan
producedBy: designer
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Data Migration Plan

> Plan de migración de los datos del legado al sistema nuevo: mapeo, transformaciones, ETL, cutover de datos y validación.

## Resumen
- Volumen estimado: <filas / GB por entidad principal>
- Ventana de migración: <ver `cutover_plan.md`>
- Estrategia: backfill previo + delta + corte | bulk único | replicación continua

## Mapeo legado → nuevo

| Origen | Destino | Tipo | Notas |
|---|---|---|---|
| `<schema legado>.tb_pedidos` | `pedidos` | renombrado | normalización de tipos |
| `<schema legado>.tb_pedido_item` | `pedido_items` | renombrado | FK ajustada |
| `<schema legado>.usr_x` | `usuarios` (parcial) + `perfiles` | división | extrae datos de perfil |

## Transformaciones

### Transformación T-01: <nombre>
- **Aplica a**: <columna o tabla>
- **Regla**: <texto explícito>
- **Tratamiento de inválidos**: <descartar | rechazar | completar con default>
- **Origen de la regla**: <referencia a `target_business_rules.md` o `discard_log.md`>

<repetir por transformación>

## Estrategia de ETL

- **Herramienta**: <ej.: scripts SQL, dbt, Airbyte, custom>
- **Flujo**:
  1. <extracción>
  2. <transformación>
  3. <carga>
- **Idempotencia**: <cómo el ETL es seguro para la reejecución>
- **Throughput esperado**: <ej.: 50k filas/s>

## Backfill y delta

- **Backfill**: <fecha inicial, alcance, duración>
- **Captura de delta**:
  - **Mecanismo**: CDC | log mining | timestamps | replicación | trigger
  - **Latencia aceptable**: <segundos>
- **Reconciliación periódica**: <frecuencia, alcance>

## Cutover de datos

> Ver también `cutover_plan.md`. Aquí solo la parte específica de datos.

- **Ventana**: <ISO-8601>
- **Secuencia de corte**:
  1. <paso>
  2. <paso>
- **Verificación posterior al corte**:
  - **Conteos**: <qué tablas, tolerancia>
  - **Checksums**: <columnas críticas>

## Validación de calidad

| Métrica | Objetivo | Fuente de medición |
|---|---|---|
| Conteo por entidad | igual ± 0% | comparación directa |
| Suma de valores monetarios | igual ± 0,01% | conciliación financiera |
| Integridad referencial | 0 huérfanos | scripts de auditoría |

## Riesgos específicos de datos
- <RISK-XXX: ver `risk_register.md`>

## Notas
<Observaciones adicionales.>
