# Glosario

Español, inglés y portugués de Brasil. Manda sobre cualquier traducción: si un término está aquí, se usa este y no otro.

Los nombres en inglés y portugués son una **propuesta**. Se cierran antes de traducir los mensajes del programa (paso 1.1 de [`PLAN.md`](PLAN.md)), porque el programa ya los usa. Lo que más conviene mirar son los nombres de personaje de la sección «Los agentes y sus nombres de personaje».

## Cómo suena EncoreLab

Es directo, cercano y concreto. Explica con ejemplos de la vida diaria, tiene humor, y nunca infla lo que hizo. Eso se mantiene en los tres idiomas.

| | Español | English | Português (BR) |
|---|---|---|---|
| Trato | tú | you | você |
| Órdenes | «Corre», «Elige», «Muestra» | "Run", "Choose", "Show" | “Rode”, “Escolha”, “Mostre” |
| Variante | De Chile, sin modismos que confundan | De Estados Unidos, sin modismos regionales | De Brasil. Nunca formas de Portugal |
| Comillas | « » | " " | “ ” |
| Decimales y miles | 1.234,5 | 1,234.5 | 1.234,5 |
| Porcentaje | 30 % | 30% | 30% |
| Números grandes | mil, millones | K, M | mil, milhão (de 1 a menos de 2), milhões |
| Fechas | 2026-12-30 | 2026-12-30 | 2026-12-30 |

Reglas para los tres:

1. **Traducir el sentido, no las palabras.** Si una frase suena traducida, se escribe de nuevo.
2. **Una idea por frase.** Hasta unas 25 palabras en lo que lee la persona.
3. **Sin raya larga.** Se usa punto, coma, dos puntos o paréntesis. En inglés es la costumbre que más se cuela.
4. **«La persona», no «el usuario».** Es «the person» y «a pessoa». Cuando se le habla directo, «you» y «você».
5. **Las palabras técnicas que ya se usan en inglés quedan en inglés:** *commit*, *pull request*, *backend*, *token*, *prompt*, *handoff*, *kernel*, *hook*, *skill*, *spec*, *checkpoint*, *engine*. En portugués siempre con el mismo género: **o** commit, **o** pull request, **o** token, **o** prompt, **o** handoff, **o** kernel, **o** hook, **o** checkpoint, **o** diff, **o** subagente; **a** skill, **a** spec, **a** engine.
6. **Los emojis que son señal** (🟢 🟡 🔴 ⛔ ✓ ✗ ⚠ ○) quedan iguales.
7. **Las claves se citan tal cual y se explican.** En inglés: "`--impact alto` (high)". Nunca se traduce el valor.
8. **La etiqueta de un menú empieza con un verbo en su forma base.** El programa la mete en medio de otra frase.
9. **Un archivo con nombre en español se explica la primera vez:** "`bitacora.md`, the logbook"; “`bitacora.md`, o diário de bordo”.
10. **Los huecos de los ejemplos sí se traducen,** siempre con esta lista: `<archivo>` es `<file>` y `<arquivo>`; `<módulo>` es `<module>` y `<módulo>`; `<pedido>` es `<request>` y `<pedido>`; `<ruta>` es `<route>` y `<rota>`; `ruta:línea` es `path:line` y `caminho:linha`.

Lo que no se traduce nunca (comandos, valores, archivos, marcas) está en la sección 7 de [`INVENTARIO.md`](INVENTARIO.md).

Portugués de Brasil, no de Portugal:

| Sí | No |
|---|---|
| arquivo, tela, usuário, equipe | ficheiro, ecrã, utilizador, equipa |
| está rodando | está a rodar |
| fato, contato, projeto | facto, contacto, projecto |
| baixar, excluir, salvar (en botones y comandos) | descarregar, eliminar, guardar |
| banco de dados | base de dados |
| registro, controle | registo, controlo |
| planejar, acessar, compartilhar | planear, aceder, partilhar |
| adendo | adenda |
| o terminal | a terminal |

## Términos

En la nota, «FALSO AMIGO» marca una palabra que se parece a la española y significa otra cosa.

