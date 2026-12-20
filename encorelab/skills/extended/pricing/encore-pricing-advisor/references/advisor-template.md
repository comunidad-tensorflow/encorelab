# Plantilla del advisor.md

Esta es la plantilla Markdown que el agente `encore-pricing-advisor` usa para generar `_encore_sdd/_pricing/advisor.md`. Sustituye todos los `<placeholders>` por los valores reales. Mantén la estructura fija.

```markdown
# Modelo de venta

**Generado el:** <created_at_local_legible>
**Versión del schema:** 1.0
**Reglas:** `sale-models.md` v1.0
**Artefacto JSON:** `<output_folder>/_pricing/advisor.json`

## Tus respuestas

| Pregunta | Respuesta |
|---|---|
| Tipo de software | <software_type_legible> (`<software_type>`) |
| Origen | <origin_legible> (`<origin>`) |
| Quién paga | <payer_legible> (`<payer>`) |
| Quién aloja | <hosting_legible> (`<hosting>`) |
| Costo mensual para mantenerlo en ejecución | <monthly_recurring_cost o "no sé"> |
| Preferencia de ingreso | <income_preference_legible> (`<income_preference>`) |

## Modelos de venta evaluados

| # | Modelo | Viable | Puntos | Por qué | Riesgos |
|---|---|---|---|---|---|
| 1 | <nombre_llano> (`<model>`) | <Sí o No> | <score> | <reason_es> | <risks_es separados por punto y coma> |
| 2 | ... | ... | ... | ... | ... |
| 3 | ... | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... | ... |
| 5 | ... | ... | ... | ... | ... |

<nota_hosting_no_se_si_aplica>

## Modelos elegidos

- `<model>`: <nombre_llano>
- ...

<bloque_forced_models_si_aplica>

<bloque_tienda_si_aplica>

Vías: servicio = <true o false>, producto = <true o false>

## Próximo paso

<proximo_paso_es>

## Disclaimer

Esta es una guía de opciones, no una consultoría comercial. La viabilidad se calcula con reglas simples sobre tus respuestas. Los porcentajes de comisión de tienda vienen de `store-commissions.md` y cambian con el tiempo; revisa la página oficial antes de decidir. Se recomienda agregar `_encore_sdd/_pricing/advisor.json` y `_encore_sdd/_pricing/advisor.md` al `.gitignore` antes de hacer commit.
```

## Etiquetas legibles

| Campo | Valor | Etiqueta |
|---|---|---|
| software_type | app_mobile | App móvil |
| software_type | app_desktop | App de escritorio |
| software_type | sistema_web | Sistema web |
| software_type | api_servico | API o servicio |
| software_type | ferramenta_interna | Herramienta interna |
| software_type | outro | Otro |
| origin | encomenda | Por encargo para un cliente |
| origin | muitos | Para vender a muchos |
| origin | ambos | Ambos |
| payer | pessoa_fisica | Persona natural |
| payer | empresa | Empresa |
| payer | ambos | Ambos |
| hosting | yo_hospedo | Yo alojo y el cliente accede |
| hosting | cliente_instala | El cliente instala en su máquina o servidor |
| hosting | no_se | No sé |
| income_preference | unico | Pago único |
| income_preference | recorrente | Ingreso recurrente |
| income_preference | tanto_faz | Me da igual |

## Bloques condicionales

Nota de hosting desconocido, cuando `answers.hosting = no_se`:

```markdown
> Descubre quién va a alojarlo: eso decide entre suscripción y alquiler/licencia.
```

Bloque de modelos forzados, cuando `forced_models` no está vacío:

```markdown
> Se mantuvieron aunque son inviables según las reglas: `<model>` (<reason_es>), ...
```

Bloque de tienda, cuando `tienda_de_apps` está en `selected_models`:

```markdown
Tienda: <store_legible> (`<store>`), cobro dentro de la tienda: <unica o suscripcion>. Comisión de referencia: <commission_percent>% (fuente: <source>, fecha de referencia <fecha>), según `store-commissions.md`. Si la tabla no está disponible, escribe "comisión: ver store-commissions.md en el product".
```

## Próximo paso (`<proximo_paso_es>`)

Una frase, según el enrutamiento del SKILL.md:

- profile.json ausente: "Ejecuta `/encore-pricing-profile` para registrar cómo cobras."
- profile presente, `tracks.product = true` y product.json ausente: "Ejecuta `/encore-pricing-product` para ver cuántos clientes exige cada precio."
- profile presente, `tracks.service = true` (sin producto pendiente), feature activa con tasks y sin size.json: "Ejecuta `/encore-pricing-size` para medir la feature activa."
- cualquier otro caso: "Usa `/encore-pricing` para ver el estado del equipo y el próximo paso."
