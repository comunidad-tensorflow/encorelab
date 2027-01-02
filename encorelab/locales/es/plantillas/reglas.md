{block_begin}
{regla_idioma}

# EncoreLab: re-desarrollar software, otra vez y mejor, con gobierno

Este proyecto tiene instalado **EncoreLab**. Tesis: *el agente declara, el kernel verifica*.
Para empezar o retomar escribe `{cmd}`: lee `{encore_dir}/state.json` y sigue desde la última
fase cerrada.

**«Continuar» basta.** Si la persona escribe solo «continuar», «sigue», «dale» o algo equivalente, sin comando,
y existe `{encore_dir}/state.json`: corre `encorelab resume`, lee las últimas entradas de
`{output_folder}/memoria/bitacora.md` y sigue con el comando que indica (`Ahora: …`), desde el avance registrado,
sin repetir lo hecho ni volver a preguntar lo que ya está en `memoria/respuestas.md`. En piloto automático
(`state.autopilot`) sigue sin pausas ni preguntas; por etapas, corre la etapa en curso y se detiene al cerrarla.

Los actos también se pueden llamar directo:

| Comando | Acto | Qué hace |
|---|---|---|
| `{p}encorelab` | 0 · Preflight | Brief: camino de entrada, objetivo, métricas, marca, Fiscales |
| `{p}encoreidea` | Idea | Ruta nuevo: de una idea a esencia y specs (El Inventor) |
| `{p}encoreforge` | I · Forja | Entiende el sistema: esencia y specs con evidencia + Los Fiscales |
| `{p}encoredatos` | Base de datos | El Bodeguero: entiende la base actual y diseña la nueva con su migración |
| `{p}encoresereno` | Seguridad | El Sereno: ronda al legado (alerta) y control al código nuevo (bloquea) |
| `{p}encoreshift` | II · Giro | Arquitectura futura, stack, migración y plan |
| `{p}encorecraft` | III · Oficio | UX/UI de la nueva versión (si hay interfaz) |
| `{p}encorebuild` | IV · Obra | Construcción ODD verificada y entrega |
| `{p}encoreloop` | Encore | Verificar deriva, otra ronda de Fiscales o un nuevo ciclo |
| `{p}encoreauto` | Piloto automático | Todo el ciclo de una vez y sin preguntar: decide, deja cada decisión escrita y sigue |
| `{p}encoreresume` | Retomar | Tras `/clear`: dónde quedó el último agente y qué comando sigue |
| `{p}encorelab medida` | Ruta a la medida | Algo puntual, o no saber por dónde empezar: preguntas simples y una ruta corta, de 1 a 3 etapas |

Cinco caminos (`route` del brief): idea → `nuevo` · idea sobre un sistema → `mejora` (siempre en copia aparte) ·
sistema → `forge` (entender), `evoluciona` (misma tecnología) o `rebuild` (mejor tecnología).

Además de esos caminos hay una ruta fuera del ciclo: la **ruta a la medida**, para algo puntual o para quien no sabe
por dónde empezar. Si `encorelab resume` dice «Ruta: a la medida», el paso que toca lo dice `encorelab medida next`.
Con la ruta aceptada o en curso manda esa ruta, y `encorelab state advance` no se usa hasta que termine o la persona
la deje. Si está a medio armar y la persona quiere el ciclo, en paso a paso pregúntale si la sigue o la deja. En los
modos sin preguntas sigue con el ciclo, que la archiva solo. El detalle está en `references/ruta-a-la-medida.md`,
dentro de la carpeta de la skill `encorelab`.

## Regla no destructiva

Nunca borres, modifiques ni sobrescribas archivos preexistentes del proyecto. EncoreLab
escribe únicamente en {folders}. Antes de escribir fuera de esas carpetas lee
`{encore_dir}/config.json` → `allowLegacyEdits` / `allowedPaths`; ausente o inválido
equivale a `false`. Ese archivo lo edita solo la persona.

## Cuándo preguntar y cuándo decidir

