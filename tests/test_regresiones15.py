"""Regresiones de la 1.5 frente a la 1.4, una por arreglo (las letras son las de la revisión final).

a. ``parity.json`` se lee desde bytes (BOM, UTF-16) y sus errores son una línea con código de salida 2.
b. Una paridad con ``--side`` es parcial: no pasa la entrega, y los escenarios del otro lado no cuentan como fallo.
c. Las hipótesis ``parity.*`` no se miden con un lado omitido ni con una corrida parcial.
d. Una evidencia sellada por la 1.4 sigue verificando si el archivo no cambió.
e. Las unidades con tramos vacíos o «.» se renderizan en la misma carpeta que en la 1.4.
f. Los lados reciben JSON en ASCII y su salida se lee como UTF-8, o con la codificación que declaren.
g. Al vencer el plazo termina el proceso con todos sus hijos, y también si terminan a encorelab.
h. El hook revisa ``file_path`` y ``notebook_path``, los enlaces duros fuera del proyecto y un ``tool_name`` raro.
i. Los JSON que edita la persona (config, brief, estado) se leen desde bytes.
j. En Windows, «\\» en la ruta de una evidencia siempre separa carpetas.

Cada prueba ejerce el comportamiento real (procesos de verdad, archivos escritos byte a byte) y falla si se deshace
el arreglo que cubre. Nada de esto llama a un CLI real ni toca la carpeta de usuario (ver ``conftest``).
"""
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import encorelab
from encorelab import ENCORE_DIR, cli, hypothesis as hy, review
from encorelab.brief import TEMPLATE
from encorelab.claims.model import Claim, Evidence, hash_lines
from encorelab.claims.store import ClaimStore
from encorelab.claims.verify import check_evidence, split_lines, verify_claims
from encorelab.hooks import check_policy
from encorelab.parity import runner
from encorelab.parity.runner import load_parity, run_parity
from encorelab.render.markdown import render_units, unit_dirs
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

REPO = Path(encorelab.__file__).resolve().parent.parent
POSIX = os.name != "nt"

# ------------------------------------------------------------------ programas de prueba
# Lado de paridad: devuelve lo que recibió y qué lado es. Con un tercer argumento, guarda ahí la entrada tal cual.
LADO = r'''
import json, sys
entrada = sys.stdin.buffer.read()
if len(sys.argv) > 2:
    with open(sys.argv[2], "wb") as fh:
        fh.write(entrada)
salida = json.dumps({"eco": json.loads(entrada.decode("utf-8")), "lado": sys.argv[1]}, ensure_ascii=False)
sys.stdout.buffer.write(salida.encode("utf-8"))
'''

# Lado que escribe en la codificación que le pidan (una JVM o un programa nativo en Windows no escriben UTF-8).
LADO_CODIFICADO = r'''
import sys
sys.stdin.buffer.read()
sys.stdout.buffer.write('{"nombre": "Muñoz", "saldo": "10 £"}'.encode(sys.argv[1]))
'''

# El «programa real» que queda debajo de un lanzador: no termina solo y deja un latido en un archivo, sin vaciarlo
# nunca (así no se confunde un archivo a medio escribir con un proceso muerto). Se rinde a los 30 s.
NIETO = r'''
import os, sys, time
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | getattr(os, "O_BINARY", 0))
fin = time.time() + 30
n = 0
while time.time() < fin:
    n += 1
    os.lseek(fd, 0, 0)
    os.write(fd, ("%012d" % n).encode("ascii"))
    time.sleep(0.05)
'''

# Lanzador que arranca el programa real y termina él: el programa real queda solo, con las tuberías abiertas.
LANZADOR_QUE_SE_VA = "import subprocess, sys\nsubprocess.Popen([sys.executable] + sys.argv[1:])\n"

# Lanzador que espera al programa real (lo que hace un `.cmd` de npm, o un guion de sh sin `exec`).
LANZADOR_QUE_ESPERA = "import subprocess, sys\nsys.exit(subprocess.call([sys.executable] + sys.argv[1:]))\n"

# encorelab esperando a un proceso: lo que corre mientras trabaja un fiscal o un lado de la paridad.
KERNEL_ESPERANDO = r'''
import resource, signal, sys
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))     # SIGQUIT no deja un volcado de memoria en el equipo
for nombre in ("SIGTERM", "SIGHUP", "SIGQUIT"):      # como en una terminal normal, aunque la suite corra con nohup
    signal.signal(getattr(signal, nombre), signal.SIG_DFL)
signal.signal(signal.SIGINT, signal.default_int_handler)
from encorelab.parity import runner
runner.run_captured([sys.executable] + sys.argv[1:], timeout=60)
'''

# Fiscal que cuenta en qué sesión corre y si tiene terminal.
FISCAL_SESION = r'''
import json, os, sys
prompt = sys.stdin.buffer.read().decode("utf-8")
try:
    os.close(os.open("/dev/tty", os.O_RDWR))
    terminal = True
except OSError:
    terminal = False
fila = {"claim_id": "C-1", "verdict": "supported", "reason": prompt, "sid": os.getsid(0), "pid": os.getpid(),
        "pgid": os.getpgrp(), "terminal": terminal}
sys.stdout.buffer.write(json.dumps([fila]).encode("utf-8"))
'''

ESCENARIOS = [
    {"id": "P-001", "title": "Ñandú: los dos lados", "claims": ["C-a-001"], "input": {"n": 1}, "expect": {"eco": {"n": 1}}},
    {"id": "P-002", "title": "regla nueva, solo en la versión nueva", "sides": ["target"], "input": {"n": 2},
     "expect": {"lado": "target"}},
    {"id": "P-003", "title": "regla vieja, solo en el legado", "sides": ["legacy"], "input": {"n": 3},
     "expect": {"lado": "legacy"}},
]


