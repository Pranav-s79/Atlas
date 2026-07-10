---
name: atlas-evidence-gate
description: >
  The mandatory checkpoint before any push, deploy, publish, or release. Use
  when: code is reviewed and green and a push/deploy/publish is about to happen.
  Do not use for: normal editing or planning.
allowed-tools: Read, Bash
---

# Evidence gate

## Goal
Force a stop before anything leaves the machine. Print the evidence, name the
exact command, and WAIT for explicit human approval. This is Atlas's signature
guardrail. The guard hook blocks `git push`/deploy/publish until this passes.

## Procedure
1. Assemble the evidence block, all from real output:
   - Diff summary: `python .atlas/scripts/summarize_diff.py --git`
   - Test summary: `<runner> | python .atlas/scripts/summarize_tests.py`
   - Files changed and known risks (from the diff risk flags).
   - The exact command to be run (e.g. `git push origin main`).
2. Print the evidence block. Do NOT run the command.
3. STOP and wait for the human to approve.
4. Only after explicit approval, the human (or an approved override) runs the
   command. The guard permits it only once the gate has passed.
5. If a lifecycle task is active, run `atlas task finish --test-results
   <bounded-output-file> --note "<one line: what was done>"` and inspect its
   evidence and handoff. Otherwise use `atlas handoff` directly.

## Output contract
- Produce: EVIDENCE BLOCK { diff summary, files changed, test results, risks,
  exact command } then STOP.
- Never: push/deploy/publish before approval; never fabricate test results;
  never claim the gate passed without real test output.

## References
- See `references/evidence-block.md` for the exact format.
