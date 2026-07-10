# Atlas (base)

This repo is managed by **Atlas** — a small, opinionated agent stack that
enforces a disciplined loop and hardens common agent failure modes. This file
is an **index**, not a manual. Procedures live in skills; constraints live in
rules and hooks. (Codex reads this file; the Claude Code equivalent is
`CLAUDE.md`, generated from the same source.)

## The loop
intake → plan → build → verify → review → **evidence gate** → push/deploy.
Do not skip the gate. Each stage is a skill (see `.agents/skills/`).

## Ground rules (enforced by hooks, not hope)
- Never read or write secret files (`.env`, keys, credentials). Blocked by the
  guard in `.codex/hooks.json`.
- Never run destructive shell commands (`rm -rf /`, `curl … | sh`, force-push,
  history rewrite). Blocked by the guard.
- `git push`, deploy, publish, and release are **gated**: blocked until the
  evidence gate has produced an evidence block and a human has approved.
- Dependency installs, CI/CD edits, and enabling MCP require explicit human
  approval.
- MCP is **off**. No API keys are configured. Nothing is installed globally.

## Codex trust-state gotcha
Codex ignores project `.codex/` layers (config, hooks, rules) in **untrusted**
projects and during Guardian review. If the project is untrusted, the safety
hooks will NOT fire. Trust the project, or use the `requirements.toml` managed
path, before relying on these guards. `atlas verify` warns about this.

## Reviewers are read-only
The verifier, security-reviewer, and documentation-reviewer roles (configured
under `[agents]` in `.codex/config.toml`) can read but never edit.

## Token discipline
Instruction and skill files have hard size limits. Summarize noisy tool output
with `.atlas/scripts/summarize_*` before reading it into context.

## Continuity
Do not rely on chat memory; repo artifacts are the handoff. Starting: run
`atlas context` — it embeds the latest handoff and the definition of done.
Ending: `atlas evidence . --task "<task>" --agent "Codex"` (writes a session
record), then `atlas handoff . --note "<what you did>"`.
If a context/session limit is near before evidence is ready, write an explicit
non-verifying checkpoint instead: `atlas handoff . --checkpoint --task
"<task>" --agent "Codex" --note "<safe resume point>"`.

## Verify the setup
Run `python .atlas/evals/verify.py` (or `atlas verify`). See `docs/atlas/`.

## Honesty
Atlas **hardens** common agent failure modes. It is not a sandbox and makes no
security guarantee.