def _guion(path: Path, source: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    return path


def _spec(folder: Path, scenarios=None) -> dict:
    lado = _guion(folder / "lado.py", LADO)
    return {"schema": "encorelab.parity/1",
            "sides": {"legacy": {"cmd": [sys.executable, str(lado), "legacy"]},
                      "target": {"cmd": [sys.executable, str(lado), "target"]}},
            "scenarios": json.loads(json.dumps(ESCENARIOS if scenarios is None else scenarios))}


def _guardar(path: Path, data, encoding: str = "utf-8") -> Path:
    """JSON escrito byte a byte en la codificación pedida (``utf-8-sig`` pone BOM, ``utf-16`` es BOM más UTF-16)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(data, ensure_ascii=False, indent=1).encode(encoding))
    return path


def _leer(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _kernel(*args: str, cwd=None) -> subprocess.CompletedProcess:
    """El kernel como lo corre una persona: un proceso aparte, con su código de salida y su salida de error."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, "-m", "encorelab", *args], cwd=None if cwd is None else str(cwd), env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _latido(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii", errors="replace").strip()
    except OSError:
        return ""


def _esperar(condicion, segundos: float) -> bool:
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if condicion():
            return True
        time.sleep(0.05)
    return bool(condicion())


def _se_detuvo(path: Path, plazo: float = 6.0) -> bool:
    """¿Dejó de correr el programa que deja su latido en ``path``? (escribe veinte veces por segundo).

    Se le da un margen para terminar de morir: en Windows ``taskkill`` puede volver un instante antes de que el
    proceso desaparezca. Si sigue vivo (dura 30 s), el latido no para y esto devuelve False.
    """
    fin = time.monotonic() + plazo
    while True:
        antes = _latido(path)
        time.sleep(0.6)
        if _latido(path) == antes:
            return True
        if time.monotonic() >= fin:
            return False


def _comando(bindir: Path, name: str, *argv: str) -> Path:
    """Deja en ``bindir`` el comando ``name``, que corre ``argv`` con este Python y espera a que termine.

    Es un lanzador de verdad: en Windows un ``.cmd`` (lo que instala npm) y en los demás un guion de sh que no usa
    ``exec``. El lanzador y el programa real son dos procesos distintos.
    """
    bindir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        launcher = bindir / (name + ".cmd")
        line = '@echo off\r\n"{}" {} %*\r\n'.format(sys.executable, " ".join('"{}"'.format(a) for a in argv))
    else:
        launcher = bindir / name
        line = '#!/bin/sh\n{} {} "$@"\n'.format(shlex.quote(sys.executable), " ".join(shlex.quote(str(a)) for a in argv))
    launcher.write_bytes(line.encode("utf-8"))
    if os.name != "nt":
        launcher.chmod(0o755)
    return launcher


def _en_entrega(root: Path, route: str = "shift") -> None:
    """Proyecto con el ciclo en la fase de entrega de una ruta con paridad obligatoria."""
    assert run_cli(root, "init", "--bare") == 0
    sm = StateMachine(root)
    sm.state.update(route=route, phase="entrega")
    sm.save()


def _paridad_en_la_compuerta(root: Path) -> list:
    """Lo que la compuerta de entrega dice de la paridad (vacío: la paridad no frena la entrega)."""
    return [r for r in StateMachine(root).gate_report(None, None) if "parid" in r.lower() or "parity" in r.lower()]


# ------------------------------------------------------------------ a. parity.json desde bytes; errores de una línea
@pytest.mark.parametrize("codificacion", ["utf-8-sig", "utf-16", "utf-16-le", "utf-16-be"])
def test_a_parity_json_con_bom_o_en_utf16_se_lee_igual(tmp_path, codificacion):
    """Lo que dejan el Bloc de notas y PowerShell 5.1 (`>` y Set-Content): la 1.4 terminaba en una traza."""
    spec = _spec(tmp_path)
    path = _guardar(tmp_path / "parity.json", spec, codificacion)
    assert load_parity(path) == spec                                   # con la Ñ del título intacta
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "parity", "--file", str(path)) == 0
    rep = _leer(tmp_path / ENCORE_DIR / "parity-report.json")
    assert rep["ok"] is True and rep["passed"] == rep["scenarios"] == 3 and rep["results"][0]["title"].startswith("Ñandú")


def _incompleto(spec):
    del spec["scenarios"][0]["input"]


def _lado_que_no_existe(spec):
    spec["scenarios"][1]["sides"] = ["targte"]


MAL_ESCRITOS = {
    "json cortado": (lambda spec: None, b'{"sides": {"legacy": ', "no es JSON válido"),
    "bytes que no son texto": (lambda spec: None, b"\xff\xfe\xff\xfe\xff", "no es JSON válido"),
    "una lista": (lambda spec: None, b"[]", "debe ser un objeto JSON"),
    "sin input": (_incompleto, None, "escenario incompleto: P-001"),
    "sin lados": (lambda spec: spec.update(sides={}), None, "'sides' debe definir"),
    "escenarios que no son lista": (lambda spec: spec.update(scenarios={"id": "P-001"}), None, "'scenarios' debe ser una lista"),
    "escenario que no es objeto": (lambda spec: spec.update(scenarios=["P-001"]), None, "debe ser un objeto"),
    "lado mal escrito en un escenario": (_lado_que_no_existe, None, "targte"),
    "codificación que no existe": (lambda spec: spec["sides"]["legacy"].update(encoding="cp-1252"), None, "'encoding'"),
    "codificación que no es de texto": (lambda spec: spec["sides"]["legacy"].update(encoding="hex"), None, "'encoding'"),
    "plazo que no es un número": (lambda spec: spec["sides"]["target"].update(timeout="30"), None, "'timeout'"),
}


@pytest.mark.parametrize("caso", sorted(MAL_ESCRITOS))
def test_a_parity_json_mal_escrito_es_una_linea_y_codigo_2(tmp_path, capsys, caso):
    change, raw, expected = MAL_ESCRITOS[caso]
    spec = _spec(tmp_path)
    change(spec)
    path = tmp_path / "parity.json"
    path.write_bytes(raw if raw is not None else json.dumps(spec, ensure_ascii=False).encode("utf-8"))
    assert run_cli(tmp_path, "init", "--bare") == 0
    capsys.readouterr()
    assert run_cli(tmp_path, "parity", "--file", str(path)) == 2       # ni una excepción ni un 1 de «paridad en rojo»
    err = capsys.readouterr().err.strip()
    assert expected in err and len(err.splitlines()) == 1 and err.startswith("✗")
    assert not (tmp_path / ENCORE_DIR / "parity-report.json").exists()   # no queda un informe de algo que no corrió


