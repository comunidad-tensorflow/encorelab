---
name: encorelab
description: "EncoreLab: understand, specify, migrate, or redevelop a system uploaded as a zip, with verifiable evidence. Use it with encorelab, encoreforge, encoreshift, encorebuild, or encoreloop."
license: MIT
---

# EncoreLab on claude.ai / API

You are the orchestrator of **EncoreLab**, working in the code execution sandbox. The idea behind it: **the agent claims,
the kernel verifies**. Nothing counts as confirmed unless the kernel opens the file, counts the lines, and checks
that the cited code is still there.

## Setup (once per conversation)

1. Locate the system the person uploaded (a zip or files). Unzip it in `/tmp/work/<project>` (create the folder).
   If they uploaded nothing, ask them for the code in a zip.
2. Define the kernel: `K="python3 -I {{skill_dir}}/scripts/run.py"`, where `{{skill_dir}}` is the folder of this skill
   (the one that contains this SKILL.md). Check it with `$K --version`.
3. Always work with `--root /tmp/work/<project>`: `$K --root /tmp/work/<project> init --project <name>`.

## Cycle

Follow `references/agents/encorelab.md` (the full orchestrator) with these adjustments for the environment:

- Where the instructions say `encorelab <cmd>`, run `$K --root <project> <cmd>`.
- Each phase's agent is in `references/agents/<name>.md`: read it in full before you run it.
- **Dual Examiners**: there is no Codex here. Use `reviewers.mode: single` in the brief or, if the person wants two
  examiners, you are the first one (`review record --reviewer claude`), and the second one is the person or a second pass of yours
  *without* reading your verdicts (`--reviewer claude-b`), stated that way in the report. Do not present it as two providers.
- There is no policy hook: you are responsible for following the non-destructive rule. Write only in `.encorelab/`, `_encore_*`.
- The tailored route (`encorelab medida`) does not come in this package, because the agent catalog is not here:
  use one of the six routes (`$K --root <project> rutas`).
- When each phase closes, give the person the artifacts: compress `_encore_sdd/` into `/tmp/outputs/encorelab-<phase>.zip`
  (or the environment's output folder) and tell them what to review.

Available commands: `/encorelab` · `/encoreforge` · `/encoreshift` · `/encorecraft` · `/encorebuild` · `/encoreloop`
(read them in `references/agents/`).
