"""Procesos externos en macOS, Linux y Windows (1.5): los Fiscales, la paridad y el historial de git.

Lo que se prueba aquí es lo que cambia de un sistema a otro al lanzar un programa: cómo se encuentra el ejecutable
(en Windows, lo que instala npm es un ``.cmd``), por dónde viaja el texto (la entrada estándar, no la línea de
comandos) y en qué codificación (UTF-8, no la página de códigos). Los programas de prueba son guiones de Python
que se instalan en un PATH temporal con el lanzador propio de cada sistema: nunca se llama a un CLI real.
"""
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, review
from encorelab.claims.model import Evidence, hash_lines
from encorelab.claims.verify import check_evidence
from encorelab.facts import scanner
from encorelab.parity import runner
from encorelab.parity.runner import run_parity
from tests.conftest import run_cli

# ------------------------------------------------------------------ programas de prueba
# Fiscal falso: guarda lo que recibió (entrada estándar y argumentos) junto al guion y responde con un veredicto
# por cada claim del prompt, con tildes, comillas tipográficas y japonés en la respuesta.
FISCAL = r'''
import json, os, re, sys, time
aqui = os.path.dirname(os.path.abspath(__file__))
sys.stderr.buffer.write("fiscal falso arrancando: áéí\n".encode("utf-8"))
sys.stderr.buffer.flush()
datos = sys.stdin.buffer.read()
with open(os.path.join(aqui, "stdin.bin"), "wb") as fh:
    fh.write(datos)
with open(os.path.join(aqui, "argv.json"), "w", encoding="utf-8") as fh:
    json.dump(sys.argv[1:], fh)
if os.environ.get("FISCAL_DUERME"):
    time.sleep(float(os.environ["FISCAL_DUERME"]))
ids = re.findall(r"^### (C-\S+) \(", datos.decode("utf-8"), flags=re.M) or ["C-1"]
filas = [{"claim_id": i, "verdict": "supported", "reason": "señal “firme” Á 日本"} for i in ids]
sys.stdout.buffer.write(("Mi veredicto:\n" + json.dumps(filas, ensure_ascii=False) + "\n").encode("utf-8"))
'''

# Lado de paridad: devuelve lo que recibió y con qué codificación escribe.
LADO = r'''
import json, os, sys
entrada = json.loads(sys.stdin.buffer.read().decode("utf-8"))
print(json.dumps({"eco": entrada, "codificacion": sys.stdout.encoding.lower().replace("_", "-"),
                  "pythonioencoding": os.environ.get("PYTHONIOENCODING")}, ensure_ascii=False))
'''

# «Otro Python»: responde siempre lo mismo, para saber cuál de los intérpretes corrió.
MARCA = r'''
import json, sys
sys.stdin.buffer.read()
print(json.dumps({"quien": "python del PATH"}))
'''

# Alias de la Microsoft Store cuando Python no está instalado desde ahí.
ALIAS = r'''
import sys
sys.stderr.write("Python was not found; run without arguments to install from the Microsoft Store\n")
raise SystemExit(9009)
'''

LENTO = "import time\ntime.sleep(60)\n"

# git falso: un autor en Latin-1 (bytes que no son UTF-8) y otro en UTF-8 con Á, Í y comilla de cierre, que son
# justo los bytes que cp1252 no define (0x81, 0x8D, 0x9D).
GIT_FALSO = r'''
import sys
orden = sys.argv[1:2]
salida = sys.stdout.buffer
if orden == ["rev-list"]:
    salida.write(b"3\n")
elif orden == ["shortlog"]:
    salida.write(b"     2\tMu\xf1oz, Jos\xe9\n     1\tJos\xc3\xa9 \xc3\x81vila \xe2\x80\x9c\xc3\x8d\xe2\x80\x9d\n")
elif orden == ["log"]:
    salida.write(b"2024-05-01T10:00:00-04:00\n")
elif orden == ["rev-parse"]:
    salida.write(b"abc1234\n")
'''

PROMPT = ("Línea 1 con \"comillas dobles\", 'simples' y `graves`\n"
          "Línea 2: ñ Á “tipográficas” 日本語 🙂\n"
          "\tif (a < b && c > d) | e ^ f % PATH% !x! $HOME \\ fin\n"
          "con retorno de carro\r\n"
          "\n"
          "### separador de línea\u2028dentro de la misma línea\n")