def test_a_el_comando_parity_nunca_termina_en_traza(tmp_path):
    """El mismo caso con el kernel como proceso aparte: lo que ve la persona en su terminal."""
    assert run_cli(tmp_path, "init", "--bare") == 0
    bom = _guardar(tmp_path / "con-bom.json", _spec(tmp_path), "utf-8-sig")
    ok = _kernel("--root", str(tmp_path), "parity", "--file", str(bom))
    assert ok.returncode == 0 and "Traceback" not in ok.stderr and "PARIDAD 3/3" in ok.stdout
    roto = tmp_path / "roto.json"
    roto.write_bytes("{\"sides\": {\"legacy\": {\"cmd\": [\"x\"]}}, \"scenarios\": [{\"id\": \"P-ñ\"}]}".encode("utf-16"))
    for path, expected in ((roto, "escenario incompleto"), (tmp_path / "no-existe.json", "no existe")):
        proc = _kernel("--root", str(tmp_path), "parity", "--file", str(path))
        assert proc.returncode == 2, proc.stderr
        assert "Traceback" not in proc.stderr and expected in proc.stderr and len(proc.stderr.strip().splitlines()) == 1


def test_a_una_respuesta_que_no_es_un_objeto_no_detiene_la_paridad(tmp_path):
    """Los dos lados responden una lista o un número: se comparan enteros, sin error del kernel."""
    lista = _guion(tmp_path / "lista.py", "import sys\nsys.stdin.buffer.read()\nprint('[1, 2, 3]')\n")
    spec = {"sides": {"legacy": {"cmd": [sys.executable, str(lista)]}, "target": {"cmd": [sys.executable, str(lista)]}},
            "scenarios": [{"id": "P-001", "input": {}, "expect": [1, 2, 3]}, {"id": "P-002", "input": {}, "expect": {"a": 1}}]}
    rep = run_parity(spec, tmp_path)
    assert [r["passed"] for r in rep["results"]] == [True, False] and rep["results"][0]["divergent"] == []
    assert rep["reasons"] == ["1 de 2 escenarios fallan"]


# ------------------------------------------------------------------ b. una corrida con --side es parcial
def test_b_los_escenarios_del_otro_lado_no_aplican_en_una_corrida_de_un_lado(tmp_path):
    spec = _spec(tmp_path)
    full = run_parity(spec, tmp_path)
    assert full["ok"] is True and full["scenarios"] == full["passed"] == 3
    assert full["partial"] is False and full["not_applicable"] == [] and full["sides_requested"] is None
    for side, other in (("legacy", "P-002"), ("target", "P-003")):
        rep = run_parity(spec, tmp_path, sides=[side])
        assert rep["not_applicable"] == [other]                        # en la 1.4 contaba como fallo: «✗ 2/3»
        assert rep["scenarios"] == rep["passed"] == 2 and rep["failed"] == 0 and rep["reasons"] == []
        assert rep["ok"] is True and rep["partial"] is True and rep["sides_requested"] == [side]
        assert [r["id"] for r in rep["results"]] == [s["id"] for s in spec["scenarios"] if s["id"] != other]
        md = runner.render_parity_report(rep, tmp_path / "informe.md").read_text(encoding="utf-8")
        assert "comprobación parcial" in md and "sin `--side`" in md and "`" + other + "`" in md
    # pedir los dos lados con --side es una corrida completa
    both = run_parity(spec, tmp_path, sides=["legacy", "target"])
    assert both["partial"] is False and both["ok"] is True and both["not_applicable"] == []


def test_b_en_una_corrida_completa_ningun_escenario_queda_fuera(tmp_path):
    """Un escenario cuyos `sides` no nombran ningún lado no corre en ninguno: es un fallo, no un «no aplica»."""
    spec = _spec(tmp_path)
    spec["scenarios"][1]["sides"] = ["targte"]                         # sin pasar por load_parity, que ya lo rechaza
    rep = run_parity(spec, tmp_path)
    assert rep["not_applicable"] == [] and rep["scenarios"] == 3 and rep["failed"] == 1 and rep["ok"] is False
    assert rep["results"][1]["passed"] is False and rep["results"][1]["sides"] == {} and rep["results"][1]["error"]
    assert "no corrió en ningún lado" in runner.render_parity_report(rep, tmp_path / "informe.md").read_text(encoding="utf-8")
    # y con --side tampoco se esconde: no es de «el otro lado», es de ninguno
    one = run_parity(spec, tmp_path, sides=["target"])
    assert one["not_applicable"] == ["P-003"] and one["failed"] == 1 and one["ok"] is False
    one = run_parity(spec, tmp_path, sides=["legacy"])
    assert one["not_applicable"] == [] and one["failed"] == 1 and one["ok"] is False


def test_b_la_entrega_no_acepta_una_paridad_parcial(tmp_path, capsys):
    _en_entrega(tmp_path)
    assert any("encorelab parity" in r for r in _paridad_en_la_compuerta(tmp_path))      # todavía no se corrió
    _guardar(tmp_path / "_encore_sdd" / "migration" / "parity.json", _spec(tmp_path))
    capsys.readouterr()
    # un solo lado: pasa lo suyo, se dice que es parcial y la compuerta no lo acepta
    assert run_cli(tmp_path, "parity", "--side", "target") == 0
    out = capsys.readouterr().out
    result = [line for line in out.splitlines() if line.startswith("RESULTADO")]
    assert len(result) == 1 and "parcial" in result[0] and "2/2" in result[0] and "--side" in result[0]
    assert "PARIDAD" not in result[0]                                  # no se anuncia como la paridad completa
    assert "P-003" in out                                              # el escenario del legado, listado como no aplicable
    rep = _leer(tmp_path / ENCORE_DIR / "parity-report.json")
    assert rep["ok"] is True and rep["partial"] is True and rep["not_applicable"] == ["P-003"]
    reasons = _paridad_en_la_compuerta(tmp_path)
    assert len(reasons) == 1 and "target" in reasons[0] and "--side" in reasons[0]
    # los dos lados: verde, y la paridad deja de frenar la entrega
    assert run_cli(tmp_path, "parity") == 0
    assert "RESULTADO: ✓ PARIDAD 3/3" in capsys.readouterr().out
    assert _paridad_en_la_compuerta(tmp_path) == []
    # un lado que no se puede ejecutar: rojo aunque el otro pase todo, y la compuerta dice por qué
    spec = _spec(tmp_path)
    spec["sides"]["legacy"]["cmd"] = ["no-existe-este-binario-xyz", "cli.js"]
    _guardar(tmp_path / "_encore_sdd" / "migration" / "parity.json", spec)
    assert run_cli(tmp_path, "parity") == 1
    out = capsys.readouterr().out
    assert "lado legacy omitido" in [line for line in out.splitlines() if line.startswith("RESULTADO")][0]
    reasons = _paridad_en_la_compuerta(tmp_path)
    assert len(reasons) == 1 and "rojo" in reasons[0] and "lado legacy omitido" in reasons[0]


