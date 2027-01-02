# Fórmula del punto de equilibrio (breakeven-formula.md)

**Versión de la fórmula:** 1.0

Documenta el cálculo determinístico que el agente `encore-pricing-product` aplica a cada modelo de venta de producto (suscripcion, alquiler, licencia perpetua y loja de apps). La fórmula responde a una única pregunta: **cuántos clientes pagantes exige cada precio de la escalera** para cubrir el costo y para alcanzar la meta de ingresos. No prevé cuántos clientes van a aparecer.

## Fuente y criterio

El punto de equilibrio (break-even) es la cantidad vendida en la que el ingreso neto iguala el costo. Es una cuenta básica de contabilidad gerencial, no un modelo de demanda. EncoreLab usa la versión más simple: costo fijo dividido por el neto por unidad, con redondeo hacia arriba porque no existe medio cliente.

Referencia:

- Charles T. Horngren et al., *Cost Accounting: A Managerial Emphasis*, capítulo sobre análisis costo-volumen-utilidad (CVP), Pearson
- Corporate Finance Institute, Break-Even Analysis: https://corporatefinanceinstitute.com/resources/accounting/break-even-analysis/

## Entradas

Provenientes del profile:

```
tax_factor = profile.tax_factor          (reserva aproximada de impuesto, 0 a 1)
currency   = profile.currency
```

Provenientes de la entrevista del product:

```
monthly_recurring_cost        costo mensual para mantenerlo funcionando (>= 0)
monthly_target_income         ingreso mensual deseado (> 0)
development_cost_to_recover   inversión a recuperar (>= 0, 0 para ignorar)
recovery_horizon_months       meses para recuperar y evaluar la venta única (entero, 1 a 60)
price_ladders                 una escalera por unidad presente (mensual, anual, licencia), cada una con 3 a 5 precios positivos, ordenados
```

Cada modelo usa la escalera de su unidad (`ladder_unit`): `mensual` para suscripcion, alquiler mensual y loja con suscripción; `anual` para alquiler anual; `licencia` para licencia perpetua y loja con venta única.

Provenientes del modelo:

```
period_months        1 (mensual) o 12 (anual) en los modelos recurrentes; null en venta única
commission_percent   porcentaje de la tienda (0 en canal directo)
```

## Paso 1: neto por precio

```
commission = commission_percent / 100          (0 en canal directo)
neto(precio) = precio * (1 - commission) * (1 - tax_factor)
```

La comisión se descuenta antes del impuesto porque la tienda retiene su parte antes de transferir al desarrollador. El `tax_factor` entra como reserva aproximada sobre lo que llega al desarrollador.

Guarda: si `neto <= 0`, la fila queda `available = false` con `reason = "no disponible: el precio no cubre comisión e impuesto"` y no se calcula ningún conteo.

## Paso 2: modelos recurrentes (suscripcion, alquiler, loja con suscripción)

```
precio_mensual_equivalente = precio / period_months
liquido_mensual = neto(precio_mensual_equivalente)
costo_mensual_total = monthly_recurring_cost + development_cost_to_recover / recovery_horizon_months
pagadores_para_cubrir_costo = ceil(costo_mensual_total / liquido_mensual)
pagadores_para_meta = ceil((costo_mensual_total + monthly_target_income) / liquido_mensual)
```

La inversión a recuperar se diluye en cuotas mensuales iguales a lo largo del horizonte. `costo_mensual_total` se calcula sin redondear (precisión decimal completa). Cuando `costo_mensual_total = 0`, `pagadores_para_cubrir_costo = 0`.

En el alquiler anual (`period_months = 12`), el precio de la escalera es por año y la tabla muestra también el equivalente mensual. En suscripcion y loja con suscripción, `period_months = 1` y `precio_mensual_equivalente = precio`.

## Paso 3: venta única (licencia perpetua, loja con venta única)

