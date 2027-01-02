# EncoreLab: plugin de Claude Code

Instalar: `/plugin marketplace add <carpeta dist>` y luego `/plugin install encorelab@encorelab`.

Prueba local: `claude --plugin-dir ./encorelab-plugin`. Instalación desde un marketplace: `/plugin marketplace add <repo>` y `/plugin install encorelab@<marketplace>`.

Comandos: `/encorelab:encorelab` (entrada) · `/encorelab:encoreforge` · `/encorelab:encoreshift` · `/encorelab:encorecraft` · `/encorelab:encorebuild` · `/encorelab:encoreloop`.

Ruta a la medida: `/encorelab:encorelab medida`, para algo puntual o si no sabes qué ruta tomar. Te hace unas preguntas simples y te propone una ruta corta, de 1 a 3 etapas.

El ejecutable `encorelab` queda en el PATH del shell de Claude Code (`bin/`): `encorelab` para macOS, Linux y Git Bash, `encorelab.cmd` para PowerShell y cmd. El bloqueo de política solo actúa en proyectos con `.encorelab/`.

## Qué necesitas

- Python 3.9 o superior. En macOS y Linux se usa `python3`. En Windows se prueba `python`, luego `py -3` y luego `python3`, y se usa el primero que responda.
- En Windows, Git para Windows (Git Bash). El bloqueo del plugin es un script de `sh` y Claude Code lo corre con Git Bash.

## Windows sin Git Bash

Sin Git Bash, Claude Code corre los hooks en PowerShell, ahí no existe `sh` y el bloqueo no puede arrancar. Cuando eso pasa, Claude Code puede frenar las escrituras y las preguntas en todos tus proyectos mientras el plugin esté activo. Tienes dos salidas:

1. Instala Git para Windows y abre una sesión nueva de Claude Code.
2. Desactiva el plugin y usa el bloqueo por proyecto: instala el kernel (`pipx install encorelab` o `uv tool install encorelab`) y luego corre `encorelab init` (o `encorelab update`) en tu proyecto. Ese bloqueo llama a `encorelab hook policy` y funciona también en PowerShell.

Si publicas esta carpeta en un repositorio, conserva `.gitattributes`: evita que git cambie el fin de línea de los lanzadores.
