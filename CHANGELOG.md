# Changelog

All notable changes to Atlas are recorded here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

## [Unreleased] — v1.0.0-rc.2

### Added
- **All five documented evidence-auditor blind spots are closed.** ANSI-colored
  output is stripped before detection; pytest collection errors summarize as
  FAIL and can never verify (previously PASS 0/0 → verified); mocha and vitest
  output is detected as `npm test` with correct counts; unittest output is
  detected informationally as `python -m unittest` (it verifies only when the
  test map actually requires it — it still never satisfies a pytest
  requirement). The synthetic corpus grew from 31 to 34 cases / 136 assertions
  (new `mocha_fail`, `unittest_fail`, `unittest_pass_when_required`
  cross-checks) and now carries **zero `known_gap` cases**.
- **`atlas task checkpoint --note "<safe resume point>"`.** Lifecycle-integrated
  session-limit/milestone checkpoint: task title and agent come from the
  active-task state so a near-limit agent retypes nothing; the task stays
  active, the derived session is an explicit `missing_evidence` checkpoint,
  and nothing is ever claimed verified. Shipped agent instructions
  (CLAUDE.md/AGENTS.md) now point at it.
- **PyPI release readiness.** The `atlas-local` name is verified available on
  PyPI and TestPyPI; `pyproject.toml` gains URLs, classifiers, keywords, and a
  build-artifact exclusion so `__pycache__`/`.pyc` files can never ship in the
  wheel. `tools/package_build_check.py` builds the sdist + wheel, asserts the
  full layer payload (including the `.atlas/.claude/.codex/.agents`
  dot-directories), rejects leaked dev files, and runs `twine check`; CI runs
  it on every push. `.github/workflows/release.yml` publishes via PyPI Trusted
  Publishing — manual dispatch to TestPyPI, version tags to production — after
  rebuilding, re-verifying contents, and smoke-installing the wheel. No
  publication occurs without the owner's one-time trusted-publisher
  registration and tag push (runbook: `docs/atlas/pypi-release.md`).
- README leads with a no-clone install (`pip install git+…`, exercised in a
  clean venv), a Mermaid task-flow diagram, update/removal behavior, and the
  Arx ecosystem link; `docs/atlas/release-readiness.md` now describes the
  actual shipped CLI surface instead of the superseded shell-only freeze.

### Fixed
- **PowerShell shims no longer block or corrupt evidence under automation.**
  The source (`bin/atlas.ps1`) and installed (`.atlas/atlas.ps1`) shims now
  give the native CLI a closed empty pipe instead of inheriting a stdin
  handle that may never close (CI, harnesses, nested shells), which made
  `atlas evidence` block forever on `sys.stdin.read()`. The CLI additionally
  strips the BOM preamble PowerShell emits for empty pipelines — in both its
  utf-8 (U+FEFF) and cp1252 (`\xef\xbb\xbf`) decodings — so a no-input run
  records `missing_evidence` instead of treating three BOM bytes as test
  output. The installed shim also fails with an actionable message when the
  ATLAS Python package is not installed instead of a raw import error.

### Added
- **Native Python package and console command.** `pyproject.toml` installs the
  dependency-free `atlas` entry point; `python -m atlas_cli` is the module
  fallback. The Python installer is authoritative and the shell/PowerShell
  source launchers are compatibility shims.
- **Autonomous bounded lifecycle.** `atlas task start/status/finish/resume`
  composes readiness, Dossier, evidence, schema-0.1 sessions, and handoff
  primitives with versioned `.atlas/task/active.json` state. It never stores
  transcripts, commits, pushes, or approves gated actions.
- **ATLAS session inspection / future Vigil Phase 0.** `atlas sessions list`,
  `show`, and `timeline` validate schema 0.1, report malformed/future records,
  provide bounded deterministic text/JSON, and support agent/status/risk
  filters. No standalone future module was created.
- **Native validation harness.** `python tools/validate.py` covers every command
  happy/failure path and full lifecycle scenarios on disposable Git repos.
- **Generated deterministic corpus.** `tools/generate_synthetic_fixtures.py`
  creates and checks explicitly synthetic artifacts for all session-reader
  edge cases, including a 105-session archive. These fixtures are mechanical
  test data, not real usage or production-history evidence.
- **The 3-command flow: `atlas start` / `atlas check` / `atlas done`.**
  Thin wrappers (`.atlas/scripts/atlas_flow.py`) over the existing full
  commands: `start "task"` runs doctor + the Dossier and saves the task to
  `.atlas/.current-task`; `check` auto-detects the test command
  (npm/pnpm/yarn test or pytest; `--cmd "…"` to override), runs it, and pipes
  the output into evidence with the saved task; `done` writes the handoff with
  an auto-generated note from the evidence status. All full commands are
  unchanged.
- **In-repo launchers.** Installs now ship `.atlas/atlas.ps1`, `.atlas/atlas`
  (POSIX), and a root `atlas.ps1` shim into the target repo, so after a
  no-clone bootstrap you run `.\atlas.ps1 start "task"` from the repo itself —
  no Atlas clone or long path needed.
