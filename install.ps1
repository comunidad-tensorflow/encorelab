# EncoreLab - instalador para Windows (PowerShell 5.1 o superior).
#
#   powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
#
# Que hace, en orden:
#   1. Instala el paquete `encorelab` como herramienta aislada, con pipx si lo tienes o con uv si no.
#      Si no hay ninguno de los dos, instala uv en tu carpeta de usuario (uv trae su propio Python).
#   2. Corre `encorelab setup`: deja /encorelab, /encoreauto y /encoreidea disponibles en todos tus proyectos.
# No pide permisos de administrador ni escribe fuera de tu carpeta de usuario. Se puede correr las veces que
# quieras: actualiza.
#
# Opciones (variables de entorno):
#   $env:ENCORELAB_VERSION = "1.5.1"     instalar esa version exacta (por defecto, la ultima)
#   $env:ENCORELAB_INSTALLER = "pipx"    elegir la herramienta: pipx o uv
#   $env:ENCORELAB_SOURCE = "<ruta>"     instalar desde un wheel o carpeta local (para pruebas)
#   $env:ENCORELAB_NO_SETUP = "1"        solo instalar el paquete, sin `encorelab setup`
#   $env:ENCORELAB_DRY_RUN = "1"         mostrar lo que haria, sin cambiar nada
# Las dos ultimas son de encendido: vacia, 0, false y no significan apagado.
#
# Este archivo solo usa caracteres ASCII a proposito: PowerShell 5.1 lee los .ps1 sin BOM con la pagina de
# codigos del sistema y las tildes saldrian rotas. Todo vive dentro de una funcion que se llama en la ultima
# linea: una descarga cortada no ejecuta nada.

