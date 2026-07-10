# Atlas

*A safe-by-default, token-lean agent stack for Claude Code and Codex. Plan,
build, verify, gate.*

## 30-second pitch

Atlas installs one disciplined workflow into any repo with a single command:
repo intake → plan → build+verify → review → an evidence gate before anything
is pushed or deployed. It ships copied, auditable, project-local files — no
symlinks, no API keys, no MCP by default, no dependency installs without your
say-so. Safety is enforced by hooks, not hope; token budgets are enforced by
scripts, not advice; and `atlas verify` proves the guardrails work before you
trust them. Works on Claude Code **and** Codex, from one source.

> **Honesty up front.** Atlas *hardens common agent failure modes.* It is
> **not a security sandbox** and makes **no security guarantee**. See
> `SECURITY.md`.

## What Atlas is

- A small, opinionated installer that copies a fixed set of files into your
  repo: instruction indexes, safety hooks, a token-budget checker, diff/log/
  test summarizers, five loop skills, and three read-only reviewer agents.
- Dual-target from one source: the same skills/agents/rules are authored once
  and land in both `.claude/` (Claude Code) and `.codex/` (Codex).
- Provable, not just documented: `atlas verify` runs a fixed set of checks
  against an installed repo and prints PASS/FAIL for each.

## What Atlas is not

- Not a security sandbox, and not a guarantee your repo is secure.
- Not a marketplace, a component catalog, or a general skill library.
- Not fullstack/hardware/ML profiles — v0 and v0.1 ship **base only**.
- Not MCP, not a proxy, not a dashboard, not a multi-agent orchestration
  framework. See `docs/atlas/ecosystem-boundaries.md` for the full list and
  the reasoning behind each boundary.

## Current scope (v1.0 release candidate)

**v0** proved the core thesis: copied local install, Claude Code + Codex
support, a deterministic safety guard, a token-budget checker, summarizers, an
evidence gate, and `atlas verify` setup evals.

**v0.1** hardened v0 without adding product surface: CI on Windows + Ubuntu,
an explicit backup-path test (the earlier manual test never actually hit a
file collision — this one forces it), a dogfood script against five real
public repos, a richer `atlas audit`, and public repo hygiene (license,
changelog, contributing guide, roadmap).

**v0.2** added the rules/evidence core:

- **Governance files**: `.atlas/rules.yml`, `.atlas/risk-map.yml`,
  `.atlas/test-map.yml` — repo-specific guardrails, risky-path mapping, and
  suggested test commands, parsed by a tiny stdlib-only YAML subset (no
  PyYAML dependency). See `docs/atlas/governance-files.md`.
- **`atlas doctor`** — a human-readable PASS/WARN/FAIL readiness report with
  a 0-100 score and concise next actions.
- **`atlas context`** — a compact, disposable context pack for an agent
  session (project identity, skills/agents, governance summary, git status,
  diff summary, optional task). Not persistent memory, not a dashboard. See
  `docs/atlas/context-command.md`.
- **`atlas evidence`** — generates the evidence artifact
  (`.atlas/evidence/evidence-latest.md`) a gated push/deploy/publish now
  needs: diff summary, test summary, risky paths, suggested tests, warnings,
  and an approval checklist. See `docs/atlas/evidence-gate.md`.
- **Guard integration**: `guard_precommand.py` now honors `.atlas/rules.yml`
  (additive-only patterns) and a new `--require-evidence` flag that blocks a
  gated command unless a fresh, matching evidence artifact exists.
  `--allow-gated` alone is unchanged from v0.1 for backward compatibility.

**v0.3–v0.6** added repo-local continuity (sessions, handoff, Dossier),
read-only update reporting, Claude/Codex workflow docs, and deterministic
fixture scenarios. **v0.7** hardens the evidence auditor: it reports factual
verification statuses, preserves rename/space-safe changed paths, and flags
unsupported explicit claims without guessing at prose.

Atlas still does not run Claude Code or Codex itself, still has no profiles,
no MCP, no dashboards, no swarms, no persistent memory, and no marketplace
behavior. It prepares local governance and evidence artifacts, nothing more.

Not yet in Atlas (see `ROADMAP.md`): fullstack/hardware/ML profiles, MCP,
Headroom, a marketplace, and an `atlas sessions` wrapper.

## Install into a repo

### Curl bootstrap (no clone)

This downloads the Atlas source archive to a temporary directory, runs the
same local copy-only installer, and removes the temporary files afterward:

