#!/bin/sh
# EncoreLab - instalador para macOS y Linux.
#
#   curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
#
# Que hace, en orden:
#   1. Instala el paquete `encorelab` como herramienta aislada, con pipx si lo tienes o con uv si no.
#      Si no hay ninguno de los dos, instala uv en tu carpeta de usuario (uv trae su propio Python).
#   2. Corre `encorelab setup`: deja /encorelab, /encoreauto y /encoreidea disponibles en todos tus proyectos.
# Nunca usa sudo ni escribe fuera de tu carpeta de usuario. Se puede correr las veces que quieras: actualiza.
#
# Opciones (variables de entorno):
#   ENCORELAB_VERSION=1.5.1     instalar esa version exacta (por defecto, la ultima)
#   ENCORELAB_INSTALLER=pipx|uv  elegir la herramienta
#   ENCORELAB_LANG=en|es|pt      el idioma, si esta encendido (ver abajo). Tambien como opcion: curl ... | sh -s -- --lang pt
#   ENCORELAB_HOME=<carpeta>     la carpeta de usuario que usa EncoreLab, si no es la tuya (ahi se lee el idioma guardado)
#   ENCORELAB_SOURCE=<ruta>      instalar desde un wheel o carpeta local (para pruebas)
#   ENCORELAB_ASK_LANG=1         encender el idioma y su pregunta aunque esten apagados (para pruebas)
#   ENCORELAB_NO_SETUP=1         solo instalar el paquete, sin `encorelab setup`
#   ENCORELAB_DRY_RUN=1          mostrar lo que haria, sin cambiar nada
#   ENCORELAB_ALLOW_ROOT=1       instalar para root aunque vengas de otro usuario (sin esto, te pide repetir sin sudo)
# Las cuatro ultimas son de encendido: vacia, 0, false y no significan apagado.
#
# Mientras el idioma este apagado (ASK_LANGUAGE en 0, aqui abajo), este instalador habla siempre espanol: un
# idioma pedido con --lang o ENCORELAB_LANG se acepta, pero todavia no cambia nada.
# Con una version anterior a la 1.8 (ENCORELAB_VERSION), que solo trae espanol, hace lo mismo aunque este encendido.
# Encendido, el idioma sale, en este orden, de --lang, de ENCORELAB_LANG, del que ya tiene el computador
# (~/.encorelab/lang, que escribe `encorelab setup`) y de la primera pregunta. Si nadie elige, es espanol.
# Los textos van aqui adentro en los tres idiomas, porque el instalador corre antes de que exista el paquete.
#
# Todo vive dentro de funciones y la ultima linea las llama: una descarga cortada no ejecuta nada.

set -u

# La pregunta de idioma esta apagada. Se enciende (0 -> 1) cuando la 1.8.0 este en PyPI: paso 2.9 de i18n/PLAN.md.
ASK_LANGUAGE=0

PACKAGE="encorelab"
UV_INSTALL_URL="https://astral.sh/uv/install.sh"

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-}" != "dumb" ]; then
  C_OK="$(printf '\033[32m')"; C_WARN="$(printf '\033[33m')"; C_ERR="$(printf '\033[31m')"
  C_DIM="$(printf '\033[2m')"; C_OFF="$(printf '\033[0m')"
else
  C_OK=""; C_WARN=""; C_ERR=""; C_DIM=""; C_OFF=""
fi

say()  { printf '%s\n' "$*"; }
step() { printf '%s\n' "${C_OK}==>${C_OFF} $*"; }
note() { printf '%s\n' "${C_DIM}    $*${C_OFF}"; }
warn() { printf '%s\n' "${C_WARN}  ! $*${C_OFF}" >&2; }
die()  { printf '%s\n' "${C_ERR}  x $*${C_OFF}" >&2; exit 1; }

have() { command -v "$1" >/dev/null 2>&1; }

# Variable de encendido: vacia, 0, false y no significan apagado. Cualquier otro valor la enciende.
flag() {
  case "${1:-}" in
    ""|0|false|False|FALSE|no|No|NO) return 1 ;;
    *) return 0 ;;
  esac
}

dry() { flag "${ENCORELAB_DRY_RUN:-}"; }

# ---------------------------------------------------------------- los textos, en los tres idiomas
# msg <clave> [datos]: escribe el texto en el idioma decidido (LANG_CODE). Los datos son $1, $2... y cada frase los
# pone donde le calza. El espanol es el original: un texto que falte en otro idioma sale en espanol.
# Todo en ASCII, sin tildes. install.ps1 lleva las mismas claves y dice lo mismo: una prueba los compara.
LANG_CODE="es"

msg() {
  key="$1"; shift
  M=""
  case "$LANG_CODE" in
    en) msg_en "$@" ;;
    pt) msg_pt "$@" ;;
  esac
  [ -n "$M" ] || msg_es "$@"
  printf '%s' "$M"
}

