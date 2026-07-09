---
name: atlas-build-verify
description: >
  Implements an approved plan and verifies it with real tests. Use when: a plan
  has been approved and code must be written/edited. Do not use for: planning,
  or for pushing/deploying (that is atlas-evidence-gate).
allowed-tools: Read, Edit, Write, Bash
---

# Build and verify

## Goal
Implement the approved plan and prove it works with real test output — not a
claim that it works.

## Procedure
1. Implement only what the approved plan describes. Stay inside the named files.
2. Run the repo's tests and lint. Do NOT install dependencies without approval.
3. Pipe noisy output through the summarizers before reading it into context:
   `<runner> | python .atlas/scripts/summarize_tests.py`
   `<build> | python .atlas/scripts/summarize_logs.py`
4. If tests fail, fix and re-run. Report failures honestly with the summary.
5. STOP and ask for approval if the work needs a gated or approval-required
   action (dep install, CI edit, push).

## Output contract
- Produce: the diff, plus a real test summary (pass/fail counts, failing names).
- Never: claim success without running tests; never install deps or push here.

## References
- See `references/verify-notes.md` for runner-specific tips.
