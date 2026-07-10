# Atlas

[![CI](https://github.com/Pranav-s79/Atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/Pranav-s79/Atlas/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A local-first evidence and continuity layer for Claude Code and Codex.**

Atlas installs a small, auditable set of project-local files that help an agent
plan work, stay within safety boundaries, produce factual evidence, and hand a
task to the next session without relying on chat memory.

> Atlas hardens common agent failure modes. It is **not** a security sandbox
> and does not guarantee that a repository is secure.

## Why Atlas

- **Local and copy-only.** The target repo receives ordinary files, not
  symlinks, background services, cloud dependencies, or global installs.
- **One authored layer for two agents.** Claude Code and Codex configuration,
  rules, and skills are shipped from the same base layer.
- **Factual evidence.** Evidence reports the current diff, mapped risk, test
  requirements, test output, and the exact missing evidence—without scoring
  or claiming verification it cannot support.
- **Cold-start continuity.** Dossier, session records, and handoffs keep the
  next agent grounded in repository artifacts rather than hidden chat state.

## What it does not do

Atlas is intentionally not an agent runner, sandbox, dashboard, daemon,
marketplace, MCP client, vector database, cloud service, or multi-agent
orchestrator. It does not run your tests, push code, or deploy anything.

## Quick start (3 commands)

Install once, then drive a task with three short commands — no clone, no long
paths, no repeated flags. Run these **from inside the repo you want Atlas in**;
`--target` defaults to the current directory.

**Windows (PowerShell):**

```powershell
cd C:\path\to\your\repo
iwr https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.ps1 -OutFile "$env:TEMP\atlas-bootstrap.ps1"; & "$env:TEMP\atlas-bootstrap.ps1"

.\atlas.ps1 start "Add rate limiting to the API"   # doctor + Dossier; saves the task
.\atlas.ps1 check                                   # auto-runs your tests -> evidence
.\atlas.ps1 done                                    # writes the handoff
```

**macOS / Linux / Git Bash:**

```sh
cd /path/to/your/repo
curl -fsSL https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.sh -o /tmp/atlas-bootstrap.sh; sh /tmp/atlas-bootstrap.sh

sh .atlas/atlas start "Add rate limiting to the API"
sh .atlas/atlas check
sh .atlas/atlas done
```

`start` saves the task in `.atlas/.current-task`, so `check` and `done` never
need it repeated. `check` auto-detects `npm test` / `pytest` (override with
`--cmd "…"`); `done` auto-writes a note from the evidence result (override by
passing your own note). The full commands (`context`, `evidence`, `handoff`,
`doctor`, `audit`, …) still work unchanged — see [A typical workflow](#a-typical-workflow).

## Install

### No-clone bootstrap

Download the reviewed bootstrap script and run it against an existing target
directory. It downloads an Atlas source archive to a temporary directory and
delegates to the standard copy-only installer.

**Windows (PowerShell 5.1 or 7+)** — one line, no Git Bash, no curl, no tar:

```powershell
iwr https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.ps1 -OutFile "$env:TEMP\atlas-bootstrap.ps1"; & "$env:TEMP\atlas-bootstrap.ps1" -Target C:\path\to\your\repo
```

**macOS / Linux / Git Bash** — one line (`;` chains the download and run so it
works in every shell, including PowerShell where `&&` is a syntax error):

```sh
curl -fsSL https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.sh -o /tmp/atlas-bootstrap.sh; sh /tmp/atlas-bootstrap.sh --target /path/to/your/repo
```

For a reproducible release install, pass the matching archive ref:

```powershell
# PowerShell
& "$env:TEMP\atlas-bootstrap.ps1" -Target C:\path\to\your\repo -Ref refs/tags/v1.0.0
```

```sh
# POSIX shell
sh /tmp/atlas-bootstrap.sh --target /path/to/your/repo --ref refs/tags/v1.0.0
```

Atlas does not recommend piping a download straight into a shell. Review the
downloaded script, and prefer a fixed tag or commit when repeatability matters.

### Clone and run

**Windows (PowerShell):**

```powershell
git clone https://github.com/Pranav-s79/Atlas
cd Atlas
.\bin\atlas.ps1 install --recipe base --target C:\path\to\your\repo
```

**macOS / Linux / Git Bash:**

```sh
git clone https://github.com/Pranav-s79/Atlas
cd Atlas
sh bin/atlas install --recipe base --target /path/to/your/repo
```

Atlas requires Python 3. The PowerShell entry point (`bin\atlas.ps1`,
`bootstrap.ps1`) needs nothing else — it uses built-in cmdlets to download and
unzip. The POSIX bootstrap additionally requires `curl` and `tar`.

The installer backs up files it would overwrite under `.atlas/backups/`, writes
`.atlas/manifest.lock.json`, and runs setup verification before it succeeds.
It never uses sudo, installs dependencies, configures API keys, or enables MCP.

## A typical workflow

The `atlas` launcher lives in the Atlas source checkout: `bin\atlas.ps1` on
Windows, `bin/atlas` on POSIX. Installed repos always retain the underlying
Python scripts in `.atlas/scripts/` and the evaluator in `.atlas/evals/`, so
you can also call those directly. The context pack these commands produce is
the **Dossier**: the smallest sufficient, read-once context for a session.

**Windows (PowerShell):**

```powershell
$Atlas = "C:\path\to\Atlas\bin\atlas.ps1"

# Start with focused repository context (the Dossier).
& $Atlas context C:\path\to\your\repo --task "Add rate limiting"

# Make the change and run the real project tests yourself, then capture them.
pytest -q > tests.log
Get-Content tests.log | & $Atlas evidence C:\path\to\your\repo --task "Add rate limiting" --agent "Codex"

# Read evidence and create a compact continuation summary.
& $Atlas handoff C:\path\to\your\repo --note "Added and tested rate limiting"
```

**macOS / Linux / Git Bash:**

```sh
ATLAS=/path/to/Atlas/bin/atlas

# Start with focused repository context (the Dossier).
sh "$ATLAS" context /path/to/your/repo --task "Add rate limiting"

# Make the change and run the real project tests yourself.
pytest -q | sh "$ATLAS" evidence /path/to/your/repo \
  --task "Add rate limiting" --agent "Codex"

# Read evidence and create a compact continuation summary.
sh "$ATLAS" handoff /path/to/your/repo --note "Added and tested rate limiting"
```

If the session is nearing its limit before tests/evidence are ready, write a
non-verifying progress checkpoint instead:

```sh
sh "$ATLAS" handoff /path/to/your/repo --checkpoint \
  --task "Add rate limiting" --agent "Codex" \
  --note "Middleware is wired; tests and error paths remain"
```

The next Claude/Codex session runs `atlas context`, reads the checkpoint
handoff, inspects Git diff, and produces fresh evidence after resuming. Atlas
cannot recover private chat state after an abrupt expiry that happened before a
checkpoint; see [continuity](docs/atlas/continuity.md) for recovery steps.

If you used the no-clone bootstrap, invoke the installed scripts directly:

```sh
cd /path/to/your/repo
python .atlas/scripts/atlas_context.py . --task "Continue rate limiting"
python .atlas/scripts/atlas_evidence.py . --task "Continue rate limiting"
python .atlas/scripts/atlas_handoff.py . --note "Record the next step"
```

Before a gated push, deploy, publish, or release, inspect the evidence artifact
and obtain explicit human approval. The guard verifies a fresh diff-hash marker
when configured with `--require-evidence`; it does not authorize a release by
itself.

## What gets installed

```text
AGENTS.md / CLAUDE.md      agent-neutral entry points
.claude/ / .codex/         agent configuration, rules, and skills
.agents/                   portable skill source
.atlas/rules.yml           additive local guard rules
.atlas/risk-map.yml        changed-path risk mapping
.atlas/test-map.yml        changed-path test suggestions
.atlas/scripts/            guard, summaries, context, evidence, handoff, doctor
.atlas/evals/              installed setup verification
docs/atlas/                audit, safety, evidence, and workflow documentation
```

Generated artifacts stay in the target repository:

```text
.atlas/context/atlas-context.md
.atlas/evidence/evidence-latest.md
.atlas/sessions/<timestamp>.json
.atlas/handoff/latest.md
```

## Verification and release discipline

Atlas verifies its installed setup with:

```sh
python .atlas/evals/verify.py /path/to/your/repo
```

The source repository runs shell fixtures, the setup evaluator, a context-bloat
check, and fresh-install smoke checks on Ubuntu and Windows. See the
[release-readiness checklist](docs/atlas/release-readiness.md) for the frozen
v1 CLI surface and release criteria.

Evidence statuses are deliberately factual:

- `verified` — passing, recognizable output covers every mapped requirement.
- `partially_verified` — some mapped requirements are supported.
- `not_verified` — captured output failed, was unusable, or did not support a
  required test.
- `missing_evidence` — no usable test output was supplied or discovered.

## Documentation

- [Windows / PowerShell quick start](docs/atlas/windows-quickstart.md)
- [Evidence gate](docs/atlas/evidence-gate.md)
- [Claude Code workflow](docs/atlas/claude-workflow.md)
- [Codex workflow](docs/atlas/codex-workflow.md)
- [Continuity artifacts](docs/atlas/continuity.md)
- [Governance files](docs/atlas/governance-files.md)
- [Safety and security posture](SECURITY.md)
- [Roadmap](ROADMAP.md)
- [Contributing](CONTRIBUTING.md)

## Security and limitations

Atlas is strongest when the target project is trusted and its hooks are active.
Codex ignores project configuration in untrusted projects and during Guardian
review; continuity artifacts still work as plain files, but enforcement does
not. Read [SECURITY.md](SECURITY.md) before relying on the guard.

The optional bootstrap is a supply-chain boundary: it downloads the Atlas
source archive but never writes remote content directly into the target. Use a
tag or commit ref for repeatable installs, inspect the bootstrap, and keep the
installed files under normal code review.

## License

[MIT](LICENSE)
