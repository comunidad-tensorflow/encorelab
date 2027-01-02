# Plantilla del product.md

Esta es la plantilla Markdown que el agente `encore-pricing-product` usa para generar `_encore_sdd/_pricing/product/product.md`. Sustituye todos los `<placeholders>` por los valores reales. Mantén la estructura fija. Repite el bloque "Modelo" una vez por cada modelo calculado, en el orden de `advisor.selected_models`.

```markdown
# Punto de Equilibrio del Producto

**Generado el:** <created_at_local_legible>
**Versión de la fórmula:** <formula_version>
**Moneda:** <currency>

**Prerrequisitos consumidos:**
- Advisor: `<output_folder>/_pricing/advisor.json` (modelos elegidos: <selected_models_legible>)
- Profile: `<output_folder>/_pricing/profile.json` (reserva de impuesto `<tax_factor>`, régimen `<tax_regime>`)
- Research: `<research_ref_o_"no usado">`

## Insumos

| Ítem | Valor |
|---|---|
| Costo mensual para mantenerlo funcionando | <monthly_recurring_cost> <currency> |
| Ingreso mensual deseado | <monthly_target_income> <currency> |
| Inversión a recuperar | <development_cost_to_recover> <currency> |
| Horizonte de recuperación | <recovery_horizon_months> meses |
| Reserva de impuesto (profile) | <tax_factor_percent>% |
| Costo mensual total (costo más inversión diluida) | <costo_mensual_total_2_decimales> <currency> |
| Costo en el horizonte (costo por horizonte más inversión) | <costo_horizonte_2_decimales> <currency> |
| Escalera de precios por mes | <price_ladders.mensual.precios_legible> (<price_ladders.mensual.origem>) |
| Escalera de precios por año | <price_ladders.anual.precios_legible> (<price_ladders.anual.origem>) |
| Escalera de precios por licencia | <price_ladders.licencia.precios_legible> (<price_ladders.licencia.origem>) |

Incluye solo las líneas de escalera cuyo grupo existe en `inputs.price_ladders`. `costo_mensual_total` y `costo_horizonte` se graban sin redondear en el product.json y se imprimen aquí con 2 decimales, para que el lector rehaga la cuenta.

<aviso_de_tax_factor_cero_si_aplica>

## Modelo: <nombre_llano_del_modelo>

**Canal:** <directo o tienda: nombre de la tienda>
**Cobro:** <mensual, anual o venta única>
**Escalera usada:** <por mes, por año o por licencia, según ladder_unit>
**Comisión:** <commission_percent>% (<commission_source>) o "no aplica" en el canal directo

<si es recurrente>

| Precio | Neto por pagante/mes | Pagantes para cubrir el costo | Pagantes para la meta |
|---:|---:|---:|---:|
| <precio> <currency> | <neto> <currency> | <pagadores_para_cubrir_costo> | <pagadores_para_meta> |

<si period_months = 12, agregar la columna "Equivalente mensual" después de Precio>

<si es venta única>

| Precio | Neto por licencia | Licencias para cubrir el costo (<recovery_horizon_months> meses) | Licencias para la meta | Licencias por mes |
|---:|---:|---:|---:|---:|
| <precio> <currency> | <neto> <currency> | <unidades_para_cubrir_costo> | <unidades_para_meta> | <unidades_por_mes_para_meta> |

</si>

Las filas no disponibles aparecen como "no disponible: <reason>" en todas las columnas de conteo.

**Lectura:** <reading_es>

<nota_de_excepciones_de_la_tienda_si_aplica>

## Resumen

| Modelo | Menor exigencia (precio más alto) | Mayor exigencia (precio más bajo) |
|---|---|---|
| <nombre_llano_del_modelo> | a <precio_mas_alto>: <N> para el costo, <M> para la meta | a <precio_mas_bajo>: <N> para el costo, <M> para la meta |

## Cómo elegir

<guidance_es>

Elige el punto de la escalera que crees poder vender; la tabla dice qué exige cada punto. Ningún precio de esta lista es una recomendación: la calculadora no sabe cuántos clientes existen para tu producto.

## Límites

Esta calculadora no modela churn, conversión, comisión de pago (gateway), descuentos, trial, impuesto específico de producto ni tipo de cambio. La inversión a recuperar se diluye en cuotas iguales a lo largo del horizonte, sin intereses.

## Disclaimer

Esta calculadora muestra lo que exige cada precio, no cuántos clientes lograrás conseguir. No modela churn, conversión ni comisiones de pago. La reserva de impuesto viene del profile y puede no ser el régimen correcto para la venta de un producto; valídala con el contador. Las comisiones de las tiendas cambian; confirma en la página oficial. Se recomienda agregar `_encore_sdd/_pricing/product/` al `.gitignore`.
```

## Nombres llanos de los modelos

| model | nombre_llano_del_modelo |
|---|---|
| licencia_perpetua | Licencia perpetua (venta única, el cliente instala) |
| alquiler | Alquiler (licencia por período, el cliente instala y renueva) |
| suscripcion | Suscripción (tú alojas, cobro recurrente) |
| tienda_de_apps | Tienda de apps: <nombre de la tienda> (<venta única o suscripción dentro de la tienda>) |

## Aviso de tax_factor cero

Cuando `profile.tax_factor = 0` (régimen `outro` o `not_computed`), incluye después de la tabla de insumos:

```markdown
> Reserva de impuesto no computada: el profile usa el régimen `outro`. Los netos de abajo no descuentan impuesto; el cálculo queda a cargo del contador.
```

## Nota de excepciones de la tienda

Cuando `channel = loja`, incluye después de la lectura la línea de excepciones copiada de `store-commissions.md`:

```markdown
> Comisión de <nombre de la tienda>: <commission_percent>% estándar. Excepciones conocidas: <rangos y excepciones conocidas>. Fuente: <source>, fecha de referencia <fecha>.
```

## Formato de números

En el product.md y en el chat, usa la coma como separador decimal (19,90) y el código de la moneda después del número. En el product.json, los números quedan en formato JSON (19.90).
