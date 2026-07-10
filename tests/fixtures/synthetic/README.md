# Synthetic fixture corpus

**Everything in this directory is synthetic.** The 30 cases were authored by
hand to look like real agent-session artifacts — test-runner output from six
runners, git diffs, schema-0.1 session records, handoffs (including a
session-limit checkpoint), and shell commands — but none of it came from a
real user, repository, or agent run. The credentials in `diffs/secret_env_add.diff`
are fake placeholders. **Never present this corpus as dogfood or field data.**

## What it is for

`tests/test_synthetic_fixtures.py` drives every case through the *real* Atlas
code — `summarize_tests.py`, the evidence auditor
(`atlas_evidence.detected_test_commands` / `verification_facts`), the
risk/test maps (`atlas_common`), doctor's session-record and handoff checks,
and `guard_precommand.py` — and asserts the expected outcome recorded in
`manifest.json`. That unblocks validation work that would otherwise wait on
slow live agent sessions, and pins today's classification behavior so
regressions fail loudly.

## Known-gap cases

Cases marked `known_gap: true` in the manifest deliberately document current
auditor blind spots (pytest collection errors classed as verified, mocha /
vitest / unittest / ANSI-colored output never reaching verified). Their
expectations encode **today's actual behavior**: if you improve the auditor,
these cases will fail and force you to update the manifest consciously —
that is the point.

## Layout

```
runner-output/   16 test-runner outputs (pytest, jest, mocha, vitest, go, cargo, unittest, npm, ANSI, empty)
diffs/            5 git diffs (feature+tests, CI workflow, secret .env, refactor renames, lockfile bump)
sessions/         4 session records (verified, checkpoint/missing-evidence, bad schema, corrupt JSON)
handoffs/         3 handoffs (verified, session-limit checkpoint, over the 81-line cap)
commands/         3 command lists (forbidden, gated, safe)
manifest.json     one entry per case: file, kind, expected outcomes
```

Run locally from the repo root:

```sh
python tests/test_synthetic_fixtures.py
```
