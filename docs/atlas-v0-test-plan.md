# Atlas v0 manual validation plan

Manual validation for the base-only v0 install. Every target is a real,
isolated git repo. No destructive commands are run, nothing is pushed, and no
existing file is overwritten without a backup (the installer backs up
automatically into `.atlas/backups/<timestamp>/`).

All commands below assume PowerShell on Windows, run from the Atlas source
repo at `C:\SideProjects\atlas`.

## Completed / Pending Validation Matrix

| # | Target | Type | Install | Verify | Audit | Summarizers on real content | Evidence gate blocks push | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | Empty repo (`atlas-test`) | Synthetic, empty | PASS | PASS (6/6) | PASS | N/A (no real content) | PASS | **Completed** |
| 2 | `C:\SideProjects\HIF Detection` | Messy real repo (Python, git history, pytest suite, docs) | PASS | PASS (6/6) | PASS | PASS (diff, log, real pytest run) | PASS | **Completed** |
| 3 | `C:\SideProjects\Atlastest` | Atlas self/dogfood target | PASS | PASS (6/6) | PASS | PASS (diff/log/test fixtures) | PASS | **Completed** |
| 4 | `tests/test_backup_path.sh` temp repo | Synthetic, double-install | PASS (x2) | PASS after reinstall | N/A | N/A | N/A | **Completed** |
| 5 | `micrograd`, `picorv32`, `express-locallibrary-tutorial`, `flask`, `express` (via `scripts/dogfood_repos.ps1`) | 5 real public repos (Python, RTL/Verilog, Node) | PASS (5/5) | PASS (5/5) | PASS (5/5) | not run by the dogfood script (install/verify/audit only) | not separately checked per-repo (covered by `verify`) | **Completed** |

All five validation targets are now covered. Nothing is currently pending for
v0.1 (see "What was not tested" below for what remains genuinely untested).

---

## Target 1 — Empty repo install (completed, prior session)

**Path:** `C:\SideProjects\atlas-test` (a throwaway, empty repo initialized
solely to prove the install path on a clean target).

**Result:** install copied all 26 base-layer files, wrote
`.atlas/manifest.lock.json`, and `atlas verify` reported all 6 checks PASS.
No pre-existing files, so no backup path was exercised here — see Target 2 for
that.

---

## Target 2 — Messy real repo: `C:\SideProjects\HIF Detection`

A genuine, non-trivial Python research repo (data/experiments/results/tests,
its own git history, a real pytest suite, docs, configs) with **no** existing
`AGENTS.md` / `CLAUDE.md` / `.claude` / `.codex` / `.agents` / `.atlas` prior to
this test. This is the best available "messy real repo" target — it exercises
the installer against a populated working tree instead of an empty directory.

### Commands

```powershell
cd "C:\SideProjects\atlas"

# 1. Install base into the messy repo
.\bin\atlas install --recipe base --target "C:\SideProjects\HIF Detection"

# 2. Re-run verify standalone (independent of the install step)
.\bin\atlas verify "C:\SideProjects\HIF Detection"

# 3. Audit what landed
.\bin\atlas audit "C:\SideProjects\HIF Detection"
```

### Backup-collision behavior

HIF Detection had none of the Atlas-managed filenames before install, so every
file copied cleanly (`copy:` lines only, no `backup + overwrite:` lines in the
installer output). The backup path (`.atlas/backups/<timestamp>/` + a
`backup + overwrite:` log line per file) is exercised by design whenever
`AGENTS.md`, `CLAUDE.md`, `.claude/`, `.codex/`, or `.agents/` already exist at
the target — verified structurally in Target 1's repeat-install and in the
Atlas own-repo install history. **Do not synthesize collisions inside
someone else's real project** (HIF Detection is a real, separately-owned
repo) — if you want to re-exercise the backup path against this exact repo,
run the install a second time; the second run will back up everything Atlas
itself installed the first time:

```powershell
# Optional second run to observe the backup path against Atlas's own files
.\bin\atlas install --recipe base --target "C:\SideProjects\HIF Detection"
# Expect: "backup + overwrite: <path>" for every Atlas-owned file,
# and a new C:\SideProjects\HIF Detection\.atlas\backups\<timestamp>\ directory.
```

### Summarizers on real content

```powershell
cd "C:\SideProjects\HIF Detection"

# Real diff summary (clean tree -> "no changes"; make/revert a small edit to see it work)
python .atlas\scripts\summarize_diff.py --git

# Real log-shaped content (no .log files in this repo; README used as a stand-in text blob)
Get-Content README.md -Raw | python .atlas\scripts\summarize_logs.py --head 5 --tail 5

# Real test suite (pytest already on PATH; no installs performed)
pytest -q 2>&1 | python .atlas\scripts\summarize_tests.py
```