msg_es() {
  case "$key" in
    bad_language) M="$1 debe ser en, es o pt (recibi: $2)." ;;
    saved_language) M="EncoreLab ya esta en espanol en este computador. Para cambiar de idioma: encorelab lang en (o pt)" ;;
    windows_here) M="Este instalador es para macOS y Linux. En Windows abre PowerShell y corre:" ;;
    untested_system) M="Sistema no probado ($1). Sigo con el camino de Linux." ;;
    not_for_root) M="Repite el comando sin sudo: EncoreLab se instala en tu carpeta de usuario, no en la de root. Si de verdad lo quieres para root, agrega ENCORELAB_ALLOW_ROOT=1." ;;
    as_root) M="Estas trabajando como root (por ejemplo, en un contenedor): EncoreLab queda instalado para root, en $1." ;;
    header) M="EncoreLab - instalador para $1" ;;
    pipx_missing) M="Pediste ENCORELAB_INSTALLER=pipx pero no encuentro pipx." ;;
    bad_installer) M="ENCORELAB_INSTALLER debe ser pipx o uv (recibi: $1)." ;;
    uv_found) M="Uso el uv que ya tienes en $1 (todavia no esta en el PATH de esta terminal)" ;;
    uv_missing) M="No encuentro uv: lo instalo en tu carpeta de usuario (sin sudo)" ;;
    tools_missing) M="No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin sudo)" ;;
    uv_about) M="uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/" ;;
    dry_download) M="(simulacion) descargar $1 y ejecutarlo con sh" ;;
    dry_run) M="(simulacion) $1" ;;
    dry_done) M="Simulacion terminada: no se cambio nada." ;;
    no_download) M="No pude descargar el instalador de uv ($1). Revisa tu conexion o el proxy, o instala pipx o uv a mano, y vuelve a correr este instalador." ;;
    need_downloader) M="Necesito curl o wget para descargar uv. Instala uno de los dos, o instala pipx, y vuelve a correr este instalador." ;;
    uv_installer_failed) M="El instalador de uv fallo. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador." ;;
    uv_not_found) M="El instalador de uv termino pero no encuentro uv en $1. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador." ;;
    installing) M="Instalando $1 con $2" ;;
    already_installed) M="EncoreLab ya estaba instalado con $1: lo actualizo" ;;
    install_failed) M="$1 no pudo instalar $2." ;;
    pipx_upgrade_failed) M="pipx upgrade fallo: reinstalo $1." ;;
    pipx_update_failed) M="pipx no pudo actualizar $1." ;;
    old_pipx) M="Si pipx es muy antiguo, prueba con ENCORELAB_INSTALLER=uv." ;;
    uv_failed) M="uv no pudo instalar ni actualizar $1." ;;
    command_not_found) M="El paquete quedo instalado, pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup" ;;
    installed_at) M="$1 en $2" ;;
    no_version) M="no dice su version" ;;
    other_first) M="Hay otro encorelab antes en tu PATH: $1 ($2)." ;;
    other_fix) M="Tu terminal y tu asistente usarian ese y no el que acabo de instalar. Quitalo (por ejemplo con pip uninstall encorelab en ese entorno) o pon $1 antes en tu PATH." ;;
    no_answer) M="El comando recien instalado no responde: $1. Repite el instalador con la otra herramienta (ENCORELAB_INSTALLER=uv o ENCORELAB_INSTALLER=pipx)." ;;
    no_setup_pinned) M="Quedo instalado $1 ($2), que no tiene el comando setup: este instalador necesita la 1.5 o superior. Elige una version 1.5 o superior, o agrega ENCORELAB_NO_SETUP=1 si solo quieres el paquete." ;;
    shadowed) M="En $1 hay un $2 que no instalo $3 y tapa al nuevo ($4). Quitalo (pip uninstall encorelab, o borra $5) y repite el instalador." ;;
    too_old) M="Quedo instalado $1 ($2) y este instalador necesita la 1.5 o superior. Puede que PyPI todavia este entregando la version anterior: vuelve a intentarlo mas tarde, o fija la version con ENCORELAB_VERSION=1.5.1." ;;
    setup_step) M="Dejando /encorelab disponible en todos tus proyectos" ;;
    path_step) M="Agregando la carpeta de EncoreLab al PATH de tu terminal" ;;
    pipx_path_failed) M="pipx no pudo ajustar el PATH (pipx ensurepath fallo)." ;;
    uv_path_unchanged) M="uv no cambio los archivos de tu shell: si ya estaban configurados, basta con la terminal nueva." ;;
    path_fish) M="Si en la terminal nueva sigue sin aparecer, corre: fish_add_path \"$1\"" ;;
    path_profile) M="Si en la terminal nueva sigue sin aparecer, agrega esta linea al final de $1:" ;;
    ready) M="Listo." ;;
    setup_incomplete) M="El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar: lee lo que dijo arriba." ;;
    new_terminal) M="Abre una terminal nueva para que el comando encorelab quede disponible." ;;
    when_fixed) M="Cuando lo resuelvas, corre: $1 setup (para reemplazar lo que ya existia, guardando una copia: $1 setup --force)" ;;
    check) M="Para revisar la instalacion: $1 doctor" ;;
    one_step_left) M="Falta un paso: corre $1 setup para que /encorelab aparezca en tu asistente." ;;
    next) M="Despues entra a la carpeta de tu proyecto y abre tu asistente." ;;
    closing) M='En Claude Code y Gemini CLI escribe /encorelab; en Codex, $encorelab.' ;;
    check_anytime) M="Para revisar la instalacion cuando quieras: encorelab doctor" ;;
    check_new_terminal) M="Para revisar la instalacion, en la terminal nueva: encorelab doctor (en esta: $1 doctor)" ;;
  esac
}