def _guion(path: Path, source: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    return path


def make_launcher(bindir: Path, name: str, script: Path) -> Path:
    """Deja en ``bindir`` el comando ``name``, que corre ``script`` con este mismo Python.

    Es lo que hace npm al instalar un CLI: en Windows un ``.cmd`` (no hay otra forma de que un guion sea un
    comando), en el resto un archivo ejecutable con ``#!``. Se escribe en bytes para fijar los saltos de línea.
    """
    bindir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        launcher = bindir / (name + ".cmd")
        launcher.write_bytes('@echo off\r\n"{}" "{}" %*\r\n'.format(sys.executable, script).encode("utf-8"))
    else:
        launcher = bindir / name
        launcher.write_bytes('#!/bin/sh\nexec {} {} "$@"\n'.format(shlex.quote(sys.executable),
                                                                 shlex.quote(str(script))).encode("utf-8"))
        launcher.chmod(0o755)
    return launcher


def make_broken(bindir: Path, name: str) -> Path:
    """Un archivo que está en el PATH y tiene permiso de ejecución, pero no es un programa."""
    bindir.mkdir(parents=True, exist_ok=True)
    broken = bindir / (name + ".exe" if os.name == "nt" else name)
    broken.write_bytes(b"\x00\x01esto no es un programa\x00")
    if os.name != "nt":
        broken.chmod(0o755)
    return broken


def _fiscal(tmp_path: Path, name: str) -> Path:
    """Instala el fiscal falso como comando ``name``. Devuelve la carpeta donde deja lo que recibió."""
    script = _guion(tmp_path / "motor" / "fiscal.py", FISCAL)
    make_launcher(tmp_path / "bin", name, script)
    return script.parent


def _received(motor: Path):
    return (motor / "stdin.bin").read_bytes(), json.loads((motor / "argv.json").read_text(encoding="utf-8"))


def _only_path(monkeypatch, folder: Path) -> None:
    """El PATH queda con una sola carpeta: lo instalado en el equipo (claude, codex, python3, git) deja de verse."""
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("PATH", str(folder))


# ------------------------------------------------------------------ Fiscales: encontrar y lanzar el CLI
def test_fiscal_instalado_como_comando_recibe_el_prompt_intacto_por_stdin(tmp_path, monkeypatch):
    motor = _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    exe = runner.resolve_executable("fiscalfalso")
    assert exe and os.path.isabs(exe) and os.path.dirname(exe) and os.path.isfile(exe)   # ruta completa, con su extensión
    res = review.run_engine("falso", PROMPT, tmp_path, {"falso": ["fiscalfalso", "--modo", "prueba"]}, timeout=60)
    assert res["engine"] == "falso" and res["returncode"] == 0 and res["prompt_chars"] == len(PROMPT)
    stdin, argv = _received(motor)
    assert stdin == PROMPT.encode("utf-8")              # ni un byte distinto: saltos, comillas, tildes, emoji
    assert argv == ["--modo", "prueba"]                 # el prompt no va en la línea de comandos
    assert review.extract_json_array(res["stdout"])[0]["reason"] == "señal “firme” Á 日本"
    assert "áéí" in res["stderr"]


def test_prompt_de_mas_de_30_mil_caracteres_llega_entero(tmp_path, monkeypatch):
    motor = _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    big = "".join(f"{i:>4} | if (precio > 100 && \"región\" != 'RM') {{ total *= 1.19; }} // “ñ” %PATH% ^ | <>\n"
                  for i in range(800))
    assert len(big) > 32767 and big.count("\n") > 712 and big.count('"') > 106     # no cabe en ninguna línea de comandos de Windows
    res = review.run_engine("falso", big, tmp_path, {"falso": ["fiscalfalso"]}, timeout=60)
    stdin, argv = _received(motor)
    assert res["returncode"] == 0 and argv == [] and len(stdin) == len(big.encode("utf-8"))
    assert hashlib.sha256(stdin).hexdigest() == hashlib.sha256(big.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("engine", ["claude", "codex", "gemini"])
def test_plantillas_por_defecto_envian_el_prompt_por_stdin(engine, tmp_path, monkeypatch):
    template = review.DEFAULT_ENGINES[engine]
    assert "{prompt}" not in template
    motor = _fiscal(tmp_path, template[0])
    _only_path(monkeypatch, tmp_path / "bin")           # solo existe el falso: el CLI real no se puede llamar
    res = review.run_engine(engine, PROMPT, tmp_path, None, timeout=60)
    stdin, argv = _received(motor)
    assert res["returncode"] == 0 and stdin == PROMPT.encode("utf-8") and argv == template[1:]


def test_plantilla_propia_con_prompt_sigue_yendo_como_argumento(tmp_path):
    """Compatibilidad con 1.4: `review_engines` con {prompt} funciona igual (el texto es un argumento, sin stdin)."""
    script = _guion(tmp_path / "motor" / "fiscal.py", FISCAL)
    prompt = 'dime "algo" de José, sin vueltas'
    template = [sys.executable, str(script), "-p", "{prompt}", "--fin", "--texto={prompt}"]
    res = review.run_engine("propio", prompt, tmp_path, {"propio": template}, timeout=60)
    stdin, argv = _received(script.parent)
    assert res["returncode"] == 0 and stdin == b""
    assert argv == ["-p", prompt, "--fin", "--texto={prompt}"]      # solo se reemplaza el elemento que es {prompt}


def test_en_windows_el_prompt_no_puede_ser_argumento_de_un_cmd(tmp_path, monkeypatch):
    # Las reglas, que son las mismas en cualquier sistema donde corra la prueba:
    assert review._prompt_arg_problem([r"C:\npm\codex.CMD", "exec", "hola"], windows=True)
    assert review._prompt_arg_problem([r"C:\bin\codex.exe", "exec", "hola"], windows=True) is None
    assert "32.767" in review._prompt_arg_problem([r"C:\bin\codex.exe", "x" * 40000], windows=True)
    assert review._prompt_arg_problem(["/usr/local/bin/codex.cmd", "x" * 40000], windows=False) is None
    # Y cuando aplican, el fiscal no se lanza y la persona recibe qué cambiar.
    motor = _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    monkeypatch.setattr(review, "_prompt_arg_problem", lambda argv, windows=None: "no cabe. Quita {prompt}")
    with pytest.raises(review.EngineError) as e:
        review.run_engine("falso", "hola", tmp_path, {"falso": ["fiscalfalso", "{prompt}"]}, timeout=60)
    assert "Quita {prompt}" in str(e.value) and not (motor / "stdin.bin").exists()


def test_fiscal_que_no_esta_instalado(tmp_path, monkeypatch):
    _only_path(monkeypatch, tmp_path / "vacio")
    with pytest.raises(FileNotFoundError) as e:         # lo que `review run` y `main` ya saben mostrar
        review.run_engine("codex", "hola", tmp_path)
    assert isinstance(e.value, review.EngineError) and e.value.kind == "missing"
    assert "no se encontró el ejecutable 'codex'" in str(e.value)
    with pytest.raises(ValueError) as e:                # como en 1.4; y también es EngineError, que el CLI sabe mostrar
        review.run_engine("no-definido", "hola", tmp_path)
    assert isinstance(e.value, review.EngineError) and e.value.kind == "config" and "no-definido" in str(e.value)
    with pytest.raises(review.EngineError) as e:        # plantilla mal escrita en config.json: texto en vez de lista
        review.run_engine("propio", "hola", tmp_path, {"propio": "codex exec {prompt}"})
    assert e.value.kind == "config" and "debe ser una lista" in str(e.value)


def test_fiscal_que_no_termina_se_detiene_y_lo_dice(tmp_path, monkeypatch):
    _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    monkeypatch.setenv("FISCAL_DUERME", "60")
    t0 = time.monotonic()
    with pytest.raises(review.EngineError) as e:
        review.run_engine("falso", "hola", tmp_path, {"falso": ["fiscalfalso"]}, timeout=3)
    assert time.monotonic() - t0 < 30                   # no espera a que el fiscal despierte
    assert e.value.kind == "timeout" and "3 s" in str(e.value) and "--timeout" in str(e.value)
    assert "fiscal falso arrancando: áéí" in str(e.value)           # lo que alcanzó a decir, bien decodificado


def test_fiscal_que_existe_pero_no_arranca(tmp_path, monkeypatch):
    make_broken(tmp_path / "bin", "fiscalroto")
    _only_path(monkeypatch, tmp_path / "bin")
    with pytest.raises(review.EngineError) as e:
        review.run_engine("roto", "hola", tmp_path, {"roto": ["fiscalroto"]}, timeout=60)
    assert e.value.kind == "launch" and "no se pudo iniciar el fiscal roto" in str(e.value)


def test_codex_sin_extension_se_cambia_por_codex_cmd(tmp_path):
    """npm deja `codex` (sh) y `codex.cmd` juntos; Python 3.12.0 devolvía el primero y Windows no lo ejecuta."""
    (tmp_path / "codex").write_text("#!/bin/sh\n", encoding="utf-8")
    (tmp_path / "codex.cmd").write_text("@echo off\n", encoding="utf-8")
    bare = str(tmp_path / "codex")
    assert runner._with_pathext(bare, [".exe", ".cmd"]) == bare + ".cmd"
    assert runner._with_pathext(bare + ".cmd", [".exe", ".cmd"]) == bare + ".cmd"
    assert runner._with_pathext(str(tmp_path / "otro"), [".exe", ".cmd"]) == str(tmp_path / "otro")


# ------------------------------------------------------------------ Fiscales: de punta a punta por el CLI
def _project_with_packet(legacy: Path) -> None:
    assert run_cli(legacy, "init", "--bare") == 0
    for unit, statement, evidence in (("auth", "Contraseña mínima de 8 caracteres", "src/auth/auth.service.js:1-8"),
                                      ("auth", "El login bloquea tras 3 intentos", "src/auth/auth.service.js:1-8"),
                                      ("orders", "Pedidos grandes requieren admin", "src/orders/orders.controller.js:1-12")):
        assert run_cli(legacy, "claims", "add", "--agent", "encore-archaeologist", "--unit", unit, "--kind", "business_rule",
                       "--confidence", "confirmed", "--statement", statement, "--evidence", evidence, "--stamp") == 0
    assert run_cli(legacy, "review", "pack", "--sample", "10") == 0


def _use_engine(legacy: Path, name: str, template: list) -> None:
    path = legacy / ENCORE_DIR / "config.json"
    config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    config["review_engines"] = {name: template}
    path.write_text(json.dumps(config), encoding="utf-8")


def test_cli_review_run_con_un_fiscal_instalado_como_comando(legacy, tmp_path, monkeypatch):
    _project_with_packet(legacy)
    _use_engine(legacy, "falso", ["fiscalfalso"])
    _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    assert run_cli(legacy, "review", "run", "--engine", "falso") == 0
    record = review.load_records(legacy / ENCORE_DIR / "review", "critic")["falso"]
    assert len(record["rows"]) == 3 and record["meta"]["returncode"] == 0
    assert all(r["verdict"] == "supported" and r["reason"] == "señal “firme” Á 日本" for r in record["rows"])


def test_cli_review_sin_fiscal_o_con_fiscal_colgado_no_termina_en_traza(legacy, tmp_path, monkeypatch, capsys):
    _project_with_packet(legacy)
    _use_engine(legacy, "falso", ["fiscalfalso"])
    _fiscal(tmp_path, "fiscalfalso")
    _only_path(monkeypatch, tmp_path / "bin")
    capsys.readouterr()
    # falta el ejecutable: tanto `run` como `delivery` devuelven 1 con una línea, sin excepción
    assert run_cli(legacy, "review", "run", "--engine", "codex") == 1
    assert run_cli(legacy, "review", "delivery", "--engine", "codex") == 1
    assert capsys.readouterr().err.count("no se encontró el ejecutable 'codex'") == 2
    # un engine que nadie definió: igual
    assert run_cli(legacy, "review", "run", "--engine", "no-definido") == 1
    assert run_cli(legacy, "review", "delivery", "--engine", "no-definido") == 1
    assert capsys.readouterr().err.count("engine desconocido 'no-definido'") == 2
    # el fiscal no termina: igual
    monkeypatch.setenv("FISCAL_DUERME", "60")
    assert run_cli(legacy, "review", "run", "--engine", "falso", "--timeout", "2") == 1
    assert run_cli(legacy, "review", "delivery", "--engine", "falso", "--timeout", "2") == 1
    assert capsys.readouterr().err.count("no terminó en 2 s") == 2


# ------------------------------------------------------------------ separadores de línea
def test_registros_de_los_fiscales_con_separadores_unicode(tmp_path):
    """U+2028, U+2029 y U+0085 dentro de un texto no son fin de registro, ni al leer ni al escribir."""
    rows = [{"claim_id": "C-1", "verdict": "partial", "reason": "párrafo uno\u2028párrafo dos\u2029fin\u0085y algo más"},
            {"claim_id": "C-2", "verdict": "supported", "reason": "normal"}]
    # Archivo como lo escribía 1.4: los tres caracteres van tal cual dentro de la línea.
    old = tmp_path / "claude-critic.jsonl"
    old.write_bytes("".join(json.dumps(r, ensure_ascii=False) + "\n"
                            for r in [{"_meta": {"reviewer": "claude", "engine": "claude"}}] + rows).encode("utf-8"))
    record = review.load_records(tmp_path, "critic")["claude"]
    assert record["rows"] == rows and record["meta"]["engine"] == "claude"
    # Archivo como se escribe ahora: se lee igual, y cualquier otro lector ve un registro por línea.
    path = review.save_records(tmp_path, "codex", "critic", rows, {"engine": "codex"})
    record = review.load_records(tmp_path, "critic")["codex"]
    assert record["rows"] == rows and record["meta"]["engine"] == "codex"
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3


def test_lineas_de_codigo_numeradas_como_en_un_editor(tmp_path):
    """Un salto de página o un U+2028 dentro de una línea no cuentan como línea nueva; «\\r\\n» cuenta una vez."""
    source = "def a():\n    return 1\n\f\ndef b():\r\n    x = 'uno\u2028dos\u0085tres'\n    return 2  # objetivo\n"
    assert review.source_lines(source) == ["def a():", "    return 1", "\f", "def b():",
                                           "    x = 'uno\u2028dos\u0085tres'", "    return 2  # objetivo"]
    assert review.source_lines("") == [] and review.source_lines("a\n\n") == ["a", ""] and review.source_lines("a\rb") == ["a", "b"]
    code = tmp_path / "_encore_next"
    code.mkdir()
    (code / "m.py").write_bytes(source.encode("utf-8"))
    excerpt = review._excerpt(tmp_path, "_encore_next/m.py", 6, 6, ctx=0)
    assert excerpt.split("\n")[0] == "    4 | def b():"                      # el contexto que encierra la línea citada
    assert excerpt.split("\n")[-1] == "    6 |     return 2  # objetivo"
    assert review._excerpt(tmp_path, "_encore_next\\m.py", 6, 6, ctx=0) == excerpt     # evidencia anotada en Windows
    prompt = review.build_delivery_prompt(tmp_path, [], code)
    assert "\n   6 |     return 2  # objetivo\n" in prompt and "\n   7 | " not in prompt
    # La línea 6 que ve el fiscal es la misma línea 6 que el kernel sella y verifica.
    state, stamped = check_evidence(tmp_path, Evidence(path="_encore_next/m.py", line_start=6, line_end=6))
    assert state == "unstamped" and stamped == hash_lines([review.source_lines(source)[5]])


# ------------------------------------------------------------------ paridad
def _spec(folder: Path, target_cmd: list) -> dict:
    side = _guion(folder / "lado.py", LADO)
    payload = {"nombre": "Ñandú “uno” 日本 🙂"}
    return {"schema": "encorelab.parity/1",
            "sides": {"legacy": {"cmd": [sys.executable, str(side)]}, "target": {"cmd": target_cmd}},
            "scenarios": [{"id": "P-001", "title": "eco", "input": payload, "expect": {"eco": payload}}]}


def test_paridad_no_queda_en_verde_si_un_lado_no_corrio(tmp_path):
    spec = _spec(tmp_path, ["no-existe-este-binario-xyz", "-m", "shop"])
    rep = run_parity(spec, tmp_path)
    assert rep["sides_run"] == ["legacy"] and rep["passed"] == rep["scenarios"] == 1     # el lado que corrió pasa todo
    assert "no disponible" in rep["sides_skipped"]["target"]
    assert rep["ok"] is False                                                             # y aun así no hay paridad
    assert rep["reasons"] == ["lado target omitido: ejecutable 'no-existe-este-binario-xyz' no disponible"]
    assert rep["sides_requested"] is None and rep["partial"] is False
    md = runner.render_parity_report(rep, tmp_path / "salida" / "parity-report.md").read_text(encoding="utf-8")
    assert "❌" in md and "Lado `target` omitido" in md and "no pasa mientras falte un lado" in md
    # Pedir un solo lado a propósito (--side legacy) vale para ese lado, y el informe lo marca como parcial.
    only = run_parity(spec, tmp_path, sides=["legacy"])
    assert only["ok"] is True and only["reasons"] == [] and only["sides_requested"] == ["legacy"] and only["partial"] is True
    md = runner.render_parity_report(only, tmp_path / "salida" / "parity-report.md").read_text(encoding="utf-8")
    assert "✅" in md and "Corrida parcial (solo legacy)" in md
    # Pedir el lado que falta, o los dos, no pasa.
    assert run_parity(spec, tmp_path, sides=["target"])["ok"] is False
    both = run_parity(spec, tmp_path, sides=["legacy", "target"])
    assert both["ok"] is False and both["partial"] is False and both["sides_requested"] == ["legacy", "target"]
    # Un lado mal escrito en parity.json también cuenta como omitido, no como error del programa.
    spec["sides"]["target"] = {"cwd": "."}
    assert "sin 'cmd'" in run_parity(spec, tmp_path)["sides_skipped"]["target"]


def test_paridad_con_los_dos_lados_sigue_en_verde_y_un_fallo_sigue_en_rojo(tmp_path):
    spec = _spec(tmp_path, [sys.executable, str(tmp_path / "lado.py")])
    rep = run_parity(spec, tmp_path)
    assert rep["ok"] is True and rep["sides_run"] == ["legacy", "target"] and rep["sides_skipped"] == {}
    assert rep["reasons"] == [] and rep["sides_fallback"] == {} and rep["partial"] is False
    spec["scenarios"].append({"id": "P-002", "title": "falla", "input": {}, "expect": {"eco": {"x": 1}}})
    rep = run_parity(spec, tmp_path)
    assert rep["ok"] is False and rep["reasons"] == ["1 de 2 escenarios fallan"]


def test_cli_parity_devuelve_error_con_un_lado_omitido(legacy):
    assert run_cli(legacy, "init", "--bare") == 0
    path = legacy / "parity.json"
    path.write_text(json.dumps(_spec(legacy, ["no-existe-este-binario-xyz"]), ensure_ascii=False), encoding="utf-8")
    assert run_cli(legacy, "parity", "--file", str(path)) == 1
    saved = json.loads((legacy / ENCORE_DIR / "parity-report.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["reasons"] and "target" in saved["reasons"][0]   # lo que lee la compuerta
    assert run_cli(legacy, "parity", "--file", str(path), "--side", "legacy") == 0
    assert json.loads((legacy / ENCORE_DIR / "parity-report.json").read_text(encoding="utf-8"))["partial"] is True


def test_paridad_habla_utf8_con_los_lados(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")     # lo que herede el kernel no decide: el lado recibe utf-8
    spec = _spec(tmp_path, [sys.executable, str(tmp_path / "lado.py")])
    spec["scenarios"][0]["expect"].update({"codificacion": "utf-8", "pythonioencoding": "utf-8"})
    rep = run_parity(spec, tmp_path)
    assert rep["ok"] is True, rep["results"]
    # Si el lado define la variable en su `env`, manda el lado.
    side = dict(spec["sides"]["target"], env={"PYTHONIOENCODING": "latin-1"})
    out, err, _ = runner._run_side(side, tmp_path, {"solo": "ascii"})
    assert err is None and out["pythonioencoding"] == "latin-1"


def test_salida_que_no_es_utf8_no_detiene_la_paridad(tmp_path):
    latin = _guion(tmp_path / "latin.py", 'import sys\nsys.stdin.buffer.read()\nsys.stdout.buffer.write(b\'{"nombre": "Mu\\xf1oz"}\')\n')
    out, err, _ = runner._run_side({"cmd": [sys.executable, str(latin)]}, tmp_path, {})
    # sin UTF-8 válido: en Windows se lee con la página de códigos del sistema (como en la 1.4); en los demás, U+FFFD
    esperado = b"Mu\xf1oz".decode("mbcs", errors="replace") if os.name == "nt" else "Mu\ufffdoz"
    assert err is None and out == {"nombre": esperado}
    assert runner._decode(b"Mu\xf1oz", windows=True, ansi="cp1252") == "Mu\xf1oz"
    assert runner._decode(b"Mu\xf1oz", windows=False) == "Mu\ufffdoz"
    assert runner._decode("Muñoz".encode("utf-8"), windows=True, ansi="cp1252") == "Muñoz"      # UTF-8 válido gana
    assert runner._decode("Muñoz".encode("cp850"), encoding="cp850") == "Muñoz"                 # `encoding` del lado
    assert runner._decode(b"ok", encoding="no-existe") == "ok"
    bom = _guion(tmp_path / "bom.py", 'import sys\nsys.stdin.buffer.read()\nsys.stdout.buffer.write(b\'\\xef\\xbb\\xbf{"a": 1}\\r\\n\')\n')
    out, err, _ = runner._run_side({"cmd": [sys.executable, str(bom)]}, tmp_path, {})
    assert err is None and out == {"a": 1}


def test_python3_o_python_ausente_usa_el_python_del_kernel(tmp_path, monkeypatch):
    _only_path(monkeypatch, tmp_path / "vacio")         # ni python3 ni python: un Windows recién instalado
    for name in ("python3", "python"):
        spec = _spec(tmp_path, [name, str(tmp_path / "lado.py")])
        rep = run_parity(spec, tmp_path)
        assert rep["ok"] is True and rep["sides_run"] == ["legacy", "target"], rep
        assert name in rep["sides_fallback"]["target"] and "Python que corre encorelab" in rep["sides_fallback"]["target"]
    md = runner.render_parity_report(rep, tmp_path / "salida" / "parity-report.md").read_text(encoding="utf-8")
    assert "Lado `target`: 'python' no está disponible" in md


def test_python3_ausente_prefiere_el_python_del_path(tmp_path, monkeypatch):
    make_launcher(tmp_path / "bin", "python", _guion(tmp_path / "marca.py", MARCA))    # hay `python`, no `python3`
    _only_path(monkeypatch, tmp_path / "bin")
    side = {"cmd": ["python3", "da-igual.py"]}
    exe, note = runner._resolve_side(side, tmp_path)
    assert os.path.samefile(os.path.dirname(exe), tmp_path / "bin") and note == "'python3' no está disponible; se usó 'python'"
    out, err, _ = runner._run_side(side, tmp_path, {"a": 1})
    assert err is None and out == {"quien": "python del PATH"}


def test_un_python_que_si_esta_en_el_path_no_se_reemplaza(tmp_path, monkeypatch):
    """El intérprete de la persona puede tener paquetes que el del kernel no tiene."""
    make_launcher(tmp_path / "bin", "python3", _guion(tmp_path / "marca.py", MARCA))
    _only_path(monkeypatch, tmp_path / "bin")
    side = {"cmd": ["python3", "da-igual.py"]}
    exe, note = runner._resolve_side(side, tmp_path)
    assert note is None and os.path.samefile(os.path.dirname(exe), tmp_path / "bin")
    out, err, _ = runner._run_side(side, tmp_path, {"a": 1})
    assert err is None and out == {"quien": "python del PATH"}


def test_alias_de_la_tienda_de_windows_no_cuenta_como_python(tmp_path, monkeypatch):
    assert runner._is_store_alias(r"C:\Users\ana\AppData\Local\Microsoft\WindowsApps\python3.EXE", windows=True)
    assert not runner._is_store_alias(r"C:\Python312\python.exe", windows=True)
    assert not runner._is_store_alias("/usr/bin/python3", windows=False)
    bindir = tmp_path / "tienda"
    monkeypatch.setattr(runner, "_is_store_alias", lambda exe, windows=None: os.path.basename(os.path.dirname(exe)) == "tienda")
    _only_path(monkeypatch, bindir)
    side = {"cmd": ["python3", str(_guion(tmp_path / "lado.py", LADO))]}
    # El alias sin Python detrás: está en el PATH, pero sale con 9009. Se usa otro intérprete y se avisa.
    make_launcher(bindir, "python3", _guion(tmp_path / "alias.py", ALIAS))
    exe, note = runner._resolve_side(side, tmp_path)
    assert os.path.samefile(exe, sys.executable) and "'python3' no está disponible" in note
    out, err, _ = runner._run_side(side, tmp_path, {"a": 1})
    assert err is None and out["eco"] == {"a": 1}
    # El alias con el Python de la Store instalado: funciona, así que se respeta.
    make_launcher(bindir, "python3", _guion(tmp_path / "marca.py", MARCA))
    exe, note = runner._resolve_side(side, tmp_path)
    assert note is None and os.path.samefile(os.path.dirname(exe), bindir)


def test_comando_no_encontrado_no_es_lo_mismo_que_comando_que_no_arranca(tmp_path, monkeypatch):
    make_broken(tmp_path / "bin", "ladoroto")
    _only_path(monkeypatch, tmp_path / "bin")
    out, err, _ = runner._run_side({"cmd": ["no-existe-este-binario-xyz"]}, tmp_path, {})
    assert out is None and err == "comando no encontrado: no-existe-este-binario-xyz"
    out, err, _ = runner._run_side({"cmd": ["ladoroto"]}, tmp_path, {})
    assert out is None and err.startswith("no se pudo iniciar ladoroto: ")
    out, err, _ = runner._run_side({"cmd": [sys.executable, "x.py"], "cwd": "carpeta-que-no-existe"}, tmp_path, {})
    assert out is None and err == "carpeta no encontrada: carpeta-que-no-existe"
    rep = run_parity({"sides": {"x": {"cmd": ["ladoroto"]}}, "scenarios": [{"id": "P-1", "input": {}, "expect": {}}]}, tmp_path)
    assert rep["sides_run"] == ["x"] and rep["ok"] is False and "no se pudo iniciar" in rep["results"][0]["sides"]["x"]["error"]


def test_comando_que_vive_en_la_carpeta_del_lado(tmp_path, monkeypatch):
    """`cmd: ["correr"]` o `["./correr"]` con el programa dentro de `cwd`: en Windows es `correr.cmd`."""
    make_launcher(tmp_path / "legado", "correr", _guion(tmp_path / "lado.py", LADO))
    _only_path(monkeypatch, tmp_path / "vacio")
    for cmd0 in ("correr", "./correr"):
        out, err, _ = runner._run_side({"cmd": [cmd0], "cwd": "legado"}, tmp_path, {"a": 1})
        assert err is None and out["eco"] == {"a": 1}, cmd0


def test_lado_que_no_termina_ni_lee_su_entrada(tmp_path):
    """El plazo se cumple aunque el programa no lea una entrada más grande que el búfer de la tubería."""
    slow = _guion(tmp_path / "lento.py", LENTO)
    t0 = time.monotonic()
    out, err, _ = runner._run_side({"cmd": [sys.executable, str(slow)], "timeout": 1}, tmp_path, {"relleno": "ñ" * 300000})
    assert out is None and err == "timeout (1 s)" and time.monotonic() - t0 < 30
    with pytest.raises(subprocess.TimeoutExpired) as e:
        runner.run_captured([sys.executable, "-c", "import sys, time; print('medio camino', flush=True); time.sleep(60)"],
                            stdin_text="x" * 300000, timeout=3)
    assert e.value.output == "medio camino\n" and e.value.stderr == ""      # lo que alcanzó a escribir, como texto


# ------------------------------------------------------------------ historial de git
GIT = shutil.which("git")
_EMPTY_GIT = {"commits": None, "first_commit": None, "last_commit": None, "authors": None, "head": None}


def _git(repo: Path, *args: str) -> None:
    subprocess.run([GIT, *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                   stderr=subprocess.PIPE, env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1"})


@pytest.mark.skipif(GIT is None, reason="git no disponible")
def test_historial_de_git_con_autor_con_tildes(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("print('hola')\n", encoding="utf-8")
    _git(repo, "init", "-q")
    assert scanner._git_info(repo) == _EMPTY_GIT        # repositorio sin commits: responde, no se queda esperando
    _git(repo, "add", "app.py")
    _git(repo, "-c", "user.name=José Ñandú Ávila “Í”", "-c", "user.email=jose@example.com", "-c", "commit.gpgsign=false",
         "commit", "-q", "-m", "versión inicial")
    info = scanner._git_info(repo)
    assert info["commits"] == 1 and info["authors"] == 1 and info["head"]
    assert info["first_commit"] and info["first_commit"] == info["last_commit"]
    facts = scanner.build_facts(repo)
    assert facts["git"]["commits"] == 1 and facts["git"]["authors"] == 1
    json.dumps(facts, ensure_ascii=False).encode("utf-8")           # se puede guardar


def test_git_se_lee_en_utf8_sin_entrada_y_sin_caerse_por_bytes_raros(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    make_launcher(tmp_path / "bin", "git", _guion(tmp_path / "git_falso.py", GIT_FALSO))
    _only_path(monkeypatch, tmp_path / "bin")
    calls, real_run = [], subprocess.run

    def spy(argv, **kwargs):
        calls.append(kwargs)
        return real_run(argv, **kwargs)
    monkeypatch.setattr(scanner.subprocess, "run", spy)
    info = scanner._git_info(repo)
    assert info == {"commits": 3, "first_commit": "2024-05-01T10:00:00-04:00", "last_commit": "2024-05-01T10:00:00-04:00",
                    "authors": 2, "head": "abc1234"}
    assert len(calls) == 5
    for kwargs in calls:                                # el contrato que en Windows evita cp1252 y el bloqueo en stdin
        assert kwargs.get("encoding") == "utf-8" and kwargs.get("errors") == "replace"
        assert kwargs.get("stdin") == subprocess.DEVNULL and not kwargs.get("text")


def test_facts_sigue_aunque_git_falle_o_no_este(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "app.py").write_text("print('hola')\n", encoding="utf-8")
    _only_path(monkeypatch, tmp_path / "vacio")         # git no está instalado
    assert scanner.build_facts(repo)["git"] == _EMPTY_GIT
    make_launcher(tmp_path / "bin", "git", _guion(tmp_path / "git_falso.py", GIT_FALSO))
    _only_path(monkeypatch, tmp_path / "bin")

    def broken(*args, **kwargs):                        # lo que lanzaba subprocess en Windows al fallar el hilo lector
        raise IndexError("list index out of range")
    monkeypatch.setattr(scanner.subprocess, "run", broken)
    facts = scanner.build_facts(repo)
    assert facts["git"] == _EMPTY_GIT and facts["totals"]["code_files"] == 1