# ------------------------------------------------------------------ c. hipótesis parity.* solo con los dos lados
def test_c_una_hipotesis_de_paridad_no_se_confirma_sin_los_dos_lados(tmp_path):
    assert run_cli(tmp_path, "init", "--bare") == 0
    path = _guardar(tmp_path / "_encore_sdd" / "migration" / "parity.json", _spec(tmp_path))
    hy.add(tmp_path, "derivamos los escenarios de las claims", "la versión nueva pasa todos los escenarios",
           "parity.ratio", ">=", "1")
    hy.add(tmp_path, "derivamos los escenarios de las claims", "no queda ningún escenario en rojo",
           "parity.failed", "<=", "0")

    def estados():
        return [(h["status"], h.get("note") or "") for h in hy.check(tmp_path)["hypotheses"]]

    # corrida de un lado: ese lado pasa 2/2, pero no se comparó nada
    assert run_cli(tmp_path, "parity", "--side", "target") == 0
    for status, note in estados():
        assert status == "inconclusa" and "--side" in note             # en la 1.4: «confirmada · valor 1.0»
    # un lado omitido: el que corrió pasa todo, y tampoco
    spec = _spec(tmp_path)
    spec["sides"]["legacy"]["cmd"] = ["no-existe-este-binario-xyz"]
    _guardar(path, spec)
    assert run_cli(tmp_path, "parity") == 1
    for status, note in estados():
        assert status == "inconclusa" and "legacy" in note
    # los dos lados: ahora sí se mide
    _guardar(path, _spec(tmp_path))
    assert run_cli(tmp_path, "parity") == 0
    assert [status for status, _ in estados()] == ["confirmada", "confirmada"]


# ------------------------------------------------------------------ d. sellos de la 1.4
# Un fuente con un salto de página, como los dejan muchos editores y generadores antiguos. La 1.4 contaba las líneas
# con str.splitlines(), que también corta ahí: para ella este archivo tiene 6 líneas; para un editor, 5.
FUENTE = "int a;\n\x0c\nint tope(void) {\n  return 100; /* regla */\n}\n"


def _sello_1_4(text: str, start: int, end: int) -> str:
    """El hash que guardaba la 1.4 para ``start-end``."""
    return hash_lines(text.splitlines()[start - 1:end])


def test_d_un_sello_de_la_1_4_sigue_valiendo_si_el_archivo_no_cambio(tmp_path):
    (tmp_path / "src").mkdir()
    source = tmp_path / "src" / "legacy.c"
    source.write_bytes(FUENTE.encode("utf-8"))
    assert len(FUENTE.splitlines()) == 6 and len(split_lines(FUENTE)) == 5
    claims = []
    for n, (start, end) in enumerate([(4, 4), (5, 5), (6, 6), (5, 6), (1, 6)], 1):
        ev = Evidence(path="src/legacy.c", line_start=start, line_end=end, hash=_sello_1_4(FUENTE, start, end))
        # (6, 6), (5, 6) y (1, 6) citan una línea que con la cuenta nueva ya no existe: antes daban «missing»
        assert check_evidence(tmp_path, ev)[0] == "ok", (start, end)
        claims.append(Claim(id="C-core-%03d" % n, unit="core", kind="business_rule", confidence="confirmed",
                            source_agent="encore-archaeologist", statement="El tope de la regla es 100 unidades",
                            evidence=[ev]))
    rep = verify_claims(tmp_path, claims)
    assert rep["passed"] is True and rep["evidence"] == {"ok": 5, "unstamped": 0, "drifted": 0, "missing": 0}
    assert rep["suggestions"] == []                                    # nadie propone bajar una claim firme
    # el mismo almacén por el comando, como lo corre un proyecto que viene de la 1.4
    assert run_cli(tmp_path, "init", "--bare") == 0
    ClaimStore(tmp_path / "_encore_sdd").save("encore-archaeologist", claims)
    assert run_cli(tmp_path, "verify") == 0
    saved = _leer(tmp_path / ENCORE_DIR / "verification.json")
    assert saved["passed"] is True and saved["evidence"]["ok"] == 5
    # si el código cambia, el sello de la 1.4 deja de valer, como cualquier otro
    source.write_bytes(FUENTE.replace("100", "200").encode("utf-8"))
    rep = verify_claims(tmp_path, claims)
    assert rep["passed"] is False and rep["evidence"]["ok"] == 2      # las dos citas que no tocan la línea cambiada
    assert sorted(v["claim"] for v in rep["violations"]) == ["C-core-002", "C-core-004", "C-core-005"]
    assert {v["type"] for v in rep["violations"]} <= {"evidence_drifted", "evidence_missing"}
    # y una cita que no existe con ninguna de las dos cuentas sigue faltando
    nowhere = Evidence(path="src/legacy.c", line_start=9, line_end=9, hash=_sello_1_4(FUENTE, 6, 6))
    assert check_evidence(tmp_path, nowhere) == ("missing", None)
    assert check_evidence(tmp_path, Evidence(path="src/legacy.c", line_start=6, line_end=6)) == ("missing", None)


# ------------------------------------------------------------------ e. carpetas de las unidades
def _claim_de(unit: str, n: int) -> Claim:
    return Claim(id="C-u%d-001" % n, unit=unit, kind="requirement", confidence="inferred", source_agent="encore-writer",
                 statement="Afirmación de la unidad número %d" % n)