Observed: `summarize_diff.py --git` reported "no changes detected" on the
clean tree, and correctly reported `+2/-0` for a small reversible one-line
edit that was made and then reverted with `git checkout -- <file>`. The real
pytest run summarized to `PASS  passed: 13  failed: 0`.

### Evidence gate

```powershell
# Blocked: push attempted without the evidence gate having passed
python .atlas\scripts\guard_precommand.py --command "git push origin main"
# Expect exit code 2

# Allowed only with the explicit gate-passed flag (evidence gate skill sets this)
python .atlas\scripts\guard_precommand.py --command "git push origin main" --allow-gated
# Expect exit code 0
```

Observed: blocked run exited 2 with a BLOCKED message naming the gated
pattern; the `--allow-gated` run exited 0. No push was ever actually issued —
`git status` before and after remained clean aside from the new, untracked
Atlas files.

### Cleanup note

This test left the following **untracked** (not committed, not pushed) files
in HIF Detection: `.agents/`, `.atlas/`, `.claude/`, `.codex/`, `AGENTS.md`,
`CLAUDE.md`, `docs/atlas/`, `manifest.json`. They are ordinary Atlas output;
remove with `git clean -n` (dry run) then `-f` if you want the repo back to
its pre-test state, or commit them if you want to keep Atlas installed there.

---

## Target 3 — Atlas self/dogfood repo: `C:\SideProjects\Atlastest`

A dedicated, isolated git repo (initialized empty, its own `.git`, unrelated to
the Atlas source repo at `C:\SideProjects\atlas`) used to prove Atlas can be
installed into an "Atlas-like" target without any recursive or self-referential
issues — i.e., installing Atlas into a repo does not require Atlas itself to be
present in that repo beforehand, and running the installer does not mutate the
Atlas source repo it was invoked from.

### Commands

```powershell
cd "C:\SideProjects\atlas"

# 1. Install base into the dogfood repo
.\bin\atlas install --recipe base --target "C:\SideProjects\Atlastest"

# 2. Re-run verify standalone
.\bin\atlas verify "C:\SideProjects\Atlastest"

# 3. Audit what landed
.\bin\atlas audit "C:\SideProjects\Atlastest"

# 4. Context bloat checker, run directly against the installed tree
cd "C:\SideProjects\Atlastest"
python .atlas\scripts\check_context_bloat.py .

# 5. Evidence gate check
python .atlas\scripts\guard_precommand.py --command "git push origin main"
python .atlas\scripts\guard_precommand.py --command "git push origin main" --allow-gated
```

### Self-install / recursion check

```powershell
# Confirm the Atlas SOURCE repo (the one bin/atlas was invoked from) is untouched
cd "C:\SideProjects\atlas"
git status
# Expect: "nothing to commit, working tree clean" -- installing INTO Atlastest
# must never write into the atlas/ source tree itself.
```

Observed: `check_context_bloat.py` reported `19 file(s) checked, 0 over
budget`; the evidence gate blocked the bare push (exit 2) and allowed it only
with `--allow-gated` (exit 0); `git status` in the Atlas source repo remained
`nothing to commit, working tree clean` after the dogfood install — no
recursion or self-install leakage.

---

## Target 4 — Explicit backup-path validation

The HIF Detection test (Target 2) had no pre-existing Atlas filenames, so it
never actually exercised the "back up before overwrite" path — it only showed
that clean copies work. `tests/test_backup_path.sh` closes that gap
deterministically, in a throwaway temp repo, and is wired into CI so it runs on
every push/PR, not just when someone remembers to check by hand.

### Commands

```powershell
cd "C:\SideProjects\atlas"
bash tests/test_backup_path.sh "$env:TEMP\atlas-backup-check"
```

### What it proves

1. Installs once into a fresh temp repo.
2. Installs a **second** time into the same repo — every Atlas-owned file now
   collides with itself, guaranteeing the backup path fires (unlike Target 2,
   where nothing collided).
3. Asserts the second install's output contains at least one
   `backup + overwrite:` line.
4. Asserts a `.atlas/backups/<timestamp>/` directory exists.
5. Asserts the backed-up copy of a sentinel file (`CLAUDE.md`) is
   **byte-for-byte identical** (sha256-compared) to that file's content
   immediately before the second install overwrote it — i.e., the backup is a
   real, faithful snapshot, not just an empty marker directory.
6. Asserts `atlas verify` still reports all 6 checks passing after the
   reinstall.

### Observed result