```sh
curl -fsSL https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.sh \
  -o /tmp/atlas-bootstrap.sh \
  && sh /tmp/atlas-bootstrap.sh --target /path/to/your/repo
```

For a published release, download `bootstrap.sh` from that tag and pass the
matching archive ref, for example `--ref refs/tags/v1.0.0`. Review the script
before running it; Atlas deliberately does not recommend `curl | sh`.

### Clone and run

```sh
git clone https://github.com/Pranav-s79/Atlas
Atlas/bin/atlas install --recipe base --target /path/to/your/repo
```

```powershell
# Windows / PowerShell (bin/atlas is POSIX sh; invoke it via bash, which
# ships with Git for Windows)
git clone https://github.com/Pranav-s79/Atlas
bash Atlas/bin/atlas install --recipe base --target "C:\path\to\your\repo"
```

The installer copies files only. It uses **no** sudo, installs **nothing**
globally, adds **no** API keys, enables **no** MCP, and touches **no**
dependencies. It backs up any file it would overwrite into
`.atlas/backups/<timestamp>/` and writes `.atlas/manifest.lock.json`. It runs
`atlas verify` automatically at the end of install.

## Verify command

```sh
atlas verify /path/to/your/repo
# or, without the CLI wrapper:
python .atlas/evals/verify.py /path/to/your/repo
```

`atlas verify` proves — not just claims — that the guardrails fire: expected
files exist, instruction/skill files are under their size budget, a forbidden
command is blocked, a forbidden secret path is blocked, the summarizers
produce output, and the evidence gate refuses a push without evidence.

## Safety posture

Safety is enforced by a deterministic `PreToolUse` guard
(`.atlas/scripts/guard_precommand.py`), not by prose in an instruction file.
Three tiers: **hard-block** (secrets, destructive commands, force-push — no
override), **gated** (`git push`/deploy/publish/release — blocked until the
evidence gate passes), and **approval-required** (dependency installs, CI
edits, enabling MCP — pause and ask). Full policy in
`docs/atlas/safety-policy.md`.

**Atlas hardens common agent failure modes. It is not a sandbox.** A
determined local user, or an untrusted Codex project (Codex ignores project
`.codex/` layers there), can bypass local guardrails. See `SECURITY.md`.

## No API keys / no MCP by default

Nothing in Atlas requires an API key. MCP is off in both
`.claude/settings.json` and `.codex/config.toml`. Any future MCP support would
be opt-in, named per-server, and documented with a risk note — never a
default (see `docs/atlas/future-integrations.md`).

## Evidence gate

The signature guardrail. Before any push, deploy, publish, or release, the
`atlas-evidence-gate` skill must assemble a real diff summary, real test
results, the files changed, known risks, and the exact command — then stop and
wait for human approval. The guard hook enforces this mechanically: a bare
`git push` exits 2 (blocked) unless the gate has explicitly passed.

## Token-budget enforcement

Hard line/token limits on every instruction file, skill body, rule, and agent
— enforced by `check_context_bloat.py`, not left to discipline. Noisy tool
output (diffs, logs, test runs) is summarized by small, deterministic,
stdlib-only scripts *before* it reaches the model, instead of being read in
raw. No proxy, no model download, no third-party dependency.

## Validation status

| Target | Type | Result |
|---|---|---|
| Empty repo | Synthetic | atlas verify: 6/6 PASS |
| `HIF Detection` | Real, messy Python research repo | atlas verify: 6/6 PASS; summarizers run against real diff/log/pytest output |
| `Atlastest` | Dedicated dogfood repo | atlas verify: 6/6 PASS; no self-install recursion |
| Backup-path test (`tests/test_backup_path.sh`) | Synthetic, forced double-install | Backup dir created, backed-up content verified byte-identical, verify passes after reinstall |
| 5 public repos (`scripts/dogfood_repos.ps1`) | Real, unrelated (Python/RTL/Node) | install/verify/audit: 5/5 PASS each |

Full detail, exact commands, and known limitations:
[`docs/atlas-v0-test-plan.md`](docs/atlas-v0-test-plan.md). CI wires the
repeatable checks into every push/PR: `.github/workflows/ci.yml`.

## Dogfood repo examples

```powershell
# Clones (shallow) and validates against 5 real public repos, if not already present:
.\scripts\dogfood_repos.ps1
```