def test_e_unidades_con_tramos_vacios_o_punto_siguen_en_su_carpeta_de_la_1_4(tmp_path):
    out = tmp_path / "_encore_sdd"
    units = ["src/orders/", "./src/pagos", "src//envios", "src/./stock"]
    claims = [_claim_de(u, n) for n, u in enumerate(units, 1)]
    old = []
    for u in units:                                                    # así armaba la ruta la 1.4: units / <unidad>
        folder = out / "units" / u
        folder.mkdir(parents=True)
        (folder / "requirements.md").write_text("Prosa escrita con la 1.4 para %s.\n" % u, encoding="utf-8")
        old.append(folder / "requirements.md")
    assert sorted(p.name for p in (out / "units" / "src").iterdir()) == ["envios", "orders", "pagos", "stock"]
    written = render_units(out, claims)
    # ni una carpeta nueva al lado de las que ya estaban (en la 1.5 sin arreglar: orders-43af34, envios-04df2b…)
    assert sorted(p.name for p in (out / "units").iterdir()) == ["src"]
    assert sorted(p.name for p in (out / "units" / "src").iterdir()) == ["envios", "orders", "pagos", "stock"]
    for n, (u, req) in enumerate(zip(units, old), 1):
        text = req.read_text(encoding="utf-8")
        assert text.startswith("Prosa escrita con la 1.4 para %s." % u)          # la prosa del Writer sigue arriba
        assert "Afirmación de la unidad número %d" % n in text                   # y el bloque del kernel se actualiza ahí
        assert any(os.path.samefile(str(req), str(p)) for p in written)
    assert unit_dirs(units, out / "units") == {"src/orders/": "src/orders", "./src/pagos": "src/pagos",
                                               "src//envios": "src/envios", "src/./stock": "src/stock"}
    assert render_units(out, claims) == written                        # y no cambia al repetir
    # en un proyecto que se renderiza por primera vez quedan donde las habría puesto la 1.4, sin sufijos
    assert unit_dirs(units) == unit_dirs(units, out / "units")
    fresh = tmp_path / "nuevo" / "_encore_sdd"
    render_units(fresh, claims)
    assert sorted(p.name for p in (fresh / "units").iterdir()) == ["src"]
    assert sorted(p.name for p in (fresh / "units" / "src").iterdir()) == ["envios", "orders", "pagos", "stock"]


@pytest.mark.skipif(not POSIX, reason="Windows no puede crear una carpeta llamada pagos:v2")
def test_e_una_carpeta_de_la_1_4_con_nombre_raro_se_reconoce_aunque_la_unidad_empiece_con_punto(tmp_path):
    out = tmp_path / "_encore_sdd"
    old = out / "units" / "pagos:v2" / "requirements.md"               # la 1.4 escribía «./pagos:v2» aquí
    old.parent.mkdir(parents=True)
    old.write_text("Prosa escrita con la 1.4.\n", encoding="utf-8")
    render_units(out, [_claim_de("./pagos:v2", 1)])
    assert [p.name for p in (out / "units").iterdir()] == ["pagos:v2"]
    text = old.read_text(encoding="utf-8")
    assert text.startswith("Prosa escrita con la 1.4.") and "Afirmación de la unidad número 1" in text


# ------------------------------------------------------------------ f. codificación de los lados
def test_f_el_lado_recibe_json_en_ascii_y_responde_en_utf8(tmp_path):
    lado = _guion(tmp_path / "lado.py", LADO)
    payload = {"nombre": "Ñandú “uno” 日本 🙂", "línea": "a\u2028b"}
    recibido = tmp_path / "entrada.bin"
    out, err, _ = runner._run_side({"cmd": [sys.executable, str(lado), "legacy", str(recibido)]}, tmp_path, payload)
    assert err is None and out == {"eco": payload, "lado": "legacy"}
    raw = recibido.read_bytes()
    # ASCII puro: da igual en qué codificación lea su entrada el programa (una JVM en Windows lee en cp1252)
    assert raw and max(raw) < 128 and b"\\u00d1" in raw and json.loads(raw.decode("ascii")) == payload


@pytest.mark.parametrize("codificacion", ["cp850", "cp1252", "utf-16", "utf-8"])
def test_f_un_lado_puede_declarar_en_que_codificacion_escribe(tmp_path, codificacion):
    lado = _guion(tmp_path / "codificado.py", LADO_CODIFICADO)
    side = {"cmd": [sys.executable, str(lado), codificacion], "encoding": codificacion}
    spec = {"sides": {"legacy": side, "target": side},
            "scenarios": [{"id": "P-001", "input": {}, "expect": {"nombre": "Muñoz", "saldo": "10 £"}}]}
    path = _guardar(tmp_path / "parity.json", spec)
    rep = run_parity(load_parity(path), tmp_path)
    assert rep["ok"] is True, rep["results"]


def test_f_sin_declararla_la_salida_se_lee_como_utf8_y_en_windows_con_la_pagina_del_sistema(tmp_path):
    lado = _guion(tmp_path / "codificado.py", LADO_CODIFICADO)
    out, err, _ = runner._run_side({"cmd": [sys.executable, str(lado), "cp1252"]}, tmp_path, {})
    cp1252 = '{"nombre": "Muñoz", "saldo": "10 £"}'.encode("cp1252")
    expected = json.loads(cp1252.decode("mbcs", errors="replace")) if os.name == "nt" else {"nombre": "Mu\ufffdoz", "saldo": "10 \ufffd"}
    assert err is None and out == expected                             # nunca un error: la corrida sigue
    # las mismas reglas, con el sistema como parámetro
    assert runner._decode(cp1252, windows=True, ansi="cp1252") == '{"nombre": "Muñoz", "saldo": "10 £"}'
    assert runner._decode(cp1252, windows=False) == '{"nombre": "Mu\ufffdoz", "saldo": "10 \ufffd"}'
    assert runner._decode("Muñoz £".encode("utf-8"), windows=True, ansi="cp1252") == "Muñoz £"    # UTF-8 válido gana
    assert runner._decode("Muñoz".encode("cp850"), encoding="cp850", windows=True, ansi="cp1252") == "Muñoz"
    assert runner._decode(b"\xef\xbb\xbf{}\r\n") == "{}\n"            # BOM y saltos de Windows
    # una codificación que no existe o que no es de texto nunca termina en excepción
    for raro in ("no-existe", "hex", "rot13", "undefined", "idna"):
        assert runner._decode(b'{"a": 1}', encoding=raro) == '{"a": 1}', raro
        assert runner._decode(b"Mu\xf1oz", encoding=raro, windows=False) == "Mu\ufffdoz", raro


