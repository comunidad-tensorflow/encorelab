# Decisiones del piloto automático

> En piloto automático EncoreLab no pregunta: decide, lo deja escrito aquí y sigue.
> El criterio es siempre el mismo: la opción que mejor sirve al objetivo del brief. En seguridad, dinero y datos manda la opción conservadora.
> Objetivo del brief: aún sin objetivo. Fíjalo en el brief antes de decidir lo demás.
> Revisa cada una y confírmala o cámbiala:
> `encorelab decide review D-001 --ok` · `encorelab decide review D-001 --change "lo que corresponde" --note "por qué"`
> Varias a la vez: `encorelab decide review D-001 D-002 --ok` · todas las de bajo impacto: `encorelab decide review --ok --pending --impact bajo`
> Archivo generado por `encorelab decide`; la fuente es `.encorelab/decisions.json`.

**Por revisar: 2** · confirmadas: 0 · cambiadas: 0

| | ID | Fase | Agente | Lo que habría preguntado | Lo que decidió | Impacto | Estado |
|---|---|---|---|---|---|---|---|
| ○ | D-001 | init | encore-forge-architect | ¿Qué motor de base conviene? | PostgreSQL | alto | por revisar |
| ○ | D-002 | init | encorelab | ¿Se migra el historial completo? | Solo los últimos 2 años | medio | por revisar |

## Detalle

### D-001 · init · encore-forge-architect · impacto alto · por revisar

- **Lo que habría preguntado:** ¿Qué motor de base conviene?
- **Otras opciones que consideró:** MySQL
- **Decisión:** PostgreSQL
- **Por qué:** Es el que ya usa el equipo y sirve al objetivo de bajar costos

### D-002 · init · encorelab · impacto medio · por revisar

- **Lo que habría preguntado:** ¿Se migra el historial completo?
- **Decisión:** Solo los últimos 2 años
- **Por qué:** El resto no se consulta y encarece la migración
