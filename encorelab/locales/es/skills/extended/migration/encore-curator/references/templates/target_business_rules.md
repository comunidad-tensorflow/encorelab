---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: target_business_rules
producedBy: curator
hash: "sha256:<hash del cuerpo bajo el front-matter>"
---

# Target Business Rules

> Catálogo de las reglas de negocio del legado con la decisión de migración: MIGRAR, DESCARTAR o DECISIÓN HUMANA.
> Cada ítem rastrea hasta su origen en `_encore_sdd/` y respeta `paradigm_decision.md`.

## Resumen
- Total de reglas analizadas: <N>
- MIGRAR: <n>
- DESCARTAR: <n> (detalle en `discard_log.md`)
- DECISIÓN HUMANA: <n>

## Reglas MIGRAR

### BR-MIGRAR-001
- **Origen**: `_encore_sdd/<unit>/{requirements,design}.md` § <sección>
- **Confianza original**: 🟢 | 🟡 | 🔴 | ⚠️
- **Descripción**: <regla>
- **Justificación de migración**: <por qué se migra>
- **Compatibilidad con el paradigma destino**: <nota; ej: deberá expresarse como evento>

<repetir por regla>

## Reglas DESCARTAR (resumen)

| ID | Origen | Motivo breve | ¿Vínculo con el paradigma? |
|---|---|---|---|
| BR-DESCARTAR-001 | <ref> | <motivo> | sí/no |

> Detalle completo en `discard_log.md`.

## Reglas DECISIÓN HUMANA

### BR-HUMANA-001
- **Origen**: <ref>
- **Tipo de ambigüedad**: ⚠️ AMBIGUO | 🔴 CACHO | dependencia de un stakeholder
- **Descripción**: <regla>
- **Opciones**: <opciones claras>
- **Recomendación del Curator**: <opción sugerida y por qué>
- **Estado**: PENDIENTE | RESUELTA (elección + decisor + fecha)

<repetir por ítem>

## Notas
<Observaciones generales del Curator. Ítems que se consolidarán en `ambiguity_log.md`.>
