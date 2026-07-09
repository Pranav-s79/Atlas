---
name: atlas-review-revise
description: >
  Runs the read-only reviewers over a diff and folds their findings back into
  the code. Use when: build+verify is green and before the evidence gate. Do
  not use for: the initial implementation, or for pushing.
allowed-tools: Read, Edit, Grep, Glob, Bash
---

# Review and revise

## Goal
Get an independent read-only review of the diff, then revise. Reviewers cannot
edit; this skill applies their findings.

## Procedure
1. Produce a diff summary: `python .atlas/scripts/summarize_diff.py --git`.
2. Spawn the read-only reviewers as subagents (they may not edit):
   - `atlas-security-reviewer` — secrets, injection, dangerous cmds, deps.
   - `atlas-documentation-reviewer` — docs accuracy vs the diff.
3. Collect findings as BLOCKERS / WARNINGS / OK.
4. Fix every BLOCKER. Address or explicitly acknowledge each WARNING.
5. Re-run tests after revising (via atlas-build-verify).
6. STOP if a reviewer reports a BLOCKER you cannot resolve — ask the human.

## Output contract
- Produce: the reviewers' findings and the revisions made in response.
- Never: let a reviewer edit; never proceed to the gate with open BLOCKERS.

## References
- See `references/review-checklist.md`.
