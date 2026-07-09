# v1.0 release readiness

Atlas v1.0 freezes the small, local-first base layer. It is a release
readiness milestone, not a new automation platform or a promise of future
profiles.

## Frozen CLI surface

| Command | Stable responsibility |
|---|---|
| `atlas install` | Copy the base layer into a target repo; back up overwritten files. |
| `atlas verify` | Prove installed setup checks pass. |
| `atlas list` | List authored layers and recipes. |
| `atlas audit` | Report installed files and local overrides. |
| `atlas doctor` | Report readiness without claiming security. |
| `atlas context` | Generate the disposable Dossier. |
| `atlas evidence` | Record factual evidence and a derived session record. |
| `atlas handoff` | Write the compact continuation summary. |
| `atlas update` | Report reconciliation differences; it never applies them. |

`atlas sessions` is intentionally **not** a v1 command. Session records are
plain JSON files under `.atlas/sessions/`; no demonstrated workflow requires a
wrapper command yet.

## Release checks

Before tagging, run the CI matrix on both Ubuntu and Windows and locally run:

```sh
bash tests/test_*.sh
python layers/base/.atlas/evals/verify.py layers/base
python layers/base/.atlas/scripts/check_context_bloat.py layers/base
```

Also perform a fresh-install `atlas doctor` smoke. A release requires a human
review of those results and of the evidence artifact; no script can certify
that review happened.

## Known limits

- Atlas is not a sandbox and cannot force an untrusted agent to use its hooks.
- Evidence verification recognizes only documented, deterministic test-runner
  output. It does not infer truth from natural-language claims.
- The guard's diff-hash marker detects visible diff drift; it does not prove a
  human read the artifact or that a test command was honestly reported.
- No profiles, MCP, dashboard, daemon, telemetry, cloud service, vector
  database, marketplace, or future Arx module ships in v1.0.

See `README.md`, `continuity.md`, `evidence-gate.md`, `codex-workflow.md`, and
`claude-workflow.md` for the actual workflow and agent-specific limitations.
