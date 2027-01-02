# Catálogo de modelos de venta y reglas de viabilidad (versión 1.0)

Este archivo es la referencia del agente `encore-pricing-advisor`. Define los cinco modelos de venta, las reglas determinísticas de puntuación y bloqueo, los riesgos estándar de cada modelo y el orden de presentación. Las reglas son simples a propósito: el objetivo es orientar a quien nunca ha fijado precio a un software, no predecir el mercado.

## Catálogo

Claves canónicas, en este orden de catálogo. El orden del catálogo desempata cuando dos modelos tienen la misma puntuación.

| # | key | Nombre llano | Vía | Recurrencia |
|---|---|---|---|---|
| 1 | `servicio_a_medida` | Cobrar por el trabajo de construir o evolucionar para un cliente | servicio | no aplica |
| 2 | `licencia_perpetua` | Vender la licencia una sola vez, el cliente instala y usa para siempre | producto | venta única |
| 3 | `alquiler` | Licencia por período (mensual o anual), el cliente instala y renueva | producto | recurrente |
| 4 | `suscripcion` | Acceso continuo al software que tú alojas, cobro mensual o anual | producto | recurrente |
| 5 | `tienda_de_apps` | Publicar en una tienda (Google Play, App Store, Microsoft Store, Steam), venta única o suscripción dentro de la tienda, con comisión | producto | depende de `store_billing` |

La vía `servicio` lleva al pipeline por feature (`size` y `estimate`). La vía `producto` lleva a `product` (punto de equilibrio).

## Entradas

Las reglas usan las seis respuestas de la entrevista, con los valores canónicos:

```
software_type           app_mobile | app_desktop | sistema_web | api_servico | ferramenta_interna | outro
origin                  encomenda | muitos | ambos
payer                   pessoa_fisica | empresa | ambos
hosting                 yo_hospedo | cliente_instala | no_se
monthly_recurring_cost  number >= 0, o null cuando recurring_cost_known = false
income_preference       unico | recorrente | tanto_faz
```

## Reglas de puntuación y bloqueo

Para cada modelo, `score` comienza en 0 y suma los puntos de las reglas que se cumplen. Un bloqueo no pone el score en cero: solo vuelve inviable al modelo. El score se sigue calculando y mostrando.

```
viable = score >= 1 AND sin bloqueo
```

Comparaciones con `monthly_recurring_cost`: cuando el valor es `null` (el usuario respondió "no sé"), ninguna regla de costo puntúa, ni la de `> 0` ni la de `= 0`.

### `servicio_a_medida`

| Regla | Puntos | Frase para el motivo |
|---|---|---|
| `origin` in {encomenda, ambos} | +2 | se hizo por encargo, así que hay quien pague por el trabajo |
| `payer` in {empresa, ambos} | +1 | las empresas suelen contratar desarrollo y evolución |
| `software_type = ferramenta_interna` | +1 | una herramienta interna es trabajo hecho para quien la usa |

Sin bloqueo. Si el score es 0, el motivo es: "no hay cliente que encargue el trabajo".

### `suscripcion`

| Regla | Puntos | Frase para el motivo |
|---|---|---|
| `hosting = yo_hospedo` | +2 | tú lo alojas, así que puedes cobrar por el acceso continuo |
| `monthly_recurring_cost > 0` | +1 | hay costo mensual, y el cobro recurrente cubre ese costo |
| `income_preference` in {recorrente, tanto_faz} | +1 | aceptas ingresos recurrentes |
| `software_type` in {sistema_web, api_servico} | +1 | los sistemas web y las APIs se acceden por la red, el formato natural de la suscripción |

Bloqueo: `software_type = ferramenta_interna`, motivo "una herramienta interna no se vende a terceros".

### `alquiler`

| Regla | Puntos | Frase para el motivo |
|---|---|---|
| `hosting = cliente_instala` | +2 | el cliente instala, así que la licencia puede tener plazo y renovación |
| `income_preference` in {recorrente, tanto_faz} | +1 | aceptas ingresos recurrentes |
| `monthly_recurring_cost > 0` | +1 | hay costo mensual, y la renovación ayuda a cubrirlo |

Bloqueos:

- `hosting = yo_hospedo`, motivo "tú lo alojas: el modelo equivalente es la suscripción"
- `software_type = ferramenta_interna`, motivo "una herramienta interna no se vende a terceros"

