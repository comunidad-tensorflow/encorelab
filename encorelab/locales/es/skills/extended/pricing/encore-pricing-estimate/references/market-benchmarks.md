# Benchmarks de mercado (market-benchmarks.md)

**Versión de la tabla:** 2.0
**Fecha de referencia de los benchmarks:** 2026-05

Documenta las referencias estáticas que el agente `encore-pricing-estimate` usa para el escenario Rango de Mercado. La v2 elimina los rangos totales inventados por combinación y pasa a usar un benchmark por hora según país y seniority, derivando el total a partir del rango de horas de `effort-formula.md`.

## Disclaimer obligatorio

Los números son aproximaciones didácticas basadas en fuentes públicas y comerciales conocidas en mayo de 2026. No sustituyen una investigación regional actualizada. Muchas fuentes públicas traen salario mensual o anual, no una tarifa freelance directa. Cuando la fila deriva una tarifa freelance a partir de un salario, el campo `source_kind` debe decirlo explícitamente.

## Cómo calcular el escenario Mercado

Cada fila tiene:

```
country | seniority | currency | min_hourly | max_hourly | source_kind | source_year | sources
```

El total por feature se deriva así:

```
market_min = horas_min[complexity_class][seniority] * min_hourly
market_max = horas_max[complexity_class][seniority] * max_hourly
```

`pricing_model` cambia solo la presentación:

- `time_and_materials`: mostrar la tarifa por hora y el total estimado por horas
- `alcance_cerrado`, `sprint`, `valor_fijo_por_entrega`: mostrar el total por feature derivado por horas
- `retainer`: mostrar "rango equivalente por feature dentro de retainer"

`client_profile` no altera el número en la v2. Sin un dataset por perfil, los multiplicadores por cliente serían una invención. El estimate.md puede agregar una alerta cualitativa para microempresa, pequeña empresa o enterprise.

## Tabla v2

| country | seniority | currency | min_hourly | max_hourly | source_kind | source_year | sources |
|---|---|---:|---:|---:|---|---:|---|
| BR | junior | BRL | 40 | 80 | salary_derived_freelance_estimate | 2025-2026 | Portal Salario CAGED, Glassdoor Brasil |
| BR | mid | BRL | 70 | 130 | salary_derived_freelance_estimate | 2025-2026 | Portal Salario CAGED, Glassdoor Brasil |
| BR | senior | BRL | 100 | 200 | salary_derived_freelance_estimate | 2025-2026 | Portal Salario CAGED, Glassdoor Brasil |
| BR | staff_lead | BRL | 160 | 300 | salary_derived_freelance_estimate | 2025-2026 | Portal Salario CAGED, Glassdoor Brasil |
| BR | principal | BRL | 220 | 420 | salary_derived_freelance_estimate | 2025-2026 | Portal Salario CAGED, Glassdoor Brasil |
| US | junior | USD | 20 | 40 | freelance_platform_and_public_wage | 2024-2025 | Upwork, O*NET/BLS |
| US | mid | USD | 40 | 70 | freelance_platform_and_public_wage | 2024-2025 | Upwork, O*NET/BLS |
| US | senior | USD | 70 | 150 | freelance_platform_and_public_wage | 2024-2025 | Upwork, O*NET/BLS |
| US | staff_lead | USD | 120 | 200 | freelance_platform_and_public_wage | 2024-2025 | Upwork, O*NET/BLS |
| US | principal | USD | 160 | 260 | freelance_platform_and_public_wage | 2024-2025 | Upwork, O*NET/BLS |
| PT | junior | EUR | 25 | 45 | salary_derived_contractor_estimate | 2024-2026 | Landing.Jobs, Hays Portugal |
| PT | mid | EUR | 40 | 70 | salary_derived_contractor_estimate | 2024-2026 | Landing.Jobs, Hays Portugal |
| PT | senior | EUR | 60 | 100 | salary_derived_contractor_estimate | 2024-2026 | Landing.Jobs, Hays Portugal |
| PT | staff_lead | EUR | 90 | 140 | salary_derived_contractor_estimate | 2024-2026 | Landing.Jobs, Hays Portugal |
| PT | principal | EUR | 120 | 180 | salary_derived_contractor_estimate | 2024-2026 | Landing.Jobs, Hays Portugal |
| MX | junior | MXN | 200 | 400 | salary_derived_freelance_estimate | 2025 | Glassdoor Mexico, Computrabajo Mexico |
| MX | mid | MXN | 350 | 650 | salary_derived_freelance_estimate | 2025 | Glassdoor Mexico, Computrabajo Mexico |
| MX | senior | MXN | 600 | 1000 | salary_derived_freelance_estimate | 2025 | Glassdoor Mexico, Computrabajo Mexico |
| MX | staff_lead | MXN | 900 | 1500 | salary_derived_freelance_estimate | 2025 | Glassdoor Mexico, Computrabajo Mexico |
| MX | principal | MXN | 1200 | 2000 | salary_derived_freelance_estimate | 2025 | Glassdoor Mexico, Computrabajo Mexico |

## Aliases de seniority

```
pleno -> mid
especialista -> staff_lead
staff -> staff_lead
lead -> staff_lead
```

## Fuentes

- Portal Salario, Programador de Sistemas de Informação, CBO 317110, datos CAGED/eSocial/Empregador Web, actualizado en 2026: https://www.salario.com.br/profissao/programador-de-sistemas-de-informacao-cbo-317110/
- Glassdoor Brasil, Software Developer, rango mensual, actualizado en 2025: https://www.glassdoor.com/Salaries/br%C3%A9sil-software-developer-salary-SRCH_IL.0%2C6_IN36_KO7%2C25.htm
- O*NET Online, Software Developers 15-1252.00, salarios locales con fuente BLS 2024: https://www.onetonline.org/link/localwages/15-1252.00
- Upwork, guía de costo por hora de Software Developer, rangos entry, intermediate y expert: https://www.upwork.com/hire/software-developers/cost/
- Landing.Jobs Global Tech Talent Trends 2024: https://campaign.landing.jobs/gttt-2024
- Hays Portugal Salary Guide 2026: https://www.hays.pt/en/salary-guide/overview
- Glassdoor Mexico, Software Developer, rango mensual, actualizado en 2025: https://www.glassdoor.com/Salaries/mexico-software-developer-salary-SRCH_IL.0%2C6_IN169_KO7%2C25.htm
- Computrabajo Mexico, salarios de Developer y Desarrollador IT, actualizado en 2025: https://mx.computrabajo.com/salarios/desarrollador-it

## Reglas de fallback

1. Si `country` no está en la tabla, Mercado queda `unavailable: true`
2. Si `seniority` viene como alias, normaliza y calcula
3. Si `pricing_model` no está entre los modelos conocidos, usa la presentación de `alcance_cerrado` y registra el fallback
4. `client_profile` no altera el precio en la v2
5. `complexity_class` siempre debe existir en el size; si falta, falla con un mensaje que pida recalcular el Sizer

## Países no cubiertos en la v2

Para `country` fuera de `[BR, US, PT, MX]`, el escenario Mercado queda no disponible con la explicación:

"El rango de mercado para `<country>` aún no está documentado en esta versión de EncoreLab. Cubiertos en la v2: BR, US, PT, MX."

## Cómo extender

Para agregar un país:

1. Prefiere una fuente pública de tarifa freelance directa
2. Si usas un salario, registra `source_kind = salary_derived_freelance_estimate`
3. Cita la fuente y el año por fila
4. No agregues multiplicadores por `client_profile` sin dataset
5. Sube la `formula_version` de `market`
