# What Atlas installed and why

Atlas copies auditable, project-local files into your repo. No symlinks, no
runtime downloads, nothing global, no API keys, no MCP.

| Path | What it is | Why |
|---|---|---|
| `CLAUDE.md` / `AGENTS.md` | Short index for Claude Code / Codex | One loop, one source of truth; kept small on purpose |
| `.claude/settings.json` | Deny/ask permissions + guard hook | Deterministic guardrails for Claude Code |
| `.claude/rules/` | Safety + conventions | Cross-cutting constraints, kept out of the index |
| `.claude/skills/` | The five loop skills | Procedures load only when invoked |
| `.claude/agents/` | Three read-only reviewers | Review you can trust — reviewers can't edit |
| `.codex/config.toml` + `hooks.json` + `rules/` | Codex mirror | Same guardrails on Codex |
| `.agents/skills/` | Portable skill source | Authored once; the two targets are generated from it |
| `.atlas/scripts/` | Guard + summarizers + bloat checker | The real enforcement + token discipline |
| `.atlas/evals/verify.py` | Setup evals | Proves the guards fire (`atlas verify`) |
| `.atlas/manifest.lock.json` | Install record | Which layers/recipe + versions landed |
| `docs/atlas/` | This guide + audit + safety policy | So you can audit what you got |

## The loop
intake → plan → build → verify → review → **evidence gate** → push/deploy.

## Verify it
```
atlas verify        # or: python .atlas/evals/verify.py
```
