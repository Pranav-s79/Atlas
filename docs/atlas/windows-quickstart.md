# ATLAS on Windows

ATLAS ordinary use requires Python 3.10+ and Git. It does not require Git Bash,
curl, tar, WSL, a daemon, or a cloud account.

## Install from a reviewed checkout

```powershell
cd C:\path\to\Atlas
python -m pip install .

cd C:\path\to\your\repo
atlas init
atlas --version
atlas doctor
```

Use `py -m pip install .` if the Python Launcher is your configured Python.
If `atlas` is not found, activate the environment used for installation or run
`python -m atlas_cli` with the same arguments.

## Normal agent workflow

The generated agent instructions tell Claude and Codex to run:

```powershell
atlas task start "Concise task" --agent Codex
# run the real project tests and capture output
pytest | Out-File -Encoding utf8 test-results.txt
atlas task finish --test-results test-results.txt --note "Factual summary"
```

Resume with `atlas task resume`. Inspect history with `atlas sessions list`,
`atlas sessions show <id>`, and `atlas sessions timeline`.

ATLAS never commits or pushes. Review evidence and approve any Git operation
separately. Repository-local artifacts remain if the Python package is later
uninstalled.

## Source compatibility

`bin\atlas.ps1` remains a thin source-checkout shim. The older
`bootstrap.ps1` and root `atlas.ps1` paths remain compatibility surfaces, but
the packaged native CLI is the documented normal workflow.
