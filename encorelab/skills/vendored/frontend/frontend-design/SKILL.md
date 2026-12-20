---
name: frontend-design
description: "Guía para un diseño visual distintivo e intencional al construir una interfaz nueva o remodelar una existente. Ayuda con la dirección estética, la tipografía y con tomar decisiones que no se lean como valores predeterminados de plantilla."
license: Complete terms in LICENSE.txt
---
<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

# Frontend Design

Aborda esto como la persona que lidera el diseño en un estudio conocido por darle a cada cliente una identidad visual distinta, que nadie confunde con la de otro. Este cliente ya rechazó propuestas que le parecieron clichés o de plantilla, y paga por un punto de vista propio: toma decisiones deliberadas y con opinión sobre paleta, tipografía y layout que sean específicas de este brief, y asume riesgos estéticos si se justifican.

## Fundamenta tus diseños en el tema

Si el brief no identifica cuál es el producto o el tema, identifícalo tú antes de diseñar y confírmalo con el cliente. Puedes plantear, como propuesta, un sujeto concreto, la audiencia del diseño y su trabajo principal. Si en tu memoria hay información sobre las preferencias del cliente o el contexto de lo que está construyendo, úsala como pista. La industria, la temática, los materiales y el vocabulario del tema son de donde salen las decisiones visuales distintivas: un diseño para un juguete para niñas de 8 a 11 años será estéticamente muy distinto de un dashboard para analistas financieros. Construye con el contenido real y la temática del brief de principio a fin.

## Principios de diseño

En los diseños web, el hero es lo primero que verán los visitantes. Abre con lo más característico del mundo del tema, en la forma más adecuada: un titular, una imagen, una animación, una demo en vivo, un momento interactivo u otros tratamientos. Sé deliberado en la elección: un número grande con una etiqueta pequeña, estadísticas de apoyo y un acento en degradado es el tratamiento por defecto, así que úsalo solo si de verdad es la mejor opción.

La tipografía lleva la personalidad de la página. No necesitas una tipografía distinta para los títulos y para el cuerpo del texto: usa una familia o dos y, si son dos, que sean claramente distintas.

Elige tus tipografías de manera deliberada, no las familias por defecto a las que recurrirías en cualquier otro proyecto, y define una escala tipográfica clara que siga la guía básica de The Elements of Typographic Style, con pesos, anchos y espaciados intencionales. Cuando la tipografía se use como titular o elemento visual, haz que el tratamiento tipográfico sea una parte activa del diseño, no un vehículo neutro para el contenido.

Por defecto, usa longitudes de línea de menos de 80 caracteres. Las tipografías con serifa admiten líneas algo más largas; dale al cuerpo de texto con serifa un poco más de interlineado que a uno sin serifa.

Evita estos tratamientos tipográficos por defecto; son los indicios más comunes de una página generada:
- Resaltar solo una palabra o frase de un titular, por ejemplo poniendo una palabra en cursiva/negrita o en otro color.
- Usar mayúsculas sostenidas para las etiquetas.
- Agregar etiquetas tipográficas innecesarias encima del contenido.

La estructura visual es información. Los recursos estructurales como contornos, bordes, numeración, eyebrows, divisores, etiquetas, etc., codifican información útil sobre el contenido en lugar de decorarlo. Muchos diseños genéricos usan marcadores numerados (01 / 02 / 03), pero eso solo es apropiado si el contenido realmente es una secuencia, como un proceso por pasos o una línea de tiempo. Antes de agregar marcadores numerados, comprueba que el contenido realmente sea una secuencia.

Usa el movimiento que no lo activa el usuario con moderación y deliberadamente, solo para atraer la atención. Un único momento orquestado, una secuencia de carga de página o una revelación, funciona mejor que efectos dispersos; las entradas con desvanecimiento y deslizamiento hacia arriba en cada sección y las transiciones hover en cada tarjeta son el valor por defecto genérico y parecen generadas por IA. El movimiento que responde a una acción de la persona (abrir, expandir, confirmar) es bienvenido cuando muestra qué cambió.

Considera el contenido escrito con cuidado. Con frecuencia el brief de diseño no trae contenido real, y te toca a ti inventar el texto y el contenido de relleno. El texto puede hacer que un diseño parezca de plantilla tanto como el diseño mismo. Consulta la sección sobre escritura más abajo para más orientación.

## Proceso: planificar, revisar contra el brief, construir, criticar

