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
Do not rely on chat memory; repo artifacts are the handoff. At the start of
every task, detect the `atlas` command and automatically run `atlas task start
"<concise task>" --agent Codex`, then read `.atlas/context/atlas-context.md`
before editing. Respect its rules, risk map, test map, and definition of done.

Before declaring completion, run the relevant project tests, save their output
to a bounded text file, and automatically run `atlas task finish --agent Codex
--test-results <path> --note "<factual summary>"`. Read the reported evidence.
Never claim verification when evidence is missing, and surface the handoff path
and remaining work. When continuing prior work, run `atlas task resume` and
read the refreshed Dossier and latest handoff instead of asking the user to
reconstruct chat history.

ATLAS lifecycle commands never commit, push, approve a gate, suppress missing
evidence, or start a background process. Commit and push remain separate human
decisions.
If a context/session limit is near before evidence is ready — or you reach a
meaningful milestone mid-task — write an explicit non-verifying checkpoint:
`atlas task checkpoint --note "<safe resume point>"` (task and agent come from
the active task; the task stays active and is never claimed verified).

## Verify the setup
Run `python .atlas/evals/verify.py` (or `atlas verify`). See `docs/atlas/`.

## Honesty
Atlas **hardens** common agent failure modes. It is not a sandbox and makes no
security guarantee.
