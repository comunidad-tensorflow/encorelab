# EncoreLab: plugin do Claude Code

Instalar: `/plugin marketplace add <pasta dist>` e depois `/plugin install encorelab@encorelab`.

Teste local: `claude --plugin-dir ./encorelab-plugin`. Instalação a partir de um marketplace: `/plugin marketplace add <repo>` e `/plugin install encorelab@<marketplace>`.

Comandos: `/encorelab:encorelab` (entrada) · `/encorelab:encoreforge` · `/encorelab:encoreshift` · `/encorelab:encorecraft` · `/encorelab:encorebuild` · `/encorelab:encoreloop`.

Rota sob medida: `/encorelab:encorelab medida`, para algo pontual ou se você não sabe que rota seguir. Ela faz algumas perguntas simples e propõe uma rota curta, de 1 a 3 etapas.

O executável `encorelab` fica no PATH do shell do Claude Code (`bin/`): `encorelab` para macOS, Linux e Git Bash, `encorelab.cmd` para PowerShell e cmd. A trava de escrita só age em projetos com `.encorelab/`.

## Do que você precisa

- Python 3.9 ou superior. No macOS e no Linux é usado `python3`. No Windows são testados `python`, depois `py -3` e depois `python3`, e vale o primeiro que responder.
- No Windows, Git para Windows (Git Bash). A trava do plugin é um script de `sh`, e o Claude Code o roda com o Git Bash.

## Windows sem Git Bash

Sem o Git Bash, o Claude Code roda os hooks no PowerShell, onde não existe `sh`, e a trava não consegue iniciar. Quando isso acontece, o Claude Code pode barrar as escritas e as perguntas em todos os seus projetos enquanto o plugin estiver ativo. Você tem duas saídas:

1. Instale o Git para Windows e abra uma sessão nova do Claude Code.
2. Desative o plugin e use a trava por projeto: instale o kernel (`pipx install encorelab` ou `uv tool install encorelab`) e depois rode `encorelab init` (ou `encorelab update`) no seu projeto. Essa trava chama `encorelab hook policy` e também funciona no PowerShell.

Se você publicar esta pasta em um repositório, mantenha `.gitattributes`: ele evita que o git mude o fim de linha dos arquivos que iniciam o programa.
