# Security posture

**Atlas hardens common agent failure modes. It is not a sandbox and makes no
security guarantee.** Please read this before relying on it.

## What Atlas does
- Installs deterministic `PreToolUse` guards (Claude Code + Codex) that block
  secret-file access, destructive shell commands, and un-gated pushes.
- Forces an evidence gate before any push/deploy/publish.
- Ships only original, auditable, copied-local files — no symlinks, no runtime
  downloads, no third-party skills, no MCP, no API keys.

## What Atlas does NOT do
- It does not sandbox the agent or the shell.
- It does not guarantee your repository is secure.
- It cannot stop a determined local user from editing local config.
- On Codex, it does not protect **untrusted** projects (project `.codex/`
  layers are ignored there and during Guardian review). Use `requirements.toml`
  managed policy for unoverridable team guards.

## Supply-chain stance
Atlas copies no third-party skill verbatim. Any adapted external idea must land
in a `quarantine/` state and pass a human audit before promotion. This exists
because the agent-skill supply chain is under active attack (see the research
dossier in `docs/research/`).

The optional `bootstrap.sh` convenience path downloads an Atlas source archive
from GitHub into a temporary directory and then runs the ordinary local,
copy-only installer. Prefer a fixed tag/commit ref for repeatable installs and
review the bootstrap script before running it. It never downloads directly
into the target repository and it does not make `curl | sh` a recommended flow.

## Reporting
Open a GitHub issue for guard gaps or false blocks. Do not include real secrets
in reports.