# ------------------------------------------------------------------ g. el plazo termina el árbol entero
def test_g_al_vencer_el_plazo_de_un_fiscal_no_queda_su_programa_corriendo(tmp_path, monkeypatch):
    """`codex` o `claude` instalados con npm son un lanzador: matar solo al lanzador deja vivo al programa real."""
    latido = tmp_path / "latido.txt"
    _comando(tmp_path / "bin", "fiscalfalso", str(_guion(tmp_path / "motor" / "real.py", NIETO)), str(latido))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    t0 = time.monotonic()
    with pytest.raises(review.EngineError) as e:
        review.run_engine("falso", "hola", tmp_path, {"falso": ["fiscalfalso"]}, timeout=3)
    assert e.value.kind == "timeout" and time.monotonic() - t0 < 25
    assert _latido(latido), "el programa real nunca arrancó: la prueba no probó nada"
    assert _se_detuvo(latido)


@pytest.mark.skipif(not POSIX, reason="en Windows un proceso cuyo lanzador ya terminó no pertenece a ningún árbol")
def test_g_el_plazo_de_un_lado_tambien_alcanza_al_programa_que_dejo_un_lanzador_que_ya_termino(tmp_path):
    """En macOS no se puede preguntar por el grupo de un lanzador que ya terminó: hay que terminar el grupo igual."""
    latido = tmp_path / "latido.txt"
    side = {"cmd": [sys.executable, str(_guion(tmp_path / "lanzador.py", LANZADOR_QUE_SE_VA)),
                    str(_guion(tmp_path / "real.py", NIETO)), str(latido)], "timeout": 3}
    out, err, _ = runner._run_side(side, tmp_path, {"relleno": "x" * 100000})
    assert out is None and err == "timeout (3 s)"
    assert _latido(latido), "el programa real nunca arrancó: la prueba no probó nada"
    assert _se_detuvo(latido)


@pytest.mark.skipif(not POSIX, reason="sesiones y grupos de procesos son de macOS y Linux; en Windows no cambia nada")
def test_g_un_fiscal_corre_en_su_propia_sesion_y_funciona_igual(tmp_path):
    """Arrancar en otra sesión es lo que permite terminar el grupo; no debe cambiar nada más para el fiscal."""
    prompt = "Línea 1 con \"comillas\"\nLínea 2: ñ “tipográficas” 日本語\n"
    fiscal = _guion(tmp_path / "fiscal.py", FISCAL_SESION)
    antes = [signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)]
    res = review.run_engine("propio", prompt, tmp_path, {"propio": [sys.executable, str(fiscal)]}, timeout=60)
    assert [signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGHUP)] == antes      # las señales quedan como estaban
    assert res["returncode"] == 0 and res["stderr"] == ""
    row = review.extract_json_array(res["stdout"])[0]
    assert row["reason"] == prompt                                     # el prompt llega intacto por la entrada estándar
    assert row["sid"] == row["pid"] == row["pgid"]                     # encabeza su sesión y su grupo
    assert row["sid"] != os.getsid(0)                                  # que no son los de encorelab
    assert row["terminal"] is False                                    # sin terminal: no puede quedarse esperando un «¿continuar?»


