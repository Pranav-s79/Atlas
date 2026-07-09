# The evidence gate

The evidence gate is Atlas's signature guardrail: nothing should be pushed,
deployed, published, or released without a real, fresh evidence artifact
backing that decision. As of v0.2, this is machine-checkable, not just a
skill's prose.

## What Atlas does and does not do here

- `atlas evidence` **generates an artifact**. It does not push, deploy, or
  publish anything, and it does not run your tests for you.
- `guard_precommand.py` **checks** for that artifact when a gated command
  (`git push`, deploy, publish, release) is requested with `--require-evidence`.
- Atlas does not run Claude Code or Codex itself. This gate only works if the
  agent (or a human) actually calls `atlas evidence` before requesting a
  gated command through the guard hook — Atlas cannot force an agent to
  behave well, it can only refuse the specific command if the artifact is
  missing, unreadable, or stale.

**This hardens a common failure mode (confidently pushing without evidence).
It is not a security sandbox and does not guarantee correctness.**

## Generating evidence

```sh
atlas evidence /path/to/repo --command "git push origin main"
# or, piping real test output in:
pytest -q | atlas evidence /path/to/repo --command "git push origin main"
```

Writes `.atlas/evidence/evidence-latest.md`, containing:
- a timestamp and git branch
- git status
- a diff summary (via `summarize_diff.py`)
- a test summary, if test output was piped in or a `test-output.txt` /
  `.atlas/last-test-output.txt` file is found (never run automatically)
- every changed file that matches a pattern in `.atlas/risk-map.yml`, with its
  risk label and reason
- every suggested test command from `.atlas/test-map.yml` whose pattern
  matches a changed file
- known warnings (e.g. no test output was available)
- the exact command being requested, if `--command` was given
- an explicit human approval checklist

## Factual verification (v0.7)

The artifact separates facts from approval. Its verification status is one of:

- `verified`: captured output reports a pass and every test-map command
  required by the changed files has a recognizable matching runner.
- `partially_verified`: captured output passed for some, but not every,
  required command.
- `not_verified`: output was captured but failed, could not be summarized, or
  did not identify any required command.
- `missing_evidence`: no test output was supplied or discovered.

Atlas recognizes only pytest, npm/Jest, Go, and Cargo runner signatures. It
does not infer that an arbitrary sentence proves a test ran. The artifact
lists required commands, detected commands, missing evidence, and policy
warnings separately so a handoff can state the gap precisely.

For a fixed factual statement, use an explicit claim:

```sh
pytest -q | atlas evidence . --claim tests-passed
```

Supported values are `tests-passed`, `required-tests-ran`, `no-risky-files`,
and `no-changes`. Unsupported claims are reported; they do not fail the
command because Atlas is an auditor, not a policy executor. Free-text claim
detection is intentionally deferred: it would be subjective and unreliable.

The artifact embeds a hidden marker line with a sha256 hash of `git diff
HEAD` at generation time:

```
<!-- atlas-evidence-diff-sha256: <hash> -->
```

## Two ways the guard treats a gated command

| Flag | Checks for an evidence artifact? | Backward compatible with v0.1? |
|---|---|---|
| `--allow-gated` | No — it's a manual "a human already approved this" override, unchanged from v0.1 | Yes, exactly as before |
| `--allow-gated --require-evidence` | Yes — blocks unless `.atlas/evidence/evidence-latest.md` exists, has a valid hash marker, and that hash matches the **current** `git diff HEAD` | New in v0.2, opt-in |

`--require-evidence` is the **preferred** path going forward. `--allow-gated`
alone stays available so v0.1 workflows and tests keep working unchanged, but
it does not itself prove anything was checked — it is a manual override, not
evidence.

If the diff changes after the evidence artifact was generated (someone edits
a file, or more work happens), the recorded hash no longer matches the
current diff, and `--require-evidence` blocks with a "STALE" message telling
you to re-run `atlas evidence`.

## Example: the full loop

```sh
# 1. Make your changes.
# 2. Run your real tests, capture output, or let atlas evidence discover them.
pytest -q | atlas evidence . --command "git push origin main"

# 3. Read the evidence artifact. Check every risky path and suggested test.
cat .atlas/evidence/evidence-latest.md

# 4. Only after a human has reviewed it, the push is attempted. The guard
#    hook (wired into .claude/settings.json / .codex/hooks.json) validates
#    the artifact automatically when the agent's tool call reaches it.
git push origin main
```

## Honesty note

A stale-evidence check only catches diff drift *within the same repo state
the guard can see*. It cannot verify that the human actually read the
artifact, that the suggested tests were actually run, or that the checklist
boxes were honestly checked. See `SECURITY.md` and
`docs/atlas/ecosystem-boundaries.md`.