```
liquido_unidade = neto(precio)
costo_horizonte = monthly_recurring_cost * recovery_horizon_months + development_cost_to_recover
meta_horizonte = monthly_target_income * recovery_horizon_months
unidades_para_cubrir_costo = ceil(costo_horizonte / liquido_unidade)
unidades_para_meta = ceil((costo_horizonte + meta_horizonte) / liquido_unidade)
unidades_por_mes_para_meta = ceil(unidades_para_meta / recovery_horizon_months)
```

La venta única no tiene ingreso recurrente, así que la cuenta se hace sobre el horizonte completo: todo lo que debe cubrirse en los `recovery_horizon_months` meses, dividido por el neto de una licencia. `costo_horizonte` se calcula sin redondear (precisión decimal completa). Cuando `costo_horizonte = 0`, `unidades_para_cubrir_costo = 0`.

## Paso 4: redondeo

1. Redondeo comercial, mitad hacia arriba (half up), calculado en decimal, nunca en float binario
2. Moneda con 2 decimales: `precio_mensual_equivalente` y `neto` se redondean a 2 decimales antes de cualquier división
3. Orden en el alquiler anual: `precio_mensual_equivalente = precio / 12` y se redondea a 2 decimales primero; después `liquido_mensual = neto(precio_mensual_equivalente ya redondeado)`; después `liquido_mensual` se redondea a 2 decimales; solo entonces el `ceil`
4. `costo_mensual_total` y `costo_horizonte` no se redondean: entran en la división con precisión decimal completa. El product.md imprime ambos con 2 decimales en la tabla de insumos, para que el lector rehaga la cuenta
5. Los conteos usan el `neto` ya redondeado, para que quien lee la tabla pueda rehacer la cuenta con los números impresos
6. Los conteos son enteros, siempre con `ceil` (redondear hacia arriba): no existe una fracción de cliente
7. Los porcentajes de comisión se usan tal como están en la tabla, sin redondear

## Ejemplo (a): app de suscripción en Google Play

```
profile:
  currency = BRL, tax_factor = 0.15

modelo:
  tienda_de_apps, store = google_play, store_billing = suscripcion
  recurrence = recurring, period_months = 1
  commission_percent = 15

entrevista:
  monthly_recurring_cost = 300.00
  monthly_target_income = 5000.00
  development_cost_to_recover = 0
  recovery_horizon_months = 12
  price_ladders = { mensual: [9.90, 19.90, 29.90] }    (ladder_unit del modelo = mensual)
```

Factores:

```
commission = 15 / 100 = 0.15
(1 - commission) = 0.85
(1 - tax_factor) = 0.85
factor neto = 0.85 * 0.85 = 0.7225
costo_mensual_total = 300.00 + 0 / 12 = 300.00
costo_mensual_total + monthly_target_income = 300.00 + 5000.00 = 5300.00
```

Precio 9,90:

```
precio_mensual_equivalente = 9.90 / 1 = 9.90
9.90 * 0.85 = 8.415
8.415 * 0.85 = 7.15275  ->  liquido_mensual = 7.15
pagadores_para_cubrir_costo = ceil(300.00 / 7.15) = ceil(41.958...) = 42
pagadores_para_meta = ceil(5300.00 / 7.15) = ceil(741.258...) = 742
```

Precio 19,90:

```
19.90 * 0.85 = 16.915
16.915 * 0.85 = 14.37775  ->  liquido_mensual = 14.38
pagadores_para_cubrir_costo = ceil(300.00 / 14.38) = ceil(20.862...) = 21
pagadores_para_meta = ceil(5300.00 / 14.38) = ceil(368.567...) = 369
```

Precio 29,90:

```
29.90 * 0.85 = 25.415
25.415 * 0.85 = 21.60275  ->  liquido_mensual = 21.60
pagadores_para_cubrir_costo = ceil(300.00 / 21.60) = ceil(13.888...) = 14
pagadores_para_meta = ceil(5300.00 / 21.60) = ceil(245.370...) = 246
```

Tabla resultante:

