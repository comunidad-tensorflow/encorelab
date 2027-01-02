{block_begin}
{regla_idioma}

# EncoreLab: redevelop software, once more and better, with governance

This project has **EncoreLab** installed. The idea behind it: *the agent claims, the kernel verifies*.
To start or pick up the work, type `{cmd}`: it reads `{encore_dir}/state.json` and goes on from the last
closed phase.

**"Continue" is enough.** If the person types only "continue", "go on", "go ahead", or something equivalent, with no command,
and `{encore_dir}/state.json` exists: run `encorelab resume`, read the latest entries in the logbook
(`{output_folder}/memoria/bitacora.md`) and go on with the command it points to (`Now: …`), from the recorded progress,
without repeating what is done or asking again what is already in `memoria/respuestas.md`. On autopilot
(`state.autopilot`), go on without pauses or questions; stage by stage, run the current stage and stop when it closes.

The acts can also be called directly:

| Command | Act | What it does |
|---|---|---|
| `{p}encorelab` | 0 · Preflight | Brief: way in, goal, metrics, brand, Examiners |
| `{p}encoreidea` | Idea | `nuevo` route: from an idea to an essence and specs (The Inventor) |
| `{p}encoreforge` | I · Forge | Understands the system: essence and specs with evidence + The Examiners |
| `{p}encoredatos` | Database | The Quartermaster: understands the current database and designs the new one with its migration |
| `{p}encoresereno` | Security | The Night Watchman: sweep of the legacy code (warns) and check of the new code (blocks) |
| `{p}encoreshift` | II · Shift | Future architecture, stack, migration, and plan |
| `{p}encorecraft` | III · Craft | UX/UI of the new version (if there is an interface) |
| `{p}encorebuild` | IV · Build | Verified ODD construction and delivery |
| `{p}encoreloop` | Encore | Check for drift, another round of The Examiners, or a new cycle |
| `{p}encoreauto` | Autopilot | The whole cycle in one go and without asking: it decides, leaves every decision in writing, and goes on |
| `{p}encoreresume` | Resume | After `/clear`: where the last agent left off and which command comes next |
| `{p}encorelab medida` | Tailored route | Something specific, or not knowing where to start: simple questions and a short route, from 1 to 3 stages |

Five ways in (`route` in the brief): idea → `nuevo` · idea about a system → `mejora` (always in a separate copy) ·
system → `forge` (understand it), `evoluciona` (same technology), or `rebuild` (better technology).

Besides those, there is a route outside the cycle: the **tailored route**, for something specific or for someone who does not know
where to start. If `encorelab resume` says "Route: tailored", `encorelab medida next` tells you the current step.
While the route is accepted or in progress, that route takes priority, and `encorelab state advance` is not used until it ends or the
person leaves it. If it is half built and the person wants the cycle, in step-by-step mode ask them whether to go on with it or leave it. In the
modes that do not ask, go on with the cycle, which archives the route on its own. The details are in `references/ruta-a-la-medida.md`,
inside the folder of the `encorelab` skill.

## Non-destructive rule

Never delete, modify, or overwrite files that were already in the project. EncoreLab
writes only in {folders}. Before writing outside those folders, read
`{encore_dir}/config.json` → `allowLegacyEdits` / `allowedPaths`; if it is missing or invalid,
treat it as `false`. Only the person edits that file.

## When to ask and when to decide

`encorelab mode` says how the person chose to work; only they can decide to go back to a mode that asks
(`encorelab mode paso --by human`).

- **Step by step** (`paso`): stage by stage. The agents ask only the decisive questions, one at a time: what changes the
  course, is not written down or in the evidence, and would force work to be redone. They decide whatever can wait,
  record it, and go on.
- **Autonomous stage** (`etapa`): stage by stage and without asking. Each stage runs on its own and stops when it closes.
- **Autopilot** (`piloto`): all stages in a row, without asking.

In the last two (`state.autopilot: true` or `state.answer_mode: file`), **no agent asks the person anything, requests inputs from them, or waits
for a confirmation**, either with a question tool (`AskUserQuestion`, `ask_user`, `request_user_input`) or
by writing the question at the end of its answer,
even if its `SKILL.md` says otherwise: it chooses the option that best serves the goal in the brief, records it with
`encorelab decide add --agent <agent> --question "…" --option "…" --chosen "…" --why "…" --impact alto|medio|bajo`
(high, medium, or low; `--claim <id>` if it resolves a gap), and goes on. The person answers later in
`{output_folder}/memoria/decisiones-piloto.md`, under "Your answer" in each one, and `encorelab decide review --from-file --by human`
applies it (or `encorelab decide review <id> --ok | --change "…" --by human`); that review belongs only to them, and no agent
writes in that file. The agent that fixes what the person changed records it with `encorelab decide applied <id> --note "…"`: without
that, the cycle cannot be completed. What nobody can decide for the person is neither
asked nor carried out; it is left prepared and recorded: writing outside the EncoreLab folders (except in the paths
the person opened up in `{encore_dir}/config.json`, and there only what passed the tests), deleting what already
existed, touching real databases or data, sending material outside the project, accepting risks, `--force`, changing the mode,
and anything irreversible. The details are in `references/piloto-automatico.md`, inside the folder of
the `encorelab` skill (`encorelab agents show encorelab --path` says where its `SKILL.md` is).

## Contract for the agents

0. **Shared memory.** Before starting work, every agent runs `encorelab resume` and reads the latest entries in
   `{output_folder}/memoria/bitacora.md`: they say what the previous agent did, its decisions, and what was left
   open. The kernel writes the logbook on each `state advance`; the agent leaves its decisions in the
   `decisions` field of the handoff. That way you can run `/clear` at any time without losing the thread.
   In the middle of a long phase, record progress with `encorelab state checkpoint <agent> key=value` (for example,
   `progress=3/7 last=units/payments`): it stays in the logbook, and `resume` shows it to whoever picks up the work.
1. The facts about the repository are in `{encore_dir}/facts.json` (generated by `encorelab facts`): use them
   instead of exploring the tree again.
2. Every statement about the system is recorded as a **claim** in `{output_folder}/claims/<agent>.jsonl`
   with `path:line` evidence. 🟢 only if the kernel can verify it (`encorelab verify`).
3. No agent ends with "done": it delivers a JSON **handoff** in `{output_folder}/handoffs/` and
   validates it with `encorelab handoff validate`.
4. The orchestrator moves to the next phase with `encorelab state advance`, which rejects the transition if
   artifacts are missing, the handoff is invalid, there are 🟢 claims without evidence, The Examiners have not reconciled their verdicts (dual mode),
   there are ODD tasks marked without evidence, or The Night Watchman found open critical or high risks in the new code.
{block_end}
