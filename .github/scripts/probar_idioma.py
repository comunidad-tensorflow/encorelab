"""La pregunta de idioma de los instaladores, con una terminal de verdad (la corre CI en Linux, macOS y Windows).

En `main` el idioma está apagado hasta que la 1.8.0 esté en PyPI (paso 2.9 de `i18n/PLAN.md`): los instaladores no
preguntan y hablan siempre español, aunque se les pida otro idioma o el computador ya tenga uno. Aquí se enciende
con `ENCORELAB_ASK_LANG=1` y se instala desde el código del repositorio (`ENCORELAB_SOURCE`), con el instalador
llegando por tubería, que es la forma documentada: `curl ... | sh` y `irm ... | iex`.

Uso: python probar_idioma.py <wheel o carpeta con el wheel> [pipx|uv]

Qué comprueba:

- la pregunta es lo primero que sale, y Enter, 1, 2 y 3 funcionan;
- si el computador viene de la 1.7.0, la opción marcada es Español;
- sin terminal, en CI o dentro de un asistente no pregunta ni se queda esperando;
- con un idioma ya guardado, o pedido con `ENCORELAB_LANG` o `--lang`, no pregunta;
- el idioma elegido le llega a `encorelab setup` en la variable `ENCORELAB_LANG`, nunca con `--lang`: el de la
  pregunta, el de la variable y el de la opción; con uno ya guardado no viaja ninguno, porque `setup` lo lee solo;
- con una versión anterior a la 1.8, que solo trae español, hace lo mismo que apagado;
- apagado, como está en `main`, habla español también con `ENCORELAB_LANG`, con `--lang` y con un idioma ya guardado;
- una simulación (`ENCORELAB_DRY_RUN=1`) nunca llama a `encorelab`. Los casos donde importa qué le llega a `setup`
  instalan de verdad.

Pasa tanto si el paquete ya trae ese idioma como si todavía no. Lo que se mira es con qué variable se llamó al
programa, no en qué idioma respondió: para eso cada Python que arranca deja anotado cómo lo llamaron (el testigo).
El testigo entra por dos caminos: una carpeta en `PYTHONPATH` y, si lo que se instala es un wheel, una copia de ese
wheel con el testigo adentro. El segundo hace falta porque pipx deja el comando `encorelab` con `python -E`, que no
mira `PYTHONPATH`.

La terminal es de verdad: un pty en macOS y Linux, y una consola ConPTY en Windows (paquete `pywinpty`). Las
pruebas de `tests/test_elegir18_instaladores.py` usan `terminal()` y `limpio()` de este archivo.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WINDOWS = os.name == "nt"
PREGUNTA = "Language / Idioma / Idioma:"
OPCIONES = {"1": "en", "2": "es", "3": "pt"}
# Una línea que cada idioma dice distinto. En una instalación, justo antes de `encorelab setup`; en una simulación,
# lo que antecede a cada comando.
PASO = {"en": "Making /encorelab available in all your projects",
        "es": "Dejando /encorelab disponible en todos tus proyectos",
        "pt": "Deixando /encorelab disponivel em todos os seus projetos"}
SIMULA = {"en": "(dry run)", "es": "(simulacion)", "pt": "(simulacao)"}
YA_TIENE = {"en": "EncoreLab is already set to English on this computer.",
            "es": "EncoreLab ya esta en espanol en este computador.",
            "pt": "O EncoreLab ja esta em portugues neste computador."}
# Lo que escribe una terminal además del texto: colores, títulos de ventana, movimientos del cursor.
_CONTROL = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b[@-Z\\-_]|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PIDE = re.compile(r">\s*\[[123]\]")          # la línea donde la pregunta espera, con la opción marcada
# Lo que ConPTY le pregunta a la terminal al abrirse (cómo está, dónde va el cursor, qué terminal es) y lo que una de
# verdad responde. Sin respuesta, la consola de Windows puede quedarse esperando antes de mostrar nada.
_CONSULTAS = (("\x1b[5n", "\x1b[0n"), ("\x1b[6n", "\x1b[1;1R"), ("\x1b[c", "\x1b[?1;0c"))
_RELLENO = "0011Ignore"                       # lo que pywinpty manda por dentro cuando no hay nada que leer: no es texto
# Cada Python que arranca con el testigo anota al terminar cómo lo llamaron y qué idioma traía la variable al empezar.
# Nunca falla: si no puede anotar, no hace nada. Y anota una sola vez, aunque le llegue por los dos caminos.
_ANOTAR = '''import atexit, json, os, sys
_log = os.environ.get("ENCORELAB_TESTIGO")
_lang = os.environ.get("ENCORELAB_LANG")
def _anotar():
    try:
        with open(_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"argv": list(getattr(sys, "argv", [])), "lang": _lang}) + "\\n")
    except Exception:
        pass
if not getattr(sys, "_testigo_de_encorelab", False):
    sys._testigo_de_encorelab = True
    if _log:
        atexit.register(_anotar)
'''
# Primer camino: una carpeta en PYTHONPATH. Como se llama `sitecustomize`, taparía al que traen algunos Python (el de
# Homebrew, el de Debian): por eso después corre ese, como si este no estuviera.
_TESTIGO = _ANOTAR + '''def _el_del_sistema():
    import importlib.machinery, importlib.util
    este = os.path.realpath(__file__)
    aqui = os.path.dirname(este)
    resto = [p for p in sys.path if os.path.realpath(p or os.curdir) != aqui]
    spec = importlib.machinery.PathFinder.find_spec("sitecustomize", resto)
    if spec is not None and spec.loader is not None and os.path.realpath(spec.origin or este) != este:
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
if not getattr(sys, "_sitecustomize_del_testigo", False):
    sys._sitecustomize_del_testigo = True
    try:
        _el_del_sistema()
    except Exception:
        pass
'''
# Segundo camino: adentro del wheel. Un `.pth` en la carpeta de paquetes se lee al arrancar, también con `python -E`.
_MODULO = "encorelab_testigo"


def limpio(texto):
    """Lo que salió por una terminal, sin colores ni movimientos del cursor y con saltos de línea simples."""
    return _CONTROL.sub("", texto).replace("\r", "")


def junto(texto):
    """El texto sin ningún espacio: una consola de Windows puede cortar una línea larga o pintar los espacios de otra forma."""
    return "".join(limpio(texto).split())


def _terminal_posix(argv, env, cwd, respuestas, entrada, espera, executable, de_sesion):
    import fcntl
    import pty
    import select
    import termios

    master, slave = pty.openpty()

    def con_terminal():                         # la terminal de la sesión: es lo que el proceso abre como /dev/tty
        fcntl.ioctl(1, termios.TIOCSCTTY, 0)

    try:
        proc = subprocess.Popen(argv, executable=executable, env=env, cwd=cwd, stdout=slave, stderr=slave,
                                stdin=subprocess.PIPE if entrada is not None else slave,
                                start_new_session=True, preexec_fn=con_terminal if de_sesion else None)
    except BaseException:
        os.close(master)
        os.close(slave)
        raise
    if entrada is not None:                     # como `curl ... | sh`: el instalador llega por la entrada del proceso
        def alimentar():
            try:
                proc.stdin.write(entrada)
                proc.stdin.close()
            except OSError:
                pass
        threading.Thread(target=alimentar, daemon=True).start()
    salida, enviadas, salio, limite = b"", 0, False, time.monotonic() + espera
    try:
        while True:
            if time.monotonic() > limite:
                proc.kill()
                proc.wait()
                raise TimeoutError("se quedo esperando:\n" + limpio(salida.decode("utf-8", "replace")))
            # Este lado mantiene abierta la terminal hasta el final: así no se pierde lo último que escribió el
            # proceso (pasa en macOS si la terminal se cierra con él). Termina cuando el proceso salió y, mirando
            # una vez más, ya no queda nada por leer.
            listo, _, _ = select.select([master], [], [], 0.05)
            if listo:
                try:
                    trozo = os.read(master, 65536)
                except OSError:
                    trozo = b""
                if not trozo:
                    break
                salida += trozo
            elif salio:
                break
            elif proc.poll() is not None:
                salio = True
                continue
            if enviadas < len(respuestas) and len(_PIDE.findall(limpio(salida.decode("utf-8", "replace")))) > enviadas:
                os.write(master, (respuestas[enviadas] + "\n").encode("utf-8"))
                enviadas += 1
        return proc.wait(), salida.decode("utf-8", "replace")
    finally:
        os.close(master)
        os.close(slave)


def _terminal_windows(argv, env, cwd, respuestas, espera):
    try:
        from winpty import PtyProcess
    except ImportError:
        raise SystemExit("falta pywinpty (python -m pip install pywinpty): sin una consola de verdad no se puede probar la pregunta")
    proc = PtyProcess.spawn(list(argv), cwd=cwd, env=env, dimensions=(60, 250))
    trozos = []

    def pantalla():
        return "".join(trozos).replace(_RELLENO, "")

    def leer():
        while True:
            try:
                trozo = proc.read(4096)
            except Exception:                   # EOFError al cerrarse la consola
                return
            if trozo:
                trozos.append(trozo)

    lector = threading.Thread(target=leer, daemon=True)
    lector.start()
    enviadas, atendidas, limite = 0, dict.fromkeys(_CONSULTAS, 0), time.monotonic() + espera

    def teclear(texto):
        try:
            proc.write(texto)
        except Exception:                       # el proceso terminó justo antes: ya no hay quién lea
            pass

    while proc.isalive():
        visto = pantalla()
        if time.monotonic() > limite:
            proc.terminate(force=True)
            raise TimeoutError("se quedo esperando:\n" + limpio(visto))
        for consulta in _CONSULTAS:
            if visto.count(consulta[0]) > atendidas[consulta]:
                teclear(consulta[1])
                atendidas[consulta] += 1
        if enviadas < len(respuestas) and len(_PIDE.findall(limpio(visto))) > enviadas:
            teclear(respuestas[enviadas] + "\r")
            enviadas += 1
        time.sleep(0.05)
    # Lo último que escribió antes de terminar puede llegar un momento después: se espera hasta que la consola se
    # cierre o pase un segundo y medio sin nada nuevo.
    vistos, quieto = len(trozos), time.monotonic()
    while lector.is_alive() and time.monotonic() - quieto < 1.5:
        time.sleep(0.05)
        if len(trozos) != vistos:
            vistos, quieto = len(trozos), time.monotonic()
    return proc.exitstatus, pantalla()


def terminal(argv, env=None, cwd=None, respuestas=(), entrada=None, espera=120, executable=None, de_sesion=True):
    """Corre `argv` en una terminal de verdad y devuelve (código de salida, todo lo que salió por ella).

    `respuestas` es lo que teclea la persona, una respuesta por cada vez que aparece la pregunta ("" es un Enter).
    Si la pregunta no aparece, no se teclea nada. `entrada` son los bytes que le llegan al proceso por su entrada
    estándar, como en `curl ... | sh`: ahí lo tecleado solo se puede leer de la terminal. Si el proceso no termina
    en `espera` segundos, se detiene y se lanza TimeoutError con lo que alcanzó a salir.

    Solo en macOS y Linux: `executable` es la shell que de verdad se ejecuta, y con `de_sesion=False` la salida es
    una terminal pero el proceso no tiene de dónde leer (no hay `/dev/tty`), como un programa que lo lanza.
    """
    env = dict(os.environ if env is None else env)
    if WINDOWS:
        return _terminal_windows(argv, env, cwd, list(respuestas), espera)
    return _terminal_posix(argv, env, cwd, list(respuestas), entrada, espera, executable, de_sesion)


def sin_terminal(argv, env, cwd=None, entrada=None, espera=120):
    """Lo mismo sin terminal: la entrada y la salida son tuberías. Devuelve (código de salida, salida y errores)."""
    r = subprocess.run(argv, env=env, cwd=cwd, input=entrada, stdin=None if entrada is not None else subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=espera)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def poner_testigo(carpeta):
    """Deja el testigo en `carpeta` (va en PYTHONPATH) y devuelve el archivo que va en ENCORELAB_TESTIGO."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "sitecustomize.py").write_text(_TESTIGO, encoding="utf-8")
    return carpeta / "llamadas.jsonl"


