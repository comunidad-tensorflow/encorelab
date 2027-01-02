# Matriz de cobertura de paridad

Tabla de referencia para definir el conjunto mínimo de escenarios `.feature` por flujo, según la transición de paradigma.

## Cobertura por transición

| Transición | Escenarios mínimos por flujo |
|---|---|
| sin cambio | `@paridad` (entrada → salida esperada) |
| procedural → OO | `@paridad` + `@invariante` (invariante de aggregate validado) |
| procedural → event-driven | `@paridad` + `@idempotencia` + `@orden` + `@dlq` (comportamiento ante falla de cola) |
| OO clásico → OO con DI | `@paridad` + `@composicion` (sin dependencia de Active Record) |
| OO clásico → event-driven | `@paridad` + `@idempotencia` + `@orden` + `@saga` (compensación al fallar) |
| OO clásico → funcional | `@paridad` + `@inmutabilidad` + `@composicion` |
| OO con DI → event-driven | `@paridad` + `@idempotencia` + `@orden` |
| funcional → event-driven | `@paridad` + `@idempotencia` + `@orden` |
| cualquiera → actor model | `@paridad` + `@supervision` (recuperación tras una falla) |

## Tags convencionales

- `@paridad`: siempre presente; equivalencia principal.
- `@critico`: flujo crítico (regulatorio, financiero, datos sensibles).
- `@regulatorio`: cuando hay un requisito formal externo.
- `@idempotencia`: el reprocesamiento no duplica el efecto.
- `@orden`: se respeta el orden por clave.
- `@dlq`: comportamiento al llegar a la dead letter queue.
- `@saga`: compensación en una transacción distribuida.
- `@invariante`: invariante de aggregate validado.
- `@composicion`: comportamiento equivalente bajo composición funcional.
- `@inmutabilidad`: no hay mutación compartida.
- `@supervision`: el supervisor recupera al actor fallido.

## Criterios típicos de "paridad aceptada"

| Tipo de sistema | Métrica primaria |
|---|---|
| Web app sin regulación fuerte | divergencia funcional < 1% por 7 días |
| API pública | divergencia funcional < 0,1% por 30 días + cero divergencia en contratos públicos |
| Sistema fiscal / regulatorio | divergencia funcional < 0,01% por 60 días + cero divergencia en campos regulados |
| Sistema financiero | divergencia financiera por valor monetario < 0,001% + cero divergencia en totalizadores |
| Sistema interno de baja criticidad | divergencia funcional < 5% por 7 días |

## Reutilización de characterization_specs

Cuando `_encore_sdd/characterization_specs/` existe:

1. Para cada spec → derivar el `.feature` correspondiente, adaptando entradas/salidas al sistema nuevo.
2. Mantener el `spec-id` original en la trazabilidad.
3. Agregar escenarios extra según la tabla de *Cobertura por transición*.

Cuando no existe:

1. Inferir los flujos críticos a partir de `code-analysis.md` + `sequences/` + reglas `BR-MIGRAR` marcadas como críticas.
2. Documentar la brecha en `parity_specs.md § Reuso de characterization_specs del equipo de descubrimiento`.
