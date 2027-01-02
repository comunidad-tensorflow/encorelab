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
#   $env:ENCORELAB_LANG = "pt"           el idioma, si esta encendido (ver abajo): en, es o pt
#   $env:ENCORELAB_HOME = "<carpeta>"    la carpeta de usuario que usa EncoreLab, si no es la tuya (ahi se lee el idioma guardado)
#   $env:ENCORELAB_SOURCE = "<ruta>"     instalar desde un wheel o carpeta local (para pruebas)
#   $env:ENCORELAB_ASK_LANG = "1"        encender el idioma y su pregunta aunque esten apagados (para pruebas)
#   $env:ENCORELAB_NO_SETUP = "1"        solo instalar el paquete, sin `encorelab setup`
#   $env:ENCORELAB_DRY_RUN = "1"         mostrar lo que haria, sin cambiar nada
# Las tres ultimas son de encendido: vacia, 0, false y no significan apagado.
#
# Mientras el idioma este apagado (ASK_LANGUAGE en 0, aqui abajo), este instalador habla siempre espanol:
# un idioma pedido con ENCORELAB_LANG se acepta, pero todavia no cambia nada.
# Con una version anterior a la 1.8 (ENCORELAB_VERSION), que solo trae espanol, hace lo mismo aunque este encendido.
# Encendido, el idioma sale, en este orden, de ENCORELAB_LANG, del que ya tiene el computador
# (.encorelab\lang en tu carpeta de usuario, que escribe `encorelab setup`) y de la primera pregunta. Si nadie
# elige, es espanol. Los textos van aqui adentro en los tres idiomas, porque el instalador corre antes de que
# exista el paquete.
#
# Este archivo solo usa caracteres ASCII a proposito: PowerShell 5.1 lee los .ps1 sin BOM con la pagina de
# codigos del sistema y las tildes saldrian rotas. Todo vive dentro de una funcion que se llama en la ultima
# linea: una descarga cortada no ejecuta nada.

