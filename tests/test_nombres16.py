"""1.6: nombres nuevos (`/encoreidea` y seis agentes a pedido) y limpieza de lo que el paquete ya no trae."""
import json
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, __version__, global_setup as gs
from encorelab.agents.installer import MANIFEST, _sha, install, manifest_status, update
from encorelab.agents.registry import RENAMED, Registry, current_name
from encorelab.cli import AGENTS_ROOT
from tests.conftest import run_cli

OLD_SKILL = "---\nname: {name}\ndescription: versión anterior\n---\ntexto de la versión anterior\n"


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def _write(p, text):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "casa"
    h.mkdir()
    monkeypatch.setenv("ENCORELAB_HOME", str(h))
    return h


def _project(tmp_path, *extra):
    root = tmp_path / "proyecto"
    root.mkdir()
    assert run_cli(root, "init", "--yes", "--primary", "claude", *extra) == 0
    return root


def _as_before_the_rename(root, old, skills=(".claude/skills", ".agents/skills"), version="1.5.1"):
    """Deja el proyecto como lo dejó la versión anterior: el agente con su nombre viejo, anotado en el manifiesto."""
    mf = root / MANIFEST
    m = json.loads(_read(mf))
    new = RENAMED[old]
    for d in skills:
        if not (root / d / new).is_dir():
            continue
        for rel in [r for r in m["files"] if r.startswith(f"{d}/{new}/")]:
            (root / rel).unlink()
            m["files"].pop(rel)
        (root / d / new / "agents").rmdir() if (root / d / new / "agents").is_dir() else None
        (root / d / new).rmdir()
        skill = root / d / old / "SKILL.md"
        _write(skill, OLD_SKILL.format(name=old))
        m["files"][f"{d}/{old}/SKILL.md"] = _sha(skill)
    m["agents"] = sorted({old if a == new else a for a in m["agents"]})
    m["version"] = version
    _write(mf, json.dumps(m))


# ---------------------------------------------------------------- el paquete
def test_every_renamed_agent_is_gone_and_its_new_name_exists():
    names = set(Registry(AGENTS_ROOT).agents)
    for old, new in RENAMED.items():
        assert old not in names and current_name(old) in names, old
    assert current_name("encorenew") == "encoreidea" and current_name("encore-scout") == "encore-scout"
    assert "encoreidea" in gs.DOORS and "encorenew" not in gs.DOORS


def test_no_agent_text_names_a_retired_agent():
    """Un skill que manda a `/encorenew` o a `encore-new/SKILL.md` deja a la persona en un comando que no existe."""
    import re
    behind = []
    for old in RENAMED:
        pat = re.compile(r"(?<![A-Za-z0-9_-])" + re.escape(old) + r"(?![A-Za-z0-9]|-[A-Za-z0-9])")
        for p in sorted(Path(AGENTS_ROOT).rglob("*")):
            if p.is_file() and p.suffix in (".md", ".yaml", ".yml", ".json", ".py") and pat.search(_read(p)):
                behind.append(f"{old}: {p.relative_to(AGENTS_ROOT).as_posix()}")
    assert behind == []


def test_the_reconstructor_is_on_demand_and_not_part_of_the_default_install(tmp_path):
    spec = Registry(AGENTS_ROOT).agents["encore-reconstructor"]
    assert spec.bucket == "extended" and spec.team == "migration"
    root = _project(tmp_path)
    assert not (root / ".claude/skills/encore-reconstructor").exists()
    assert (root / ".claude/skills/encoreidea/SKILL.md").is_file()


