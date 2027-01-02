"""Ejecutor de escenarios de paridad (``encorelab.parity/1``).

Formato de ``<output>/migration/parity.json``::

    {
      "schema": "encorelab.parity/1",
      "sides": {
        "legacy": {"cmd": ["node", "cli.js"], "cwd": "."},
        "target": {"cmd": ["python3", "-m", "shop"], "cwd": "target"}
      },
      "scenarios": [
        {"id": "P-001", "title": "IVA 19 % sobre el neto",
         "claims": ["C-pricing-001"],
         "input": {"op": "quote", "order": {...}},
         "expect": {"iva": 19000, "total": 119000}}
      ]
    }

Protocolo de cada lado: un proceso por escenario, ``input`` serializado en stdin,
un objeto JSON en stdout. ``expect`` es un subconjunto: cada clave presente debe
coincidir (recursivo en objetos; listas completas). Números enteros y decimales se
comparan por valor; booleanos no se confunden con números.

La entrada viaja como JSON en ASCII (lo demás como ``\\uXXXX``), que cualquier lado lee igual. La salida se lee
como UTF-8; si no lo es, en Windows se lee con la página de códigos del sistema. Un lado que escribe en otra
codificación la declara con ``"encoding"`` (``"cp850"``, ``"utf-16"``…). A un lado escrito en Python se le fija
``PYTHONIOENCODING=utf-8`` salvo que el propio lado defina otra cosa en ``env``.

La paridad solo queda en verde (``ok``) si corrieron **todos** los lados pedidos: un lado omitido
(falta ``node``, falta ``python3``…) es un fallo, no un aviso. Con ``--side`` se pide un solo lado
a propósito; esa corrida vale para ese lado y el informe la marca como ``partial``: no sirve para la
entrega. En ella, los escenarios que son solo del otro lado (su clave ``sides``) no cuentan: van en
``not_applicable``.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..claims.model import now_iso
from ..idioma import count, texto

PARITY_FILE = "migration/parity.json"
TIMEOUT_S = 30


def _text_encoding(name) -> bool:
    """¿``name`` es una codificación de texto que este Python conoce? (``hex`` o ``base64`` existen, pero no lo son)."""
    try:
        "a".encode(name)                                  # con un texto vacío Python ni siquiera busca la codificación
        return True
    except (LookupError, UnicodeError, TypeError, ValueError):
        return False


def _side_errors(name: str, side) -> list[str]:
    """Lo que haría caer la corrida de un lado. Un lado sin ``cmd`` no entra aquí: ``run_parity`` lo cuenta como omitido."""
    if not isinstance(side, dict):
        return []
    errs = []
    enc = side.get("encoding")
    if enc is not None and not (isinstance(enc, str) and _text_encoding(enc)):
        errs.append(texto("parity_runner.side_errors.lado_encoding_no_es_una", name=name, enc=repr(enc)))
    limit = side.get("timeout")
    if limit is not None and not isinstance(limit, (int, float)):
        errs.append(texto("parity_runner.side_errors.lado_timeout_debe_ser_un", name=name))
    if "cwd" in side and not isinstance(side["cwd"], str):
        errs.append(texto("parity_runner.side_errors.lado_cwd_debe_ser_un", name=name))
    if side.get("env") and not isinstance(side["env"], dict):
        errs.append(texto("parity_runner.side_errors.lado_env_debe_ser_un", name=name))
    return errs


def load_parity(path: str | os.PathLike) -> dict:
    """Lee y valida ``parity.json``. Todo lo que está mal sale junto en un ``ValueError`` de una sola línea.

    El mensaje no nombra el archivo: quien lo muestra (``encorelab parity``) ya pone la ruta delante.
    """
    try:
        data = json.loads(Path(path).read_bytes())      # desde bytes: acepta UTF-8 con BOM y UTF-16 (PowerShell 5.1)
    except json.JSONDecodeError as e:
        raise ValueError(texto("parity_runner.load_parity.no_es_json_valido_linea",
              lineno=e.lineno, colno=e.colno, msg=e.msg)) from e
    except (UnicodeDecodeError, ValueError) as e:
        raise ValueError(texto("parity_runner.load_parity.no_es_json_valido_no", e=e)) from e
    if not isinstance(data, dict):
        raise ValueError(texto("parity_runner.load_parity.debe_ser_un_objeto_json"))
    errs = []
    if data.get("schema") not in (None, "encorelab.parity/1"):
        errs.append(texto("parity_runner.load_parity.schema_no_soportado", schema=data.get('schema')))
    sides = data.get("sides")
    if not isinstance(sides, dict) or not sides:
        errs.append(texto("parity_runner.load_parity.sides_debe_definir_al_menos"))
        sides = {}
    for side_name, side in sides.items():
        errs += _side_errors(side_name, side)
    scenarios = data.get("scenarios", [])
    if not isinstance(scenarios, list):
        errs.append(texto("parity_runner.load_parity.scenarios_debe_ser_una_lista"))
        scenarios = []
    ids = set()
    for n, s in enumerate(scenarios, 1):
        if not isinstance(s, dict):
            errs.append(texto("parity_runner.load_parity.el_escenario_n_o_debe", n=n))
            continue
        sid = s.get("id")
        if isinstance(sid, (dict, list)):
            errs.append(texto("parity_runner.load_parity.el_escenario_n_o_tiene", n=n))
            continue
        if "id" not in s or "input" not in s or "expect" not in s:
            errs.append(texto("parity_runner.load_parity.escenario_incompleto_requiere_id_input", id=s.get('id', '?')))
        if sid in ids:
            errs.append(texto("parity_runner.load_parity.id_de_escenario_duplicado", sid=sid))
        ids.add(sid)
        for key in ("claims", "sides"):
            value = s.get(key)
            if isinstance(value, str):
                s[key] = [value]                          # un solo nombre escrito sin lista: vale igual
            elif value is None and key in s:
                s[key] = []                               # «null» es lo mismo que no ponerlo
            elif value is not None and not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
                errs.append(texto("parity_runner.load_parity.escenario_debe_ser_una_lista", sid=sid, key=key))
        only = s.get("sides")
        if isinstance(only, list) and only and sides and not any(x in sides for x in only if isinstance(x, str)):
            # nunca correría: antes de avisarlo aquí, en una corrida completa contaba como fallo sin explicación
            errs.append(texto("parity_runner.load_parity.escenario_sides_nombra_y_los",
                  sid=sid, map=', '.join(map(str, only)), sides=', '.join(sides)))
    if errs:
        raise ValueError("; ".join(errs))
    return data


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def subset_diff(expect, actual, path: str = "") -> list[str]:
    """Diferencias de ``expect`` contra ``actual`` (expect ⊆ actual)."""
    if isinstance(expect, dict):
        if not isinstance(actual, dict):
            return [texto("parity_runner.subset_diff.se_esperaba_objeto_llego", dato=path or '.',
                name=type(actual).__name__)]
        out = []
        for k, v in expect.items():
            if k not in actual:
                out.append(texto("parity_runner.subset_diff.ausente", path=path, k=k))
            else:
                out += subset_diff(v, actual[k], f"{path}.{k}")
        return out
    if not _same(expect, actual):
        return [texto("parity_runner.subset_diff.esperado_obtenido",
              dato=path or '.', dumps=json.dumps(expect, ensure_ascii=False), dumps2=json.dumps(actual, ensure_ascii=False))]
    return []


# ------------------------------------------------------------------ procesos externos
# Lo usan la paridad y los Fiscales (review.py). Cuatro cosas que en Windows no salen solas:
#   1. CreateProcess solo completa «.exe». `npx`, `codex` o `claude` instalados con npm son «.cmd»: hay que lanzar
#      la ruta que encuentra shutil.which, no el nombre.
#   2. Sin `encoding`, Python 3.9 a 3.14 lee y escribe las tuberías con la página de códigos (cp1252), y los
#      programas de hoy hablan UTF-8. Aquí las tuberías van en bytes y se convierten a mano: así el texto que
#      se envía llega idéntico (sin cambiar «\n» por «\r\n») y una salida ilegible nunca detiene el comando.
#   3. Al vencer el plazo, matar el «.cmd» deja vivo al `node.exe` que hay debajo, con las tuberías abiertas.
#   4. `communicate(input)` escribe toda la entrada antes de empezar a contar el plazo (ver `_feed`).


def _pathext() -> list[str]:
    return [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(";") if e]


def _with_pathext(exe: str, pathext: list[str] | None = None) -> str:
    """``exe`` con la extensión ejecutable que le falte (``codex`` → ``codex.cmd``). Solo tiene sentido en Windows.

    npm deja juntos ``codex`` (un script de sh) y ``codex.cmd``; Python 3.12.0 devolvía el primero, que Windows
    no sabe ejecutar. También sirve para ``cmd: ["run"]`` cuando en la carpeta del lado lo que hay es ``run.cmd``.
    """
    exts = _pathext() if pathext is None else pathext
    if os.path.splitext(exe)[1].lower() in [e.lower() for e in exts]:
        return exe
    for ext in exts:
        if os.path.isfile(exe + ext):
            return exe + ext
    return exe


def resolve_executable(name: str, path: str | None = None) -> str | None:
    """Ruta completa del ejecutable ``name``, que es lo que hay que pasarle a subprocess; None si no está.

    ``path`` reemplaza al PATH del entorno (para buscar con el PATH que va a recibir el proceso hijo).
    """
    exe = shutil.which(str(name), path=path)
    if not exe:
        return None
    if os.name == "nt":
        exe = _with_pathext(exe)
    return os.path.abspath(exe)


def _decode(raw: bytes | None, encoding: str | None = None, windows: bool | None = None, ansi: str = "mbcs") -> str:
    """Salida de un proceso como texto, con saltos «\\n».

    Con ``encoding`` (la clave ``encoding`` de un lado de ``parity.json``) se lee en esa codificación. Sin ella se lee
    como UTF-8; si no lo es y estamos en Windows, con la página de códigos del sistema (``ansi``), que es en la que
    escriben por una tubería una JVM o un programa nativo (así leía la 1.4). Lo que no se pueda leer queda como
    U+FFFD, no como error.
    """
    raw = raw or b""
    windows = os.name == "nt" if windows is None else windows
    # Una codificación que Python no conoce, o que no es de texto, se trata como si no se hubiera indicado
    # (``load_parity`` ya la rechaza en ``parity.json``; esto es para quien llame a ``run_captured`` directamente).
    enc = encoding if encoding and _text_encoding(encoding) else None
    try:
        text = raw.decode(enc or "utf-8")
    except UnicodeError:
        try:
            text = raw.decode(enc or (ansi if windows else "utf-8"), errors="replace")
        except (LookupError, UnicodeError):               # «mbcs» solo existe en Windows; algún códec no admite «replace»
            text = raw.decode("utf-8", errors="replace")
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _kill_group(proc: subprocess.Popen) -> None:
    """macOS y Linux: termina el grupo de procesos que encabeza ``proc`` (arrancó con ``start_new_session``).

    No se pregunta antes con ``getpgid``: en macOS falla si el lanzador ya terminó y sigue sin recoger, que es justo
    cuando queda vivo solo el programa real. ``killpg`` con el número de un proceso que no encabeza un grupo no hace
    nada (da error y se ignora). Un proceso ya recogido no se toca: su número pudo pasar a otro.
    """
    if os.name == "nt" or proc.returncode is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, AttributeError):
        pass


def _kill_tree(proc: subprocess.Popen) -> None:
    """Termina el proceso y también a sus hijos (ver el punto 3 de arriba).

    Windows: ``taskkill /T``. En los demás el proceso arranca en su propio grupo (``run_captured``) y se termina el
    grupo entero: un CLI instalado con npm es un lanzador que arranca el programa real, y sin esto el programa real
    seguía corriendo después del plazo.
    """
    _kill_group(proc)
    if os.name == "nt":
        taskkill = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe")
        try:
            subprocess.run([taskkill if os.path.isfile(taskkill) else "taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proc.kill()
        proc.wait(timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass


def _feed(pipe, data: bytes) -> None:
    """Escribe la entrada del proceso y cierra la tubería. Corre en un hilo aparte.

    En Windows ``communicate(input)`` escribe la entrada entera antes de empezar a vigilar el plazo. Si el programa
    no la lee (un CLI que se queda esperando otra cosa) y el texto pasa del búfer de la tubería (4 KB), esa
    escritura no vuelve nunca y el ``timeout`` no se cumple. Con el hilo, el plazo corre desde el principio.
    """
    try:
        pipe.write(data)
    except (OSError, ValueError):
        pass                                              # el proceso terminó, o lo terminamos, sin leerlo todo
    finally:
        try:
            pipe.close()
        except (OSError, ValueError):
            pass


def _forward_termination(proc: subprocess.Popen):
    """Mientras ``proc`` corre, si a encorelab lo terminan (SIGTERM), se cierra su terminal (SIGHUP) o alguien pulsa
    Ctrl+\\ (SIGQUIT), ``proc`` y sus hijos terminan con él. Devuelve la función que deja las señales como estaban.

    El proceso arranca en su propia sesión para poder terminar su grupo entero al vencer el plazo. Por eso ya no le
    llegan las señales que recibe el grupo de encorelab, y sin esto un fiscal o un lado seguiría corriendo solo
    después de cancelar el comando (en la 1.4 terminaban juntos). Ctrl+C no pasa por aquí: llega como
    ``KeyboardInterrupt`` y ``run_captured`` ya termina el grupo. Contra un SIGKILL no hay nada que hacer.

    Solo en macOS y Linux y solo desde el hilo principal (Python no deja fijar señales desde otro). Una señal que
    quien lanzó encorelab mandó ignorar (``nohup``) se sigue ignorando.
    """
    if os.name == "nt" or threading.current_thread() is not threading.main_thread():
        return lambda: None
    previous: dict = {}

    def handler(signum, frame):
        _kill_group(proc)
        old = previous.get(signum, signal.SIG_DFL)
        signal.signal(signum, old)
        if callable(old):
            old(signum, frame)                            # quien usa encorelab como biblioteca tenía su propio manejador
        else:
            os.kill(os.getpid(), signum)                  # y ahora sí: termina como habría terminado sin nosotros

    for name in ("SIGTERM", "SIGHUP", "SIGQUIT"):
        sig = getattr(signal, name, None)
        try:
            old = None if sig is None else signal.getsignal(sig)
            if old is None or old == signal.SIG_IGN:      # None: la fijó código que no es Python; no se toca
                continue
            signal.signal(sig, handler)
            previous[sig] = old
        except (OSError, ValueError, TypeError):
            continue

    def restore() -> None:
        for sig, old in previous.items():
            try:
                if signal.getsignal(sig) is handler:      # si alguien la cambió mientras tanto, manda lo suyo
                    signal.signal(sig, old)
            except (OSError, ValueError, TypeError):
                pass
    return restore


def run_captured(argv: list[str], cwd: str | os.PathLike | None = None, env: dict | None = None,
                 stdin_text: str | None = None, timeout: float | None = None,
                 encoding: str | None = None) -> tuple[int, str, str]:
    """Ejecuta ``argv`` sin shell y devuelve ``(código de salida, stdout, stderr)`` como texto.

    ``argv[0]`` debe ser una ruta ya resuelta (``resolve_executable``). ``stdin_text`` se entrega en UTF-8 tal
    cual por la entrada estándar; sin él, el proceso recibe una entrada vacía en vez de heredar la del terminal.

    En macOS y Linux el proceso arranca en su propia sesión, sin terminal: no puede pedir nada por ``/dev/tty``
    (un programa que lo intente falla enseguida en vez de quedarse esperando) y termina junto con sus hijos si vence
    el plazo, si se interrumpe con Ctrl+C o si terminan a encorelab (ver ``_forward_termination``).

    Lanza ``OSError`` si el proceso no arranca y ``subprocess.TimeoutExpired`` si no termina en ``timeout``
    segundos (con lo que alcanzó a escribir, ya como texto, en ``.output`` y ``.stderr``).
    """
    data = None if stdin_text is None else stdin_text.encode("utf-8", errors="replace")
    proc = subprocess.Popen([str(a) for a in argv], cwd=None if cwd is None else str(cwd), env=env,
                            stdin=subprocess.DEVNULL if data is None else subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=os.name != "nt")      # grupo propio: ver _kill_tree
    restore = _forward_termination(proc)
    try:
        if data is not None:
            feeder = threading.Thread(target=_feed, args=(proc.stdin, data), daemon=True)
            proc.stdin = None                             # la tubería queda a cargo del hilo: communicate() no la toca
            feeder.start()
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            _kill_tree(proc)
            out, err = exc.output, exc.stderr             # POSIX: lo leído hasta ahora
            try:
                out, err = proc.communicate(timeout=5)    # y lo que quedaba en las tuberías
            except (subprocess.TimeoutExpired, OSError, ValueError):
                pass                                      # un nieto sigue vivo con la tubería abierta: basta con lo anterior
            raise subprocess.TimeoutExpired(argv, timeout, output=_decode(out, encoding),
                                            stderr=_decode(err, encoding)) from None
        except BaseException:                             # Ctrl+C incluido: no dejar al hijo corriendo
            _kill_tree(proc)
            raise
    finally:
        restore()
    return proc.returncode, _decode(out, encoding), _decode(err, encoding)


# ------------------------------------------------------------------ lados
_PYTHONS = ("python3", "python")


def _child_env(side: dict) -> dict:
    """Entorno del lado: el actual, más su ``env``, más UTF-8 para Python si el lado no dice otra cosa."""
    own = {(str(k).upper() if os.name == "nt" else str(k)): str(v) for k, v in (side.get("env") or {}).items()}
    env = {**os.environ, **own}
    if "PYTHONIOENCODING" not in own:
        env["PYTHONIOENCODING"] = "utf-8"
    return env


def _find(name: str, cwd: Path, path: str | None) -> str | None:
    """Ejecutable de un lado. Un nombre suelto se busca en el PATH y, si no está, en la carpeta del lado. Una ruta
    relativa se busca desde la carpeta del lado (así lo hacía POSIX; Windows partía de la carpeta del kernel)."""
    if os.path.isabs(name):
        candidates = [name]
    elif os.path.dirname(name):
        candidates = [os.path.join(str(cwd), name), name]
    else:
        exe = resolve_executable(name, path)
        if exe:
            return exe
        candidates = [os.path.join(str(cwd), name)]
    for cand in candidates:
        if os.name == "nt":
            cand = _with_pathext(cand)
        if os.path.isfile(cand):
            return os.path.abspath(cand)                  # abspath y no resolve(): no seguir el enlace de un venv
    return None


def _is_store_alias(exe: str, windows: bool | None = None) -> bool:
    """``python.exe`` y ``python3.exe`` de ``…\\Microsoft\\WindowsApps``: sin el Python de la Store instalado son un
    aviso que sale con código 9009. Vienen en el PATH de Windows 10 y 11, así que ``python3`` casi siempre «está»."""
    if not (os.name == "nt" if windows is None else windows):
        return False
    return "windowsapps" in exe.lower().replace("/", "\\").split("\\")


def _python_runs(exe: str) -> bool:
    try:
        return subprocess.run([exe, "-c", "pass"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _python_ok(exe: str | None) -> bool:
    return bool(exe) and (not _is_store_alias(exe) or _python_runs(exe))


def _resolve_side(side: dict, base: Path) -> tuple[str | None, str | None]:
    """``(ejecutable, aviso)`` de un lado. Sin ejecutable el lado no se puede correr.

    ``python3`` no existe en un Windows con el instalador de python.org, y ``python`` no existe en muchos macOS y
    Linux. Si el lado pide uno y no está, se prueba el otro y al final el Python que corre encorelab; el aviso lo
    cuenta. Un Python que sí está en el PATH nunca se cambia: puede tener paquetes que el del kernel no tiene.
    """
    name = str(side["cmd"][0])
    path = _child_env(side).get("PATH")
    exe = _find(name, base / side.get("cwd", "."), path)
    key = name.lower()[:-4] if name.lower().endswith(".exe") else name.lower()
    if key not in _PYTHONS:
        return exe, None
    if _python_ok(exe):
        return exe, None
    other = _PYTHONS[1 - _PYTHONS.index(key)]
    alt = resolve_executable(other, path)
    if _python_ok(alt):
        return alt, texto("parity_runner.resolve_side.no_esta_disponible_se_uso", name=name, other=other)
    if sys.executable:
        return sys.executable, texto("parity_runner.resolve_side.no_esta_disponible_se_uso_2", name=name)
    return None, None


def _run_side(side: dict, base: Path, payload: dict, exe: str | None = None) -> tuple[dict | None, str | None, float]:
    cmd = [str(c) for c in side["cmd"]]
    cwd = base / side.get("cwd", ".")
    limit = side.get("timeout", TIMEOUT_S)
    if exe is None:
        exe = _resolve_side(side, base)[0]
    if exe is None:
        return None, texto("parity_runner.run_side.comando_no_encontrado", cmd=cmd[0]), 0.0
    if not cwd.is_dir():
        return None, texto("parity_runner.run_side.carpeta_no_encontrada", cwd=side.get('cwd', '.')), 0.0
    t0 = time.perf_counter()
    try:
        # La entrada va en ASCII (los demás caracteres como \\uXXXX, que todo lector de JSON entiende): así da igual
        # con qué codificación lea su entrada el programa del lado (una JVM en Windows lee en la página del sistema).
        enc = side.get("encoding") if isinstance(side.get("encoding"), str) else None
        code, stdout, stderr = run_captured([exe, *cmd[1:]], cwd=cwd, env=_child_env(side),
                                            stdin_text=json.dumps(payload, ensure_ascii=True), timeout=limit,
                                            encoding=enc)
    except subprocess.TimeoutExpired:
        return None, texto("parity_runner.run_side.timeout_s", limit=limit), 0.0
    except (OSError, ValueError) as e:                    # existe pero no arranca: sin permiso, formato inválido…
        return None, texto("parity_runner.run_side.no_se_pudo_iniciar", cmd=cmd[0], e=e), 0.0
    ms = (time.perf_counter() - t0) * 1000
    if code != 0:
        return None, texto("parity_runner.run_side.exit", code=code, stderr=stderr.strip()[:300]), ms
    try:
        out = json.loads(stdout)
    except json.JSONDecodeError:
        return None, texto("parity_runner.run_side.salida_no_es_json", stdout=stdout.strip()[:200]), ms
    return out, None, ms


def run_parity(spec: dict, base: str | os.PathLike, sides: list[str] | None = None, claims: list | None = None) -> dict:
    """Corre los escenarios en los lados pedidos (``sides``; sin él, todos los de ``parity.json``).

    ``ok`` exige que corran todos los lados pedidos y que pasen todos los escenarios. ``reasons`` dice por qué no.
    """
    base = Path(base)
    wanted = list(dict.fromkeys(sides)) if sides else list(spec["sides"])
    available, skipped, exes, fallback = [], {}, {}, {}
    for name in wanted:
        side = spec["sides"].get(name)
        if side is None:
            skipped[name] = texto("parity_runner.run_parity.lado_no_definido_en_parity")
            continue
        cmd = side.get("cmd") if isinstance(side, dict) else None
        if not isinstance(cmd, list) or not cmd:
            skipped[name] = texto("parity_runner.run_parity.lado_sin_cmd_una_lista")
            continue
        exe, note = _resolve_side(side, base)
        if exe is None:
            skipped[name] = texto("parity_runner.run_parity.ejecutable_no_disponible", cmd=cmd[0])
            continue
        available.append(name)
        exes[name] = exe
        if note:
            fallback[name] = note
    results = []
    not_applicable = []
    for sc in spec.get("scenarios", []):
        row = {"id": sc["id"], "title": str(sc.get("title") or ""), "claims": sc.get("claims") or [], "sides": {}}
        outputs = {}
        only = sc.get("sides")  # cambio intencional (ruta rebuild): el escenario aplica solo a esos lados
        if isinstance(only, str):
            only = [only]
        # Corrida de un lado (--side) y el escenario es de otro lado de parity.json: no aplica, no cuenta como fallo.
        # En una corrida completa nada queda fuera: un escenario que no corre en ningún lado sigue siendo un fallo.
        if only and sides and not any(n in only for n in wanted) and any(n in only for n in spec["sides"]):
            not_applicable.append(sc["id"])
            continue
        for name in available:
            if only and name not in only:
                continue
            out, err, ms = _run_side(spec["sides"][name], base, sc["input"], exes[name])
            if err:
                row["sides"][name] = {"passed": False, "error": err, "ms": round(ms, 1)}
                continue
            diffs = subset_diff(sc["expect"], out)
            row["sides"][name] = {"passed": not diffs, "diffs": diffs, "ms": round(ms, 1)}
            outputs[name] = out
        # divergencia entre lados en las claves esperadas (aunque ambos fallen igual)
        if len(outputs) >= 2:
            names = list(outputs)
            ref = outputs[names[0]]
            if isinstance(sc["expect"], dict) and isinstance(ref, dict):
                ref = {k: ref[k] for k in sc["expect"] if k in ref}
            # si la respuesta o lo esperado no son objetos (una lista, un número), se compara la respuesta entera
            row["divergent"] = [n for n in names[1:] if subset_diff(ref, outputs[n])]
        if not row["sides"]:
            row["error"] = texto("parity_runner.run_parity.no_corrio_en_ningun_lado")       # su lado se omitió, o sus 'sides' no nombran ninguno
        row["passed"] = bool(row["sides"]) and all(v["passed"] for v in row["sides"].values())
        results.append(row)

    covered = sorted({c for sc in spec.get("scenarios", []) for c in sc.get("claims") or []})
    coverage = None
    if claims is not None:
        behavioral = [c for c in claims if c.kind in ("business_rule", "requirement", "state_machine", "flow", "contract")
                      and c.confidence != "gap" and c.status != "superseded"]
        ids = {c.id for c in behavioral}
        known = {c.id for c in claims}
        coverage = {
            "behavioral_claims": len(ids),
            "covered": sorted(ids & set(covered)),
            "uncovered": sorted(ids - set(covered)),
            "unknown_refs": sorted(set(covered) - known),
            "ratio": round(len(ids & set(covered)) / len(ids), 3) if ids else None,
        }
    passed = sum(1 for r in results if r["passed"])
    failed = len(results) - passed
    # Por qué la paridad no está en verde. Un lado que no corrió es un fallo aunque el otro pase todo:
    # sin él no se comparó nada (es lo que pasa en un Windows sin `python3` o en un equipo sin `node`).
    reasons = [texto("parity_runner.run_parity.lado_omitido", n=n, why=why) for n, why in skipped.items()]
    if not wanted:
        reasons.append(texto("parity_runner.run_parity.parity_json_no_define_ningun"))
    if failed:
        reasons.append(count(len(results), texto("parity_runner.run_parity.de_un_escenario_falla", failed=failed),
                             texto("parity_runner.run_parity.de_escenarios_fallan", failed=failed, n_results=len(results))))
    return {
        "schema": "encorelab.parity-report/1",
        "ran_at": now_iso(),
        "sides_run": available,
        "sides_skipped": skipped,
        "sides_requested": list(wanted) if sides else None,       # None: se pidieron todos los de parity.json
        "partial": bool(sides) and any(n not in wanted for n in spec["sides"]),   # corrida de un solo lado (--side)
        "sides_fallback": fallback,
        "not_applicable": not_applicable,
        "scenarios": len(results),
        "passed": passed,
        "failed": failed,
        "ok": bool(available) and not reasons,
        "reasons": reasons,
        "coverage": coverage,
        "results": results,
    }


def render_parity_report(report: dict, path: str | os.PathLike) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    sides = report["sides_run"]
    partial = texto("parity_runner.render_parity_report.comprobacion_parcial") if report.get("partial") else ""       # que nadie la lea como la paridad completa
    mark = "✅" if report["ok"] else "❌"
    where = ", ".join(sides) or texto("parity_runner.render_parity_report.ningun_lado")
    lines = [texto("parity_runner.render_parity_report.informe_de_paridad"), "",
        texto("parity_runner.render_parity_report.generado_por_encorelab_parity_el",
          ran_at=report['ran_at']), "",
             count(report["scenarios"],
                   texto("parity_runner.render_parity_report.resultado_un_escenario",
                         dato=mark, partial=partial, passed=report["passed"], dato2=where),
                   texto("parity_runner.render_parity_report.resultado_escenarios_pasan_en",
                         dato=mark, partial=partial, passed=report["passed"], scenarios=report["scenarios"], dato2=where))]
    for n, why in report["sides_skipped"].items():
        lines.append(texto("parity_runner.render_parity_report.lado_omitido", n=n, why=why))
    if report["sides_skipped"]:
        lines.append(texto("parity_runner.render_parity_report.la_paridad_no_pasa_mientras"))
    for n, note in (report.get("sides_fallback") or {}).items():
        lines.append(texto("parity_runner.render_parity_report.lado", n=n, note=note))
    if report.get("partial"):
        lines.append(texto("parity_runner.render_parity_report.corrida_parcial_solo_para_la",
              dato=', '.join(report.get('sides_requested') or sides)))
    if report.get("not_applicable"):
        lines.append(texto("parity_runner.render_parity_report.escenarios_del_otro_lado_que")
                     + ", ".join(f"`{i}`" for i in report["not_applicable"]))
    cov = report.get("coverage")
    if cov:
        r = f"{cov['ratio'] * 100:.0f}%" if cov["ratio"] is not None else texto("parity_runner.render_parity_report.n_d")
        lines += ["", texto("parity_runner.render_parity_report.cobertura_de_claims_de_comportamiento"), "",
                  texto("parity_runner.render_parity_report.cubiertas_por_algun_escenario",
                        n_covered=len(cov['covered']), behavioral_claims=cov['behavioral_claims'], r=r)]
        if cov["uncovered"]:
            lines.append(texto("parity_runner.render_parity_report.sin_escenario") + ", ".join(f"`{c}`" for c in cov["uncovered"]))
        if cov["unknown_refs"]:
            lines.append(texto("parity_runner.render_parity_report.escenarios_que_citan_claims_inexistentes") + ", ".join(f"`{c}`" for c in cov["unknown_refs"]))
    lines += ["", texto("parity_runner.render_parity_report.escenarios"), "",
        texto("parity_runner.render_parity_report.id_escenario_claims") + " | ".join(sides) + " |",
              "|---|---|---|" + "---|" * len(sides)]
    for r in report["results"]:
        cells = []
        for n in sides:
            s = r["sides"].get(n)
            # sin resultado en un lado que sí corrió: el escenario es solo del otro lado (su clave `sides`)
            cells.append("n/a" if s is None else "✅" if s.get("passed") else "❌")
        lines.append(f"| {r['id']} | {r['title']} | {', '.join(r['claims'])} | " + " | ".join(cells) + " |")
    fails = [r for r in report["results"] if not r["passed"]]
    if fails:
        lines += ["", texto("parity_runner.render_parity_report.fallos"), ""]
        for r in fails:
            lines.append(f"### {r['id']} — {r['title']}")
            if r.get("error"):
                lines.append(f"- {r['error']}")
            for n, s in r["sides"].items():
                if not s.get("passed"):
                    lines.append(f"- **{n}**: {s.get('error') or '; '.join(s.get('diffs', []))}")
            if r.get("divergent"):
                lines.append(texto("parity_runner.render_parity_report.divergen_del_primer_lado",
                      divergent=', '.join(r['divergent'])))
            lines.append("")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
