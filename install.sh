#!/bin/sh
# EncoreLab - instalador para macOS y Linux.
#
#   curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
#
# Que hace, en orden:
#   1. Instala el paquete `encorelab` como herramienta aislada, con pipx si lo tienes o con uv si no.
#      Si no hay ninguno de los dos, instala uv en tu carpeta de usuario (uv trae su propio Python).
#   2. Corre `encorelab setup`: deja /encorelab, /encoreauto y /encorenew disponibles en todos tus proyectos.
# Nunca usa sudo ni escribe fuera de tu carpeta de usuario. Se puede correr las veces que quieras: actualiza.
#
# Opciones (variables de entorno):
#   ENCORELAB_VERSION=1.5.0     instalar esa version exacta (por defecto, la ultima)
#   ENCORELAB_INSTALLER=pipx|uv  elegir la herramienta
#   ENCORELAB_SOURCE=<ruta>      instalar desde un wheel o carpeta local (para pruebas)
#   ENCORELAB_NO_SETUP=1         solo instalar el paquete, sin `encorelab setup`
#   ENCORELAB_DRY_RUN=1          mostrar lo que haria, sin cambiar nada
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

dry() { [ -n "${ENCORELAB_DRY_RUN:-}" ]; }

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
  if [ "$(id -u 2>/dev/null || echo 1)" = "0" ] && [ -z "${ENCORELAB_ALLOW_ROOT:-}" ]; then
    die "No lo corras como root ni con sudo: EncoreLab se instala en tu carpeta de usuario."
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
  elif [ -n "${XDG_DATA_HOME:-}" ]; then printf '%s' "$XDG_DATA_HOME/../bin"
  else printf '%s' "$HOME/.local/bin"
  fi
}

ensure_uv() {
  have uv && return 0
  step "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin sudo)"
  note "uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/"
  if dry; then
    note "(simulacion) descargar $UV_INSTALL_URL y ejecutarlo con sh"
    return 0
  fi
  if have curl; then
    curl -LsSf "$UV_INSTALL_URL" | sh || die "No pude instalar uv. Instalalo a mano (https://docs.astral.sh/uv/) y vuelve a correr este instalador."
  elif have wget; then
    wget -qO- "$UV_INSTALL_URL" | sh || die "No pude instalar uv. Instalalo a mano (https://docs.astral.sh/uv/) y vuelve a correr este instalador."
  else
    die "Necesito curl o wget para descargar uv. Instala uno de los dos, o instala pipx, y vuelve a correr este instalador."
  fi
  PATH="$(uv_bin_dir):$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  export PATH
  have uv || die "uv se instalo pero no lo encuentro. Abre una terminal nueva y vuelve a correr este instalador."
}

install_with_pipx() {
  target="$(spec)"
  if pinned; then
    step "Instalando $target con pipx"
    run pipx install --force "$target" || die "pipx no pudo instalar $target."
  elif pipx_has; then
    step "EncoreLab ya estaba instalado con pipx: lo actualizo"
    run pipx upgrade "$PACKAGE" || die "pipx no pudo actualizar $PACKAGE."
  else
    step "Instalando $PACKAGE con pipx"
    run pipx install "$PACKAGE" || die "pipx no pudo instalar $PACKAGE. Si pipx es muy antiguo, prueba con ENCORELAB_INSTALLER=uv."
  fi
}

install_with_uv() {
  ensure_uv
  target="$(spec)"
  if pinned; then
    step "Instalando $target con uv"
    run uv tool install --force "$target" || die "uv no pudo instalar $target."
  elif uv_has; then
    step "EncoreLab ya estaba instalado con uv: lo actualizo"
    run uv tool upgrade "$PACKAGE" || die "uv no pudo actualizar $PACKAGE."
  else
    step "Instalando $PACKAGE con uv"
    run uv tool install "$PACKAGE" || die "uv no pudo instalar $PACKAGE."
  fi
}

# Busca el ejecutable recien instalado aunque su carpeta todavia no este en el PATH de esta terminal.
find_encorelab() {
  ENCORELAB_BIN=""
  ON_PATH="no"
  if have encorelab; then
    ENCORELAB_BIN="$(command -v encorelab)"
    ON_PATH="si"
    return 0
  fi
  for dir in \
    "$( [ "$TOOL" = "pipx" ] && pipx environment --value PIPX_BIN_DIR 2>/dev/null )" \
    "$( [ "$TOOL" = "uv" ] && uv tool dir --bin 2>/dev/null )" \
    "$(uv_bin_dir)" "$HOME/.local/bin"; do
    if [ -n "$dir" ] && [ -x "$dir/encorelab" ]; then
      ENCORELAB_BIN="$dir/encorelab"
      return 0
    fi
  done
  return 1
}

fix_path() {
  [ "$ON_PATH" = "si" ] && return 0
  step "Agregando la carpeta de EncoreLab al PATH de tu terminal"
  if [ "$TOOL" = "pipx" ]; then
    run pipx ensurepath >/dev/null 2>&1 || warn "No pude ajustar el PATH. Corre: pipx ensurepath"
  else
    run uv tool update-shell >/dev/null 2>&1 || warn "No pude ajustar el PATH. Corre: uv tool update-shell"
  fi
  NEED_NEW_TERMINAL="si"
}

main() {
  NEED_NEW_TERMINAL="no"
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

  find_encorelab || die "Instale el paquete pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup"
  note "$("$ENCORELAB_BIN" --version 2>/dev/null || echo encorelab) en $ENCORELAB_BIN"

  if [ -z "${ENCORELAB_NO_SETUP:-}" ]; then
    step "Dejando /encorelab disponible en todos tus proyectos"
    "$ENCORELAB_BIN" setup || die "encorelab setup fallo. Corre: encorelab doctor"
  fi

  fix_path

  say ""
  say "${C_OK}Listo.${C_OFF}"
  if [ "$NEED_NEW_TERMINAL" = "si" ]; then
    say "Abre una terminal nueva para que el comando encorelab quede disponible."
  fi
  say "Despues entra a la carpeta de tu proyecto, abre tu asistente (claude o codex) y escribe /encorelab."
  say "Para revisar la instalacion cuando quieras: encorelab doctor"
}

main "$@" || exit 1