### Marca, lemas y método

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| EncoreLab | EncoreLab | EncoreLab | No se traduce. Igual en los tres |
| Otra vez, y mejor (lema) | Once more, and better | Mais uma vez, e melhor | «mais uma» recuerda al público que pide otra canción. El banner se hace una vez por idioma |
| encore (el bis) | encore | encore, y la primera vez «encore, o bis do show» | No se traduce. En Brasil se dice «bis»: se explica una vez y se sigue con encore por la marca |
| vuelve al escenario para el encore | comes back on stage for the encore | volta ao palco para o bis | «palco» para el escenario de teatro; «cenário» es otra cosa |
| El agente declara, el kernel verifica | The agent claims, the kernel verifies | O agente declara, o kernel verifica | «claims» en inglés hace juego con la claim del sistema |
| El Método Encore: vibe coding con rumbo | The Encore Method: vibe coding with direction | O Método Encore: vibe coding com rumo | «vibe coding» se deja en inglés |
| Evidencia, no fe | Evidence, not faith | Evidência, não fé | · |
| gobierno / gobernado (lema del instalador y del `README`) | governance / governed | governança / governado | FALSO AMIGO: «government» y «governo» son el Estado. «Real governance», «Governança de verdade» |
| re-desarrollar | redevelop | redesenvolver | · |
| intención, hipótesis, flujo, evidencia (los cuatro tiempos) | intent, hypothesis, flow, evidence (the four movements) | intenção, hipótese, fluxo, evidência (os quatro tempos) | «movements» es la palabra musical en inglés; «times» se leería como veces |
| Cuatro actos y un encore | Four acts and an encore | Quatro atos e um encore | En el código dice «tres actos» (`state/machine.py:3`): se corrige antes de traducir |
| acto | act | ato | En PT-BR sin «c» |
| etapa | stage | etapa | El identificador `etapa` del modo no cambia. En inglés «stage» también es escenario: buen guiño, sin confusión |
| fase | phase | fase | No mezclar con stage |
| ciclo / vuelta (de la idea, de mejora) | cycle / round | ciclo / rodada | «another round of the idea», «mais uma rodada da ideia». «Lap» es de pista y «volta da ideia» se lee como que la idea regresa |
| vuelta atrás | rollback | rollback | · |
| ronda (de revisión, de preguntas, de debate) | round | rodada | FALSO AMIGO: «ronda» en PT es solo la del vigilante |

### Etapas

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| Preflight | Preflight | Preflight | No se traduce. En PT se glosa «checagem antes do voo» la primera vez |
| Idea | Idea | Ideia | PT-BR actual sin tilde |
| Forja | Forge | Forja | En inglés calza con /encoreforge |
| Giro | Shift | Guinada | «dar uma guinada» es cambiar de rumbo con fuerza. «Virada» no sirve: en Brasil es el momento en que el sistema nuevo entra en producción (*cutover*). «Giro» suena a capital de giro |
| Oficio | Craft | Ofício | «Ofício» también es una carta oficial, pero junto a Forja y Obra se entiende como artesanía («ossos do ofício») |
| Obra | Build | Obra | En inglés «work» sería ambiguo; Build calza con /encorebuild |
| Encore (etapa) | Encore | Encore | No se traduce. Igual |

### Rutas

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| ruta | route | rota | Una ruta de archivo es otra cosa: «path» en inglés y «caminho do arquivo» en portugués |
| caminos de entrada; rótulo «Camino» | ways in; «Stages» | pontos de partida; «Etapas» | «path» y «caminho» quedan reservados para archivos |
| dejar la ruta / dejada | leave the route / left | sair da rota / abandonada | No confundir con detenida: una ruta detenida sigue abierta |
| nuevo | `nuevo` · From an idea to a prototype | `nuevo` · Da ideia ao protótipo | El id no se entiende en inglés: mostrarlo siempre con su frase. Los títulos de ruta tienen un tope de 49 letras |
| mejora | `mejora` · From an idea to improving an existing system | `mejora` · Da ideia à melhoria de um sistema existente | En PT es «melhoria»; el id queda `mejora` |
| forge | `forge` · Understand and document a system | `forge` · Entender e documentar um sistema | · |
| evoluciona | `evoluciona` · Evolve a system on its current technology | `evoluciona` · Evoluir um sistema na mesma tecnologia | Id siempre con su frase |
| rebuild | `rebuild` · From a legacy system to a modernized version | `rebuild` · Do sistema legado à versão modernizada | · |
| shift | `shift` · Migrate while keeping the exact behavior | `shift` · Migrar mantendo exatamente o mesmo comportamento | OJO: en inglés la ruta shift y la etapa Shift se llaman igual. Decir siempre «the `shift` route» y «the Shift stage» |
| medida / ruta a la medida | `medida` · Tailored route | `medida` · Rota sob medida | «custom route» suena a configuración técnica; «tailored» conserva la idea de hecho para ti |

