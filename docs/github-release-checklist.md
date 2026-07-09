# GitHub release checklist

Repo metadata and release guidance for the eventual public v0.1.0 tag. This
document is guidance only — it does not itself tag, release, or push anything.

## Repo metadata

- **Description:** a one-line variant of the README pitch, e.g. "A
  safe-by-default, token-lean agent stack for Claude Code and Codex — plan,
  build, verify, gate." Avoid words like "secure" or "sandbox."
- **Topics** (add exactly these for v0.1; do not add topics that imply
  unbuilt features like `mcp` or `marketplace`):
  - `claude-code`
  - `codex`
  - `ai-agents`
  - `agentic-coding`
  - `developer-tools`
  - `safety`
  - `automation`
  - `token-efficiency`

## Tagging

- Create the `v0.1.0` tag **only after CI is green** on the commit being
  tagged (`.github/workflows/ci.yml` passing on both `ubuntu-latest` and
  `windows-latest`).
- Tag the exact commit merged to `main`, not a branch tip that later moves.
- Do not create a GitHub "Release" with generated notes beyond what
  `CHANGELOG.md` already states — copy the `[Unreleased]` section into the
  release body and rename it to `[0.1.0] — <date>` in `CHANGELOG.md` at tag
  time.

## What not to advertise yet

- Do not describe Atlas as supporting fullstack, hardware, or ML profiles —
  none are built. `ROADMAP.md` and
  `docs/atlas/future-integrations.md` are the only places forward-looking
  claims belong, and both are phrased as "not built."
- Do not describe Atlas as having MCP support, a marketplace, or a dashboard.
- Do not imply the five base skills / three base agents are a stable public
  API yet — v0.1 is a hardening release, not an API-stability commitment.

## Required disclaimer

Every public-facing surface (README, repo description if space allows, the
release notes) must carry, in substance:

> Atlas hardens common agent failure modes. It is not a security sandbox and
> makes no security guarantee. A determined local user, or an untrusted Codex
> project, can bypass local guardrails. See `SECURITY.md`.

## Pre-tag sanity pass

1. `bin/atlas verify` passes against the repo itself.
2. `tests/test_backup_path.sh` passes.
3. CI is green on the exact commit being tagged.
4. `CHANGELOG.md` has a dated `[0.1.0]` section (not just `[Unreleased]`).
5. No stray local-only files are staged (`docs/validation/dogfood-report-local.md`,
   `.atlas/backups/`, `.atlas/manifest.lock.json` — all gitignored already;
   double check `git status` is clean of them regardless).
