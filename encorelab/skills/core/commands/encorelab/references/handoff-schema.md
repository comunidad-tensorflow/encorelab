# Schema — handoff (`encorelab.handoff/1`)

Ningún agente termina con "listo". Entrega un paquete que otro agente, otra sesión u otro engine puede
retomar sin leer la conversación. Se guarda en `<output_folder>/handoffs/<NNN>-<agente>.json`.

```json
{
  "schema": "encorelab.handoff/1",
  "agent": "encore-archaeologist",
  "phase": "excavacion",
  "status": "completed",
  "summary": "Analizados 3 módulos (auth, orders, payments): 41 claims, 2 cachos bloqueantes en payments (timeout y reintentos no visibles en código).",
  "artifacts": ["_encore_sdd/code-analysis.md", "_encore_sdd/claims/encore-archaeologist.jsonl"],
  "claims_file": "_encore_sdd/claims/encore-archaeologist.jsonl",
  "claims_added": 41,
  "verification": {"command": "encorelab verify --stamp", "result": "passed", "evidence": "41 claims · 39 evidencias ok · 0 violaciones"},
  "open_questions": ["¿La pasarela de pagos reintenta? No hay código de retry en src/payments."],
  "risks": ["payments depende de una variable PAYMENT_URL que no está en .env.example"],
  "unresolved": [],
  "run": ["cd _encore_next", "npm install", "npm start"],
  "next": {"agent": "encore-detective", "reason": "módulos analizados; faltan reglas implícitas y ADRs"},
  "usage": {"engine": "claude-code", "model": "claude-opus-5-5", "tokens_in": 182000, "tokens_out": 21000, "seconds": 640}
}
```

| Campo | Regla |
|---|---|
| `status` | `completed` · `partial` · `blocked` |
| `summary` | ≥ 20 caracteres, qué se hizo y qué quedó; "done" se rechaza |
| `artifacts` | rutas relativas que **existen**; `completed` exige al menos una |
| `verification.result` | `completed` exige `passed`, o `n/a` con `evidence` que explique por qué no aplica |
| `unresolved` | si no está vacío, el status es `partial`, no `completed` |
| `blocked` | exige `open_questions` o `risks` |
| `next.agent` | agente siguiente, `human` o `none`. En piloto automático `human` (y `status: blocked`) solo al aterrizar ante un tope que impide avanzar, nunca para pedir una decisión o un insumo |
| `run` | opcional, en la entrega: los comandos para ejecutar el producto desde la raíz del proyecto (un texto o una lista de textos). El kernel los muestra en la tarjeta del ciclo |
| `usage` | opcional: lo que el engine reporte (tokens, segundos, modelo). `encorelab metrics` lo suma por agente: es la métrica de costo del paper |

Validación: `encorelab handoff validate <archivo>` (código de salida 1 si hay problemas).
El orquestador cierra la fase con `encorelab state advance --handoff <archivo>`.

Con lo que trae el handoff (`summary`, `artifacts`, `claims_added`, `open_questions`, `risks`, `unresolved`, `usage`,
`run`) y lo que consta en disco, el kernel arma la tarjeta que se muestra en pantalla al cerrar la fase, la etapa y el
ciclo. Por eso el `summary` se escribe para la persona: qué se hizo y qué quedó, en una o dos frases completas.
