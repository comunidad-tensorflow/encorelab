# Progreso

Memoria del trabajo de idiomas. Quien retome lee primero este archivo, después [`PLAN.md`](PLAN.md). Se actualiza antes de empezar cada paso y al terminarlo.

## Dónde estamos

**Primera entrega en curso.** Visto bueno de la persona el 2026-12-30: empezar, con los nombres del glosario aprobados.

| Paso | Estado |
|---|---|
| Inventario, plan y glosario | hecho y revisado, 2026-12-30 |
| Visto bueno del plan y de los nombres del glosario | dado, 2026-12-30 |
| Primera entrega (el programa), pasos 1.1 a 1.7 | en curso: ver la tabla de abajo |
| Segunda entrega (las traducciones), pasos 2.1 a 2.9 | sin empezar |

## Primera entrega, paso a paso

Se ejecuta en este orden. Un paso se marca hecho cuando cumple su «Listo cuando» del plan y tiene su commit.

| Paso | Estado |
|---|---|
| 1.1 Glosario cerrado y red de seguridad | hecho |
| 1.3 Fallas que ya existen | sin empezar |
| 1.4 Motor, textos a sus archivos y skills a `locales/es/` | sin empezar |
| 1.2 Separar lo que el programa lee de lo que muestra | sin empezar |
| 1.5 Elegir y cambiar idioma | sin empezar |
| 1.6 Mensajes en inglés y portugués | sin empezar |
| 1.7 Revisión final | sin empezar |

## Para retomar

- Base: `a7f116a`, versión 1.7.0. La suite pasa completa: 1.509 pruebas, 8 saltadas, unos 2 minutos en Linux.
- El orden importa. Primero separar claves de textos con todo en español, después mover los textos, después traducir los mensajes, después los agentes y al final las guías.
- Un paso termina cuando se cumple su columna «Listo cuando» de la sección 10 del plan.
- Los puntos donde el programa vuelve a leer su propio texto están en la sección 8 del inventario. Es lo primero que hay que tener a la vista al tocar un módulo.
- Los instaladores se bajan de `main`: la pregunta de idioma queda apagada hasta que la 1.8.0 esté en PyPI (paso 2.9).
- Las tandas de traducción se lanzan de a pocas, y se anota aquí cuáles antes de lanzarlas.

## Traducción de los agentes

Se marca cada equipo al pasar las pruebas de paridad y de citas.

| Equipo | Agentes | EN | PT |
|---|---:|:-:|:-:|
| `core/build` | 2 | · | · |
| `core/commands` | 11 | · | · |
| `core/data` | 1 | · | · |
| `core/design` | 2 | · | · |
| `core/discovery` | 7 | · | · |
| `core/ideation` | 1 | · | · |
| `core/preflight` | 1 | · | · |
| `core/security` | 1 | · | · |
| `core/shared` | 4 | · | · |
| `extended/bugs` | 5 | · | · |
| `extended/docs` | 10 | · | · |
| `extended/forward` | 14 | · | · |
| `extended/ideation` | 6 | · | · |
| `extended/migration` | 8 | · | · |
| `extended/newproject` | 5 | · | · |
| `extended/pricing` | 7 | · | · |
| `extended/quality` | 8 | · | · |
| `extended/translators` | 1 | · | · |
| `vendored/frontend` | 2 | · | · |
| `README`, guías y comunidad | · | · | · |

## Bitácora

- **2026-12-30.** Se midió el texto, se leyó el código por áreas y se escribieron los cuatro archivos de esta carpeta. Se probaron en una copia, sin tocar el repositorio, los cambios más delicados: leer respuestas en los tres idiomas, el filtro de nombres internos con una tabla por idioma y el cambio de skills con la función de actualizar que ya existe. Los tres funcionan.
- **2026-12-30, revisión.** Tres lecturas independientes: que se pueda construir, que no falte nada y que los nombres suenen bien en inglés y portugués. Se probó en una copia mover las skills a `locales/es/` (12 líneas en 10 archivos, la suite pasa) y sacar los textos de `routes.py` y parte de `assisted.py` (sus pruebas pasan sin tocarlas). Salieron 77 observaciones y se aplicaron casi todas; donde dos se contradecían, se eligió lo más simple. Las que más cambiaron el plan: la pregunta de los instaladores se enciende después de publicar, el idioma del computador y el del proyecto se deciden por separado, los nombres se aprueban antes de los mensajes, y una falla nueva: con una carpeta de agentes que no existe, `update` borra los agentes del proyecto.
- **2026-12-31, paso 1.1.** Glosario cerrado con el visto bueno. Las 5 pruebas que leían «la última entrada» del `CHANGELOG` ahora piden la 1.7.0 por su número. La red de seguridad es una captura de todo lo que el programa muestra hoy (la ayuda de cada comando, el ejemplo completo, unos 130 comandos sueltos y todas las constantes): se guarda fuera del repositorio y se compara después de cada paso.
