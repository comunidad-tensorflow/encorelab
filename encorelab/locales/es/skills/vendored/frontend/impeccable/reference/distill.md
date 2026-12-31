<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

Reduce un diseño a su esencia. Elimina todo lo que no se gana su lugar: elementos redundantes, información repetida, ruido decorativo, complejidad cosmética.


---

## Evalúa el estado actual

Analiza qué hace que el diseño se sienta complejo o recargado:

1. **Identifica las fuentes de complejidad**:
   - **Demasiados elementos**: botones que compiten, información redundante, desorden visual
   - **Variación excesiva**: demasiados colores, fuentes, tamaños y estilos sin propósito
   - **Sobrecarga de información**: todo visible a la vez, sin progressive disclosure
   - **Ruido visual**: bordes, sombras, fondos y decoraciones innecesarios
   - **Jerarquía confusa**: no está claro qué importa más
   - **Feature creep**: demasiadas opciones, acciones o caminos a seguir

2. **Encuentra la esencia**:
   - ¿Cuál es el objetivo principal del usuario? (Debería haber UNO)
   - ¿Qué es realmente necesario y qué es deseable pero prescindible?
   - ¿Qué se puede eliminar, ocultar o combinar?
   - ¿Cuál es el 20% que entrega el 80% del valor?

Si algo de esto no queda claro a partir del código, no adivines. Pregunta con la herramienta AskUserQuestion y espera la respuesta antes de continuar.

La simplicidad no consiste en quitar funcionalidades. Consiste en quitar los obstáculos entre los usuarios y sus objetivos. Cada elemento debe justificar su existencia.

## Planifica la simplificación

Crea una estrategia de edición despiadada:

- **Propósito central**: ¿Cuál es la ÚNICA cosa que esto debe lograr?
- **Elementos esenciales**: ¿Qué es realmente necesario para lograr ese propósito?
- **Progressive disclosure**: ¿Qué se puede ocultar hasta que se necesite?
- **Oportunidades de consolidación**: ¿Qué se puede combinar o integrar?

Espera tener que decirle que no a buenas ideas para hacer lugar a una gran ejecución.

## Simplifica el diseño

Elimina la complejidad de forma sistemática en estas dimensiones:

### Arquitectura de la información
- **Reduce el alcance**: quita acciones secundarias, funciones opcionales e información redundante
- **Progressive disclosure**: oculta la complejidad tras puntos de entrada claros (acordeones, modales, flujos paso a paso)
- **Combina acciones relacionadas**: fusiona botones similares, consolida formularios, agrupa contenido relacionado
- **Jerarquía clara**: UNA acción primaria, pocas acciones secundarias, todo lo demás terciario u oculto
- **Elimina la redundancia**: si ya se dijo en otro lado, no lo repitas aquí

### Simplificación visual
- **Reduce la paleta de colores**: usa 1-2 colores más neutros, no 5-7 colores
- **Limita la tipografía**: una sola familia tipográfica, 3-4 tamaños como máximo, 2-3 pesos
- **Elimina decoraciones**: quita bordes, sombras y fondos que no sirvan a la jerarquía ni a la función
- **Aplana la estructura**: reduce el anidamiento, quita contenedores innecesarios; nunca anides cards dentro de cards
- **Quita las cards innecesarias**: las cards no hacen falta para un layout básico; usa espaciado y alineación en su lugar
- **Espaciado consistente**: usa una sola escala de espaciado, elimina los huecos arbitrarios

### Simplificación del layout
- **Flujo lineal**: reemplaza grillas complejas por un flujo vertical simple donde sea posible
- **Quita las sidebars**: mueve el contenido secundario al flujo o escóndelo
- **Ancho completo**: usa el espacio disponible con generosidad en lugar de layouts complejos de varias columnas
- **Alineación consistente**: elige izquierda o centro y mantenla
- **Espacio en blanco generoso**: deja respirar el contenido, no apretes todo

### Simplificación de la interacción
- **Reduce las opciones**: menos botones, menos opciones, un camino más claro (la paradoja de la elección es real)
- **Defaults inteligentes**: haz automáticas las elecciones comunes, pregunta solo cuando sea necesario
- **Acciones inline**: reemplaza los flujos modales por edición inline donde sea posible
- **Quita pasos**: ¿puede el flujo perder un paso?
- **Siguiente acción clara**: UNA siguiente acción obvia, no cinco compitiendo

### Simplificación del contenido
- **Copy más corto**: corta cada frase a la mitad y luego hazlo de nuevo
- **Voz activa**: "Guardar cambios" y no "Los cambios serán guardados"
- **Elimina la jerga**: el lenguaje llano siempre gana
- **Estructura escaneable**: párrafos cortos, viñetas, encabezados claros
- **Solo información esencial**: quita el relleno de marketing, el lenguaje legalista, las vacilaciones
- **Quita el copy redundante**: sin encabezados que repitan las introducciones, sin explicaciones repetidas, dilo una sola vez

### Simplificación del código
- **Elimina el código sin uso**: CSS muerto, componentes sin usar, archivos huérfanos
- **Aplana los árboles de componentes**: reduce la profundidad de anidamiento
- **Consolida estilos**: fusiona estilos similares, usa utilidades de forma consistente
- **Reduce las variantes**: ¿ese componente necesita 12 variaciones, o 3 cubren el 90% de los casos?

**Evita**:
- Quitar funcionalidad necesaria (simplicidad ≠ carecer de funciones)
- Sacrificar la accesibilidad por la simplicidad (siguen siendo necesarias las etiquetas claras y ARIA)
- Hacer las cosas tan simples que resulten poco claras (misterio ≠ minimalismo)
- Quitar la información que los usuarios necesitan para tomar decisiones
- Eliminar por completo la jerarquía (algunas cosas deben destacar)
- Simplificar en exceso dominios complejos (ajusta la complejidad a la complejidad real de la tarea)

## Verifica la simplificación

Asegúrate de que la simplificación mejore la usabilidad:

- **Tareas completadas más rápido**: ¿pueden los usuarios lograr sus objetivos con mayor rapidez?
- **Menor carga cognitiva**: ¿es más fácil entender qué hacer?
- **Sigue estando completo**: ¿siguen siendo accesibles todas las funciones necesarias?
- **Jerarquía más clara**: ¿es obvio qué importa más?
- **Mejor rendimiento**: ¿carga más rápido el diseño más simple?

## Documenta la complejidad eliminada

Si eliminaste funciones u opciones:
- Documenta por qué se eliminaron
- Considera si necesitan puntos de acceso alternativos
- Anota cualquier feedback de usuarios que convenga monitorear

Cuando los recortes se sientan correctos, pasa a `/impeccable polish` para la pasada final. Como lo expresó Antoine de Saint-Exupéry: "La perfección se alcanza no cuando no hay nada más que añadir, sino cuando no queda nada más que quitar."
