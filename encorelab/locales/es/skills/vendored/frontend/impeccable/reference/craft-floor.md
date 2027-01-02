<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# Piso de artesanía

Carga esto una vez asentada la dirección, y construye sin anunciar la lista de verificación. Un brief fijado o el mundo visual comprometido anulan cualquier cosa de aquí; tu propio hábito no. Cuando el hook de diseño está activo, ya hace cumplir las verificaciones mecánicas de abajo mientras editas: actúa sobre sus hallazgos en lugar de volver a auditar cada regla.

## Verificar

Cada una de estas es una verificación sobre el resultado construido, no una intención. Ejecútalas juntas en cada mirada agrupada al render, no como viajes de captura separados; las verificaciones comparten un solo render.

- **Contraste:** el texto del cuerpo y de los placeholders ≥4.5:1, el texto grande ≥3:1. Sobre superficies de color, tiñe el texto secundario con ese matiz o con el primer plano; nunca gris.
- **Profundidad:** las sombras llevan desplazamiento y un desenfoque suave. Un halo de color sin desplazamiento es decoración.
- **Espaciado:** grupos compactos, separación generosa, más espacio encima de un encabezado que debajo. Lee los valores computados.
- **Tipografía:** medida del cuerpo 65–75ch, display máximo 6rem, límite de tracking -0.04em, encabezados balanceados, escalones de tamaño y peso evidentes. Prueba el copy real en cada breakpoint y corrige lo que se desborde.
- **Movimiento:** un momento autoral, no efectos dispersos ni una misma entrada idéntica en cada sección. Ease-out exponencial desde un valor por defecto ya visible. Ve más allá de transform y opacity: blur, backdrop-filter, clip-path, mask y shadow forman parte de la paleta cuando se mantienen fluidos.
- **Estados:** hover, disabled, loading, error, empty. Además de contenido real, controles que funcionan, composición responsive, foco de teclado.
- **Superficies del navegador:** las partes que no dibujaste también llevan el diseño. La selección de texto, el cursor de texto (caret), las barras de desplazamiento personalizadas, los anillos de foco, el desplazamiento del subrayado y los numerales en datos tabulares vienen con valores por defecto del navegador que no pertenecen a ningún sistema de diseño. Témalos desde la paleta. Es la señal más barata de que una página fue construida y no ensamblada, y la que los modelos omiten con más frecuencia.
- **Copy:** el lenguaje propio del producto. Los controles nombran su acción; los errores nombran el problema y la recuperación.
- **Cobertura:** todo requisito del brief presente y localizable en segundos.

## Rechazar

Estos son los valores por defecto de la categoría, no prohibiciones: las palabras del propio brief pueden ganarse cualquiera de ellos. Recurrir a uno cuando el eje está libre significa que no estabas decidiendo; reconocerlo significa reescribir el elemento, no suavizarlo.

Andamiajes de página:

- Tarjetas del mismo tamaño de ícono más encabezado más texto como estructura de la página. Las tarjetas son el contenedor perezoso; las tarjetas anidadas siempre están mal.
- La plantilla de métrica héroe: número grande, etiqueta pequeña, estadísticas de apoyo, acento.
- Un kicker o eyebrow encima de un encabezado. Esta es una prohibición, no un valor por defecto: ningún brief se la gana de vuelta. El encabezado lleva su propio peso; elimina la etiqueta y deja que el encabezado hable.
- Números de sección (01 / 02 / 03) salvo que la secuencia misma lleve información que el lector necesita.
- Un modal para una tarea que no necesita ni interrupción ni foco protegido.

Hábitos de superficie:

- Texto con degradado. El énfasis viene del peso o del tamaño.
- Vidrio y desenfoque como decoración y no como un efecto específico.
- Un `border-left` o `border-right` de color de más de 1px en tarjetas, ítems de lista, callouts o alertas.
- Sombras duras con desplazamiento (`box-shadow: 4px 4px 0`) fuera de un mundo realmente neobrutalista. La sombra de bloque sin desenfoque es un disfraz, no un sistema de profundidad; un mundo que no la eligió nunca se la gana como valor por defecto.
- Sparklines, anillos de progreso y rectángulos redondeados con sombra suave que hacen de contenido.
- Monoespaciada como disfraz de "técnico" en lugar de usarla para código, datos o mediciones.
- Una tipografía display del sistema (Impact, Arial Black, la sans de la plataforma) como la voz display de una página de mundo propio. Consigue y aloja por cuenta propia una tipografía cuyo carácter coincida con el lettering aprobado; la fuente instalada más cercana es un fracaso, no un recurso alternativo.
- Glifos Unicode o emoji que hacen de sistema de íconos. Los íconos se dibujan, desde una biblioteca real o con SVG propio, con un trazo y un peso consistentes.
- Máscaras geométricas que hacen de contornos orgánicos. Un círculo, polígono o recorte de radial-gradient que aproxima el borde de un sujeto fotográfico es la versión barata del efecto y se lee peor que omitirlo. Deriva una máscara alfa de la imagen real, o produce un asset recortado.
- Claro u oscuro elegido por categoría. Elígelo según la escena de uso: quién, dónde, bajo qué luz ambiental.

El piso contiene la mecánica; nunca elige la dirección. Con todas las verificaciones en verde, gasta la página en el mundo comprometido, y cuando dudes entre refinado y comprometido, comprométete.
