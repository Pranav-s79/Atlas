# Roadmap

Atlas stays small on purpose. This roadmap is ordered; nothing below v0.1 is
promised on a timeline, and later stages only start once the stage before is
proven with real evals and dogfood use — not just written.

## v0 — done
Base-only scaffold: copy-only install, Claude Code + Codex support, safety
guard, token-budget checker, summarizers, evidence gate, `atlas verify`.

## v0.1 — this release
Hardening, not features: CI, explicit backup-path testing, a real dogfood
script against public repos, richer `atlas audit`, public repo hygiene
(license, changelog, contributing), and documentation that states plainly what
Atlas does and does not do. **No new product surface.**

## v0.2 (future, not started)
- `atlas update` — reconcile local edits against a newer base layer version
  without silently clobbering user changes (see Open Question in the research
  dossier).
- Broader CI matrix (more repo shapes, more shells).
- A description linter for skills (catches vague/overlapping triggers before
  they ship).

## v1 (future, not started)
- One additional real profile, authored with the same rigor as `base` —
  candidates are `fullstack-app` or `hardware-embedded`, chosen based on which
  has clearer eval criteria, not which is more exciting.
- Bridge-rule mechanism only once two real profiles exist to bridge.

## Explicitly not planned until their preconditions are met
- **MCP support** — stays off by default indefinitely. Would only ever be
  opt-in, named, and documented per-server with a risk note. No timeline.
- **A public marketplace / component catalog** — only after base + at least
  one profile have real, published eval results. Shipping a catalog early
  undercuts the safety-first brand this project exists to defend.
- **Dashboards, swarms, multi-agent orchestration layers** — out of scope.
  Atlas is a linter/pre-commit-style stack, not an orchestration platform.
- **Headroom or any third-party context-compression proxy** — optional, opt-in
  add-on at most, never a dependency.

See `docs/atlas/ecosystem-boundaries.md` for the longer rationale and
`docs/atlas/future-integrations.md` for the specific integration points being
tracked but not built.
