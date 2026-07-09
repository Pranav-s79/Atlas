# Atlas v0.1 validation plan

The checklist required before tagging `v0.1.0`. Nothing here is a promise the
software is "secure" — it proves the guardrails fire and the install behaves
as documented. See `SECURITY.md` and `docs/atlas/ecosystem-boundaries.md`.

## Required checks before tagging v0.1

- [x] CI green on `ubuntu-latest`
- [x] CI green on `windows-latest`
- [x] `verify.py` passes when run directly against `layers/base/` (the Atlas
      source repo has no top-level `.atlas/` — only an installed target does,
      so this is how "verify the Atlas repo itself" is actually checked)
- [x] `atlas verify` passes against a fresh, empty temp repo install
- [x] Backup-path test passes (`tests/test_backup_path.sh`)
- [x] Context-bloat checker reports 0 files over budget
- [x] Summarizer scripts produce output against `tests/fixtures/`
- [x] Guard fixtures are blocked (forbidden command, forbidden secret path)
- [x] Evidence gate blocks a bare `git push` and allows it only with
      `--allow-gated`
- [x] Manual dogfood validation against 3 hand-picked repos (empty repo,
      `HIF Detection`, `Atlastest`) — see `docs/atlas-v0-test-plan.md`
- [x] Automated dogfood validation against 5 public repos via
      `scripts/dogfood_repos.ps1` — see
      `docs/validation/dogfood-report-local.md` (local, gitignored; regenerate
      before release rather than trusting a stale copy)
- [ ] Tag `v0.1.0` only after the above are all green on the branch being
      tagged (see `docs/github-release-checklist.md`) — **not done as part of
      this change**; tagging/releasing is a separate, explicit step.

## CI checks

`.github/workflows/ci.yml`, triggered on push and pull_request:
1. `verify.py` run directly against `layers/base/` (proves the base layer
   itself would pass if installed, since the source repo has no top-level
   `.atlas/` to run `atlas verify` against directly).
2. Install into a fresh temp repo (`git init` + `atlas install --recipe base`).
3. `atlas verify` on that fresh temp repo.
4. `atlas audit` on that fresh temp repo.
5. `tests/test_backup_path.sh` — double-install into one temp repo, assert a
   backup directory exists, assert backed-up content matches the pre-overwrite
   original, assert `atlas verify` still passes after reinstall.
6. `check_context_bloat.py` against `layers/base`.
7. `summarize_diff.py` / `summarize_logs.py` / `summarize_tests.py` against
   `tests/fixtures/*`.
8. `guard_precommand.py` against the forbidden-command and forbidden-secret
   fixtures, asserting both are blocked (non-zero exit).

Runs on `ubuntu-latest` and `windows-latest`. No API keys, no MCP, no
dependency installs — the only tool required beyond what the GitHub-hosted
runner already provides is a POSIX shell (present on both images) and the
runner's preinstalled Python 3.

## Manual dogfood checks

Two tiers, both already run (not hypothetical):

1. **Hand-picked repos** (`docs/atlas-v0-test-plan.md`): an empty repo, a real
   messy Python research repo (`HIF Detection`), and a dedicated dogfood repo
   (`Atlastest`). Exercises: install, verify, audit, real diff/log/test
   summarization, evidence gate.
2. **Public sample** (`scripts/dogfood_repos.ps1`): five real, unrelated public
   repos spanning Python (`micrograd`, `flask`), Verilog/RTL (`picorv32`), and
   Node (`express`, `express-locallibrary-tutorial`). Exercises: install,
   verify, audit only — deliberately does not run any build/test tooling for
   these projects, since Atlas's job is the meta-layer, not building the
   target repo.

## Safety checks

- Guard blocks the two fixture cases (forbidden command, forbidden secret
  path) with exit code 2, both from CLI args and from a JSON hook-payload
  shape on stdin (Claude Code / Codex hook format).
- Gated commands (`git push`, deploy, publish, release) are blocked unless
  `--allow-gated` is passed, simulating the evidence gate having run.
- `.claude/settings.json` denies reads of `.env*`/keys/credentials and asks
  before dependency installs or CI edits; `.codex/config.toml` mirrors this
  with `approval_policy = "on-request"` and `sandbox_mode = "workspace-write"`.
- No MCP server is configured in either target. No API key is required or
  read anywhere in the installed tree or the scripts.

## Backup checks

`tests/test_backup_path.sh` (wired into CI) proves, not just documents:
- a second install into an already-installed repo logs at least one
  `backup + overwrite:` line
- `.atlas/backups/<timestamp>/` is created
- the backed-up copy is byte-identical (sha256-compared) to the file's content
  immediately before the second install overwrote it
- `atlas verify` still reports all checks passing after the reinstall

## Token-bloat checks

`check_context_bloat.py` runs in CI against `layers/base` and reports 0 files
over budget (instruction files ≤150 lines, skill bodies ≤150 lines, rules
≤40 lines, agent bodies ≤60 lines — see the research dossier §6 for the
rationale). The same script also runs as part of every `atlas verify`
invocation against an installed target.

## Evidence-gate checks

Both in CI and in manual validation: a bare `git push` is blocked (exit 2)
until `--allow-gated` is passed. This is a fixture-level proof that the gate
mechanism works; it does not by itself prove every real-world push path is
covered (see "known limitations" in `docs/atlas-v0-test-plan.md`).

## Cross-platform caveats

- `bin/atlas` and `install.sh` are POSIX `sh`. On Windows they are invoked via
  the Git-for-Windows bash that ships with Git (`bash bin/atlas ...`), not
  natively via `cmd.exe`/PowerShell. CI accounts for this explicitly
  (`shell: bash` on every step, including on `windows-latest`).
- `scripts/dogfood_repos.ps1` is Windows-only (PowerShell) by request; it
  shells out to the same `bin/atlas` via whatever `bash`/`sh` it finds on
  PATH, so it does not duplicate the install logic.
- Python resolution differs on Windows: a bare `python3` is frequently a
  Microsoft Store alias stub that exits non-zero. `install.sh`, `bin/atlas`,
  and `tests/test_backup_path.sh` all probe candidates with `--version` before
  committing to one, rather than trusting `command -v` alone.
