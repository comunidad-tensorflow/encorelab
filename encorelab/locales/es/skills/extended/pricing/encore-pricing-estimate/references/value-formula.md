# Fórmula del escenario Valor (value-formula.md)

**Versión de la fórmula:** 2.0

Documenta el cálculo determinístico que el agente `encore-pricing-estimate` aplica para el escenario Valor. La fórmula v2 sustituye el múltiplo fijo de 6 a 12 meses por una captura porcentual del valor económico anual declarado.

## Fuente y criterio

El value-based pricing usa el valor percibido o económico para el cliente como base del precio, no solo el costo interno o el precio de la competencia.

Referencias:

- Hinterhuber, A. (2008), *Customer value-based pricing strategies: why companies resist*, Journal of Business Strategy, 29(4), DOI 10.1108/02756660810887079
- Nagle, Hogan y Zale, *The Strategy and Tactics of Pricing*, 5a ed., Routledge, 2016, especialmente Economic Value to the Customer

El rango de 10% a 30% es una heurística comercial de EncoreLab para B2B/freelance/agencia. Debe describirse como captura de una parte del valor anual, no como una ley académica universal.

## Paso 1: validación del input

```
if monthly_return_declared == 0 AND cost_of_not_doing == 0:
  available = false
  explanation_es = "El escenario Valor no puede calcularse: el cliente no declaró un retorno medible."
```

`users_impacted` es contexto comercial. Aparece en el estimate.md, pero no entra en el cálculo numérico v2.

## Paso 2: valor económico anual

```
annual_value =
  max(monthly_return_declared * 12, cost_of_not_doing)
```

El cliente puede declarar:

- retorno mensual recurrente
- costo anual de no hacerlo
- ambos

Cuando existen ambos, la fórmula usa el mayor valor económico defendible.

## Paso 3: captura de valor

```
value_capture_min = 0.10
value_capture_recommended = 0.20
value_capture_max = 0.30

precio_minimo = round_currency(annual_value * value_capture_min)
precio_recomendado = round_currency(annual_value * value_capture_recommended)
precio_maximo = round_currency(annual_value * value_capture_max)
```

## Paso 4: payback explicativo

Si `monthly_return_declared > 0`, calcula el payback como explicación secundaria:

```
payback_months_min = precio_minimo / monthly_return_declared
payback_months_max = precio_maximo / monthly_return_declared
```

Si `monthly_return_declared == 0`, graba `payback_months_min = null` y `payback_months_max = null`.

El payback no define el precio. Solo ayuda al usuario a explicar la propuesta.

## Ejemplos

### Ejemplo 1: retorno mensual claro

```
monthly_return_declared = 2000 BRL
cost_of_not_doing = 5000 BRL

annual_value = max(2000 * 12, 5000) = 24000
precio_minimo = 24000 * 0.10 = 2400
precio_recomendado = 24000 * 0.20 = 4800
precio_maximo = 24000 * 0.30 = 7200
payback_months_min = 1.2
payback_months_max = 3.6
```

### Ejemplo 2: prevención de pérdida anual

```
monthly_return_declared = 0
cost_of_not_doing = 60000 BRL

annual_value = max(0, 60000) = 60000
precio_minimo = 6000
precio_recomendado = 12000
precio_maximo = 18000
payback_months_min = null
payback_months_max = null
```

### Ejemplo 3: sin dato medible

```
monthly_return_declared = 0
cost_of_not_doing = 0

available = false
```

## Conversión a la moneda de cobro

Idéntica a Esfuerzo. Cuando `profile.billing_currency` está completo:

```
precio_minimo_billing = round_currency(precio_minimo / exchange_rate_to_local)
precio_recomendado_billing = round_currency(precio_recomendado / exchange_rate_to_local)
precio_maximo_billing = round_currency(precio_maximo / exchange_rate_to_local)
```

## Límites y premisas

1. El agente no valida el retorno declarado por el cliente
2. El rango de captura de 10% a 30% es una heurística documentada
3. `users_impacted` no entra en el cálculo numérico v2
4. Los valores extremos no se truncan
5. La explicación puede mencionar meses de payback, pero no debe decir que el precio es "de 6 a 12 meses"
