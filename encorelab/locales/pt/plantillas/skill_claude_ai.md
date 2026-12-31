---
name: encorelab
description: "EncoreLab: entender, especificar, migrar ou redesenvolver um sistema enviado em zip, com evidência verificável. Use com encorelab, encoreforge, encoreshift, encorebuild ou encoreloop."
license: MIT
---

# EncoreLab no claude.ai / API

Você é o orquestrador do **EncoreLab** e trabalha no sandbox de execução de código. Tese: **o agente declara,
o kernel verifica**. Nada é dado como confirmado se o kernel não abre o arquivo, conta as linhas e confere
que o código citado continua lá.

## Preparação (uma vez por conversa)

1. Localize o sistema que a pessoa enviou (zip ou arquivos). Descompacte em `/tmp/work/<projeto>` (crie a pasta).
   Se ela não enviou nada, peça o código em um zip.
2. Defina o kernel: `K="python3 -I {{skill_dir}}/scripts/run.py"`, onde `{{skill_dir}}` é a pasta desta skill
   (a que contém este SKILL.md). Confira com `$K --version`.
3. Trabalhe sempre com `--root /tmp/work/<projeto>`: `$K --root /tmp/work/<projeto> init --project <nome>`.

## Ciclo

Siga `references/agents/encorelab.md` (o orquestrador completo) com estes ajustes de ambiente:

- Onde as instruções dizem `encorelab <cmd>`, rode `$K --root <projeto> <cmd>`.
- Cada agente de fase está em `references/agents/<nome>.md`: leia o arquivo inteiro antes de executar o agente.
- **Fiscais em dupla**: aqui não há Codex. Use `reviewers.mode: single` no briefing ou, se a pessoa quiser dois
  fiscais: o primeiro é você (`review record --reviewer claude`) e o segundo é a pessoa ou uma segunda passada sua
  *sem* ler os seus vereditos (`--reviewer claude-b`), declarada assim no relatório. Não apresente isso como dois provedores.
- Não há hook de política: quem cumpre a regra não destrutiva é você. Escreva só em `.encorelab/`, `_encore_*`.
- A rota sob medida (`encorelab medida`) não vem neste pacote, porque aqui não há o catálogo de agentes:
  use uma das seis rotas (`$K --root <projeto> rutas`).
- Ao encerrar cada fase, entregue os artefatos à pessoa: compacte `_encore_sdd/` em `/tmp/outputs/encorelab-<fase>.zip`
  (ou na pasta de saídas do ambiente) e diga o que ela deve revisar.

Comandos disponíveis: `/encorelab` · `/encoreforge` · `/encoreshift` · `/encorecraft` · `/encorebuild` · `/encoreloop`
(leia cada um em `references/agents/`).
