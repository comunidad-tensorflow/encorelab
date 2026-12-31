# Estimación de Precio

**Feature:** `_encore_sdd/forward/042-pagamento-pix`
**Generado el:** 2026-05-06 16:42 UTC
**Versión de los cálculos:** Esfuerzo v2.0, Valor v2.0, Mercado v2.0

**Prerrequisitos consumidos:**
- Profile: `_encore_sdd/_pricing/profile.json`
- Size: `_encore_sdd/_pricing/042-pagamento-pix/size.json` (clase `L`, score auxiliar `60`)

## Visión general

| Escenario | Rango | Comentario |
|---|---|---|
| **Esfuerzo** | 4.800,00 a 12.000,00 BRL | 32 a 80h, costo + impuesto + markup |
| **Valor** | 2.400,00 a 7.200,00 BRL | 10% a 30% del valor anual declarado |
| **Rango de Mercado** | 3.200,00 a 16.000,00 BRL | tarifa por hora con fuente, por país y seniority |

## Escenario Esfuerzo

**Qué es:** precio calculado a partir de las horas probables, la tarifa por hora, la reserva tributaria aproximada y el markup de proyecto. Es el piso defendible para no subsidiar al cliente.

**Cuándo usarlo:** siempre, como sanity check. Cobrar por debajo del Esfuerzo significa asumir pérdida o reducir demasiado la ganancia del proyecto.

| Ítem | Valor |
|---|---|
| Clase de complejidad | L |
| Seniority | senior |
| Factor de seniority | 1,00 |
| Horas estimadas | 32 a 80 h |
| Punto medio | 56 h |
| Tarifa por hora | 100,00 BRL/h |
| Costo directo | 3.200,00 a 8.000,00 BRL |
| Reserva tributaria aproximada | 480,00 a 1.200,00 BRL |
| Markup de proyecto (35%) | 1.120,00 a 2.800,00 BRL |
| **Rango Esfuerzo** | **4.800,00 a 12.000,00 BRL** |
| Punto medio | 8.400,00 BRL |

Aviso: parte del factor tributario puede ser un impuesto desglosado y trasladado al cliente. Valida con un contador.

## Escenario Valor

**Qué es:** precio basado en una parte del valor económico anual que la feature genera o protege para el cliente. EncoreLab usa una captura de 10% a 30% del valor anual declarado.

**Cuándo usarlo:** cuando el cliente puede declarar retorno, ahorro o costo de no hacerlo.

| Ítem | Valor |
|---|---|
| Retorno mensual declarado | 2.000,00 BRL |
| Usuarios impactados | 500 |
| Costo de no hacerlo | 5.000,00 BRL |
| Valor anual usado | 24.000,00 BRL |
| Captura aplicada | 10% a 30% |
| Precio recomendado | 4.800,00 BRL |
| **Rango Valor** | **2.400,00 a 7.200,00 BRL** |
| Payback aproximado | 1,2 a 3,6 meses |

## Escenario Rango de Mercado

**Qué es:** rango derivado de un benchmark por hora según país y seniority, multiplicado por el mismo rango de horas del escenario Esfuerzo.

**Cuándo usarlo:** como referencia externa. La v2 no multiplica por perfil de cliente porque no hay un dataset público confiable para eso.

| Ítem | Valor |
|---|---|
| País / Seniority | Brasil / senior |
| Modelo / Perfil de cliente | alcance_cerrado / pequena_empresa |
| Complejidad | L |
| Tarifa por hora de mercado | 100,00 a 200,00 BRL/h |
| Tipo de fuente | salary_derived_freelance_estimate |
| Año de referencia | 2025-2026 |
| Fuentes | Portal Salario CAGED, Glassdoor Brasil |
| **Rango Mercado** | **3.200,00 a 16.000,00 BRL** |

## Cómo elegir entre los tres

El Valor declarado genera un rango menor que el Esfuerzo medio. Usa Esfuerzo como piso defendible y Mercado como referencia externa. Para este cliente, cobra por debajo de 4.800 BRL solo si hay un motivo estratégico claro.

Heurística general:

1. Cliente sin retorno claro: usa Esfuerzo como piso y Mercado como referencia externa
2. Cliente con retorno alto y claro: prefiere Valor, con Esfuerzo solo como piso mínimo
3. Esfuerzo por encima del Mercado: revisa el profile, el size o la adecuación del cliente
4. Mercado por encima del Esfuerzo: hay espacio para subir el markup o mejorar la propuesta

## Disclaimer

Los números de esta estimación son aproximaciones para orientar el presupuesto, no una garantía de cierre de venta. El factor de impuesto es una reserva aproximada, no una alícuota legal exacta. La validación tributaria real es responsabilidad del contador del usuario. El rango de mercado es estático y se basa en las fuentes documentadas en `market-benchmarks.md`. El retorno declarado por el cliente en el escenario Valor es un input bruto, no validado. Se recomienda agregar `_encore_sdd/_pricing/<feature>/estimate.{md,json}` al `.gitignore` antes de hacer commit.
