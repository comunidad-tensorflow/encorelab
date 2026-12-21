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
| `sides.<nombre>.cmd` | comando como lista; recibe `input` por stdin y debe imprimir **un** objeto JSON. `python3` y `python` valen igual: si el que escribiste no está en el computador, el kernel usa el otro (o el Python con el que corre encorelab) y lo avisa en el informe |
| `sides.<nombre>.cwd` | relativo a la raíz del proyecto; opcional `env`, `timeout` (s) |
| `sides.<nombre>.encoding` (opcional) | codificación en la que el lado **escribe** su salida, si no es UTF-8: `"cp1252"`, `"cp850"`, `"utf-16"`… (cualquiera que Python conozca; una que no conozca es un error de `parity.json`) |
| `scenarios[].id` | único, `P-NNN` |
| `claims` | IDs de las claims que el escenario prueba; alimenta la cobertura |
| `sides` (opcional) | lista de lados donde aplica el escenario. Úsalo para un **cambio intencional** (ruta `rebuild` o un encore): p.ej. `["target"]` con la regla nueva aprobada por el usuario; el escenario viejo del legado se conserva con `["legacy"]`. En piloto automático el cambio intencional vale solo si sale del brief (objetivo, idea o propuesta aceptada) y se registra con `encorelab decide add --impact alto` citando el escenario `P-NNN`; en `shift` y `evoluciona` no se cambia comportamiento por iniciativa propia |
| `expect` | subconjunto de la respuesta: cada clave presente debe coincidir (objetos recursivos, listas completas, `true` ≠ `1`) |

## Texto y codificación

- El kernel envía `input` como JSON en ASCII (los demás caracteres van como `\uXXXX`): cualquier lector de JSON
  recibe el mismo texto, lea su entrada en la codificación que la lea.
- La salida del lado se lee como UTF-8. Si no es UTF-8 válido, en Windows se lee con la página de códigos del sistema
  (lo que escribe por una tubería una JVM o un programa nativo); en macOS y Linux cada byte ilegible queda como el
  carácter de reemplazo (U+FFFD) y la corrida sigue. Si el lado escribe en otra codificación, decláralo con `encoding`.
- A un lado escrito en Python el kernel le fija `PYTHONIOENCODING=utf-8`, salvo que el lado defina otra cosa en `env`.
- `parity.json` puede estar guardado en UTF-8 (con o sin BOM) o en UTF-16, que es lo que dejan el Bloc de notas y
  PowerShell 5.1.

## Comandos

| Comando | Qué es | ¿Sirve para la entrega? |
|---|---|---|
| `encorelab parity` | corrida completa: todos los lados de `sides` | sí, es la única que cuenta |
| `encorelab parity --side legacy` · `--side target` | comprobación parcial de un lado, para avanzar tarea a tarea | no: la compuerta de entrega la rechaza |

`--json` imprime el informe. `--file <ruta>` usa otro archivo de escenarios.

- **Corrida completa.** Queda en verde solo si corrieron todos los lados y pasan todos los escenarios. Un lado que no
  se pudo ejecutar (falta `node`, falta `java`) deja la paridad en rojo aunque el otro pase todo: sin él no se comparó
  nada. Código de salida 0 en verde, 1 en rojo.
- **Comprobación parcial (`--side`).** Vale para ese lado y el kernel la marca como parcial (`✓ parcial`; código de
  salida 0 si ese lado pasa). Los escenarios que son solo del otro lado (su clave `sides`) no cuentan como fallo: se
  listan como no aplicables. Las hipótesis con métrica `parity.*` no se miden con una corrida parcial ni con un lado
  omitido: quedan sin concluir hasta la corrida completa.
- **`parity.json` mal escrito** (no es JSON, a un escenario le falta `id`, `input` o `expect`, o sus `sides` no nombran
  ningún lado definido, un `encoding` desconocido): una línea con el motivo y código de salida 2. No se escribe
  informe.

## Informe

Salida: `.encorelab/parity-report.json` y `<output_folder>/migration/parity-report.md`, con la cobertura de claims de
comportamiento (`business_rule`, `requirement`, `state_machine`, `flow`, `contract`) que tienen al menos un escenario.

| Campo de `parity-report.json` | Significado |
|---|---|
| `ok` | `true` solo si corrieron todos los lados pedidos y pasan todos los escenarios |
| `reasons` | por qué no está en verde: lados omitidos y cuántos escenarios fallan. Vacío si `ok` |
| `sides_run` · `sides_skipped` | lados que corrieron · lados que no, con el motivo |
| `sides_requested` | los lados pedidos con `--side`; `null` en una corrida completa |
| `partial` | `true` si la corrida dejó fuera algún lado de `parity.json` a propósito (`--side`). Un informe parcial no pasa la compuerta de entrega |
| `sides_fallback` | lados que corrieron con otro intérprete de Python que el escrito en `cmd`, y cuál se usó |
| `not_applicable` | en una corrida parcial, ids de los escenarios que son solo del otro lado |
| `scenarios` · `passed` · `failed` | escenarios que corrieron (sin los no aplicables), cuántos pasan y cuántos fallan |
| `results[]` | por escenario: resultado en cada lado (`passed`, `diffs` o `error`, `ms`) y `divergent` si los lados responden distinto |

Buenas prácticas: un escenario por regla y uno por cada borde (límite exacto, mitad de redondeo, valor vacío, orden de
validaciones); los casos de redondeo, zona horaria, codificación y precisión decimal son los que más fallan al cambiar de lenguaje.
