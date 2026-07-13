# v1.0 release readiness

Atlas v1.0 (currently `1.0.0-rc.2`) ships the small, local-first base layer
plus the packaged native CLI. It is a release-readiness milestone, not a new
automation platform or a promise of future profiles.

> History note: an earlier revision of this document froze a shell-only
> nine-command surface and stated that `atlas sessions` was not a v1 command.
> That was superseded by the native-CLI milestone (PR #9): the packaged CLI
> is now the primary interface and bounded session inspection shipped as
> "future Vigil Phase 0". This document reflects the actual, tested surface.

## Frozen CLI surface (native `atlas` command)

| Command | Stable responsibility |
|---|---|
| `atlas init` | Copy the base layer into the current Git repo; back up overwritten files. |
| `atlas install` | Compatibility form of `init` for an explicit target directory. |
| `atlas verify` | Prove installed setup checks pass. |
| `atlas list` | List authored layers and recipes. |
| `atlas audit` | Report installed files and local overrides. |
| `atlas doctor` | Report readiness without claiming security. |
| `atlas context` | Generate the disposable Dossier. |
| `atlas evidence` | Record factual evidence and a derived session record. |
| `atlas handoff` | Write the compact continuation summary (or checkpoint). |
| `atlas update` | Report reconciliation differences; it never applies them. |
| `atlas task start/status/finish/resume` | Bounded autonomous lifecycle over the primitives above. |
| `atlas sessions list/show/timeline` | Bounded session inspection (future Vigil Phase 0). |
| `atlas start/check/done` | Short manual flow retained for compatibility. |

`bin/atlas` (POSIX) and `bin/atlas.ps1` remain as compatibility shims over the
same Python implementation; they are not a second implementation.

## Release checks

CI runs the full matrix on Ubuntu and Windows on every push: native validation
(`python tools/validate.py`), synthetic-corpus determinism, package smoke,
distribution build/content check, compile + CLI smoke, all POSIX suites, and
both PowerShell suites. Locally:

```sh
python tools/validate.py
python tools/generate_synthetic_fixtures.py --check
python tools/package_build_check.py
python layers/base/.atlas/evals/verify.py layers/base
python layers/base/.atlas/scripts/check_context_bloat.py layers/base
```

Also perform a fresh-install `atlas init` + `atlas doctor` smoke. A release
requires a human review of those results and of the evidence artifact; no
script can certify that review happened. Packaging and publication steps are
in [pypi-release.md](pypi-release.md).

## Known limits

- Atlas is not a sandbox and cannot force an untrusted agent to use its hooks.
- Evidence verification recognizes only documented, deterministic test-runner
  output (see the `known_gap` fixtures for the documented blind spots). It
  does not infer truth from natural-language claims.
- The guard's diff-hash marker detects visible diff drift; it does not prove a
  human read the artifact or that a test command was honestly reported.
- No profiles, MCP, dashboard, daemon, telemetry, cloud service, vector
  database, marketplace, or standalone future Arx module ships in v1.0.

See `README.md`, `continuity.md`, `evidence-gate.md`, `codex-workflow.md`,
`claude-workflow.md`, and `session-inspection.md` for the actual workflow and
agent-specific limitations.
