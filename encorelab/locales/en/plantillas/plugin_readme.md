# EncoreLab: Claude Code plugin

To install: `/plugin marketplace add <dist folder>` and then `/plugin install encorelab@encorelab`.

To try it locally: `claude --plugin-dir ./encorelab-plugin`. To install from a marketplace: `/plugin marketplace add <repo>` and `/plugin install encorelab@<marketplace>`.

Commands: `/encorelab:encorelab` (entry point) · `/encorelab:encoreforge` · `/encorelab:encoreshift` · `/encorelab:encorecraft` · `/encorelab:encorebuild` · `/encorelab:encoreloop`.

Tailored route: `/encorelab:encorelab medida`, for something specific or when you do not know which route to take. It asks you a few simple questions and proposes a short route, from 1 to 3 stages.

The `encorelab` executable is in the PATH of the Claude Code shell (`bin/`): `encorelab` for macOS, Linux, and Git Bash, `encorelab.cmd` for PowerShell and cmd. The policy write guard only acts in projects that have `.encorelab/`.

## What you need

- Python 3.9 or later. On macOS and Linux, `python3` is used. On Windows, `python` is tried first, then `py -3`, and then `python3`; the first one that responds is used.
- On Windows, Git for Windows (Git Bash). The plugin's write guard is an `sh` script, and Claude Code runs it with Git Bash.

## Windows without Git Bash

Without Git Bash, Claude Code runs hooks in PowerShell, where `sh` does not exist and the write guard cannot start. When that happens, Claude Code may stop writes and questions in all your projects while the plugin is active. You have two ways out:

1. Install Git for Windows and open a new Claude Code session.
2. Turn off the plugin and use the write guard for each project: install the kernel (`pipx install encorelab` or `uv tool install encorelab`) and then run `encorelab init` (or `encorelab update`) in your project. That write guard calls `encorelab hook policy` and works in PowerShell too.

If you publish this folder in a repository, keep `.gitattributes`: it stops git from changing the line endings of the launchers.