function Install-EncoreLab {
    # La pregunta de idioma esta apagada. Se enciende (0 -> 1) cuando la 1.8.0 este en PyPI: paso 2.9 de i18n/PLAN.md.
    $ASK_LANGUAGE = 0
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

    # ---------------------------------------------------------------- los textos, en los tres idiomas
    # Msg <clave> [datos]: el texto en el idioma decidido ($lang). Los datos son {0}, {1}... y cada frase los pone
    # donde le calza. El espanol es el original: un texto que falte en otro idioma sale en espanol.
    # Todo en ASCII, sin tildes, y entre comillas simples: ahi PowerShell no expande nada. install.sh lleva las
    # mismas claves y dice lo mismo: una prueba los compara.
    $lang = "es"
    $texts = @{
        es = @{
            bad_language = '{0} debe ser en, es o pt (recibi: {1}).'
            saved_language = 'EncoreLab ya esta en espanol en este computador. Para cambiar de idioma: encorelab lang en (o pt)'
            not_windows = 'Este instalador es para Windows. En macOS y Linux corre:'
            wrong_system = 'Sistema no compatible con install.ps1.'
            old_powershell = 'Necesito PowerShell 5.1 o superior. Tienes {0}.'
            header = 'EncoreLab - instalador para {0}'
            pipx_missing = 'Pediste ENCORELAB_INSTALLER=pipx pero no encuentro pipx.'
            bad_installer = 'ENCORELAB_INSTALLER debe ser pipx o uv (recibi: {0}).'
            uv_found = 'Uso el uv que ya tienes en {0} (todavia no esta en el PATH de esta terminal)'
            uv_missing = 'No encuentro uv: lo instalo en tu carpeta de usuario (sin permisos de administrador)'
            tools_missing = 'No encuentro pipx ni uv: instalo uv en tu carpeta de usuario (sin permisos de administrador)'
            uv_about = 'uv es el instalador de herramientas Python de Astral: https://docs.astral.sh/uv/'
            dry_download = '(simulacion) descargar {0} y ejecutarlo'
            dry_run = '(simulacion) {0}'
            dry_done = 'Simulacion terminada: no se cambio nada.'
            no_download = 'No pude descargar el instalador de uv ({0}). Revisa tu conexion o el proxy, o instala pipx o uv a mano, y vuelve a correr este instalador.'
            uv_installer_failed = 'El instalador de uv fallo. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador.'
            uv_not_found = 'El instalador de uv termino pero no encuentro uv en {0}. Instala uv a mano (https://docs.astral.sh/uv/) o instala pipx, y vuelve a correr este instalador.'
            installing = 'Instalando {0} con {1}'
            already_installed = 'EncoreLab ya estaba instalado con {0}: lo actualizo'
            install_failed = '{0} no pudo instalar {1}.'
            pipx_upgrade_failed = 'pipx upgrade fallo: reinstalo {0}.'
            pipx_update_failed = 'pipx no pudo actualizar {0}.'
            old_pipx = 'Si pipx es muy antiguo, prueba con uv: pon $env:ENCORELAB_INSTALLER = "uv" y vuelve a correr el instalador.'
            uv_failed = 'uv no pudo instalar ni actualizar {0}.'
            command_not_found = 'El paquete quedo instalado, pero no encuentro el comando encorelab. Abre una terminal nueva y corre: encorelab setup'
            installed_at = '{0} en {1}'
            no_version = 'no dice su version'
            other_first = 'Hay otro encorelab antes en tu PATH: {0} ({1}).'
            other_fix = 'Tu terminal y tu asistente usarian ese y no el que acabo de instalar. Quitalo (por ejemplo con pip uninstall encorelab en ese entorno) o pon {0} antes en tu PATH.'
            no_answer = 'El comando recien instalado no responde: {0}. Repite el instalador con la otra herramienta: pon $env:ENCORELAB_INSTALLER en "uv" o en "pipx".'
            no_setup_pinned = 'Quedo instalado {0} ({1}), que no tiene el comando setup: este instalador necesita la 1.5 o superior. Elige una version 1.5 o superior, o pon $env:ENCORELAB_NO_SETUP = "1" si solo quieres el paquete.'
            shadowed = 'En {0} hay un {1} que no instalo {2} y tapa al nuevo ({3}). Quitalo (pip uninstall encorelab, o borra {4}) y repite el instalador.'
            too_old = 'Quedo instalado {0} ({1}) y este instalador necesita la 1.5 o superior. Puede que PyPI todavia este entregando la version anterior: vuelve a intentarlo mas tarde, o fija la version con $env:ENCORELAB_VERSION = "1.5.1".'
            setup_step = 'Dejando /encorelab disponible en todos tus proyectos'
            path_step = 'Agregando la carpeta de EncoreLab al PATH de tu usuario'
            path_failed = 'No pude ajustar el PATH solo. Agrega esta carpeta a la variable Path de tu usuario: {0}'
            ready = 'Listo.'
            setup_incomplete = 'El paquete quedo instalado, pero encorelab setup no dejo todo en su lugar: lee lo que dijo arriba.'
            new_terminal = 'Abre una terminal nueva para que el comando encorelab quede disponible.'
            when_fixed = 'Cuando lo resuelvas, corre: {0} setup (para reemplazar lo que ya existia, guardando una copia: {0} setup --force)'
            setup_failed = 'encorelab setup no dejo todo instalado. Para revisar la instalacion: {0} doctor'
            check = 'Para revisar la instalacion: {0} doctor'
            one_step_left = 'Falta un paso: corre {0} setup para que /encorelab aparezca en tu asistente.'
            next = 'Despues entra a la carpeta de tu proyecto y abre tu asistente.'
            closing = 'En Claude Code y Gemini CLI escribe /encorelab; en Codex, $encorelab.'
            check_anytime = 'Para revisar la instalacion cuando quieras: encorelab doctor'
            check_new_terminal = 'Para revisar la instalacion, en la terminal nueva: encorelab doctor (en esta: {0} doctor)'
        }
        en = @{
            bad_language = '{0} must be en, es or pt (got: {1}).'
            saved_language = 'EncoreLab is already set to English on this computer. To change the language: encorelab lang es (or pt)'
            not_windows = 'This installer is for Windows. On macOS and Linux, run:'
            wrong_system = 'This system is not supported by install.ps1.'
            old_powershell = 'I need PowerShell 5.1 or later. You have {0}.'
            header = 'EncoreLab - installer for {0}'
            pipx_missing = 'You asked for ENCORELAB_INSTALLER=pipx but I cannot find pipx.'
            bad_installer = 'ENCORELAB_INSTALLER must be pipx or uv (got: {0}).'
            uv_found = 'Using the uv you already have in {0} (it is not on the PATH of this terminal yet)'
            uv_missing = 'I cannot find uv: installing it into your user folder (without administrator rights)'
            tools_missing = 'I cannot find pipx or uv: installing uv into your user folder (without administrator rights)'
            uv_about = 'uv is the Python tool installer from Astral: https://docs.astral.sh/uv/'
            dry_download = '(dry run) download {0} and run it'
            dry_run = '(dry run) {0}'
            dry_done = 'Dry run finished: nothing was changed.'
            no_download = 'I could not download the uv installer ({0}). Check your connection or the proxy, or install pipx or uv by hand, and run this installer again.'
            uv_installer_failed = 'The uv installer failed. Install uv by hand (https://docs.astral.sh/uv/) or install pipx, and run this installer again.'
            uv_not_found = 'The uv installer finished but I cannot find uv in {0}. Install uv by hand (https://docs.astral.sh/uv/) or install pipx, and run this installer again.'
            installing = 'Installing {0} with {1}'
            already_installed = 'EncoreLab was already installed with {0}: updating it'
            install_failed = '{0} could not install {1}.'
            pipx_upgrade_failed = 'pipx upgrade failed: reinstalling {0}.'
            pipx_update_failed = 'pipx could not update {0}.'
            old_pipx = 'If pipx is very old, try uv: set $env:ENCORELAB_INSTALLER = "uv" and run the installer again.'
            uv_failed = 'uv could not install or update {0}.'
            command_not_found = 'The package was installed, but I cannot find the encorelab command. Open a new terminal and run: encorelab setup'
            installed_at = '{0} at {1}'
            no_version = 'it does not say its version'
            other_first = 'There is another encorelab earlier on your PATH: {0} ({1}).'
            other_fix = 'Your terminal and your assistant would use that one and not the one I just installed. Remove it (for example with pip uninstall encorelab in that environment) or put {0} earlier on your PATH.'
            no_answer = 'The command I just installed does not answer: {0}. Run the installer again with the other tool: set $env:ENCORELAB_INSTALLER to "uv" or to "pipx".'
            no_setup_pinned = '{0} was installed ({1}), and it does not have the setup command: this installer needs 1.5 or later. Choose version 1.5 or later, or set $env:ENCORELAB_NO_SETUP = "1" if you only want the package.'
            shadowed = 'In {0} there is an {1} that {2} did not install, and it hides the new one ({3}). Remove it (pip uninstall encorelab, or delete {4}) and run the installer again.'
            too_old = '{0} was installed ({1}) and this installer needs 1.5 or later. PyPI may still be serving the previous version: try again later, or pin the version with $env:ENCORELAB_VERSION = "1.5.1".'
            setup_step = 'Making /encorelab available in all your projects'
            path_step = 'Adding the EncoreLab folder to the PATH of your user'
            path_failed = 'I could not adjust the PATH on my own. Add this folder to the Path variable of your user: {0}'
            ready = 'Done.'
            setup_incomplete = 'The package was installed, but encorelab setup did not leave everything in place: read what it said above.'
            new_terminal = 'Open a new terminal so the encorelab command becomes available.'
            when_fixed = 'When you have fixed it, run: {0} setup (to replace what was already there, keeping a copy: {0} setup --force)'
            setup_failed = 'encorelab setup did not leave everything installed. To check the installation: {0} doctor'
            check = 'To check the installation: {0} doctor'
            one_step_left = 'One step left: run {0} setup so /encorelab shows up in your assistant.'
            next = 'Then go to your project folder and open your assistant.'
            closing = 'In Claude Code and Gemini CLI type /encorelab; in Codex, $encorelab.'
            check_anytime = 'To check the installation whenever you want: encorelab doctor'
            check_new_terminal = 'To check the installation, in the new terminal: encorelab doctor (in this one: {0} doctor)'
        }
        pt = @{
            bad_language = '{0} deve ser en, es ou pt (recebi: {1}).'
            saved_language = 'O EncoreLab ja esta em portugues neste computador. Para mudar de idioma: encorelab lang en (ou es)'
            not_windows = 'Este instalador funciona no Windows. No macOS e no Linux, rode:'
            wrong_system = 'Sistema nao compativel com o install.ps1.'
            old_powershell = 'Preciso do PowerShell 5.1 ou superior. Voce tem o {0}.'
            header = 'EncoreLab - instalador para {0}'
            pipx_missing = 'Voce pediu ENCORELAB_INSTALLER=pipx, mas nao encontro o pipx.'
            bad_installer = 'ENCORELAB_INSTALLER deve ser pipx ou uv (recebi: {0}).'
            uv_found = 'Uso o uv que voce ja tem em {0} (ainda nao esta no PATH deste terminal)'
            uv_missing = 'Nao encontro o uv: vou instalar na sua pasta de usuario (sem permissoes de administrador)'
            tools_missing = 'Nao encontro o pipx nem o uv: vou instalar o uv na sua pasta de usuario (sem permissoes de administrador)'
            uv_about = 'uv, o instalador de ferramentas Python da Astral: https://docs.astral.sh/uv/'
            dry_download = '(simulacao) baixar {0} e rodar'
            dry_run = '(simulacao) {0}'
            dry_done = 'Simulacao concluida: nada foi alterado.'
            no_download = 'Nao consegui baixar o instalador do uv ({0}). Confira sua conexao ou o proxy, ou instale o pipx ou o uv manualmente, e rode este instalador de novo.'
            uv_installer_failed = 'O instalador do uv falhou. Instale o uv manualmente (https://docs.astral.sh/uv/) ou instale o pipx, e rode este instalador de novo.'
            uv_not_found = 'O instalador do uv terminou, mas nao encontro o uv em {0}. Instale o uv manualmente (https://docs.astral.sh/uv/) ou instale o pipx, e rode este instalador de novo.'
            installing = 'Instalando {0} com {1}'
            already_installed = 'O EncoreLab ja estava instalado com {0}: vou atualizar'
            install_failed = '{0} nao conseguiu instalar {1}.'
            pipx_upgrade_failed = 'pipx upgrade falhou: vou reinstalar {0}.'
            pipx_update_failed = 'pipx nao conseguiu atualizar {0}.'
            old_pipx = 'Se o pipx for muito antigo, tente com o uv: defina $env:ENCORELAB_INSTALLER = "uv" e rode o instalador de novo.'
            uv_failed = 'uv nao conseguiu instalar nem atualizar {0}.'
            command_not_found = 'O pacote ficou instalado, mas nao encontro o comando encorelab. Abra um terminal novo e rode: encorelab setup'
            installed_at = '{0} em {1}'
            no_version = 'nao informa a versao'
            other_first = 'Existe outro encorelab antes no seu PATH: {0} ({1}).'
            other_fix = 'Seu terminal e seu assistente usariam esse, e nao o que acabei de instalar. Remova-o (por exemplo, com pip uninstall encorelab nesse ambiente) ou coloque {0} antes no seu PATH.'
            no_answer = 'O comando que acabei de instalar nao responde: {0}. Repita o instalador com a outra ferramenta: defina $env:ENCORELAB_INSTALLER como "uv" ou como "pipx".'
            no_setup_pinned = 'Ficou instalado {0} ({1}), que nao tem o comando setup: este instalador precisa da 1.5 ou superior. Escolha uma versao 1.5 ou superior, ou defina $env:ENCORELAB_NO_SETUP = "1" se quiser so o pacote.'
            shadowed = 'Em {0} existe um {1} que o {2} nao instalou e que esconde o novo ({3}). Remova-o (pip uninstall encorelab, ou apague {4}) e repita o instalador.'
            too_old = 'Ficou instalado {0} ({1}) e este instalador precisa da 1.5 ou superior. Pode ser que o PyPI ainda esteja entregando a versao anterior: tente de novo mais tarde, ou fixe a versao com $env:ENCORELAB_VERSION = "1.5.1".'
            setup_step = 'Deixando /encorelab disponivel em todos os seus projetos'
            path_step = 'Adicionando a pasta do EncoreLab ao PATH do seu usuario'
            path_failed = 'Nao consegui ajustar o PATH sozinho. Adicione esta pasta a variavel Path do seu usuario: {0}'
            ready = 'Pronto.'
            setup_incomplete = 'O pacote ficou instalado, mas o encorelab setup nao deixou tudo no lugar: leia o que ele disse acima.'
            new_terminal = 'Abra um terminal novo para que o comando encorelab fique disponivel.'
            when_fixed = 'Quando resolver, rode: {0} setup (para substituir o que ja existia, guardando uma copia: {0} setup --force)'
            setup_failed = 'O encorelab setup nao deixou tudo instalado. Para conferir a instalacao: {0} doctor'
            check = 'Para conferir a instalacao: {0} doctor'
            one_step_left = 'Falta um passo: rode {0} setup para que /encorelab apareca no seu assistente.'
            next = 'Depois entre na pasta do seu projeto e abra o seu assistente.'
            closing = 'No Claude Code e no Gemini CLI digite /encorelab; no Codex, $encorelab.'
            check_anytime = 'Para conferir a instalacao quando quiser: encorelab doctor'
            check_new_terminal = 'Para conferir a instalacao, no terminal novo: encorelab doctor (neste: {0} doctor)'
        }
    }
    function Msg([string]$key) {
        $text = $texts[$lang][$key]
        if (-not $text) { $text = $texts["es"][$key] }
        if ($args.Count -gt 0) { return ($text -f $args) }
        return $text
    }

    # ---------------------------------------------------------------- el idioma
    # El codigo (en, es, pt) de lo que escribio la persona: el codigo, con region (pt-BR, es_CL.UTF-8) o el nombre
    # (english, Portugues). Manda la primera palabra. Vacio si no es ninguno de los tres. install.sh acepta las
    # mismas formas.
    function Get-LangCode([string]$value) {
        $raw = "$value".Trim().ToLowerInvariant()
        $raw = @($raw -split '[-_.@\s]')[0]
        if ($raw -match '^(en|eng|english|ingl.*s)$') { return "en" }
        if ($raw -match '^(es|esp|spa|espa.*ol|spanish|castellano)$') { return "es" }
        if ($raw -match '^(pt|por|ptbr|portugu.*|brasileiro|brazilian)$') { return "pt" }
        return ""
    }

    # Un archivo de la carpeta donde EncoreLab guarda lo del computador: la misma que usa el programa, tambien si
    # ENCORELAB_HOME trae ~ o una ruta que parte de la carpeta donde estas. Vacio si no hay carpeta de usuario.
    function Get-UserFile([string]$name) {
        $userHome = $env:ENCORELAB_HOME
        if (-not $userHome) { $userHome = $env:USERPROFILE }
        if (-not $userHome) { return "" }
        if ($userHome -match '^~($|[\\/])') { $userHome = $env:USERPROFILE + $userHome.Substring(1) }
        try {
            $here = (Get-Location -PSProvider FileSystem).ProviderPath
            return [System.IO.Path]::Combine($here, $userHome, ".encorelab", $name)
        } catch { return "" }
    }

    # El idioma que ya tiene el computador: lo escribe `encorelab setup` y este instalador solo lo lee. Vale la
    # primera palabra, como en el programa. Un archivo que no trae uno de los tres idiomas cuenta como si no estuviera.
    function Get-SavedLanguage {
        $langFile = Get-UserFile "lang"
        if (-not [System.IO.File]::Exists($langFile)) { return "" }
        try { return (Get-LangCode ([System.IO.File]::ReadAllText($langFile))) } catch { return "" }
    }

    # Hay una persona en una terminal de verdad? Sin ella nunca se pregunta ni se espera: CI, un asistente que se
    # reconoce (Claude Code y Gemini CLI lo anotan en el entorno), un PowerShell abierto con -NonInteractive, o una
    # entrada o una salida que no es la consola.
    function Test-Person {
        if (Test-Flag $env:CI) { return $false }
        if ("$env:CLAUDECODE".Trim() -eq "1" -or "$env:GEMINI_CLI".Trim() -eq "1") { return $false }
        if (@([Environment]::GetCommandLineArgs()) -match '^[-/]noni[a-z]*$') { return $false }
        try { return (-not ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected)) } catch { return $false }
    }

    # La primera pregunta. Va en los tres idiomas a la vez, porque todavia no se sabe cual lee la persona. Enter
    # acepta la opcion marcada entre corchetes: sale del idioma del sistema, que solo sugiere, y si no se reconoce
    # es Espanol. Tambien es Espanol si EncoreLab ya estaba en este computador sin idioma guardado (la 1.7.0 o
    # antes): un Enter deja todo igual (seccion 4 de i18n/PLAN.md). Valen 1, 2 y 3, y tambien el idioma escrito (en,
    # es, pt). Devuelve vacio si nadie pudo responder: el idioma del sistema nunca decide solo.
    function Read-Language {
        $marked = ""
        try { $marked = Get-LangCode (Get-UICulture).Name } catch { }
        if (-not $marked -or [System.IO.File]::Exists((Get-UserFile "global.json"))) { $marked = "es" }
        $numbers = @{ en = "1"; es = "2"; pt = "3" }
        $options = @{ "1" = "en"; "2" = "es"; "3" = "pt" }
        # Este archivo es ASCII: las tildes de los nombres van por su codigo.
        $names = "[1] English   [2] Espa" + [char]0xF1 + "ol   [3] Portugu" + [char]0xEA + "s"
        for ($attempt = 0; $attempt -lt 3; $attempt++) {
            Write-Host "Language / Idioma / Idioma:"
            Write-Host "  $names"
            Write-Host "  > [$($numbers[$marked])] " -NoNewline
            $answer = ""
            try { $answer = "$(Read-Host)".Trim() } catch { Write-Host ""; return "" }
            if (-not $answer) { return $marked }
            if ($options.ContainsKey($answer)) { return $options[$answer] }
            $code = Get-LangCode $answer
            if ($code) { return $code }
        }
        return $marked   # tres respuestas que no se entienden: vale la marcada
    }

    # Corre un programa externo y falla con un mensaje claro si devuelve error o no se puede lanzar.
    # Con ENCORELAB_DRY_RUN solo lo muestra.
    function Invoke-Tool([string]$failure, [string]$exe, [string[]]$arguments) {
        if ($dry) { Note (Msg "dry_run" "$exe $($arguments -join ' ')"); return }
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
                Note (Msg "uv_found" $dir)
                $env:Path = "$dir;$env:Path"
                return
            }
        }
        if (Have "pipx") { Step (Msg "uv_missing") }
        else { Step (Msg "tools_missing") }
        Note (Msg "uv_about")
        if ($dry) { Note (Msg "dry_download" $uvInstallUrl); return }
        # En un proceso aparte, porque el instalador de uv puede terminar con exit. Primero se descarga completo:
        # si la descarga falla o llega vacia, ese proceso sale con 3 y no se ejecuta nada.
        $bootstrap = 'try { $s = irm ''' + $uvInstallUrl + ''' } catch { Write-Host $_.Exception.Message; exit 3 }; if (-not $s) { exit 3 }; iex $s'
        $global:LASTEXITCODE = 0
        & powershell -NoProfile -ExecutionPolicy ByPass -Command $bootstrap
        if ($LASTEXITCODE -eq 3) {
            throw (Msg "no_download" $uvInstallUrl)
        }
        if ($LASTEXITCODE -ne 0) {
            throw (Msg "uv_installer_failed")
        }
        $env:Path = "$(Get-UserBin);$env:Path"
        if (-not (Have "uv")) {
            throw (Msg "uv_not_found" (Get-UserBin))
        }
        $state.UvBootstrapped = $true
    }

    # Decide el idioma, de mas a menos fuerte: ENCORELAB_LANG, el guardado en el computador, la respuesta a la
    # pregunta y, si nadie elige, espanol. Es el orden de `encorelab setup` (seccion 4 de i18n/PLAN.md). Va antes
    # de cualquier mensaje: la pregunta de idioma es lo primero que sale.
    # El interruptor de arriba, o ENCORELAB_ASK_LANG en las pruebas. Apagado no hay pregunta ni otro idioma que el
    # espanol: solo se revisa que lo pedido sea un idioma, y la variable queda como venia.
    $languageOn = (($ASK_LANGUAGE -eq 1) -or (Test-Flag $env:ENCORELAB_ASK_LANG))
    # Con una version anterior a la 1.8, que solo trae espanol, es como si estuviera apagado. Si se instala desde una
    # ruta local (ENCORELAB_SOURCE), esa version no cuenta: no es lo que se instala.
    if (-not $env:ENCORELAB_SOURCE -and "$env:ENCORELAB_VERSION" -match '^[vV]?([01]$|0\.|1\.[0-7]([^0-9]|$))') { $languageOn = $false }
    $langChosen = $false     # lo eligio la persona: viaja a `encorelab setup`
    $savedLanguage = $false  # ya tenia idioma: no se vuelve a preguntar y se dice en una linea
    if ($env:ENCORELAB_LANG) {
        $wanted = Get-LangCode $env:ENCORELAB_LANG
        if (-not $wanted) {
            # Un idioma que no existe: se dice en los tres, porque no se sabe cual lee la persona.
            $badLanguage = @()
            foreach ($lang in @("en", "es", "pt")) { $badLanguage += (Msg "bad_language" "ENCORELAB_LANG" $env:ENCORELAB_LANG) }
            throw ($badLanguage -join [Environment]::NewLine)
        }
        if ($languageOn) {
            $lang = $wanted
            $langChosen = $true
        }
    }
    elseif ($languageOn) {
        $saved = Get-SavedLanguage
        if ($saved) {
            $lang = $saved
            $savedLanguage = $true
        }
        elseif (Test-Person) {
            $answered = Read-Language
            if ($answered) {
                $lang = $answered
                $langChosen = $true
            }
        }
    }

    if ($env:OS -ne "Windows_NT") {
        Say (Msg "not_windows")
        Say "  curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh"
        throw (Msg "wrong_system")
    }
    if ($PSVersionTable.PSVersion.Major -lt 5) {
        throw (Msg "old_powershell" "$($PSVersionTable.PSVersion)")
    }

    Say ""
    Say (Msg "header" "Windows")
    if ($savedLanguage) { Note (Msg "saved_language") }
    Say ""

    $pinned = [bool]($env:ENCORELAB_SOURCE -or $env:ENCORELAB_VERSION)
    if ($env:ENCORELAB_SOURCE) { $target = $env:ENCORELAB_SOURCE }
    elseif ($env:ENCORELAB_VERSION) { $target = "$package==$($env:ENCORELAB_VERSION)" }
    else { $target = $package }

    # La herramienta: la que ya tiene EncoreLab instalado, si no pipx, si no uv, y si no hay ninguna se instala uv.
    $tool = $env:ENCORELAB_INSTALLER
    if ($tool) {
        if ($tool -ne "pipx" -and $tool -ne "uv") { throw (Msg "bad_installer" $tool) }
        if ($tool -eq "pipx" -and -not (Have "pipx")) { throw (Msg "pipx_missing") }
    }
    elseif (Test-Installed "pipx") { $tool = "pipx" }
    elseif (Test-Installed "uv") { $tool = "uv" }
    elseif (Have "pipx") { $tool = "pipx" }
    else { $tool = "uv" }

    if ($tool -eq "pipx") {
        $oldPipx = Msg "old_pipx"
        if ($pinned) {
            Step (Msg "installing" $target "pipx")
            Invoke-Tool (Msg "install_failed" "pipx" $target) "pipx" @("install", "--force", $target)
        }
        else {
            if (Test-Installed "pipx") {
                Step (Msg "already_installed" "pipx")
            }
            else {
                Step (Msg "installing" $package "pipx")
                Invoke-Tool ((Msg "install_failed" "pipx" $package) + " $oldPipx") "pipx" @("install", $package)
            }
            # Si ya estaba instalado y pipx no lo listo (pipx antiguo, entorno roto), `install` no hace nada y sale
            # bien: `upgrade` lo pone al dia de todos modos y, si falla, `reinstall` rehace el entorno.
            if ($dry) { Note (Msg "dry_run" "pipx upgrade $package") }
            else {
                $global:LASTEXITCODE = 0
                $upgraded = $true
                try { & pipx upgrade $package } catch { $upgraded = $false }
                if ($LASTEXITCODE -ne 0) { $upgraded = $false }
                if (-not $upgraded) {
                    Warn (Msg "pipx_upgrade_failed" $package)
                    Invoke-Tool ((Msg "pipx_update_failed" $package) + " $oldPipx") "pipx" @("reinstall", $package)
                }
            }
        }
    }
    else {
        Install-Uv
        if ($pinned) {
            Step (Msg "installing" $target "uv")
            Invoke-Tool (Msg "install_failed" "uv" $target) "uv" @("tool", "install", "--force", $target)
        }
        else {
            if (Test-Installed "uv") { Step (Msg "already_installed" "uv") }
            else { Step (Msg "installing" $package "uv") }
            # El mismo comando instala, actualiza y suelta una version que se habia fijado antes
            # (`uv tool upgrade` la respetaria).
            Invoke-Tool (Msg "uv_failed" $package) "uv" @("tool", "install", "--upgrade", $package)
        }
    }

    if ($dry) {
        Note (Msg "dry_run" "encorelab setup")
        Say ""
        Say (Msg "dry_done")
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
        throw (Msg "command_not_found")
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
    if ($versionLine) { Note (Msg "installed_at" $versionLine $exe) } else { Note (Msg "installed_at" "encorelab" $exe) }
    if ($other) {
        $otherVersion = ""
        try { $otherVersion = "$(& $other --version 2>$null)".Trim() } catch { }
        if (-not $otherVersion) { $otherVersion = Msg "no_version" }
        Warn (Msg "other_first" $other $otherVersion)
        Warn (Msg "other_fix" $exeDir)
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
                throw (Msg "no_answer" $exe)
            }
            if ($pinned) {
                throw (Msg "no_setup_pinned" $versionLine $exe)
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
                throw (Msg "shadowed" $exeDir $versionLine $tool $toolVersion $exe)
            }
            throw (Msg "too_old" $versionLine $exe)
        }
        Step (Msg "setup_step")
        # Lo que eligio la persona viaja a `encorelab setup` en la variable ENCORELAB_LANG y nunca con --lang: una
        # version anterior a la 1.8 ignora la variable, y con la opcion fallaria. El archivo del computador lo
        # escribe `setup`. Despues la variable vuelve a como estaba: con `irm | iex` esta es tu propia terminal.
        $langBefore = $env:ENCORELAB_LANG
        if ($langChosen) { $env:ENCORELAB_LANG = $lang }
        $global:LASTEXITCODE = 0
        & $exe setup
        # Si setup no pudo dejar todo (por ejemplo, conservo un comando que tu editaste), el paquete igual quedo
        # instalado: se termina de ajustar el PATH y recien al final se avisa, con codigo de error.
        if ($LASTEXITCODE -ne 0) { $setupFailed = $true }
        $env:ENCORELAB_LANG = $langBefore
    }

    $newTerminal = $false
    if (-not $onPath) {
        Step (Msg "path_step")
        # Un programa externo que sale con error no lanza excepcion: se mira su codigo de salida.
        $fixed = $true
        $global:LASTEXITCODE = 0
        try {
            if ($tool -eq "pipx") { & pipx ensurepath | Out-Null } else { & uv tool update-shell | Out-Null }
        } catch { $fixed = $false }
        if ($LASTEXITCODE -ne 0) { $fixed = $false }
        if (-not $fixed) { Warn (Msg "path_failed" $exeDir) }
        $newTerminal = $true
    }
    # El instalador de uv cambia el PATH de tu usuario, no el de esta terminal.
    if ($state.UvBootstrapped) { $newTerminal = $true }

    Say ""
    if ($setupFailed) { Warn (Msg "setup_incomplete") }
    else { Write-Host (Msg "ready") -ForegroundColor Green }
    if ($newTerminal) { Say (Msg "new_terminal") }
    if ($setupFailed) {
        Say (Msg "when_fixed" $cmd)
        throw (Msg "setup_failed" $cmd)
    }
    if ($noSetup) {
        Say (Msg "one_step_left" $cmd)
    }
    else {
        Say (Msg "next")
        Say (Msg "closing")
    }
    if ($cmd -eq "encorelab") { Say (Msg "check_anytime") }
    elseif (-not $other) { Say (Msg "check_new_terminal" $cmd) }
    else { Say (Msg "check" $cmd) }
    # Que un aviso anterior (por ejemplo, el PATH) no deje un codigo de error a quien llamo al instalador.
    $global:LASTEXITCODE = 0
}

Install-EncoreLab