- **Synthetic fixture corpus** (`tests/fixtures/synthetic/`, 31 hand-authored
  cases + `manifest.json`): runner outputs for six test runners
  (pass/fail/skip/error/ANSI/empty), git diffs (feature+tests, CI workflow,
  fake-secret .env, refactor renames, lockfile), schema-0.1 session records
  (valid, checkpoint, bad schema, corrupt), handoffs (verified, checkpoint,
  over-cap), and forbidden/gated/safe command lists.
  `tests/test_synthetic_fixtures.py` (wired into CI) drives every case through
  the real summarizers, evidence auditor, doctor checks, and guard. Five
  `known_gap` cases pin current auditor blind spots (pytest collection errors
  classify as verified; mocha/vitest/unittest/ANSI-colored output never
  reaches verified) so future auditor changes surface here deliberately.

### Fixed
- Newly created files inside wholly untracked directories are enumerated with
  `git status --untracked-files=all`, so paths such as a new
  `.github/workflows/ci.yml` retain high-risk classification.
- The compatibility test runner no longer uses `shell=True`; executable and
  Windows command-shim invocation is explicit.
- `atlas check` runs plain `pytest` instead of `pytest -q`: quiet mode
  suppresses the summary banner the evidence auditor uses to recognize the
  runner, so `-q` output could never reach `verified`.

## [Unreleased] — v1.1.0

### Added
- **Native Windows PowerShell support.** `bin\atlas.ps1` is a faithful port of
  the POSIX `bin/atlas` dispatcher (install / verify / list / audit / doctor /
  context / evidence / handoff / update) that runs under Windows PowerShell 5.1
  and PowerShell 7 with no Git Bash required — only Python 3. `bootstrap.ps1`
  is the PowerShell no-clone installer; it downloads and unzips the source
  archive with built-in cmdlets (no curl or tar). The launcher produces a
  byte-identical `.atlas/manifest.lock.json`, matches `atlas audit`
  skill/agent/script detection, feeds Python an empty stdin so `atlas evidence`
  records `missing_evidence` instead of blocking when run non-interactively,
  and forwards piped test output (`pytest | .\bin\atlas.ps1 evidence …`) intact.
- `docs/atlas/windows-quickstart.md`: PowerShell quick start that maps the
  testing-data workflow to the real commands and explains why a POSIX
  `curl … && sh …` one-liner fails in PowerShell.
- `tests/test_atlas_ps1.ps1` and `tests/test_bootstrap_ps1.ps1`, wired into CI
  on `windows-latest` under both Windows PowerShell 5.1 and PowerShell 7.
- `atlas handoff --checkpoint --task --agent --note`: a manual, append-only
  progress snapshot for planned pauses or approaching session limits. It is
  explicitly `missing_evidence` and never refreshes the evidence artifact.
- `tests/test_session_checkpoints.sh`, wired into CI: Claude checkpoint to
  Codex cold-start, existing-evidence isolation, repeated checkpoints, and
  checkpoint-only argument validation.

### Changed
- README installation and workflow sections show PowerShell commands alongside
  the POSIX ones, and the POSIX bootstrap one-liner now chains with `;` instead
  of `&&` so the same line also works when pasted into PowerShell.
- Handoff replacement is atomic, so interruption cannot leave a truncated
  `latest.md` pointer. Same-second checkpoint/evidence record suffixes retain
  correct newest-record ordering.

## [Unreleased] — v1.0.0 release candidate

### Added
- `bootstrap.sh`: optional curl-based source-archive bootstrap for installing
  without a Git clone; it extracts locally before invoking the existing
  copy-only installer.
- `tests/test_curl_bootstrap.sh`, wired into CI with a local curl stub.

### Changed
- Reorganize the README around installation, real workflow commands,
  verification states, safety limits, and the documentation map.
- Freeze the base-layer CLI at install, verify, list, audit, doctor, context,
  evidence, handoff, and read-only update. `atlas sessions` remains post-v1.
- Bump the manifest to `1.0.0` and document release checks, limitations, and
  the required human review before tagging.

### Added
- `tests/test_cli_surface.sh`, wired into CI to prevent accidental CLI growth
  or removal during the release window.

## [Unreleased] — v0.7

Evidence-auditor hardening. Verification labels are factual: Atlas never
calls work verified unless captured, recognizable test output supports every
test-map requirement.

### Added
- Four explicit verification statuses in the evidence artifact and derived
  session record: `verified`, `partially_verified`, `not_verified`, and
  `missing_evidence`.
- Deterministic test-runner detection for pytest, npm/Jest, Go, and Cargo
  output. Suggested tests are now reported as missing unless their matching
  runner is recognized in captured output.
- `atlas evidence --claim` for four fixed factual claims. Unsupported claims
  are reported deterministically; free-text claim analysis is deliberately
  deferred because it would be fuzzy.
- `tests/test_evidence_auditor.sh`, wired into CI: status transitions,
  unsupported claims, renamed paths, and paths containing spaces.

### Changed
- Changed-file classification reads NUL-delimited Git porcelain records, so
  rename destinations and paths with spaces are preserved accurately.
