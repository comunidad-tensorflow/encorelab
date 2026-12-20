<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Flujo Extract

Identifica patrones, componentes y design tokens reutilizables, y luego extráelos y consolídalos en el design system para su reutilización sistemática.

## Paso 1: Descubrir el design system

Encuentra el design system, la biblioteca de componentes o el directorio de UI compartido. Comprende su estructura: organización de componentes, convenciones de nombres, estructura de design tokens, convenciones de import/export.

Si no existe un design system, no crees uno todavía. Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar. Comprende primero la ubicación y la estructura preferidas.

## Paso 2: Identificar patrones

Busca oportunidades de extracción en el área objetivo:

- **Componentes repetidos**: patrones de UI similares usados 3+ veces (botones, tarjetas, inputs)
- **Valores hard-coded**: colores, espaciado, tipografía, sombras que deberían ser tokens
- **Variaciones inconsistentes**: múltiples implementaciones del mismo concepto
- **Patrones de composición**: patrones de layout o interacción que se repiten (filas de formulario, grupos de toolbar, estados vacíos)
- **Estilos tipográficos**: combinaciones repetidas de font-size + weight + line-height
- **Patrones de animación**: combinaciones repetidas de easing, duración o keyframes

Evalúa el valor: extrae solo lo que se use 3+ veces con la misma intención. La abstracción prematura es peor que la duplicación.

## Paso 3: Planificar la extracción

Crea un plan sistemático:

- **Componentes a extraer**: ¿qué elementos de UI se vuelven componentes reutilizables?
- **Tokens a crear**: ¿qué valores hard-coded se vuelven design tokens?
- **Variantes a soportar**: ¿qué variaciones necesita cada componente?
- **Convenciones de nombres**: nombres de componentes, de tokens y de props que coincidan con los patrones existentes
- **Ruta de migración**: cómo refactorizar los usos existentes para que consuman las versiones compartidas nuevas

Los design systems crecen de forma incremental. Extrae lo que es claramente reutilizable ahora, no todo lo que algún día podría serlo.

## Paso 4: Extraer y enriquecer

Construye versiones mejoradas y reutilizables:

- **Componentes**: API de props clara con valores por defecto sensatos, variantes adecuadas para distintos casos de uso, accesibilidad incorporada (ARIA, navegación por teclado, gestión del foco), documentación y ejemplos de uso
- **Design tokens**: nombres claros (primitivos vs semánticos), jerarquía y organización adecuadas, documentación de cuándo usar cada token
- **Patrones**: cuándo usar este patrón, ejemplos de código, variaciones y combinaciones

## Paso 5: Migrar

Reemplaza los usos existentes por las versiones compartidas nuevas:

- **Encuentra todas las instancias**: busca los patrones que extrajiste
- **Reemplaza de forma sistemática**: actualiza cada uso para que consuma la versión compartida
- **Prueba a fondo**: asegura la paridad visual y funcional
- **Elimina el código muerto**: quita las implementaciones antiguas

## Paso 6: Documentar

Actualiza la documentación del design system:

- Agrega los componentes nuevos a la biblioteca de componentes
- Documenta el uso y los valores de los tokens
- Agrega ejemplos y guías
- Actualiza cualquier Storybook o catálogo de componentes

**Evita**:
- Extraer implementaciones puntuales y específicas de un contexto sin generalizarlas
- Crear componentes tan genéricos que resulten inútiles
- Extraer sin considerar las convenciones existentes del design system
- Omitir los tipos de TypeScript adecuados o la documentación de props
- Crear tokens para cada valor (los tokens deben tener significado semántico)
- Extraer cosas que difieren en intención (dos botones que se ven parecidos pero cumplen propósitos distintos deben seguir separados)
