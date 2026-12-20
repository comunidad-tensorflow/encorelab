<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
> **Contexto adicional necesario**: el estándar de calidad y las restricciones de entrega.

El pulido es refinamiento, nunca un rediseño encubierto. Preserva el mundo visual vigente, el contenido, el comportamiento y todo lo que esté fuera del alcance. Si el concepto en sí es incorrecto, dilo y recomienda un rediseño o `bolder` en lugar de colar un reemplazo.

Un resultado del detector es evidencia de defectos, no prueba de calidad. Inspecciona la experiencia renderizada y el camino real de interacción.

## 1. Establecer el sistema

Lee DESIGN.md y los tokens representativos, los componentes compartidos, los patrones y los flujos vecinos. Si no existe un sistema formal, usa las convenciones coherentes del proyecto.

Clasifica cada desvío antes de corregirlo:

- **token faltante:** el sistema necesita un valor reutilizable;
- **implementación puntual:** un componente o patrón compartido existente debería reemplazarla;
- **desajuste conceptual:** el flujo, la arquitectura de información o la jerarquía difieren de áreas comparables del producto;
- **defecto local:** la implementación simplemente está incompleta o es inconsistente.

Corrige la causa en el nivel más estrecho que sea correcto. Pregunta cuando no se pueda inferir un principio vinculante del sistema.

## 2. Reunir la evidencia

Usa tú mismo la función en los tamaños representativos de la superficie: escritorio y móvil en la web; en una plataforma nativa (`ios` / `android` / `adaptive`), las clases de dispositivo publicadas en el simulador, el emulador o el hardware, capturadas según la sección Verifying the build de la referencia de la plataforma. Determina:

- si el camino está funcionalmente completo;
- el estándar de calidad buscado y el tiempo disponible;
- las restricciones conocidas o el trabajo deliberadamente inconcluso;
- los estados, longitudes de contenido, roles y métodos de entrada que los usuarios realmente encontrarán.

Si existe una crítica previa, úsala como una entrada más:

```bash
.claude/skills/impeccable/scripts/impeccable critique-storage latest "<resolved target>" --json
```

El código de salida 0 devuelve un JSON con el `body` del último snapshot y una identidad exacta `snapshot_file`. Conserva `snapshot_file` hasta el final de la pasada. Para un objetivo que es un archivo local, el helper compara la huella exacta del contenido actual del archivo con la huella capturada por la crítica. El contenido preparado (staged), no preparado o sin seguimiento que no cambió sigue vigente; cualquier cambio de bytes, un borrado o un reemplazo por algo que no es un archivo cierra el backlog que identificó, preservando su historial de tendencia, y sale con código 2. Un objetivo URL no tiene huella local y sigue vigente hasta que se cierre explícitamente. Cuando está vigente, incorpora los hallazgos P0/P1 relevantes de `body` y nombra el snapshot leído. El código 2 significa que no existe ninguno o que el objetivo cambió. Haz una pasada independiente en ambos casos.

## 3. Triage

Separa los defectos funcionales de los cosméticos y corrige en este orden:

1. tareas rotas o bloqueadas, pérdida de datos, estado engañoso y caminos inaccesibles;
2. estados faltantes de carga, vacío, error, éxito, deshabilitado y permisos;
3. flujo, jerarquía, responsive y deriva del sistema de diseño;
4. inconsistencias visuales y de movimiento;
5. limpieza de código y assets.

No perfecciones un rincón dejando el resto por debajo del mismo estándar de calidad.

## 4. Pulir todo el camino

### Flujo y jerarquía

- Iguala los modelos mentales vecinos, la terminología, la divulgación, el enrutamiento, el comportamiento de guardado y los patrones optimistas o pesimistas.
- Haz evidentes la tarea principal y el estado actual sin aplanar todos los elementos a un peso igual.
- Asegura que los caminos de llegada, transición, vacío y recuperación se conecten en lugar de comportarse como pantallas aisladas.

### Layout y tipografía

- Alinea a la grilla y a la escala de espaciado del proyecto; corrige la alineación óptica además de la matemática.
- Agrupa de forma compacta el contenido relacionado y separa con generosidad los grupos distintos.
- Mantén consistente la tipografía de igual rol; prueba el ancho de medida, el ajuste de línea, la expansión por localización, el zoom y la carga de fuentes.
- Verifica cada viewport soportado en lugar de corregir solo la captura actual.

### Color, imágenes e íconos

- Usa tokens semánticos y significados de color estables entre los temas.
- Verifica el contraste de texto, controles y foco en cada estado.
- Mantén coherentes las familias de íconos, el trazo/peso, el tamaño y la alineación óptica.
- Evita el desplazamiento de layout por imágenes; usa las proporciones correctas, fuentes responsivas y un texto alternativo útil.

### Interacción y estado

- Cada control necesita el comportamiento apropiado por defecto, hover, foco, activo, deshabilitado, cargando, error y éxito.
- Preserva el foco de teclado visible, el orden de tabulación lógico, las etiquetas y los objetivos táctiles apropiados a la plataforma.
- Mantén el movimiento coherente, interrumpible y con buen rendimiento. No agregues animación solo para que se note el pulido.
- Valida contenido largo, ausente, localizado, sin conexión, lento y con permisos limitados donde el producto pueda encontrarlo.

### Contenido y código

- Mantén consistentes la terminología, las mayúsculas, la puntuación y el texto factual. Pregunta antes de cambiar afirmaciones.
- Elimina la salida de depuración, el código muerto, los imports sin usar, los estilos obsoletos y la duplicación creada por el pulido.
- Reemplaza las implementaciones personalizadas por componentes compartidos donde el sistema sea dueño del patrón.
- Promueve a tokens los valores genuinamente reutilizables; no crees una abstracción de sistema para una excepción local.

## 5. Verificar y terminar

Recorre de nuevo el camino completo con mouse, teclado y táctil donde aplique. Revisa:

- layouts móvil, intermedio y ancho en la web; clases de tamaño de teléfono y tableta en ambas orientaciones soportadas en nativo;
- los estados de carga, vacío, error, éxito, deshabilitado, contenido largo y contenido ausente;
- zoom, contraste, foco, semántica y nombres para lectores de pantalla;
- errores de consola, desplazamiento de layout, latencia de interacción y carga de imágenes en todos lados; navegadores soportados en la web; versiones de SO soportadas, advertencias de runtime y cuadros perdidos en nativo;
- concordancia con DESIGN.md, las funciones vecinas y el alcance del usuario.

Sigue la guía de calidad que entregan `impeccable context` y los hooks, y luego ejecuta cualquier otro comando de QA relevante. El contexto solicita un escaneo manual solo cuando no hay un detector automático activo; nunca agregues otra pasada del detector. Corrige los defectos reales y documenta solo las excepciones intencionales y acotadas. Un escaneo limpio no reemplaza el juicio visual.

Termina con un diff de código fuente: elimina los cambios accidentales, el código huérfano, los valores redundantes y los artefactos temporales. Entrega solo cuando la función esté funcionalmente completa y terminada de forma consistente a lo largo del camino.

Cuando esta pasada resuelva todas las Priority Issues que tomó de un snapshot, cierra ese snapshot:

```bash
.claude/skills/impeccable/scripts/impeccable critique-storage close "<resolved target>" "<snapshot_file returned by latest>"
```

Esto cierra solo el snapshot que esta pasada realmente procesó; si mientras tanto llegó una crítica más reciente, su backlog sigue vigente. No cierres cuando no se leyó ningún snapshot, cuando no se conservó `snapshot_file` o cuando quedan Priority Issues.
