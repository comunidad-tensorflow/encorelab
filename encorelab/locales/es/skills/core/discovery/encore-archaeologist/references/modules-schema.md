# Schema — .encorelab/context/modules.json

Formato de origen, queda como guía. En EncoreLab nadie escribe este archivo: el análisis por unidad va en
`_encore_sdd/code-analysis.md` y en las claims, que es lo que usan el Detective, el Arquitecto y el Redactor.

## Estructura completa

```json
{
  "generated_at": "2026-04-26T11:00:00Z",
  "modules": [
    {
      "name": "auth",
      "path": "src/modules/auth",
      "purpose": "Autenticación y autorización de usuarios",
      "primary_files": [
        "src/modules/auth/auth.service.ts",
        "src/modules/auth/auth.controller.ts"
      ],
      "functions": [
        {
          "name": "login",
          "file": "src/modules/auth/auth.service.ts",
          "params": ["email: string", "password: string"],
          "returns": "Promise<AuthToken>",
          "confidence": "confirmed"
        }
      ],
      "entities": [
        {
          "name": "User",
          "fields": [
            { "name": "id", "type": "string", "required": true },
            { "name": "email", "type": "string", "required": true },
            { "name": "password_hash", "type": "string", "required": true },
            { "name": "role", "type": "UserRole", "required": true }
          ],
          "confidence": "confirmed"
        }
      ],
      "business_rules": [
        {
          "description": "La contraseña debe tener mínimo 8 caracteres",
          "location": "src/modules/auth/auth.service.ts:45",
          "confidence": "confirmed"
        }
      ],
      "dependencies": ["users", "notifications"],
      "algorithms": [],
      "complexity": "medium"
    }
  ]
}
```

## Niveles de confianza

| Valor | Equivalente | Significado |
|-------|-------------|-------------|
| `"confirmed"` | 🟢 | Extraído directamente del código |
| `"inferred"` | 🟡 | Basado en patrones |
| `"unknown"` | 🔴 | No determinable |

## Campos obligatorios por módulo

`name`, `path`, `purpose`, `primary_files`

## Nota

Guarda el checkpoint con `encorelab state checkpoint encore-archaeologist modulo=<nombre>` después de cada módulo analizado, antes de iniciar el siguiente (`.encorelab/state.json` no se edita a mano).
