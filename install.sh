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
#   ENCORELAB_SOURCE=<ruta>      instalar desde un wheel o carpeta local (para pruebas)
#   ENCORELAB_NO_SETUP=1         solo instalar el paquete, sin `encorelab setup`
#   ENCORELAB_DRY_RUN=1          mostrar lo que haria, sin cambiar nada
#   ENCORELAB_ALLOW_ROOT=1       instalar para root aunque vengas de otro usuario (sin esto, te pide repetir sin sudo)
# Las tres ultimas son de encendido: vacia, 0, false y no significan apagado.
#
# Todo vive dentro de funciones y la ultima linea las llama: una descarga cortada no ejecuta nada.

set -u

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

# Corre un comando, o solo lo muestra con ENCORELAB_DRY_RUN=1.
run() {
  if dry; then
    note "(simulacion) $*"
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
      say "Este instalador es para macOS y Linux. En Windows abre PowerShell y corre:"
      say '  powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"'
      exit 1 ;;
    *) SYSTEM="$os"; warn "Sistema no probado ($os). Sigo con el camino de Linux." ;;
  esac
  if [ "$(id -u 2>/dev/null || echo 1)" = "0" ] && ! flag "${ENCORELAB_ALLOW_ROOT:-}"; then
    if from_other_user; then
      die "Repite el comando sin sudo: EncoreLab se instala en tu carpeta de usuario, no en la de root. Si de verdad lo quieres para root, agrega ENCORELAB_ALLOW_ROOT=1."
    fi
    warn "Estas trabajando como root (por ejemplo, en un contenedor): EncoreLab queda instalado para root, en $HOME."
  fi
}

pipx_has() { have pipx && pipx list --short 2>/dev/null | grep -q "^${PACKAGE} "; }
uv_has()   { have uv && uv tool list 2>/dev/null | grep -q "^${PACKAGE} "; }

# Elige la herramienta: la que ya tiene EncoreLab instalado, si no pipx, si no uv, y si no hay ninguna instala uv.
choose_tool() {
  TOOL="${ENCORELAB_INSTALLER:-}"
  case "$TOOL" in
    "") ;;
    pipx|uv) have "$TOOL" || [ "$TOOL" = "uv" ] || die "Pediste ENCORELAB_INSTALLER=pipx pero no encuentro pipx." ; return 0 ;;
    *) die "ENCORELAB_INSTALLER debe ser pipx o uv (recibi: $TOOL)." ;;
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
      note "Uso el uv que ya tienes en $dir (todavia no esta en el PATH de esta terminal)"
      PATH="$dir:$PATH"
      export PATH
      return 0
    fi
  done
  if have pipx; then
    step "No encuentro uv: lo instalo en tu carpeta de usuario (sin sudo)"
  else
    step "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin sudo)"
  fi
  note "uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/"
  if dry; then
    note "(simulacion) descargar $UV_INSTALL_URL y ejecutarlo con sh"
    return 0
  fi
  # Primero se descarga completo y se comprueba; solo despues se ejecuta. Una descarga fallida no ejecuta nada.
  no_download="No pude descargar el instalador de uv ($UV_INSTALL_URL). Revisa tu conexion o el proxy, o instala pipx o uv a mano, y vuelve a correr este instalador."
  if have curl; then
    uv_script="$(curl -LsSf "$UV_INSTALL_URL")" || die "$no_download"
  elif have wget; then
    uv_script="$(wget -qO- "$UV_INSTALL_URL")" || die "$no_download"
  else
    die "Necesito curl o wget para descargar uv. Instala uno de los dos, o instala pipx, y vuelve a correr este instalador."
  fi
  [ -n "$uv_script" ] || die "$no_download"
  printf '%s\n' "$uv_script" | sh || die "El instalador de uv fallo. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador."
  PATH="$(uv_bin_dir):$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  export PATH
  have uv || die "El instalador de uv termino pero no encuentro uv en $(uv_bin_dir). Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador."
  UV_BOOTSTRAPPED="si"
}

# Pone al dia lo instalado con pipx. Si `upgrade` falla (entorno roto, pipx antiguo), lo reinstala.
pipx_refresh() {
  run pipx upgrade "$PACKAGE" && return 0
  warn "pipx upgrade fallo: reinstalo $PACKAGE."
  run pipx reinstall "$PACKAGE"
}

