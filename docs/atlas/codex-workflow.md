# Codex workflow

How to run a Codex session in an Atlas-managed repo, end to end. Atlas does
not run Codex; it prepares what Codex reads and audits what Codex did.
Built against stable surfaces only — `AGENTS.md`, `.codex/` config, git
state, and the Atlas artifacts — never a specific model name.

## One-time setup

```sh
atlas install --recipe base --target /path/to/repo
atlas verify /path/to/repo
```

**Trust the project in Codex.** Codex ignores project `.codex/` layers
(config, hooks, rules) in untrusted projects and during Guardian review —
the guard will NOT fire there. Continuity artifacts still work in any trust
mode (they are ordinary files), but enforcement needs trust. `atlas audit`
and `SECURITY.md` cover this honestly.

## Session start (cold start supported)

```sh
atlas context . --task "<what this session should do>"
```

Give Codex the Dossier (`.atlas/context/atlas-context.md`). It contains the
instruction-file summaries, available skills, governance summary, the
repo's definition of done, git status, the latest handoff (embedded), and
an explicit list of what was deliberately excluded.

### Kickoff prompt template

```text
Read AGENTS.md, then .atlas/context/atlas-context.md.
If .atlas/handoff/latest.md exists, follow its "Continuation prompt".
Task: <task>.
Respect the evidence gate: never push/deploy/publish without running the
atlas-evidence-gate procedure and getting human approval.
```

## During the session

The loop and rules come from `AGENTS.md`, `.codex/rules/`, and the skills
under `.agents/skills/`. Noisy output goes through
`.atlas/scripts/summarize_*.py` before being read.

## Session end

```sh
<test runner> | atlas evidence . --command "<gated command if any>" \
    --task "<task>" --agent "Codex"     # artifact + session record
atlas handoff . --note "<one line: what was done>"
```

If Codex is approaching a session limit before the tests/evidence step, do not
claim completion. Write `atlas handoff . --checkpoint --task "<task>" --agent
"Codex" --note "<safe resume point>"`, then let the next session cold-start
from the Dossier and Git diff.

The next session — Codex, Claude Code, or a human — cold-starts from
`atlas context` again. See `docs/atlas/continuity.md` for the full
Claude <-> Codex continuity model.

## Known asymmetries vs Claude Code

- Reviewer roles are configured under `[agents]` in `.codex/config.toml`;
  Claude Code uses `.claude/agents/*.md`. Same read-only intent.
- Hook payload keys differ; `guard_precommand.py` accepts both.
- The trust-mode limitation above is Codex-specific.
