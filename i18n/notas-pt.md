# Notas de la traducción al portugués de Brasil

Elecciones de términos que se repiten y no están en [`GLOSARIO.md`](GLOSARIO.md), y dudas abiertas. El glosario manda. Quien traduce la tanda siguiente lee esto primero y usa lo mismo.

## Elecciones

| Español | Elección | Por qué |
|---|---|---|
| corre, vuelve a correr | rode; rode … de novo | «correr» en PT es correr con las piernas. «ejecutar» un producto también es «rodar» |
| escribe (un comando) | digite | «escreva» queda para textos y archivos |
| cerrar (fase, etapa, hipótesis); fase cerrada | encerrar; fase encerrada | Es lo que se dice de una etapa. «concluído» queda para el ciclo |
| se detiene al cerrar | para ao terminar | «para ao encerrar» se lee trabado |
| la entrega no cierra | a entrega não fecha | · |
| el brief o el plan ya está cerrado | fechado | «encerrado» diría que se acabó, no que quedó decidido |
| en curso | em andamento | · |
| poner al día, actualizar | atualizar | Una sola palabra: siempre se dice qué se actualiza (el kernel o los agentes del proyecto) |
| anotar, registrar | registrar | «anotar» suena a cuaderno |
| guardar (archivo, respuesta) | salvar | Lista de formas de Brasil del glosario. «guardar as dúvidas» sí se dice: es dejarlas para después |
| quitar, eliminar (agentes, comandos) / borrar un archivo | remover / excluir | · |
| conservar, conservados | manter, mantidos | · |
| agregar | acrescentar | · |
| cambiar (el modo, la ruta) | mudar | «alterada» queda para la decisión que cambió la persona |
| lo modificaste tú | você modificou | · |
| no se toca, no tocar | não mexer; “ninguém mexe no seu sistema”; “fica como está” | «não é tocado» suena traducido |
| toca (una parte del sistema) | afeta; “área afetada” | · |
| por revisar / por aplicar / por responder | a revisar / a aplicar / a responder | Sigue al glosario |
| sin preguntar | sem perguntar. Con número, el número va al final: “sem perguntar na etapa: 3” | «3 sem perguntar» no se entiende |
| pregunta solo lo decisivo | pergunta só o que é decisivo | · |
| 🟢 N firme · 🟡 N al ojímetro · 🔴 N cacho | 🟢 firme: N · 🟡 no olhômetro: N · 🔴 lacunas: N | «3 lacuna» no concuerda |
| cacho respondido / resuelto por supuesto | preenchida / preenchida por suposição | Sigue a «preencher uma lacuna» |
| la persona lo pide o lo hace | se a pessoa pedir ou fizer isso ela mesma | · |
| quién firma | quem assina | · |
| manda (la ruta, la persona) | quem manda é…; vale | · |
| el modo que conviene | modo indicado | · |
| cómo se recorre la ruta | o jeito de percorrer a rota | · |
| camino (rótulo, cuando es la ruta elegida) | Rota | «Etapas» ya es otro rótulo en el mismo recuadro. El rótulo «Camino» que muestra Preflight → … sí es «Etapas» |
| en detalle, detalle: | em detalhes; Detalhes: | El rótulo «Detalhe» del archivo de decisiones es el del glosario |
| conviene saber | vale a pena saber | · |
| copia aparte | cópia separada | · |
| versión nueva (del sistema) | nova versão | «versão nova» se usa para la del programa EncoreLab |
| hay una versión nueva (del programa) | há uma versão nova | · |
| puerta (de una fase) | gate | Es la compuerta |
| evidencias desplazadas / faltantes / sin sello | deslocadas / faltando / sem selo | · |
| línea base | linha de base | · |
| objetivo (de una métrica) | meta | «objetivo» queda para el del brief |
| comandos de usuario / carpeta de usuario | comandos de usuário / pasta de usuário | · |
| instalado a nivel de usuario | no nível do usuário | · |
| Primario, primer modelo / Secundario | Principal / Secundário | · |
| enlace (de carpeta) | link | · |
| sin permiso, revisa de quién es esa carpeta | sem permissão. Veja quem é o dono dessa pasta e tente de novo | Frase fija: sale en varios comandos |
| no pude … | não consegui … | Frase fija |
| este proyecto aún no tiene EncoreLab | este projeto ainda não tem EncoreLab | Frase fija |
| por defecto, default / repetible | padrão: X, por padrão / pode repetir | Ayuda de los comandos |
| p. ej., ej. | p. ex., ex.: | · |
| uso: | uso: | · |
| sin dato, sin datos | sem dados | · |
| equipo a pedido (detrás de un comando) | (equipe sob demanda) | Sigue al glosario |
| función suelta, cambio chico | função avulsa, mudança pequena | · |
| por ella (en un encargo al agente) | por ela, siempre con «a pessoa» antes | · |

Reglas que se siguieron:

- **Los nombres de personaje con preposición se contraen:** da Bússola, dos Fiscais, do Vigia. Sin contracción llevan el artículo con mayúscula: “A Bússola confirma”, “para A Bússola”.
- **Las etapas llevan artículo dentro de una frase:** a Ideia, a Forja, a Guinada, o Ofício, a Obra, o Encore. Preflight va sin artículo cuando se puede.
- **El producto lleva artículo:** o EncoreLab, o Claude Code, o Codex, o Gemini CLI. Sin artículo solo en “ainda não tem EncoreLab” y “projeto EncoreLab”.
- **Preflight y encore se explican una vez,** en la lista de etapas: “a checagem antes do voo” (`routes.stage_what.preflight`) y “o bis” (`routes.stage_what.encore`).
- **Fases en la ayuda y en las tarjetas:** se muestran por su id (`datos`, `revision`), igual que en español.

## Dudas

- `cards.tokens.millones_de_tokens`: el glosario pide «milhão» de 1 a menos de 2. Hay una sola clave, así que sale “1,2 milhões de tokens”. Para arreglarlo hace falta otra clave en el código.
- `routes.scenarios.rebuild.tips.1`: `/encoreauto hasta arquitectura` quedó tal cual porque va entre comillas invertidas. Si la skill en portugués entiende «até», conviene cambiarlo.
- `cli.cmd_decide.registrada_impacto`, `cli.cmd_decide.impacto` y `cli.cmd_decide.de_impacto`: el dato `{impact}` llega como valor guardado. En portugués se lee “impacto medio” o “impacto bajo”.
- `cli.cmd_hypothesis.si`, `cli.cmd_hypothesis.cerrada_como` y `cli.cmd_rutas.este_proyecto_lleva_una_ruta`: `{status}` también llega como valor guardado, en español (`abierta`, `en-curso`).
- La lista de comandos de `encorelab --help` no está en `mensajes/`: sale en español en cualquier idioma.
- `build_parser.idioma_en_que_el_asistente` y `build_parser.idioma_de_los_documentos_proyecto` dicen “projeto novo: es”, como el original. Revisar si el valor por defecto cambia con el idioma.
- La prueba «casi nada quedó sin traducir» cuenta textos que son iguales en los dos idiomas (comandos y datos). Son 7 y ninguno quedó por traducir. El tope es el 1 % de lo que ya está traducido: se cumple solo cuando haya más archivos.