install_with_pipx() {
  target="$(spec)"
  old_pipx="Si pipx es muy antiguo, prueba con ENCORELAB_INSTALLER=uv."
  if pinned; then
    step "Instalando $target con pipx"
    run pipx install --force "$target" || die "pipx no pudo instalar $target."
  elif pipx_has; then
    step "EncoreLab ya estaba instalado con pipx: lo actualizo"
    pipx_refresh || die "pipx no pudo actualizar $PACKAGE. $old_pipx"
  else
    step "Instalando $PACKAGE con pipx"
    run pipx install "$PACKAGE" || die "pipx no pudo instalar $PACKAGE. $old_pipx"
    # Si ya estaba instalado y pipx no lo listo (pipx 1.0, entorno roto), `install` no hace nada y sale bien.
    # Esto lo pone al dia de todos modos; recien instalado, no cambia nada.
    pipx_refresh || die "pipx no pudo actualizar $PACKAGE. $old_pipx"
  fi
}

install_with_uv() {
  ensure_uv
  target="$(spec)"
  if pinned; then
    step "Instalando $target con uv"
    run uv tool install --force "$target" || die "uv no pudo instalar $target."
  else
    if uv_has; then
      step "EncoreLab ya estaba instalado con uv: lo actualizo"
    else
      step "Instalando $PACKAGE con uv"
    fi
    # El mismo comando instala, actualiza y suelta una version que se habia fijado antes (`uv tool upgrade` la respetaria).
    run uv tool install --upgrade "$PACKAGE" || die "uv no pudo instalar ni actualizar $PACKAGE."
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
    die "El comando recien instalado no responde: $ENCORELAB_BIN. Repite el instalador con la otra herramienta (ENCORELAB_INSTALLER=uv o ENCORELAB_INSTALLER=pipx)."
  fi
  if pinned; then
    die "Quedo instalado $VERSION_LINE ($ENCORELAB_BIN), que no tiene el comando setup: este instalador necesita la 1.5 o superior. Elige una version 1.5 o superior, o agrega ENCORELAB_NO_SETUP=1 si solo quieres el paquete."
  fi
  # Un encorelab viejo que la herramienta no instalo (por ejemplo, de un pip install --user) puede tapar al nuevo.
  installed="$(tool_version)"
  if [ -n "$installed" ] && [ "$installed" != "${VERSION_LINE##* }" ]; then
    die "En $bin_dir hay un $VERSION_LINE que no instalo $TOOL y tapa al nuevo ($installed). Quitalo (pip uninstall encorelab, o borra $ENCORELAB_BIN) y repite el instalador."
  fi
  die "Quedo instalado $VERSION_LINE ($ENCORELAB_BIN) y este instalador necesita la 1.5 o superior. Puede que PyPI todavia este entregando la version anterior: vuelve a intentarlo mas tarde, o fija la version con ENCORELAB_VERSION=1.5.1."
}

fix_path() {
  [ "$ON_PATH" = "si" ] && return 0
  step "Agregando la carpeta de EncoreLab al PATH de tu terminal"
  if [ "$TOOL" = "pipx" ]; then
    # pipx mira su proceso padre para saber cual es tu shell. Con el instalador por tuberia ese padre seria un `sh`
    # a secas y pipx solo tocaria ~/.profile, que zsh no lee. Con este envoltorio (que no termina en pipx) el
    # padre ya no es un nombre de shell y pipx usa la variable SHELL, que si es la tuya.
    sh -c 'pipx ensurepath >/dev/null 2>&1; exit $?' || warn "pipx no pudo ajustar el PATH (pipx ensurepath fallo)."
  else
    # uv sale con error cuando los archivos de tu shell ya tenian la carpeta: en ese caso no hay nada que arreglar.
    uv tool update-shell >/dev/null 2>&1 || note "uv no cambio los archivos de tu shell: si ya estaban configurados, basta con la terminal nueva."
  fi
  NEED_NEW_TERMINAL="si"
}

