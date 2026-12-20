<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->
# Shape

Descubre qué debe hacerse y cómo debe funcionar, y luego devuelve un brief de diseño confirmado, sin código.

## Fase 1: Entrevista de descubrimiento

No escribas código ni elijas aún una dirección visual.

### Cadencia

- Usa la herramienta de preguntas estructuradas cuando esté disponible; si no, pregunta y detente.
- Haz dos o tres preguntas relacionadas por ronda y luego espera. Una ronda es lo normal; agrega una segunda solo cuando las respuestas expongan un vacío importante.
- No vuelques un cuestionario, no repitas hechos ya resueltos ni conviertas hechos obvios en menús. Afirma la lectura más probable e invita a corregirla.
- Un prompt escaso requiere al menos una ronda de respuestas. Un prompt preciso puede necesitar solo una confirmación compacta.

### Ronda 1: propósito, personas y resultado

Elige las dos o tres preguntas que más cambian el resultado:

- ¿Para qué sirve esta superficie o feature y qué problema debe resolver?
- ¿Quién llega a ella exactamente, en qué situación y con qué estado de ánimo?
- ¿Qué es lo principal que deben entender o hacer? ¿Cómo se vería el éxito?
- ¿Qué es verdad aquí de manera única, algo que un producto vecino o una plantilla genérica no podría reclamar?

### Ronda 2: material, comportamiento y límites

Ejecútala solo para decisiones materiales sin resolver:

- ¿Qué contenido real, evidencia, datos y recursos debe llevar la experiencia? ¿Cuáles son los rangos realistas mínimo, típico y máximo?
- ¿Qué estados y transiciones importan: primer uso, vacío, carga, error, éxito, permisos, desbordamiento o uso experto?
- ¿Cuál es la fidelidad, amplitud e interactividad buscadas: exploración, pantalla lista para producción, flujo completo o una superficie más amplia?
- ¿Qué debe permanecer intacto? ¿Qué haría que el resultado se sintiera mal aunque se viera pulido?
- ¿Qué restricciones de plataforma, framework, rendimiento, accesibilidad, localización o entrega son vinculantes?

Nunca pidas valores de CSS ni carriles estéticos enlatados. New-work es dueño de las decisiones de mundo visual y de concepto.

## Fase 2: Resolver la dirección de diseño

Para superficies nuevas, expansión de marca o reemplazo, sigue [new-work.md](new-work.md) a través de la autoridad visual, cualquier taller de mundo y la elección de concepto. Reutiliza el descubrimiento y vuelve antes de su contrato, su persistencia o su implementación. Dentro de un mundo ya establecido, usa su proceso de concepto solo cuando la composición o la interacción sigan materialmente abiertas.

## Fase 3: Escribir el brief

Escribe el brief útil más pequeño:

1. **Trabajo y audiencia:** quién llega, su contexto, su necesidad y su modo de visitante.
2. **Resultado y prueba:** tarea/acción principal, éxito, evidencia real y la verdad propia del producto.
3. **Dirección seleccionada:** autoridad visual, tesis estructural/de interacción, secuencia, momento focal y consecuencia de implementación.
4. **Alcance y límites:** fidelidad, amplitud, interactividad, objetivo nombrado, lo que permanece intacto y antiobjetivos explícitos.
5. **Estados y rangos:** rangos realistas de contenido/datos y estados materiales.
6. **Interacción y layout:** jerarquía, topología, responsividad, affordances, feedback y transiciones; intención, no CSS.
7. **Restricciones y decisiones abiertas:** plataforma, entrega, accesibilidad, localización, componentes reutilizables y decisiones que quien construye no debe inventar.

Usa de tres a cinco viñetas cuando la tarea esté resuelta; usa la estructura completa solo para planificación ambigua, multipantalla o independiente. No repitas la conversación.

## Confirmar y detenerse

Presenta el brief para una confirmación explícita o una ronda de corrección, y luego detente: shape nunca escribe código ni un contrato de dirección.

Cuando no existe un humano ni un mecanismo estructurado de respuesta, marca las suposiciones con claridad, devuelve el brief y detente.
