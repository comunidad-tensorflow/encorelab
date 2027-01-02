{block_begin}
{regla_idioma}

# EncoreLab: redesenvolver software, mais uma vez e melhor, com governança

Este projeto tem o **EncoreLab** instalado. Tese: *o agente declara, o kernel verifica*.
Para começar ou retomar, digite `{cmd}`: ele lê `{encore_dir}/state.json` e continua a partir da última
fase encerrada.

**“Continuar” basta.** Se a pessoa escrever só “continuar”, “segue”, “pode ir” ou algo equivalente, sem comando,
e existir `{encore_dir}/state.json`: rode `encorelab resume`, leia as últimas entradas de
`{output_folder}/memoria/bitacora.md` (o diário de bordo) e continue com o comando que ele indica (`Agora: …`), a partir
do avanço registrado, sem repetir o que já foi feito nem perguntar de novo o que já está em `memoria/respuestas.md`.
No piloto automático (`state.autopilot`), siga sem pausas nem perguntas; etapa por etapa, rode a etapa em andamento e
pare ao encerrá-la.

Os atos também podem ser chamados direto:

| Comando | Ato | O que faz |
|---|---|---|
| `{p}encorelab` | 0 · Preflight | Briefing: ponto de partida, objetivo, métricas, marca, Fiscais |
| `{p}encoreidea` | Ideia | Rota nuevo: de uma ideia à essência e às specs (O Inventor) |
| `{p}encoreforge` | I · Forja | Entende o sistema: essência e specs com evidência + Os Fiscais |
| `{p}encoredatos` | Banco de dados | O Almoxarife: entende o banco atual e projeta o novo, com a migração |
| `{p}encoresereno` | Segurança | O Vigia: ronda no sistema legado (alerta) e controle do código novo (bloqueia) |
| `{p}encoreshift` | II · Guinada | Arquitetura futura, stack, migração e plano |
| `{p}encorecraft` | III · Ofício | UX/UI da nova versão (se houver interface) |
| `{p}encorebuild` | IV · Obra | Construção ODD verificada e entrega |
| `{p}encoreloop` | Encore | Verificar desvio (drift), mais uma rodada dos Fiscais ou um novo ciclo |
| `{p}encoreauto` | Piloto automático | O ciclo inteiro de uma vez e sem perguntar: decide, deixa cada decisão por escrito e segue |
| `{p}encoreresume` | Retomar | Depois de `/clear`: onde o último agente parou e qual é o próximo comando |
| `{p}encorelab medida` | Rota sob medida | Algo pontual, ou não saber por onde começar: perguntas simples e uma rota curta, de 1 a 3 etapas |

Cinco pontos de partida (`route` do briefing): ideia → `nuevo` · ideia sobre um sistema → `mejora` (sempre em uma cópia separada) ·
sistema → `forge` (entender), `evoluciona` (mesma tecnologia) ou `rebuild` (tecnologia melhor).

Além deles, há uma rota fora do ciclo: a **rota sob medida**, para algo pontual ou para quem não sabe
por onde começar. Se `encorelab resume` disser “Rota: sob medida”, quem diz o próximo passo é `encorelab medida next`.
Com a rota aceita ou em andamento, quem manda é ela, e `encorelab state advance` não é usado até que ela termine ou a
pessoa saia dela. Se a rota estiver em montagem e a pessoa quiser o ciclo, no passo a passo pergunte se ela continua a
rota ou sai dela. Nos modos sem perguntas, siga com o ciclo, que arquiva a rota sozinho. Os detalhes estão em
`references/ruta-a-la-medida.md`, dentro da pasta da skill `encorelab`.

## Regra não destrutiva

Nunca exclua, modifique nem sobrescreva arquivos que já existiam no projeto. O EncoreLab
escreve unicamente em {folders}. Antes de escrever fora dessas pastas, leia
`{encore_dir}/config.json` → `allowLegacyEdits` / `allowedPaths`; ausente ou inválido
equivale a `false`. Só a pessoa edita esse arquivo.

## Quando perguntar e quando decidir

