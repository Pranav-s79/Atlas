# Claude Code workflow

How to run a Claude Code session in an Atlas-managed repo, end to end.
Atlas does not run Claude Code; it prepares what the agent reads and audits
what it did.

## One-time setup

```sh
atlas install --recipe base --target /path/to/repo
atlas verify /path/to/repo
```

Claude Code picks up `CLAUDE.md`, `.claude/settings.json` (which wires the
`guard_precommand.py` PreToolUse hook), `.claude/rules/`, the five loop
skills, and the three read-only reviewer agents automatically.

## Session start (cold start supported)

```sh
atlas context . --task "<what this session should do>"
```

The Dossier (`.atlas/context/atlas-context.md`) contains instruction-file
summaries, skills/agents, governance summary, the definition of done, git
status, the latest handoff (embedded), and the excluded-context note.

### Kickoff prompt template

```text
Read CLAUDE.md, then .atlas/context/atlas-context.md.
If .atlas/handoff/latest.md exists, follow its "Continuation prompt".
Task: <task>.
Respect the evidence gate: never push/deploy/publish without running the
atlas-evidence-gate skill and getting human approval.
```

## Session end

```sh
<test runner> | atlas evidence . --command "<gated command if any>" \
    --task "<task>" --agent "Claude Code"   # artifact + session record
atlas handoff . --note "<one line: what was done>"
```

If Claude Code is approaching a session limit before the tests/evidence step,
do not claim completion. Write `atlas handoff . --checkpoint --task "<task>"
--agent "Claude Code" --note "<safe resume point>"`, then let the next session
cold-start from the Dossier and Git diff.

The next session — Claude Code, Codex, or a human — cold-starts from
`atlas context`. Full continuity model: `docs/atlas/continuity.md`.
Codex counterpart: `docs/atlas/codex-workflow.md`.