### Modos y niveles

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| paso / paso a paso | Step by step | Passo a passo | Id `paso` fijo |
| etapa autónoma | Autonomous stage | Etapa autônoma | En PT-BR autônoma con circunflejo |
| piloto automático | Autopilot | Piloto automático | En inglés una palabra |
| por etapas / todas las etapas seguidas | stage by stage / all stages in a row | etapa por etapa / todas as etapas seguidas | Ids por-etapas y seguidas fijos |
| ligero, completo, detallado | Light, Full, Detailed | Leve, Completo, Detalhado | FALSO AMIGO: «ligeiro» es rápido, apurado |
| esencial (doc_level) | essential | essencial | El valor guardado no cambia; en PT lleva doble s |

### Fases

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| init (fase) | start | início | Id fijo. |
| ideacion (fase) | ideation | ideação | Id fijo |
| reconocimiento (fase) | recon | reconhecimento | «recognition» sería error: es reconocer una cara, no un terreno |
| excavacion (fase) | excavation | escavação | Va con el arqueólogo |
| interpretacion (fase) | interpretation | interpretação | Id fijo |
| datos / datos-objetivo (fases) | current database / target database | banco atual / banco de destino | Es la base que existe y la que se diseña. El rótulo «Datos» de la tarjeta queda en Data / Dados |
| generacion (fase) | spec writing | geração das specs | «generation» solo no dice de qué |
| revision (fase) | review | revisão | «revision» en inglés es una versión corregida, no una revisión |
| ronda (fase) | security sweep | ronda de segurança | Aquí sí: «ronda» en PT es la vuelta del vigilante |
| arquitectura, diseno, construccion (fases) | architecture, design, construction | arquitetura, design, construção | En PT-BR «design» y no «desenho», que es dibujo |
| control (fase) | security check | controle de segurança | «control» solo, en inglés, es mando |
| entrega (fase) | delivery | entrega | · |
| concluido (fase) | completed | concluído | Id sin tilde |