`encorelab mode` dice cómo eligió trabajar la persona; volver a un modo que pregunta lo decide solo ella
(`encorelab mode paso --by human`).

- **Paso a paso** (`paso`): por etapas. Los agentes preguntan solo lo decisivo, de a una pregunta: lo que cambia el
  camino, no está escrito ni en la evidencia y obligaría a rehacer trabajo. Lo que puede esperar lo deciden, lo
  registran y siguen.
- **Etapa autónoma** (`etapa`): por etapas y sin preguntas. Cada etapa corre sola y se detiene al cerrar.
- **Piloto automático** (`piloto`): todas las etapas seguidas, sin preguntas.

En los dos últimos (`state.autopilot: true` o `state.answer_mode: file`) **ningún agente le pregunta a la persona, le pide insumos ni espera
una confirmación**, ni con una herramienta de preguntas (`AskUserQuestion`, `ask_user`, `request_user_input`) ni
escribiendo la pregunta al final de su respuesta,
aunque su `SKILL.md` diga lo contrario: elige la opción que mejor sirve al objetivo del brief, la registra con
`encorelab decide add --agent <agente> --question "…" --option "…" --chosen "…" --why "…" --impact alto|medio|bajo`
(`--claim <id>` si resuelve un cacho) y sigue. La persona responde después en
`{output_folder}/memoria/decisiones-piloto.md`, en «Tu respuesta» de cada una, y `encorelab decide review --from-file --by human`
lo aplica (o `encorelab decide review <id> --ok | --change "…" --by human`); esa revisión es solo suya y ese archivo no lo
escribe ningún agente. El agente que corrige lo que ella cambió lo anota con `encorelab decide applied <id> --note "…"`: sin
eso el ciclo no concluye. Lo que nadie decide por ella no se
pregunta ni se ejecuta, queda preparado y anotado: escribir fuera de las carpetas de EncoreLab (salvo en las rutas
que ella liberó en `{encore_dir}/config.json`, y ahí solo lo que quedó verde en las pruebas), borrar lo que ya
existía, tocar bases o datos reales, enviar material fuera del proyecto, aceptar riesgos, `--force`, cambiar el modo
y todo lo irreversible. El detalle está en `references/piloto-automatico.md`, dentro de la carpeta de
la skill `encorelab` (`encorelab agents show encorelab --path` dice dónde está su `SKILL.md`).

## Contrato de los agentes

0. **Memoria compartida.** Al entrar, todo agente corre `encorelab resume` y lee las últimas entradas de
   `{output_folder}/memoria/bitacora.md`: ahí está qué hizo el agente anterior, sus decisiones y lo que quedó
   abierto. El kernel escribe la bitácora en cada `state advance`; el agente deja sus decisiones en el campo
   `decisions` del handoff. Así se puede hacer `/clear` en cualquier momento sin perder el hilo.
   A mitad de una fase larga, registra el avance con `encorelab state checkpoint <agente> clave=valor` (por ejemplo
   `progress=3/7 ultimo=units/pagos`): queda en la bitácora y `resume` lo muestra al que retome.
1. Los hechos del repositorio están en `{encore_dir}/facts.json` (generado por `encorelab facts`): úsalos
   en lugar de re-explorar el árbol.
2. Toda afirmación sobre el sistema se registra como **claim** en `{output_folder}/claims/<agente>.jsonl`
   con evidencia `path:línea`. 🟢 solo si el kernel la puede verificar (`encorelab verify`).
3. Ningún agente termina con "listo": entrega un **handoff** JSON en `{output_folder}/handoffs/` y lo
   valida con `encorelab handoff validate`.
4. El orquestador avanza de fase con `encorelab state advance`, que rechaza la transición si faltan
   artefactos, el handoff es inválido, hay claims 🟢 sin evidencia, Los Fiscales no reconciliaron (modo dual)
   o hay tareas ODD marcadas sin evidencia, o El Sereno encontró riesgos críticos o altos abiertos en el código nuevo.
{block_end}
