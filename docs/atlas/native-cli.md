# Native CLI and autonomous workflow

ATLAS 1.2 uses the dependency-free Python console command as its primary user
interface. Install a reviewed local package with `python -m pip install .` or
`pipx install .`; developers may use `python -m pip install -e .`. The module
fallback is `python -m atlas_cli`.

From a Git repository root, `atlas init` copies the authored base layer,
backs up files it replaces, writes `.atlas/manifest.lock.json`, and runs the
installed evaluator. It does not install project dependencies or change Git.

## Agent lifecycle

`atlas task start "description"` runs doctor and context, then writes only the
versioned fields documented in `.atlas/task/active.json`. A blocking doctor
failure refuses the start; warnings remain visible but do not block it.

`atlas task finish --test-results PATH` accepts at most 1 MiB of UTF-8 captured
test output. It composes existing evidence and handoff primitives. Missing or
unrecognized evidence remains explicit. The command never runs a test, commits,
pushes, or authorizes a gate.

`atlas task resume` uses only the latest handoff and refreshed Dossier by
default. It does not load the entire session archive or a chat transcript.

The generated `AGENTS.md` and `CLAUDE.md` tell supported agents to invoke these
commands automatically at task boundaries. This is bounded agent automation,
not an agent runner, daemon, or watcher.

## Package removal

Uninstalling `atlas-local` removes only the Python package and console entry
point. It does not remove `.atlas/`, generated evidence, sessions, handoffs,
backups, or agent instruction files from initialized repositories.