msg_en() {
  case "$key" in
    bad_language) M="$1 must be en, es or pt (got: $2)." ;;
    saved_language) M="EncoreLab is already set to English on this computer. To change the language: encorelab lang es (or pt)" ;;
    windows_here) M="This installer is for macOS and Linux. On Windows, open PowerShell and run:" ;;
    untested_system) M="Untested system ($1). Continuing with the Linux path." ;;
    not_for_root) M="Run the command again without sudo: EncoreLab installs into your user folder, not into the root one. If you really want it for root, add ENCORELAB_ALLOW_ROOT=1." ;;
    as_root) M="You are working as root (for example, in a container): EncoreLab gets installed for root, in $1." ;;
    header) M="EncoreLab - installer for $1" ;;
    pipx_missing) M="You asked for ENCORELAB_INSTALLER=pipx but I cannot find pipx." ;;
    bad_installer) M="ENCORELAB_INSTALLER must be pipx or uv (got: $1)." ;;
    uv_found) M="Using the uv you already have in $1 (it is not on the PATH of this terminal yet)" ;;
    uv_missing) M="I cannot find uv: installing it into your user folder (without sudo)" ;;
    tools_missing) M="I cannot find pipx or uv: installing uv into your user folder (without sudo)" ;;
    uv_about) M="uv is the Python tool installer from Astral: https://docs.astral.sh/uv/" ;;
    dry_download) M="(dry run) download $1 and run it with sh" ;;
    dry_run) M="(dry run) $1" ;;
    dry_done) M="Dry run finished: nothing was changed." ;;
    no_download) M="I could not download the uv installer ($1). Check your connection or the proxy, or install pipx or uv by hand, and run this installer again." ;;
    need_downloader) M="I need curl or wget to download uv. Install one of them, or install pipx, and run this installer again." ;;
    uv_installer_failed) M="The uv installer failed. Install uv by hand (https://docs.astral.sh/uv/) or install pipx, and run this installer again." ;;
    uv_not_found) M="The uv installer finished but I cannot find uv in $1. Install uv by hand (https://docs.astral.sh/uv/) or install pipx, and run this installer again." ;;
    installing) M="Installing $1 with $2" ;;
    already_installed) M="EncoreLab was already installed with $1: updating it" ;;
    install_failed) M="$1 could not install $2." ;;
    pipx_upgrade_failed) M="pipx upgrade failed: reinstalling $1." ;;
    pipx_update_failed) M="pipx could not update $1." ;;
    old_pipx) M="If pipx is very old, try ENCORELAB_INSTALLER=uv." ;;
    uv_failed) M="uv could not install or update $1." ;;
    command_not_found) M="The package was installed, but I cannot find the encorelab command. Open a new terminal and run: encorelab setup" ;;
    installed_at) M="$1 at $2" ;;
    no_version) M="it does not say its version" ;;
    other_first) M="There is another encorelab earlier on your PATH: $1 ($2)." ;;
    other_fix) M="Your terminal and your assistant would use that one and not the one I just installed. Remove it (for example with pip uninstall encorelab in that environment) or put $1 earlier on your PATH." ;;
    no_answer) M="The command I just installed does not answer: $1. Run the installer again with the other tool (ENCORELAB_INSTALLER=uv or ENCORELAB_INSTALLER=pipx)." ;;
    no_setup_pinned) M="$1 was installed ($2), and it does not have the setup command: this installer needs 1.5 or later. Choose version 1.5 or later, or add ENCORELAB_NO_SETUP=1 if you only want the package." ;;
    shadowed) M="In $1 there is an $2 that $3 did not install, and it hides the new one ($4). Remove it (pip uninstall encorelab, or delete $5) and run the installer again." ;;
    too_old) M="$1 was installed ($2) and this installer needs 1.5 or later. PyPI may still be serving the previous version: try again later, or pin the version with ENCORELAB_VERSION=1.5.1." ;;
    setup_step) M="Making /encorelab available in all your projects" ;;
    path_step) M="Adding the EncoreLab folder to the PATH of your terminal" ;;
    pipx_path_failed) M="pipx could not adjust the PATH (pipx ensurepath failed)." ;;
    uv_path_unchanged) M="uv did not change your shell files: if they were already set up, the new terminal is enough." ;;
    path_fish) M="If it still does not show up in the new terminal, run: fish_add_path \"$1\"" ;;
    path_profile) M="If it still does not show up in the new terminal, add this line at the end of $1:" ;;
    ready) M="Done." ;;
    setup_incomplete) M="The package was installed, but encorelab setup did not leave everything in place: read what it said above." ;;
    new_terminal) M="Open a new terminal so the encorelab command becomes available." ;;
    when_fixed) M="When you have fixed it, run: $1 setup (to replace what was already there, keeping a copy: $1 setup --force)" ;;
    check) M="To check the installation: $1 doctor" ;;
    one_step_left) M="One step left: run $1 setup so /encorelab shows up in your assistant." ;;
    next) M="Then go to your project folder and open your assistant." ;;
    closing) M='In Claude Code and Gemini CLI type /encorelab; in Codex, $encorelab.' ;;
    check_anytime) M="To check the installation whenever you want: encorelab doctor" ;;
    check_new_terminal) M="To check the installation, in the new terminal: encorelab doctor (in this one: $1 doctor)" ;;
  esac
}