### `licencia_perpetua`

| Regla | Puntos | Frase para el motivo |
|---|---|---|
| `hosting = cliente_instala` | +2 | el cliente instala y lo usa por su cuenta |
| `income_preference` in {unico, tanto_faz} | +1 | aceptas un pago único |
| `monthly_recurring_cost = 0` | +1 | sin costo mensual, la venta única no deja una cuenta abierta |

Riesgo obligatorio cuando `monthly_recurring_cost > 0` o `null`: "la venta única no cubre el costo mensual continuo".

Bloqueos:

- `hosting = yo_hospedo`, motivo "tú lo alojas: el modelo equivalente es la suscripción"
- `software_type = ferramenta_interna`, motivo "una herramienta interna no se vende a terceros"

### `tienda_de_apps`

| Regla | Puntos | Frase para el motivo |
|---|---|---|
| `software_type` in {app_mobile, app_desktop} | +2 | las apps móviles y de escritorio se distribuyen por tiendas |
| `payer` in {pessoa_fisica, ambos} | +1 | las personas naturales compran en tiendas |
| `origin` in {muitos, ambos} | +1 | está hecho para muchos, y la tienda llega a muchos |

Bloqueo: `software_type` in {sistema_web, api_servico, ferramenta_interna}, motivo "las tiendas de apps distribuyen apps móviles y de escritorio".

Riesgo obligatorio, siempre: "la tienda cobra comisión sobre cada venta; ver tabla en store-commissions.md".

### `hosting = no_se`

Ningún modelo recibe los puntos de hosting. Agregar la nota, en `notes_es` y debajo de la tabla: "descubre quién va a alojarlo: eso decide entre suscripción y alquiler/licencia".

## Cómo armar el motivo (`reason_es`)

1. Si el modelo tiene un bloqueo: el motivo es la frase del bloqueo. Si se cumple más de un bloqueo, usa el primero en el orden listado arriba.
2. Si no, y el score es mayor que 0: une las frases de las reglas que se cumplieron, separadas por punto y coma, en el orden de la tabla del modelo.
3. Si no (score 0, sin bloqueo): `servicio_a_medida` usa "no hay cliente que encargue el trabajo"; los demás usan "ninguna de tus respuestas apunta a este modelo".

## Riesgos estándar por modelo (`risks_es`)

Lenguaje llano, de 2 a 3 por modelo. Los riesgos obligatorios condicionales van al frente de la lista cuando se cumple la condición.

### `servicio_a_medida`

1. El ingreso se detiene cuando termina el proyecto: necesitas clientes nuevos todo el tiempo.
2. Un cambio de alcance sin adenda se convierte en trabajo gratis.
3. Depender de un cliente grande te deja vulnerable si se va.

### `licencia_perpetua`

1. (obligatorio si `monthly_recurring_cost > 0` o `null`) la venta única no cubre el costo mensual continuo
2. Después de la venta, cada actualización y el soporte son costo tuyo sin ingreso nuevo.
3. La copia y el uso más allá de lo acordado son difíciles de controlar cuando el cliente instala.

### `alquiler`

1. El cliente puede no renovar, y el ingreso cae sin aviso.
2. Necesitas una forma de bloquear el uso cuando vence la licencia, y eso exige trabajo técnico.
3. Dar soporte a varias versiones instaladas en máquinas distintas cuesta tiempo.

### `suscripcion`

1. Servidor, APIs y soporte son una cuenta tuya todos los meses, incluso con pocos suscriptores.
2. Las cancelaciones corroen el ingreso: hay que reponer clientes siempre.
3. Cualquier caída del servicio se convierte en un reclamo inmediato de todos los suscriptores.

### `tienda_de_apps`

1. (obligatorio, siempre) la tienda cobra comisión sobre cada venta; ver tabla en store-commissions.md
2. La tienda puede rechazar o retirar la app por una regla propia, y la revisión retrasa los lanzamientos.
3. El precio queda expuesto y comparado con los competidores en la misma vitrina.

Nunca cites un porcentaje de comisión de memoria. El porcentaje, la fuente y la fecha vienen de `encore-pricing-product/references/store-commissions.md` (carpeta hermana).

## Ordenamiento

