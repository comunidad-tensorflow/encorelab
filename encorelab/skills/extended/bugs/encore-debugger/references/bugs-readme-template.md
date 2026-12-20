# Registro de Bugs (EncoreLab Bugs)

> Generado por EncoreLab el {{DATA}}. Este archivo es el contrato del registro de bugs de este proyecto.
> Source of truth: cada `<contexto>/bugs/<ID>/bug.md`. Todo lo que está en `generated/` es proyección regenerable.

## Configuración del proyecto

```yaml
closure_policy: {{CLOSURE_POLICY}}   # local-software | package | production-service
control_mode: gated                  # supervised | gated | autonomous
```

- `closure_policy` define qué exige "resuelto":
  - `local-software`: pruebas de regresión pasando + veredicto de spec
  - `package`: lo anterior + merge + versión corregida publicada (+ backports requeridos)
  - `production-service`: lo anterior + entrega + ventana de observación sin recurrencia
- `control_mode: gated` (por defecto): la lectura, la reproducción aislada y el diagnóstico fluyen sin aprobación;
  hay gate obligatorio para aplicar pruebas, aplicar el change set, alterar la spec efectiva, usar un harness
  externo con acceso al proyecto y cualquier operación destructiva.

## Estructura

Los bugs se agrupan por **contexto** (feature, módulo o caso de uso, en el lenguaje de quien reporta). Cada contexto es una carpeta agregadora con TODO lo de esa área: bugs, inspecciones y vistas. La carpeta nace bajo demanda, cuando se reporta el primer problema del área; nada se crea vacío.

```text
_encore_bugs/
├── README.md                    este contrato
├── taxonomy.yaml                vocabulario controlado de area/module/feature
└── <contexto>/                  ej.: sistema-de-credito/, carrito-de-compras/
    ├── bugs/BUG-<data>-<sufixo>-<slug>/   carpeta única del bug (dirección INMUTABLE, nunca se mueve)
    │   ├── bug.md               registro canónico
    │   ├── evidence/  ├── debate/  └── fix/
    ├── inspections/<barrido>/ informes del peinado fino del contexto
    └── generated/               vistas del contexto, regeneradas por /encore-debugger-graph
```

## Ciclo de vida

`status`: `open` → `active` → `resolved`. `phase` detalla la etapa dentro de `active`
(mitigating, reproducing, diagnosing, testing, patching, delivering, observing, awaiting-human).
El bloqueo es una condición (`blocking:`), nunca un status. Todo cierre tiene `resolution_kind`.

**Candado de cierre:** al satisfacerse la closure policy, el bug recibe `DONE.md` en la carpeta y pasa a ser
SOLO LECTURA para todos los agentes. Reapertura: quitar el candado conscientemente, o registrar un
bug nuevo con `regression-of`. La lista de los bloqueados aparece en el `graph.html` del contexto (vista
derivada, sin edición manual).

## Regla de trazabilidad

Todo bug DEBE identificar:

1. La sección de spec que define el comportamiento esperado (spec efectiva = original + adendos vigentes).
   Sin spec, el bug lleva el label `spec-gap` y la brecha se trata antes de la resolución.
2. El código afectado (dónde aparece) y, tras la investigación, la causa raíz (dónde nació), con estado
   epistemológico y evidencias.
3. Las pruebas de reproducción y de regresión.

Un bug NO puede quedar `resolved: fixed` con `traceability.specs`, `root_cause` (confirmed) o
`regression_tests` vacíos.

## Protocolo de los agentes

1. Registrar (`/encore-debugger`) NUNCA corrige. Corregir (`/encore-debugger-fix`) sigue dos gates de
   aprobación con diff (pruebas que fallan; change set que hace pasar las pruebas).
2. La spec original NUNCA se edita. El cambio de spec se convierte en un adendo versionado e inmutable en
   `<output_folder>/addenda/bug-<ID>-vNNN.md`, con la decisión humana registrada.
3. El diff del código y el diff/adendo de la spec quedan registrados JUNTOS en la Resolution del bug.
4. Los bugs con `visibility: restricted` quedan fuera de las vistas y nada explotable va a un harness externo.
5. La relación y la causa raíz tienen estado epistemológico: una hipótesis no es un hecho.

## Convenciones

- ID canónico: `BUG-<YYYYMMDD>-<sufixo>` (merge-safe). `display_number` es un apodo humano.
- Referencias siempre por ID; las vistas resuelven la ruta.
- Evidencias en `evidence/`, nunca logs gigantes dentro del Markdown.
- Schema completo: ver `bug-schema` en la documentación de EncoreLab (agents/encore-debugger/references/).
