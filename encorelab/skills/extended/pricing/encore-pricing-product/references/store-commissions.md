# Catálogo de comisiones de tiendas de apps

**Versión de la tabla:** 1.0
**Fecha de referencia:** 2026-05

Catálogo estático usado por el agente `encore-pricing-product` para descontar la comisión de la tienda en el cálculo de punto de equilibrio del modelo `tienda_de_apps`. También lo lee `encore-pricing-advisor` para citar la comisión con fuente y fecha en vez de citarla de memoria.

## Cómo leer este archivo

Cada tienda tiene:

- `store`: clave canónica grabada en `advisor.store_choice.store` y en `product.models[].store`
- `nombre`: nombre amigable usado en el chat
- `commission_percent (por_defecto)`: porcentaje que el product usa sin preguntar
- `rangos y excepciones conocidas`: situaciones en que el porcentaje real difiere del estándar; aparecen en el product.md como nota
- `source`: página oficial de la tienda consultada en la fecha de referencia

## Disclaimer obligatorio

Los porcentajes registrados aquí son una aproximación basada en las páginas oficiales conocidas en la fecha de referencia. Los porcentajes cambian según región, regulación y rango de ingresos. Validar en la página oficial antes de decidir.

El agente debe repetir el disclaimer al mostrar la comisión durante la entrevista y en el pie del `product.md`.

## Tabla

| store | nombre | commission_percent (por_defecto) | rangos y excepciones conocidas | source |
|---|---|---:|---|---|
| google_play | Google Play | 15 | 15% sobre el primer millón de USD por año por desarrollador, 30% por encima; suscripciones 15%; puede variar por región y regulación | Google Play Console Help, "Service fees": https://support.google.com/googleplay/android-developer/answer/112622 |
| app_store | Apple App Store | 30 | 15% en el Small Business Program (hasta 1 millón de USD por año) y para suscripciones después del primer año; términos alternativos en la UE | Apple Developer, App Store Small Business Program: https://developer.apple.com/app-store/small-business-program/ |
| microsoft_store | Microsoft Store (Windows) | 15 | 15% para apps, 12% para juegos; 0% cuando la app usa un sistema de pago propio | Microsoft Learn, publicación en Microsoft Store: https://learn.microsoft.com/en-us/windows/apps/publish/ |
| steam | Steam | 30 | 25% por encima de 10 millones de USD y 20% por encima de 50 millones de USD de ingresos acumulados del título | Steamworks Documentation, Steam Distribution Agreement: https://partner.steamgames.com/doc/gettingstarted/onboarding |
| otra | Otra tienda | null | el usuario lo informa | no aplica |

## Cómo usa el product la tabla

1. Busca la fila de `advisor.store_choice.store`
2. Usa `commission_percent (por_defecto)` sin preguntar y muestra al usuario el porcentaje, la fuente y la fecha de referencia
3. Copia las excepciones conocidas al product.md como nota del modelo
4. Si `store = otra`, o la fila no existe, pregunta "¿Cuál es la comisión de la tienda en porcentaje?"
5. Si la fecha de referencia de esta tabla tiene más de 12 meses respecto de la fecha de hoy que conoce la sesión, ofrece ejecutar `encore-pricing-research` con kind `store_commission` (opcional, S/N). Si el usuario acepta y la investigación vuelve con valor, muestra el rango investigado (`rango_min` a `rango_max`) y pregunta qué porcentaje usar; Enter usa `rango_max`, que es el porcentaje sin programa especial. El valor elegido reemplaza al estándar y `commission_source` apunta al archivo de research

## Fuentes oficiales

- Google Play Console Help, Service fees: https://support.google.com/googleplay/android-developer/answer/112622
- Apple Developer, App Store Small Business Program: https://developer.apple.com/app-store/small-business-program/
- Microsoft Learn, Publish Windows apps and games (Microsoft Store): https://learn.microsoft.com/en-us/windows/apps/publish/
- Steamworks Documentation, Onboarding y Steam Distribution Agreement: https://partner.steamgames.com/doc/gettingstarted/onboarding

## Cómo extender

1. Agrega una fila a la tabla con clave canónica en snake_case, sin espacios
2. Registra el porcentaje estándar sin programa especial ni adhesión; los programas de descuento entran como excepción
3. Lista los rangos y excepciones conocidas en una frase
4. Cita la página oficial de la tienda con URL
5. Actualiza la fecha de referencia al inicio del archivo cuando revalides todos los porcentajes
6. No llames al porcentaje tasa contractual exacta: es una aproximación para presupuesto
7. Si la nueva tienda debe pasar a ser una opción del advisor, agrega la clave en la pregunta "¿En qué tienda?" de `encore-pricing-advisor`, manteniendo la misma grafía de la columna `store`
