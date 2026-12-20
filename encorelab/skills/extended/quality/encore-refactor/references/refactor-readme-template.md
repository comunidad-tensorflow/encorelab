# Registro de Calidad de Código (EncoreLab Refactor)

> GENERATED / MANAGED por el equipo Code Quality de EncoreLab. Este README guarda las políticas del registro.
> Las carpetas de contexto y los artefactos de transformación nacen bajo demanda.

## Políticas

- `control_mode`: gated
  - `gated` (predeterminado): la lectura, el análisis, la medición y la prueba de comportamiento fluyen sin aprobación. TODO paso que toca el código del proyecto pasa por un gate con diff aprobado.
  - `supervised`: el agente puede aplicar transformaciones de bajo riesgo ya probadas, avisando; el alto riesgo sigue con gate.
  - `autonomous`: aplica automáticamente lo que esté 🟢 y probado. Incluso aquí hay gate obligatorio para: eliminar código, alterar una spec vigente, enviar material a un harness externo, operaciones destructivas.
- `safety_net_policy`: require-characterization
  - `require-characterization` (predeterminado): una transformación que altera la estructura o la lógica exige una red de seguridad (pruebas existentes + caracterización) en verde antes y después.
  - `allow-unproven`: permite una transformación sin red, siempre rebajada a 🔴 y marcada en el registro como sin prueba mecánica.

## Invariante del registro

Ninguna transformación altera el comportamiento observable. Lo que no prueba preservación se detiene en el gate. Toda transformación aplicada es reversible mediante el diff guardado.

## Estructura

```
_encore_refactor/
  README.md                         (este archivo)
  <contexto>/                        (feature, módulo o caso de uso)
    opportunities/                   (oportunidades detectadas, una por archivo)
    transformations/
      OPP-<fecha>-<sufijo>-<slug>/
        plan.html                    (informe visual del plan, antes de tocar archivos)
        safety-net/                  (pruebas de caracterización + resultado verde/rojo)
        before-after/                (evidencia: medición, prueba de equivalencia, prueba de muerte)
        CHG-NNN.diff                 (diffs aplicados, fuente de reversión)
        transformation.md            (registro conforme a opportunity-schema.md)
    generated/                       (index y catalog regenerables, nunca editados a mano)
```
