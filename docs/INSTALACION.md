<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/INSTALACION.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/INSTALACION.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/INSTALACION.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Instalar EncoreLab · macOS, Windows y Linux

Esta guía cubre los requisitos, la instalación paso a paso en cada sistema, cómo actualizar, cómo desinstalar y qué
hacer cuando algo no aparece. Si solo quieres empezar, corre el instalador de una línea y salta a
[Primer uso](#primer-uso).

- [Requisitos](#requisitos)
- [Instalación rápida](#instalación-rápida-una-línea)
- [Instalación manual por sistema](#instalación-manual-por-sistema): [macOS](#macos) · [Windows](#windows) · [Linux](#linux)
- [Elegir el idioma](#elegir-el-idioma)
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
| **Python 3.11 o superior** (solo si usas pipx) | EncoreLab corre con Python 3.9 o superior, pero pipx actual pide 3.11 para instalarse. Con uv no hace falta instalar Python: usa el que tengas o descarga uno | macOS y Linux: `python3 --version` · Windows: `py --version` |
| **git** (recomendado) | Historial del sistema que vas a estudiar y red de seguridad para comparar al final | `git --version` |
| Un segundo asistente (opcional) | Que dos modelos se revisen entre sí (Los Fiscales) | el comando del segundo asistente responde |

El instalador de una línea se encarga del segundo requisito: usa pipx si ya lo tienes y, si no, instala uv en tu
carpeta de usuario. Por eso con él **no necesitas instalar Python ni pipx antes**. Lo que sí necesitas en cada sistema:

| Sistema | Antes de correr el instalador |
|---|---|
| **macOS** | La Terminal. `curl` ya viene con el sistema |
| **Windows** | PowerShell 5.1 o superior, que ya viene con Windows 10 y 11 |
| **Linux** | Una terminal con `curl` o `wget` |

En Windows, Claude Code trabaja mejor con [Git para Windows](https://git-scm.com/downloads/win) instalado. EncoreLab
funciona con o sin él, con una excepción: el plugin que genera `encorelab export plugin` necesita Git Bash, porque su
bloqueo es un script de `sh`. Sin Git Bash, usa el bloqueo por proyecto que registra `encorelab init`.

## Instalación rápida (una línea)

**macOS y Linux**, en la Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
```

Si tu Linux no tiene `curl`, es lo mismo con `wget`:

```bash
wget -qO- https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
```

**Windows**, en PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
```

Lo primero es una pregunta: en qué idioma quieres EncoreLab. Enter acepta la opción marcada, y la respuesta vale también
para todo lo que sigue. El detalle está en [Elegir el idioma](#elegir-el-idioma). Después, el instalador hace esto, en orden:

1. Instala el paquete `encorelab` con pipx si lo tienes o con uv si no. Si no hay ninguno, instala uv en tu carpeta
   de usuario. Si EncoreLab ya estaba instalado con una de las dos herramientas, usa esa y lo actualiza.
2. Corre `encorelab setup` con el comando que acaba de instalar: deja `/encorelab`, `/encoreauto` y `/encoreidea`
   disponibles en todos tus proyectos, en el idioma que elegiste.
3. Si la carpeta del comando no estaba en el PATH de tu terminal, la agrega y termina con «Abre una terminal nueva
   para que el comando encorelab quede disponible.» También lo pide siempre que tuvo que instalar uv. Ábrela antes de
   seguir.

En macOS y Linux, cuando la carpeta no estaba en el PATH, el instalador muestra además la línea exacta para agregarla
a mano, por si en la terminal nueva el comando sigue sin aparecer. En Windows, si no puede ajustar el PATH, nombra la
carpeta que debes agregar a la variable Path de tu usuario.

No usa `sudo` ni permisos de administrador y no escribe fuera de tu carpeta de usuario. Si lo corres con `sudo`, se
detiene y te pide repetirlo sin `sudo`. Si de verdad trabajas como root (por ejemplo, en un contenedor), avisa e
instala para root. Puedes correrlo de nuevo cuando quieras: si EncoreLab ya está instalado, lo actualiza.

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

### Opciones del instalador

Son variables de entorno, con el mismo nombre en los dos instaladores:

| Variable | Efecto |
|---|---|
| `ENCORELAB_VERSION=1.5.1` | Instala esa versión exacta |
| `ENCORELAB_LANG=en`, `es` o `pt` | Instala en ese idioma, sin preguntarlo. En `install.sh` sirve también la opción `--lang` |
| `ENCORELAB_INSTALLER=pipx` o `uv` | Elige la herramienta |
| `ENCORELAB_NO_SETUP=1` | Solo instala el paquete, sin `encorelab setup`. El instalador termina recordándote que falta ese paso |
| `ENCORELAB_DRY_RUN=1` | Muestra lo que haría, sin cambiar nada |
| `ENCORELAB_ALLOW_ROOT=1` | Solo en `install.sh`: instala para root aunque vengas de `sudo` |
| `ENCORELAB_SOURCE=<ruta>` | Instala desde un wheel o una carpeta local (para pruebas) |

`ENCORELAB_NO_SETUP`, `ENCORELAB_DRY_RUN` y `ENCORELAB_ALLOW_ROOT` son de encendido: vacía, `0`, `false` y `no`
significan apagado, y cualquier otro valor las enciende.

En macOS y Linux la variable va delante de `sh`, no delante de `curl`:

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | ENCORELAB_VERSION=1.5.1 sh
```

En PowerShell se define antes de la línea del instalador y se quita después, para que no afecte a la próxima vez:

```powershell
$env:ENCORELAB_VERSION = "1.5.1"
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
Remove-Item Env:ENCORELAB_VERSION
```

Para fijar el instalador a una versión publicada, cambia `main` por la etiqueta en la dirección, por ejemplo
`.../encorelab/v1.5.1/install.sh`.

## Instalación manual por sistema

Son siempre los mismos tres pasos: tener uv o pipx, instalar el paquete y correr `encorelab setup`, que empieza
preguntando el [idioma](#elegir-el-idioma). Entre el primero
y el segundo, abre una terminal nueva: el instalador de uv y `pipx ensurepath` cambian el PATH de las terminales que
abras después, no el de la que ya tienes abierta.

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

Con pipx. En Ubuntu y Debian (23.04 o superior, Debian 12 o superior):

```bash
sudo apt update && sudo apt install -y pipx
pipx ensurepath
```

En Fedora el primer comando es `sudo dnf install pipx` y en Arch, `sudo pacman -S python-pipx`. En los dos, corre
después `pipx ensurepath`.

Abre una terminal nueva y sigue:

```bash
pipx install encorelab
encorelab setup
```

En distribuciones sin paquete de pipx, o si tu Python es anterior a 3.11, usa uv (no necesita Python instalado):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Sin `curl`, la misma línea con `wget -qO-` en lugar de `curl -LsSf`. Abre una terminal nueva y sigue:

```bash
uv tool install encorelab
encorelab setup
```

Si después de eso la terminal no encuentra `encorelab`, corre `uv tool update-shell` y abre otra terminal.

No instales con `pip install encorelab` ni con `sudo pip`: en Debian, Ubuntu, Arch y Homebrew el sistema lo rechaza
(`externally-managed-environment`) y en Windows el comando puede quedar fuera del PATH.

## Elegir el idioma

EncoreLab viene en inglés, español y portugués de Brasil. Es la primera pregunta de la instalación y sale en los tres
idiomas a la vez:

```text
Language / Idioma / Idioma:
  [1] English   [2] Español   [3] Português
  > [2]
```

Enter acepta la opción marcada, que es el idioma de tu sistema. Si tu sistema está en otro idioma, la marcada es
Español. También puedes escribir el número, el código (`en`, `es`, `pt`) o el nombre.

En ese idioma quedan los mensajes de la terminal, los agentes, las reglas de tu asistente y los documentos que escriben.
En tu computador y en tus proyectos se copia solo el idioma elegido. El paquete trae los tres, para que puedas cambiar sin
conexión.

| Quieres | Qué escribes |
|---|---|
| Instalar en inglés sin que pregunte, en macOS y Linux | `curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh \| sh -s -- --lang en` |
| Lo mismo en Windows | `$env:ENCORELAB_LANG = "en"` antes de la línea del instalador |
| Elegirlo al instalar a mano | `encorelab setup --lang en` |
| Preparar un proyecto en otro idioma | `encorelab init --lang pt` |
| Ver el idioma del proyecto y el de tu computador | `encorelab lang` |
| Cambiar los dos | `encorelab lang pt` |
| Cambiar solo el proyecto | `encorelab lang pt --project-only` |

Lo que conviene saber:

- **Cada proyecto guarda su idioma**, y en ese proyecto manda siempre. El de tu computador vale para los proyectos nuevos
  y para la terminal fuera de un proyecto.
- **Cambiar de idioma no toca tu trabajo.** `encorelab lang` cambia los agentes, las reglas y los mensajes. Los documentos
  ya escritos quedan como están, y un agente que editaste también: te dice cuál. La única excepción es
  `inputs/contexto.md`, que cambia si nadie lo ha editado.
- **Si ya usabas EncoreLab antes de la 1.8,** tu computador y tus proyectos siguen en español hasta que los cambies.
- **Sin una persona en la terminal** (CI, scripts) no pregunta: usa `ENCORELAB_LANG` o, si no está, el español.

## Primer uso

Si el instalador te pidió abrir una terminal nueva, hazlo primero. Después:

```bash
cd /ruta/a/tu/proyecto
claude
```

Con Codex o Gemini CLI, abre `codex` o `gemini` en lugar de `claude`. Dentro del asistente escribe:

| Asistente | Por etapas | Piloto automático | Desde una idea |
|---|---|---|---|
| Claude Code, Gemini CLI | `/encorelab` | `/encoreauto` | `/encoreidea` |
| Codex | `$encorelab` | `$encoreauto` | `$encoreidea` |

La primera vez en cada proyecto, EncoreLab lo prepara solo: crea `.encorelab/` con el estado del ciclo, instala sus
agentes en el proyecto y, si usas Claude Code, registra el bloqueo que protege tu código. No toca tu sistema. Los
demás comandos (`/encoreforge`, `/encoreshift` y el resto de los actos) aparecen cuando el proyecto ya está preparado.
Si prefieres configurarlo tú con el asistente de siete pasos (empresa, modelos, nivel y modo), corre `encorelab init`
en la carpeta antes de abrir el asistente.

Tres cosas que conviene saber sobre esa preparación:

- **El bloqueo existe solo en Claude Code.** Es un hook en `.claude/settings.json` que impide escribir fuera de las
  carpetas de EncoreLab y, en piloto automático y en etapa autónoma, hacerte preguntas. En Codex y Gemini CLI la misma
  regla va escrita en `AGENTS.md` o `GEMINI.md`, sin un bloqueo que la haga cumplir.
- **Si el proyecto ya tenía `.claude/settings.json`, EncoreLab no lo modifica** y el bloqueo queda pendiente.
  `encorelab init` te muestra la entrada exacta para pegar dentro de `"hooks"` y `encorelab doctor` lo marca con ✗
  hasta que lo resuelvas. Si no quieres el bloqueo en ese proyecto, corre `encorelab update --no-claude-hook`.
- **`encorelab init` no prepara cualquier carpeta.** Se niega en tu carpeta de usuario, en una carpeta que la
  contiene, en la raíz del disco y dentro de un proyecto que ya tiene EncoreLab. Para un proyecto aparte dentro de
  otro (un monorepo): `encorelab init --nested`. En un proyecto ya preparado, lo que corresponde es `encorelab update`.

Para revisar la instalación en cualquier momento:

```bash
encorelab doctor
```

Muestra tu sistema, la versión de Python, dónde está el comando, qué asistentes encontró, si los comandos de usuario
están instalados y el estado del proyecto de la carpeta actual. Marca con ✗ lo que hay que arreglar y con ! lo que
conviene saber. Si hay algún ✗, termina con código 1.

## Por qué hay un paso además de instalar el paquete

`pipx install encorelab` (o `uv tool install encorelab`) deja una sola cosa: el comando `encorelab` en tu terminal.
Los asistentes no miran ahí. Claude Code busca sus comandos en `~/.claude/skills/` y en `.claude/skills/` del
proyecto; Codex y Gemini CLI, en `~/.agents/skills/` y `.agents/skills/`. Un paquete de Python no puede escribir en
esas carpetas al instalarse, porque los paquetes modernos (wheels) no ejecutan código durante la instalación. Es una
regla de seguridad de Python, no una decisión de EncoreLab.

Por eso existen dos comandos, y el instalador de una línea corre el primero por ti:

| Comando | Cuándo | Qué deja |
|---|---|---|
| `encorelab setup` | Una vez por computador | Los tres comandos de usuario (`/encorelab`, `/encoreauto`, `/encoreidea`) en tus carpetas de usuario. Quedan disponibles en cualquier carpeta |
| `encorelab init` | Una vez por proyecto. Lo corren esos tres comandos solos la primera vez | El estado del ciclo, los agentes de ese proyecto, su política de escritura y el contexto. Vive con el proyecto para que tu equipo lo comparta |

Lo de cada proyecto no puede ser global: el estado, las compuertas y las carpetas protegidas son distintos en cada
sistema.

## Qué se instala y dónde

| Qué | macOS y Linux | Windows |
|---|---|---|
| Comando `encorelab` | `~/.local/bin/encorelab` | `%USERPROFILE%\.local\bin\encorelab.exe` |
| Comandos de usuario para Claude Code | `~/.claude/skills/` | `%USERPROFILE%\.claude\skills\` |
| Comandos de usuario para Codex, Gemini CLI y Antigravity | `~/.agents/skills/` | `%USERPROFILE%\.agents\skills\` |
| Registro de lo instalado, idioma elegido y copias de respaldo | `~/.encorelab/global.json`, `~/.encorelab/lang` y `~/.encorelab/respaldos/` | `%USERPROFILE%\.encorelab\` |
| En cada proyecto | `.encorelab/`, las carpetas de skills de tus asistentes (`.claude/skills/`, `.agents/skills/`), un bloque en `CLAUDE.md`, `AGENTS.md` o `GEMINI.md` según tus asistentes, y `.claude/settings.json` si usas Claude Code y no existía | igual |

La carpeta del comando es la habitual de pipx y de uv. Si la tuya es otra, el instalador muestra la ruta exacta
(«encorelab 1.5.1 en …»). Si moviste la configuración de Claude Code con `CLAUDE_CONFIG_DIR`, sus comandos de usuario
van a `skills/` dentro de esa carpeta.

EncoreLab anota la huella de cada archivo que instala. Nunca pisa una carpeta que no instaló ni un archivo que tú
modificaste, y al desinstalar borra solo lo que sigue intacto.

- **Comandos de usuario.** Si uno era un enlace, no lo instaló EncoreLab o lo modificaste, `encorelab setup` no lo
  toca, dice cuál y por qué, y termina con código 1. `encorelab setup --force` lo reemplaza y guarda antes una copia
  en `~/.encorelab/respaldos/`. De un enlace quita solo el enlace: la carpeta a la que apuntaba queda igual.
- **`CLAUDE.md`, `AGENTS.md` y `GEMINI.md`.** EncoreLab escribe solo su bloque, entre `<!-- encorelab:begin -->` y
  `<!-- encorelab:end -->`. Lo demás es tuyo y queda igual, con su fin de línea. Si el proyecto ya tenía un
  `AGENTS.md` propio, el `CLAUDE.md` que crea EncoreLab empieza con `@AGENTS.md` para que Claude Code siga leyendo tus
  reglas.
- **La misma skill en tu usuario y en el proyecto.** Después de preparar un proyecto, `/encorelab` existe en los dos
  lados. En Claude Code manda la copia de usuario, en Gemini CLI la del proyecto, y Codex muestra las dos.
  `encorelab doctor` avisa cuando no son iguales.

## Sistemas y versiones probadas

Esto es lo que GitHub Actions corre en cada cambio, ni más ni menos:

| Sistema | Pruebas con Python | Instalación real |
|---|---|---|
| Ubuntu 24.04 (x64) | 3.9, 3.11, 3.13 | No se corre |
| Ubuntu 26.04 (x64) | 3.11, 3.13, 3.15 | `install.sh` con pipx y con uv |
| macOS 26 (Apple silicon) | 3.11, 3.13, 3.15 | `install.sh` con pipx y con uv |
| Windows Server 2025 (x64) | 3.9, 3.11, 3.13, 3.15 | `install.ps1` con pipx y con uv: primero en Windows PowerShell 5.1 y después en PowerShell 7 |

Las pruebas son la suite completa de `pytest` más `encorelab agents doctor`. En Ubuntu 26.04, macOS y Windows se
comprueba además que la salida se puede guardar en un archivo (en Windows, también desde cmd y Windows PowerShell 5.1).

La instalación real hace esto en cada sistema y con cada herramienta:

1. Construye el paquete de ese cambio y lo instala con el instalador por tubería, como en esta guía: `| sh` en macOS
   y Linux, y en Windows desde Windows PowerShell 5.1 con `| iex`. Con pipx, el comando queda a propósito en una
   carpeta fuera del PATH: el instalador tiene que encontrarlo, correr `encorelab setup` y pedir una terminal nueva.
2. Repite el instalador como archivo sobre lo ya instalado. En Windows, con PowerShell 7.
3. Corre la simulación (`ENCORELAB_DRY_RUN=1`), que tiene que reconocer lo instalado sin cambiar nada. En Windows, en
   Windows PowerShell 5.1 y en PowerShell 7.
4. Usa el comando instalado como lo haría una persona: prepara un proyecto en una carpeta con espacios, corre el
   bloqueo como lo corre Claude Code (en Windows, también con PowerShell y con Git Bash), cambia a piloto automático,
   guarda la salida en un archivo y corre `encorelab doctor` y `encorelab update`.
5. Instala la 1.3.0 publicada en PyPI y vuelve a correr el instalador, que tiene que actualizarla.

Lo que esa tabla no cubre:

- Python 3.9 se prueba en Ubuntu 24.04 y en Windows. En macOS las pruebas empiezan en 3.11.
- La instalación real usa el pipx que trae cada sistema de pruebas. El camino para un pipx antiguo (1.0, el paquete
  de Ubuntu 22.04) se prueba con un pipx simulado, no con una instalación real.
- macOS con procesador Intel, Windows en ARM y otras distribuciones de Linux no se prueban en cada cambio.

EncoreLab no tiene dependencias y solo usa la biblioteca estándar. Está escrito para Python 3.9 o superior. Python
3.9 y 3.10 ya no reciben parches de seguridad: usa 3.11 o superior si puedes elegir.

## Actualizar

Desde la 1.5.1, en cualquier carpeta:

```bash
encorelab upgrade
```

Consulta en PyPI la última versión y, si es más nueva que la tuya, la instala con la misma herramienta que usaste (pipx o
uv). Al terminar comprueba qué versión quedó. Con `--check` solo revisa, sin instalar nada, y con `--json` entrega el
resultado para un script. La consulta lleva solo el nombre del paquete: nada tuyo ni de tus proyectos.

A veces no puede instalarla por ti y te muestra el comando para copiar: en Windows, donde un programa no se puede
reemplazar mientras está en uso; si lo instalaste con `pip` o desde una copia del repositorio; y si usaste
`pipx install --global`, que pide permisos de administrador.

**Si tienes la 1.5.0 o una anterior**, `encorelab upgrade` todavía no existe. Vuelve a correr el instalador de una
línea: siempre actualiza, también si antes fijaste una versión con `ENCORELAB_VERSION`. O hazlo directamente con tu
herramienta:

```bash
pipx upgrade encorelab
```

```bash
uv tool upgrade encorelab
```

Con uv, si instalaste una versión fija, `uv tool upgrade` la respeta y no sube. En ese caso usa
`uv tool install --upgrade encorelab`, que es lo que corre el instalador.

**Si vienes de la 1.4 o de una anterior**, corre `encorelab setup` una vez después de actualizar. El instalador de una
línea ya lo hace. Sin ese paso, `/encorelab` sigue sin aparecer en los proyectos nuevos. Desde ahí, los comandos de
usuario se renuevan solos la próxima vez que uses `encorelab` con una versión más nueva del paquete. Esa renovación
no toca un comando que modificaste y nunca baja de versión.

**Si vienes de la 1.7 o de una anterior**, EncoreLab sigue en español. Para usarlo en otro idioma, corre
`encorelab lang en` o `encorelab lang pt` en cada proyecto: cambia ese proyecto y tu computador. Mira
[Elegir el idioma](#elegir-el-idioma).

`encorelab upgrade` actualiza el programa. Los proyectos que ya tenías preparados se ponen al día aparte, en la carpeta
de cada uno, con:

```bash
encorelab update
```

`encorelab update` renueva los agentes, el bloqueo de Claude Code y las reglas del proyecto sin tocar el estado del
ciclo, la memoria ni tus documentos. Si editaste un agente a mano, lo respeta y te avisa. La única excepción en la memoria
es `decisiones-piloto.md`: si viene de una versión anterior, le agrega la línea «Tu respuesta».

| Opción | Para qué |
|---|---|
| `encorelab update --claude-hook` | Vuelve a crear el bloqueo de Claude Code si falta `.claude/settings.json` |
| `encorelab update --no-claude-hook` | Deja anotado que ese proyecto no usa el bloqueo de Claude Code. No borra nada |
| `encorelab update --downgrade` | El proyecto es de un kernel más nuevo y quieres dejarlo en la versión del tuyo. Sin esta opción, `update` no toca un proyecto más nuevo: te pide actualizar el kernel y termina con código 1 |

**En un proyecto compartido, actualicen todos el kernel antes de correr `encorelab update`.** Desde la 1.5 el bloqueo
de Claude Code se registra como `encorelab hook policy` y `encorelab hook stop`. Con un kernel 1.4 esos comandos no
existen: a quien abra el proyecto con la 1.4, Claude Code le bloquea toda escritura y toda pregunta, y no deja
terminar el turno. Se arregla actualizando su kernel.

## Desinstalar

El orden importa: primero los proyectos, después tu usuario y al final el paquete.

1. En cada proyecto que preparaste, dentro de su carpeta:

   ```bash
   encorelab agents uninstall
   ```

   Quita los agentes, el bloque de EncoreLab en `CLAUDE.md`, `AGENTS.md` o `GEMINI.md`, el bloqueo de
   `.claude/settings.json` y la carpeta `.encorelab/` completa (estado del ciclo, configuración, decisiones e
   hipótesis). Conserva lo que tú modificaste y te lo lista. De un `.claude/settings.json` que editaste quita solo las
   entradas de EncoreLab. Las carpetas de salida (`_encore_sdd/`, `_encore_next/`) se conservan: son tu trabajo.

2. Los comandos de usuario:

   ```bash
   encorelab setup --uninstall
   ```

3. El paquete:

   ```bash
   pipx uninstall encorelab
   ```

   Con uv, el comando es `uv tool uninstall encorelab`.

Si desinstalaste el paquete antes de limpiar un proyecto, su bloqueo llama a un comando que ya no existe. Abre
`.claude/settings.json` de ese proyecto y borra, dentro de `"hooks"`, las entradas cuyo comando empieza con
`encorelab hook`.

## Problemas frecuentes

### Al instalar

**`encorelab: command not found` o «no se reconoce como un comando».** El paquete se instaló pero su carpeta no está
en el PATH de esa terminal. Primero abre una terminal nueva. Si sigue igual, corre `pipx ensurepath` (o
`uv tool update-shell`) y abre otra. Mientras tanto puedes usar la ruta completa:

```bash
~/.local/bin/encorelab doctor
```

```powershell
& "$env:USERPROFILE\.local\bin\encorelab.exe" doctor
```

En el símbolo del sistema (cmd) es `"%USERPROFILE%\.local\bin\encorelab.exe" doctor`.

**El instalador avisa «Hay otro encorelab antes en tu PATH».** Tienes otra copia (un entorno virtual activo, una
instalación con `pip install --user`, conda) que tu terminal y tu asistente encuentran antes que la recién instalada.
Quítala con `pip uninstall encorelab` en ese entorno, o pon antes en tu PATH la carpeta que nombra el aviso.

**El instalador termina con «Quedo instalado encorelab 1.4.0 … y este instalador necesita la 1.5 o superior».** El
índice de paquetes todavía entrega la versión anterior. Vuelve a correr el instalador más tarde, o fija la versión con
`ENCORELAB_VERSION=1.5.1` como se muestra en [Opciones del instalador](#opciones-del-instalador).

**El instalador termina con «que no instalo pipx y tapa al nuevo».** En la carpeta donde pipx deja el comando ya había
un `encorelab` de otra instalación, casi siempre de un `pip install --user`, y pipx no lo reemplaza. Quítalo con
`pip uninstall encorelab`, o borra el archivo que nombra el mensaje, y vuelve a correr el instalador. Con uv el
instalador se detiene antes, con «uv no pudo instalar ni actualizar encorelab» y, encima, el aviso de uv de que el
ejecutable ya existe: la solución es la misma.

**«No pude descargar el instalador de uv».** No hay conexión o un proxy lo impide. Revisa la conexión, o instala uv o
pipx a mano con la [instalación manual](#instalación-manual-por-sistema), y vuelve a correr el instalador.

**«Repite el comando sin sudo».** EncoreLab se instala en tu carpeta de usuario, no en la de root. Corre la misma
línea sin `sudo`.

**El instalador avisa «encorelab setup no dejo todo en su lugar», o `encorelab setup` termina con código 1.** El
paquete quedó instalado, pero algún comando de usuario no: era un enlace, no lo instaló EncoreLab o lo modificaste.
`encorelab setup` dice cuál y por qué, y `encorelab setup --force` lo reemplaza guardando antes una copia. También
pasa si la carpeta no tiene permiso de escritura (por ejemplo, `~/.claude` creada con `sudo`), si otra instalación
está en curso o si esos comandos los dejó una versión más nueva de EncoreLab que la que acabas de instalar (en ese
caso actualiza el paquete en vez de bajarlos de versión): el mensaje lo dice.

**`error: externally-managed-environment`.** Usaste `pip install`. Instala con pipx o uv, como indica esta guía.

**PowerShell dice que la ejecución de scripts está deshabilitada.** Usa la línea completa de esta guía, que empieza
con `powershell -ExecutionPolicy ByPass -c`. Solo afecta a esa ejecución y no cambia la configuración de tu
computador. En computadores de empresa, una directiva puede impedirlo: en ese caso sigue la instalación manual.

**En Windows, `python` abre la Microsoft Store.** No hay Python instalado; ese comando es un acceso directo de
Windows. Usa el instalador de una línea (uv no necesita que instales Python) o instala Python desde python.org.

### En el asistente

**En Claude Code no aparece `/encorelab`.** Falta `encorelab setup`. Córrelo una vez y vuelve a abrir Claude Code, o
escribe `/reload-skills` en la sesión abierta. `encorelab doctor` te dice si los comandos de usuario están instalados
y dónde.

**En Codex no aparece.** En Codex los comandos se llaman con `$`: escribe `$encorelab`, o `/skills` para elegirlo de
la lista.

**`/encoreforge` u otro acto no existe.** Fuera de un proyecto preparado solo existen `/encorelab`, `/encoreauto` y
`/encoreidea`. Empieza con uno de ellos: prepara el proyecto y los demás aparecen.

**`encorelab doctor` dice que el bloqueo de Claude Code no está activo.** El proyecto ya tenía
`.claude/settings.json` y EncoreLab no lo modifica. Pega dentro de `"hooks"` la entrada que muestra el mensaje, o
corre `encorelab update --no-claude-hook` si no quieres el bloqueo ahí. Mientras falte, en Claude Code nada impide
escribir fuera de las carpetas de EncoreLab.

**El bloqueo de Claude Code no bloquea, o Claude Code avisa que el hook de EncoreLab falló.** El bloqueo llama al
comando `encorelab`. Si Claude Code se abrió desde una terminal donde ese comando no está en el PATH, el hook no
puede correr: lo normal es que la escritura pase, a veces sin aviso, y en Windows sin Git Bash puede quedar todo
bloqueado. Cierra Claude Code, abre una terminal nueva, comprueba `encorelab --version` y vuelve a abrirlo desde ahí.
Para confirmarlo desde dentro, pídele a Claude Code que corra `encorelab --version`.

**En un proyecto compartido, Claude Code bloquea todo lo que intento escribir.** Alguien puso al día el proyecto con
la 1.5 y tu kernel sigue en la 1.4. Actualiza el tuyo (mira [Actualizar](#actualizar)).

**`encorelab init` se niega a preparar la carpeta.** Estás en tu carpeta de usuario, en una que la contiene o dentro
de otro proyecto que ya tiene EncoreLab. Entra a la carpeta de tu proyecto y repite. Para un proyecto aparte dentro
de otro: `encorelab init --nested`.

**Instalé una versión nueva y el proyecto sigue con los agentes anteriores.** Corre `encorelab update` en la carpeta
del proyecto. `encorelab doctor` avisa cuando la versión del proyecto y la del paquete no coinciden.

**Tildes o símbolos rotos al guardar la salida en un archivo en Windows.** Pasa en Windows PowerShell 5.1 al
redirigir con `>`, también con `--json`. Usa PowerShell 7. Si no puedes, corre antes
`[Console]::OutputEncoding = [System.Text.Encoding]::UTF8` en esa terminal, o redirige desde cmd:
`cmd /c "encorelab decide list > decisiones.txt"`.

**EncoreLab me habla en otro idioma.** `encorelab lang` muestra el del proyecto y el de tu computador, y de dónde salió
cada uno. `encorelab lang es` los cambia a español. Si tienes la variable `ENCORELAB_LANG` en tu terminal, decide el idioma
fuera de tus proyectos.

**Quiero empezar de cero en un proyecto.** `encorelab agents uninstall` quita lo instalado y borra `.encorelab/`, con
el estado del ciclo. `encorelab init` lo vuelve a preparar. Tus carpetas `_encore_sdd/` y `_encore_next/` no se
borran. Si solo quieres reinstalar los agentes sin tocar el ciclo, usa `encorelab init --force`.

¿Sigue sin funcionar? Abre un issue en <https://github.com/comunidad-tensorflow/encorelab/issues> con la salida de
`encorelab doctor`.
