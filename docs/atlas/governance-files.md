# Governance files

Three files let a repo declare its own guardrails, risk areas, and test
mapping without editing any Atlas script. Atlas reads them; it does not
require them — a repo with none of these files still gets the built-in
defaults in `guard_precommand.py`.

| File | Purpose |
|---|---|
| `.atlas/rules.yml` | Repo-specific guardrails and approval-required actions, **additive only** to the built-in safety defaults |
| `.atlas/risk-map.yml` | Maps risky path glob patterns to a review requirement and reason |
| `.atlas/test-map.yml` | Maps changed-path glob patterns to a suggested (not auto-run) verification command |

`atlas verify` confirms all three exist and parse. `atlas doctor`, `atlas
context`, and `atlas evidence` all read them; `guard_precommand.py` reads
`rules.yml` and `risk-map.yml` to extend (never shrink) its built-in checks.

## Format: a YAML subset, not full YAML

Atlas does not depend on PyYAML. `.atlas/scripts/atlas_yaml_lite.py` is a
small, stdlib-only parser for a **limited subset** of YAML. Every file Atlas
ships is valid standard YAML too, so a real YAML tool can also read it — the
limitation is what Atlas's own parser accepts, not what you're allowed to
write by hand.

**Supported:**
- Nested mappings via exactly **2-space indentation** (not 1, not 4, not tabs)
- Block sequences (`- item` or `- key: value`)
- Scalars: bare or quoted strings, ints, floats, `true`/`false`, `null`/`~`
- The empty flow collections `[]` and `{}` (the *only* flow-style accepted)
- `#` comments (ignored unless inside a quoted string)
- Blank lines (ignored)

**Not supported** (will raise a clear, line-numbered `AtlasYamlError`):
- Tabs for indentation
- Odd-numbered indentation (e.g. 1 or 3 spaces)
- Flow-style non-empty collections (`[a, b]`, `{k: v}`)
- Anchors/aliases (`&foo`, `*foo`), multi-document streams (`---`/`...` as
  separators — a single leading `---` is tolerated and ignored)
- Block scalars (`|`, `>`)
- Multi-line/folded strings

If you need something outside this subset, the file is invalid *for Atlas's
parser* even if a full YAML parser would accept it — keep governance files
simple; that's the point.

## `.atlas/rules.yml`

```yaml
version: 1

forbiddenFilePatterns: []      # extra glob patterns, ADDED to the built-in list
forbiddenCommandPatterns: []   # extra regex patterns, ADDED to the built-in list

approvalRequired:
  - action: "database migration"
    reason: "irreversible without a rollback plan"
```

`forbiddenFilePatterns` and `forbiddenCommandPatterns` are unioned with
`guard_precommand.py`'s built-in lists — strictest-wins, matching the conflict
policy already used for layer manifests. A repo's `rules.yml` can never remove
or weaken a built-in Atlas rule.

## `.atlas/risk-map.yml`

```yaml
version: 1

paths:
  - pattern: "**/.github/**"
    risk: "high"
    reason: "changes CI/CD behavior for the whole repo"
```

`risk` is a free-form label (`"low"`/`"medium"`/`"high"` by convention, not
enforced). `atlas evidence` and `atlas context` surface every changed file
that matches a pattern here, with its reason, so a human reviewing the
evidence block sees *why* a file is flagged.

## `.atlas/test-map.yml`

```yaml
version: 1

mappings:
  - pattern: "**/*.py"
    suggested: "pytest -q"
```

Advisory only. Atlas **never runs** a suggested command itself — it only
prints the suggestion in `atlas context` / `atlas evidence` output so a human
or agent knows what to verify.

## Validation

- `atlas verify` fails if any of the three files is missing, and fails (with
  the parser's line-numbered error) if a present file doesn't parse.
- `tests/test_governance_files.sh` runs the parser against
  `tests/fixtures/governance/valid/*.yml` (must all pass) and
  `tests/fixtures/governance/invalid/*.yml` (must all fail with a clear
  error) — wired into CI.

## Honesty note

Reading these files is not a security boundary. A malicious or careless edit
to `rules.yml` can only ever *add* restrictions, never remove Atlas's
built-ins — but Atlas still can't stop a user from deleting the file entirely
or editing `guard_precommand.py` itself. See `SECURITY.md`.
