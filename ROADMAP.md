# Roadmap

Atlas stays small on purpose. This roadmap is ordered; nothing below v0.1 is
promised on a timeline, and later stages only start once the stage before is
proven with real evals and dogfood use — not just written.

## v0 — done
Base-only scaffold: copy-only install, Claude Code + Codex support, safety
guard, token-budget checker, summarizers, evidence gate, `atlas verify`.

## v0.1 — done
Hardening, not features: CI, explicit backup-path testing, a real dogfood
script against public repos, richer `atlas audit`, public repo hygiene
(license, changelog, contributing), and documentation that states plainly what
Atlas does and does not do. No new product surface.

## v0.2 — done
The rules/evidence core: `.atlas/rules.yml` / `risk-map.yml` / `test-map.yml`
governance files (parsed by a small stdlib-only YAML subset, no PyYAML
dependency), `atlas doctor` (readiness report), `atlas context` (a compact,
disposable context pack), `atlas evidence` (the evidence artifact), and guard
integration so a gated command can require that fresh evidence exists. Still
no profiles, no MCP, no dashboards, no swarms, no memory systems, no
marketplace behavior, and Atlas still does not run Claude Code or Codex
itself — it prepares governance and evidence artifacts for a human or agent
to use. No badges added yet (deferred to a later release).

## v0.3 — continuity core (done)
Claude <-> Codex handoff through repo-local artifacts: derived session
records (`.atlas/sessions/*.json`, schema 0.1, written by `atlas evidence`),
`atlas handoff` -> `.atlas/handoff/latest.md` (80-line cap, paste-ready
continuation prompt), Dossier hardening (`doneDefinition`, latest-handoff
embed, excluded-context note), continuity docs and a cold-start test. No
hooks, no telemetry — records are derived from git/evidence state only.

## v0.4 — maintenance (done)
- `atlas update` — read-only reconciliation report (version delta, files a
  reinstall would add/overwrite); applying stays `atlas install`, which
  backs up overwritten files. Deliberately not an in-place merger.
- Doctor: warning-only validation of session records (schema 0.1) and the
  handoff line cap; expected-scripts list covers the v0.3 scripts.

## v0.5 — portability docs (done)
Codex and Claude workflow documents make cold-start, evidence, handoff, and
trust-mode differences explicit. No speculative `doctor --agents` surface was
added because the expected-file check already covers the real requirement.

## v0.6 — fixture scenarios (done)
Ordinary shell fixtures cover missing-test reporting, high-risk files, and a
malicious instruction file without creating an AgentLab product.

## v0.7 — evidence auditor hardening (this release)
- Required-test detection recognizes only captured output from known runners;
  suggestions remain unverified until evidence matches them.
- NUL-delimited Git porcelain classifies added, modified, deleted, renamed,
  copied, and unmerged paths without losing spaces or rename destinations.
- Evidence and session records use factual `verified`,
  `partially_verified`, `not_verified`, and `missing_evidence` statuses.
- Explicit finite `--claim` checks are deterministic. Natural-language claim
  detection remains deferred rather than pretending to understand prose.

## v1.0 — release candidate (this release branch)
- Freeze the existing CLI surface: install, verify, list, audit, doctor,
  context, evidence, handoff, and update. `atlas sessions` stays post-v1;
  session files are already inspectable directly and no proven command gap
  exists.
- The frozen surface is checked by CI. Run the full matrix on Windows and
  Ubuntu, publish an honest validation log, and tag only after a human release
  review; see `docs/atlas/release-readiness.md`.
- Do not add profiles, MCP, dashboards, swarms, telemetry, or future Arx
  modules as release-readiness work.

## v1.1 — continuity hardening (this development branch)
- Manual `atlas handoff --checkpoint` snapshots unfinished work before an
  agent session limit. The next agent resumes from Dossier, handoff, and Git
  state; there is deliberately no daemon, transcript capture, or auto-save.
- Handoff writes atomically and same-second session record suffixes remain
  ordered correctly.

## v1.0.0-rc.2 — native autonomous workflow and session inspection (current)
- A stdlib-only packaged Python CLI is the primary Windows/Linux/macOS path;
  shell and PowerShell launchers remain compatibility shims.
- `atlas task start/status/finish/resume` gives Claude and Codex a bounded,
  repo-local lifecycle without a daemon, transcript capture, commits, pushes,
  or automatic gate approval.
- A deterministic, explicitly synthetic corpus validates edge cases. It is
  test data only and does not count as real adoption history.
- `atlas sessions list/show/timeline` is the bounded ATLAS reader described as
  future Vigil Phase 0. It validates schema 0.1 and adds no standalone module,
  database, dashboard, watcher, score, or cloud service.

## Post-v1 profiles (future)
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