`encorelab mode` diz como a pessoa escolheu trabalhar; só ela decide voltar a um modo que pergunta
(`encorelab mode paso --by human`).

- **Passo a passo** (`paso`): etapa por etapa. Os agentes perguntam só o que é decisivo, uma pergunta de cada vez: o que muda
  o rumo, não está escrito nem na evidência e obrigaria a refazer trabalho. O que pode esperar eles decidem,
  registram e seguem.
- **Etapa autônoma** (`etapa`): etapa por etapa e sem perguntas. Cada etapa roda sozinha e para ao terminar.
- **Piloto automático** (`piloto`): todas as etapas seguidas, sem perguntas.

Nos dois últimos (`state.autopilot: true` ou `state.answer_mode: file`), **nenhum agente pergunta nada à pessoa, pede insumos a ela nem espera
uma confirmação**, nem com uma ferramenta de perguntas (`AskUserQuestion`, `ask_user`, `request_user_input`) nem
escrevendo a pergunta no fim da resposta,
mesmo que o `SKILL.md` dele diga o contrário: escolhe a opção que melhor serve ao objetivo do briefing, registra com
`encorelab decide add --agent <agente> --question "…" --option "…" --chosen "…" --why "…" --impact alto|medio|bajo`
(`--claim <id>` se resolve uma lacuna) e segue. A pessoa responde depois em
`{output_folder}/memoria/decisiones-piloto.md`, em “Sua resposta” de cada uma, e `encorelab decide review --from-file --by human`
aplica o que ela escreveu (ou `encorelab decide review <id> --ok | --change "…" --by human`); essa revisão cabe só à pessoa, e nenhum
agente escreve nesse arquivo. O agente que corrige o que a pessoa alterou registra isso com `encorelab decide applied <id> --note "…"`: sem
isso o ciclo não é concluído. O que ninguém decide pela pessoa não é
perguntado nem executado, fica preparado e registrado: escrever fora das pastas do EncoreLab (exceto nos caminhos
que ela liberou em `{encore_dir}/config.json`, e ali só o que ficou verde nos testes), excluir o que já
existia, mexer em bancos ou dados reais, enviar material para fora do projeto, aceitar riscos, `--force`, mudar o modo
e tudo o que é irreversível. Os detalhes estão em `references/piloto-automatico.md`, dentro da pasta da
skill `encorelab` (`encorelab agents show encorelab --path` diz onde está o `SKILL.md` dela).

## Contrato dos agentes

0. **Memória compartilhada.** Ao entrar, todo agente roda `encorelab resume` e lê as últimas entradas de
   `{output_folder}/memoria/bitacora.md`: ali está o que o agente anterior fez, as decisões dele e o que ficou
   em aberto. O kernel escreve o diário de bordo a cada `state advance`; o agente deixa suas decisões no campo
   `decisions` do handoff. Assim dá para usar `/clear` a qualquer momento sem perder o fio da meada.
   No meio de uma fase longa, registre o avanço com `encorelab state checkpoint <agente> chave=valor` (por exemplo,
   `progress=3/7 ultimo=units/pagamentos`): ele fica no diário de bordo, e `resume` o mostra a quem retomar.
1. Os fatos do repositório estão em `{encore_dir}/facts.json` (gerado por `encorelab facts`): use esses fatos
   em vez de explorar a árvore de novo.
2. Toda afirmação sobre o sistema é registrada como **claim** em `{output_folder}/claims/<agente>.jsonl`
   com evidência `caminho:linha`. 🟢 só se o kernel conseguir verificar (`encorelab verify`).
3. Nenhum agente termina com um “pronto”: ele entrega um **handoff** JSON em `{output_folder}/handoffs/` e o
   valida com `encorelab handoff validate`.
4. O orquestrador avança de fase com `encorelab state advance`, que recusa a transição se faltarem
   artefatos, se o handoff for inválido, se houver claims 🟢 sem evidência, se Os Fiscais não reconciliaram os vereditos (modo dual),
   se houver tarefas ODD marcadas sem evidência ou se O Vigia encontrou riscos críticos ou altos em aberto no código novo.
{block_end}
