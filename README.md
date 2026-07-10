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

Install the native Python CLI once. Python 3.10 or newer is required; Bash,
curl, a daemon, and a cloud account are not.

```powershell
# Windows PowerShell or Command Prompt
python -m pip install .
cd C:\path\to\your\repo
atlas init
```

```sh
# Linux or macOS
python3 -m pip install .
cd /path/to/your/repo
atlas init
```

`pipx install .` is also supported. Install from a reviewed checkout or fixed
release source. ATLAS is not published to PyPI by this repository change.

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
telemetry, or global cross-repository memory. Uninstalling the Python package
does not remove repository-local artifacts.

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
[SECURITY.md](SECURITY.md) and the [evidence-gate documentation](docs/atlas/evidence-gate.md)
before relying on gated workflows.

Developer/source-checkout instructions live in [CONTRIBUTING.md](CONTRIBUTING.md).
Additional references: [Windows quick start](docs/atlas/windows-quickstart.md),
[continuity](docs/atlas/continuity.md), [governance files](docs/atlas/governance-files.md),
and the [roadmap](ROADMAP.md).

## License

[MIT](LICENSE)
