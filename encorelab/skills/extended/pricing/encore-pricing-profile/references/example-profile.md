# Perfil de Cobro

**Creado en:** 2026-05-06 14:32 UTC
**Versión del schema:** 1.1

## Identificación

| Campo | Valor |
|---|---|
| País | Brasil (BR) |
| Moneda local | Real Brasileño (BRL) |
| Seniority | senior |

## Costo directo

| Campo | Valor |
|---|---|
| Modo de tarifa por hora | Derivado |
| Ingreso mensual neto deseado | 12.000,00 BRL |
| Horas facturables por mes | 120 |
| Tarifa por hora calculada | 100,00 BRL/h |

## Markup e impuestos

| Campo | Valor |
|---|---|
| Markup de proyecto | 35% |
| Régimen tributario | Simples Nacional, servicios de TI |
| Factor aproximado | 15% |
| Tipo de factor | effective_reserve_estimate |
| Fuente del factor | Receita Federal, Simples Nacional, anexos y factor R |
| Incluye impuesto destacado | Sí |
| Aviso de traslado | Sí |
| Confianza en el régimen | Alta, elección explícita |

## Modelo comercial

| Campo | Valor |
|---|---|
| Modelos de cobro | alcance_cerrado, time_and_materials |
| Perfil de cliente | pequena_empresa |
| Cobro en moneda extranjera | No |

## Disclaimer

El factor de impuesto registrado es una reserva aproximada para presupuesto, no una tasa legal exacta. La validación tributaria real es responsabilidad del contador del usuario. Este archivo contiene datos financieros sensibles. Se recomienda agregar `_encore_sdd/_pricing/profile.json` y `_encore_sdd/_pricing/profile.md` al `.gitignore` antes de hacer commit.