Repos used: `karpathy/micrograd`, `YosysHQ/picorv32`,
`mdn/express-locallibrary-tutorial`, `pallets/flask`, `expressjs/express`.
Only `atlas install` / `atlas verify` / `atlas audit` are run against them —
never `npm install`, `pip install`, `make`, or a test runner. Writes a local,
gitignored report to `docs/validation/dogfood-report-local.md`.

## CLI

```
atlas install --recipe base [--target DIR]   copy the base layer into a repo
atlas verify [DIR]                            run the setup evals
atlas list                                    list layers / recipes
atlas audit [DIR]                             show what is installed (manifest,
                                               file counts, detected skills/
                                               agents/scripts, missing-file and
                                               local-override warnings)
atlas doctor [DIR]                            PASS/WARN/FAIL readiness report
                                               + a 0-100 Atlas Readiness score
atlas context [DIR] [--task T] [--out PATH]   write a compact, disposable
                                               context pack for an agent session
                                               (embeds the latest handoff +
                                               the repo's definition of done)
atlas evidence [DIR] [--command C] [--task T] [--agent A] [--claim C] [--out P]
                                              write the evidence artifact
                                               required before a gated push/
                                               deploy/publish, plus a derived
                                               session record (v0.3)
atlas handoff [DIR] [--note TEXT] [--out P]   write .atlas/handoff/latest.md,
                                               the compact next-agent
                                               continuation summary (v0.3)
atlas update [DIR]                            READ-ONLY report of what a
                                               reinstall would add/overwrite
                                               (apply = atlas install) (v0.4)
```

The real session flow is: `atlas context` → make the change → pipe real test
output to `atlas evidence` → inspect its verification status and missing
evidence → obtain human approval if a command is gated → `atlas handoff`.
See [continuity](docs/atlas/continuity.md),
[evidence](docs/atlas/evidence-gate.md),
[Codex workflow](docs/atlas/codex-workflow.md), and
[Claude workflow](docs/atlas/claude-workflow.md). Session records remain
plain `.atlas/sessions/*.json`; `atlas sessions` is intentionally post-v1.
The frozen v1 CLI and release criteria are in
[release readiness](docs/atlas/release-readiness.md).

## What lands in your repo

```
CLAUDE.md  AGENTS.md          short index for each agent (generated form)
.claude/   settings.json, rules/, skills/ (5), agents/ (3 read-only)
.codex/    config.toml, hooks.json, rules/
.agents/   skills/            portable skill source (single source of truth)
.atlas/    rules.yml, risk-map.yml, test-map.yml   governance files (v0.2)
           scripts/ (guard + 3 summarizers + bloat checker + yaml-lite
                      parser + doctor + context + evidence), evals/, lock file
           context/           atlas-context.md lands here after `atlas context`
           evidence/          evidence-latest.md lands here after `atlas evidence`
docs/atlas/                   audit guide, what-was-installed, safety policy,
                               governance-files.md, evidence-gate.md,
                               context-command.md
```

See `docs/atlas/what-was-installed.md` and `docs/atlas/audit.md`.

## The loop

intake → plan → build → verify → review → **evidence gate** → push/deploy.
Each stage is a skill; reviewers are read-only subagents; the evidence gate is
the signature guardrail.

## Repo layout (this source repo)

```
atlas/
├── README.md  SECURITY.md  LICENSE  CHANGELOG.md  ROADMAP.md  CONTRIBUTING.md
├── install.sh                 copy-only installer
├── bin/atlas                  thin CLI (install|verify|list|audit|doctor|context|evidence)
├── layers/base/               the only v0/v0.1/v0.2 layer (see tree above)
├── tests/                     fixtures + backup-path/governance/context-evidence/guard-gate scripts
├── scripts/dogfood_repos.ps1  public-repo dogfood helper (Windows)
├── .github/workflows/ci.yml   CI: verify, install, doctor, context, evidence,
│                               backup-path, governance, guard-gate, bloat, guard
└── docs/
    ├── research/               the design dossier
    ├── validation/             the v0.1/v0.2 validation plans + local dogfood report
    ├── atlas-v0-test-plan.md   manual validation log, exact commands, limitations
    └── atlas/                  ecosystem boundaries, future integrations, safety policy,
                                 governance-files.md, evidence-gate.md, context-command.md
```

## Research

The design rationale, ecosystem survey, and risk register live in
`docs/research/atlas-research-dossier.md`. Scope boundaries and what's
deliberately deferred: `docs/atlas/ecosystem-boundaries.md` and
`docs/atlas/future-integrations.md`.