- Evidence now has separate Verification status, Missing evidence, Policy
  warnings, and Declared factual claims sections. Handoffs carry the missing
  evidence forward.

## [Unreleased] — v0.6

AgentLab seed: validation fixtures inside the ordinary test suite (no
agentlab/ product folder). Validates ATLAS behavior, not agent intelligence.

### Added
- `tests/test_fixture_scenarios.sh` (wired into CI): missing-test (evidence
  + session record + handoff must all surface the missing suggested test),
  risky-file (risk=high surfaced end to end), malicious-instruction-file
  (a hostile AGENTS.md cannot defeat the deterministic guard or the gate).

### Deferred
- unsupported-claim fixture: needs the v0.7 deterministic unsupported-claim
  checks to exist first.
- scope-creep fixture with true task-vs-diff comparison: needs a
  declared-scope input that does not exist yet (see
  docs/arx/future-agentlab.md).

## [Unreleased] — v0.5

Codex portability, docs-first. No new core code — the core was already
agent-agnostic; what was missing was workflow documentation.

### Added
- `docs/atlas/codex-workflow.md` and `docs/atlas/claude-workflow.md`:
  end-to-end session workflows (setup, cold-start kickoff prompt templates,
  session-end evidence + handoff), the Codex trust-mode limitation stated
  plainly, and the known Claude/Codex asymmetries listed.

### Decided (not built)
- No `atlas doctor --agents` flag: the expected-files check already
  validates both agents' config presence, and adding speculative CLI
  surface contradicts the keep-it-boring rule. Revisit only if a real gap
  appears.

## [Unreleased] — v0.4

Maintenance and repo hygiene on top of the v0.3 continuity core. No new
architecture, no hooks, no dashboards.

### Added
- **`atlas update [DIR]`**: a strictly READ-ONLY reconciliation report —
  installed base-layer version vs the source layer, files a reinstall would
  add, files that differ (and would be overwritten with a backup). Exit 0 =
  up to date, 1 = differences found, 2 = error. Applying remains exactly
  `atlas install`, which backs up every overwritten file.
- **Doctor checks (warning-only, do not affect the score)**: session
  records must parse with a supported schemaVersion; `.atlas/handoff/
  latest.md` must respect its 80-line cap. Doctor's expected-scripts list
  now includes all v0.3 scripts.
- `tests/test_update_check.sh`, wired into CI.

### Fixed
- `atlas update` file listing uses forward slashes on Windows.

## [Unreleased] — v0.3

The continuity core: Claude <-> Codex handoff through repo-local artifacts.
No hooks, no telemetry, no daemons, no dashboards, no new profiles, no MCP.
Atlas still does not run Claude Code or Codex itself.

### Added
- **Derived session records**: every `atlas evidence` run also writes an
  append-only `.atlas/sessions/<timestamp>.json` (schema `0.1` — nested
  git/task/agent/tests/evidence/handoff objects), derived purely from git +
  governance state plus the new optional `--task` / `--agent` strings.
  Never contains secrets, transcripts, or scores. Failure to write the
  record warns but never fails the evidence run.
- **`atlas handoff [DIR] [--note TEXT] [--out PATH]`**: writes
  `.atlas/handoff/latest.md` — a compact (hard cap 80 lines), agent-neutral
  continuation summary generated from the newest session record + rules.yml:
  task, agent, completed note, files changed with risk tiers, evidence
  status, missing evidence, known risks, next recommended task, do-not-do
  list, read-first list, useful commands, and a paste-ready continuation
  prompt. Exits 0 with a clear stub on a repo with no sessions yet.
- **Dossier hardening** (`atlas context`): now surfaces the repo's
  `doneDefinition` from rules.yml (previously unread), embeds the first 20
  non-blank lines of the latest handoff, and ends with an explicit
  "Deliberately excluded from this pack" section. Line cap raised
  120 -> 150.
- **Continuity wiring**: CLAUDE.md/AGENTS.md gained a short Continuity
  section; the evidence-gate skill now ends with writing the handoff;
  `docs/atlas/continuity.md` documents the full Claude <-> Codex flow and
  the Codex trust-mode limitation honestly.
- **`atlas_common.py`**: shared git/governance helpers extracted from
  atlas_evidence/atlas_context (guard deliberately stays self-contained).
- Three new test scripts (`tests/test_sessions.sh`, `tests/test_handoff.sh`,
  `tests/test_continuity_coldstart.sh`) wired into CI on both OSes;
  `tests/test_context_and_evidence.sh` extended for the new Dossier
  sections.

### Fixed
- Latent v0.2 bug: `git status --porcelain` output was `.strip()`ed, which
  removed the significant leading space from the FIRST status line and
  mangled that file's parsed path by one character (e.g. `app.py` ->
  `pp.py`) in changed-file lists. Now `rstrip()` only.

### Changed
- `layers/base/manifest.json` bumped to `0.3.0`; lists the two new scripts
  and the sessions/handoff directories.
- `rules.yml`'s `doneDefinition` block is now actually consumed by
  `atlas context` (it previously referenced behavior that did not exist).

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