msg_pt() {
  case "$key" in
    bad_language) M="$1 deve ser en, es ou pt (recebi: $2)." ;;
    saved_language) M="O EncoreLab ja esta em portugues neste computador. Para mudar de idioma: encorelab lang en (ou es)" ;;
    windows_here) M="Este instalador funciona no macOS e no Linux. No Windows, abra o PowerShell e rode:" ;;
    untested_system) M="Sistema nao testado ($1). Sigo pelo caminho do Linux." ;;
    not_for_root) M="Repita o comando sem sudo: o EncoreLab se instala na sua pasta de usuario, nao na do root. Se quiser mesmo instalar para o root, adicione ENCORELAB_ALLOW_ROOT=1." ;;
    as_root) M="Voce esta trabalhando como root (por exemplo, em um conteiner): o EncoreLab fica instalado para o root, em $1." ;;
    header) M="EncoreLab - instalador para $1" ;;
    pipx_missing) M="Voce pediu ENCORELAB_INSTALLER=pipx, mas nao encontro o pipx." ;;
    bad_installer) M="ENCORELAB_INSTALLER deve ser pipx ou uv (recebi: $1)." ;;
    uv_found) M="Uso o uv que voce ja tem em $1 (ainda nao esta no PATH deste terminal)" ;;
    uv_missing) M="Nao encontro o uv: vou instalar na sua pasta de usuario (sem sudo)" ;;
    tools_missing) M="Nao encontro o pipx nem o uv: vou instalar o uv na sua pasta de usuario (sem sudo)" ;;
    uv_about) M="uv, o instalador de ferramentas Python da Astral: https://docs.astral.sh/uv/" ;;
    dry_download) M="(simulacao) baixar $1 e rodar com sh" ;;
    dry_run) M="(simulacao) $1" ;;
    dry_done) M="Simulacao concluida: nada foi alterado." ;;
    no_download) M="Nao consegui baixar o instalador do uv ($1). Confira sua conexao ou o proxy, ou instale o pipx ou o uv manualmente, e rode este instalador de novo." ;;
    need_downloader) M="Preciso do curl ou do wget para baixar o uv. Instale um dos dois, ou instale o pipx, e rode este instalador de novo." ;;
    uv_installer_failed) M="O instalador do uv falhou. Instale o uv manualmente (https://docs.astral.sh/uv/) ou instale o pipx, e rode este instalador de novo." ;;
    uv_not_found) M="O instalador do uv terminou, mas nao encontro o uv em $1. Instale o uv manualmente (https://docs.astral.sh/uv/) ou instale o pipx, e rode este instalador de novo." ;;
    installing) M="Instalando $1 com $2" ;;
    already_installed) M="O EncoreLab ja estava instalado com $1: vou atualizar" ;;
    install_failed) M="$1 nao conseguiu instalar $2." ;;
    pipx_upgrade_failed) M="pipx upgrade falhou: vou reinstalar $1." ;;
    pipx_update_failed) M="pipx nao conseguiu atualizar $1." ;;
    old_pipx) M="Se o pipx for muito antigo, tente com ENCORELAB_INSTALLER=uv." ;;
    uv_failed) M="uv nao conseguiu instalar nem atualizar $1." ;;
    command_not_found) M="O pacote ficou instalado, mas nao encontro o comando encorelab. Abra um terminal novo e rode: encorelab setup" ;;
    installed_at) M="$1 em $2" ;;
    no_version) M="nao informa a versao" ;;
    other_first) M="Existe outro encorelab antes no seu PATH: $1 ($2)." ;;
    other_fix) M="Seu terminal e seu assistente usariam esse, e nao o que acabei de instalar. Remova-o (por exemplo, com pip uninstall encorelab nesse ambiente) ou coloque $1 antes no seu PATH." ;;
    no_answer) M="O comando que acabei de instalar nao responde: $1. Repita o instalador com a outra ferramenta (ENCORELAB_INSTALLER=uv ou ENCORELAB_INSTALLER=pipx)." ;;
    no_setup_pinned) M="Ficou instalado $1 ($2), que nao tem o comando setup: este instalador precisa da 1.5 ou superior. Escolha uma versao 1.5 ou superior, ou adicione ENCORELAB_NO_SETUP=1 se quiser so o pacote." ;;
    shadowed) M="Em $1 existe um $2 que o $3 nao instalou e que esconde o novo ($4). Remova-o (pip uninstall encorelab, ou apague $5) e repita o instalador." ;;
    too_old) M="Ficou instalado $1 ($2) e este instalador precisa da 1.5 ou superior. Pode ser que o PyPI ainda esteja entregando a versao anterior: tente de novo mais tarde, ou fixe a versao com ENCORELAB_VERSION=1.5.1." ;;
    setup_step) M="Deixando /encorelab disponivel em todos os seus projetos" ;;
    path_step) M="Adicionando a pasta do EncoreLab ao PATH do seu terminal" ;;
    pipx_path_failed) M="pipx nao conseguiu ajustar o PATH (pipx ensurepath falhou)." ;;
    uv_path_unchanged) M="uv nao alterou os arquivos do seu shell: se ja estavam configurados, basta o terminal novo." ;;
    path_fish) M="Se no terminal novo ainda nao aparecer, rode: fish_add_path \"$1\"" ;;
    path_profile) M="Se no terminal novo ainda nao aparecer, adicione esta linha ao final de $1:" ;;
    ready) M="Pronto." ;;
    setup_incomplete) M="O pacote ficou instalado, mas o encorelab setup nao deixou tudo no lugar: leia o que ele disse acima." ;;
    new_terminal) M="Abra um terminal novo para que o comando encorelab fique disponivel." ;;
    when_fixed) M="Quando resolver, rode: $1 setup (para substituir o que ja existia, guardando uma copia: $1 setup --force)" ;;
    check) M="Para conferir a instalacao: $1 doctor" ;;
    one_step_left) M="Falta um passo: rode $1 setup para que /encorelab apareca no seu assistente." ;;
    next) M="Depois entre na pasta do seu projeto e abra o seu assistente." ;;
    closing) M='No Claude Code e no Gemini CLI digite /encorelab; no Codex, $encorelab.' ;;
    check_anytime) M="Para conferir a instalacao quando quiser: encorelab doctor" ;;
    check_new_terminal) M="Para conferir a instalacao, no terminal novo: encorelab doctor (neste: $1 doctor)" ;;
  esac
}