Score descendente. Empate: orden del catálogo (1 a 5). Los cinco modelos aparecen siempre, incluidos los inviables, para que el usuario entienda por qué fueron descartados.

## Tabla de presentación

```
# | Modelo | Viable | Puntos | Por qué | Riesgos
```

`Modelo` muestra el nombre llano y la clave entre paréntesis. `Viable` muestra "Sí" o "No". `Riesgos` lista los riesgos separados por punto y coma.

## Ejemplos

### Ejemplo A: app móvil para muchos, persona natural, yo alojo, costo 200, recurrente

Respuestas:

```
software_type           = app_mobile
origin                  = muitos
payer                   = pessoa_fisica
hosting                 = yo_hospedo
monthly_recurring_cost  = 200   (recurring_cost_known = true)
income_preference       = recorrente
```

Cuentas:

```
servicio_a_medida   origin muitos: 0  | payer pessoa_fisica: 0 | no es ferramenta_interna: 0      -> score 0, sin bloqueo, inviable (score < 1)
suscripcion           yo_hospedo: +2    | costo > 0: +1          | recorrente: +1 | app_mobile: 0    -> score 4, viable
alquiler              cliente_instala: 0 | recorrente: +1        | costo > 0: +1                     -> score 2, BLOQUEO (yo_hospedo), inviable
licencia_perpetua     cliente_instala: 0 | unico/tanto_faz: 0    | costo = 0: 0                      -> score 0, BLOQUEO (yo_hospedo), inviable
tienda_de_apps         app_mobile: +2    | pessoa_fisica: +1      | muitos: +1                        -> score 4, viable
```

Ordenamiento: suscripcion (4) y tienda_de_apps (4) empatan; suscripcion va antes por ser el ítem 4 del catálogo y tienda_de_apps el ítem 5. Después alquiler (2). Después servicio_a_medida (0, ítem 1) y licencia_perpetua (0, ítem 2).

Tabla resultante:

| # | Modelo | Viable | Puntos | Por qué | Riesgos |
|---|---|---|---|---|---|
| 1 | Acceso continuo al software que tú alojas, cobro mensual o anual (`suscripcion`) | Sí | 4 | tú lo alojas, así que puedes cobrar por el acceso continuo; hay costo mensual, y el cobro recurrente cubre ese costo; aceptas ingresos recurrentes | Servidor, APIs y soporte son una cuenta tuya todos los meses, incluso con pocos suscriptores; Las cancelaciones corroen el ingreso: hay que reponer clientes siempre; Cualquier caída del servicio se convierte en un reclamo inmediato de todos los suscriptores |
| 2 | Publicar en una tienda (Google Play, App Store, Microsoft Store, Steam), venta única o suscripción dentro de la tienda, con comisión (`tienda_de_apps`) | Sí | 4 | las apps móviles y de escritorio se distribuyen por tiendas; las personas naturales compran en tiendas; está hecho para muchos, y la tienda llega a muchos | la tienda cobra comisión sobre cada venta; ver tabla en store-commissions.md; La tienda puede rechazar o retirar la app por una regla propia, y la revisión retrasa los lanzamientos; El precio queda expuesto y comparado con los competidores en la misma vitrina |
| 3 | Licencia por período (mensual o anual), el cliente instala y renueva (`alquiler`) | No | 2 | tú lo alojas: el modelo equivalente es la suscripción | El cliente puede no renovar, y el ingreso cae sin aviso; Necesitas una forma de bloquear el uso cuando vence la licencia, y eso exige trabajo técnico; Dar soporte a varias versiones instaladas en máquinas distintas cuesta tiempo |
| 4 | Cobrar por el trabajo de construir o evolucionar para un cliente (`servicio_a_medida`) | No | 0 | no hay cliente que encargue el trabajo | El ingreso se detiene cuando termina el proyecto: necesitas clientes nuevos todo el tiempo; Un cambio de alcance sin adenda se convierte en trabajo gratis; Depender de un cliente grande te deja vulnerable si se va |
| 5 | Vender la licencia una sola vez, el cliente instala y usa para siempre (`licencia_perpetua`) | No | 0 | tú lo alojas: el modelo equivalente es la suscripción | la venta única no cubre el costo mensual continuo; Después de la venta, cada actualización y el soporte son costo tuyo sin ingreso nuevo; La copia y el uso más allá de lo acordado son difíciles de controlar cuando el cliente instala |

