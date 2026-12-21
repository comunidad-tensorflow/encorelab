"""1.5: texto y rutas que llegan desde Windows (UTF-16, BOM, CRLF, «\\», nombres reservados) no rompen el kernel.

Cada prueba arma sus archivos en ``tmp_path`` y escribe los bytes exactos, así corre igual en macOS, Linux y Windows.
"""
import codecs
import json
import os
import shlex
import shutil
import sqlite3
import subprocess

import pytest

from encorelab import ENCORE_DIR, db
from encorelab.brief import TEMPLATE, normalize_target_path, portable_name, safe_name, validate_brief
from encorelab.claims.model import Claim, Evidence, hash_lines, new_claim_id
from encorelab.claims.store import ClaimStore
from encorelab.claims.verify import check_evidence, split_lines, stamp_evidence, verify_claims
from encorelab.facts.deps import parse_manifest
from encorelab.facts.scanner import build_facts
from encorelab.render.markdown import render_units, unit_dir, unit_dirs

DDL = ("CREATE TABLE clientes (\n  id INT PRIMARY KEY,\n  nombre VARCHAR(80) NOT NULL\n);\n"
       "CREATE TABLE pedidos (\n  id INT PRIMARY KEY,\n  cliente_id INT NOT NULL REFERENCES clientes(id),\n"
       "  total NUMERIC(12,2) NOT NULL\n);\n")
LS, PS, NEL, FF = "\u2028", "\u2029", "\u0085", "\x0c"