### Los agentes y sus nombres de personaje

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| El Director (`encorelab`) | The Conductor | O Maestro | Es director de orquesta, y en Brasil eso es «maestro». Ojo: El Maestro en español es otro personaje, el arquitecto |
| El Director en piloto automático (`encoreauto`) | The Conductor on autopilot | O Maestro no piloto automático | · |
| El Inventor (`encore-inventor`) | The Inventor | O Inventor | · |
| El Sapo (`encore-scout`) | The Scout | O Olheiro | «Sapo» en Chile es el que mira. El inglés calza con el identificador y con la fase; «Lookout» suena a vigilancia, que es del Sereno. Olheiro es vigía y cazatalentos: conserva oficio y guiño |
| El Viejo (`encore-archaeologist`) | The Old-Timer | O Veterano | El que se acuerda de todo. «O Velho» suena despectivo |
| El Sabueso (`encore-detective`) | The Bloodhound | O Farejador | FALSO AMIGO: «sabujo» es servil. Bloodhound también se dice de un detective: guarda el animal y el oficio |
| El Topógrafo (`encore-cartographer`) | The Surveyor | O Topógrafo | · |
| El Bodeguero (`encore-dba`) | The Quartermaster | O Almoxarife | FALSO AMIGO: «bodega» es un bar de mala muerte en Brasil y un almacén de barrio en EE. UU |
| El Escribano (`encore-writer`) | The Scribe | O Escrivão | Escrivão es el que deja constancia oficial, como el notario de la analogía |
| El Sereno (`encore-sereno`) | The Night Watchman | O Vigia | FALSO AMIGO: «sereno» en Brasil es rocío o alguien calmado. El comando /encoresereno queda igual |
| El Maestro (`encore-architect`) | The Architect | O Arquiteto | «Maestro» en PT e inglés es director de orquesta. En la guía de analogías el título no puede repetir el alias: «the one who draws the plans», «quem desenha a planta» |
| El Maestro Técnico (`encore-developer`) | The Master Builder | O Mestre de Obras | El oficio exacto de quien dirige la obra; en PT hace juego con la etapa Obra. Título de la analogía en PT: «quem toca a obra» |
| El Vitrinero (`encore-ui-designer`) | The Display Artist | O Vitrinista | «window dressing» en inglés es maquillar algo: evitarlo |
| El Copuchento (`encore-ux-researcher`) | The Nosy Neighbor | O Bisbilhoteiro | El que pregunta todo. «Fofoqueiro» divulga secretos: mal para quien entrevista usuarios |
| El que saca la esencia (`encore-extract-soul`) | The Essence Distiller | O Destilador da Essência | El programa pega el alias a un verbo: un nombre que empieza con «Quem…» se lee como refrán |
| El que hace el inventario de calidad (`encore-refactor`) | The Quality Inventory Specialist | O especialista em inventário de qualidade | · |
| El especialista en reordenar (`encore-restructure`) | The Restructuring Specialist | O especialista em reorganizar | En PT «reordenar» es cambiar el orden de una lista |
| El especialista en simplificar (`encore-simplify`) | The Simplification Specialist | O especialista em simplificar | · |
| El especialista en separar por módulos (`encore-modularize`) | The Modularization Specialist | O especialista em separar em módulos | · |
| El especialista en desacoplar (`encore-decouple`) | The Decoupling Specialist | O especialista em desacoplar | · |
| El especialista en unificar el estilo (`encore-standardize`) | The Style Consistency Specialist | O especialista em unificar o estilo | · |
| El especialista en velocidad (`encore-performance`) | The Speed Specialist | O especialista em velocidade | · |
| El que registra la falla (`encore-debugger`) | The Bug Reporter | O Relator de Falhas | Solo registra, no arregla: «debugger» confundiría |
| El que corrige la falla (`encore-debugger-fix`) | The Bug Fixer | O especialista em corrigir falhas | · |
| El inspector a fondo (`encore-depth-inspection`) | The In-Depth Inspector | O inspetor minucioso | · |
| El equipo de ideas (6 agentes) (`encore-brainstorm`) | The Ideas Team (6 agents) | A equipe de ideias (6 agentes) | «equipe», no «equipa», que es de Portugal |
| El equipo de proyecto nuevo (5 agentes) (`encore-greenfield`) | The New Project Team (5 agents) | A equipe de projeto novo (5 agentes) | · |
| El especialista que indique el inventario | The specialist the inventory points to | O especialista que o inventário indicar | · |
| La Brújula (`encore-strategist`) | The Compass | A Bússola | · |
| Los Fiscales (`encore-reviewer`, `encore-optimizer`) | The Examiners | Os Fiscais | «Prosecutors» suena a juicio penal. Examiner es quien revisa y cuestiona. En Brasil «fiscal» es el inspector: calza exacto |
| Fiscal A (Reviewer) / Fiscal B (Optimizer) | Examiner A / Examiner B | Fiscal A / Fiscal B | Plurales: examiner/examiners, fiscal/fiscais |

