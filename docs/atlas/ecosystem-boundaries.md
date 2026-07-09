# Ecosystem boundaries

Atlas is deliberately narrow. This document exists so scope creep has
something concrete to be rejected against — for contributors, for the
maintainer's own future self, and for anyone evaluating whether Atlas fits
their use case.

## What Atlas is

A small, opinionated, dual-target (Claude Code + Codex) project scaffolder
that installs a thin set of copy-only, auditable local files enforcing one
disciplined loop: intake → plan → build → verify → review → an evidence gate
before push/deploy. Its differentiation is restraint: safety-first defaults,
an enforced token budget, and setup evals that prove the guardrails actually
fire (`atlas verify`).

## What Atlas is not, and will not become without a named, separate decision

- **Not a marketplace or component catalog.** Atlas ships a fixed, small set
  of original skills/agents. It does not host or distribute third-party
  skills.
- **Not a multi-profile framework (yet).** v0 and v0.1 ship `base` only.
  Fullstack/hardware/ML profiles are roadmap items (see `ROADMAP.md`), not
  present today, and must not be advertised as available before they exist.
- **Not an MCP integration.** MCP is a documented exfiltration/attack surface.
  Atlas ships with MCP off in both `.claude/settings.json` and
  `.codex/config.toml`. Any future MCP support is opt-in, named per-server,
  and documented with a risk note — never a default.
- **Not a dashboard or observability platform.** Atlas produces text output
  (verify/audit reports); it does not run a server, a UI, or collect
  analytics.
- **Not a multi-agent orchestration or "swarm" framework.** The five base
  skills run in the main thread by design; the three reviewer agents are
  narrow, read-only subagents — not an orchestration layer.
- **Not a security sandbox.** Atlas hardens common agent failure modes with
  deterministic hooks. It does not sandbox the shell, does not guarantee a
  repository is secure, and cannot stop a user from editing their own local
  config. See `SECURITY.md`.
- **Not a token-compression proxy.** Atlas's summarizers are small,
  deterministic, stdlib-only scripts run on demand — not a request-intercepting
  proxy like Headroom. Proxy-based compression is a documented v1+ *optional*
  add-on at most, never a dependency.

## Why this document exists

The research dossier (`docs/research/atlas-research-dossier.md`) frames Atlas's
biggest risk as becoming "another skill catalog" — competing on breadth against
projects that already own that lane (AITMPL, superpowers, awesome-lists). Every
boundary above is a refusal to compete on breadth. If a proposed change would
cross one of these lines, it needs its own explicit decision and its own
version bump — it does not happen incidentally inside a hardening release like
v0.1.
