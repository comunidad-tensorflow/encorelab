> Copia local del catálogo consultivo. Fuente canónica en `templates/migration/catalogs/migration_strategies.md`.

# Migration Strategies (copia local)

## Estrategias

### Strangler Fig
- **Cuándo aplica**: sistema en producción, no puede detenerse; necesidad de incrementalidad; posibilidad de enrutamiento (proxy / API gateway).
- **Costo**: medio. **Riesgo**: bajo. **Tiempo**: largo.
- **Apetito favorecido**: conservative, balanced.

### Big Bang
- **Cuándo aplica**: sistema pequeño; ventana tolerada; apetito transformacional; pocas integraciones vivas.
- **Costo**: bajo. **Riesgo**: alto. **Tiempo**: corto.
- **Apetito favorecido**: transformational (en sistemas pequeños).

### Parallel Run
- **Cuándo aplica**: lógica crítica (financiera / fiscal / regulatoria); necesita prueba de equivalencia por un período largo.
- **Costo**: alto. **Riesgo**: medio. **Tiempo**: medio.
- **Apetito favorecido**: balanced.

### Branch by Abstraction
- **Cuándo aplica**: migración interna (cambia el lenguaje o framework, el dominio se queda); apetito conservador.
- **Costo**: bajo. **Riesgo**: bajo. **Tiempo**: medio.
- **Apetito favorecido**: conservative.

## Reglas de recomendación

- apetito `conservative` → Branch by Abstraction + Strangler Fig.
- apetito `balanced` → Strangler Fig + Parallel Run.
- apetito `transformational` → Big Bang en sistemas pequeños; Strangler Fig con bordes profundos en los mayores.
- cambio grande de paradigma + apetito transformacional → recomendar Parallel Run para validar la paridad.
- sistema con integraciones regulatorias → nunca recomendar Big Bang.

## Pseudoprocedimiento

1. Filtrar las estrategias aplicables con base en el brief.
2. Puntuar las restantes por adherencia al apetito y a la brecha de paradigma.
3. Seleccionar 2 a 3 candidatas.
4. Marcar una como recomendada con justificación.
5. Para cada una de las otras, listar los contras como motivo de no recomendación.
