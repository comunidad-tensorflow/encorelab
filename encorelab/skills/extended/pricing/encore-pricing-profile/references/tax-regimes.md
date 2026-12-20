# Catálogo de regímenes tributarios

Catálogo extensible usado por el agente `encore-pricing-profile` para mapear el régimen tributario declarado por el usuario a un `tax_factor` aproximado. Los factores son reservas didácticas para presupuesto, no tasas legales exactas.

## Cómo leer este archivo

Cada régimen tiene:

- `key`: clave canónica grabada en `profile.json`
- `country`: código ISO 3166-1 alpha-2 o `INTL`
- `name_es`: nombre amigable usado en el chat (el nombre del campo se conserva por compatibilidad; el contenido va en español)
- `tax_factor`: factor aproximado aplicado sobre el costo directo
- `tax_factor_kind`: `effective_reserve_estimate`, `statutory_proxy` o `not_computed`
- `includes_vat`: si combina impuesto sobre la renta/contribución con VAT/IVA/ISS destacado
- `vat_pass_through_warning`: si el estimate debe avisar que parte del impuesto puede trasladarse al cliente
- `tax_factor_source`: fuente pública o descripción de la base
- `notes_es`: observación corta para el usuario (el nombre del campo se conserva por compatibilidad; el contenido va en español)

## Disclaimer obligatorio

Los factores registrados aquí son aproximaciones didácticas basadas en referencias públicas conocidas en 2026-05. No sustituyen la orientación contable. La precisión depende de deducibles, municipio, rango de ingresos, CNAE, encuadre, retenciones, tratados internacionales y reglas vigentes al momento de emitir la factura.

El agente debe repetir el disclaimer durante la entrevista y en el pie de `profile.md`.

## Brasil (BR)

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| MEI | Microemprendedor Individual (MEI) | 0.06 | effective_reserve_estimate | true | true | Portal do Empreendedor y reglas públicas del DAS-MEI | Reserva simplificada. El MEI suele tener un DAS fijo y un límite de ingresos. La actividad de software puede requerir validar el encuadre. |
| simples_servicos | Simples Nacional, servicios de TI | 0.15 | effective_reserve_estimate | true | true | Receita Federal, Simples Nacional, anexos y factor R | Reserva media. La tasa real depende del anexo, RBT12, factor R, ISS y retenciones. |
| lucro_presumido | Lucro Presumido, servicios | 0.165 | effective_reserve_estimate | true | true | Receita Federal, IRPJ, CSLL, PIS, COFINS e ISS | Reserva combinada para servicios. Validar el ISS municipal y las retenciones. |
| autonomo_pf | Persona física autónoma, carnê-leão | 0.275 | effective_reserve_estimate | false | false | Receita Federal, IRPF progresivo e INSS | Reserva para profesional senior. La tasa efectiva varía según las deducciones y la contribución previsional. |

## Estados Unidos (US)

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| self_employed_1099 | Self-Employed, 1099, sole proprietor | 0.30 | effective_reserve_estimate | false | false | IRS, self-employment tax y federal income tax | Reserva combinada. No incluye state tax ni deducciones específicas. |
| s_corp_llc | S-Corp o LLC con S-Corp election | 0.22 | effective_reserve_estimate | false | false | IRS, payroll tax, reasonable salary y distributions | Reserva simplificada. Requiere contador para el salario razonable y las distribuciones. |

## Portugal (PT)

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| pt_simplificado | Categoría B, régimen simplificado | 0.21 | effective_reserve_estimate | true | true | Autoridade Tributária, IRS Categoria B, IVA y Segurança Social | Reserva combinada. El IVA puede destacarse y trasladarse al cliente. |
| pt_organizada | Categoría B, contabilidad organizada | 0.18 | effective_reserve_estimate | true | true | Autoridade Tributária, contabilidad organizada | Reserva simplificada. Los costos reales pueden reducir la base imponible. |

## México (MX)

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| mx_resico | Régimen Simplificado de Confianza (RESICO) | 0.10 | effective_reserve_estimate | true | true | SAT, RESICO PF e IVA | Reserva combinada. El ISR puede ser bajo, pero el IVA puede aplicar según el caso. |
| mx_actividad_empresarial | Actividad Empresarial y Profesional (PF) | 0.20 | effective_reserve_estimate | true | true | SAT, ISR progresivo e IVA | Reserva simplificada para profesional independiente. |

## Internacional (INTL)

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| intl_freelance_no_withhold | Freelance internacional, cliente sin retención | 0.00 | not_computed | false | false | Depende del país del prestador | El cliente paga bruto. Usa el régimen nacional del prestador para el impuesto real. |
| intl_freelance_with_withhold | Freelance internacional, cliente retiene en la fuente | 0.15 | effective_reserve_estimate | false | false | Tratados bilaterales y reglas locales | La retención real depende del tratado y del país del cliente. |

## Otro

| key | name_es | tax_factor | tax_factor_kind | includes_vat | vat_pass_through_warning | tax_factor_source | notes_es |
|---|---|---:|---|---|---|---|---|
| outro | Otro régimen, no listado | 0.00 | not_computed | false | false | Usuario informó un régimen no catalogado | Impuesto no computado. El estimate debe avisar que el cálculo queda a cargo del contador. |

## Regímenes esenciales para futuras regiones

No habilites estos países como cubiertos en el escenario Mercado sin catalogar los regímenes mínimos:

| country | regímenes esenciales |
|---|---|
| GB | sole_trader_self_assessment, limited_company |
| DE | freiberufler, gewerbe_einzelunternehmen, gmbh |
| ES | autonomo_estimacion_directa_simplificada, autonomo_estimacion_directa_normal, sociedad_limitada |
| AR | monotributo, responsable_inscripto |
| CO | regimen_simple, regimen_ordinario_persona_natural, sociedad |

Fuentes oficiales verificadas:

- UK GOV.UK, sole trader y limited company: https://www.gov.uk/set-up-business/sole-trader.html
- Alemania, portal administrativo federal, registro fiscal: https://verwaltung.bund.de/leistungsverzeichnis/EN/leistung/99102019120000/herausgeber/HH-S1000020010000009790/region/020000000000
- España, Agencia Tributaria, regímenes de determinación del rendimiento: https://sede.agenciatributaria.gob.es/Sede/irpf/empresarios-individuales-profesionales/regimenes-determinar-rendimiento-actividad.html
- Argentina ARCA, Monotributo: https://www.afip.gob.ar/monotributo/
- Colombia DIAN, Régimen Simple de Tributación: https://micrositios.dian.gov.co/regimen-simple-tributacion/

## Sugerencia de régimen por defecto por país

Cuando el usuario responde "no sé", el agente sugiere el valor por defecto de abajo y marca `tax_regime_confidence = "low"`:

| country | régimen por defecto sugerido |
|---|---|
| BR | simples_servicos |
| US | self_employed_1099 |
| PT | pt_simplificado |
| MX | mx_resico |
| Otro país | sin sugerencia, pedir elección explícita |

## Cómo extender

1. Agrega la sección del país con la misma tabla
2. Cita una fuente pública
3. Marca si el factor incluye VAT, IVA o impuesto destacado
4. No llames `tax_factor` a una tasa legal
5. Actualiza el schema si se necesitan campos nuevos