# ---------------------------------------------------------------- el idioma
# El codigo (en, es, pt) de lo que escribio la persona: el codigo, con region (pt-BR, es_CL.UTF-8) o el nombre
# (english, Portugues). Manda la primera palabra. No escribe nada si no es ninguno de los tres. install.ps1 acepta
# las mismas formas.
lang_code() {
  raw="$(printf '%s' "$1" | LC_ALL=C tr -s '[:space:]' ' ' | LC_ALL=C tr '[:upper:]' '[:lower:]')"
  raw="${raw# }"
  case "${raw%%[-_.@ ]*}" in
    en|eng|english|ingl*s) printf 'en' ;;
    es|esp|spa|espa*ol|spanish|castellano) printf 'es' ;;
    pt|por|ptbr|portugu*|brasileiro|brazilian) printf 'pt' ;;
  esac
}

# Un idioma que no existe: se dice en los tres, porque no se sabe cual lee la persona.
bad_language() {
  for LANG_CODE in en es pt; do
    printf '%s\n' "${C_ERR}  x $(msg bad_language "$1" "$2")${C_OFF}" >&2
  done
  exit 1
}

# La carpeta donde EncoreLab guarda lo del computador: la misma que usa el programa, tambien si ENCORELAB_HOME trae ~.
encorelab_dir() {
  user_home="${ENCORELAB_HOME:-${HOME:-}}"
  case "$user_home" in
    "~"|"~/"*) user_home="${HOME:-}${user_home#?}" ;;
  esac
  printf '%s/.encorelab' "$user_home"
}

# El idioma que ya tiene el computador: lo escribe `encorelab setup` y este instalador solo lo lee. Vale la primera
# palabra, como en el programa, y se salta lo que no es ASCII (la marca que algunos editores ponen al principio).
# Un archivo que no trae uno de los tres idiomas cuenta como si no estuviera.
saved_language() {
  lang_file="$(encorelab_dir)/lang"
  [ -f "$lang_file" ] || return 0
  lang_code "$( { LC_ALL=C tr -cd '[:alnum:][:space:]_.@-' < "$lang_file"; } 2>/dev/null )"
}

# El interruptor de arriba, o ENCORELAB_ASK_LANG en las pruebas. Apagado no hay pregunta ni otro idioma que el espanol.
# Con una version anterior a la 1.8, que solo trae espanol, es como si estuviera apagado. Si se instala desde una ruta
# local (ENCORELAB_SOURCE), esa version no cuenta: no es lo que se instala.
language_on() {
  [ "$ASK_LANGUAGE" = "1" ] || flag "${ENCORELAB_ASK_LANG:-}" || return 1
  [ -n "${ENCORELAB_SOURCE:-}" ] && return 0
  asked_version="${ENCORELAB_VERSION:-}"
  case "${asked_version#[vV]}" in
    0|1|0.*|1.[0-7]|1.[0-7][!0-9]*) return 1 ;;
  esac
  return 0
}

# Hay una persona en una terminal de verdad? Sin ella nunca se pregunta ni se espera: CI, un asistente que se
# reconoce (Claude Code y Gemini CLI lo anotan en el entorno), una salida que no es terminal o una entrada que no
# se puede leer de la terminal. Con `curl ... | sh` la entrada de este proceso es el propio script: vale /dev/tty.
person_at_terminal() {
  flag "${CI:-}" && return 1
  [ "${CLAUDECODE:-}" = "1" ] && return 1
  [ "${GEMINI_CLI:-}" = "1" ] && return 1
  [ -t 1 ] || return 1
  [ -t 0 ] && return 0
  ( : < /dev/tty ) 2>/dev/null
}

# La primera pregunta. Va en los tres idiomas a la vez, porque todavia no se sabe cual lee la persona. Enter acepta
# la opcion marcada entre corchetes: sale del idioma del sistema, que solo sugiere, y si no se reconoce es Espanol.
# Tambien es Espanol si EncoreLab ya estaba en este computador sin idioma guardado (la 1.7.0 o antes): un Enter deja
# todo igual (seccion 4 de i18n/PLAN.md).
# Valen 1, 2 y 3, y tambien el idioma escrito (en, es, pt). Deja la respuesta en `chosen`.
ask_language() {
  chosen=""
  marked_code="$(lang_code "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}")"
  [ -f "$(encorelab_dir)/global.json" ] && marked_code="es"
  case "$marked_code" in
    en) marked=1 ;;
    pt) marked=3 ;;
    *)  marked=2; marked_code="es" ;;
  esac
  # Este archivo es ASCII: las tildes de los nombres van por su codigo, y solo si la terminal dice que es UTF-8.
  case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
    *[Uu][Tt][Ff]-8*|*[Uu][Tt][Ff]8*) names="$(printf '[1] English   [2] Espa\303\261ol   [3] Portugu\303\252s')" ;;
    *) names="[1] English   [2] Espanol   [3] Portugues" ;;
  esac
  tries=0
  while [ -z "$chosen" ] && [ "$tries" -lt 3 ]; do
    tries=$((tries + 1))
    printf '%s\n  %s\n  > [%s] ' "Language / Idioma / Idioma:" "$names" "$marked"
    answer=""
    if [ -t 0 ]; then
      read -r answer || printf '\n'
    else
      read -r answer < /dev/tty || printf '\n'
    fi
    case "${answer:-$marked}" in
      1) chosen="en" ;;
      2) chosen="es" ;;
      3) chosen="pt" ;;
      *) chosen="$(lang_code "$answer")" ;;
    esac
  done
  # Tres respuestas que no se entienden: vale la marcada.
  [ -n "$chosen" ] || chosen="$marked_code"
}

