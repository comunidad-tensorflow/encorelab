import json

from encorelab.facts.scanner import build_facts, facts_slice


def test_facts_inventory_and_languages(legacy):
    f = build_facts(legacy)
    assert f["primary_language"] == "JavaScript"
    langs = {l["name"]: l for l in f["languages"]}
    assert langs["JavaScript"]["files"] == 6
    assert langs["SQL"]["files"] == 1
    assert f["totals"]["test_files"] == 1
    assert f["totals"]["code_files"] == 6  # 5 fuentes + bin, sin el test


def test_facts_dependencies_parsed(legacy):
    f = build_facts(legacy)
    by_path = {m["path"]: m for m in f["manifests"]}
    npm = by_path["package.json"]
    assert {d["name"] for d in npm["dependencies"]} == {"express", "pg", "jest"}
    assert next(d for d in npm["dependencies"] if d["name"] == "jest")["scope"] == "dev"
    pip = by_path["requirements.txt"]
    assert {d["name"]: d["version"] for d in pip["dependencies"]} == {"pandas": "==2.1.0", "requests": ">=2.31"}


def test_facts_modules_and_import_graph(legacy):
    f = build_facts(legacy)
    mods = {m["path"]: m for m in f["modules"]}
    assert {"src/auth", "src/orders", "src/payments"} <= set(mods)
    assert "src/payments" in mods["src/orders"]["depends_on"]
    assert "src/auth" in mods["src/payments"]["depends_on"]
    edges = {(e["from"], e["to"]) for e in f["module_edges"]}
    assert ("src/orders", "src/payments") in edges


def test_facts_entry_points_db_tests(legacy):
    f = build_facts(legacy)
    kinds = {e["type"] for e in f["entry_points"]}
    assert {"app_entry", "container", "cli_entry"} <= kinds
    assert any(d["type"] in ("migrations_dir", "sql", "ddl") for d in f["database_hints"])
    assert "jest" in f["test_summary"]["frameworks"]
    assert f["organization_suggestion"]["granularity"] in ("module", "hybrid")


def test_facts_is_deterministic(legacy):
    a = build_facts(legacy)
    b = build_facts(legacy)
    for k in ("files", "modules", "module_edges", "manifests", "languages"):
        assert json.dumps(a[k], sort_keys=True) == json.dumps(b[k], sort_keys=True)


def test_facts_slice_limits_context(legacy):
    f = build_facts(legacy)
    s = facts_slice(f, "src/auth")
    assert [m["path"] for m in s["modules"]] == ["src/auth"]
    assert all(p["path"].startswith("src/auth") for p in s["files"])
    whole = facts_slice(f)
    assert "files" not in whole["modules"][0]