### Confianza, claims y revisión

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| FIRME | FIRM | FIRME | No usar SOLID: choca con los principios SOLID |
| AL OJÍMETRO | EYEBALLED | NO OLHÔMETRO | «olhômetro» existe en Brasil con el mismo chiste. En inglés «eyeballed» es medir a ojo; glosar «inferred, no direct evidence» |
| CACHO | GAP | LACUNA | FALSO AMIGO FUERTE: «cacho» en Brasil es racimo, rizo o amorío. «Pepino» guarda el chiste pero dice problema, no información que falta. En inglés GAP coincide con el valor interno |
| responder un cacho | fill a gap | preencher uma lacuna | Nadie «responde» un gap ni una lacuna |
| cacho abierto o pendiente | open gap | lacuna em aberto | · |
| cacho bloqueante / ⛔ bloqueante | blocking gap / ⛔ blocking | lacuna bloqueante / ⛔ bloqueante | El rótulo se vuelve a leer: aceptar los tres |
| claim | claim | claim (femenino: a claim, as claims) | No se traduce. En textos para la persona, PT puede glosar «afirmação». En inglés no usar «claim» como verbo para otra cosa, salvo en el lema |
| evidencia | evidence | evidência | El campo `evidencia` de las tareas no cambia. En inglés es incontable: «a piece of evidence» |
| hecho / hechos | fact / facts | fato / fatos | En PT-BR «fato»; «facto» es de Portugal |
| alucinación | hallucination | alucinação | Término corriente |
| muestra (de claims) | sample | amostra | «mostra» en PT es una exposición |

### Rótulos que imprime el programa

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| RUTA A LA MEDIDA · … | TAILORED ROUTE · … | ROTA SOB MEDIDA · … | Kernel y skill del mismo idioma |
| PARA TI | FOR THE AGENT | PARA O AGENTE | Es la parte que solo lee el agente. En inglés y portugués se dice sin vueltas, por si la persona lo ve |
| PEGA ESTO | PASTE THIS | COLE ISTO | FALSO AMIGO: «pegar» en PT es agarrar |
| OPCIONES · VALORES · TEMAS · PREGUNTAS | OPTIONS · VALUES · TOPICS · QUESTIONS | OPÇÕES · VALORES · TEMAS · PERGUNTAS | · |
| DESPUÉS | THEN | DEPOIS | El texto que cita el rótulo «DESPUÉS» se traduce junto con él |
| REGLA | RULE | REGRA | · |
| ENCARGO | ASSIGNMENT | MISSÃO | FALSO AMIGO: «encargo» en PT es carga o tributo. «Tarefa» queda para las tareas ODD |
| CIERRE | CLOSING | FECHAMENTO | · |
| ENTREVISTA | INTERVIEW | ENTREVISTA | El estado guardado `entrevista` no cambia |
| RUTA DETENIDA | ROUTE STOPPED | ROTA PARADA | «paused» sería inexacto: espera una decisión |
| Esto entendí | Here's what I understood | O que eu entendi | La cita y el título se traducen juntos |
| Lo que habría preguntado | What I would have asked | O que eu teria perguntado | Rótulo que se vuelve a leer |
| Tu respuesta / Respuesta | Your answer / Answer | Sua resposta / Resposta | Donde escribe la persona: leer siempre los tres idiomas |
| Detalle · Respuestas sin aplicar · Ciclos anteriores · Revisión | Detail · Unapplied answers · Earlier cycles · Review | Detalhe · Respostas não aplicadas · Ciclos anteriores · Revisão | Marcan dónde termina una respuesta |
| Rótulos de la tarjeta (Ruta, Objetivo, Fiscales, Datos, Seguridad, Hipótesis, Claims, Producto, Paridad, Total) | Route, Goal, Examiners, Data, Security, Hypotheses, Claims, Product, Parity, Total | Rota, Objetivo, Fiscais, Dados, Segurança, Hipóteses, Claims, Produto, Paridade, Total | Ninguno pasa de 11 letras: la columna es de 12 |
| Más rótulos de la tarjeta: Etapa, Qué hizo, Archivos, Decisiones, Pendiente, Duración, Fases, Resultado, Calidad, Alertas | Stage, What it did, Files, Decisions, Open, Duration, Phases, Result, Quality, Alerts | Etapa, O que fez, Arquivos, Decisões, Em aberto, Duração, Fases, Resultado, Qualidade, Alertas | Mismo tope de 11 letras |
| Sigue, Siguiente, Por qué, Antes, Además | Up next, Next step, Why, First, Also | A seguir, Próximo, Por quê, Antes, Além disso | «Sigue» y «Siguiente» son dos rótulos distintos: no pueden quedar iguales |
| Columnas del resumen: Decis., Qué dejó | Choices, What it left | Decis., O que deixou | La columna «Decis.» tiene 8 letras de ancho y la de «Fases», 7 |
| tal cual | exactly as is | sem mudar nada | · |

