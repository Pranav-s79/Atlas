# Changelog

All notable changes to Atlas are recorded here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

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
