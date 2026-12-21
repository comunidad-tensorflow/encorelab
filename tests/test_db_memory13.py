"""1.3: El Bodeguero (base de datos) y memoria para retomar con «continuar»."""
import json

from encorelab import ENCORE_DIR, db
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli
from tests.test_state_handoff_render import _pass_preflight

DDL = """
-- tienda
CREATE TABLE clientes (id SERIAL PRIMARY KEY, rut VARCHAR(12) NOT NULL UNIQUE, email TEXT, creado_en TIMESTAMPTZ DEFAULT now());
CREATE TABLE pedidos (
  id BIGINT,
  cliente_id INT,
  precio FLOAT,
  estado VARCHAR(20) NOT NULL CHECK (estado IN ('nuevo','pagado')),
  CONSTRAINT fk_cli FOREIGN KEY (cliente_id) REFERENCES clientes(id)
);
CREATE INDEX ix_ped_estado ON pedidos (estado);
CREATE VIEW v_ventas AS SELECT 1;
CREATE TRIGGER t_audit AFTER INSERT ON pedidos FOR EACH ROW EXECUTE FUNCTION f();
"""


def test_parse_ddl_and_lint():
    s = db.parse_ddl(DDL, "schema.sql")
    assert set(s["tables"]) == {"clientes", "pedidos"}
    ped = s["tables"]["pedidos"]
    assert ped["pk"] == [] and ped["fks"][0]["ref_table"] == "clientes" and ["estado"] in ped["indexes"]
    assert s["tables"]["clientes"]["pk"] == ["id"]
    assert s["objects"]["view"] == ["v_ventas"] and s["objects"]["trigger"] == ["t_audit"]
    rules = {(f["rule"], f["table"]) for f in db.lint(s)}
    assert ("DB-NO-PK", "pedidos") in rules
    assert ("DB-FK-NO-INDEX", "pedidos") in rules
    assert ("DB-MONEY-FLOAT", "pedidos") in rules
    assert ("DB-SENSITIVE", "clientes") in rules
    assert ("DB-NO-PK", "clientes") not in rules


def test_detect_engines(tmp_path):
    (tmp_path / "package.json").write_text('{"dependencies": {"pg": "^8", "ioredis": "^5", "@pinecone-database/pinecone": "1"}}', encoding="utf-8")
    (tmp_path / "app.py").write_text("from pymongo import MongoClient\n", encoding="utf-8")
    e = db.detect_engines(tmp_path)["engines"]
    assert {"postgresql", "redis", "pinecone", "mongodb"} <= set(e)
    assert e["mongodb"]["family"] == "documental" and e["pinecone"]["family"] == "vectorial"
    assert e["postgresql"]["evidence"].startswith("package.json:")


def test_db_phases_follow_the_database(legacy):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    assert run_cli(legacy, "facts") == 0                       # el fixture tiene migrations/001_init.sql
    sm = StateMachine(legacy)
    sm.advance()
    _pass_preflight(legacy, sm, route="rebuild")
    seq = sm.plan()
    assert seq.index("interpretacion") < seq.index("datos") < seq.index("generacion")
    assert seq.index("arquitectura") < seq.index("datos-objetivo") < seq.index("construccion")
    sm.state["database"] = False
    assert "datos" not in sm.plan() and "datos-objetivo" not in sm.plan()