# ---------------------------------------------------------------- encorelab update
def test_update_replaces_a_renamed_command_that_nobody_touched(tmp_path, home, capsys):
    root = _project(tmp_path)
    _as_before_the_rename(root, "encorenew")
    assert (root / ".claude/skills/encorenew/SKILL.md").is_file() and not (root / ".claude/skills/encoreidea").exists()

    res = update(root, AGENTS_ROOT)
    assert sorted(res["retired"]) == [".agents/skills/encorenew", ".claude/skills/encorenew"]
    for d in (".claude/skills", ".agents/skills"):
        assert not (root / d / "encorenew").exists()
        assert (root / d / "encoreidea" / "SKILL.md").is_file()
    assert any("`/encorenew` ahora se llama `/encoreidea`" in n for n in res["notes"])
    m = json.loads(_read(root / MANIFEST))
    assert m["version"] == __version__ and "encoreidea" in m["agents"] and "encorenew" not in m["agents"]
    assert not any("/encorenew/" in rel for rel in m["files"])
    st = manifest_status(root)
    assert not st["missing"] and not st["modified"]

    again = update(root, AGENTS_ROOT)                                        # idempotente
    assert again["retired"] == [] and not any("encorenew" in n for n in again["notes"])

    _as_before_the_rename(root, "encorenew")                                 # y lo dice quien corre el comando
    capsys.readouterr()
    assert run_cli(root, "update") == 0
    out = capsys.readouterr().out
    assert "2 retirados" in out and "`/encorenew` ahora se llama `/encoreidea`" in out


def test_update_keeps_a_renamed_command_the_person_edited(tmp_path, home):
    root = _project(tmp_path)
    _as_before_the_rename(root, "encorenew")
    mine = root / ".claude/skills/encorenew/SKILL.md"
    _write(mine, _read(mine) + "\nRegla de mi equipo.\n")
    extra = root / ".agents/skills/encorenew/notas.md"                       # un archivo que EncoreLab no puso
    _write(extra, "mis notas\n")

    res = update(root, AGENTS_ROOT)
    assert res["retired"] == []
    assert "Regla de mi equipo." in _read(mine) and extra.is_file()
    assert {".claude/skills/encorenew", ".agents/skills/encorenew"} <= set(res["kept"])
    assert any("`.claude/skills/encorenew` tiene cambios tuyos" in n for n in res["notes"])
    assert (root / ".claude/skills/encoreidea/SKILL.md").is_file()           # el nuevo llega igual
    assert ".claude/skills/encorenew/SKILL.md" in manifest_status(root)["modified"]


def test_update_never_removes_a_folder_it_did_not_install(tmp_path, home):
    root = _project(tmp_path)
    own = root / ".claude/skills/encore-new/SKILL.md"                        # mismo nombre que un retirado, pero de la persona
    _write(own, "---\nname: encore-new\ndescription: la mía\n---\nmi propia skill\n")
    res = update(root, AGENTS_ROOT)
    assert res["retired"] == [] and own.is_file()


def test_update_does_not_delete_through_a_link(tmp_path, home):
    root = _project(tmp_path)
    _as_before_the_rename(root, "encorenew", skills=(".claude/skills",))
    real = tmp_path / "dotfiles" / "encorenew"
    real.parent.mkdir()
    (root / ".claude/skills/encorenew").rename(real)
    try:
        (root / ".claude/skills/encorenew").symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("este sistema no deja crear enlaces")
    res = update(root, AGENTS_ROOT)
    assert ".claude/skills/encorenew" not in res["retired"]
    assert (real / "SKILL.md").is_file()


def test_update_follows_the_rename_of_an_extended_agent_asked_by_name(tmp_path, home):
    root = _project(tmp_path)
    res = install(root, AGENTS_ROOT, ["claude-code"], buckets=("extended",), only=["encore-greenfield", "encore-performance"])
    assert (root / ".claude/skills/encore-greenfield/SKILL.md").is_file()
    for old in ("encore-new", "encore-optimize"):
        _as_before_the_rename(root, old, skills=(".claude/skills",))
    m = json.loads(_read(root / MANIFEST))                                   # la versión anterior anotó los nombres viejos
    for s in m["selections"]:
        if s["only"]:
            s["only"] = sorted({"encore-greenfield": "encore-new", "encore-performance": "encore-optimize"}.get(x, x) for x in s["only"])
    _write(root / MANIFEST, json.dumps(m))

    res = update(root, AGENTS_ROOT)
    assert sorted(res["retired"]) == [".claude/skills/encore-new", ".claude/skills/encore-optimize"]
    assert (root / ".claude/skills/encore-greenfield/SKILL.md").is_file()
    assert (root / ".claude/skills/encore-performance/SKILL.md").is_file()
    m = json.loads(_read(root / MANIFEST))
    assert any(s["only"] == ["encore-greenfield", "encore-performance"] for s in m["selections"])
    assert not (root / ".claude/skills/encore-forward").exists()             # `--only` se sigue respetando


