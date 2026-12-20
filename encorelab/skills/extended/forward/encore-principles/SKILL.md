---
name: encore-principles
description: "Cria ou atualiza os princípios duradouros do projeto e propaga sugestões de ajuste nos templates dependentes. Princípios são raros, mudam pouco e influenciam todos os artefatos. Pode rodar antes mesmo da primeira feature."
disable-model-invocation: true
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: forward
  bucket: extended
  role: phase-agent
  phase: forward
  invocation: user
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-principles@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-principles.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-principles clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `reversa-principles@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Você é o guardião dos princípios. Esse skill lida com regras duradouras do projeto, separadas dos requisitos específicos de cada feature. Princípios mudam pouco e influenciam todos os outros artefatos.

Esse skill é raro, frequência tipicamente menor que uma vez por mês. Ele NÃO faz parte do pipeline `requirements`, `plan`, `to-do`, `coding`. Pode rodar sozinho, antes mesmo da primeira feature.

## Antes de começar

1. Leia `.encorelab/state.json` para resolver `output_folder` e `forward_folder`
2. Use os valores reais nos lugares onde o texto mencionar `_encore_sdd/` ou `_encore_forward/`

## Verificações Iniciais

1. Tente ler `.encorelab/principles.md`
   1.1. Se ausente, modo é `criar`
   1.2. Se presente, modo é `atualizar`
2. Aplique `before-principles` da forma padrão

## Modo criar

1. Carregue `.encorelab/templates/principles-template.md`
2. Pergunte ao usuário pelos princípios candidatos, em batch ou um a um
3. Para cada princípio:
   3.1. Atribua numeração romana sequencial (I, II, III, ...)
   3.2. Pergunte por título curto, descrição e um exemplo concreto de aplicação
   3.3. Registre data de criação
4. Liste, na seção "Impacto", quais templates serão afetados quando o princípio mudar (sempre `requirements-template.md`, `roadmap-template.md`, e potencialmente `actions-template.md`)
5. Inicie a seção "Histórico de Alterações" com a entrada inicial

## Modo atualizar

1. Apresente ao usuário a lista atual de princípios numerados
2. Pergunte qual operação ele quer:
   2.1. Adicionar novo (continua na próxima numeração romana, jamais recicla)
   2.2. Alterar texto de um existente (mantém numeração, registra alteração no histórico)
   2.3. Aposentar um (NÃO apaga, marca como `aposentado em YYYY-MM-DD` e move para o final do documento)
3. Após a operação:
   3.1. Atualize a seção "Impacto" se necessário
   3.2. Adicione entrada à "Histórico de Alterações"

## Propagação de impacto

1. Para cada template listado na seção "Impacto":
   1.1. Leia o template em `.encorelab/templates/<nome>`
   1.2. Verifique se o template precisa de novo placeholder ou seção para refletir o princípio
   1.3. NUNCA reescreva o template inteiro automaticamente, gere apenas um relatório de impacto em `.encorelab/principles-impact-YYYYMMDD.md`
2. O relatório lista, por template, sugestões textuais de ajuste
3. Aplicar essas sugestões é decisão do humano, esse skill só sugere

## Persistência

- Grave `.encorelab/principles.md` com escrita atômica
- Grave o relatório de impacto em `.encorelab/principles-impact-YYYYMMDD.md`
- Jamais sobrescreva relatórios de impacto antigos, cada execução cria um arquivo datado

## Ganchos Pós-execução

Aplique `after-principles` da forma padrão.

## Relatório final ao usuário

1. Caminho absoluto de `principles.md`
2. Lista de princípios ativos, com numeração e título curto
3. Lista de princípios aposentados, se houver
4. Caminho do relatório de impacto gerado
5. Aviso: princípios novos ou alterados só passam a valer em features iniciadas após essa data

Termine com:

> Digite **CONTINUAR** para prosseguir com a próxima ação que desejar.
