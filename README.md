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

## Install

### No-clone bootstrap

Download the reviewed bootstrap script, then run it against an existing target
directory. It downloads an Atlas source archive to a temporary directory and
delegates to the standard copy-only installer.

```sh
curl -fsSL https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.sh \
  -o /tmp/atlas-bootstrap.sh \
  && sh /tmp/atlas-bootstrap.sh --target /path/to/your/repo
```

For a reproducible release install, download the bootstrap from that release
tag and pass the matching archive ref:

```sh
sh /tmp/atlas-bootstrap.sh \
  --target /path/to/your/repo \
  --ref refs/tags/v1.0.0
```

Atlas does not recommend `curl | sh`. Review the downloaded script, and prefer
a fixed tag or commit when repeatability matters.

### Clone and run

```sh
git clone https://github.com/Pranav-s79/Atlas
cd Atlas
sh bin/atlas install --recipe base --target /path/to/your/repo
```

On Windows, run the same commands from Git Bash. Atlas requires Python 3;
the optional bootstrap also requires `curl` and `tar`.

The installer backs up files it would overwrite under `.atlas/backups/`, writes
`.atlas/manifest.lock.json`, and runs setup verification before it succeeds.
It never uses sudo, installs dependencies, configures API keys, or enables MCP.

## A typical workflow

The `bin/atlas` wrapper lives in the Atlas source checkout. If you keep that
checkout, use it as the command below. Installed repos always retain the
underlying Python scripts in `.atlas/scripts/` and the evaluator in
`.atlas/evals/`.

```sh
ATLAS=/path/to/Atlas/bin/atlas

# Start with focused repository context.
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
