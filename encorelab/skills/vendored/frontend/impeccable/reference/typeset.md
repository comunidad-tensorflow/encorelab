<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

La tipografía lleva información, jerarquía y voz. Mejórala dentro del mundo visual establecido; no reemplaces la identidad a menos que el usuario lo haya pedido.

---

## Modo del visitante

- **Persuade + Experience:** la tipografía de display puede llevar la voz. Usa contraste decidido y escala responsiva cuando la composición se beneficie.
- **Operate + Read:** primero la estabilidad, la escaneabilidad y la medida (measure). Una sola familia bien afinada y una escala de roles fija suelen ser lo correcto.
- **Native:** sigue [ios.md](ios.md) o [android.md](android.md), incluido el escalado de la plataforma y el comportamiento de accesibilidad.

Si reemplazar la tipografía crearía una identidad nueva, pasa por [new-work.md](new-work.md) y actualiza DESIGN.md. De lo contrario, preserva las familias confirmadas y mejora su uso.

## Dos evaluaciones aisladas

Cuando una herramienta de sub-agentes esté disponible y permitida, corre estas evaluaciones de forma independiente; en caso contrario, córrelas tú mismo en este orden. No dejes que los hallazgos del detector anclen la evaluación de diseño.

1. **Evaluación tipográfica:** inspecciona páginas y estilos representativos. Responde cada pregunta de abajo con un archivo, un selector o un valor calculado:
   - **Autoridad y ajuste:** ¿Qué tipografías, pesos y roles están establecidos? ¿Encajan con el producto y el mundo elegido, o son valores por defecto sin examinar? ¿Es necesaria cada familia?
   - **Jerarquía:** ¿Se pueden distinguir de un vistazo los roles de encabezado, cuerpo, etiqueta, metadatos y datos? ¿Hay tamaños o pesos adyacentes demasiado cercanos para cumplir funciones distintas?
   - **Escala y consistencia:** ¿Existe una escala de roles deliberada, o una colección de valores arbitrarios? ¿Los roles repetidos se mantienen idénticos entre pantallas y estados?
   - **Lectura:** ¿El texto del cuerpo se mantiene dentro de una medida cómoda de 45–75 caracteres? ¿La altura de línea, el ritmo de párrafo, el contraste y el tracking están afinados a la tipografía, el ancho, el idioma y la superficie reales?
   - **Estrés:** ¿Qué pasa con encabezados largos, expansión por localización, zoom, contenedores estrechos, pesos ausentes y fallback de fuentes?
   - **Entrega:** ¿Se cargan solo los assets usados? ¿Las métricas de fallback, la estrategia de carga y los ajustes de variable fonts evitan el texto invisible y el reflujo molesto?
2. **Escaneo mecánico:** ejecuta:

```bash
.claude/skills/impeccable/scripts/impeccable detect --json --scope type [target files or dirs]
```

Inspecciona también los valores de fuente dinámicos o arbitrarios que el detector no puede interpretar. Sintetiza ambas evaluaciones antes de editar, anotando qué detectó cada una por separado. Un escaneo limpio es un piso, no una prueba de buena tipografía.

## Define el sistema

Antes de editar, enuncia:

- los roles que necesita la interfaz;
- el contraste buscado entre esos roles;
- la medida de lectura y la densidad;
- qué tipografías y pesos existentes son los autoritativos;
- cualquier restricción de rendimiento, localización o accesibilidad.

Usa la menor cantidad de roles y familias que haga inconfundible la jerarquía. Combina tamaño, peso, espacio y tono de forma deliberada en vez de pedirle solo al tamaño que haga todo el trabajo. Los nombres de roles y tokens deben describir el propósito y no los valores.

## Aplica

- Mantén el texto del cuerpo cómodamente legible y ampliable con zoom. Usa 1rem / 16px como piso ordinario del cuerpo en web, salvo que un rol denso, una convención de plataforma o un ajuste del usuario justifique otra cosa.
- Mantén la prosa en el rango de 45–75ch. Ajusta la altura de línea de forma inversa a la medida: las líneas más anchas generalmente necesitan más leading.
- Compensa el texto claro sobre superficies oscuras en los tres ejes perceptuales: un poco más de altura de línea, un toque más de tracking y un paso más de peso cuando la tipografía lo necesite.
- Ajusta la altura de línea a la tipografía, el ancho, el idioma y el contraste, no a una proporción universal.
- Mantén consistentes los roles repetidos entre pantallas y estados.
- Usa las funciones numéricas, tabulares, de código y de etiquetas cuando su contenido se beneficie.
- Carga solo los assets y pesos de fuente usados. Provee fallbacks de métricas compatibles y evita bloquear el texto.
- Deja que la tipografía de display de marketing responda al espacio disponible cuando sea útil; mantén espacialmente predecibles las superficies densas de producto y de lectura.
- Preserva el zoom del navegador, los ajustes de fuente del usuario, Dynamic Type y el escalado de texto de la plataforma.
- Usa el espaciado entre párrafos o la sangría de primera línea como ritmo de párrafo principal; combinar ambos suele marcar dos veces el límite.

No hagas la tipografía decorativa a costa de la comprensión, ni introduzcas una segunda familia sin un rol claro que solo ella pueda cumplir.

## Saltos de línea

Siguiendo *Practical Typography* de Matthew Butterick, parafraseado; donde sus números difieran de estos, prevalecen estos.

- Aplica `text-wrap: balance` en encabezados y bloques cortos centrados, y `text-wrap: pretty` en el texto del cuerpo. Ambos son progresivos: un navegador que los ignora conserva su wrap por defecto.
- `pretty` baja una palabra para acompañar a una última palabra solitaria. No llena la última línea, y una cola de dos palabras está bien.
- En una columna demasiado estrecha para que cualquiera de los dos ayude, edita el copy o ensancha la columna.
- Rompe un encabezado a mano solo entre frases, y comprueba el salto en cada ancho en que se renderiza el encabezado. Un salto forzado que cae a mitad de línea en un teléfono es peor que el wrap por defecto.
- Un salto desigual puede cargar significado: un titular que cae sobre una sola palabra por peso, una línea de póster, una cita destacada. Hazlo deliberado con un salto forzado o un wrap definido en ese elemento, y mantenlo raro. Los hallazgos `straggler` y `unbalanced-heading` del detector son orientativos por este motivo; di cuáles saltos son intencionales.

## Verifica

- Los roles primario, secundario, de cuerpo y de metadatos son reconocibles sin leer el copy.
- El texto largo se mantiene cómodo en los anchos y idiomas relevantes.
- La tipografía pertenece al producto y a su mundo establecido.
- La carga no produce reflujo molesto ni texto invisible.
- El zoom, el escalado de texto, el foco, el contraste y las rutas con viewport reducido siguen siendo utilizables.
- El escaneo mecánico final no tiene hallazgos sin explicar.

Responde cada ítem con evidencia renderizada o del código fuente y luego vuelve a correr el escaneo. No sustituyas la verificación por un simple “sí”.

Cuando la jerarquía se sostenga, pasa a `/impeccable polish`.

## Parámetros de firma del modo live

Cada variante declara un parámetro grueso `scale` y redacta su escala tipográfica contra `var(--p-scale, 1)`.

```json
{"id":"scale","kind":"range","min":0.85,"max":1.3,"step":0.05,"default":1,"label":"Escala"}
```

Agrega como máximo un parámetro de pareja tipográfica o de peso cuando represente una elección real del sistema. Sigue el contrato de parámetros de [live.md](live.md).
