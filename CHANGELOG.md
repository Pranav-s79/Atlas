# Changelog

All notable changes to Atlas are recorded here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased] — v0.2

Implements the Atlas rules/evidence core. No new profiles, no MCP, no API
keys, no dashboards, no swarms, no memory systems, no marketplace behavior.
Atlas still does not run Claude Code or Codex itself — it prepares repo
governance and evidence artifacts for a human or agent to use.

### Added
- **Governance files**: `.atlas/rules.yml`, `.atlas/risk-map.yml`,
  `.atlas/test-map.yml`, each parsed by a new tiny, stdlib-only YAML-subset
  parser (`atlas_yaml_lite.py`) — no PyYAML dependency. `rules.yml` is
  additive-only (can extend, never weaken, the built-in guard patterns).
  `atlas verify` gained a 7th check confirming these exist and parse. See
  `docs/atlas/governance-files.md`.
- **`atlas doctor [DIR]`**: a human-readable PASS/WARN/FAIL readiness report
  with a 0-100 "Atlas Readiness" score and concise next actions. Warns
  (never fails) on missing tests/README; fails clearly when Atlas isn't
  installed or the manifest is missing.
- **`atlas context [DIR] [--task T] [--out PATH]`**: generates a compact,
  disposable context pack (`.atlas/context/atlas-context.md`) — project
  identity, installed layer info, instruction-file summaries, available
  skills/agents, governance summary, git status, a diff summary, and an
  optional task section. Capped at ~120 lines; never reads secret-like
  files. See `docs/atlas/context-command.md`.
- **`atlas evidence [DIR] [--command C] [--out PATH]`**: generates the
  evidence artifact (`.atlas/evidence/evidence-latest.md`) required before a
  push/deploy/publish — timestamp, git status, diff summary, test summary (if
  available), risky paths matched from `risk-map.yml`, suggested tests
  matched from `test-map.yml`, warnings, the requested command, and an
  approval checklist. Embeds a sha256 hash of the current diff so staleness
  is machine-checkable. Does not push/deploy/publish anything itself. See
  `docs/atlas/evidence-gate.md`.
- **Guard integration**: `guard_precommand.py` now loads
  `.atlas/rules.yml`'s additive forbidden patterns, and gained a new
  `--require-evidence` flag that blocks a gated command (`git push`,
  deploy/publish/release) unless a valid, non-stale evidence artifact is
  present. `--allow-gated` alone is preserved **exactly as in v0.1** for
  backward compatibility (a manual "already approved" override with no
  evidence check) — `--require-evidence` is the new, preferred, stricter
  path, opt-in and composable with `--allow-gated`.
- Four new test scripts (`tests/test_governance_files.sh`,
  `tests/test_context_and_evidence.sh`, `tests/test_guard_evidence_gate.sh`,
  plus the existing `tests/test_backup_path.sh` re-validated unchanged),
  wired into a 17-step CI job.
- `docs/validation/atlas-v0.2-validation-plan.md`.

### Changed
- `layers/base/manifest.json` bumped to `0.2.0`; lists the four new scripts
  and the three governance files.
- No badges added (explicitly deferred to a later release). No profiles, no
  MCP, no core architecture changes.

## [Unreleased] — v0.1

### Added
- Public repo hygiene: `LICENSE` (MIT), `CONTRIBUTING.md`, `ROADMAP.md`.
- `docs/atlas/ecosystem-boundaries.md` — what Atlas will and will not become.
- `docs/atlas/future-integrations.md` — documented, not-yet-built integration
  points (profiles, MCP, Headroom) with explicit non-goals for v0.1.
- GitHub Actions CI (`.github/workflows/ci.yml`): runs on Windows and Ubuntu,
  verifies the Atlas repo itself, installs into a fresh temp repo, re-verifies,
  exercises the backup path via a double-install, runs the context-bloat
  checker, and runs the summarizer scripts against `tests/fixtures/`.
- Explicit backup-path validation (`tests/test_backup_path.sh`): installs
  twice into the same temp repo and asserts a `.atlas/backups/<timestamp>/`
  directory exists, that overwritten files are actually backed up, and that
  `atlas verify` still passes after the reinstall.
- Dogfood helper script (`scripts/dogfood_repos.ps1`): shallow-clones five
  public repos into `C:\SideProjects\test` (only if missing) and runs
  `atlas install` / `atlas verify` / `atlas audit` against each, writing a
  local, gitignored report.
- `docs/validation/atlas-v0.1-validation-plan.md` — the checklist required
  before tagging v0.1.
- `docs/github-release-checklist.md` — repo metadata guidance for the eventual
  public release (topics, description, disclaimer); does not itself publish
  anything.
- `atlas audit` now reports manifest info, installed file counts by category
  (skills/agents/scripts), and warns if expected files are missing or if local
  override files are present.
- Expanded `docs/atlas-v0-test-plan.md` with the backup-path validation
  section, the dogfood validation plan, and an explicit "what was not tested /
  known limitations" section.
- Expanded `README.md`: 30-second pitch, "what Atlas is / is not", validation
  status, dogfood examples, and links to the test plan.

### Changed
- None to core architecture. No profiles, no MCP, no new product features.

## [0.0.1] — Atlas v0 (base)

- Initial base-only scaffold: copy-only installer, Claude Code + Codex
  support from one source, `guard_precommand.py` safety guard, token-budget
  checker, diff/log/test summarizers, evidence gate, `atlas verify` setup
  evals, five base skills, three read-only reviewer agents.
- Manually validated on an empty repo, `HIF Detection` (a real, messy Python
  research repo), and `Atlastest` (a dogfood/self-install target).