| Precio | Neto por pagante/mes | Pagantes para cubrir el costo | Pagantes para la meta |
|---:|---:|---:|---:|
| 9,90 BRL | 7,15 BRL | 42 | 742 |
| 19,90 BRL | 14,38 BRL | 21 | 369 |
| 29,90 BRL | 21,60 BRL | 14 | 246 |

Lectura: a 19,90 por mes necesitas 21 suscriptores para cubrir el costo y 369 para la meta.

## Ejemplo (b): sistema web vendido directo como licencia perpetua

```
profile:
  currency = BRL, tax_factor = 0.15

modelo:
  licencia_perpetua, canal directo
  recurrence = one_time, period_months = null
  commission_percent = 0

entrevista:
  monthly_recurring_cost = 0
  monthly_target_income = 4000.00
  development_cost_to_recover = 12000.00
  recovery_horizon_months = 12
  price_ladders = { licencia: [1500, 3000, 6000] }    (ladder_unit del modelo = licencia)
```

Factores:

```
commission = 0 / 100 = 0
(1 - commission) = 1.00
(1 - tax_factor) = 0.85
factor neto = 1.00 * 0.85 = 0.85
costo_horizonte = 0 * 12 + 12000.00 = 12000.00
meta_horizonte = 4000.00 * 12 = 48000.00
costo_horizonte + meta_horizonte = 12000.00 + 48000.00 = 60000.00
```

Precio 1500:

```
liquido_unidade = 1500 * 0.85 = 1275.00
unidades_para_cubrir_costo = ceil(12000.00 / 1275.00) = ceil(9.411...) = 10
unidades_para_meta = ceil(60000.00 / 1275.00) = ceil(47.058...) = 48
unidades_por_mes_para_meta = ceil(48 / 12) = ceil(4.0) = 4
```

Precio 3000:

```
liquido_unidade = 3000 * 0.85 = 2550.00
unidades_para_cubrir_costo = ceil(12000.00 / 2550.00) = ceil(4.705...) = 5
unidades_para_meta = ceil(60000.00 / 2550.00) = ceil(23.529...) = 24
unidades_por_mes_para_meta = ceil(24 / 12) = ceil(2.0) = 2
```

Precio 6000:

```
liquido_unidade = 6000 * 0.85 = 5100.00
unidades_para_cubrir_costo = ceil(12000.00 / 5100.00) = ceil(2.352...) = 3
unidades_para_meta = ceil(60000.00 / 5100.00) = ceil(11.764...) = 12
unidades_por_mes_para_meta = ceil(12 / 12) = ceil(1.0) = 1
```

Tabla resultante:

| Precio | Neto por licencia | Licencias para cubrir el costo (12 meses) | Licencias para la meta | Licencias por mes |
|---:|---:|---:|---:|---:|
| 1500,00 BRL | 1275,00 BRL | 10 | 48 | 4 |
| 3000,00 BRL | 2550,00 BRL | 5 | 24 | 2 |
| 6000,00 BRL | 5100,00 BRL | 3 | 12 | 1 |

Lectura: a 3000 por licencia necesitas 5 licencias en 12 meses para cubrir la inversión y 24 (2 por mes) para la meta.

## Límites

1. No modela churn (cancelaciones): el número de pagantes es el que debe estar activo cada mes, no cuántos necesitan entrar
2. No modela conversión (cuántos visitantes o pruebas se vuelven pagantes)
3. No modela comisiones de pago (gateway, tarjeta, boleto, Pix)
4. No modela descuentos, cupones ni período de trial
5. No modela impuestos específicos de venta de producto o licenciamiento: usa el `tax_factor` del profile como reserva aproximada, que puede no ser el régimen correcto para ese tipo de venta
6. No modela tipo de cambio: precios y costos quedan en la moneda del profile
7. La inversión a recuperar se diluye en cuotas iguales; la fórmula no calcula intereses ni valor del dinero en el tiempo
8. La fórmula dice lo que exige cada precio; la elección del precio es del usuario
