# Schema — claim (`encorelab.claim/1`)

Una claim es **una** afirmación sobre el sistema legado, con su evidencia. Se guarda como una línea JSON en
`<output_folder>/claims/<agente>.jsonl`. El Markdown de las specs se genera desde aquí; nunca al revés.

```json
{"id": "C-auth-003",
 "unit": "auth",
 "kind": "business_rule",
 "statement": "La contraseña debe tener al menos 8 caracteres; de lo contrario login lanza 'password too short'.",
 "confidence": "confirmed",
 "source_agent": "encore-archaeologist",
 "phase": "excavacion",
 "evidence": [{"path": "src/auth/auth.service.js", "line_start": 4, "line_end": 8, "kind": "code"}],
 "tags": ["validacion"],
 "attrs": {}}
```

| Campo | Obligatorio | Valores |
|---|---|---|
| `id` | sí | `C-<unit>-NNN`; use `encorelab claims add` para que el kernel numere |
| `unit` | sí | nombre de la unidad de spec (módulo, endpoint, caso de uso…), igual al de `state.json → specs` |
| `kind` | sí | `business_rule` `requirement` `nfr` `entity` `function` `flow` `state_machine` `permission` `integration` `decision` `debt` `contract` `ui` `data` `other` |
| `statement` | sí | una oración verificable, en `doc_language`; sin "probablemente" (eso es `confidence`) |
| `confidence` | sí | `confirmed` 🟢 · `inferred` 🟡 · `gap` 🔴 |
| `evidence[]` | 🟢 exige ≥1 de `kind: code` | `path` relativo a la raíz; `line_start`/`line_end` 1-based; `kind`: `code` `artifact` `git` `user` `external`; `note` libre |
| `question` | sí si `gap` | la pregunta concreta que un humano puede responder. En piloto automático no se hace en el chat: el cacho recibe además su `encorelab decide add --claim <id>` y pasa a 🟡 por supuesto |
| `blocking` | no | `true` si el cacho impide reimplementar con fidelidad. En piloto automático no detiene el ciclo: obliga a resolverlo por supuesto con impacto `alto` |
| `attrs` | no | detalle estructurado por `kind` (p.ej. `fields` de una `entity`, `from/to/trigger` de una transición) |

## Reglas de confianza (las aplica el kernel)

- 🟢 **confirmed**: el comportamiento está explícito en el código citado (condición, constante, enum, DDL, test).
  `encorelab verify` abre `path:líneas`, calcula el hash del rango y lo sella. Si el rango no existe o cambió,
  la claim pasa a violación y se propone 🟡.
- 🟡 **inferred**: nombres, convenciones del framework, patrones repetidos, comentarios antiguos. Cite igual
  la evidencia parcial.
- 🔴 **gap**: referenciado pero no implementado, depende de configuración externa, contradice el código o vive
  en la cabeza de alguien. Siempre con `question`; `blocking: true` si bloquea.
- Ante la duda, el nivel más bajo. Una 🔴 honesta vale más que una 🟡 engañosa.

## Cómo añadir claims

Preferido (el kernel valida y sella):

```bash
encorelab claims add --agent encore-archaeologist --unit auth --kind business_rule --confidence confirmed \
  --statement "La contraseña debe tener al menos 8 caracteres" --evidence src/auth/auth.service.js:4-8 --stamp
```

Alternativa en lote: escriba las líneas JSON directamente al `.jsonl` y luego `encorelab claims lint` y `encorelab verify --stamp`.
