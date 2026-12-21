# Schema — paridad (`encorelab.parity/1`)

Escenarios ejecutables que prueban que una reimplementación se comporta igual que el legado. Archivo:
`<output_folder>/migration/parity.json`. Lo escribe el Inspector; lo ejecuta `encorelab parity`.

```json
{
  "schema": "encorelab.parity/1",
  "sides": {
    "legacy": {"cmd": ["node", "cli.js"], "cwd": "."},
    "target": {"cmd": ["python3", "-m", "shop"], "cwd": "target"}
  },
  "scenarios": [
    {"id": "P-009",
     "title": "Redondeo del descuento: 5494,5 → 5495",
     "claims": ["C-pricing-007"],
     "input": {"op": "quote", "order": {"items": [{"sku": "A", "price": 9990, "qty": 11}], "region": "RM"}},
     "expect": {"discount": 5495, "total": 124230}}
  ]
}
```

| Campo | Regla |
|---|---|
| `sides.<nombre>.cmd` | comando como lista; recibe `input` por stdin y debe imprimir **un** objeto JSON |
| `sides.<nombre>.cwd` | relativo a la raíz del proyecto; opcional `env`, `timeout` (s) |
| `scenarios[].id` | único, `P-NNN` |
| `claims` | IDs de las claims que el escenario prueba; alimenta la cobertura |
| `sides` (opcional) | lista de lados donde aplica el escenario. Úsalo para un **cambio intencional** (ruta `rebuild` o un encore): p.ej. `["target"]` con la regla nueva aprobada por el usuario; el escenario viejo del legado se conserva con `["legacy"]`. En piloto automático el cambio intencional vale solo si sale del brief (objetivo, idea o propuesta aceptada) y se registra con `encorelab decide add --impact alto` citando el escenario `P-NNN`; en `shift` y `evoluciona` no se cambia comportamiento por iniciativa propia |
| `expect` | subconjunto de la respuesta: cada clave presente debe coincidir (objetos recursivos, listas completas, `true` ≠ `1`) |

Comandos: `encorelab parity` (todos los lados) · `--side legacy` · `--side target` · `--json`.
Salida: `.encorelab/parity-report.json` y `<output_folder>/migration/parity-report.md`, con la cobertura de claims de
comportamiento (`business_rule`, `requirement`, `state_machine`, `flow`, `contract`) que tienen al menos un escenario.

Buenas prácticas: un escenario por regla y uno por cada borde (límite exacto, mitad de redondeo, valor vacío, orden de
validaciones); los casos de redondeo, zona horaria, codificación y precisión decimal son los que más fallan al cambiar de lenguaje.