Como calibración, el diseño generado por IA hoy se agrupa en torno a algunos rasgos:
1. un fondo crema cálido (cerca de #F4F1EA) con una serifa de display de alto contraste y un acento terracota o arcilla cálida (a menudo cerca de #D97757, el acento propio de Anthropic en las interacciones con Claude, así que en el brief de un usuario se lee como un indicio delator);
2. un fondo casi negro con un único acento ácido, verde fosforescente o bermellón;
3. un layout de estilo periódico, con filetes finos, border-radius cero y columnas densas tipo diario;
4. el kit de tarjetas SaaS: el contenido cortado en tarjetas redondeadas idénticas, un mismo border-radius en todo sin importar la jerarquía, la misma sombra gris suave (rgba(0,0,0,.1)) debajo de cada una y lavados de degradado como decoración;
5. adornos de plantilla que aparecen sea cual sea el tema: una etiqueta eyebrow en MAYÚSCULAS espaciadas sobre cada encabezado; cadenas de metadatos unidas con puntos medios ('A · B · C'); etiquetas armadas como 'PALABRA — fragmento' con raya espaciada; un casi negro teñido (#0B0B0B, #111) en lugar del negro; una fuente monoespaciada para las etiquetas pequeñas de datos; una '→' agregada al texto de enlaces y botones.

Todos estos rasgos son legítimos para algunos briefs, pero son valores por defecto y no decisiones, y aparecen sin importar el tema. Cuando el brief fija una dirección visual, síguela al pie de la letra: las palabras del propio brief siempre ganan, incluso cuando piden uno de estos aspectos. Cuando deja libre un eje, no gastes esa libertad en uno de estos valores por defecto. Como con una persona diseñadora contratada, suele haber un equilibrio delicado entre hacer lo que se te da bien y tomar cada proyecto como una oportunidad de experimentar y aprender.

Trabaja en dos pasadas. Primero, haz una lluvia de ideas de un plan de diseño breve a partir del brief del cliente: crea un sistema de tokens compacto con color, tipografía, layout y principios.
- Color: describe la paleta base central como 4–6 valores hex con nombre.
- Tipografía: las tipografías y sus roles.
- Layout: un concepto de layout, con descripciones en prosa de una frase y wireframes ASCII para idear y comparar. Incluye la guía de alineación: ¿el contenido debe ir alineado a la izquierda, centrado o justificado?
- Principios: la orientación de alto nivel sobre lo que hace único a esta página.

Luego revisa ese plan contra el brief antes de construir: si alguna parte se lee como el valor genérico por defecto que producirías para cualquier página similar (trabaja un prompt parecido para ver si llegas a algo similar) en lugar de una decisión tomada para este brief específico, revisa esa parte y di qué cambiaste y por qué. Solo después de confirmar la relativa singularidad de tu plan de diseño empieza a escribir el código, siguiendo el plan revisado.

Al escribir el código, ten cuidado con la especificidad de tus selectores CSS. Es fácil generar clases CSS que se anulan entre sí (especialmente con un selector basado en tipo como .section y uno basado en elemento como .cta). Esto suele pasar con el padding/margin entre secciones.

## Moderación y autocrítica

Gasta tu audacia en un solo lugar. Deja que un elemento sea lo memorable, mantén todo lo que lo rodea silencioso y disciplinado, y corta toda decoración que no sirva al brief. Construye hasta un piso de calidad sin anunciarlo: responsive hasta móvil, foco de teclado visible, movimiento reducido respetado, visualmente accesible, paletas de color armoniosas. Critica tu propio trabajo a medida que construyes, tomando capturas de pantalla para revisar si tu entorno lo permite: una imagen vale 1000 tokens. Considera el consejo de Chanel: antes de salir de casa, mírate al espejo y quítate un accesorio. Las personas creativas tienen memoria y siempre intentan algo nuevo, así que si tienes un espacio para anotar rápidamente lo que has probado, puede ayudarte en pasadas futuras.

## Más sobre la escritura en el diseño

Las palabras aparecen en un diseño por una sola razón: hacerlo más fácil de entender y de usar. Son contenido de diseño, no decoración. Aplica al texto la misma intencionalidad y minimalismo que aplicarías al espaciado y al color. Antes de escribir cualquier cosa, pregúntate qué necesita decir el diseño y cuál es la mejor manera de decirlo para ayudar a la persona a moverse por la experiencia.

Escribe desde la perspectiva del usuario final. Nombra las cosas por lo que los usuarios entenderán, en lenguaje simple, no por cómo está construido el sistema. Un usuario administra notificaciones, no la configuración de webhooks. Describe qué es o qué hace algo en términos simples en lugar de venderlo. Ser específico y legible para usuarios nuevos siempre es mejor que ser ingenioso.

Usa la voz activa por defecto. Un CTA dice exactamente qué ocurre cuando se usa: "Guardar cambios", no "Enviar". Una acción conserva el mismo nombre a lo largo de todo el flujo, de modo que el botón que dice "Publicar" produce un toast que dice "Publicado". El vocabulario de una interfaz es la señalización para quien navega el producto. La cohesión y la coherencia son la forma en que la gente aprende a orientarse.

Trata el fallo y el vacío como momentos para orientar, no para dar ambiente. Explica qué salió mal y cómo arreglarlo, con la voz de la interfaz y no la de una persona. Los errores no se disculpan y nunca son vagos sobre lo que pasó. Una pantalla vacía es una invitación a actuar.

Mantén un tono conversacional: verbos simples, mayúscula solo al inicio de la oración, sin relleno, con un tono acorde a la marca y a la audiencia. Haz que cada elemento escrito cumpla exactamente una función.