### Términos de trabajo

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| compuerta | gate | gate (masculino: o gate) | «comporta» en PT es de represa; quality gate se usa tal cual en Brasil |
| compuerta forzada | forced gate | gate forçado | · |
| tarjeta | card | cartão | FALSO AMIGO: «tarja» es una franja. «Cartão» se entiende en un tablero |
| piloto / vuelo / despegar / aterrizar | autopilot / flight / take off / land | piloto automático / voo / decolar / pousar | La metáfora funciona entera en los tres idiomas |
| aterrizaje | landing | pouso | «aterrissagem» también sirve; pouso es más corto |
| paridad | parity | paridade | Glosar la primera vez |
| escenario | scenario | cenário | Distinto del escenario de teatro: palco |
| handoff | handoff | handoff (masculino) | No se traduce. Es también nombre de archivo y de flag |
| brief | brief | briefing en prosa; `brief.json` y `encorelab brief` iguales | En Brasil se dice briefing |
| supuesto / por supuesto | assumption / by assumption | suposição / por suposição | FALSO AMIGO: «suposto» es presunto. Y «of course» sería el otro «por supuesto» |
| decisión | decision | decisão | Los números `D-001` no cambian |
| Por revisar / confirmada / cambiada por la persona | to review / confirmed / changed by the person | a revisar / confirmada / alterada pela pessoa | Los estados guardados no cambian |
| impacto alto, medio, bajo | high, medium, low | alto, médio, baixo | En los comandos citados se deja el valor guardado |
| esencia | essence | essência | El archivo `esencia.md` no cambia. Una vez puede decirse «core document» |
| especificación / spec | specification / spec | especificação / spec | «spec» queda igual |
| unidad | unit | unidade | El rótulo se vuelve a leer; en inglés no confundir con unit test |
| legado | legacy system (o «legacy code») | sistema legado | En inglés nunca «the legacy» solo: es una herencia |
| rebanada / slice | slice | fatia | · |
| por partes | incrementally; «incremental plan» | por partes; «plano em partes» | En inglés «by parts» no se dice |
| deriva | drift | desvio (drift) | «drift» entre paréntesis la primera vez en PT |
| bitácora | logbook | diário de bordo | El archivo `bitacora.md` no cambia. «diário» solo sería personal; mantiene la metáfora del viaje |
| ola (BOI) | wave | onda | · |
| apuesta / hipótesis | bet / hypothesis | aposta / hipótese | El campo `hipotesis` no cambia. FALSO AMIGO cercano: «apostila» es un cuaderno de curso, no una apuesta |
| abierta, confirmada, refutada, inconclusa, retirada | open, confirmed, refuted, inconclusive, withdrawn | aberta, confirmada, refutada, inconclusiva, retirada | «descartada» se muestra como retirada: conservar la diferencia |
| inventario | inventory | inventário | En Brasil también es el trámite de una herencia: el contexto lo aclara |
| a pedido (equipos) | on demand; en una frase, «when you need them» | sob demanda; en una frase, «quando precisar» | «a pedido» en PT se entiende como «por encargo» |
| por encargo (precios) | custom-built for a client | sob encomenda | · |
| acta de entrega | delivery report | termo de entrega | «ata» en Brasil es de reunión. En inglés calza con delivery-report.md |
| volcado | dump (schema-only dump) | dump (só da estrutura) | En Brasil se dice dump |
| mapeo | mapping | mapeamento | El archivo `mapeo.json` no cambia. Las acciones migrar, transformar, fusionar, dividir y descartar son valores fijos |
| base de datos (también «la base nueva», «la base actual») | database (the new database, the current database) | banco de dados (o banco novo, o banco atual) | Nunca «the new base». El motor de base de datos es «database engine» y «sistema de banco de dados» |
| corte (*cutover*) | cutover | virada (cutover) | · |
| respaldo | backup | backup | FALSO AMIGO: «respaldo» en PT es apoyo |
| bloqueo (el *hook* que protege el código) | write guard | trava de escrita | «⛔ bloqueante» es otra cosa y queda como está |
| asistente (de IA: Claude Code, Codex) | assistant | assistente | · |
| asistente (de `init`) | setup wizard | assistente de configuração | En español es la misma palabra: mirar cuál de los dos es |
| orquestador | orchestrator | orquestrador | · |
| tarea (ODD) | task | tarefa | · |
| pedido (de la persona) | request | pedido | · |
| pregunta decisiva | decisive question | pergunta decisiva | · |
| insumo | input | insumo | · |
| hallazgo | finding | achado | · |
| informe | report | relatório | «informe» en PT es un aviso |
| veredicto | verdict | veredito | · |
| premisa | assumption | premissa | · |
| adenda | addendum | adendo | · |
| corrida | run | execução | FALSO AMIGO: «corrida» en PT es carrera |
| escaneo | scan | varredura | · |
| alcance | scope | escopo | · |
| pantalla | screen | tela | · |
| mini-sitio | mini-site | minissite | · |
| retomar | pick up, resume | retomar | · |
| bucle por fase | phase loop | ciclo por fase | · |
| la persona | the person (hacia ella: you) | a pessoa (hacia ella: você) | Es neutro en género en los tres; no cambiar por «the user» o «o usuário» |
| continuar / sigue / dale | continue / go on / go ahead | continuar / segue / pode ir | La entiende el modelo, no un regex: basta con dar ejemplos del idioma |

