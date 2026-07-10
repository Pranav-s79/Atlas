# Atlas (base)

This repo is managed by **Atlas** — a small, opinionated agent stack that
enforces a disciplined loop and hardens common agent failure modes. This file
is an **index**, not a manual. Procedures live in skills; constraints live in
rules and hooks.

## The loop
intake → plan → build → verify → review → **evidence gate** → push/deploy.
Do not skip the gate. Each stage is a skill (see `.claude/skills/`).

## Ground rules (enforced by hooks, not hope)
- Never read or write secret files (`.env`, keys, credentials). Blocked by the
  guard.
- Never run destructive shell commands (`rm -rf /`, `curl … | sh`, force-push,
  history rewrite). Blocked by the guard.
- `git push`, deploy, publish, and release are **gated**: they are blocked
  until the `atlas-evidence-gate` skill has produced an evidence block and a
  human has approved.
- Dependency installs, CI/CD edits, and enabling MCP require explicit human
  approval.
- MCP is **off**. No API keys are configured. Nothing is installed globally.

## Reviewers are read-only
`atlas-verifier`, `atlas-security-reviewer`, and `atlas-documentation-reviewer`
(`.claude/agents/`) can read but never edit. The implementer runs in the main
thread and is the only writer.

## Token discipline
Instruction and skill files have hard size limits. Noisy tool output must be
summarized first with the `.atlas/scripts/summarize_*` scripts before it is
read into context.

## Continuity
Do not rely on chat memory; repo artifacts are the handoff. Starting: run
`atlas context` — it embeds the latest handoff and the definition of done.
Ending: `atlas evidence . --task "<task>" --agent "Claude Code"` (writes a
session record), then `atlas handoff . --note "<what you did>"`.
If a context/session limit is near before evidence is ready, write an explicit
non-verifying checkpoint instead: `atlas handoff . --checkpoint --task
"<task>" --agent "Claude Code" --note "<safe resume point>"`.

## Verify the setup
Run `python .atlas/evals/verify.py` (or `atlas verify`) to prove the guardrails
fire. See `docs/atlas/` for what was installed, the audit guide, and the safety
policy.

## Honesty
Atlas **hardens** common agent failure modes. It is not a sandbox and makes no
security guarantee. A determined local user can weaken local config.
