---
name: atlas-plan-feature
description: >
  Turns a request into a small, reviewable plan before code is written. Use
  when: the user asks for a feature/fix, or after atlas-intake-repo. Do not use
  for: writing code (that is atlas-build-verify) or trivial one-line edits.
allowed-tools: Read, Grep, Glob
---

# Plan a feature

## Goal
Produce a concrete, minimal plan a human can approve in under a minute. No code.

## Procedure
1. Restate the request in one sentence and list explicit acceptance criteria.
2. List the exact files/dirs you expect to touch. Keep the blast radius small.
3. Note the test(s) that will prove it works.
4. Call out risks: dependency changes, CI edits, data migrations, anything
   gated. If the plan requires a gated or approval-required action, say so now.
5. STOP and ask the human to approve the plan before building.

## Output contract
- Produce: request restatement, acceptance criteria, files to touch, test plan,
  risks. Keep it short.
- Never: write or edit code; never start building before approval.

## References
- See `references/plan-template.md` for the plan skeleton.
