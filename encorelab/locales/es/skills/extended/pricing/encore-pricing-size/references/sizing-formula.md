# Fórmula de dimensionamiento (sizing-formula.md)

**Versión de la fórmula:** 2.0
**Versión del schema de size.json:** 1.1

Documenta el cálculo determinista que el agente `encore-pricing-size` aplica para transformar los artefactos del ciclo forward en una clase de complejidad (`S/M/L/XL/XXL`). La fórmula v2 abandona la suma lineal de pesos arbitrarios y pasa a usar T-shirt sizing basado en tasks, con un ajuste de riesgo separado.

## Fuente y criterio

EncoreLab v1 necesita una medida comprensible para un usuario no técnico, multi-engine y derivada de los archivos ya producidos en `_encore_sdd/forward/<feature>/`.

Function Points (IFPUG, ISO/IEC 20926) y COSMIC (ISO/IEC 19761) son estándares formales de medición funcional, pero exigen una clasificación especializada. Para la UX de EncoreLab, la mejor base es la estimación ágil aproximada, inspirada en Story Points y T-shirt sizing. Mike Cohn, en *Agile Estimating and Planning* (Addison-Wesley, 2005), describe las estimaciones relativas y los tamaños aproximados como prácticas de planificación ágil.

Esta fórmula no afirma que los rangos sean un estándar universal. Documenta una heurística simple de EncoreLab, basada en T-shirt sizing, y mantiene los factores de riesgo separados para evitar una falsa precisión.

## Entradas

Las entradas siguen viniendo de `metrics`:

- `tasks.total`
- `doubts.high`, `doubts.medium`, `doubts.low`, `doubts.total`
- `plan_depth`
- `principles_touched`
- `requirements.total`, usado solo como alerta de consistencia, no como driver primario

## Paso 1: clase base por cantidad de tasks

`tasks.total` es el mejor proxy de tamaño porque el ciclo forward ya dividió la feature en unidades de trabajo.

```
if tasks.total <= 0:       base_complexity_class = "S"
elif tasks.total <= 3:     base_complexity_class = "S"
elif tasks.total <= 7:     base_complexity_class = "M"
elif tasks.total <= 15:    base_complexity_class = "L"
elif tasks.total <= 30:    base_complexity_class = "XL"
else:                      base_complexity_class = "XXL"
```

## Paso 2: puntos de riesgo

El riesgo no es tamaño. Ajusta la clase hacia arriba cuando la feature tiene incertidumbre, profundidad o impacto transversal.

```
unclassified_doubts =
  max(0, doubts.total - doubts.high - doubts.medium - doubts.low)

risk_points =
  doubts.high * 2 +
  doubts.medium * 1 +
  unclassified_doubts * 1 +
  max(0, plan_depth - 3) +
  floor(len(principles_touched) / 3)
```

`doubts.low` no sube el riesgo en la v2. Una duda baja es ruido esperado del refinamiento.

## Paso 3: ajuste de riesgo

```
if risk_points <= 2:       risk_adjustment_classes = 0
elif risk_points <= 5:     risk_adjustment_classes = 1
else:                      risk_adjustment_classes = 2
```

## Paso 4: clase final

Las clases se ordenan así:

```
S=0, M=1, L=2, XL=3, XXL=4
```

```
complexity_class =
  class_from_index(min(4, index(base_complexity_class) + risk_adjustment_classes))
```

## Paso 5: size_score auxiliar

`size_score` queda solo por compatibilidad y lectura rápida. Ya no debe dirigir las horas directamente.

```
size_score_by_class:
  S:   15
  M:   35
  L:   60
  XL:  80
  XXL: 95
```

## Campos recomendados en size.json

El agente debe grabar estos campos además de los campos antiguos:

```
sizing_method = "task_tshirt_with_risk_adjustment"
base_complexity_class = <clase antes del riesgo>
risk_points = <entero>
risk_adjustment_classes = <0, 1 o 2>
size_score = <punto medio auxiliar de la clase final>
```

## Ejemplos de cálculo

### Ejemplo 1: feature pequeña (S)

```
tasks.total = 3
doubts.high = 0
doubts.medium = 0
doubts.low = 0
doubts.total = 0
plan_depth = 2
principles_touched = []

base_complexity_class = S
risk_points = 0
risk_adjustment_classes = 0
complexity_class = S
size_score = 15
```

### Ejemplo 2: feature mediana que sube a L por riesgo

```
tasks.total = 7
doubts.total = 3 (high=1, medium=2, low=0)
plan_depth = 3
principles_touched = ["non_destructive", "multi_engine", "handoff_pattern"]

base_complexity_class = M
risk_points = 1*2 + 2*1 + 0 + 0 + floor(3/3) = 5
risk_adjustment_classes = 1
complexity_class = L
size_score = 60
```

### Ejemplo 3: feature grande (XL)

```
tasks.total = 12
doubts.total = 1 (high=0, medium=1, low=0)
plan_depth = 4
principles_touched = 2

base_complexity_class = L
risk_points = 0 + 1 + 0 + 1 + 0 = 2
risk_adjustment_classes = 0
complexity_class = L
size_score = 60
```

### Ejemplo 4: feature gigante (XXL)

```
tasks.total = 31
doubts.total = 6 (high=2, medium=3, low=1)
plan_depth = 6
principles_touched = 8

base_complexity_class = XXL
risk_points = 2*2 + 3*1 + 0 + 3 + floor(8/3) = 12
risk_adjustment_classes = 2
complexity_class = XXL
size_score = 95
```

## Alertas de consistencia

Los requisitos no entran en el cálculo primario, pero pueden generar una nota:

```
if requirements.total >= 12 and tasks.total <= 3:
  notes += "Muchos requisitos para pocas tasks. Verifica si tasks.md es lo bastante granular."
```

## Límites y supuestos

1. La fórmula mide el tamaño estructural antes del coding, por lo tanto no usa LOC
2. Los tokens no se cuentan
3. `size_score` es auxiliar, no debe convertirse directamente en horas
4. XXL debe generar la recomendación de dividir el alcance antes de fijar precio o codificar
5. Si cambia el límite de una clase, subir `formula_version`