def con_testigo(rueda, carpeta):
    """Una copia del wheel con el testigo adentro, en `carpeta`. Si `rueda` no es un wheel, la devuelve tal cual.

    Agrega dos archivos a la raíz, que al instalar quedan en la carpeta de paquetes: el módulo del testigo y un
    `.pth` de una línea que lo importa cada vez que arranca ese Python. Los dos quedan anotados en `RECORD`, así al
    desinstalar se van con el paquete. El resto del wheel no cambia.
    """
    import base64
    import hashlib
    import zipfile

    rueda = Path(rueda)
    if not rueda.is_file() or not zipfile.is_zipfile(rueda):
        return rueda
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    copia = carpeta / rueda.name
    with zipfile.ZipFile(rueda) as origen:
        registros = [n for n in origen.namelist() if n.endswith(".dist-info/RECORD")]
        if len(registros) != 1:
            return rueda
        lineas = origen.read(registros[0]).decode("utf-8")
        if lineas and not lineas.endswith("\n"):
            lineas += "\n"
        with zipfile.ZipFile(copia, "w", zipfile.ZIP_DEFLATED) as destino:
            for item in origen.infolist():
                if item.filename != registros[0]:
                    destino.writestr(item, origen.read(item.filename))
            for nombre, texto in ((_MODULO + ".py", _ANOTAR), (_MODULO + ".pth", f"import {_MODULO}\n")):
                datos = texto.encode("utf-8")
                destino.writestr(nombre, datos)
                huella = base64.urlsafe_b64encode(hashlib.sha256(datos).digest()).rstrip(b"=").decode("ascii")
                lineas += f"{nombre},sha256={huella},{len(datos)}\n"
            destino.writestr(registros[0], lineas)
    return copia


