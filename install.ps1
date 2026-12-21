# EncoreLab - instalador para Windows (PowerShell 5.1 o superior).
#
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
#
# Que hace, en orden:
#   1. Instala el paquete `encorelab` como herramienta aislada, con pipx si lo tienes o con uv si no.
#      Si no hay ninguno de los dos, instala uv en tu carpeta de usuario (uv trae su propio Python).
#   2. Corre `encorelab setup`: deja /encorelab, /encoreauto y /encorenew disponibles en todos tus proyectos.
# No pide permisos de administrador ni escribe fuera de tu carpeta de usuario. Se puede correr las veces que
# quieras: actualiza.
#
# Opciones (variables de entorno):
#   $env:ENCORELAB_VERSION = "1.5.0"     instalar esa version exacta (por defecto, la ultima)
#   $env:ENCORELAB_INSTALLER = "pipx"    elegir la herramienta: pipx o uv
#   $env:ENCORELAB_SOURCE = "<ruta>"     instalar desde un wheel o carpeta local (para pruebas)
#   $env:ENCORELAB_NO_SETUP = "1"        solo instalar el paquete, sin `encorelab setup`
#   $env:ENCORELAB_DRY_RUN = "1"         mostrar lo que haria, sin cambiar nada
#
# Este archivo solo usa caracteres ASCII a proposito: PowerShell 5.1 lee los .ps1 sin BOM con la pagina de
# codigos del sistema y las tildes saldrian rotas. Todo vive dentro de una funcion que se llama en la ultima
# linea: una descarga cortada no ejecuta nada.

