# Atlas handoff

- generated: 2026-07-07T09:04:12Z
- session: 2026-07-07T09-03-55Z.json
- record type: checkpoint

> SESSION-LIMIT CHECKPOINT -- this work is NOT verified. No test output was
> captured. Do not describe it as complete.

## Task
Migrate invoice engine to async SQLAlchemy

## Agent
Codex

## Progress (unverified)
- engine.py converted to async sessions; sync call sites updated in billing/
- migration 0042 drafted (async pool settings); NOT applied anywhere
- tests not yet run; test doubles still assume sync sessions

## Files changed
- `src/billing/engine.py` -- modified -- risk=low
- `src/billing/migrations/0042_async_pool.py` -- added -- risk=high

## Known risks
- `migrations/0042_async_pool.py` -- risk=high -- schema changes are often irreversible

## Safe resume point
Start from tests/billing/conftest.py: swap SyncSessionFactory for the async
fixture, then run pytest tests/billing -x and fix call sites in failure order.

## Continuation prompt
Read CLAUDE.md, then .atlas/context/atlas-context.md. Resume the async
migration at the conftest fixture swap above. Run the billing suite and write
fresh evidence BEFORE claiming completion; this checkpoint is missing_evidence.