def test_db_gates(legacy, capsys):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    assert db.gate_reasons(legacy, "legacy")
    assert run_cli(legacy, "db") == 0
    assert db.gate_reasons(legacy, "legacy") == []
    rep = json.loads((legacy / ENCORE_DIR / "db-legacy.json").read_text(encoding="utf-8"))
    assert set(rep["tables"]) == {"users", "orders"} and "postgresql" in rep["engines"]
    assert (legacy / "_encore_sdd/datos/esquema-detectado.md").read_text(encoding="utf-8").count("erDiagram") == 1
    # la base nueva: cada tabla antigua necesita destino
    out = legacy / "_encore_sdd/datos"
    assert any("mapeo.json" in r for r in db.gate_reasons(legacy, "target"))
    (out / "mapeo.json").write_text(json.dumps({"tables": [{"legacy": "users", "target": "usuarios", "action": "migrar"}]}), encoding="utf-8")
    assert any("orders" in r for r in db.gate_reasons(legacy, "target"))
    (out / "mapeo.json").write_text(json.dumps({"tables": [
        {"legacy": "users", "target": "usuarios", "action": "migrar"},
        {"legacy": "orders", "target": None, "action": "descartar", "note": "x"}]}), encoding="utf-8")
    assert any("nota" in r for r in db.gate_reasons(legacy, "target"))
    (out / "mapeo.json").write_text(json.dumps({"tables": [
        {"legacy": "users", "target": "usuarios", "action": "migrar"},
        {"legacy": "orders", "target": "pedidos", "action": "transformar", "note": "total a NUMERIC"}]}), encoding="utf-8")
    assert db.gate_reasons(legacy, "target") == []
    # entrega: el esquema nuevo se revisa y una tabla sin clave primaria bloquea
    assert any("--target" in r for r in db.gate_reasons(legacy, "build"))
    nxt = legacy / "_encore_next" / "migrations"; nxt.mkdir(parents=True)
    (nxt / "001.sql").write_text("CREATE TABLE pedidos (cliente_id INT NOT NULL, total NUMERIC(12,0) NOT NULL);", encoding="utf-8")
    assert run_cli(legacy, "db", "--target") == 1
    fid = json.loads((legacy / ENCORE_DIR / "db-target.json").read_text(encoding="utf-8"))["findings"][0]["id"]
    assert fid.startswith("D-no-pk") and db.gate_reasons(legacy, "build")
    (nxt / "001.sql").write_text("CREATE TABLE pedidos (id BIGSERIAL PRIMARY KEY, total NUMERIC(12,0) NOT NULL, created_at TIMESTAMPTZ);", encoding="utf-8")
    assert run_cli(legacy, "db", "--target") == 0 and db.gate_reasons(legacy, "build") == []


def test_db_asks_for_schema_when_missing(tmp_path, capsys):
    (tmp_path / "package.json").write_text('{"dependencies": {"mysql2": "^3"}}', encoding="utf-8")
    assert run_cli(tmp_path, "init", "--bare") == 0
    assert run_cli(tmp_path, "db") == 0
    out = capsys.readouterr().out
    assert "mysql" in out and "mysqldump --no-data" in out


def test_resume_shows_progress_and_answers(legacy, capsys):
    assert run_cli(legacy, "init", "--bare", "--project", "shop") == 0
    sm = StateMachine(legacy)
    sm.advance()
    _pass_preflight(legacy, sm, route="forge")
    sm.save()
    assert run_cli(legacy, "state", "checkpoint", "encore-scout", "progress=3/7", "ultimo=src/orders") == 0
    for q in ("¿Quién aprueba pedidos grandes?", "¿El despacho paga IVA?"):
        assert run_cli(legacy, "claims", "add", "--agent", "encore-detective", "--unit", "orders", "--kind", "business_rule",
                       "--confidence", "cacho", "--statement", "Regla sin evidencia suficiente", "--question", q) == 0
    first = json.loads((legacy / "_encore_sdd/claims/encore-detective.jsonl").read_text(encoding="utf-8").splitlines()[0])["id"]
    assert run_cli(legacy, "claims", "answer", first, "--confidence", "firme", "--note", "Solo gerencia comercial") == 0
    bit = (legacy / "_encore_sdd/memoria/bitacora.md").read_text(encoding="utf-8")
    assert "avance en «reconocimiento» · encore-scout: progress=3/7" in bit and f"respuesta a {first}" in bit
    assert "Solo gerencia comercial" in (legacy / "_encore_sdd/memoria/respuestas.md").read_text(encoding="utf-8")
    capsys.readouterr()
    assert run_cli(legacy, "resume") == 0
    out = capsys.readouterr().out
    assert "Avance en curso: encore-scout → progress=3/7" in out
    assert "Cachos: 1 pendiente(s)" in out and "1 respondido(s)" in out and "¿El despacho paga IVA?" in out
    assert "paso a paso" in out


def test_policy_tells_agents_that_continuar_is_enough():
    from encorelab.agents.installer import policy_block
    text = policy_block("_encore_sdd", "_encore_forward", True)
    assert "«Continuar» basta" in text and "encorelab resume" in text and "/encoredatos" in text