function Install-EncoreLab {
    $ErrorActionPreference = "Continue"   # los fallos se detectan por codigo de salida y se lanzan con throw
    $package = "encorelab"
    $uvInstallUrl = "https://astral.sh/uv/install.ps1"
    $dry = [bool]$env:ENCORELAB_DRY_RUN

    function Say([string]$text) { Write-Host $text }
    function Step([string]$text) { Write-Host "==> $text" -ForegroundColor Green }
    function Note([string]$text) { Write-Host "    $text" -ForegroundColor DarkGray }
    function Warn([string]$text) { Write-Host "  ! $text" -ForegroundColor Yellow }
    function Have([string]$name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

    # Corre un programa externo y falla con un mensaje claro si devuelve error. Con ENCORELAB_DRY_RUN solo lo muestra.
    function Invoke-Tool([string]$failure, [string]$exe, [string[]]$arguments) {
        if ($dry) { Note "(simulacion) $exe $($arguments -join ' ')"; return }
        & $exe @arguments
        if ($LASTEXITCODE -ne 0) { throw $failure }
    }

    function Test-Installed([string]$tool) {
        if (-not (Have $tool)) { return $false }
        $lines = @()
        try {
            if ($tool -eq "pipx") { $lines = @(& pipx list --short 2>$null) } else { $lines = @(& uv tool list 2>$null) }
        } catch { return $false }
        foreach ($line in $lines) { if ("$line" -like "$package *") { return $true } }
        return $false
    }

    function Get-UserBin {
        if ($env:XDG_BIN_HOME) { return $env:XDG_BIN_HOME }
        return (Join-Path $env:USERPROFILE ".local\bin")
    }

    function Install-Uv {
        if (Have "uv") { return }
        Step "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin permisos de administrador)"
        Note "uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/"
        if ($dry) { Note "(simulacion) descargar $uvInstallUrl y ejecutarlo"; return }
        & powershell -NoProfile -ExecutionPolicy ByPass -Command "irm $uvInstallUrl | iex"
        if ($LASTEXITCODE -ne 0) {
            throw "No pude instalar uv. Instalalo a mano (https://docs.astral.sh/uv/) y vuelve a correr este instalador."
        }
        $env:Path = "$(Get-UserBin);$env:Path"
        if (-not (Have "uv")) {
            throw "uv se instalo pero no lo encuentro. Abre una terminal nueva y vuelve a correr este instalador."
        }
    }

    if ($env:OS -ne "Windows_NT") {
        Say "Este instalador es para Windows. En macOS y Linux corre:"
        Say "  curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh"
        throw "Sistema no compatible con install.ps1."
    }
    if ($PSVersionTable.PSVersion.Major -lt 5) {
        throw "Necesito PowerShell 5.1 o superior. Tienes $($PSVersionTable.PSVersion)."
    }

    Say ""
    Say "EncoreLab - instalador para Windows"
    Say ""

    $pinned = [bool]($env:ENCORELAB_SOURCE -or $env:ENCORELAB_VERSION)
    if ($env:ENCORELAB_SOURCE) { $target = $env:ENCORELAB_SOURCE }
    elseif ($env:ENCORELAB_VERSION) { $target = "$package==$($env:ENCORELAB_VERSION)" }
    else { $target = $package }

    # La herramienta: la que ya tiene EncoreLab instalado, si no pipx, si no uv, y si no hay ninguna se instala uv.
    $tool = $env:ENCORELAB_INSTALLER
    if ($tool) {
        if ($tool -ne "pipx" -and $tool -ne "uv") { throw "ENCORELAB_INSTALLER debe ser pipx o uv (recibi: $tool)." }
        if ($tool -eq "pipx" -and -not (Have "pipx")) { throw "Pediste ENCORELAB_INSTALLER=pipx pero no encuentro pipx." }
    }
    elseif (Test-Installed "pipx") { $tool = "pipx" }
    elseif (Test-Installed "uv") { $tool = "uv" }
    elseif (Have "pipx") { $tool = "pipx" }
    else { $tool = "uv" }

    if ($tool -eq "pipx") {
        if ($pinned) {
            Step "Instalando $target con pipx"
            Invoke-Tool "pipx no pudo instalar $target." "pipx" @("install", "--force", $target)
        }
        elseif (Test-Installed "pipx") {
            Step "EncoreLab ya estaba instalado con pipx: lo actualizo"
            Invoke-Tool "pipx no pudo actualizar $package." "pipx" @("upgrade", $package)
        }
        else {
            Step "Instalando $package con pipx"
            Invoke-Tool "pipx no pudo instalar $package." "pipx" @("install", $package)
        }
    }
    else {
        Install-Uv
        if ($pinned) {
            Step "Instalando $target con uv"
            Invoke-Tool "uv no pudo instalar $target." "uv" @("tool", "install", "--force", $target)
        }
        elseif (Test-Installed "uv") {
            Step "EncoreLab ya estaba instalado con uv: lo actualizo"
            Invoke-Tool "uv no pudo actualizar $package." "uv" @("tool", "upgrade", $package)
        }
        else {
            Step "Instalando $package con uv"
            Invoke-Tool "uv no pudo instalar $package." "uv" @("tool", "install", $package)
        }
    }

    if ($dry) {
        Note "(simulacion) encorelab setup"
        Say ""
        Say "Simulacion terminada: no se cambio nada."
        return
    }

    # El ejecutable recien instalado puede no estar todavia en el PATH de esta terminal.
    $exe = $null
    $onPath = $false
    $found = Get-Command "encorelab" -ErrorAction SilentlyContinue
    if ($found) { $exe = $found.Source; $onPath = $true }
    else {
        $dirs = @()
        try {
            if ($tool -eq "pipx") { $dirs += "$(& pipx environment --value PIPX_BIN_DIR 2>$null)" }
            else { $dirs += "$(& uv tool dir --bin 2>$null)" }
        } catch { }
        $dirs += (Get-UserBin)
        foreach ($dir in $dirs) {
            if ($dir -and (Test-Path (Join-Path $dir "encorelab.exe"))) { $exe = (Join-Path $dir "encorelab.exe"); break }
        }
    }
    if (-not $exe) {
        throw "Instale el paquete pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup"
    }
    Note "$(& $exe --version) en $exe"

    if (-not $env:ENCORELAB_NO_SETUP) {
        Step "Dejando /encorelab disponible en todos tus proyectos"
        & $exe setup
        if ($LASTEXITCODE -ne 0) { throw "encorelab setup fallo. Corre: encorelab doctor" }
    }

    $newTerminal = $false
    if (-not $onPath) {
        Step "Agregando la carpeta de EncoreLab al PATH de tu usuario"
        try {
            if ($tool -eq "pipx") { & pipx ensurepath | Out-Null } else { & uv tool update-shell | Out-Null }
        } catch { Warn "No pude ajustar el PATH. Corre: $tool $(if ($tool -eq 'pipx') { 'ensurepath' } else { 'tool update-shell' })" }
        $newTerminal = $true
    }

    Say ""
    Write-Host "Listo." -ForegroundColor Green
    if ($newTerminal) { Say "Abre una terminal nueva para que el comando encorelab quede disponible." }
    Say "Despues entra a la carpeta de tu proyecto, abre tu asistente (claude o codex) y escribe /encorelab."
    Say "Para revisar la instalacion cuando quieras: encorelab doctor"
}

Install-EncoreLab
