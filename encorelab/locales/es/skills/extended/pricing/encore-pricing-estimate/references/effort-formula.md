# Fórmula del escenario Esfuerzo (effort-formula.md)

**Versión de la fórmula:** 2.0

Documenta el cálculo determinístico que el agente `encore-pricing-estimate` aplica para el escenario Esfuerzo. La fórmula v2 elimina la antigua conversión lineal de score a horas y usa rangos de horas por T-shirt size, con un factor de seniority inspirado en los multiplicadores de capacidad del personal de COCOMO II.

## Fuente y criterio

COCOMO II es un modelo paramétrico de estimación de esfuerzo que usa tamaño, atributos de producto, plataforma, personal y proyecto. Para la UX de EncoreLab, usar el modelo completo sería demasiado complejo. La v2 usa solo la idea defendible de los multiplicadores de capacidad del personal, manteniendo rangos de horas simples por clase.

Referencia principal:

- Barry Boehm et al., *Software Cost Estimation with COCOMO II*, Prentice Hall, 2000
- Carnegie Mellon SEI, visión general de software cost estimation y COCOMO II: https://insights.sei.cmu.edu/blog/software-cost-estimation-explained/

## Paso 1: rango base de horas para senior

```
hours_by_complexity_class_senior:
  S:   4 a 12 horas
  M:   12 a 32 horas
  L:   32 a 80 horas
  XL:  80 a 160 horas
  XXL: 160 a 320 horas, con recomendación obligatoria de dividir el alcance
```

Estos rangos son una heurística de EncoreLab, basada en T-shirt sizing. Son más honestos que una constante lineal porque la estimación de software tiene incertidumbre real.

## Paso 2: factor de seniority

```
seniority_factor:
  junior:      1.34
  mid:         1.15
  senior:      1.00
  staff_lead:  0.88
  principal:   0.76
```

Aliases aceptados por compatibilidad:

```
pleno -> mid
especialista -> staff_lead
staff -> staff_lead
lead -> staff_lead
```

## Paso 3: horas estimadas

```
horas_min = round(hours_min[complexity_class] * seniority_factor)
horas_max = round(hours_max[complexity_class] * seniority_factor)
horas_estimadas = round((horas_min + horas_max) / 2)
```

El campo `horas_estimadas` es el punto medio, por compatibilidad y para el resumen. El rango `horas_min` a `horas_max` debe mostrarse en el estimate.md.

## Paso 4: costo directo

```
costo_directo_min = horas_min * profile.hourly_rate
costo_directo_max = horas_max * profile.hourly_rate
costo_directo = horas_estimadas * profile.hourly_rate
```

## Paso 5: impuesto aproximado

```
impuesto_aproximado_min = costo_directo_min * profile.tax_factor
impuesto_aproximado_max = costo_directo_max * profile.tax_factor
impuesto_aproximado = costo_directo * profile.tax_factor
```

Cuando `profile.tax_regime == "outro"` o `tax_factor = 0`, el impuesto no se calcula y el estimate.md debe mostrar un aviso explícito.

Si el profile indica que el factor incluye VAT, IVA o impuesto desglosado en la factura, el estimate.md debe avisar que ese valor puede trasladarse al cliente y no necesariamente reduce el margen.

## Paso 6: markup de proyecto

El campo histórico `margin_percent` debe tratarse como **markup de proyecto sobre el costo directo**, no como margen neto contable.

```
markup_min = costo_directo_min * (profile.margin_percent / 100)
markup_max = costo_directo_max * (profile.margin_percent / 100)
markup_aplicado = costo_directo * (profile.margin_percent / 100)
```

## Paso 7: precio total

```
precio_minimo = round_currency(costo_directo_min + impuesto_aproximado_min + markup_min)
precio_maximo = round_currency(costo_directo_max + impuesto_aproximado_max + markup_max)
precio_total = round_currency(costo_directo + impuesto_aproximado + markup_aplicado)
```

`precio_total` es el punto medio del rango y existe por compatibilidad. El estimate.md debe destacar `precio_minimo` a `precio_maximo`.

## Ejemplo

```
profile:
  country = BR, currency = BRL, seniority = senior
  hourly_rate = 100.00, margin_percent = 35, tax_factor = 0.15

size:
  complexity_class = L

hours_by_complexity_class_senior[L] = 32 a 80
seniority_factor[senior] = 1.00
horas_min = 32
horas_max = 80
horas_estimadas = 56

costo_directo_min = 3200.00
costo_directo_max = 8000.00
impuesto_min = 480.00
impuesto_max = 1200.00
markup_min = 1120.00
markup_max = 2800.00

precio_minimo = 4800.00 BRL
precio_maximo = 12000.00 BRL
precio_total = 8400.00 BRL
```

## Conversión a la moneda de cobro

Cuando `profile.billing_currency` y `profile.exchange_rate_to_local` están completos:

```
valor_billing = round_currency(valor_local / exchange_rate_to_local)
```

El estimate.md debe imprimir la tasa usada:

```
1 <billing_currency> = <exchange_rate_to_local> <currency>
```

## Límites

1. La fórmula no mezcla seniorities de equipo
2. XXL sigue siendo calculable, pero debe generar una fuerte recomendación de dividir el alcance
3. El rango de horas es una heurística, no una promesa de entrega
4. `size_score` no entra en el cálculo de horas