def _bytes(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def _dump_dir(root):
    return root / "_encore_sdd" / "inputs" / "db"


def _claim(cid="C-auth-001", unit="auth", statement="El login bloquea tras cinco intentos", **kw):
    kw.setdefault("kind", "business_rule")
    kw.setdefault("confidence", "inferred")
    kw.setdefault("source_agent", "encore-detective")
    return Claim(id=cid, unit=unit, statement=statement, **kw)


# ------------------------------------------------------------------ db: codificación de los volcados
def test_decode_text_honours_boms():
    crlf = DDL.replace("\n", "\r\n")                                   # PowerShell y SSMS escriben CRLF
    assert db.decode_text(codecs.BOM_UTF16_LE + crlf.encode("utf-16-le")) == DDL
    assert db.decode_text(codecs.BOM_UTF16_BE + crlf.encode("utf-16-be")) == DDL
    assert db.decode_text(codecs.BOM_UTF8 + crlf.encode("utf-8")) == DDL
    assert db.decode_text(codecs.BOM_UTF32_LE + DDL.encode("utf-32-le")) == DDL
    assert not db.decode_text(codecs.BOM_UTF8 + b"{}").startswith("\ufeff")


def test_decode_text_utf16_without_bom_and_no_false_positives():
    assert db.decode_text(DDL.encode("utf-16-le")) == DDL
    assert db.decode_text(DDL.encode("utf-16-be")) == DDL
    comentado = "-- Año, campaña y dirección del cliente (ñ, á, é)\n" + DDL
    assert db.decode_text(comentado.encode("utf-16-le")) == comentado  # Latin-1 también lleva el byte alto en cero
    # SQL corriente en UTF-8, Windows-1252 o ASCII: sin bytes nulos nunca se toma por UTF-16
    for raw in (comentado.encode("utf-8"), comentado.encode("cp1252"), DDL.encode("ascii"), b"", b"a", b"SELECT 1;"):
        assert db._utf16_without_bom(raw) is None
    assert db.decode_text(comentado.encode("utf-8")) == comentado
    assert db.decode_text(comentado.encode("cp1252")) == comentado     # no era UTF-8 válido: se lee como Windows-1252
    roto = comentado.encode("utf-8") + b"\xff"                         # UTF-8 con un byte dañado sigue siendo UTF-8
    assert db.decode_text(roto) == comentado + "\ufffd"
    assert db.decode_text(b"a\r\nb\rc\n") == "a\nb\nc\n"


@pytest.mark.parametrize("encode", [
    lambda s: codecs.BOM_UTF16_LE + s.replace("\n", "\r\n").encode("utf-16-le"),     # `>` en PowerShell 5.1, SSMS
    lambda s: codecs.BOM_UTF16_BE + s.encode("utf-16-be"),
    lambda s: s.encode("utf-16-le"),                                                  # sin BOM
    lambda s: codecs.BOM_UTF8 + s.encode("utf-8"),
    lambda s: s.encode("utf-8"),
], ids=["utf16le-bom-crlf", "utf16be-bom", "utf16le-sin-bom", "utf8-bom", "utf8"])
def test_db_reads_schema_dump_in_any_windows_encoding(tmp_path, encode):
    _bytes(_dump_dir(tmp_path) / "schema.sql", encode(DDL))
    rep = db.run(tmp_path)
    assert set(rep["tables"]) == {"clientes", "pedidos"}
    assert [c["name"] for c in rep["tables"]["pedidos"]["columns"]] == ["id", "cliente_id", "total"]
    assert rep["tables"]["pedidos"]["fks"][0]["ref_table"] == "clientes"
    assert rep["tables"]["clientes"]["source"] == "_encore_sdd/inputs/db/schema.sql"
    assert rep["warnings"] == []
    saved = json.loads((tmp_path / ENCORE_DIR / "db-legacy.json").read_text(encoding="utf-8"))
    assert set(saved["tables"]) == {"clientes", "pedidos"} and saved["warnings"] == []


def test_db_keeps_non_ascii_names_from_windows_1252_dump(tmp_path):
    ddl = "CREATE TABLE campaña (id INT PRIMARY KEY, año INT NOT NULL);\n"
    _bytes(_dump_dir(tmp_path) / "schema.sql", ddl.encode("cp1252"))
    rep = db.run(tmp_path)
    assert list(rep["tables"]) == ["campaña"]
    assert [c["name"] for c in rep["tables"]["campaña"]["columns"]] == ["id", "año"]


def test_db_warns_when_a_dump_has_content_but_no_tables(tmp_path):
    _bytes(_dump_dir(tmp_path) / "sin-tablas.sql", "-- exportado sin estructura\nSELECT 1;\n".encode("utf-8"))
    _bytes(_dump_dir(tmp_path) / "binario.sql", b"PGDMP\x01\x0e\x00\x04\x08" + bytes(range(256)) * 8)
    _bytes(_dump_dir(tmp_path) / "vacio.sql", b"  \r\n")
    _bytes(_dump_dir(tmp_path) / "notas.txt", "La tabla pedidos pesa 2 GB.\n".encode("utf-8"))
    _bytes(tmp_path / "consultas" / "reporte.sql", b"SELECT id, total FROM pedidos WHERE total > 0;\n")
    _bytes(tmp_path / "consultas" / "copia.sql", b"CREATE TABLE respaldo AS SELECT * FROM pedidos;\n")
    rep = db.run(tmp_path)
    assert rep["tables"] == {}
    by_file = {w.split("`")[1]: w for w in rep["warnings"]}
    assert set(by_file) == {"_encore_sdd/inputs/db/sin-tablas.sql", "_encore_sdd/inputs/db/binario.sql", "consultas/copia.sql"}
    assert "no reconocí ninguna tabla" in by_file["_encore_sdd/inputs/db/sin-tablas.sql"]
    assert "no pude leerlo como texto" in by_file["_encore_sdd/inputs/db/binario.sql"]
    assert "no reconocí ninguna tabla" in by_file["consultas/copia.sql"]     # dice CREATE TABLE y no se pudo interpretar
    assert all("\u2014" not in w and "encorelab db" in w for w in rep["warnings"])
    md = (tmp_path / "_encore_sdd" / "datos" / "esquema-detectado.md").read_text(encoding="utf-8")
    assert "## Avisos" in md and "sin-tablas.sql" in md
    assert json.loads((tmp_path / ENCORE_DIR / "db-legacy.json").read_text(encoding="utf-8"))["warnings"] == rep["warnings"]
    # con un volcado bueno al lado, los avisos de los otros archivos siguen ahí; el bueno no avisa
    _bytes(_dump_dir(tmp_path) / "schema.sql", DDL.encode("utf-8"))
    rep = db.run(tmp_path)
    assert set(rep["tables"]) == {"clientes", "pedidos"} and len(rep["warnings"]) == 3
    assert not any("schema.sql" in w for w in rep["warnings"])


def test_db_evidence_line_ignores_form_feed_and_unicode_separators(tmp_path):
    src = "# notas" + FF + " viejas\n# título" + LS + "partido\nimport psycopg2\n"
    _bytes(tmp_path / "app.py", src.encode("utf-8"))
    assert db.detect_engines(tmp_path)["engines"]["postgresql"]["evidence"] == "app.py:3"


# ------------------------------------------------------------------ db: instrucciones para pedir el volcado
def _project_with_engines(root, autopilot=None):
    _bytes(root / "package.json", json.dumps({"dependencies": {"pg": "^8", "mysql2": "^3", "better-sqlite3": "^9"}}).encode("utf-8"))
    if autopilot is not None:
        _bytes(root / ENCORE_DIR / "state.json", json.dumps({"autopilot": autopilot}).encode("utf-8"))
    return db.run(root)


def test_dump_instructions_do_not_use_shell_redirection(tmp_path):
    rep = _project_with_engines(tmp_path)
    cmds = {r.split(":", 1)[0]: r.split(":", 1)[1].strip() for r in rep["requests"][1:]}
    assert set(cmds) == {"postgresql", "mysql", "sqlite"}
    for cmd in cmds.values():
        assert ">" not in cmd.replace("<base>", "").replace("<archivo.db>", "")      # ni `>` ni `>>`
        assert "_encore_sdd/inputs/db/schema.sql" in cmd
    assert cmds["postgresql"].startswith("pg_dump --schema-only") and " -f _encore_sdd/inputs/db/schema.sql" in cmds["postgresql"]
    assert cmds["mysql"].startswith("mysqldump --no-data") and "--result-file=_encore_sdd/inputs/db/schema.sql" in cmds["mysql"]
    assert cmds["sqlite"] == 'sqlite3 <archivo.db> ".output _encore_sdd/inputs/db/schema.sql" ".schema"'
    assert "'" not in cmds["sqlite"]                       # comillas dobles: las entienden PowerShell, cmd y bash
    assert _dump_dir(tmp_path).is_dir()                    # los comandos escriben ahí: la carpeta ya existe


def test_dump_request_keeps_autopilot_wording(tmp_path):
    paso = _project_with_engines(tmp_path / "paso", autopilot=False)
    assert paso["autopilot"] is False and paso["requests"][0].startswith("No encontré el esquema en archivos. Pide a la persona")
    md = (tmp_path / "paso" / "_encore_sdd" / "datos" / "esquema-detectado.md").read_text(encoding="utf-8")
    assert "## Lo que falta pedirle a la persona" in md and "puede aportar después" not in md
    piloto = _project_with_engines(tmp_path / "piloto", autopilot=True)
    assert piloto["autopilot"] is True and "Piloto automático: no se lo pidas a la persona" in piloto["requests"][0]
    assert "encorelab decide add" in piloto["requests"][0]
    md = (tmp_path / "piloto" / "_encore_sdd" / "datos" / "esquema-detectado.md").read_text(encoding="utf-8")
    assert "## Lo que la persona puede aportar después (opcional)" in md and "## Lo que falta pedirle" not in md
    assert paso["requests"][1:] == piloto["requests"][1:]  # los comandos son los mismos en los dos modos


@pytest.mark.skipif(shutil.which("sqlite3") is None, reason="sin el cliente sqlite3 instalado")
def test_sqlite_instruction_runs_as_printed(tmp_path):
    rep = _project_with_engines(tmp_path)
    cmd = next(r.split(":", 1)[1].strip() for r in rep["requests"] if r.startswith("sqlite:"))
    con = sqlite3.connect(str(tmp_path / "tienda.db"))
    con.executescript(DDL)
    con.close()
    args = shlex.split(cmd.replace("<archivo.db>", "tienda.db"))
    args[0] = shutil.which("sqlite3")
    subprocess.run(args, cwd=str(tmp_path), check=True, timeout=60)
    rep = db.run(tmp_path)
    assert set(rep["tables"]) == {"clientes", "pedidos"} and rep["warnings"] == []
    assert not any(r.startswith("sqlite:") for r in rep["requests"])                # ya no hace falta pedirlo


# ------------------------------------------------------------------ db: JSON y rutas guardadas
def test_db_reads_person_edited_json_with_bom(tmp_path):
    _bytes(tmp_path / ENCORE_DIR / "db-legacy.json", json.dumps({"tables": {"pedidos": {}}}).encode("utf-8"))
    mapeo = {"tables": [{"legacy": "pedidos", "target": "orders", "action": "migrar", "note": ""}]}
    p = _bytes(tmp_path / "_encore_sdd" / "datos" / "mapeo.json", codecs.BOM_UTF8 + json.dumps(mapeo).encode("utf-8"))
    m, errs = db.load_map(tmp_path)
    assert errs == [] and m["tables"][0]["target"] == "orders"
    assert db.gate_reasons(tmp_path, "target") == []
    p.write_bytes(codecs.BOM_UTF16_LE + json.dumps(mapeo).encode("utf-16-le"))       # Out-File de PowerShell 5.1
    assert db.gate_reasons(tmp_path, "target") == []


def test_db_target_scope_accepts_next_folder_written_with_backslashes(tmp_path):
    _bytes(tmp_path / ENCORE_DIR / "state.json", json.dumps({"next_folder": "apps\\nueva"}).encode("utf-8"))
    _bytes(tmp_path / "apps" / "nueva" / "migrations" / "001.sql", DDL.encode("utf-8"))
    assert db.scope_base(tmp_path, "target") == tmp_path / "apps" / "nueva"
    rep = db.run(tmp_path, "target")
    assert rep["base"] == "apps/nueva" and set(rep["tables"]) == {"clientes", "pedidos"}
    assert rep["schema_files"] == ["apps/nueva/migrations/001.sql"]


# ------------------------------------------------------------------ manifiestos guardados desde un editor de Windows
def test_json_manifests_with_utf8_bom(tmp_path):
    pkg = _bytes(tmp_path / "package.json", codecs.BOM_UTF8 + json.dumps(
        {"dependencies": {"express": "^4.18.0"}, "devDependencies": {"jest": "^29"}}).encode("utf-8"))
    deps = parse_manifest(pkg, "package.json")["dependencies"]
    assert {(d["name"], d["scope"]) for d in deps} == {("express", "runtime"), ("jest", "dev")}
    comp = _bytes(tmp_path / "composer.json", codecs.BOM_UTF8 + json.dumps(
        {"require": {"laravel/framework": "^10.0"}, "require-dev": {"phpunit/phpunit": "^10"}}).encode("utf-8"))
    deps = parse_manifest(comp, "composer.json")["dependencies"]
    assert {(d["name"], d["scope"]) for d in deps} == {("laravel/framework", "runtime"), ("phpunit/phpunit", "dev")}
    by_path = {m["path"]: m for m in build_facts(tmp_path)["manifests"]}                 # y así llega a facts.json
    assert {d["name"] for d in by_path["package.json"]["dependencies"]} == {"express", "jest"}
    assert {d["name"] for d in by_path["composer.json"]["dependencies"]} == {"laravel/framework", "phpunit/phpunit"}


def test_text_manifests_with_bom_or_utf16(tmp_path):
    expected = {"flask": "==2.3.2", "requests": ">=2.31"}
    reqs = "flask==2.3.2\r\nrequests>=2.31\r\n"
    for raw in (codecs.BOM_UTF8 + reqs.encode("utf-8"),                # el BOM ya no se come la primera dependencia
                codecs.BOM_UTF16_LE + reqs.encode("utf-16-le"),        # pip freeze > requirements.txt en PowerShell 5.1
                reqs.encode("utf-8")):
        p = _bytes(tmp_path / "requirements.txt", raw)
        assert {d["name"]: d["version"] for d in parse_manifest(p, "requirements.txt")["dependencies"]} == expected
    cargo = _bytes(tmp_path / "Cargo.toml", codecs.BOM_UTF8 + b'[dependencies]\nserde = "1.0"\n')
    assert parse_manifest(cargo, "Cargo.toml")["dependencies"] == [{"name": "serde", "version": "1.0", "scope": "runtime"}]
    csproj = _bytes(tmp_path / "Tienda.csproj", codecs.BOM_UTF8 + (                    # Visual Studio guarda con BOM
        '<Project>\r\n  <ItemGroup>\r\n    <PackageReference Include="Dapper" Version="2.1.35" />\r\n'
        '  </ItemGroup>\r\n</Project>\r\n').encode("utf-8"))
    assert parse_manifest(csproj, "Tienda.csproj")["dependencies"] == [{"name": "Dapper", "version": "2.1.35", "scope": "runtime"}]


# ------------------------------------------------------------------ brief: target_path
def _brief(**over):
    b = json.loads(json.dumps(TEMPLATE))
    b.update({"objective": "Reconstruir la tienda con pagos QR", "success_metrics": ["pago QR funcionando"], "route": "rebuild",
              "decision": {"choice": "rebuild", "why": "el stack actual ya no tiene soporte"}})
    b.update(over)
    return b


@pytest.mark.parametrize("written, stored", [
    ("_encore_next", "_encore_next"), ("_encore_next/", "_encore_next"), ("apps\\nueva", "apps/nueva"),
    ("apps\\nueva\\", "apps/nueva"), (".\\apps\\nueva", "apps/nueva"), ("./apps//nueva/", "apps/nueva"),
    ("  apps/nueva  ", "apps/nueva"), ("apps/v2.1/tienda nueva", "apps/v2.1/tienda nueva"), ("versión-2", "versión-2"),
])
def test_target_path_is_stored_relative_and_posix(written, stored):
    assert normalize_target_path(written) == (stored, None)
    assert validate_brief(_brief(target_path=written)) == []
    assert normalize_target_path(stored) == (stored, None)             # normalizar dos veces no cambia nada


@pytest.mark.parametrize("bad, clue", [
    ("C:\\x", "letra de unidad"), ("C:/x", "letra de unidad"), ("c:x", "letra de unidad"), ("D:", "letra de unidad"),
    ("\\\\srv\\share", "ruta de red"), ("//srv/share/x", "ruta de red"), ("\\\\?\\C:\\x", "ruta de red"),
    ("/abs", "empezar con"), ("\\abs", "empezar con"), ("/", "empezar con"),
    ("..", "`..`"), ("../otro", "`..`"), ("..\\otro", "`..`"), ("apps/../../otro", "`..`"), ("apps\\..\\otro", "`..`"),
    (".", "sistema original"), ("./", "sistema original"), (".\\", "sistema original"),
    ("nul", "Windows"), ("apps/AUX", "Windows"), ("apps/com1.txt/x", "Windows"), ("nueva?", "Windows"),
    ("a*b", "Windows"), ("apps/v2.", "Windows"), ("apps /nueva", "Windows"), ("apps/nueva|x", "Windows"),
])
def test_target_path_outside_project_or_not_portable_is_rejected(bad, clue):
    norm, err = normalize_target_path(bad)
    assert norm == "" and clue in err
    assert "aparte dentro del proyecto" in err and "\u2014" not in err
    errs = validate_brief(_brief(target_path=bad))
    assert len(errs) == 1 and errs[0] == "ruta rebuild: " + err


def test_target_path_missing_or_not_text():
    for empty in ("", "   ", None):
        assert any("exige target_path" in e for e in validate_brief(_brief(target_path=empty)))
    assert any("debe ser un texto" in e for e in validate_brief(_brief(target_path=["apps"])))
    assert validate_brief(_brief(route="forge", target_path="C:\\x", decision={"choice": "keep", "why": "solo documentar"})) == []


# ------------------------------------------------------------------ claims: JSONL
def test_claim_with_unicode_line_separators_stays_one_record(tmp_path):
    text = "Regla pegada desde un documento:" + LS + "el descuento" + PS + "no aplica" + NEL + "a mayoristas"
    store = ClaimStore(tmp_path / "_encore_sdd")
    path = store.append("encore-detective", _claim(statement=text))
    store.append("encore-detective", _claim("C-auth-002", question="¿Y si paga" + LS + "en cuotas?", confidence="gap"))
    raw = path.read_bytes()
    assert raw.count(b"\n") == 2 and len(raw.decode("utf-8").splitlines()) == 2     # también para lectores que usan splitlines
    loaded = store.load("encore-detective")
    assert [c.id for c in loaded] == ["C-auth-001", "C-auth-002"]
    assert loaded[0].statement == text and loaded[1].question == "¿Y si paga" + LS + "en cuotas?"
    store.save("encore-detective", loaded)
    assert path.read_bytes() == raw and store.load_all()[0].statement == text


def test_store_written_by_1_4_loads_unchanged(tmp_path):
    cdir = tmp_path / "_encore_sdd" / "claims"
    a = _claim(statement="Texto con separador" + LS + "sin escapar, como lo escribía la 1.4")
    b = _claim("C-auth-002", statement="Segunda afirmación con ñ y tildes: áéí")
    old_format = "".join(json.dumps(c.to_dict(), ensure_ascii=False) + "\n" for c in (a, b))
    _bytes(cdir / "encore-detective.jsonl", old_format.encode("utf-8"))
    _bytes(cdir / "con-crlf.jsonl", old_format.replace("\n", "\r\n").replace("C-auth", "C-crlf").encode("utf-8"))
    _bytes(cdir / "con-bom.jsonl", codecs.BOM_UTF8 + old_format.replace("C-auth", "C-bom").encode("utf-8"))
    store = ClaimStore(tmp_path / "_encore_sdd")
    assert [c.to_dict() for c in store.load("encore-detective")] == [a.to_dict(), b.to_dict()]
    assert [c.id for c in store.load_all()] == ["C-bom-001", "C-bom-002", "C-crlf-001", "C-crlf-002", "C-auth-001", "C-auth-002"]
    assert store.duplicate_ids() == []
    # una claim sin caracteres especiales se guarda igual que antes (en Windows el salto se escribe como \r\n)
    saved = store.save("copia", [b]).read_bytes().replace(b"\r\n", b"\n")
    assert saved == (json.dumps(b.to_dict(), ensure_ascii=False) + "\n").encode("utf-8")


def test_store_error_reports_the_physical_line(tmp_path):
    good = json.dumps(_claim(statement="Línea uno con" + LS + "separador").to_dict(), ensure_ascii=False)
    _bytes(tmp_path / "_encore_sdd" / "claims" / "roto.jsonl", (good + "\n\n{ esto no es JSON\n").encode("utf-8"))
    with pytest.raises(ValueError) as ei:
        ClaimStore(tmp_path / "_encore_sdd").load("roto")
    assert str(ei.value).startswith("roto.jsonl:3:")


def test_agent_names_become_safe_file_names(tmp_path):
    store = ClaimStore(tmp_path / "_encore_sdd")
    for i, agent in enumerate(["aux", "encore:v2", "../../fuera", "COM1"], 1):
        p = store.append(agent, _claim("C-auth-%03d" % i, source_agent=agent))
        assert p.parent == store.dir and portable_name(p.stem) and p.name != agent + ".jsonl"
        assert [c.source_agent for c in store.load(agent)] == [agent]
        assert store.load(p.stem)[0].source_agent == agent      # como lo recorre `claims answer`: por el nombre del archivo
    assert len(store.files()) == 4 and len(store.load_all()) == 4
    assert not (tmp_path / "fuera.jsonl").exists() and sorted(p.name for p in tmp_path.iterdir()) == ["_encore_sdd"]
    assert store.path("encore-detective") == store.dir / "encore-detective.jsonl"       # los de siempre no cambian
    # un archivo que ya existe con un nombre poco portable se sigue usando (almacenes anteriores)
    viejo = _bytes(store.dir / "agente .jsonl", (json.dumps(_claim("C-auth-009").to_dict()) + "\n").encode("utf-8"))
    assert store.path("agente ") == viejo and [c.id for c in store.load("agente ")] == ["C-auth-009"]


def test_next_seq_follows_the_id_prefix_of_unusual_unit_names(tmp_path):
    store = ClaimStore(tmp_path / "_encore_sdd")
    for unit in ("auth", "pagos:v2", "src/orders"):
        ids = []
        for _ in range(3):
            cid = new_claim_id(unit, store.next_seq(unit))
            store.append("encore-detective", _claim(cid, unit=unit))
            ids.append(cid)
        assert [i.rsplit("-", 1)[1] for i in ids] == ["001", "002", "003"], unit
    assert store.duplicate_ids() == []


# ------------------------------------------------------------------ claims: numeración de líneas de la evidencia
def test_split_lines_only_breaks_where_an_editor_does():
    assert split_lines("a" + LS + "b\nc" + FF + "d\r\ne" + NEL + PS + "\x0b\x1c\x1d\x1ef\n") == [
        "a" + LS + "b", "c" + FF + "d", "e" + NEL + PS + "\x0b\x1c\x1d\x1ef"]
    assert split_lines("uno\r\ndos\rtres") == ["uno", "dos", "tres"]
    assert split_lines("") == [] and split_lines("\n") == [""] and split_lines("a\n\n") == ["a", ""]
    plain = "function total() {\n  return 1;\n}\n"
    assert split_lines(plain) == plain.splitlines()                    # en un archivo corriente nada cambia


def test_evidence_lines_do_not_shift_after_form_feed_or_u2028(tmp_path):
    src = ("// licencia" + FF + "\n"                                    # 1: salto de página, típico en fuentes antiguas
           "const AVISO = 'uno" + LS + "dos" + PS + "tres" + NEL + "';\n"   # 2: separadores Unicode dentro de un literal
           "function total(items) {\n"                                  # 3
           "  return items.length;\n"                                   # 4
           "}\n")                                                       # 5
    _bytes(tmp_path / "src" / "total.js", src.encode("utf-8"))
    state, current = check_evidence(tmp_path, Evidence(path="src/total.js", line_start=3, line_end=5))
    assert state == "unstamped"
    assert current == hash_lines(["function total(items) {", "  return items.length;", "}"])
    assert check_evidence(tmp_path, Evidence(path="src/total.js", line_start=5, line_end=6))[0] == "missing"
    c = _claim(confidence="confirmed", evidence=[Evidence(path="src/total.js", line_start=4, line_end=4)])
    assert stamp_evidence(tmp_path, [c]) == 1 and c.evidence[0].hash == hash_lines(["  return items.length;"])
    assert verify_claims(tmp_path, [c])["passed"]


def test_crlf_file_verifies_the_same_ranges_as_its_lf_twin(tmp_path):
    lf = "const IVA = 0.19;\nfunction neto(total) {\n  return total / (1 + IVA);\n}\nmodule.exports = { neto };\n"
    _bytes(tmp_path / "lf" / "src" / "iva.js", lf.encode("utf-8"))
    _bytes(tmp_path / "crlf" / "src" / "iva.js", lf.replace("\n", "\r\n").encode("utf-8"))
    ranges = [(1, 1), (2, 4), (5, 5), (1, 5)]
    c = _claim(confidence="confirmed", evidence=[Evidence(path="src/iva.js", line_start=a, line_end=b) for a, b in ranges])
    assert stamp_evidence(tmp_path / "lf", [c]) == len(ranges)          # sellada en macOS o Linux…
    for side in ("lf", "crlf"):                                        # …y verificada en un checkout de Windows
        rep = verify_claims(tmp_path / side, [c])
        assert rep["passed"] and rep["evidence"] == {"ok": len(ranges), "unstamped": 0, "drifted": 0, "missing": 0}, side
        for ev in c.evidence:
            assert check_evidence(tmp_path / side, ev) == ("ok", ev.hash)
        beyond = Evidence(path="src/iva.js", line_start=5, line_end=6)
        assert check_evidence(tmp_path / side, beyond)[0] == "missing"  # las dos tienen cinco líneas, no seis


def test_evidence_path_written_with_backslashes_is_found(tmp_path):
    _bytes(tmp_path / "src" / "auth" / "login.js", b"function login() {}\n")
    assert check_evidence(tmp_path, Evidence(path="src\\auth\\login.js", line_start=1))[0] == "unstamped"
    assert check_evidence(tmp_path, Evidence(path="src\\auth\\nada.js", line_start=1))[0] == "missing"


# ------------------------------------------------------------------ render: carpeta de cada unidad
def _inside(base, path):
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except ValueError:
        return False


def test_unit_dir_keeps_safe_names_and_fixes_the_rest():
    for same in ("auth", "orders", "src/orders", "facturación", "pagos_v2", "pagos-v2", "API", "mi unidad", "v1.2"):
        assert unit_dir(same) == same                                  # lo ya renderizado no se mueve
    fixed = {u: unit_dir(u) for u in ("aux", "AUX", "pagos:v2", "pagos?v2", "pagos*v2", "nul.txt", "com1", "LPT9", "v1.",
                                      "fin ", "a\\b", "a|b", 'a"b', "a<b>", "src/con", "con/src", "../x", "..", ".", "",
                                      "C:\\x")}
    for unit, d in fixed.items():
        assert d != unit and d == unit_dir(unit)                       # estable: depende solo del nombre
        assert d and not d.startswith("/") and all(portable_name(seg) for seg in d.split("/")), (unit, d)
    assert len(set(fixed.values()) | {"pagos_v2", "aux", "x", "a/b"}) == len(fixed) + 4   # ninguna cae sobre otra
    # tramos vacíos o «.»: la misma carpeta que escribía la 1.4 (pathlib los ignoraba), y nunca fuera de units/
    assert unit_dir("src/orders/") == "src/orders" and unit_dir("./src/pagos") == "src/pagos"
    assert unit_dir("a//b") == "a/b" and unit_dir("/abs/x") == "abs/x"
    assert unit_dir("pagos:v2").startswith("pagos_v2-") and unit_dir("aux").startswith("_aux-")
    assert safe_name("encore-writer") == "encore-writer" and portable_name(safe_name("prn"))


def test_render_units_with_names_windows_cannot_create(tmp_path):
    out = tmp_path / "_encore_sdd"
    units = ["auth", "aux", "pagos:v2", "pagos?v2", "pagos_v2", "src/orders", "../fuga"]
    claims = [_claim(new_claim_id(u, 1), unit=u, statement="Afirmación de la unidad " + u) for u in units]
    written = render_units(out, claims)
    assert len(written) == 2 * len(units) and len({p.parent for p in written}) == len(units)
    assert all(_inside(out / "units", p) for p in written)
    assert not (tmp_path / "fuga").exists() and not (out / "fuga").exists()
    dirs = unit_dirs(units)
    for u in units:
        req = (out / "units" / dirs[u] / "requirements.md").read_text(encoding="utf-8")
        assert req.startswith("# " + u + " ") and "Afirmación de la unidad " + u in req and "unidad `" + u + "`" in req
        assert sum(1 for other in units if "Afirmación de la unidad " + other + " |" in req) == 1
    assert dirs["auth"] == "auth" and dirs["pagos_v2"] == "pagos_v2" and dirs["src/orders"] == "src/orders"
    assert (out / "units" / "src" / "orders" / "design.md").is_file()
    # la prosa del Writer se conserva al volver a renderizar, también en las carpetas con nombre corregido
    for u in ("auth", "aux", "pagos:v2"):
        p = out / "units" / dirs[u] / "requirements.md"
        p.write_text("Prosa del Writer sobre " + u + ".\n\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    assert render_units(out, claims) == written
    for u in ("auth", "aux", "pagos:v2"):
        assert (out / "units" / dirs[u] / "requirements.md").read_text(encoding="utf-8").startswith("Prosa del Writer sobre " + u)


@pytest.mark.skipif(os.name == "nt", reason="Windows no puede crear una carpeta llamada pagos:v2")
def test_folder_rendered_by_1_4_with_an_unusual_name_stays_where_it_is(tmp_path):
    out = tmp_path / "_encore_sdd"
    old = _bytes(out / "units" / "pagos:v2" / "requirements.md", "Prosa escrita con la 1.4.\n".encode("utf-8"))
    claims = [_claim("C-pagos-v2-001", unit="pagos:v2", statement="Afirmación de la unidad pagos:v2"),
              _claim("C-cobros-v2-001", unit="cobros:v2", statement="Afirmación de la unidad cobros:v2")]
    written = render_units(out, claims)
    assert old in written and old.read_text(encoding="utf-8").startswith("Prosa escrita con la 1.4.")
    assert "unidad pagos:v2 |" in old.read_text(encoding="utf-8")
    assert sorted(p.name for p in (out / "units").iterdir()) == sorted(["pagos:v2", unit_dir("cobros:v2")])
    # nunca vale como carpeta ya existente algo que sale de units/
    _bytes(out / "fuga" / "requirements.md", b"no tocar\n")
    render_units(out, [_claim("C-fuga-001", unit="../fuga", statement="Afirmación de la unidad que intenta salir")])
    assert (out / "fuga" / "requirements.md").read_bytes() == b"no tocar\n" and not (out / "fuga" / "design.md").exists()


def test_units_that_differ_only_in_case_do_not_share_a_folder(tmp_path):
    out = tmp_path / "_encore_sdd"
    old = out / "units" / "pagos" / "requirements.md"                  # proyecto ya renderizado con la unidad «pagos»
    _bytes(old, "Prosa escrita para pagos.\n".encode("utf-8"))
    claims = [_claim("C-Pagos-001", unit="Pagos", statement="Afirmación de la unidad Pagos"),
              _claim("C-pagos-001", unit="pagos", statement="Afirmación de la unidad pagos"),
              _claim("C-orders-001", unit="orders", statement="Afirmación de la unidad orders")]
    written = render_units(out, claims)
    dirs = unit_dirs(["Pagos", "pagos", "orders"], out / "units")
    assert dirs["pagos"] == "pagos" and dirs["orders"] == "orders"     # la que ya existía conserva su carpeta
    assert dirs["Pagos"].startswith("Pagos-") and dirs["Pagos"].lower() != "pagos"
    assert len({p.as_posix().lower() for p in written}) == 6           # seis archivos también donde no cuentan las mayúsculas
    kept = old.read_text(encoding="utf-8")
    assert kept.startswith("Prosa escrita para pagos.") and "unidad pagos |" in kept and "unidad Pagos |" not in kept
    other = (out / "units" / dirs["Pagos"] / "requirements.md").read_text(encoding="utf-8")
    assert "unidad Pagos |" in other and "unidad pagos |" not in other
    assert render_units(out, claims) == written                        # y no cambia al repetir
    # sin nada en disco, el reparto no depende del orden en que llegan las unidades
    assert unit_dirs(["b", "Pagos", "pagos"]) == unit_dirs(["pagos", "b", "Pagos"])
    assert len({d.lower() for d in unit_dirs(["Pagos", "pagos", "PAGOS"]).values()}) == 3
