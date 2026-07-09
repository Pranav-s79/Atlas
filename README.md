# Atlas

*A safe-by-default, token-lean agent stack for Claude Code and Codex. Plan,
build, verify, gate.*

Atlas installs one disciplined workflow into any repo with a single command:
**intake → plan → build+verify → review → an evidence gate before anything is
pushed or deployed.** It ships copied, auditable, project-local files — no
symlinks, no API keys, no MCP by default, no dependency installs without your
say-so. Safety is enforced by hooks, not hope; token budgets are enforced by
scripts, not advice; and `atlas verify` proves the guardrails fire before you
trust them. Works on Claude Code **and** Codex.

> **Honesty up front.** Atlas *hardens common agent failure modes.* It is **not
> a sandbox** and makes **no security guarantee**. See `SECURITY.md`.

## v0 scope

v0 ships the **base** layer only and proves the core thesis:

- copied local install (no symlinks, no runtime downloads)
- Claude Code **and** Codex support from one source
- a deterministic safety guard (`PreToolUse`)
- a token-budget checker
- diff / log / test summarizers
- an evidence gate before push/deploy/publish
- `atlas verify` setup evals that prove the guards fire

Not in v0 (roadmap): fullstack / hardware / ML profiles, MCP, Headroom, a
marketplace, any public package.

## Install into a repo

```sh
# clone-and-run (recommended — read it first)
git clone https://github.com/Pranav-s79/Atlas
Atlas/bin/atlas install --recipe base --target /path/to/your/repo
cd /path/to/your/repo && atlas verify   # or: python .atlas/evals/verify.py .
```

The installer copies files only. It uses **no** sudo, installs **nothing**
globally, adds **no** API keys, enables **no** MCP, and touches **no**
dependencies. It backs up any file it would overwrite into
`.atlas/backups/<timestamp>/` and writes `.atlas/manifest.lock.json`.

## CLI

```
atlas install --recipe base [--target DIR]   copy the base layer into a repo
atlas verify [DIR]                            run the setup evals
atlas list                                    list layers / recipes
atlas audit [DIR]                             show what is installed
```

## What lands in your repo

```
CLAUDE.md  AGENTS.md          short index for each agent (generated form)
.claude/   settings.json, rules/, skills/ (5), agents/ (3 read-only)
.codex/    config.toml, hooks.json, rules/
.agents/   skills/            portable skill source (single source of truth)
.atlas/    scripts/ (guard + 3 summarizers + bloat checker), evals/, lock file
docs/atlas/                   audit guide, what-was-installed, safety policy
```

See `docs/atlas/what-was-installed.md` and `docs/atlas/audit.md`.

## The loop

intake → plan → build → verify → review → **evidence gate** → push/deploy.
Each stage is a skill; reviewers are read-only subagents; the evidence gate is
the signature guardrail.

## Repo layout (this source repo)

```
atlas/
├── README.md  SECURITY.md
├── install.sh                 copy-only installer
├── bin/atlas                  thin CLI (install | verify | list | audit)
├── layers/base/               the only v0 layer (see tree above)
├── tests/fixtures/            inputs the setup evals exercise
└── docs/research/             the design dossier
```

## Research

The design rationale, ecosystem survey, and risk register live in
`docs/research/atlas-research-dossier.md`.
