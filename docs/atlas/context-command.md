# The context command

`atlas context` generates a single, compact, disposable markdown file
summarizing a repo's Atlas-relevant state — meant to be read once at the
start of an agent session, not stored or relied on later.

## What this is not

- **Not persistent memory.** Nothing here is meant to accumulate across
  sessions; regenerate it, don't append to it.
- **Not a dashboard.** It's one static file, not a live view.
- **Not a replacement for reading the repo.** It's a bounded pointer, not a
  substitute for `atlas-intake-repo` or actually opening files.
- **Not run by Atlas itself.** Atlas does not launch or wrap Claude Code or
  Codex; you (or a skill) run `atlas context` and then hand the output to an
  agent session manually.

## Usage

```sh
atlas context /path/to/repo --task "Add rate limiting to the API endpoint"
atlas context /path/to/repo --out custom/path.md
```

Writes `.atlas/context/atlas-context.md` by default.

## Contents

- project name and path
- installed Atlas recipe/layer info (from `.atlas/manifest.lock.json`)
- the first ~12 non-blank lines of `AGENTS.md` and `CLAUDE.md`
- the list of available skills (from `.claude/skills/`)
- the list of available agents (from `.claude/agents/`)
- a governance summary: counts from `.atlas/rules.yml`, `.atlas/risk-map.yml`,
  and `.atlas/test-map.yml` (or a note that a file is missing/invalid)
- a git status summary (branch, changed-file count, first 15 changed paths),
  if the target is a git repo
- a changed-files diff summary, via `summarize_diff.py --git`, if there is a
  diff
- an optional `## Task` section, verbatim, if `--task` was provided

## Size and safety guarantees

- Output is capped at roughly 120 lines; if the natural content would exceed
  that, it's truncated with a note rather than silently growing.
- Instruction-file summaries only ever read the first ~12 non-blank lines of
  `AGENTS.md`/`CLAUDE.md` — never the whole file, and never a file matching a
  secret-like pattern (`.env`, `*.pem`, `*.key`, `credentials*`, etc.).
- Diff content goes through `summarize_diff.py` first — raw diffs or logs are
  never inlined.
- No file contents are read beyond the two instruction-file heads and the
  governance YAML files (which are themselves never secret-bearing by
  Atlas's own convention).

## Example

```sh
atlas context . --task "Investigate why the nightly build is flaky"
cat .atlas/context/atlas-context.md
# ... paste this into a fresh Claude Code / Codex session as background ...
```
