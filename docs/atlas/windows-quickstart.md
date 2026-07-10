# Windows / PowerShell quick start

Run the full Atlas workflow natively in **PowerShell** (Windows PowerShell 5.1
or PowerShell 7+) — no Git Bash required. Atlas ships a PowerShell entry point
(`bin\atlas.ps1`) and a PowerShell bootstrap (`bootstrap.ps1`) alongside the
POSIX `bin/atlas` and `bootstrap.sh`.

> The only external requirement is **Python 3** on `PATH` (`python`, `py`, or a
> real `python3` — not the Microsoft Store alias stub, which the launcher
> detects and skips). Download and unzip are handled by built-in cmdlets, so
> you do **not** need curl or tar.

## Why the copy-pasted `curl … && sh …` failed

That command is written for a POSIX shell. In **Windows PowerShell 5.1**, `&&`
is not a valid statement separator, and `/tmp` is not a real path, so it errors
with `The token '&&' is not a valid statement separator in this version.` And
`atlas` is not a global command on any platform — it is a script in the Atlas
checkout, so a bare `atlas doctor` gives
`The term 'atlas' is not recognized`. Use the PowerShell commands below instead.

## Command name map

Some names differ from early notes. These are the real commands:

| You may have typed        | Real command                                   | What it does |
|---------------------------|------------------------------------------------|--------------|
| `atlas init --yes`        | `atlas.ps1 install --recipe base --target .`   | Copy the base layer into the repo |
| `atlas dossier --task …`  | `atlas.ps1 context --task "…"`                  | Build the Dossier (context pack) |
| `atlas trial start …`     | `atlas.ps1 context --task "…"`                  | There is no `trial`; the Dossier *is* the start |
| `atlas trial close --export` | `atlas.ps1 evidence --task "…"` + `atlas.ps1 handoff --note "…"` | Capture evidence + write the handoff |
| `atlas doctor` / `atlas audit` | `atlas.ps1 doctor` / `atlas.ps1 audit`    | (same, just via the launcher) |

The full CLI is `install · verify · list · audit · doctor · context ·
evidence · handoff · update`. There is no `init`, `trial`, or `dossier`
subcommand.

## The 3-command flow (the easy path)

Two steps: install once, then use three short commands. No clone, no long
paths, no repeating the task string.

### 1. Install (one line)

Run this **from inside the repo you want Atlas in** — `--target` defaults to the
current directory, so you don't pass a path at all:

```powershell
cd C:\SideProjects\Provet
iwr https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.ps1 -OutFile "$env:TEMP\atlas-bootstrap.ps1"; & "$env:TEMP\atlas-bootstrap.ps1"
```

That drops an `atlas.ps1` launcher into the repo. (Want a different folder?
Add `-Target C:\some\other\repo`.)

### 2. Work the task with three commands

```powershell
.\atlas.ps1 start "Add input validation to the report endpoint"
#   -> runs doctor + builds the Dossier, and remembers the task.
#      Hand .atlas\context\atlas-context.md to Claude Code / Codex, let it work.

.\atlas.ps1 check
#   -> auto-detects your test command (npm test / pytest), runs it, and records
#      evidence using the saved task. No --command / --task / --agent to type.

.\atlas.ps1 done
#   -> writes the handoff, auto-noting the evidence result.
```

That's it. `start` saves the task in `.atlas\.current-task`, so `check` and
`done` never need it repeated.

- If auto-detect can't find your tests: `.\atlas.ps1 check --cmd "your test command"`.
- Override the auto note: `.\atlas.ps1 done "what I actually did"`.
- Evidence status is factual — `verified` / `partially_verified` /
  `not_verified` / `missing_evidence`. `check` prints it and `done` repeats it.

### The full commands still work

The short commands are just wrappers. The originals are unchanged and still
available via the same launcher (or `.\.atlas\atlas.ps1`):

```powershell
.\atlas.ps1 doctor
.\atlas.ps1 context --task "…"
.\atlas.ps1 evidence --command "git push origin main" --task "…" --agent "Claude Code"
.\atlas.ps1 handoff --note "…"
.\atlas.ps1 handoff --checkpoint --task "…" --agent "Claude Code" --note "Safe resume point"
```

## Kickoff prompt to give the agent

```text
Read CLAUDE.md, then .atlas/context/atlas-context.md.
If .atlas/handoff/latest.md exists, follow its "Continuation prompt".
Task: <the real task>.
Respect the evidence gate: never push/deploy/publish without running the
atlas-evidence-gate skill and getting human approval.
```

## Notes and gotchas

- **Execution policy.** If PowerShell refuses to run `.ps1` files
  (`running scripts is disabled on this system`), invoking the launcher by path
  via `.\atlas.ps1 …` normally still works. If it does not, run a scoped
  session: `powershell -ExecutionPolicy Bypass -File .\atlas.ps1 start "task"`.
- **Git Bash / macOS / Linux.** The same flow works there via the installed
  `.atlas/atlas` launcher: `sh .atlas/atlas start "task"`, then `check`, `done`.
  The POSIX `bin/atlas` and `bootstrap.sh` are unchanged; both installers
  produce a byte-identical `.atlas/manifest.lock.json`.
- **The saved task** lives in `.atlas/.current-task`. Delete it to reset, or
  just run `start` again with a new task.
- **Reproducible installs.** Pass `-Ref refs/tags/vX.Y.Z` to `bootstrap.ps1`
  (or `--ref` to `bootstrap.sh`) to pin a release instead of tracking `main`.
- **Old command names.** There is no `init`, `trial`, or `dossier` subcommand.
  `start` replaces "init/trial start", the Dossier is `context` (built by
  `start`), and `check` + `done` replace "trial close / export".
