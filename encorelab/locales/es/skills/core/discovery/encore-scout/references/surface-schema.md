# Schema — .encorelab/context/surface.json

Formato de origen, queda como guía. En EncoreLab nadie escribe este archivo: su lugar lo ocupa `.encorelab/facts.json`, que
genera `encorelab facts` y que leen los demás agentes como fuente de contexto estructurado.

## Estructura completa

```json
{
  "generated_at": "2026-04-26T10:00:00Z",
  "project_root": "/ruta/del/proyecto",
  "languages": [
    { "name": "TypeScript", "extensions": [".ts", ".tsx"], "file_count": 142 },
    { "name": "JavaScript", "extensions": [".js", ".mjs"], "file_count": 23 }
  ],
  "primary_language": "TypeScript",
  "frameworks": [
    { "name": "Next.js", "version": "14.2.0", "source": "package.json" },
    { "name": "Prisma", "version": "5.10.0", "source": "package.json" }
  ],
  "package_manager": "npm",
  "entry_points": [
    { "path": "src/app/layout.tsx", "type": "app_entry" },
    { "path": "src/server.ts", "type": "server_entry" }
  ],
  "config_files": [
    "next.config.js", ".env.example", "tsconfig.json"
  ],
  "ci_cd": [
    ".github/workflows/deploy.yml"
  ],
  "docker": {
    "dockerfile": "Dockerfile",
    "compose": "docker-compose.yml"
  },
  "database_hints": [
    { "path": "prisma/schema.prisma", "type": "prisma_schema" },
    { "path": "prisma/migrations/", "type": "migrations_dir" }
  ],
  "test_framework": "Jest",
  "test_file_count": 47,
  "modules": [
    "auth", "orders", "payments", "users", "notifications"
  ],
  "total_files": 312,
  "organization_suggestion": {
    "granularity": "module",
    "rationale": "La estructura de carpetas de primer nivel está organizada por dominio: auth/, orders/, payments/, users/, notifications/.",
    "signals": [
      { "type": "top_level_domain_folders", "evidence": ["src/auth/", "src/orders/", "src/payments/"] }
    ],
    "features": []
  }
}
```

## Campos obligatorios

`generated_at`, `languages`, `primary_language`, `frameworks`, `entry_points`, `modules`, `organization_suggestion`

## Campos opcionales

Todos los demás: incluye solo lo que se encuentre.

## Campo `organization_suggestion`

Sugerencia de cómo organizar las specs de este proyecto. La lee el orquestador EncoreLab para premarcar la opción por defecto en el menú de organización de las specs. En piloto automático no hay menú: la `granularity` sugerida se adopta tal cual y el `rationale` es el porqué de la decisión registrada con `encorelab decide add`.

### Subcampos

| Campo | Tipo | Obligatorio | Descripción |
|-------|------|-------------|-----------|
| `granularity` | string | sí | Uno de: `module`, `use-case`, `endpoint`, `hybrid`, `feature`, `custom`. El Scout nunca sugiere `custom`; ese valor solo viene de la elección del usuario. En piloto automático ningún agente lo elige ni pregunta por él: solo se usa si ya estaba en el estado. |
| `rationale` | string | sí | Frase corta que explica por qué se eligió esa granularidad. Aparece en el menú como "Razón:" del Scout. |
| `signals` | array | sí | Lista de las señales detectadas que llevaron a la sugerencia. Cada ítem tiene `type` y `evidence` (lista de rutas). Puede estar vacía cuando se usa el fallback `feature`. |
| `features` | array | sí cuando `granularity = "feature"` | Lista de nombres de features descubiertas por el Scout. Cada nombre se convierte en una carpeta de primer nivel. |

### Heurísticas para definir `granularity`

| Señal detectada | `granularity` sugerida |
|-----------------|------------------------|
| Enrutamiento centralizado (`routes.*`, `urls.py`, `*Controller.cs`, `@RestController`) | `endpoint` |
| Carpetas de primer nivel con nombres de dominio (`auth/`, `orders/`, `payments/`) | `module` |
| Specs Gherkin / E2E orientadas al comportamiento (`features/*.feature`, `*.spec.*` BDD) | `use-case` |
| Múltiples señales coexistiendo con peso parecido | `hybrid` |
| Ninguna señal clara de organización | `feature` (fallback; rellena `features` con lo que se haya podido extraer) |

### Inmutabilidad

La `granularity` decidida se guarda una vez en `.encorelab/state.json` → `specs`, con `encorelab state specs --granularity <elección>`. Si `encorelab facts` vuelve a correr, la sugerencia puede cambiar (el legado pudo haber cambiado), pero lo decidido NO se cambia solo.

## Nota

Usa este schema como guía. Si un campo no aplica al proyecto, omítelo, excepto los obligatorios listados arriba.
