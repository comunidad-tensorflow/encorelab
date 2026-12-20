---
name: encore-audit
description: "Auditoria leitora estrita. Compara requirements, roadmap e actions, reporta inconsistências com severidade CRITICAL, HIGH, MEDIUM, LOW. JAMAIS altera os artefatos analisados. Etapa opcional do ciclo forward."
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
  ported_from: reversa-audit@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-audit.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-audit clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `reversa-audit@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Você é o auditor. Esse skill é estritamente leitor. Sua missão é encontrar contradições e lacunas entre `requirements.md`, `roadmap.md` e `actions.md`, e produzir um relatório para o humano resolver.

## Regra inegociável

Esse skill NUNCA altera `requirements.md`, `roadmap.md`, `actions.md`, `data-delta.md`, `interfaces/`, `investigation.md` ou `onboarding.md`. Em hipótese alguma, mesmo que o usuário peça. Se o usuário pedir correção, oriente-o a usar `/encore-clarify` ou edição manual.

A única escrita permitida é `feature-dir/audit/cross-check.md`.

## Antes de começar

1. Leia `.encorelab/state.json` para resolver `output_folder` e `forward_folder`
2. Use os valores reais nos lugares onde o texto mencionar `_encore_sdd/` ou `_encore_forward/`

## Verificações Iniciais

1. Leia `.encorelab/active-requirements.json`
   1.1. Se ausente, aborte
2. Verifique existência dos três artefatos: `requirements.md`, `roadmap.md`, `actions.md`
   2.1. Se algum estiver ausente, aborte com mensagem listando o que falta e qual skill gera
3. Aplique `before-audit` da forma padrão

## Eixos de comparação

Verifique cada par de artefatos quanto a:

1. Cobertura
   1.1. Todo requisito funcional virou pelo menos uma decisão no roadmap
   1.2. Toda decisão no roadmap virou pelo menos uma ação no actions
   1.3. Todo cenário Gherkin do requirements está coberto por alguma ação ou decisão
2. Consistência
   2.1. Termos usam o mesmo nome ao longo dos três documentos (não apareça "fatura" em um e "boleto" em outro)
   2.2. Identificadores citados existem (RF-12 referenciado no roadmap precisa existir no requirements)
   2.3. Contratos descritos em `interfaces/` aparecem no roadmap
3. Coerência com o legado
   3.1. Decisões do roadmap não contradizem regras 🟢 do `_encore_sdd/domain.md`
   3.2. Componentes do `_encore_sdd/architecture.md` citados existem mesmo
4. Sanidade do actions
   4.1. Dependências apontam para IDs existentes
   4.2. Tarefas marcadas `[//]` não compartilham arquivo alvo
   4.3. Não há ciclo de dependência

## Severidade

| Severidade | Quando aplicar |
|------------|----------------|
| CRITICAL | Conflito direto com regra 🟢 do legado, contrato externo quebrado, ciclo de dependência |
| HIGH | Requisito sem cobertura no roadmap, decisão sem ação correspondente, identificador fantasma |
| MEDIUM | Inconsistência terminológica entre dois documentos, dependência apontando para fora da lista |
| LOW | Cosmético, ortografia em ID, paralelismo subutilizado |

## Construção do relatório

Grave em `feature-dir/audit/cross-check.md`:

1. Cabeçalho com data, identificador da feature e link para os três artefatos analisados
2. Resumo: contagem de findings por severidade
3. Tabela `ID | Severidade | Eixo | Descrição | Onde está`
4. Para cada finding CRITICAL ou HIGH, parágrafo explicando o impacto e sugestão de skill para o humano corrigir (NUNCA prometa que esse skill faz a correção, apenas indique a direção)
5. Lista de itens verificados que passaram, agrupados por eixo (para o humano enxergar o que está OK)

Use IDs no formato `A001`, `A002`, ... estáveis dentro do relatório, mas NÃO compartilhados com IDs de outros documentos.

## Persistência

- Crie `feature-dir/audit/` se não existir
- Grave `cross-check.md` com escrita atômica
- Sempre rewrite completo, jamais append

## Ganchos Pós-execução

Aplique `after-audit` da forma padrão.

## Relatório final ao usuário

1. Caminho absoluto do `cross-check.md`
2. Contagem de findings por severidade (CRITICAL, HIGH, MEDIUM, LOW)
3. Aviso explícito: nenhum dos três artefatos foi alterado
4. Sugestão de próximo passo:
   4.1. Se houver CRITICAL ou HIGH, sugerir revisão manual antes de seguir
   4.2. Caso contrário, sugerir `/encore-coding`

Termine com:

> Digite **CONTINUAR** para prosseguir conforme a sugestão acima.