# Decide el idioma, de mas a menos fuerte: --lang, ENCORELAB_LANG, el guardado en el computador, la respuesta a la
# pregunta y, si nadie elige, espanol. Es el orden de `encorelab setup` (seccion 4 de i18n/PLAN.md).
# Lo que eligio la persona viaja a `encorelab setup` en la variable ENCORELAB_LANG y nunca con --lang: una version
# anterior a la 1.8 ignora la variable, y con la opcion fallaria. El archivo del computador lo escribe `setup`.
# Apagado (`language_on`), solo se revisa que lo pedido sea un idioma: todo sigue en espanol y la variable queda como venia.
choose_language() {
  SAVED_LANGUAGE="no"
  from=""
  wanted=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --lang) from="--lang"; wanted="${2:-}"; [ $# -gt 1 ] && shift ;;
      --lang=*) from="--lang"; wanted="${1#--lang=}" ;;
    esac
    shift
  done
  if [ -z "$from" ] && [ -n "${ENCORELAB_LANG:-}" ]; then
    from="ENCORELAB_LANG"
    wanted="$ENCORELAB_LANG"
  fi
  if [ -n "$from" ]; then
    chosen="$(lang_code "$wanted")"
    [ -n "$chosen" ] || bad_language "$from" "$wanted"
    language_on || return 0
  else
    language_on || return 0
    chosen="$(saved_language)"
    if [ -n "$chosen" ]; then
      # Ya tiene idioma: no se vuelve a preguntar. Donde habria ido la pregunta, se dice en una linea.
      LANG_CODE="$chosen"
      SAVED_LANGUAGE="si"
      return 0
    fi
    person_at_terminal || return 0
    ask_language
  fi
  LANG_CODE="$chosen"
  ENCORELAB_LANG="$chosen"
  export ENCORELAB_LANG
}

# Corre un comando, o solo lo muestra con ENCORELAB_DRY_RUN=1.
run() {
  if dry; then
    note "$(msg dry_run "$*")"
    return 0
  fi
  "$@"
}

spec() {
  if [ -n "${ENCORELAB_SOURCE:-}" ]; then
    printf '%s' "$ENCORELAB_SOURCE"
  elif [ -n "${ENCORELAB_VERSION:-}" ]; then
    printf '%s==%s' "$PACKAGE" "$ENCORELAB_VERSION"
  else
    printf '%s' "$PACKAGE"
  fi
}

pinned() { [ -n "${ENCORELAB_SOURCE:-}" ] || [ -n "${ENCORELAB_VERSION:-}" ]; }

# Root llamado desde otro usuario: quedan SUDO_USER y SUDO_UID. Una sesion de root de verdad no los tiene.
from_other_user() {
  [ -n "${SUDO_USER:-}${SUDO_UID:-}" ] && [ "${SUDO_UID:-}" != "0" ] && [ "${SUDO_USER:-}" != "root" ]
}

check_system() {
  os="$(uname -s 2>/dev/null || echo desconocido)"
  case "$os" in
    Darwin) SYSTEM="macOS" ;;
    Linux)  SYSTEM="Linux" ;;
    MINGW*|MSYS*|CYGWIN*)
      say "$(msg windows_here)"
      say '  powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"'
      exit 1 ;;
    *) SYSTEM="$os"; warn "$(msg untested_system "$os")" ;;
  esac
  if [ "$(id -u 2>/dev/null || echo 1)" = "0" ] && ! flag "${ENCORELAB_ALLOW_ROOT:-}"; then
    if from_other_user; then
      die "$(msg not_for_root)"
    fi
    warn "$(msg as_root "$HOME")"
  fi
}

pipx_has() { have pipx && pipx list --short 2>/dev/null | grep -q "^${PACKAGE} "; }
uv_has()   { have uv && uv tool list 2>/dev/null | grep -q "^${PACKAGE} "; }

# Elige la herramienta: la que ya tiene EncoreLab instalado, si no pipx, si no uv, y si no hay ninguna instala uv.
choose_tool() {
  TOOL="${ENCORELAB_INSTALLER:-}"
  case "$TOOL" in
    "") ;;
    pipx|uv) have "$TOOL" || [ "$TOOL" = "uv" ] || die "$(msg pipx_missing)" ; return 0 ;;
    *) die "$(msg bad_installer "$TOOL")" ;;
  esac
  if pipx_has; then TOOL="pipx"
  elif uv_has; then TOOL="uv"
  elif have pipx; then TOOL="pipx"
  else TOOL="uv"
  fi
}

uv_bin_dir() {
  if [ -n "${XDG_BIN_HOME:-}" ]; then printf '%s' "$XDG_BIN_HOME"
  elif [ -n "${XDG_DATA_HOME:-}" ]; then
    # uv usa "$XDG_DATA_HOME/../bin" tal cual, y el sistema resuelve ese ".." despues de seguir los enlaces: por eso
    # `cd -P`. Con un cd comun, si XDG_DATA_HOME es un enlace, saldria otra carpeta y uv no apareceria ahi.
    ( cd -P "$XDG_DATA_HOME/.." 2>/dev/null && printf '%s/bin' "$(pwd -P)" ) || printf '%s' "$XDG_DATA_HOME/../bin"
  else printf '%s' "$HOME/.local/bin"
  fi
}

ensure_uv() {
  have uv && return 0
  # Puede que uv ya este en tu carpeta de usuario y solo falte en el PATH de esta terminal: se usa ese, sin descargar.
  for dir in "$(uv_bin_dir)" "$HOME/.local/bin" "$HOME/.cargo/bin"; do
    if [ -x "$dir/uv" ]; then
      note "$(msg uv_found "$dir")"
      PATH="$dir:$PATH"
      export PATH
      return 0
    fi
  done
  if have pipx; then
    step "$(msg uv_missing)"
  else
    step "$(msg tools_missing)"
  fi
  note "$(msg uv_about)"
  if dry; then
    note "$(msg dry_download "$UV_INSTALL_URL")"
    return 0
  fi
  # Primero se descarga completo y se comprueba; solo despues se ejecuta. Una descarga fallida no ejecuta nada.
  no_download="$(msg no_download "$UV_INSTALL_URL")"
  if have curl; then
    uv_script="$(curl -LsSf "$UV_INSTALL_URL")" || die "$no_download"
  elif have wget; then
    uv_script="$(wget -qO- "$UV_INSTALL_URL")" || die "$no_download"
  else
    die "$(msg need_downloader)"
  fi
  [ -n "$uv_script" ] || die "$no_download"
  printf '%s\n' "$uv_script" | sh || die "$(msg uv_installer_failed)"
  PATH="$(uv_bin_dir):$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  export PATH
  have uv || die "$(msg uv_not_found "$(uv_bin_dir)")"
  UV_BOOTSTRAPPED="si"
}