Si el usuario elige 1 y 2: `selected_models = ["suscripcion", "tienda_de_apps"]`, `forced_models = []`, `tracks = { service: false, product: true }`, y el agente hace las dos preguntas extra de tienda.

### Ejemplo B: sistema web por encargo, empresa, el cliente instala, costo 0, único

Respuestas:

```
software_type           = sistema_web
origin                  = encomenda
payer                   = empresa
hosting                 = cliente_instala
monthly_recurring_cost  = 0   (recurring_cost_known = true)
income_preference       = unico
```

Cuentas:

```
servicio_a_medida   encomenda: +2      | empresa: +1            | no es ferramenta_interna: 0       -> score 3, viable
suscripcion           yo_hospedo: 0      | costo > 0: 0           | unico: 0 | sistema_web: +1        -> score 1, sin bloqueo, viable
alquiler              cliente_instala: +2 | unico: 0              | costo > 0: 0                      -> score 2, viable
licencia_perpetua     cliente_instala: +2 | unico: +1             | costo = 0: +1                     -> score 4, viable
tienda_de_apps         sistema_web: 0     | empresa: 0             | encomenda: 0                      -> score 0, BLOQUEO (sistema_web), inviable
```

Ordenamiento: licencia_perpetua (4), servicio_a_medida (3), alquiler (2), suscripcion (1), tienda_de_apps (0). No hay empate.

Tabla resultante:

| # | Modelo | Viable | Puntos | Por qué | Riesgos |
|---|---|---|---|---|---|
| 1 | Vender la licencia una sola vez, el cliente instala y usa para siempre (`licencia_perpetua`) | Sí | 4 | el cliente instala y lo usa por su cuenta; aceptas un pago único; sin costo mensual, la venta única no deja una cuenta abierta | Después de la venta, cada actualización y el soporte son costo tuyo sin ingreso nuevo; La copia y el uso más allá de lo acordado son difíciles de controlar cuando el cliente instala |
| 2 | Cobrar por el trabajo de construir o evolucionar para un cliente (`servicio_a_medida`) | Sí | 3 | se hizo por encargo, así que hay quien pague por el trabajo; las empresas suelen contratar desarrollo y evolución | El ingreso se detiene cuando termina el proyecto: necesitas clientes nuevos todo el tiempo; Un cambio de alcance sin adenda se convierte en trabajo gratis; Depender de un cliente grande te deja vulnerable si se va |
| 3 | Licencia por período (mensual o anual), el cliente instala y renueva (`alquiler`) | Sí | 2 | el cliente instala, así que la licencia puede tener plazo y renovación | El cliente puede no renovar, y el ingreso cae sin aviso; Necesitas una forma de bloquear el uso cuando vence la licencia, y eso exige trabajo técnico; Dar soporte a varias versiones instaladas en máquinas distintas cuesta tiempo |
| 4 | Acceso continuo al software que tú alojas, cobro mensual o anual (`suscripcion`) | Sí | 1 | los sistemas web y las APIs se acceden por la red, el formato natural de la suscripción | Servidor, APIs y soporte son una cuenta tuya todos los meses, incluso con pocos suscriptores; Las cancelaciones corroen el ingreso: hay que reponer clientes siempre; Cualquier caída del servicio se convierte en un reclamo inmediato de todos los suscriptores |
| 5 | Publicar en una tienda (Google Play, App Store, Microsoft Store, Steam), venta única o suscripción dentro de la tienda, con comisión (`tienda_de_apps`) | No | 0 | las tiendas de apps distribuyen apps móviles y de escritorio | la tienda cobra comisión sobre cada venta; ver tabla en store-commissions.md; La tienda puede rechazar o retirar la app por una regla propia, y la revisión retrasa los lanzamientos; El precio queda expuesto y comparado con los competidores en la misma vitrina |

Observa que `licencia_perpetua` no recibe el riesgo "la venta única no cubre el costo mensual continuo" porque el costo mensual informado fue 0.

Si el usuario elige 1 y 2: `selected_models = ["licencia_perpetua", "servicio_a_medida"]`, `forced_models = []`, `tracks = { service: true, product: true }`. Si elige 5 y confirma "S" en "¿Quieres mantenerlo de todos modos?", `tienda_de_apps` entra en `selected_models` y en `forced_models`.
