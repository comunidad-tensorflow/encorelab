<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

> **Contexto adicional necesario**: conocimiento de la audiencia y estado emocional.

Reescribe el texto confuso de la interfaz para que los usuarios entiendan qué ocurrió, qué importa y qué hacer a continuación. Conserva el significado factual, la terminología del producto y la voz de la marca.

## Audita el lenguaje

Lee todo el recorrido de interacción, no cadenas aisladas. Identifica:

- sustantivos, verbos y acciones ambiguos;
- jerga interna o conocimiento asumido;
- etiquetas, resultados y estados del sistema vagos;
- consecuencias, recuperación o tiempos que faltan;
- terminología y mayúsculas inconsistentes;
- encabezados, introducciones, textos de ayuda y confirmaciones redundantes;
- texto que se rompe en anchos realistas o al traducirse;
- un tono que ignora el estrés, el riesgo, el éxito o la urgencia.

Infiere la audiencia y la tarea a partir del contexto del producto y de la UI circundante. Pregunta antes de cambiar afirmaciones factuales, el sentido legal o un término que pueda ser específico del dominio.

## Define la jerarquía del mensaje

Para cada estado, decide:

1. el único dato que el usuario necesita ahora;
2. la acción disponible a continuación;
3. el contexto de apoyo que cambia la decisión;
4. el tono apropiado para este momento.

Di cada idea una sola vez. Si el encabezado ya explica el estado, la introducción debe aportar información nueva o desaparecer.

## Reescribe según la función

### Acciones y navegación

Usa un verbo y un objeto específicos cuando el resultado no sea ya obvio. Las etiquetas deben describir lo que va a ocurrir, no el gesto usado para activarlo. Mantén el mismo sustantivo y el mismo verbo para el mismo concepto en todo el producto.

En las acciones destructivas, nombra el objeto y la consecuencia. Prefiere deshacer a confirmar cuando la recuperación sea segura. Cuando la confirmación sea necesaria, nombra la acción tanto en el mensaje como en el botón en lugar de usar `Sí`, `No`, `OK` o `Enviar`.

### Formularios

Usa etiquetas persistentes; los placeholders son ejemplos, no etiquetas. Pon los requisitos de formato y de elegibilidad antes del envío. Explica por qué se pide una información solo cuando no es obvio. El tratamiento de lo obligatorio y lo opcional debe ser consistente.

La validación dice qué requiere atención y cómo corregirlo sin culpar al usuario. Mantén las instrucciones relacionadas cerca del campo y anuncia los errores de forma accesible.

### Errores y permisos

Un error accionable responde:

1. qué falló;
2. por qué, cuando se sabe y es útil;
3. cómo recuperarse o qué alternativa queda.

No expongas códigos internos como mensaje principal. No prometas una causa o una resolución que el sistema no puede conocer. Toma en serio la privacidad, los pagos, el borrado, la pérdida de acceso y el trabajo bloqueado; la calidez es bienvenida, los chistes no.

### Estados de carga, vacío y éxito

El texto de carga nombra la operación real y fija una expectativa honesta cuando la espera es significativa. Muestra progreso determinado cuando esté disponible; nunca inventes progreso.

Un estado vacío distingue el primer uso, la ausencia de resultados, los filtros, los permisos y la falla. Explica el estado y ofrece la siguiente acción útil.

El éxito confirma el resultado completado y menciona la siguiente consecuencia solo cuando cambia lo que el usuario debe hacer. El éxito rutinario debe ser breve.

### Ayuda y texto instructivo

El texto de ayuda responde una pregunta implícita en lugar de repetir el control. Usa divulgación progresiva para el detalle poco común. El texto de los enlaces debe tener sentido fuera de contexto; los controles solo con ícono necesitan nombres accesibles.

## Voz, accesibilidad y localización

La voz se mantiene consistente; el tono se adapta al momento. Usa un lenguaje llano sin aplanar la terminología que la audiencia sí conoce.

- Escribe mensajes completos y traducibles en lugar de fragmentos concatenados.
- Mantén las variables y los números estructurados para que los traductores puedan reordenarlos.
- Permite la expansión en lugar de abreviar prematuramente.
- Haz que el texto alternativo transmita la información de la imagen; usa alt vacío para lo decorativo.
- Mantén los nombres para lectores de pantalla alineados con las etiquetas visibles y los resultados.
- No dependas solo de la puntuación, el color o la iconografía para transmitir el mensaje.

Mantén un glosario breve de terminología cuando la inconsistencia abarque todo el producto. No varíes las palabras por efecto literario en una interfaz.

## Verifica

Lee el flujo en contexto y prueba:

- comprensión sin conocimiento oculto del producto;
- accionabilidad en errores, estados vacíos y puntos de decisión;
- exactitud factual y terminología consistente;
- escaneabilidad en los anchos objetivo y con zoom al 200%;
- nombres largos, expansión por localización, pluralización y valores dinámicos;
- nombres accesibles y cambios de estado anunciados;
- un tono apropiado a la consecuencia y al contexto emocional.

El texto final es tan corto como pueda ser sin eliminar significado ni recuperación.

Cuando el lenguaje se lea limpio, pasa a `/impeccable polish` para la pasada final.