# Pone al dia lo instalado con pipx. Si `upgrade` falla (entorno roto, pipx antiguo), lo reinstala.
pipx_refresh() {
  run pipx upgrade "$PACKAGE" && return 0
  warn "$(msg pipx_upgrade_failed "$PACKAGE")"
  run pipx reinstall "$PACKAGE"
}

install_with_pipx() {
  target="$(spec)"
  old_pipx="$(msg old_pipx)"
  if pinned; then
    step "$(msg installing "$target" pipx)"
    run pipx install --force "$target" || die "$(msg install_failed pipx "$target")"
  elif pipx_has; then
    step "$(msg already_installed pipx)"
    pipx_refresh || die "$(msg pipx_update_failed "$PACKAGE") $old_pipx"
  else
    step "$(msg installing "$PACKAGE" pipx)"
    run pipx install "$PACKAGE" || die "$(msg install_failed pipx "$PACKAGE") $old_pipx"
    # Si ya estaba instalado y pipx no lo listo (pipx 1.0, entorno roto), `install` no hace nada y sale bien.
    # Esto lo pone al dia de todos modos; recien instalado, no cambia nada.
    pipx_refresh || die "$(msg pipx_update_failed "$PACKAGE") $old_pipx"
  fi
}

install_with_uv() {
  ensure_uv
  target="$(spec)"
  if pinned; then
    step "$(msg installing "$target" uv)"
    run uv tool install --force "$target" || die "$(msg install_failed uv "$target")"
  else
    if uv_has; then
      step "$(msg already_installed uv)"
    else
      step "$(msg installing "$PACKAGE" uv)"
    fi
    # El mismo comando instala, actualiza y suelta una version que se habia fijado antes (`uv tool upgrade` la respetaria).
    run uv tool install --upgrade "$PACKAGE" || die "$(msg uv_failed "$PACKAGE")"
  fi
}

# Busca el ejecutable que la herramienta acaba de instalar, en la carpeta de esa herramienta. No se usa el primer
# `encorelab` del PATH: puede ser uno viejo de otro entorno (un venv activo, pip --user, conda).
find_encorelab() {
  ENCORELAB_BIN=""
  for dir in \
    "$( [ "$TOOL" = "pipx" ] && pipx environment --value PIPX_BIN_DIR 2>/dev/null )" \
    "$( [ "$TOOL" = "pipx" ] && printf '%s' "${PIPX_BIN_DIR:-}" )" \
    "$( [ "$TOOL" = "uv" ] && uv tool dir --bin 2>/dev/null )" \
    "$( [ "$TOOL" = "uv" ] && uv_bin_dir )" \
    "$HOME/.local/bin"; do
    if [ -n "$dir" ] && [ -x "$dir/encorelab" ]; then
      ENCORELAB_BIN="$dir/encorelab"
      return 0
    fi
  done
  # Ultimo recurso: una carpeta que no conozco pero que ya esta en el PATH.
  if have encorelab; then
    ENCORELAB_BIN="$(command -v encorelab)"
    return 0
  fi
  return 1
}

same_dir() {
  dir_a="$(cd "$1" 2>/dev/null && pwd -P)" || return 1
  dir_b="$(cd "$2" 2>/dev/null && pwd -P)" || return 1
  [ "$dir_a" = "$dir_b" ]
}

# Decide, contra el PATH con el que empezaste (no el que este instalador amplio para trabajar), si tu terminal
# encuentra el comando, y si antes hay otro `encorelab` distinto. Deja en CMD como nombrarlo en los consejos.
check_path() {
  ON_PATH="no"
  OTHER_BIN=""
  bin_dir="${ENCORELAB_BIN%/*}"
  case ":$ORIG_PATH:" in
    *":$bin_dir:"*|*":$bin_dir/:"*) ON_PATH="si" ;;
  esac
  first="$(PATH="$ORIG_PATH"; command -v encorelab 2>/dev/null)" || first=""
  if [ -n "$first" ]; then
    if same_dir "${first%/*}" "$bin_dir" || [ "$first" -ef "$ENCORELAB_BIN" ] 2>/dev/null; then
      ON_PATH="si"
    else
      OTHER_BIN="$first"
    fi
  fi
  if [ "$ON_PATH" = "si" ] && [ -z "$OTHER_BIN" ]; then
    CMD="encorelab"
  else
    case "$ENCORELAB_BIN" in
      *" "*) CMD="\"$ENCORELAB_BIN\"" ;;
      *)     CMD="$ENCORELAB_BIN" ;;
    esac
  fi
}

# La version de encorelab que la herramienta dice haber instalado (vacio si no lo dice).
tool_version() {
  if [ "$TOOL" = "pipx" ]; then
    tool_line="$(pipx list --short 2>/dev/null | grep "^${PACKAGE} ")" || tool_line=""
  else
    tool_line="$(uv tool list 2>/dev/null | grep "^${PACKAGE} ")" || tool_line=""
  fi
  tool_line="${tool_line#"$PACKAGE" }"
  tool_line="${tool_line%% *}"
  printf '%s' "${tool_line#v}"
}

