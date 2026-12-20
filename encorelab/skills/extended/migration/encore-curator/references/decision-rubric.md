# Decision Rubric del Curator

Tabla de referencia rápida para aplicar la política de decisión.

## Tabla de decisión

| Señal observada en la regla | Decisión por defecto | Notas |
|---|---|---|
| 🟢 FIRME, compatible con el paradigma destino, sin pain point | MIGRAR | sin salvedad |
| 🟡 AL OJÍMETRO, compatible con el paradigma destino | MIGRAR | agregar la nota "validar en el agente de codificación" |
| 🔴 CACHO | DECISIÓN HUMANA | recomendación opcional |
| ⚠️ AMBIGUO | DECISIÓN HUMANA | obligatorio listar las interpretaciones |
| Regla citada como pain point | DECISIÓN HUMANA | recomendación por defecto: sustituir por X en el nuevo |
| Regla incompatible con el brief (fuera de alcance) | DESCARTAR | justificación: "fuera del alcance declarado en migration_brief.md" |
| Regla incompatible con el brief (técnica) | DESCARTAR | justificación: "una restricción técnica del brief lo impide" |
| La regla es un mecanismo del paradigma legado, el paradigma cambió | DESCARTAR (vinculado a paradigma) | indicar el sustituto en el paradigma destino |
| La regla es un mecanismo del paradigma legado, el paradigma es el mismo | MIGRAR | sin salvedad |

## Lista de mecanismos típicos del paradigma (descartables cuando el paradigma cambia)

### Procedural → event-driven
- Lock pesimista (`SELECT ... FOR UPDATE`)
- Transacción ACID completa alrededor del flujo
- Respuesta síncrona al usuario con side effect inline
- Retry implementado como `for` en el controller

### OO clásico → OO con DI
- Active Record que mezcla persistencia y dominio
- Herencia usada para reutilizar comportamiento (preferir composición)
- Singleton manual (preferir DI con scope)

### OO clásico → funcional
- Encapsulamiento mutable (preferir tipos inmutables)
- Métodos void con side effect (preferir retorno + función pura)

### OO con DI → event-driven
- Comandos síncronos con retorno inmediato (preferir evento + ack)
- Orquestación centralizada (preferir coreografía)
- 2PC / transacción distribuida (preferir saga)

### Síncrono → asíncrono en general
- Timeout configurado en el controller (pasa a la retry policy del consumer)
- Tratamiento de error como excepción propagada (se vuelve DLQ)

## Qué NUNCA descartar por paradigma

- Reglas de negocio puras (cálculos, condiciones, derivaciones).
- Reglas regulatorias.
- Invariantes de dominio.
- Derechos / permisos.

Esas reglas cambian de **lugar** en el nuevo paradigma, pero no desaparecen.
