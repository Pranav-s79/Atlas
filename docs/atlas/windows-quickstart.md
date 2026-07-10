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

## Collecting testing data — the corrected workflow

### 1. Install Atlas into the target repo

One line, from anywhere (installs into `C:\SideProjects\Provet` here):

```powershell
iwr https://raw.githubusercontent.com/Pranav-s79/Atlas/main/bootstrap.ps1 -OutFile "$env:TEMP\atlas-bootstrap.ps1"; & "$env:TEMP\atlas-bootstrap.ps1" -Target C:\SideProjects\Provet
```

Prefer to clone and review first? Then:

```powershell
git clone https://github.com/Pranav-s79/Atlas
.\Atlas\bin\atlas.ps1 install --recipe base --target C:\SideProjects\Provet
```

### 2. Point the launcher at the repo and check readiness

Everything below runs from **inside the target repo**, so `.` is the repo.
Set `$Atlas` once to the launcher path in your Atlas checkout.

```powershell
cd C:\SideProjects\Provet
$Atlas = "C:\path\to\Atlas\bin\atlas.ps1"   # adjust to where you cloned Atlas

& $Atlas doctor .
```

`doctor` prints a PASS/WARN/FAIL readiness report and a 0–100 score. It never
blocks; WARNs for a missing README or tests are expected in most repos.

### 3. Build the Dossier for the real task

```powershell
& $Atlas context . --task "Describe the real task here"
```

Writes `.atlas\context\atlas-context.md` — the compact, read-once context pack.
Hand **this file** to Claude Code / Codex (see the kickoff prompt below) and let
the agent do the work.

### 4. Let the agent work, then audit and capture evidence

After the agent finishes:

```powershell
& $Atlas audit .

# Capture the real test run as evidence. Run YOUR tests, save the log, pipe it in:
npm test *>&1 | Tee-Object tests.log        # or: pytest -q > tests.log 2>&1
Get-Content tests.log | & $Atlas evidence . --task "Describe the real task here" --agent "Claude Code"
```

`evidence` writes `.atlas\evidence\evidence-latest.md` plus a session record
under `.atlas\sessions\`. Its status is deliberately factual — `verified`,
`partially_verified`, `not_verified`, or `missing_evidence`. If you run
`evidence` **without** piping test output, it records `missing_evidence` rather
than hanging.

### 5. Write the handoff (the "close/export" step)

```powershell
& $Atlas handoff . --note "What was done; what remains"
```

Writes `.atlas\handoff\latest.md`, which the next session reads on cold start.
If a session limit is near **before** evidence is ready, write a non-verifying
checkpoint instead:

```powershell
& $Atlas handoff . --checkpoint --task "Describe the real task here" --agent "Claude Code" --note "Safe resume point"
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
  (`running scripts is disabled on this system`), invoking a specific script by
  path via the `&` call operator — as shown above — normally still works. If it
  does not, start a scoped session:
  `powershell -ExecutionPolicy Bypass -File C:\path\to\Atlas\bin\atlas.ps1 doctor .`
- **`atlas` shortcut (optional).** To type `atlas` instead of the full path,
  add a function to your PowerShell profile:
  `function atlas { & "C:\path\to\Atlas\bin\atlas.ps1" @args }`
- **Git Bash still works.** The POSIX `bin/atlas` and `bootstrap.sh` are
  unchanged; run them from Git Bash if you prefer. Both installers produce a
  byte-identical `.atlas\manifest.lock.json`.
- **Reproducible installs.** Pass `-Ref refs/tags/vX.Y.Z` to `bootstrap.ps1`
  (or `--ref` to `bootstrap.sh`) to pin a release instead of tracking `main`.