# `encorelab setup` existe desde la 1.5. Si lo instalado no lo tiene, se dice la causa real en vez de fallar a ciegas.
require_setup() {
  "$ENCORELAB_BIN" setup --help >/dev/null 2>&1 && return 0
  if [ -z "$VERSION_LINE" ]; then
    die "$(msg no_answer "$ENCORELAB_BIN")"
  fi
  if pinned; then
    die "$(msg no_setup_pinned "$VERSION_LINE" "$ENCORELAB_BIN")"
  fi
  # Un encorelab viejo que la herramienta no instalo (por ejemplo, de un pip install --user) puede tapar al nuevo.
  installed="$(tool_version)"
  if [ -n "$installed" ] && [ "$installed" != "${VERSION_LINE##* }" ]; then
    die "$(msg shadowed "$bin_dir" "$VERSION_LINE" "$TOOL" "$installed" "$ENCORELAB_BIN")"
  fi
  die "$(msg too_old "$VERSION_LINE" "$ENCORELAB_BIN")"
}

fix_path() {
  [ "$ON_PATH" = "si" ] && return 0
  step "$(msg path_step)"
  if [ "$TOOL" = "pipx" ]; then
    # pipx mira su proceso padre para saber cual es tu shell. Con el instalador por tuberia ese padre seria un `sh`
    # a secas y pipx solo tocaria ~/.profile, que zsh no lee. Con este envoltorio (que no termina en pipx) el
    # padre ya no es un nombre de shell y pipx usa la variable SHELL, que si es la tuya.
    sh -c 'pipx ensurepath >/dev/null 2>&1; exit $?' || warn "$(msg pipx_path_failed)"
  else
    # uv sale con error cuando los archivos de tu shell ya tenian la carpeta: en ese caso no hay nada que arreglar.
    uv tool update-shell >/dev/null 2>&1 || note "$(msg uv_path_unchanged)"
  fi
  NEED_NEW_TERMINAL="si"
}

# La linea exacta para agregar la carpeta a mano, por si en la terminal nueva el comando sigue sin aparecer.
manual_path_hint() {
  case "${SHELL:-}" in
    */fish)
      note "$(msg path_fish "$1")"
      return 0 ;;
    */zsh)  profile="~/.zshrc" ;;
    */bash) if [ "$SYSTEM" = "macOS" ]; then profile="~/.bash_profile"; else profile="~/.bashrc"; fi ;;
    *)      profile="~/.profile" ;;
  esac
  note "$(msg path_profile "$profile")"
  note "  export PATH=\"$1:\$PATH\""
}

main() {
  ORIG_PATH="${PATH:-}"      # el PATH con el que empezaste: contra este se decide si hace falta una terminal nueva
  NEED_NEW_TERMINAL="no"
  UV_BOOTSTRAPPED="no"
  SETUP_RC=0
  choose_language "$@"       # antes de cualquier mensaje: la pregunta de idioma es lo primero que sale
  check_system
  say ""
  say "$(msg header "$SYSTEM")"
  [ "$SAVED_LANGUAGE" = "si" ] && note "$(msg saved_language)"
  say ""
  choose_tool
  case "$TOOL" in
    pipx) install_with_pipx ;;
    uv)   install_with_uv ;;
  esac

  if dry; then
    note "$(msg dry_run "encorelab setup")"
    say ""
    say "$(msg dry_done)"
    return 0
  fi

  find_encorelab || die "$(msg command_not_found)"
  check_path
  VERSION_LINE="$("$ENCORELAB_BIN" --version 2>/dev/null)" || VERSION_LINE=""
  note "$(msg installed_at "${VERSION_LINE:-encorelab}" "$ENCORELAB_BIN")"
  if [ -n "$OTHER_BIN" ]; then
    warn "$(msg other_first "$OTHER_BIN" "$("$OTHER_BIN" --version 2>/dev/null || msg no_version)")"
    warn "$(msg other_fix "$bin_dir")"
  fi

  if ! flag "${ENCORELAB_NO_SETUP:-}"; then
    require_setup
    step "$(msg setup_step)"
    # Si setup no pudo dejar todo (por ejemplo, conservo un comando que tu editaste), el paquete igual quedo
    # instalado: se termina de ajustar el PATH y recien al final se avisa, con codigo de error.
    "$ENCORELAB_BIN" setup || SETUP_RC=$?
  fi

  fix_path
  # El instalador de uv solo cambia los archivos de tu shell: esta terminal sigue con el PATH de antes.
  [ "$UV_BOOTSTRAPPED" = "si" ] && NEED_NEW_TERMINAL="si"

  say ""
  if [ "$SETUP_RC" -eq 0 ]; then
    say "${C_OK}$(msg ready)${C_OFF}"
  else
    warn "$(msg setup_incomplete)"
  fi
  if [ "$NEED_NEW_TERMINAL" = "si" ]; then
    say "$(msg new_terminal)"
    [ "$ON_PATH" = "si" ] || manual_path_hint "$bin_dir"
  fi
  if [ "$SETUP_RC" -ne 0 ]; then
    say "$(msg when_fixed "$CMD")"
    say "$(msg check "$CMD")"
    return 1
  fi
  if flag "${ENCORELAB_NO_SETUP:-}"; then
    say "$(msg one_step_left "$CMD")"
  else
    say "$(msg next)"
    say "$(msg closing)"
  fi
  if [ "$CMD" = "encorelab" ]; then
    say "$(msg check_anytime)"
  elif [ -z "$OTHER_BIN" ]; then
    say "$(msg check_new_terminal "$CMD")"
  else
    say "$(msg check "$CMD")"
  fi
}

main "$@" || exit 1
