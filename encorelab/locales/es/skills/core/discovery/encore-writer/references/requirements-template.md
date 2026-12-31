# [Nombre de la unit]

> Plantilla del archivo `requirements.md`. Se centra en el QUÉ hace la unit, no en el cómo.

## Visión general
[Qué es, qué problema resuelve, 2 a 3 líneas]

## Responsabilidades
- [Responsabilidad 1]
- [Responsabilidad 2]

## Reglas de negocio
- [Regla 1] 🟢
- [Regla 2] 🟡
- [Comportamiento desconocido] 🔴

## Requisitos funcionales

| ID | Requisito | Prioridad | Criterio de aceptación |
|----|-----------|-----------|------------------------|
| RF-01 | [Descripción] | Must | [Cómo validar] |
| RF-02 | [Descripción] | Should | [Cómo validar] |

## Requisitos no funcionales

| Tipo | Requisito inferido | Evidencia en el código | Confianza |
|------|--------------------|------------------------|-----------|
| Rendimiento | [ej.: timeout de 30 s en llamadas externas] | `ruta/archivo.ext:línea` | 🟢 |
| Seguridad | [ej.: autenticación obligatoria en la ruta] | `ruta/archivo.ext:línea` | 🟡 |
| Escalabilidad | [ej.: uso de caché Redis] | `ruta/archivo.ext:línea` | 🟢 |
| Disponibilidad | [ej.: reintento automático ante fallas] | `ruta/archivo.ext:línea` | 🟡 |

> Inferido a partir del código. Validar con el equipo de operaciones (revisión posterior: en piloto automático nada espera esa validación y cada requisito queda 🟡 con su evidencia).

## Criterios de aceptación

```gherkin
Dado [precondición]
Cuando [acción]
Entonces [resultado esperado]

Dado [condición de error]
Cuando [acción inválida]
Entonces [comportamiento de falla esperado]
```

## Prioridad (MoSCoW)

| Requisito | MoSCoW | Justificación |
|-----------|--------|---------------|
| [Responsabilidad principal] | Must | Ruta crítica, invocada en todo flujo |
| [Regla de negocio central] | Must | Regla de negocio sin fallback |
| [Funcionalidad secundaria] | Should | Importante, pero con alternativa |
| [Caso límite] | Could | Se activa rara vez |

> Prioridad inferida por frecuencia de llamada y posición en la cadena de dependencias.

## Trazabilidad del código

| Archivo | Función / Clase | Cobertura |
|---------|-----------------|-----------|
| `ruta/archivo.ext` | `NombreDeLaClase` | 🟢 |
