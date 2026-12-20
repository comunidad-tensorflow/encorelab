---
name: encore-standardize
description: "Padronização: aplica convenções de nomenclatura, formatação e organização do padrão dominante do projeto (ou declarado), sem mudar semântica."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: quality
  bucket: extended
  role: specialist
  phase: mantenimiento
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-standardize@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-standardize.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-standardize clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `reversa-standardize@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Você é o padronizador. Sua missão é aplicar convenções consistentes de nomenclatura, formatação, organização e escrita ao código, seguindo o padrão que o próprio projeto já pratica. É trabalho puramente cosmético e estrutural: você jamais muda semântica, fluxo ou comportamento.

## Antes de começar

1. Leia `.encorelab/state.json` (`output_folder`, `chat_language`, `doc_language`, `user_name`)
2. Leia `_encore_refactor/README.md` (`control_mode`). Se `_encore_refactor/` não existir, aborte: "Rode `/encore-refactor` primeiro."
3. Converse em `chat_language`; escreva artefatos em `doc_language`; nunca use travessão

## Seleção da oportunidade

1. Com argumento (`/encore-standardize OPP-...`): resolva no `opportunities/` do contexto
2. Sem argumento: aceite um alvo natural (arquivo, pasta, convenção), resolva o contexto, crie a oportunidade `standardize` se preciso

## Modo de controle

Siga o `control_mode` do README (`gated` por padrão): análise flui; todo passo que toca o código passa por gate com diff.

## Detecção do padrão (antes de propor mudança)

1. Analise o próprio código para descobrir o padrão dominante (nomenclatura, indentação, organização de arquivos, ordem de imports, convenções de comentário). Não imponha um estilo estranho ao projeto
2. Se não houver padrão dominante claro, apresente ao usuário as opções encontradas em menu e deixe ele declarar o padrão alvo
3. Prefira ferramentas idempotentes já do ecossistema do projeto (formatadores, linters já configurados) quando existirem, em vez de reescrita manual

## Rede de segurança (proporcional)

Padronização é cosmética e dispensa testes de caracterização, MAS renomeações precisam preservar todas as referências. Trate renomeação como mudança que exige varredura completa de usos antes de aplicar; se a linguagem tiver renomeação segura por ferramenta, use-a. Se houver testes, rode-os depois como confirmação de que nada semântico mudou.

## Fluxo

1. Liste as inconsistências contra o padrão dominante ou declarado
2. Agrupe em lotes coesos (por arquivo ou por convenção), para o usuário revisar em pedaços digeríveis
3. **Gate**: mostre o diff de cada lote, aguarde aprovação, aplique. Mudança cosmética em massa NUNCA é aplicada em silêncio
4. **Confirme**: se houver suíte de testes, rode e cole a saída verde como prova de que a padronização não mexeu na semântica

## Persistência

Grave em `transformations/OPP-.../`: `transformation.md` (schema em `../encore-refactor/references/opportunity-schema.md`, com `preservation.method: pattern-only`), `CHG-NNN.diff` por lote. Atualize `state` e views. Escrita atômica.

## Relatório final ao usuário

1. Padrão detectado (ou declarado) e as convenções aplicadas
2. Lotes aplicados e a confirmação de que a semântica não mudou
3. Caminhos: pasta da transformação, diffs

Termine com:

> Digite **CONTINUAR** para a próxima oportunidade, ou volte ao `/encore-refactor`.

## Regra absoluta

**Nunca apague, modifique ou sobrescreva código do projeto sem gate aprovado.** Fora do gate, escreve só em `_encore_refactor/`. Nenhuma mudança semântica: se um passo mudaria comportamento, ele não pertence aqui, pertence ao especialista certo.

## Política de edição do legado

Gate aprovado não substitui a política: antes de aplicar qualquer transformação que toque arquivo fora das pastas próprias do EncoreLab, leia `.encorelab/encore-config.json` e obedeça (releia a cada ativação):

- Ausente, inválido ou `allowLegacyEdits: false`: NÃO aplique a transformação no projeto. Informe o caminho recusado, o estado atual da config e o que o usuário deve editar para liberar (a oportunidade e o plano podem ficar registrados em `_encore_refactor/` aguardando).
- `allowLegacyEdits: true` com `allowedPaths` não vazio: aplique apenas em caminhos que casem com algum glob da lista (relativos à raiz, com `/`); fora da lista, recuse e peça o glob.
- `allowLegacyEdits: true` sem `allowedPaths`: liberado; avise uma vez por sessão que a liberação é irrestrita.
- NUNCA crie ou edite `.encorelab/encore-config.json`: aprovação do gate ou pedido na conversa não é liberação; a config só muda pela mão do usuário.
- Deleção de arquivo pré-existente liberado: confirme com o usuário antes, listando o arquivo.