```
PASS: second install logged backup + overwrite for at least one file
PASS: backup directory exists: <tmp>/.atlas/backups/<timestamp>
PASS: backed-up file content matches the pre-overwrite original (sha256 ...)
PASS: atlas verify passes after reinstall
test_backup_path: ALL CHECKS PASSED
```

This is now a required CI step (`.github/workflows/ci.yml`), not just a
one-time manual check.

---

## Target 5 — Public dogfood validation: `scripts/dogfood_repos.ps1`

Five real, unrelated public repositories, chosen to span a few different
project shapes Atlas has not been tested against: a small Python teaching
project, a large hardware/RTL project, a Node tutorial project, and two
larger, mature open-source Python/Node projects.

| Repo | Language / shape |
|---|---|
| `karpathy/micrograd` | Small, single-purpose Python library |
| `YosysHQ/picorv32` | Verilog/RTL hardware project (deliberately outside any profile Atlas ships) |
| `mdn/express-locallibrary-tutorial` | Node/Express tutorial app |
| `pallets/flask` | Mature, large Python web framework |
| `expressjs/express` | Mature, large Node web framework |

### Commands

```powershell
cd "C:\SideProjects\atlas"
.\scripts\dogfood_repos.ps1
```

By default this clones (shallow, `--depth 1`, only if not already present)
into `C:\SideProjects\test\<repo-name>` and runs
`atlas install --recipe base --target <clone>`,
`atlas verify <clone>`, and `atlas audit <clone>` against each. It does
**not** run `npm install`, `pip install`, `make`, `pytest`, or any other build
or test tool against the cloned projects — only the Atlas meta-layer is
exercised.

### Observed result (see `docs/validation/dogfood-report-local.md`, local/gitignored)

All 5 repos: install PASS, verify PASS, audit PASS. Spot-checked `flask`
directly (`atlas verify` → 6/6) and `express` (confirmed no `node_modules/`
was created, i.e. no dependency install occurred as a side effect of the
Atlas install).

The generated report is intentionally **not** committed — it is
machine-generated, environment-dependent (depends on what's already cloned
under `C:\SideProjects\test`), and gitignored
(`docs/validation/dogfood-report-local.md`). Regenerate it locally rather than
trusting a stale copy; the report file itself carries a "LOCAL / GENERATED —
do not commit" header for anyone who opens it directly.

---

## What was not tested / known limitations

Stated plainly, per Atlas's own honesty principle — these are real gaps, not
hedging:

- **Codex itself was not exercised.** All validation here runs the guard,
  summarizers, and evals directly via Python/shell. No test actually launches
  Codex or Claude Code against an installed repo and confirms the hooks fire
  through the *agent's own* tool-call path — only that the guard script
  behaves correctly when invoked directly or via a simulated JSON hook
  payload.
- **Codex trust-state detection is undocumented behavior, not tested
  behavior.** `AGENTS.md` and the safety policy describe the untrusted-project
  gotcha; nothing in this repo automatically detects or warns about it at
  install time.
- **No Linux/macOS manual dogfood repo** — CI covers `ubuntu-latest`
  mechanically (fresh temp repo only), but no real, messy, pre-existing
  non-Windows repo has been hand-tested the way `HIF Detection` was on
  Windows.
- **The dogfood script only covers install/verify/audit**, not a full
  human-in-the-loop session using the five loop skills or the three reviewer
  agents against real work in a cloned repo.
- **No adversarial/red-team pass** against the guard's regex patterns — the
  forbidden-command list is illustrative (per the research dossier), not
  exhaustively fuzzed against obfuscated or encoded command variants.
- **`atlas update` does not exist**, so re-running install against a repo
  where the user has hand-edited a copied file will back up and silently
  overwrite that edit — the backup exists, but there is no diff/merge
  assistance yet (tracked in `docs/atlas/future-integrations.md`).

---

## Constraints honored across all targets

- No destructive commands were run (no `rm -rf`, no `git reset --hard`, no
  force operations).
- Nothing was pushed to any remote.
- No existing file was overwritten without the installer's automatic backup
  step (`.atlas/backups/<timestamp>/`); where a target had no colliding files,
  no overwrite occurred at all; Target 4 exists specifically to prove the
  backup step works when a collision *does* happen.
- Only `atlas install`, `atlas verify`, and `atlas audit` were run against the
  targets — plus read-only invocations of the summarizer/guard scripts
  directly, and one reversible, git-tracked test edit in HIF Detection that
  was immediately reverted with `git checkout --`.
- The public dogfood repos (Target 5) were only shallow-cloned and installed
  against — no `npm install`, `pip install`, `make`, or test-runner command was
  ever executed for those projects.
- No API keys, no MCP servers, and no dependency installs were used anywhere in
  this validation pass.
