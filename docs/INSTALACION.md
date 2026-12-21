# Instalar EncoreLab · macOS, Windows y Linux

Esta guía cubre los requisitos, la instalación paso a paso en cada sistema, cómo actualizar, cómo desinstalar y qué
hacer cuando algo no aparece. Si solo quieres empezar, corre el instalador de una línea y salta a
[Primer uso](#primer-uso).

- [Requisitos](#requisitos)
- [Instalación rápida](#instalación-rápida-una-línea)
- [Instalación manual por sistema](#instalación-manual-por-sistema): [macOS](#macos) · [Windows](#windows) · [Linux](#linux)
- [Primer uso](#primer-uso)
- [Por qué hay un paso además de instalar el paquete](#por-qué-hay-un-paso-además-de-instalar-el-paquete)
- [Qué se instala y dónde](#qué-se-instala-y-dónde)
- [Sistemas y versiones probadas](#sistemas-y-versiones-probadas)
- [Actualizar](#actualizar) · [Desinstalar](#desinstalar)
- [Problemas frecuentes](#problemas-frecuentes)

## Requisitos

| Necesitas | Para qué | Cómo comprobarlo |
|---|---|---|
| Un asistente de código con sesión iniciada: **Claude Code**, **Codex CLI** o **Gemini CLI** | Es quien ejecuta a los agentes de EncoreLab. No necesitas claves de API propias | `claude --version` · `codex --version` · `gemini --version` |
| Un instalador de herramientas Python: **uv** o **pipx** | Instala el comando `encorelab` aislado del resto de tu sistema | `uv --version` o `pipx --version` |
| **Python 3.9 o superior** (solo si usas pipx) | Con uv no hace falta: uv descarga su propio Python. pipx actual necesita Python 3.11 o superior para instalarse | macOS y Linux: `python3 --version` · Windows: `py --version` |
| **git** (recomendado) | Historial del sistema que vas a estudiar y red de seguridad para comparar al final | `git --version` |
| Un segundo asistente (opcional) | Que dos modelos se revisen entre sí (Los Fiscales) | el comando del segundo asistente responde |

El instalador de una línea se encarga del segundo requisito: usa pipx si ya lo tienes y, si no, instala uv en tu
carpeta de usuario. Por eso con él **no necesitas instalar Python ni pipx antes**.

En Windows, Claude Code trabaja mejor con [Git para Windows](https://git-scm.com/downloads/win) instalado. EncoreLab
funciona con o sin él.

## Instalación rápida (una línea)

**macOS y Linux**, en la Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
```

**Windows**, en PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
```

Qué hace el instalador, en orden:

1. Instala el paquete `encorelab` con pipx si lo tienes o con uv si no. Si no hay ninguno, instala uv en tu carpeta
   de usuario.
2. Corre `encorelab setup`, que deja `/encorelab`, `/encoreauto` y `/encorenew` disponibles en todos tus proyectos.
3. Si la carpeta del comando no estaba en el PATH, la agrega y te pide abrir una terminal nueva.

No usa `sudo` ni permisos de administrador y no escribe fuera de tu carpeta de usuario. Puedes correrlo de nuevo
cuando quieras: si EncoreLab ya está instalado, lo actualiza.

¿Prefieres leerlo antes de ejecutarlo? Descárgalo, revísalo y córrelo:

```bash
curl -fsSL -o install.sh https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh
less install.sh
sh install.sh
```

```powershell
irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 -OutFile install.ps1
Get-Content install.ps1
powershell -ExecutionPolicy ByPass -File install.ps1
```

Opciones del instalador (variables de entorno, iguales en los dos):

| Variable | Efecto |
|---|---|
| `ENCORELAB_VERSION=1.5.0` | Instala esa versión exacta |
| `ENCORELAB_INSTALLER=pipx` o `uv` | Elige la herramienta |
| `ENCORELAB_NO_SETUP=1` | Solo instala el paquete, sin `encorelab setup` |
| `ENCORELAB_DRY_RUN=1` | Muestra lo que haría, sin cambiar nada |

Para fijar el instalador a una versión publicada, cambia `main` por la etiqueta en la dirección, por ejemplo
`.../encorelab/v1.5.0/install.sh`.

## Instalación manual por sistema

Son siempre los mismos tres pasos: tener uv o pipx, instalar el paquete y correr `encorelab setup`.

### macOS

Con [Homebrew](https://brew.sh) (trae Python, no hace falta instalarlo aparte):

```bash
brew install pipx
pipx ensurepath
```

Abre una terminal nueva y sigue:

```bash
pipx install encorelab
encorelab setup
```

Sin Homebrew, con uv (no necesita Python instalado):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Abre una terminal nueva y sigue:

```bash
uv tool install encorelab
encorelab setup
```

### Windows

En PowerShell. Con uv (no necesita Python instalado):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Abre una terminal nueva y sigue:

```powershell
uv tool install encorelab
encorelab setup
```

Con pipx. Primero instala Python desde [python.org](https://www.python.org/downloads/) o con
`winget install 9NQ7512CXL7T` (el instalador oficial de Python). Después:

```powershell
py -m pip install --user pipx
py -m pipx ensurepath
```

Abre una terminal nueva y sigue:

```powershell
pipx install encorelab
encorelab setup
```

Si instalaste Python desde la Microsoft Store, usa `python3` en lugar de `py`.

### Linux

Ubuntu y Debian (23.04 o superior, Debian 12 o superior):

```bash
sudo apt update && sudo apt install -y pipx
pipx ensurepath
```

Fedora: `sudo dnf install pipx` · Arch: `sudo pacman -S python-pipx`. Después, en todos:

```bash
pipx install encorelab
encorelab setup
```

Abre una terminal nueva si `pipx ensurepath` cambió el PATH. En distribuciones sin paquete de pipx, o si tu Python
es anterior a 3.11, usa uv:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install encorelab
encorelab setup
```

No instales con `pip install encorelab` ni con `sudo pip`: en Debian, Ubuntu, Arch y Homebrew el sistema lo rechaza
(`externally-managed-environment`) y en Windows el comando puede quedar fuera del PATH.

## Primer uso

```bash
cd /ruta/a/tu/proyecto
claude
```

Dentro del asistente escribe:

| Asistente | Paso a paso | Piloto automático | Desde una idea |
|---|---|---|---|
| Claude Code, Gemini CLI | `/encorelab` | `/encoreauto` | `/encorenew` |
| Codex | `$encorelab` | `$encoreauto` | `$encorenew` |

La primera vez en cada proyecto, EncoreLab lo prepara solo: crea `.encorelab/` con el estado del ciclo, instala ahí
sus agentes y activa el bloqueo que protege tu código. No toca tu sistema. Si prefieres configurarlo tú con el
asistente de siete pasos (empresa, modelos, nivel y modo), corre `encorelab init` en la carpeta antes de abrir el
asistente.

Para revisar la instalación en cualquier momento:

```bash
encorelab doctor
```

Muestra tu sistema, la versión de Python, dónde está el comando, qué asistentes encontró, si los comandos de usuario
están instalados y el estado del proyecto de la carpeta actual.

## Por qué hay un paso además de instalar el paquete

`pipx install encorelab` (o `uv tool install encorelab`) deja una sola cosa: el comando `encorelab` en tu terminal.
Los asistentes no miran ahí. Claude Code busca sus comandos en `~/.claude/skills/` y en `.claude/skills/` del
proyecto; Codex y Gemini CLI, en `~/.agents/skills/` y `.agents/skills/`. Un paquete de Python no puede escribir en
esas carpetas al instalarse, porque los paquetes modernos (wheels) no ejecutan código durante la instalación. Es una
regla de seguridad de Python, no una decisión de EncoreLab.

Por eso existen dos comandos, y el instalador de una línea corre el primero por ti:

| Comando | Cuándo | Qué deja |
|---|---|---|
| `encorelab setup` | Una vez por equipo | Las tres puertas (`/encorelab`, `/encoreauto`, `/encorenew`) en tus carpetas de usuario. Quedan disponibles en cualquier carpeta |
| `encorelab init` | Una vez por proyecto. Lo corren las puertas solas la primera vez | El estado del ciclo, los agentes de ese proyecto, su política de escritura y el contexto. Vive con el proyecto para que el equipo lo comparta |

Lo de cada proyecto no puede ser global: el estado, las compuertas y las carpetas protegidas son distintos en cada
sistema.

## Qué se instala y dónde

| Qué | macOS y Linux | Windows |
|---|---|---|
| Comando `encorelab` | `~/.local/bin/encorelab` | `%USERPROFILE%\.local\bin\encorelab.exe` |
| Puertas para Claude Code | `~/.claude/skills/` | `%USERPROFILE%\.claude\skills\` |
| Puertas para Codex, Gemini CLI y Antigravity | `~/.agents/skills/` | `%USERPROFILE%\.agents\skills\` |
| Registro de lo instalado | `~/.encorelab/global.json` | `%USERPROFILE%\.encorelab\global.json` |
| En cada proyecto | `.encorelab/`, `.claude/skills/`, `.agents/skills/`, un bloque en `CLAUDE.md` y `AGENTS.md`, y `.claude/settings.json` si no existía | igual |

EncoreLab anota la huella de cada archivo que instala. Nunca pisa una carpeta que no instaló ni un archivo que tú
modificaste, y al desinstalar borra solo lo que sigue intacto.

## Sistemas y versiones probadas

Cada cambio corre la batería de pruebas completa y una instalación real del paquete en los tres sistemas con GitHub
Actions.

| Sistema | Versión en las pruebas | Python | Instalación probada |
|---|---|---|---|
| Linux | Ubuntu 24.04 y Ubuntu 26.04 (x64) | 3.9, 3.11, 3.13, 3.15 | `install.sh` con pipx y con uv |
| macOS | macOS 26 (Apple silicon) | 3.11, 3.13, 3.15 | `install.sh` con pipx y con uv |
| Windows | Windows Server 2025 (x64) | 3.11, 3.13, 3.15 | `install.ps1` con pipx y con uv, en PowerShell 7 y Windows PowerShell 5.1 |

EncoreLab no tiene dependencias y solo usa la biblioteca estándar, así que funciona con cualquier Python 3.9 o
superior. Python 3.9 y 3.10 ya no reciben parches de seguridad: usa 3.11 o superior si puedes elegir.

## Actualizar

Vuelve a correr el instalador de una línea, o directamente:

```bash
pipx upgrade encorelab
```

```bash
uv tool upgrade encorelab
```

Las puertas de tu usuario se renuevan solas la próxima vez que uses `encorelab`. Los proyectos que ya tenías
preparados se ponen al día con:

```bash
encorelab update
```

`encorelab update` renueva los agentes y el bloqueo del proyecto sin tocar el estado del ciclo, la memoria ni tus
documentos. Si editaste un agente a mano, lo respeta y te avisa.

## Desinstalar

```bash
encorelab setup --uninstall
pipx uninstall encorelab
```

Con uv, el segundo comando es `uv tool uninstall encorelab`. Para quitar EncoreLab de un proyecto, dentro de su
carpeta: `encorelab agents uninstall`. Las carpetas de salida (`_encore_sdd/`, `_encore_next/`) se conservan: son tu
trabajo.

## Problemas frecuentes

**`encorelab: command not found` o "no se reconoce como un comando".** El paquete se instaló pero su carpeta no está
en el PATH de esa terminal. Corre `pipx ensurepath` (o `uv tool update-shell`) y abre una terminal nueva. Mientras
tanto puedes usar la ruta completa: `~/.local/bin/encorelab` o `%USERPROFILE%\.local\bin\encorelab.exe`.

**En Claude Code no aparece `/encorelab`.** Falta `encorelab setup`. Córrelo una vez y vuelve a abrir Claude Code, o
escribe `/reload-skills` en la sesión abierta. `encorelab doctor` te dice si las puertas están instaladas y dónde.

**En Codex no aparece.** En Codex los comandos se llaman con `$`: escribe `$encorelab`, o `/skills` para elegirlo de
la lista.

**`error: externally-managed-environment`.** Usaste `pip install`. Instala con pipx o uv, como indica esta guía.

**PowerShell dice que la ejecución de scripts está deshabilitada.** Usa la línea completa de esta guía, que empieza
con `powershell -ExecutionPolicy ByPass -c`. Solo afecta a esa ejecución y no cambia la configuración de tu equipo.
En equipos de empresa, una directiva puede impedirlo: en ese caso sigue la instalación manual.

**En Windows, `python` abre la Microsoft Store.** No hay Python instalado; ese comando es un acceso directo de
Windows. Usa el instalador de una línea (uv trae su propio Python) o instala Python desde python.org.

**Claude Code avisa que el hook de EncoreLab falló.** El bloqueo que protege tu código llama al comando `encorelab`.
Si Claude Code se abrió desde una terminal donde ese comando no está en el PATH, el hook no puede correr. Cierra
Claude Code, abre una terminal nueva, comprueba `encorelab --version` y vuelve a abrirlo desde ahí.

**Instalé una versión nueva y el proyecto sigue con los agentes anteriores.** Corre `encorelab update` en la carpeta
del proyecto. `encorelab doctor` avisa cuando la versión del proyecto y la del paquete no coinciden.

**Tildes o símbolos rotos al guardar la salida en un archivo en Windows.** Pasa en Windows PowerShell 5.1 al
redirigir con `>`. Usa PowerShell 7, o agrega `--json` al comando cuando necesites procesar la salida.

**Quiero empezar de cero en un proyecto.** `encorelab agents uninstall` quita lo instalado y `encorelab init` lo
vuelve a preparar. Tus carpetas `_encore_sdd/` y `_encore_next/` no se borran.

¿Sigue sin funcionar? Abre un issue en <https://github.com/comunidad-tensorflow/encorelab/issues> con la salida de
`encorelab doctor`.
