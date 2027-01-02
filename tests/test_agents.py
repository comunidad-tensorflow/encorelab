from pathlib import Path

from encorelab.agents.installer import install, manifest_status, uninstall
from encorelab.agents.registry import Registry, parse_frontmatter

AGENTS = Path(__file__).resolve().parent.parent / "encorelab" / "locales" / "es" / "skills"


def test_frontmatter_parser_handles_nested_maps_and_lists():
    fm, body = parse_frontmatter('---\nname: x\ndescription: "a: b, c"\nflag: true\nencorelab:\n  team: t\n  reads: [".encorelab/facts.json", "b"]\n  tags:\n    - uno\n    - dos\n---\ncuerpo\n')
    assert fm["name"] == "x" and fm["description"] == "a: b, c" and fm["flag"] is True
    assert fm["encorelab"]["team"] == "t" and fm["encorelab"]["reads"] == [".encorelab/facts.json", "b"]
    assert fm["encorelab"]["tags"] == ["uno", "dos"] and body.strip() == "cuerpo"


def test_registry_has_all_96_agents_and_passes_doctor():
    reg = Registry(AGENTS)
    assert len(reg.agents) == 96
    assert reg.doctor() == []
    teams = {t: len(v) for t, v in reg.teams().items()}
    assert teams["core/discovery"] == 7 and teams["core/commands"] == 11 and teams["core/data"] == 1 and teams["core/security"] == 1 and teams["core/ideation"] == 1 and teams["core/build"] == 2
    assert teams["core/design"] == 2 and teams["extended/forward"] == 14 and teams["vendored/frontend"] == 2
    orchestrators = [a.name for a in reg.agents.values() if a.role == "orchestrator"]
    assert {"encorelab", "encoreforge", "encoreloop", "encoreauto"} <= set(orchestrators) and all(reg.agents[o].invocation == "model" for o in orchestrators)
    core = reg.agents["encore-archaeologist"]
    assert core.emits_claims and core.phase == "excavacion" and core.language == "es" and core.ported_from is None
    ported = reg.agents["encore-prune"]
    assert ported.ported_from == "reversa-prune@1.3.6" and ported.invocation == "user"


def test_ported_agents_carry_contract_and_renames():
    txt = (AGENTS / "extended/forward/encore-coding/SKILL.md").read_text(encoding="utf-8")
    assert "## Contrato EncoreLab" in txt
    body = txt.split("---", 3)[3]  # después del bloque de contrato
    assert "reversa-" not in body and "_reversa_" not in body and ".reversa/" not in body
    # la palabra portuguesa en prosa se conserva (no se destruye "engenharia reversa")
    scout_old = (AGENTS / "core/shared/encore-extract-soul/SKILL.md").read_text(encoding="utf-8")
    assert "encore-" in scout_old


def test_install_is_non_destructive_and_uninstall_keeps_user_changes(legacy):
    (legacy / "CLAUDE.md").write_text("# Mis reglas\n", encoding="utf-8")
    res = install(legacy, AGENTS, ["claude-code", "codex"], buckets=("core",), project="shop")
    assert res["agents"] == 30
    assert (legacy / ".claude/skills/encorelab/SKILL.md").exists()
    assert (legacy / ".agents/skills/encore-scout/agents/openai.yaml").exists()
    claude_md = (legacy / "CLAUDE.md").read_text(encoding="utf-8")
    assert claude_md.startswith("# Mis reglas") and "encorelab:begin" in claude_md  # merge, no sobrescritura
    assert (legacy / "AGENTS.md").exists() and (legacy / ".encorelab/state.json").exists()
    st = manifest_status(legacy)
    assert st["installed"] and not st["modified"]
    # el usuario edita una skill → el desinstalador la conserva
    p = legacy / ".claude/skills/encore-scout/SKILL.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n# nota mía\n", encoding="utf-8")
    assert manifest_status(legacy)["modified"] == [".claude/skills/encore-scout/SKILL.md"]
    res = uninstall(legacy)
    assert ".claude/skills/encore-scout/SKILL.md" in res["kept"]
    assert p.exists() and not (legacy / ".claude/skills/encorelab/SKILL.md").exists()
    assert (legacy / "CLAUDE.md").read_text(encoding="utf-8").strip() == "# Mis reglas"
    assert not (legacy / "AGENTS.md").exists() and not (legacy / ".encorelab").exists()
    assert (legacy / "src/auth/auth.service.js").exists()  # el legado no se toca
