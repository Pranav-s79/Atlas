# Session inspection / future Vigil Phase 0

`atlas sessions list`, `show`, and `timeline` read local schema-0.1 session
records without modifying them. Readers validate the version and required
factual fields before use. Invalid JSON, incomplete records, and unsupported
future schemas produce named warnings or errors; they are never silently
coerced.

- `list` is newest-first and defaults to 20 records (`--limit`, maximum 100).
- `show SESSION_ID` prints task, agent, Git facts, changed files and risk,
  tests, evidence, warnings, handoff, and assumptions.
- `timeline` selects the most recent bounded window and displays it in
  chronological order. Optional filters are `--agent`, `--status`, and
  `--risk`.
- Every command supports stable `--json` output.

This is a bounded reader inside ATLAS. It is shaped like the first planned
Vigil capability, but no standalone Vigil repository or production module
exists. There is no scoring, dashboard, database, chart, live watch, cloud
sync, or LLM summary.

The generated test corpus proves ordering, filtering, path handling, schema
failures, collision ordering, and output bounds mechanically. Synthetic data
is not production history and does not satisfy real-world adoption
preconditions.