def test_a_project_that_had_the_reconstructor_keeps_it_after_update(tmp_path, home):
    """Pasó a los agentes a pedido: no se instala por defecto, pero a quien ya lo tenía no se le quita."""
    root = _project(tmp_path)
    src = Registry(AGENTS_ROOT).agents["encore-reconstructor"].dir
    m = json.loads(_read(root / MANIFEST))
    for f in sorted(p for p in src.rglob("*") if p.is_file()):
        rel = f".claude/skills/encore-reconstructor/{f.relative_to(src).as_posix()}"
        _write(root / rel, _read(f))
        m["files"][rel] = _sha(root / rel)
    m["version"] = "1.5.1"
    _write(root / MANIFEST, json.dumps(m))
    res = update(root, AGENTS_ROOT)
    assert res["retired"] == [] and (root / ".claude/skills/encore-reconstructor/SKILL.md").is_file()


# ---------------------------------------------------------------- encorelab setup (comandos de usuario)
def _old_doors(home, edited=False, version="1.5.1"):
    """Comandos de usuario como los dejó la 1.5: con `/encorenew` y sin `/encoreidea`."""
    gs.install(AGENTS_ROOT)
    mp = home / ".encorelab" / "global.json"
    data = json.loads(_read(mp))
    data["version"] = version
    doors = []
    for t, sub in (("claude", ".claude"), ("agents", ".agents")):
        base = home / sub / "skills"
        files = data["targets"][t]["files"]
        for rel in [r for r in files if r.startswith("encoreidea/")]:
            (base / rel).unlink()
            files.pop(rel)
        (base / "encoreidea" / "agents").rmdir()
        (base / "encoreidea").rmdir()
        door = base / "encorenew" / "SKILL.md"
        _write(door, OLD_SKILL.format(name="encorenew"))
        files["encorenew/SKILL.md"] = _sha(door)
        if edited:
            _write(door, _read(door) + "\nMi nota personal.\n")
        doors.append(door)
    _write(mp, json.dumps(data))
    return doors


def test_setup_swaps_the_old_idea_command_for_the_new_one(home, capsys):
    doors = _old_doors(home)
    res = gs.install(AGENTS_ROOT)
    assert res["ok"]
    for row in res["targets"]:
        assert row["retired"] == ["encorenew"] and row["stale"] == [] and "encoreidea" in row["installed"]
    for door in doors:
        assert not door.parent.exists()
        assert (door.parent.parent / "encoreidea" / "SKILL.md").is_file()
    st = gs.status()
    assert st["current"] and all("encorenew" not in r["skills"] and not r["not_installed"] for r in st["targets"])
    again = gs.install(AGENTS_ROOT)
    assert all(r["retired"] == [] for r in again["targets"])

    _old_doors(home)                                                         # por el comando, y lo cuenta
    capsys.readouterr()
    from encorelab.cli import main
    assert main(["setup"]) == 0
    assert "/encorenew ahora se llama /encoreidea: quité el anterior" in capsys.readouterr().out


def test_setup_keeps_an_old_idea_command_the_person_edited(home):
    doors = _old_doors(home, edited=True)
    res = gs.install(AGENTS_ROOT)
    assert res["ok"]                                                         # no es una instalación fallida
    for row in res["targets"]:
        assert row["stale"] == ["encorenew"] and row["retired"] == [] and "encoreidea" in row["installed"]
        assert any("tiene cambios tuyos" in n for n in gs.retired_notes(row))
    assert all("Mi nota personal." in _read(d) for d in doors)
    st = gs.status()
    assert all(r["modified"] == 1 and "encorenew" in r["skills"] for r in st["targets"])
    out = gs.uninstall()                                                     # y al desinstalar tampoco se borra
    assert all(str(d) in out["kept"] and d.is_file() for d in doors)


def test_the_automatic_refresh_also_swaps_the_command_and_says_so(home):
    doors = _old_doors(home)
    res = gs.refresh_if_stale(AGENTS_ROOT)
    assert res and all(r["retired"] == ["encorenew"] for r in res["targets"])
    notes = gs.refresh_notice(res)
    assert notes.count("encorelab: /encorenew ahora se llama /encoreidea: quité el anterior") == 1
    assert all(not d.exists() for d in doors)
    assert gs.refresh_if_stale(AGENTS_ROOT) is None
