<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# Mapa de regiones

Un mapa de regiones nombra lo que realmente es visible en el comp aprobado antes de producir los assets. No es una construcción de página ni una aprobación de assets.

1. Ejecuta `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --grid` y abre las imágenes original y con cuadrícula.
2. Ejecuta `.claude/skills/impeccable/scripts/impeccable comp-spec --schema` para ver los campos JSON. Escribe `regions.json` con un arreglo `regions`. Cada región necesita un `id` estable, `kind`, `note` y exactamente uno entre `pixelBox`, `box` normalizado o `grid`. Usa las dimensiones del comp original.
3. Ejecuta `.claude/skills/impeccable/scripts/impeccable comp-spec --comp <comp.png> --regions regions.json --inspect-map`. La salida apunta a un informe, un overlay, recortes exactos y hojas `COMPARE` de referencias enmascaradas. Por defecto imprime los hallazgos; `--json` imprime el informe completo, con las rutas de las hojas en `comparisonSheets`.
4. Abre primero las hojas de comparación para inspeccionar juntos los recortes afectados, y luego abre los recortes individuales donde haga falta más detalle. Compara sus límites con el original. Inspecciona los píxeles de primer plano excluidos además de los errores de geometría. Toda caja de código no contenedora que se superponga se enmascara por completo, incluido el espacio vacío dentro de ella. Delimita por separado los elementos de texto distintos para que el arte en los huecos permanezca visible; un contenedor describe la extensión de su layout y nunca reemplaza a sus hijos. Corrige el mapa e inspecciona de nuevo; usa un directorio de salida nuevo cada vez. Cero errores no certifica la exactitud de los recortes. Las advertencias de cobertura son pistas, no prueba de completitud.

Si la solicitud termina en el mapeo, detente con el mapa, el informe de inspección y los hallazgos sin resolver. Para continuar una construcción, mide el mapa inspeccionado con `comp-spec --comp <comp.png> --regions regions.json` y sigue [new-work.md](new-work.md).

`--auto` produce un andamiaje de bandas horizontales, no una identificación de elementos. Es opcional y no reemplaza la redacción de un mapa.

## Contención

`parentId` identifica una región envolvente con `container: true`. El padre y los hijos mantienen IDs y recortes separados. La contención nunca transfiere la aprobación.

## Qué varía de forma independiente

Divide las regiones según lo que varía de forma independiente: el contenido que el sitio intercambia (fotos de habitaciones, productos, personas), las partes móviles (todo lo que un hover o la interacción distintiva mueve) y la estructura (marcos, contornos, ornamento). Una ventana con postigos abiertos hacia una habitación son tres tipos de región: el contorno como un plate con una abertura transparente, la habitación como una región de imagen debajo, y cada postigo como su propio plate. Las regiones superpuestas se componen en la página. `comp-spec` marca una región raster cuya nota nombra un marco y la vista a la que abre (`baked-composite`), y el plan y la revisión de assets se la muestra primero al usuario.

## Material pintado

Al medir, `comp-spec` marca una región `text`, `control` o `chrome`, contenedores incluidos, cuyo recorte parece pintado (`painted-pixels`: muchos colores, degradados suaves) y la lista en su resumen. El plan y la revisión de assets muestran primero al usuario las regiones marcadas y las marcadas como `codeDrawn` (material pintado que elegiste dibujar en código). No dejes que la detección recaiga en ellos: si una región es material pintado (una figura, una fotografía, una superficie de metal o papel), clasifícala ahora como `plate`, `image` o `texture`.

Los recortes del comp son solo evidencia de referencia, nunca assets de producción. El inspector del mapa marca sus PNG como derivados del comp.
