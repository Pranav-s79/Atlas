# Atlas v0.2 validation plan

v0.2 implements the rules/evidence core: governance files, `atlas doctor`,
`atlas context`, `atlas evidence`, and guard integration with
`.atlas/rules.yml` / `.atlas/risk-map.yml` / the evidence artifact. This
document is the checklist proving that work, not a promise Atlas is secure —
see `SECURITY.md`.

## Completed / Pending Validation Matrix

| # | Work package | Validated | Result |
|---|---|---|---|
| 1 | Governance file schema (rules/risk-map/test-map + tiny YAML parser) | Yes | `atlas verify` gains a 7th check; valid + invalid fixtures both behave correctly |
| 2 | `atlas doctor` | Yes | PASS on fresh install, FAIL (clearly) on a directory with no `.atlas/`, WARN (not FAIL) on missing tests/README |
| 3 | `atlas context` | Yes | Works on `layers/base` and a fresh install; stays well under a line budget; includes `--task` text; never leaks `.env` fixture content |
| 4 | `atlas evidence` | Yes | Produces the artifact; surfaces risk-map/test-map hits on a real diff; guard can detect and validate it |
| 5 | Guard integration (rules.yml, risk-map.yml, evidence artifact) | Yes | All v0.1 guard behavior unchanged; new `--require-evidence` blocks on missing/stale evidence and allows only with fresh evidence |
| 6 | CI + validation expansion | Yes | 17-step CI job; 4 test scripts all pass locally |
| 7 | Documentation | Yes | This document + governance-files.md, evidence-gate.md, context-command.md, CHANGELOG/ROADMAP/README updates |

## WP1 — Governance files

Commands:
```sh
python layers/base/.atlas/scripts/atlas_yaml_lite.py layers/base/.atlas/rules.yml
python layers/base/.atlas/scripts/atlas_yaml_lite.py layers/base/.atlas/risk-map.yml
python layers/base/.atlas/scripts/atlas_yaml_lite.py layers/base/.atlas/test-map.yml
bash tests/test_governance_files.sh
```

Result: all three default files parse; all `tests/fixtures/governance/valid/*`
fixtures parse; all `tests/fixtures/governance/invalid/*` fixtures fail with a
clear, line-numbered error (bad indentation, tabs, missing colon — one
distinct failure mode per fixture); `atlas verify` reports "governance files
exist and parse" as its 7th check on both `layers/base` and a fresh install.

**Format limitation, stated plainly:** Atlas's parser is a *subset* of YAML
(2-space indentation only, no flow-style non-empty collections, no anchors/
aliases/block scalars). Every shipped file is valid full YAML too; the
limitation is in what Atlas's own stdlib-only parser accepts. See
`docs/atlas/governance-files.md`.

## WP2 — `atlas doctor`

Commands:
```sh
bash bin/atlas doctor layers/base                 # expect FAIL (no manifest.lock.json -- it's a layer, not an install)
bash bin/atlas doctor <fresh-temp-install>         # expect no FAIL, some WARN
bash bin/atlas doctor <dir-with-no-.atlas-at-all>  # expect clear FAIL, exit 1
```

Result: fresh install scores 98/100 with only WARNs (no `.gitignore` entry for
`manifest.lock.json`, no tests, no README — all expected in a bare temp repo);
`layers/base` correctly FAILs the `manifest.lock.json present` check with a
clear message, since a layer definition is not an installed repo; a directory
with no `.atlas/` at all fails nearly every check and scores 15/100, with the
next-actions list correctly prioritizing FIX items over CONSIDER items.

## WP3 — `atlas context`

Commands:
```sh
bash bin/atlas context layers/base
bash bin/atlas context <fresh-temp-install> --task "..."
```

Result: both produce `.atlas/context/atlas-context.md` under ~85 lines (cap is
120); the `--task` section appears verbatim when provided; a fixture `.env`
file with a fake secret placed in a test repo never appears in the output —
confirmed by grepping the output for the fixture's fake secret string.

## WP4 — `atlas evidence`

Commands:
```sh
bash bin/atlas evidence <repo-with-a-real-diff> --command "git push origin main"
```

Result: artifact created at `.atlas/evidence/evidence-latest.md`; a diff
touching `requirements.txt` (risky, per `risk-map.yml`) and `app.py`
(test-mapped to `pytest -q`, per `test-map.yml`) correctly surfaces both in
the artifact; the artifact's embedded sha256 diff-hash marker lets the guard
detect and validate it.

