# Contributing to Atlas

Atlas stays small on purpose. Before proposing a change, read
`docs/atlas/ecosystem-boundaries.md` — contributions that expand scope
(profiles, MCP, dashboards, marketplaces) will be redirected there, not merged.

## What kinds of contributions fit v0.1

- Bug fixes in the guard, summarizers, bloat checker, or installer.
- Additional CI coverage (more repo shapes, more platforms).
- Documentation clarity — especially anywhere Atlas's safety claims could be
  read as stronger than they are.
- Test/eval improvements that make `atlas verify` catch more real failure
  modes.

## What does not fit v0.1

- New profiles (fullstack/hardware/ML).
- MCP servers, API keys, or any networked default.
- New skills or agents beyond the five base skills / three base agents, unless
  they replace an existing one for a proven gap.
- Anything that weakens a safety default (widening a permission, removing a
  forbidden pattern, relaxing the evidence gate).
- Third-party skill files copied verbatim. Atlas ships only original skills;
  see the supply-chain rationale in the research dossier
  (`docs/research/atlas-research-dossier.md`).

## Ground rules

- **Python stdlib only** for every script under `.atlas/scripts/` and
  `.atlas/evals/`. No `pip install`, no third-party imports.
- **Copy-only install model.** No symlinks, no runtime downloads.
- **Hooks, not prose**, for anything that must never happen.
- **Keep files small.** `check_context_bloat.py` enforces line/token limits on
  instruction files, skills, rules, and agents — a PR that trips it needs to
  shrink the file or split it into `references/`, not raise the limit.
- **Never claim "secure."** Atlas hardens common agent failure modes. If your
  change or its description implies a security guarantee, rephrase it.

## Before opening a PR

1. Create a virtual environment and install the source checkout with
   `python -m pip install -e .`; also exercise a non-editable `python -m pip
   install .` package smoke.
2. Run `python tools/validate.py`, `python
   tools/generate_synthetic_fixtures.py --check`, the evaluator, bloat checker,
   and Python compile check. These are the primary cross-platform gates.
3. Run the preserved POSIX shell regressions when Bash is available and the
   PowerShell tests on Windows. Never describe an unavailable suite as passed.
4. If you touched the guard or installer, ensure repeated-install backup
   coverage and a fresh package-installed `atlas init` both pass.
5. Update `CHANGELOG.md` under `[Unreleased]`.
6. Do not bump version tags or publish releases yourself — see
   `docs/github-release-checklist.md`.

## Reporting issues

Open a GitHub issue. Do not include real secrets, credentials, or private repo
contents in a bug report — redact first.
