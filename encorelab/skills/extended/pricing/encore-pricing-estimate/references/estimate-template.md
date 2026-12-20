# Plantilla del estimate.md

Esta es la plantilla Markdown que el agente `encore-pricing-estimate` usa para generar `_encore_sdd/_pricing/<feature>/estimate.md`. Sustituye todos los `<placeholders>` por los valores reales. Mantén la estructura fija.

```markdown
# Estimación de Precio

**Feature:** `<feature_dir_relativa>`
**Generado el:** <created_at_local_legible>
**Versión de los cálculos:** Esfuerzo v<effort_formula_version>, Valor v<value_formula_version>, Mercado v<market_table_version>

**Prerrequisitos consumidos:**
- Profile: `<output_folder>/_pricing/profile.json`
- Size: `<output_folder>/_pricing/<feature>/size.json` (clase `<complexity_class>`, score auxiliar `<size_score>`)

## Visión general

| Escenario | Rango | Comentario |
|---|---|---|
| **Esfuerzo** | <esforco_str> | <horas_min> a <horas_max>h, costo + impuesto + markup |
| **Valor** | <valor_str> | 10% a 30% del valor anual declarado |
| **Rango de Mercado** | <mercado_str> | tarifa por hora con fuente, por país y seniority |

## Escenario Esfuerzo

**Qué es:** precio calculado a partir de las horas probables, la tarifa por hora, la reserva tributaria aproximada y el markup de proyecto. Es el piso defendible para no subsidiar al cliente.

**Cuándo usarlo:** siempre, como sanity check. Cobrar por debajo del Esfuerzo significa asumir pérdida o reducir demasiado la ganancia del proyecto.

| Ítem | Valor |
|---|---|
| Clase de complejidad | <complexity_class> |
| Seniority | <seniority> |
| Factor de seniority | <seniority_factor> |
| Horas estimadas | <horas_min> a <horas_max> h |
| Punto medio | <horas_estimadas> h |
| Tarifa por hora | <hourly_rate> <currency>/h |
| Costo directo | <costo_directo_min> a <costo_directo_max> <currency> |
| Reserva tributaria aproximada | <impuesto_aproximado_min> a <impuesto_aproximado_max> <currency> |
| Markup de proyecto (<margin_percent>%) | <markup_aplicado_min> a <markup_aplicado_max> <currency> |
| **Rango Esfuerzo** | **<precio_minimo> a <precio_maximo> <currency>** |
| Punto medio | <precio_total> <currency> |

<aviso_vat_se_aplicavel>
<bloco_billing_currency_se_aplicavel>

## Escenario Valor

**Qué es:** precio basado en una parte del valor económico anual que la feature genera o protege para el cliente. EncoreLab usa una captura de 10% a 30% del valor anual declarado.

**Cuándo usarlo:** cuando el cliente puede declarar retorno, ahorro o costo de no hacerlo.

<si valor.available>

| Ítem | Valor |
|---|---|
| Retorno mensual declarado | <monthly_return_declared> <currency> |
| Usuarios impactados | <users_impacted> |
| Costo de no hacerlo | <cost_of_not_doing> <currency> |
| Valor anual usado | <annual_value> <currency> |
| Captura aplicada | 10% a 30% |
| Precio recomendado | <precio_recomendado> <currency> |
| **Rango Valor** | **<precio_minimo> a <precio_maximo> <currency>** |
| Payback aproximado | <payback_str> |

<bloco_billing_currency_se_aplicavel>

<si NOT valor.available>

> **Escenario Valor no disponible:** <razao_unavailable>

</si>

## Escenario Rango de Mercado

**Qué es:** rango derivado de un benchmark por hora según país y seniority, multiplicado por el mismo rango de horas del escenario Esfuerzo.

**Cuándo usarlo:** como referencia externa. La v2 no multiplica por perfil de cliente porque no hay un dataset público confiable para eso.

<si mercado.available>

| Ítem | Valor |
|---|---|
| País / Seniority | <country_nombre> / <seniority> |
| Modelo / Perfil de cliente | <pricing_model> / <client_profile> |
| Complejidad | <complexity_class> |
| Tarifa por hora de mercado | <market_hourly_min> a <market_hourly_max> <currency>/h |
| Tipo de fuente | <source_kind> |
| Año de referencia | <source_year> |
| Fuentes | <sources> |
| **Rango Mercado** | **<precio_minimo_mercado> a <precio_maximo_mercado> <currency>** |

<si se aplicó fallback>

> Fallback aplicado: <razao>

</si>

<bloco_billing_currency_se_aplicavel>

<si NOT mercado.available>

> **Escenario Mercado no disponible:** <razao_unavailable>

</si>

## Confianza de los insumos

<sección generada solo con profile.schema_version == "1.2"; con profile 1.1, omitir la sección completa>

<si hay origen distinto de ingresado, una línea por campo, en este formato literal>

- `<campo>`: `<origem>` (`<source o "no informado">`, `<researched_at o "no informado">`)

Los valores investigados o por defecto reducen la confianza de esta estimación. Revisa la tarifa por hora, el markup y el régimen antes de enviar la propuesta.

<si todos los campos fueron digitados>

Todos los insumos del profile fueron informados por ti.

</si>

## Cómo elegir entre los tres

<orientacao_es_baseada_nos_cenarios>

Heurística general:

1. Cliente sin retorno claro: usa Esfuerzo como piso y Mercado como referencia externa
2. Cliente con retorno alto y claro: prefiere Valor, con Esfuerzo solo como piso mínimo
3. Esfuerzo por encima del Mercado: revisa el profile, el size o la adecuación del cliente
4. Mercado por encima del Esfuerzo: hay espacio para subir el markup o mejorar la propuesta

## Disclaimer

Los números de esta estimación son aproximaciones para orientar el presupuesto, no una garantía de cierre de venta. El factor de impuesto es una reserva aproximada, no una alícuota legal exacta. La validación tributaria real es responsabilidad del contador del usuario. El rango de mercado es estático y se basa en las fuentes documentadas en `market-benchmarks.md`. El retorno declarado por el cliente en el escenario Valor es un input bruto, no validado. Se recomienda agregar `_encore_sdd/_pricing/<feature>/estimate.{md,json}` al `.gitignore` antes de hacer commit.
```

## Billing currency

Cuando `profile.billing_currency` está completo, cada escenario gana una línea extra:

```markdown
| En <billing_currency> | <valor_billing> <billing_currency> (cambio: 1 <billing_currency> = <exchange_rate_to_local> <currency>) |
```

## Comentarios cortos

| Escenario | Comentario corto |
|---|---|
| Esfuerzo | `<horas_min> a <horas_max>h, costo + impuesto + markup` |
| Valor | `10% a 30% del valor anual declarado` o `No disponible` |
| Mercado | `tarifa por hora con fuente, por país y seniority` o `No disponible` |
