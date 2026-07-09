# Future integrations (tracked, not built)

This is a tracking list, not a promise. Nothing here ships in v0.1. Each entry
names the integration point, why it's deferred, and what precondition would
need to be true before it's picked up. See `docs/atlas/ecosystem-boundaries.md`
for the reasoning behind staying narrow, and `ROADMAP.md` for sequencing.

## Profiles

| Candidate | Deferred because | Precondition to start |
|---|---|---|
| `fullstack-app` | Base isn't proven broadly enough yet (three manual validation targets, no CI) | v0.1 CI + dogfood results are green across the public repo sample |
| `hardware-embedded` | Needs real domain expertise (register/memory-safety review rules) the maintainer doesn't yet have codified | A hardware-reviewer ruleset exists and has been checked by someone with embedded experience |
| `ml-data-backend` | Same as above — data-contract and reproducibility rules need real content, not placeholders | A concrete data-contract checklist exists and has been used on a real ML repo |

## MCP

Deferred indefinitely as a *default*. MCP is a documented exfiltration/attack
surface (see the research dossier §5, §11). If ever added:
- Must be opt-in and named per-server (no wildcard/auto-enable).
- Must ship with a written risk note per server.
- Must not be required for any base-loop skill to function.

## Headroom / context-compression proxies

Deferred as a dependency, permanently. The research dossier's own numbers show
modest real gains for coding agents (~15-20%, not the 60-95% headline figure)
and a proxy is exactly the trust surface Atlas exists to avoid. If ever
offered, it will be:
- Optional, documented, clearly labeled as third-party.
- Never required to pass `atlas verify`.

## `atlas update`

Not yet designed. Copy-only install trades auditability for update friction:
once Atlas copies files into a repo, a newer Atlas version has no way to
distinguish "user edited this on purpose" from "this is stale." Needs a
diff/merge story before it's built — see Open Question #7 in the research
dossier.

## Description linter for skills

A static check that flags vague or overlapping skill `description:` fields
before they ship (the "one skill, one job, explicit triggers" rule is
currently enforced by review, not tooling). Reasonable v0.2 candidate; not
started.

## Broader CI matrix

v0.1 CI runs on `windows-latest` and `ubuntu-latest` only, against a single
fresh temp repo shape. A fuller matrix (more repo shapes: Node, Rust, Go,
monorepo; more shells) is tracked but not built.