# La linea exacta para agregar la carpeta a mano, por si en la terminal nueva el comando sigue sin aparecer.
manual_path_hint() {
  case "${SHELL:-}" in
    */fish)
      note "Si en la terminal nueva sigue sin aparecer, corre: fish_add_path \"$1\""
      return 0 ;;
    */zsh)  profile="~/.zshrc" ;;
    */bash) if [ "$SYSTEM" = "macOS" ]; then profile="~/.bash_profile"; else profile="~/.bashrc"; fi ;;
    *)      profile="~/.profile" ;;
  esac
  note "Si en la terminal nueva sigue sin aparecer, agrega esta linea al final de $profile:"
  note "  export PATH=\"$1:\$PATH\""
}

main() {
  ORIG_PATH="${PATH:-}"      # el PATH con el que empezaste: contra este se decide si hace falta una terminal nueva
  NEED_NEW_TERMINAL="no"
  UV_BOOTSTRAPPED="no"
  SETUP_RC=0
  check_system
  say ""
  say "EncoreLab - instalador para $SYSTEM"
  say ""
  choose_tool
  case "$TOOL" in
    pipx) install_with_pipx ;;
    uv)   install_with_uv ;;
  esac

  if dry; then
    note "(simulacion) encorelab setup"
    say ""
    say "Simulacion terminada: no se cambio nada."
    return 0
  fi

  find_encorelab || die "El paquete quedo instalado, pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup"
  check_path
  VERSION_LINE="$("$ENCORELAB_BIN" --version 2>/dev/null)" || VERSION_LINE=""
  note "${VERSION_LINE:-encorelab} en $ENCORELAB_BIN"
  if [ -n "$OTHER_BIN" ]; then
    warn "Hay otro encorelab antes en tu PATH: $OTHER_BIN ($("$OTHER_BIN" --version 2>/dev/null || echo "no dice su version"))."
    warn "Tu terminal y tu asistente usarian ese y no el que acabo de instalar. Quitalo (por ejemplo con pip uninstall encorelab en ese entorno) o pon $bin_dir antes en tu PATH."
  fi

  if ! flag "${ENCORELAB_NO_SETUP:-}"; then
    require_setup
    step "Dejando /encorelab disponible en todos tus proyectos"
    # Si setup no pudo dejar todo (por ejemplo, conservo un comando que tu editaste), el paquete igual quedo
    # instalado: se termina de ajustar el PATH y recien al final se avisa, con codigo de error.
    "$ENCORELAB_BIN" setup || SETUP_RC=$?
  fi

  fix_path
  # El instalador de uv solo cambia los archivos de tu shell: esta terminal sigue con el PATH de antes.
  [ "$UV_BOOTSTRAPPED" = "si" ] && NEED_NEW_TERMINAL="si"

  say ""
  if [ "$SETUP_RC" -eq 0 ]; then
    say "${C_OK}Listo.${C_OFF}"
  else
    warn "El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar: lee lo que dijo arriba."
  fi
  if [ "$NEED_NEW_TERMINAL" = "si" ]; then
    say "Abre una terminal nueva para que el comando encorelab quede disponible."
    [ "$ON_PATH" = "si" ] || manual_path_hint "$bin_dir"
  fi
  if [ "$SETUP_RC" -ne 0 ]; then
    say "Cuando lo resuelvas, corre: $CMD setup (para reemplazar lo que ya existia, guardando una copia: $CMD setup --force)"
    say "Para revisar la instalacion: $CMD doctor"
    return 1
  fi
  if flag "${ENCORELAB_NO_SETUP:-}"; then
    say "Falta un paso: corre $CMD setup para que /encorelab aparezca en tu asistente."
  else
    say "Despues entra a la carpeta de tu proyecto y abre tu asistente."
    say 'En Claude Code y Gemini CLI escribe /encorelab; en Codex, $encorelab.'
  fi
  if [ "$CMD" = "encorelab" ]; then
    say "Para revisar la instalacion cuando quieras: encorelab doctor"
  elif [ -z "$OTHER_BIN" ]; then
    say "Para revisar la instalacion, en la terminal nueva: encorelab doctor (en esta: $CMD doctor)"
  else
    say "Para revisar la instalacion: $CMD doctor"
  fi
}

main "$@" || exit 1