function Install-EncoreLab {
    $ErrorActionPreference = "Continue"   # los fallos se detectan por codigo de salida y se lanzan con throw
    $pathAtStart = "$env:Path"            # el PATH con el que empezaste: contra este se decide si hace falta una terminal nueva
    $package = "encorelab"
    $uvInstallUrl = "https://astral.sh/uv/install.ps1"
    $state = @{ UvBootstrapped = $false }

    function Say([string]$text) { Write-Host $text }
    function Step([string]$text) { Write-Host "==> $text" -ForegroundColor Green }
    function Note([string]$text) { Write-Host "    $text" -ForegroundColor DarkGray }
    function Warn([string]$text) { Write-Host "  ! $text" -ForegroundColor Yellow }
    function Have([string]$name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

    # Variable de encendido: vacia, 0, false y no significan apagado. Cualquier otro valor la enciende.
    function Test-Flag([string]$value) {
        $text = "$value".Trim()
        if (-not $text) { return $false }
        return (@("0", "false", "no") -notcontains $text)
    }
    $dry = Test-Flag $env:ENCORELAB_DRY_RUN
    $noSetup = Test-Flag $env:ENCORELAB_NO_SETUP

    # Corre un programa externo y falla con un mensaje claro si devuelve error o no se puede lanzar.
    # Con ENCORELAB_DRY_RUN solo lo muestra.
    function Invoke-Tool([string]$failure, [string]$exe, [string[]]$arguments) {
        if ($dry) { Note "(simulacion) $exe $($arguments -join ' ')"; return }
        $global:LASTEXITCODE = 0
        try { & $exe @arguments } catch { throw "$failure $($_.Exception.Message)" }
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
        if ($env:XDG_DATA_HOME) { return "$($env:XDG_DATA_HOME)\..\bin" }
        return (Join-Path $env:USERPROFILE ".local\bin")
    }

    function Install-Uv {
        if (Have "uv") { return }
        # Puede que uv ya este en tu carpeta de usuario y solo falte en el PATH de esta terminal: se usa ese, sin descargar.
        foreach ($dir in @((Get-UserBin), (Join-Path $env:USERPROFILE ".local\bin"))) {
            if ([System.IO.File]::Exists("$dir\uv.exe")) {
                Note "Uso el uv que ya tienes en $dir (todavia no esta en el PATH de esta terminal)"
                $env:Path = "$dir;$env:Path"
                return
            }
        }
        if (Have "pipx") { Step "No encuentro uv: lo instalo en tu carpeta de usuario (sin permisos de administrador)" }
        else { Step "No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin permisos de administrador)" }
        Note "uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/"
        if ($dry) { Note "(simulacion) descargar $uvInstallUrl y ejecutarlo"; return }
        # En un proceso aparte, porque el instalador de uv puede terminar con exit. Primero se descarga completo:
        # si la descarga falla o llega vacia, ese proceso sale con 3 y no se ejecuta nada.
        $bootstrap = 'try { $s = irm ''' + $uvInstallUrl + ''' } catch { Write-Host $_.Exception.Message; exit 3 }; if (-not $s) { exit 3 }; iex $s'
        $global:LASTEXITCODE = 0
        & powershell -NoProfile -ExecutionPolicy ByPass -Command $bootstrap
        if ($LASTEXITCODE -eq 3) {
            throw "No pude descargar el instalador de uv ($uvInstallUrl). Revisa tu conexion o el proxy, o instala pipx o uv a mano, y vuelve a correr este instalador."
        }
        if ($LASTEXITCODE -ne 0) {
            throw "El instalador de uv fallo. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador."
        }
        $env:Path = "$(Get-UserBin);$env:Path"
        if (-not (Have "uv")) {
            throw "El instalador de uv termino pero no encuentro uv en $(Get-UserBin). Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador."
        }
        $state.UvBootstrapped = $true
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
        $oldPipx = 'Si pipx es muy antiguo, prueba con uv: pon $env:ENCORELAB_INSTALLER = "uv" y vuelve a correr el instalador.'
        if ($pinned) {
            Step "Instalando $target con pipx"
            Invoke-Tool "pipx no pudo instalar $target." "pipx" @("install", "--force", $target)
        }
        else {
            if (Test-Installed "pipx") {
                Step "EncoreLab ya estaba instalado con pipx: lo actualizo"
            }
            else {
                Step "Instalando $package con pipx"
                Invoke-Tool "pipx no pudo instalar $package. $oldPipx" "pipx" @("install", $package)
            }
            # Si ya estaba instalado y pipx no lo listo (pipx antiguo, entorno roto), `install` no hace nada y sale
            # bien: `upgrade` lo pone al dia de todos modos y, si falla, `reinstall` rehace el entorno.
            if ($dry) { Note "(simulacion) pipx upgrade $package" }
            else {
                $global:LASTEXITCODE = 0
                $upgraded = $true
                try { & pipx upgrade $package } catch { $upgraded = $false }
                if ($LASTEXITCODE -ne 0) { $upgraded = $false }
                if (-not $upgraded) {
                    Warn "pipx upgrade fallo: reinstalo $package."
                    Invoke-Tool "pipx no pudo actualizar $package. $oldPipx" "pipx" @("reinstall", $package)
                }
            }
        }
    }
    else {
        Install-Uv
        if ($pinned) {
            Step "Instalando $target con uv"
            Invoke-Tool "uv no pudo instalar $target." "uv" @("tool", "install", "--force", $target)
        }
        else {
            if (Test-Installed "uv") { Step "EncoreLab ya estaba instalado con uv: lo actualizo" }
            else { Step "Instalando $package con uv" }
            # El mismo comando instala, actualiza y suelta una version que se habia fijado antes
            # (`uv tool upgrade` la respetaria).
            Invoke-Tool "uv no pudo instalar ni actualizar $package." "uv" @("tool", "install", "--upgrade", $package)
        }
    }

    if ($dry) {
        Note "(simulacion) encorelab setup"
        Say ""
        Say "Simulacion terminada: no se cambio nada."
        $global:LASTEXITCODE = 0
        return
    }

    # El ejecutable que la herramienta acaba de instalar, buscado en la carpeta de esa herramienta. No se usa el
    # primer encorelab del PATH: puede ser uno viejo de otro entorno (un venv activo, pip --user, conda).
    $exe = $null
    $dirs = @()
    try {
        if ($tool -eq "pipx") { $dirs += "$(& pipx environment --value PIPX_BIN_DIR 2>$null)" }
        else { $dirs += "$(& uv tool dir --bin 2>$null)" }
    } catch { }
    if ($tool -eq "pipx") { $dirs += "$env:PIPX_BIN_DIR" } else { $dirs += (Get-UserBin) }
    $dirs += (Join-Path $env:USERPROFILE ".local\bin")
    foreach ($dir in $dirs) {
        $dir = "$dir".Trim().TrimEnd('\')
        if ($dir -and [System.IO.File]::Exists("$dir\encorelab.exe")) { $exe = "$dir\encorelab.exe"; break }
    }

    # Lo que encuentra tu terminal: el primer encorelab del PATH con el que empezaste (no el que este instalador
    # amplio para trabajar).
    $startDirs = @($pathAtStart -split ';' | ForEach-Object { "$_".Trim().TrimEnd('\') } | Where-Object { $_ })
    $first = $null
    foreach ($dir in $startDirs) {
        foreach ($name in @("encorelab.exe", "encorelab.cmd", "encorelab.bat")) {
            if (-not $first -and [System.IO.File]::Exists("$dir\$name")) { $first = "$dir\$name" }
        }
    }
    if (-not $exe -and $first) { $exe = $first }   # ultimo recurso: una carpeta que no conozco pero que ya esta en el PATH
    if (-not $exe) {
        throw "El paquete quedo instalado, pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup"
    }

    $exeDir = "$(Split-Path -Parent $exe)".TrimEnd('\')
    $onPath = ($startDirs -contains $exeDir)
    $other = $null
    if ($first) {
        if ("$(Split-Path -Parent $first)".TrimEnd('\') -eq $exeDir) { $onPath = $true } else { $other = $first }
    }
    # Como nombrar el comando en los consejos: por su ruta cuando tu terminal no lo encuentra o encuentra otro.
    $cmd = "encorelab"
    if (-not $onPath -or $other) {
        if ($exe -match "\s") { $cmd = "& '$exe'" } else { $cmd = $exe }
    }

    $versionLine = ""
    try { $versionLine = "$(& $exe --version 2>$null)".Trim() } catch { }
    if ($versionLine) { Note "$versionLine en $exe" } else { Note "encorelab en $exe" }
    if ($other) {
        $otherVersion = ""
        try { $otherVersion = "$(& $other --version 2>$null)".Trim() } catch { }
        if (-not $otherVersion) { $otherVersion = "no dice su version" }
        Warn "Hay otro encorelab antes en tu PATH: $other ($otherVersion)."
        Warn "Tu terminal y tu asistente usarian ese y no el que acabo de instalar. Quitalo (por ejemplo con pip uninstall encorelab en ese entorno) o pon $exeDir antes en tu PATH."
    }

    $setupFailed = $false
    if (-not $noSetup) {
        # `encorelab setup` existe desde la 1.5. Si lo instalado no lo tiene, se dice la causa real en vez de fallar a ciegas.
        $hasSetup = $false
        $global:LASTEXITCODE = 0
        try {
            & $exe setup --help 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) { $hasSetup = $true }
        } catch { }
        if (-not $hasSetup) {
            if (-not $versionLine) {
                throw ("El comando recien instalado no responde: $exe. Repite el instalador con la otra herramienta: pon " + '$env:ENCORELAB_INSTALLER en "uv" o en "pipx".')
            }
            if ($pinned) {
                throw ("Quedo instalado $versionLine ($exe), que no tiene el comando setup: este instalador necesita la 1.5 o superior. Elige una version 1.5 o superior, o pon " + '$env:ENCORELAB_NO_SETUP = "1" si solo quieres el paquete.')
            }
            # Un encorelab viejo que la herramienta no instalo (por ejemplo, de un pip install --user) puede tapar al nuevo.
            $toolVersion = ""
            try {
                $toolLines = @()
                if ($tool -eq "pipx") { $toolLines = @(& pipx list --short 2>$null) } else { $toolLines = @(& uv tool list 2>$null) }
                foreach ($line in $toolLines) {
                    if ("$line" -like "$package *") { $toolVersion = ("$line".Trim() -split "\s+")[1].TrimStart("v") }
                }
            } catch { }
            $exeVersion = ($versionLine -split "\s+")[-1]
            if ($toolVersion -and $toolVersion -ne $exeVersion) {
                throw "En $exeDir hay un $versionLine que no instalo $tool y tapa al nuevo ($toolVersion). Quitalo (pip uninstall encorelab, o borra $exe) y repite el instalador."
            }
            throw ("Quedo instalado $versionLine ($exe) y este instalador necesita la 1.5 o superior. Puede que PyPI todavia este entregando la version anterior: vuelve a intentarlo mas tarde, o fija la version con " + '$env:ENCORELAB_VERSION = "1.5.1".')
        }
        Step "Dejando /encorelab disponible en todos tus proyectos"
        $global:LASTEXITCODE = 0
        & $exe setup
        # Si setup no pudo dejar todo (por ejemplo, conservo un comando que tu editaste), el paquete igual quedo
        # instalado: se termina de ajustar el PATH y recien al final se avisa, con codigo de error.
        if ($LASTEXITCODE -ne 0) { $setupFailed = $true }
    }

    $newTerminal = $false
    if (-not $onPath) {
        Step "Agregando la carpeta de EncoreLab al PATH de tu usuario"
        # Un programa externo que sale con error no lanza excepcion: se mira su codigo de salida.
        $fixed = $true
        $global:LASTEXITCODE = 0
        try {
            if ($tool -eq "pipx") { & pipx ensurepath | Out-Null } else { & uv tool update-shell | Out-Null }
        } catch { $fixed = $false }
        if ($LASTEXITCODE -ne 0) { $fixed = $false }
        if (-not $fixed) { Warn "No pude ajustar el PATH solo. Agrega esta carpeta a la variable Path de tu usuario: $exeDir" }
        $newTerminal = $true
    }
    # El instalador de uv cambia el PATH de tu usuario, no el de esta terminal.
    if ($state.UvBootstrapped) { $newTerminal = $true }

    Say ""
    if ($setupFailed) { Warn "El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar: lee lo que dijo arriba." }
    else { Write-Host "Listo." -ForegroundColor Green }
    if ($newTerminal) { Say "Abre una terminal nueva para que el comando encorelab quede disponible." }
    if ($setupFailed) {
        Say "Cuando lo resuelvas, corre: $cmd setup (para reemplazar lo que ya existia, guardando una copia: $cmd setup --force)"
        throw "encorelab setup no dejo todo instalado. Para revisar la instalacion: $cmd doctor"
    }
    if ($noSetup) {
        Say "Falta un paso: corre $cmd setup para que /encorelab aparezca en tu asistente."
    }
    else {
        Say "Despues entra a la carpeta de tu proyecto y abre tu asistente."
        Say 'En Claude Code y Gemini CLI escribe /encorelab; en Codex, $encorelab.'
    }
    if ($cmd -eq "encorelab") { Say "Para revisar la instalacion cuando quieras: encorelab doctor" }
    elseif (-not $other) { Say "Para revisar la instalacion, en la terminal nueva: encorelab doctor (en esta: $cmd doctor)" }
    else { Say "Para revisar la instalacion: $cmd doctor" }
    # Que un aviso anterior (por ejemplo, el PATH) no deje un codigo de error a quien llamo al instalador.
    $global:LASTEXITCODE = 0
}

Install-EncoreLab