### Palabras de Chile

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| pucha | ugh, honestly | poxa, puxa, putz | Muletilla antes de una duda: cada idioma lleva las suyas |
| po | (nada) | né, ué, uai | Relleno que se ignora |
| nomás | just | só, mesmo | Relleno que se ignora |
| dale | go ahead, sounds good, sure | beleza, combinado, perfeito, bora | Visto bueno. En PT, «claro» y «pode ser» son un sí a medias: se vuelve a preguntar. «Fechado» puede ser el dato mismo |
| chamullo | hand-waving | enrolação | Verso para tapar que no se sabe |
| cuidar la cuadra | looks after the block | cuida do quarteirão | «quadra» existe en algunas ciudades, pero también es cancha |
| chico, computador, recién, a lo más, botar | small, computer, just, at most, discard | pequeno, computador, acabou de, no máximo, descartar | Chilenismos suaves: traducir el sentido. «Botar» en PT-BR coloquial es poner |

### Falsos amigos

| Español | English | Português (BR) | Nota |
|---|---|---|---|
| no | no | não (la palabra «no» es «em + o») | «no servidor» quiere decir «en el servidor»: ojo al leer respuestas |
| más / mas | more / but | mais / mas | Sin tildes se confunden |
| todavía | yet, still | ainda | «todavia» en PT es «sin embargo» |
| borrar / borrador | delete / draft | apagar, excluir / rascunho | «borrar» en PT es manchar |
| carpeta, archivo, dirección, sitio, escritorio | folder, file, address, site, desktop | pasta, arquivo, endereço, site, área de trabalho | «carpete» es alfombra; «sítio», una finca; «escritório», una oficina; «direção», manejo o gerencia |
| firma / firmar, largo, contestar, cola | signature / sign, long, answer, queue | assinatura / assinar, longo, responder, fila | En PT «firma» es empresa, «largo» es ancho, «contestar» es impugnar y «cola» es pegamento |
| recorrer (la ruta); recorrido (de quien usa la pantalla) | go through, run; user journey | percorrer; jornada | «recorrer» en PT es apelar |
| ordenar (el código, la casa) | clean up, organize | organizar | «order» es pedir o mandar |
| actual | current | atual | «actual» en inglés es «real» |
| algo puntual | something specific | algo pontual | Nunca «punctual», que es llegar a la hora |
| rubro (pregunta de `init`) | industry | setor | «rubro» en PT es rojo |
| rato, apostilla | a while, · | um momento, · | «rato» es ratón y «apostila», un cuaderno de curso. Hoy no son un riesgo real |
