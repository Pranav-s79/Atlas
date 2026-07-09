# Claude <-> Codex continuity

Atlas v0.3's continuity core lets one agent session hand work to the next —
Claude to Codex, Codex to Claude, or either to a human — through repo-local
artifacts instead of chat history.

## The model

Two kinds of memory, both written by Atlas commands, both plain files:

- **Raw factual memory** — `.atlas/sessions/<timestamp>.json` (schema
  `0.1`): one derived record per `atlas evidence` run. Machine archive;
  agents do NOT read these by default. Future Vigil / Memory Firewall input.
- **Compact agent memory** — `.atlas/handoff/latest.md` (hard cap 80
  lines): the one file the next session loads. Always overwritten in full;
  history lives in `sessions/`.

Records are derived from git + governance state at evidence time. There are
no hooks, no telemetry, no daemon.

## End-of-session (the outgoing agent)

```sh
# 1. Generate evidence + a session record (task/agent strings are optional
#    but make the handoff far more useful):
<test runner> | atlas evidence . --command "git push origin main" \
    --task "add feature X" --agent "Claude Code"

# 2. Write the handoff (the --note is the only free text):
atlas handoff . --note "implemented feature X; tests green locally"
```

## Cold-start (the incoming agent)

Read, in order:

1. `AGENTS.md` (Codex) or `CLAUDE.md` (Claude Code) — the index.
2. The Dossier: run `atlas context . --task "<next task>"` — it embeds the
   first 20 lines of the latest handoff, the repo's definition of done, and
   an explicit excluded-context note.
3. `.atlas/handoff/latest.md` in full if the embedded head isn't enough.
4. `.atlas/evidence/evidence-latest.md` for the detailed audit.

The handoff ends with a paste-ready "Continuation prompt" block.

## Claude -> Codex walkthrough

1. Claude session: work, then `atlas evidence . --task "T" --agent
   "Claude Code"`, then `atlas handoff . --note "..."`.
2. Fresh Codex session: `atlas context . --task "continue T"`; Codex reads
   `AGENTS.md` + the Dossier and continues. No chat memory needed.

## Codex -> Claude walkthrough

Identical with the roles swapped (`--agent "Codex"`; Claude reads
`CLAUDE.md` + the Dossier).

## What is enforced vs advisory

- **Enforced by the guard**: forbidden commands/paths (hard-block), gated
  push/deploy/publish (`--allow-gated` / `--require-evidence` with the
  sha256 diff-hash staleness check).
- **Advisory**: doneDefinition, suggested tests, the handoff's
  "Next recommended task" / "Do not do next" — surfaced, never enforced.
- Session records and handoffs are descriptive artifacts. `evidence.status`
  is deliberately factual: `verified` requires passing, recognizable output
  for every test-map requirement; `partially_verified`, `not_verified`, and
  `missing_evidence` name the exact remaining evidence gap. A human still
  makes the approval decision; the status is not permission to push.

## Codex trust-mode limitation (honesty section)

Codex ignores project `.codex/` layers (config, hooks, rules) in
**untrusted** projects and during Guardian review — the guard will NOT fire
there. The continuity artifacts, however, are ordinary repo files read as
plain context, so handoff/Dossier/evidence continuity works in any trust
mode. Enforcement needs a trusted project; continuity does not. See
`SECURITY.md`.