def llamadas(registro):
    """Las veces que se llamó al comando `encorelab`: [{"argv": [...], "lang": valor de ENCORELAB_LANG o None}]."""
    registro = Path(registro)
    if not registro.is_file():
        return []
    todas = [json.loads(linea) for linea in registro.read_text(encoding="utf-8").splitlines() if linea.strip()]
    return [x for x in todas if x["argv"] and os.path.basename(x["argv"][0]).lower().startswith("encorelab")]


def _instalador(opciones="", interactivo=True):
    """El instalador por tubería, como lo corre una persona: (argv para una terminal, argv sin terminal, entrada)."""
    if WINDOWS:
        argv = ["powershell", "-NoProfile", "-ExecutionPolicy", "ByPass", "-Command", "Get-Content -Raw ./install.ps1 | iex"]
        if not interactivo:                     # PowerShell abierto por un programa: Read-Host falla en vez de esperar
            argv.insert(1, "-NonInteractive")
        return argv, argv, None
    cola = ["-s", "--"] + opciones.split() if opciones else []
    return ["sh", "-c", " ".join(["cat ./install.sh | sh"] + cola)], ["sh"] + cola, (REPO / "install.sh").read_bytes()


def comprobar(cond, mensaje, salida=""):
    if not cond:
        if salida:
            print(limpio(salida))
        raise SystemExit("FALLA: " + mensaje)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    origen = Path(sys.argv[1]).resolve()
    if origen.is_dir() and not (origen / "pyproject.toml").is_file():
        ruedas = sorted(origen.glob("*.whl"))
        comprobar(ruedas, f"no hay ningun wheel en {origen}")
        origen = ruedas[-1]
    herramienta = sys.argv[2] if len(sys.argv) > 2 else "pipx"
    trabajo = Path(tempfile.mkdtemp(prefix="idioma-")).resolve()
    registro = poner_testigo(trabajo / "testigo")
    origen = con_testigo(origen, trabajo / "rueda")

    base = {k: v for k, v in os.environ.items()
            if k.upper() not in ("CI", "CLAUDECODE", "GEMINI_CLI") and not k.upper().startswith("ENCORELAB_")}
    base.update({"ENCORELAB_SOURCE": str(origen), "ENCORELAB_INSTALLER": herramienta, "NO_COLOR": "1",
                 "ENCORELAB_TESTIGO": str(registro),
                 "PYTHONPATH": os.pathsep.join(x for x in (str(trabajo / "testigo"), os.environ.get("PYTHONPATH", "")) if x)})
    casas = [0]

    def casa(idioma=None, de_la_1_7=False):
        """Una carpeta de usuario de EncoreLab nueva y vacía, con un idioma ya guardado o como la deja la 1.7.0."""
        casas[0] += 1
        carpeta = trabajo / f"casa-{casas[0]}"
        (carpeta / ".encorelab").mkdir(parents=True)
        if idioma:
            with open(carpeta / ".encorelab" / "lang", "w", encoding="utf-8", newline="\n") as fh:
                fh.write(idioma + "\n")
        if de_la_1_7:
            (carpeta / ".encorelab" / "global.json").write_text('{"version": "1.7.0"}\n', encoding="utf-8")
        return carpeta

    def correr(nombre, respuestas=None, con_terminal=True, opciones="", guardado=None, de_la_1_7=False,
               interactivo=True, espera=900, **variables):
        """Corre el instalador con la pregunta encendida. Devuelve (salida, llamadas a encorelab, carpeta de usuario).

        Si es una simulación, también comprueba que no haya llamado a `encorelab`."""
        print(f"\n=== {nombre}", flush=True)
        if registro.exists():
            registro.unlink()
        carpeta = casa(guardado, de_la_1_7)
        env = dict(base, ENCORELAB_ASK_LANG="1", ENCORELAB_HOME=str(carpeta))
        env.update(variables)
        env = {k: v for k, v in env.items() if v is not None}
        en_terminal, a_secas, entrada = _instalador(opciones, interactivo)
        try:
            if con_terminal:
                rc, salida = terminal(en_terminal, env=env, cwd=str(REPO), respuestas=respuestas or (), espera=espera)
            else:
                rc, salida = sin_terminal(a_secas, env, cwd=str(REPO), entrada=entrada, espera=espera)
        except (TimeoutError, subprocess.TimeoutExpired) as exc:
            raise SystemExit(f"FALLA: {nombre}: el instalador no termino en {espera} segundos.\n{exc}")
        print(limpio(salida), flush=True)
        comprobar(rc == 0, f"{nombre}: el instalador termino con {rc}")
        veces = llamadas(registro)
        if variables.get("ENCORELAB_DRY_RUN"):
            comprobar(not veces, f"{nombre}: la simulacion llamo a encorelab: {veces}")
        return salida, veces, carpeta

    def a_setup(nombre, veces, idioma, carpeta, salida):
        """`encorelab setup` recibió el idioma en la variable (o ninguno), nunca con --lang."""
        comprobar(not any("--lang" in " ".join(x["argv"][1:]) for x in veces), f"{nombre}: el instalador uso --lang: {veces}")
        setups = [x for x in veces if x["argv"][1:] == ["setup"]]
        comprobar(len(setups) == 1, f"{nombre}: esperaba una llamada a `encorelab setup`, hubo {len(setups)}: {veces}", salida)
        comprobar(setups[0]["lang"] == idioma, f"{nombre}: a setup le llego ENCORELAB_LANG={setups[0]['lang']!r}, esperaba {idioma!r}")
        # El idioma del computador lo escribe `encorelab setup`, no el instalador: guarda el que le llegó si el
        # paquete ya lo trae, y si todavía no lo trae ignora la variable. Aquí solo se muestra lo que quedó.
        guardado = carpeta / ".encorelab" / "lang"
        quedo = guardado.read_text(encoding="utf-8").strip() if guardado.is_file() else "nada"
        print(f"    a setup le llego ENCORELAB_LANG={idioma!r}; en el computador quedo guardado: {quedo}", flush=True)

    def sin_pregunta(nombre, salida, idioma):
        comprobar(junto(PREGUNTA) not in junto(salida), f"{nombre}: pregunto el idioma y no debia")
        comprobar(junto(SIMULA[idioma]) in junto(salida) or junto(PASO[idioma]) in junto(salida),
                  f"{nombre}: el instalador no hablo en {idioma}")

    # 1, 2 y 3: la pregunta es lo primero que sale, y lo elegido le llega a `encorelab setup` en la variable.
    for tecla, idioma in sorted(OPCIONES.items()):
        nombre = f"con terminal, responde {tecla}"
        salida, veces, carpeta = correr(nombre, respuestas=[tecla])
        comprobar(junto(salida).startswith(junto(PREGUNTA)), f"{nombre}: la pregunta no es lo primero que sale")
        comprobar(junto(PASO[idioma]) in junto(salida), f"{nombre}: el instalador no siguio en {idioma}")
        a_setup(nombre, veces, idioma, carpeta, salida)

    # Enter acepta la opción marcada, que sale del idioma del sistema.
    nombre = "con terminal, Enter"
    salida, veces, carpeta = correr(nombre, respuestas=[""])
    comprobar(junto(salida).startswith(junto(PREGUNTA)), f"{nombre}: la pregunta no es lo primero que sale")
    marcada = _PIDE.search(limpio(salida))
    comprobar(marcada is not None, f"{nombre}: no se ve la opcion marcada")
    idioma = OPCIONES[re.sub(r"\D", "", marcada.group(0))]
    comprobar(junto(PASO[idioma]) in junto(salida), f"{nombre}: Enter no dejo la opcion marcada ({idioma})")
    a_setup(nombre, veces, idioma, carpeta, salida)

    # Un computador que viene de la 1.7.0, con el sistema en inglés: la marcada es Español y Enter deja todo igual.
    nombre = "con terminal, Enter, viniendo de la 1.7.0"
    salida, veces, _ = correr(nombre, respuestas=[""], de_la_1_7=True, espera=180, ENCORELAB_DRY_RUN="1",
                              LANG="en_US.UTF-8", LC_ALL=None, LC_MESSAGES=None)
    marcada = _PIDE.search(limpio(salida))
    comprobar(marcada is not None and "[2]" in marcada.group(0), f"{nombre}: la marcada no es Espanol")
    comprobar(junto(SIMULA["es"]) in junto(salida), f"{nombre}: Enter no dejo el espanol")

    # Sin terminal no pregunta ni se queda esperando: instala en español y a setup no le llega ningún idioma.
    nombre = "sin terminal"
    salida, veces, carpeta = correr(nombre, con_terminal=False)
    sin_pregunta(nombre, salida, "es")
    a_setup(nombre, veces, None, carpeta, salida)

    # Con terminal, pero quien instala es un programa: CI o un asistente que se reconoce.
    for variable in ("CI", "CLAUDECODE", "GEMINI_CLI"):
        nombre = f"con terminal y {variable}"
        salida, veces, _ = correr(nombre, espera=180, ENCORELAB_DRY_RUN="1", **{variable: "true" if variable == "CI" else "1"})
        sin_pregunta(nombre, salida, "es")

    if WINDOWS:
        nombre = "con terminal y PowerShell -NonInteractive"
        salida, veces, _ = correr(nombre, interactivo=False, espera=180, ENCORELAB_DRY_RUN="1")
        sin_pregunta(nombre, salida, "es")

    # El computador ya tiene idioma: no vuelve a preguntar, y lo dice con el comando para cambiarlo. A setup no le llega
    # ninguno: lee el guardado, y ni él ni el instalador lo cambian.
    nombre = "con terminal y un idioma ya guardado"
    salida, veces, carpeta = correr(nombre, guardado="pt")
    sin_pregunta(nombre, salida, "pt")
    comprobar(junto(YA_TIENE["pt"]) in junto(salida) and junto("encorelab lang") in junto(salida),
              f"{nombre}: no dijo que ya tenia idioma ni como cambiarlo")
    a_setup(nombre, veces, None, carpeta, salida)
    comprobar((carpeta / ".encorelab" / "lang").read_text(encoding="utf-8") == "pt\n", f"{nombre}: el archivo cambio")

    # Sin preguntas: la variable y, en install.sh, la opción. A setup le llega el código, no lo que se escribió.
    nombre = "con terminal y ENCORELAB_LANG=pt-BR"
    salida, veces, carpeta = correr(nombre, ENCORELAB_LANG="pt-BR")
    sin_pregunta(nombre, salida, "pt")
    a_setup(nombre, veces, "pt", carpeta, salida)
    if not WINDOWS:
        nombre = "con terminal y --lang en"
        salida, veces, carpeta = correr(nombre, opciones="--lang en")
        sin_pregunta(nombre, salida, "en")
        a_setup(nombre, veces, "en", carpeta, salida)

    # Una versión anterior a la 1.8 solo trae español: no pregunta ni habla otro, aunque se pida o ya esté guardado.
    # (Es una simulación: no baja nada.)
    vieja = {"espera": 180, "ENCORELAB_DRY_RUN": "1", "ENCORELAB_SOURCE": None, "ENCORELAB_VERSION": "1.7.0"}
    for caso, extra in (("", {}), (" y ENCORELAB_LANG=pt-BR", {"ENCORELAB_LANG": "pt-BR"}), (" y un idioma ya guardado", {"guardado": "pt"})):
        nombre = "con terminal y ENCORELAB_VERSION=1.7.0" + caso
        salida, veces, _ = correr(nombre, **vieja, **extra)
        sin_pregunta(nombre, salida, "es")
        comprobar(junto(YA_TIENE["pt"]) not in junto(salida), f"{nombre}: hablo del idioma guardado y no debia")

    # Apagada, que es como está en main: con una persona en la terminal hace lo mismo que siempre, en español, aunque se
    # pida otro idioma o el computador ya tenga uno. Lo pedido se acepta sin decir nada.
    apagada = {"espera": 180, "ENCORELAB_DRY_RUN": "1", "ENCORELAB_ASK_LANG": None}
    casos = [("apagada, con terminal", {}),
             ("apagada, con terminal y ENCORELAB_LANG=pt-BR", {"ENCORELAB_LANG": "pt-BR"}),
             ("apagada, con terminal y un idioma ya guardado", {"guardado": "pt"})]
    if not WINDOWS:
        casos.append(("apagada, con terminal y --lang en", {"opciones": "--lang en"}))
    for nombre, extra in casos:
        salida, veces, _ = correr(nombre, **apagada, **extra)
        sin_pregunta(nombre, salida, "es")
        for texto in YA_TIENE.values():
            comprobar(junto(texto) not in junto(salida), f"{nombre}: hablo del idioma guardado y no debia")

    print("\nOK: la pregunta de idioma, verificada en", sys.platform)


if __name__ == "__main__":
    main()