**Bug found and fixed during validation:** `fnmatch` treats `**` literally,
so a bare top-level filename like `app.py` (no `/` in its path) never matched
a `**/*.py` pattern. Fixed by testing both the full relative path and the
bare basename against each pattern (mirroring the same fix already present in
`guard_precommand.py`'s file-pattern check) — caught by actually running the
command against a real diff, not just reading the code.

## WP5 — Guard integration

A resolved design tension, stated explicitly: WP5 asked for `--allow-gated`
to require evidence, but the existing v0.1 test
(`verify.py::check_evidence_gate`) calls `--allow-gated` with **no** evidence
artifact present and expects exit 0. Changing that would have broken
documented v0.1 behavior. Resolution (confirmed): keep `--allow-gated`
unchanged (v0.1 compatibility override, no evidence check), and add a new
`--require-evidence` flag as the stricter, preferred v0.2 path. Both flags are
independent and composable (`--allow-gated --require-evidence`).

Commands:
```sh
bash tests/test_guard_evidence_gate.sh
```

Result, all in one script:
- forbidden command fixture still blocks (exit 2) — v0.1 regression check
- forbidden secret path fixture still blocks (exit 2) — v0.1 regression check
- bare gated push still blocks (exit 2) — v0.1 regression check
- `--allow-gated` alone still allows with **no** evidence present (exit 0) —
  v0.1 regression check, unchanged
- `--allow-gated --require-evidence` blocks when no evidence artifact exists
  (exit 2) — new
- `--allow-gated --require-evidence` allows once fresh, matching evidence
  exists (exit 0) — new
- `--allow-gated --require-evidence` blocks again once the diff changes after
  evidence was generated, i.e. stale evidence (exit 2) — new

All seven assertions pass. `.atlas/rules.yml`'s `forbiddenFilePatterns` /
`forbiddenCommandPatterns` were also confirmed additive (a custom pattern
blocks in addition to, not instead of, the built-ins).

## WP6 — CI and validation expansion

`.github/workflows/ci.yml` now has 17 steps on the `verify` job (matrix:
`ubuntu-latest`, `windows-latest`): Python resolution, `verify.py` against
`layers/base`, fresh-install + verify + audit + doctor (twice: fresh install
expected clean, `layers/base` expected to FAIL clearly) + context + evidence,
the backup-path test, the three new test scripts
(`test_governance_files.sh`, `test_context_and_evidence.sh`,
`test_guard_evidence_gate.sh`), the bloat checker, the summarizers, and the
original guard fixtures. All 17 steps were run locally in sequence (not just
individually) before this document was written, and all passed. No network
access beyond the checkout step, no API keys, no dependency installs.

## WP7 — Documentation

This file, plus `docs/atlas/governance-files.md`, `docs/atlas/evidence-gate.md`,
`docs/atlas/context-command.md`, and updates to `CHANGELOG.md`, `ROADMAP.md`,
and `README.md`. Every doc restates: Atlas hardens common agent failure
modes; it is not a security sandbox; it does not run Claude Code or Codex
itself; it prepares governance/evidence artifacts, not persistent memory,
swarm orchestration, dashboards, or marketplace behavior. No badges were
added (explicitly deferred). No claims of profiles or MCP being implemented.

## What was not tested / known limitations (carried forward from v0.1, plus new ones)

- No test launches Codex or Claude Code itself and confirms the guard hook
  fires through the agent's own tool-call path (same limitation as v0.1 —
  only direct/simulated invocation is tested).
- The evidence-staleness check is diff-content-hash based; it cannot detect
  a case where the diff coincidentally hashes the same after unrelated
  changes are reverted and different ones made that happen to produce
  identical diff text (astronomically unlikely with sha256, but stated for
  completeness).
- `atlas doctor`'s "tests discoverable" and "README present" checks are
  filename/directory-convention heuristics, not a guarantee tests exist or
  pass.
- The tiny YAML parser's error messages are line-numbered but do not attempt
  to suggest a fix beyond naming the violated rule.
- No adversarial pass against the new `.atlas/rules.yml`
  additive-pattern-loading path (e.g. extremely large pattern lists, regex
  DoS in a maliciously crafted `forbiddenCommandPatterns` entry).
- Dogfood validation (the 5 public repos + `HIF Detection`/`Atlastest` from
  v0.1) was not re-run end-to-end for v0.2 in this pass; the new commands were
  validated via the dedicated test scripts and fresh temp repos instead, which
  cover the same code paths.