@pytest.mark.skipif(not POSIX, reason="SIGTERM y SIGHUP son de macOS y Linux")
@pytest.mark.parametrize("senal", ["SIGTERM", "SIGHUP", "SIGQUIT", "SIGINT"])
def test_g_si_terminan_a_encorelab_el_proceso_que_esperaba_termina_con_el(tmp_path, senal):
    """Cancelar el comando (un `kill`, cerrar la terminal, Ctrl+C) no deja al fiscal ni al lado corriendo solos.

    El proceso corre en su propia sesión y ya no recibe lo que la terminal le manda al grupo de encorelab: es
    encorelab quien tiene que terminarlo.
    """
    latido = tmp_path / "latido.txt"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO) + os.pathsep + env.get("PYTHONPATH", "")
    kernel = subprocess.Popen([sys.executable, "-c", KERNEL_ESPERANDO, str(_guion(tmp_path / "lanzador.py", LANZADOR_QUE_ESPERA)),
                               str(_guion(tmp_path / "real.py", NIETO)), str(latido)],
                              env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert _esperar(lambda: _latido(latido) != "", 20), "el programa real nunca arrancó"
        kernel.send_signal(getattr(signal, senal))
        assert kernel.wait(timeout=20) == -getattr(signal, senal)      # encorelab termina por la señal, como siempre
        assert _se_detuvo(latido)
    finally:
        if kernel.poll() is None:
            kernel.kill()
            kernel.wait(timeout=20)


# ------------------------------------------------------------------ h. el hook de política
def _proyecto_con_hook(root: Path) -> Path:
    (root / ".encorelab").mkdir(parents=True)
    (root / ".encorelab" / "state.json").write_text(json.dumps({"output_folder": "_encore_sdd"}), encoding="utf-8")
    (root / ".encorelab" / "config.json").write_text(json.dumps({"version": 1, "allowLegacyEdits": False}), encoding="utf-8")
    return root


def _hook(root: Path, payload: dict) -> subprocess.CompletedProcess:
    """El hook como lo corre Claude Code: un proceso aparte que recibe el evento por la entrada estándar."""
    return subprocess.run([sys.executable, check_policy.__file__], input=json.dumps(dict(payload, cwd=str(root))),
                          cwd=str(root), env=dict(os.environ), capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


def test_h_el_hook_revisa_file_path_y_notebook_path(tmp_path):
    root = _proyecto_con_hook(tmp_path / "proyecto")
    ok, prohibido = "_encore_next/cuaderno.ipynb", ".encorelab/config.json"
    assert check_policy.decide({"tool_name": "NotebookEdit", "tool_input": {"notebook_path": ok}}, root) is None
    assert check_policy.decide({"tool_name": "NotebookEdit", "tool_input": {"file_path": ok}}, root) is None
    for ti in ({"file_path": ok, "notebook_path": prohibido}, {"file_path": prohibido, "notebook_path": ok},
               {"file_path": ok, "notebook_path": "src/legado.ipynb"}):
        reason = check_policy.decide({"tool_name": "NotebookEdit", "tool_input": ti}, root)
        assert reason, ti                                              # antes solo se miraba file_path
    proc = _hook(root, {"tool_name": "NotebookEdit", "tool_input": {"file_path": ok, "notebook_path": prohibido}})
    assert proc.returncode == 0 and json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "config.json" in json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert _hook(root, {"tool_name": "NotebookEdit", "tool_input": {"file_path": ok, "notebook_path": ok}}).stdout == ""


def test_h_un_enlace_duro_fuera_del_proyecto_a_un_archivo_protegido_se_bloquea(tmp_path):
    root = _proyecto_con_hook(tmp_path / "proyecto")
    outside = tmp_path / "fuera"
    outside.mkdir()
    (outside / "notas.json").write_text("{}", encoding="utf-8")
    link = outside / "copia.json"
    try:
        os.link(str(root / ".encorelab" / "config.json"), str(link))
    except (OSError, NotImplementedError, AttributeError) as e:
        pytest.skip("este sistema de archivos no admite enlaces duros: %s" % e)
    write = lambda path: {"tool_name": "Write", "tool_input": {"file_path": str(path)}}
    assert check_policy.decide(write(outside / "notas.json"), root) is None      # fuera del proyecto la política no opina
    reason = check_policy.decide(write(link), root)                    # salvo que ese nombre sea config.json en disco
    assert reason and "config.json" in reason
    proc = _hook(root, write(link))
    assert proc.returncode == 0 and json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert json.loads((root / ".encorelab" / "config.json").read_text(encoding="utf-8"))["allowLegacyEdits"] is False


@pytest.mark.parametrize("tool_name", [["Write"], {"name": "Write"}, 7, None, True])
def test_h_un_tool_name_que_no_es_texto_no_tumba_el_hook(tmp_path, tool_name):
    root = _proyecto_con_hook(tmp_path / "proyecto")
    payload = {"tool_name": tool_name, "tool_input": {"file_path": ".encorelab/config.json"}}
    assert check_policy.decide(payload, root) is None                  # no es una herramienta de escritura: no opina
    proc = _hook(root, payload)
    # antes: TypeError dentro del propio manejador de errores, código 1 y una traza en vez de una decisión
    assert proc.returncode == 0 and proc.stdout == "" and "Traceback" not in proc.stderr


# ------------------------------------------------------------------ i. JSON que edita la persona
CODIFICACIONES = ["utf-8-sig", "utf-16", "utf-16-le"]


@pytest.mark.parametrize("codificacion", CODIFICACIONES)
def test_i_brief_json_guardado_desde_el_bloc_de_notas_o_powershell(tmp_path, capsys, codificacion):
    assert run_cli(tmp_path, "init", "--bare") == 0
    brief = dict(TEMPLATE, objective="Migrar la facturación de la señora Muñoz a Python", success_metrics=["paridad 100 %"],
                 decision={"choice": "reengineer", "why": "la lógica de negocio vale y nadie la documentó"})
    _guardar(tmp_path / ENCORE_DIR / "brief.json", brief, codificacion)
    capsys.readouterr()
    assert run_cli(tmp_path, "brief", "validate") == 0                 # en la 1.4: una traza de json o de codificación
    assert "✓ brief válido" in capsys.readouterr().out
    assert run_cli(tmp_path, "brief", "show") == 0
    assert json.loads(capsys.readouterr().out)["objective"] == brief["objective"]
    assert cli._brief(tmp_path)["objective"] == brief["objective"]


@pytest.mark.parametrize("codificacion", CODIFICACIONES)
def test_i_state_json_reescrito_por_la_persona_se_sigue_leyendo(tmp_path, capsys, codificacion):
    assert run_cli(tmp_path, "init", "--bare", "--project", "Ñuñoa") == 0
    path = tmp_path / ENCORE_DIR / "state.json"
    state = _leer(path)
    state.update(route="shift", phase="entrega")
    _guardar(path, state, codificacion)
    sm = StateMachine(tmp_path)
    assert sm.phase == "entrega" and sm.state["route"] == "shift" and sm.state["project"] == "Ñuñoa"
    capsys.readouterr()
    assert run_cli(tmp_path, "state", "show") == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["phase"] == "entrega" and shown["route"] == "shift"
    # y lo que decide con ese estado no cambia: la entrega de la ruta shift sigue pidiendo la paridad
    assert any("encorelab parity" in r for r in _paridad_en_la_compuerta(tmp_path))


@pytest.mark.parametrize("codificacion", CODIFICACIONES)
def test_i_config_json_vale_igual_para_el_kernel_y_para_el_hook(tmp_path, codificacion):
    root = _proyecto_con_hook(tmp_path / "proyecto")
    config = {"version": 1, "allowLegacyEdits": True, "allowedPaths": ["src/señales/**"],
              "review_engines": {"propio": ["mi-fiscal", "--rápido"]}}
    _guardar(root / ".encorelab" / "config.json", config, codificacion)
    assert cli._config(root) == config                                 # en la 1.4: {} sin avisar (y sin tus fiscales)
    write = lambda path: {"tool_name": "Write", "tool_input": {"file_path": path}}
    assert check_policy.decide(write("src/señales/a.js"), root) is None
    assert check_policy.decide(write("src/otra/a.js"), root)           # lo que no está en allowedPaths sigue bloqueado


# ------------------------------------------------------------------ j. rutas de evidencia en Windows
class _ComoEnWindows:
    """El módulo ``os`` tal cual, salvo que dice ser Windows: para probar esa rama desde cualquier sistema."""
    name = "nt"

    def __getattr__(self, attr):
        return getattr(os, attr)


def test_j_la_ruta_de_una_evidencia_se_guarda_con_barras_normales(tmp_path, monkeypatch):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.js").write_text("const TOPE = 100;\nmodule.exports = TOPE;\n", encoding="utf-8")
    # el archivo existe y la ruta viene escrita como en Windows: en Windows esto se guardaba con «\» y luego no
    # verificaba en ningún otro sistema
    assert cli._evidence_ref(tmp_path, "src\\a.js:1-2") == ("src/a.js", 1, 2)
    assert cli._evidence_ref(tmp_path, "src\\a.js") == ("src/a.js", None, None)
    if POSIX:
        raro = tmp_path / "src\\b.js"                                  # aquí «\» puede ser parte del nombre de un archivo
        raro.write_text("x\n", encoding="utf-8")
        assert cli._evidence_ref(tmp_path, "src\\b.js:1") == ("src\\b.js", 1, 1)
        with monkeypatch.context() as como_windows:
            como_windows.setattr(cli, "os", _ComoEnWindows())
            assert cli._evidence_ref(tmp_path, "src\\b.js:1") == ("src/b.js", 1, 1)   # en Windows siempre separa carpetas
    # de punta a punta: se anota con «\», se guarda con «/», se sella y verifica
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "claims", "add", "--agent", "encore-archaeologist", "--unit", "core", "--kind", "business_rule",
                   "--statement", "El tope de la regla es 100 unidades", "--confidence", "confirmed",
                   "--evidence", "src\\a.js:1-1", "--stamp") == 0
    saved = ClaimStore(tmp_path / "_encore_sdd").load_all()
    assert [(e.path, e.line_start, e.hash) for e in saved[0].evidence] == [("src/a.js", 1, hash_lines(["const TOPE = 100;"]))]
    assert run_cli(tmp_path, "verify") == 0


# ------------------------------------------------------------------ el ejemplo y la referencia
@pytest.mark.skipif(not POSIX or shutil.which("bash") is None, reason="el ejemplo es un guion de bash")
@pytest.mark.parametrize("idioma, dice", [(None, "necesita node"), ("es_CL", "necesita node"), ("en", "needs node"), ("pt-BR", "precisa de node")])
def test_el_ejemplo_js_a_python_dice_de_entrada_que_necesita_node(tmp_path, idioma, dice):
    """Sin node la paridad del ejemplo no puede pasar: se dice al empezar, antes de crear nada."""
    script = REPO / "examples" / "js-a-python" / "run_example.sh"
    if not script.is_file():
        pytest.skip("los ejemplos no vienen en esta instalación")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    os.symlink(sys.executable, str(bindir / "python3"))                # hay python3, falta node
    work = tmp_path / "trabajo" / "pedidos"
    env = dict(os.environ, PATH=str(bindir), NO_PAUSE="1", ENCORELAB_LANG=idioma or "")
    proc = subprocess.run([shutil.which("bash"), str(script), str(work)], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert proc.returncode == 1 and proc.stdout == ""
    assert len(proc.stderr.strip().splitlines()) == 1 and dice in proc.stderr
    assert not work.exists() and not work.parent.exists()


def test_la_referencia_de_paridad_nombra_cada_campo_del_informe(tmp_path):
    """`parity-schema.md` es lo que leen los agentes: cada campo que escribe el kernel tiene que estar ahí."""
    doc = Path(encorelab.__file__).resolve().parent / "locales" / "es" / "skills" / "core" / "commands" / "encorelab" / "references" / "parity-schema.md"
    text = doc.read_text(encoding="utf-8")
    rep = run_parity(_spec(tmp_path), tmp_path, sides=["target"])
    missing = [key for key in rep if key not in ("schema", "ran_at", "coverage") and "`" + key not in text]
    assert missing == []
    for word in ("`sides.<nombre>.encoding`", "--side", "parcial", "`python3` y `python`", "UTF-16", "código de salida 2"):
        assert word in text, word


# ------------------------------------------------------------------ la compuerta de paridad pide los dos lados
def _entrega_shift(root):
    """Un proyecto en la fase de entrega de una ruta con paridad obligatoria."""
    assert run_cli(root, "init", "--bare") == 0
    sm = StateMachine(root)
    sm.state["route"], sm.state["phase"] = "shift", "entrega"
    sm.save()
    return sm


def _parity_reasons(root, report):
    (root / ENCORE_DIR / "parity-report.json").write_text(json.dumps(report), encoding="utf-8")
    return [r for r in StateMachine(root).gate_report(None, None) if "paridad" in r or "parity" in r]


def test_parity_gate_needs_both_sides_also_with_a_report_from_1_4(tmp_path):
    _entrega_shift(tmp_path)
    full = {"ok": True, "passed": 3, "scenarios": 3, "sides_run": ["legacy", "target"], "sides_skipped": {}}
    assert _parity_reasons(tmp_path, full) == []                             # los dos lados en verde: pasa
    # la 1.4 dejaba el informe en verde con un lado omitido y sin el campo `partial`
    old = {"ok": True, "passed": 3, "scenarios": 3, "sides_run": ["legacy"], "sides_skipped": {"target": "no disponible"}}
    assert any("corrió solo en legacy" in r and "sin --side" in r for r in _parity_reasons(tmp_path, old))
    one = {"ok": True, "passed": 3, "scenarios": 3, "sides_run": ["target"]}  # de un solo lado, sin más campos
    msg = [r for r in _parity_reasons(tmp_path, one) if "corrió solo en target" in r]
    assert msg and "agrega el otro en `sides`" in msg[0]                     # repetir el comando igual no lo arregla
    part = dict(full, partial=True, sides_run=["legacy"])                    # la 1.5 lo marca como parcial
    assert any("corrió solo en legacy" in r for r in _parity_reasons(tmp_path, part))
    red = dict(full, ok=False, passed=2, reasons=["escenario total: difiere"])
    assert any("paridad en rojo (2/3): escenario total: difiere" in r for r in _parity_reasons(tmp_path, red))
    # un informe editado a mano: `sides_run` que no es una lista no vale por dos lados, y ninguna forma revienta
    for odd in ("legacy", 2, None, {"legacy": True}):
        assert any("la paridad compara dos lados" in r for r in _parity_reasons(tmp_path, dict(full, sides_run=odd)))
    assert any("falta `encorelab parity`" in r for r in _parity_reasons(tmp_path, [full]))
    (tmp_path / ENCORE_DIR / "parity-report.json").unlink()
    assert any("falta `encorelab parity`" in r for r in StateMachine(tmp_path).gate_report(None, None))
