<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Profundidad del modo Operate (y notas de Read)

Cuando el diseño SIRVE al producto: UIs de aplicaciones, dashboards de administración, paneles de configuración, tablas de datos, herramientas, superficies autenticadas, todo lo que ocurre mientras el usuario está en una tarea. Lo esencial vive en los modos de SKILL.md y en [craft-floor.md](craft-floor.md); este archivo es profundidad adicional, escrita para superficies Operate. Las superficies Read (docs, guías, formato largo) siguen el modo Read de SKILL.md más las reglas de tipografía y consistencia de este archivo; su medida de prosa y su navegación importan más que la densidad de componentes.

## La prueba de slop del producto

La familiaridad suele ser una virtud aquí. La prueba es si un usuario fluido en la categoría puede confiar en la interfaz de inmediato o tiene que detenerse ante cada componente ligeramente fuera de lugar.

El modo de fallo de la UI de producto no es la planitud, es la extrañeza sin propósito: botones sobredecorados, controles de formulario que no combinan, movimiento gratuito, fuentes display donde van etiquetas, affordances inventados para tareas estándar. El listón es la familiaridad ganada. La herramienta debe desaparecer dentro de la tarea.

## Tipografía

- **Una sola familia suele ser lo correcto.** Las UIs de producto no necesitan emparejar display y cuerpo. Una sans bien afinada sirve para títulos, botones, etiquetas, cuerpo y datos.
- **Escala rem fija, no fluida.** Los títulos con clamp no sirven a la UI de producto. Los usuarios ven con un DPI constante, y un h1 fluido que se encoge en una barra lateral se ve peor, no mejor.
- **Razón de escala más ajustada.** Entre 1.125 y 1.2 entre pasos es lo típico. Hay más elementos tipográficos aquí que en las superficies de marca; un contraste exagerado genera ruido.
- **La longitud de línea sigue aplicando a la prosa** (65–75ch). Los datos y la UI compacta pueden ir más densos; las tablas de 120ch+ están bien.

## Color

El producto usa por defecto Restrained. Una sola superficie puede ganarse el Committed (un dashboard donde un color de categoría sostiene un reporte, un flujo de onboarding con una pantalla de bienvenida drenched), pero Restrained es el piso.

- Vocabulario semántico rico en estados: hover, focus, active, disabled, selected, loading, error, warning, success, info. Estandarízalos.
- El color de acento se usa solo para acciones primarias, la selección actual e indicadores de estado, no como decoración.
- Una segunda capa neutra para barras laterales, barras de herramientas y paneles (ligeramente más fría o más cálida que la superficie de contenido).

## Layout

- El comportamiento responsive es estructural (colapsar la barra lateral, tabla responsive, columnas dirigidas por breakpoints), no tipografía fluida.

## Componentes

Todo componente interactivo tiene: default, hover, focus, active, disabled, loading, error. No entregues con la mitad de estos.

- Estados skeleton para la carga, no spinners en medio del contenido.
- Estados vacíos que enseñen la interfaz, no "aquí no hay nada."
- Affordances consistentes en toda la superficie. La misma forma de botón. El mismo vocabulario de controles de formulario. El mismo estilo de íconos.
- Los overlays escapan de su contenedor. Un dropdown con posición absoluta dentro de un ancestro con `overflow: hidden` u `overflow: auto` queda recortado; recurre a `<dialog>`, la API popover, `position: fixed` o un portal.

## Movimiento

- 150–250 ms en la mayoría de las transiciones. Los usuarios están en flujo; no los hagas esperar una coreografía.
- El movimiento comunica estado, no decoración. Cambio de estado, retroalimentación, carga, revelado: nada más.
- Sin secuencias orquestadas de carga de página. El producto carga hacia una tarea; los usuarios no quieren ver cómo carga.

## Restricciones del producto

- Movimiento decorativo que no comunica estado.
- Vocabulario de componentes inconsistente entre pantallas. Si el botón "guardar" se ve distinto en dos lugares, uno está mal.
- Fuentes display en etiquetas de UI, botones, datos.
- Reinventar affordances estándar por sabor (scrollbars personalizadas, controles de formulario raros, modales no estándar).
- Color pesado o acentos de saturación plena en estados inactivos.
- El modal como primera ocurrencia. Los modales suelen ser pereza. Agota primero las alternativas inline / progresivas.

## Permisos del producto

El producto puede permitirse cosas que las superficies de marca no.

- Fuentes del sistema y sans conocidas por defecto.
- Patrones de navegación estándar: barra superior + navegación lateral, breadcrumbs, tabs, paletas de comandos.
- Densidad. Tablas con muchas filas, paneles con muchas etiquetas, información densa cuando los usuarios la necesitan.
- Consistencia por encima de la sorpresa. El mismo vocabulario visual de pantalla en pantalla es una virtud; el deleite se reserva para momentos, no para páginas.
