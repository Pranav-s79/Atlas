# Atlas

[![CI](https://github.com/Pranav-s79/Atlas/actions/workflows/ci.yml/badge.svg)](https://github.com/Pranav-s79/Atlas/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A local-first evidence and continuity layer for Claude Code and Codex.**

ATLAS installs a small, auditable set of repository-local files that helps an
agent plan work, respect explicit safety boundaries, produce factual evidence,
and continue from a handoff without relying on chat memory.

> ATLAS hardens common agent failure modes. It is not a security sandbox and
> does not guarantee that a repository is secure.

## Quick start

Install the native Python CLI once — no manual clone, Bash, curl, daemon, or
cloud account. Python 3.10+ and Git are the only requirements.

```sh
python -m pip install git+https://github.com/Pranav-s79/Atlas
```

> The package name **`atlas-local`** is reserved for this project; once the
> owner publishes the prepared release, the canonical command becomes
> `python -m pip install atlas-local` (or `pipx install atlas-local`). See
> [the release runbook](https://github.com/Pranav-s79/Atlas/blob/main/docs/atlas/pypi-release.md).

Then, once per repository:

```sh
cd path/to/your/repo
atlas init
```

After `atlas init`, use Claude or Codex normally. The generated `CLAUDE.md` and
`AGENTS.md` instruct the agent to run the bounded lifecycle automatically:

```text
atlas task start "Add rate limiting" --agent Codex
# agent reads the Dossier, edits, and runs the project tests
atlas task finish --agent Codex --test-results tests.log --note "Added rate limiting"
```

The user reviews `.atlas/evidence/evidence-latest.md` and separately approves
any commit, push, deploy, publish, or release. ATLAS never performs or approves
those actions.

## How a task flows

```mermaid
flowchart LR
    A[You: prompt Claude or Codex] --> B[Agent: atlas task start]
    B --> C[Dossier written<br/>.atlas/context/]
    C --> D[Agent edits code<br/>runs project tests]
    D --> E[Agent: atlas task finish<br/>--test-results tests.log]
    E --> F[Evidence + session record<br/>+ handoff written]
    F --> G{You review evidence}
    G -->|approve| H[You commit / push]
    G -->|more work| I[Next agent: atlas task resume]
    I --> C
```

Every box writes or reads bounded repository files — no chat memory, no
background process. Either agent can resume the other's work from the handoff
(`atlas task resume`), which is how a Claude session continues Codex work and
vice versa.

## Autonomous task lifecycle

- `atlas task start "task"` finds the Git root, runs readiness checks, writes
  the Dossier, and records bounded versioned state in `.atlas/task/active.json`.
- `atlas task status` reports the branch, starting commit, changed-file count,
  artifact presence, and next action. `--json` provides stable structured data.
- `atlas task finish` consumes an optional bounded UTF-8 `--test-results` file,
  generates evidence and a schema-0.1 session record, writes the handoff, and
  reports missing evidence without claiming unsupported verification.
- `atlas task resume` reads the latest handoff, refreshes the Dossier, and emits
  a compact Claude/Codex continuation prompt.

There is no watcher, hidden hook, transcript capture, automatic commit,
automatic push, or automatic gate approval. A near-limit session may still use
the explicit non-verifying `atlas handoff --checkpoint` command.

## Native command reference

```text
atlas --help / --version
atlas init [REPO]
atlas install --recipe base --target REPO   compatibility spelling
atlas verify [REPO]
atlas list
atlas audit [REPO]
atlas doctor [REPO]
atlas context [REPO] --task TEXT
atlas evidence [REPO] --task TEXT --agent NAME
atlas handoff [REPO] --note TEXT
atlas update [REPO]
atlas task start|status|finish|resume
atlas sessions list|show|timeline
```

The current repository is the default. Pass a positional repository path on a
command or place global `--repo PATH` before the command. Source-checkout
`bin/atlas` and `bin/atlas.ps1` remain thin compatibility shims. The earlier
`start/check/done` flow remains available for compatibility, but new agent
instructions use `atlas task ...`.

## Session inspection / future Vigil Phase 0

ATLAS can inspect its existing local `.atlas/sessions/*.json` archive. This is
the bounded first reader capability described by the Arx architecture; it is
not a standalone Vigil module and does not make Vigil production-ready.

```text
atlas sessions list --limit 20
atlas sessions list --json
atlas sessions show 2026-07-10T12-00-00Z
atlas sessions show 2026-07-10T12-00-00Z --json
atlas sessions timeline --agent Codex --status verified --risk high --limit 20
```

Readers validate `schemaVersion` before consuming a record. Malformed,
schema-incomplete, and unsupported future records are reported and never
silently reinterpreted. List output is newest-first; timeline output is a
bounded chronology. No dashboard, database, score, LLM summary, live watch, or
cloud sync is involved.

## Artifacts and privacy

Installation copies ordinary authored files and writes a local lock file:

```text
AGENTS.md / CLAUDE.md
.claude/ / .codex/ / .agents/
.atlas/rules.yml / risk-map.yml / test-map.yml
.atlas/scripts/ / .atlas/evals/
.atlas/manifest.lock.json
.atlas/backups/<timestamp>/
```

Task output remains in the target repository:

```text
.atlas/task/active.json
.atlas/context/atlas-context.md
.atlas/evidence/evidence-latest.md
.atlas/sessions/<timestamp>.json
.atlas/handoff/latest.md
```

ATLAS uses Git state, local files, YAML/JSON/Markdown, and explicitly supplied
test output. It does not store chat transcripts, secret values, personal data,
telemetry, or global cross-repository memory.

**Updating:** upgrade the package (`pip install --upgrade ...`), then run
`atlas update` in a repo for a read-only report of what a reinstall would
change; apply it with `atlas init` (overwritten files are backed up under
`.atlas/backups/<timestamp>/`).

**Removing:** `python -m pip uninstall atlas-local` removes only the CLI.
Repository-local artifacts are ordinary files you own; delete `.atlas/`,
`.claude/`, `.codex/`, `.agents/`, `AGENTS.md`, and `CLAUDE.md` yourself if
you want them gone.

## Validation and synthetic data

The primary dependency-free validation path is:

```text
python tools/validate.py
python tools/generate_synthetic_fixtures.py --check
python -m compileall -q atlas_cli layers/base/.atlas/scripts
```

The generated corpus under `tests/fixtures/synthetic/generated/` is clearly
labeled, deterministic, schema-checked test data. Synthetic data proves
mechanical behavior and edge-case handling. It is not real usage, production
history, dogfood evidence, or proof that a future Arx module exists. The POSIX
shell and PowerShell regression suites remain in CI for compatibility parity.

## Troubleshooting

- **`atlas` command not found:** activate the Python environment used for
  installation, ensure its scripts directory is on `PATH`, or run
  `python -m atlas_cli`.
- **Wrong Python:** run `python --version`; ATLAS requires Python 3.10+.
- **Not inside a Git repository:** change to the repository root or pass
  `--repo PATH`. `atlas init` intentionally rejects non-Git targets.
- **Malformed session:** run `atlas sessions list`; the warning names the file.
  Repair or archive it explicitly—ATLAS will not guess its meaning.
- **Unsupported schema:** upgrade to a reader supporting that version or keep
  the record for a future ATLAS release.
- **Stale evidence:** regenerate evidence after the Git diff changes.
- **Missing tests:** run the mapped commands shown by evidence and provide the
  captured output to `atlas task finish --test-results PATH`.

## Security and limitations

ATLAS is local-first and agent-agnostic, but its hooks are not a security
boundary. Codex may ignore project configuration in untrusted projects or
during Guardian review. ATLAS does not run agents, install project
dependencies, deploy, publish, or infer whether free-form claims are true. Read
[SECURITY.md](https://github.com/Pranav-s79/Atlas/blob/main/SECURITY.md) and the
[evidence-gate documentation](https://github.com/Pranav-s79/Atlas/blob/main/docs/atlas/evidence-gate.md)
before relying on gated workflows.

Developer/source-checkout instructions live in
[CONTRIBUTING.md](https://github.com/Pranav-s79/Atlas/blob/main/CONTRIBUTING.md).
Additional references:
[Windows quick start](https://github.com/Pranav-s79/Atlas/blob/main/docs/atlas/windows-quickstart.md),
[continuity](https://github.com/Pranav-s79/Atlas/blob/main/docs/atlas/continuity.md),
[governance files](https://github.com/Pranav-s79/Atlas/blob/main/docs/atlas/governance-files.md),
the [roadmap](https://github.com/Pranav-s79/Atlas/blob/main/ROADMAP.md), and the
[changelog](https://github.com/Pranav-s79/Atlas/blob/main/CHANGELOG.md) for the
latest shipped capabilities.

ATLAS is the first module of the [Arx ecosystem](https://github.com/Pranav-s79/Arx);
future modules (Vigil, AgentLab, and others) remain documentation-only until
their documented preconditions are met.

## License

[MIT](LICENSE)
