<#
.SYNOPSIS
  Atlas CLI -- native PowerShell launcher (Windows PowerShell 5.1 and PowerShell 7+).

.DESCRIPTION
  A faithful PowerShell port of the POSIX `bin/atlas` dispatcher so the whole
  Atlas workflow runs natively in PowerShell -- no Git Bash required. It calls
  the same stdlib-Python scripts that `bin/atlas` calls and ports the shell-only
  commands (install / list / audit) directly.

  Copy-only. NO sudo, NO global installs, NO API keys, NO MCP, NO dependency
  installs. It hardens common agent failure modes; it is not a sandbox.

  Requires a working Python 3 on PATH (python3 / python / py). On Windows the
  bare `python3` alias is often the Microsoft Store stub, so each candidate is
  probed with --version, exactly as the shell CLI does.

.EXAMPLE
  .\bin\atlas.ps1 install --recipe base --target C:\path\to\repo

.EXAMPLE
  .\bin\atlas.ps1 doctor C:\path\to\repo

.EXAMPLE
  .\bin\atlas.ps1 context C:\path\to\repo --task "Add rate limiting"

.NOTES
  Commands (mirrors bin/atlas):
    install --recipe base [--target DIR]   copy the base layer into a repo
    verify [DIR]                           run the setup evals
    list                                   list available layers/recipes
    audit [DIR]                            print what is installed + guard
    doctor [DIR]                           human-readable readiness report
    context [DIR] [--task T] [--out PATH]  generate an agent context pack (the Dossier)
    evidence [DIR] [--command C] [--task T] [--agent A] [--claim C] [--out P]
    handoff [DIR] [--note TEXT] [--checkpoint --task T --agent A] [--out P]
    update [DIR]                           READ-ONLY reinstall reconciliation report
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Command,

    # Accept pipeline input (e.g. `pytest | atlas.ps1 evidence . --task ...`).
    # Declaring a ValueFromPipeline parameter is what lets PowerShell bind piped
    # objects at all; the actual bytes are read from the $input enumerator in
    # the body. Only `evidence` forwards them onward.
    [Parameter(ValueFromPipeline = $true)]
    [string[]]$PipelineInput,

    # Everything after the subcommand is forwarded verbatim to the underlying
    # Python script / ported command. ValueFromRemainingArguments keeps flags
    # like --task and their values intact and in order.
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"

# Capture any pipeline input to the launcher itself (e.g. `pytest | atlas.ps1
# evidence . --task ...`). $input is the automatic enumerator of incoming
# objects; it is empty when nothing was piped. Materialize it once, here, before
# it is consumed. Only `evidence` uses it; other commands ignore it.
$script:PipedText = ($input | Out-String)

# --- Resolve the Atlas source root (parent of this script's bin/ dir) ---------
$BinDir    = $PSScriptRoot
$AtlasRoot = (Resolve-Path (Join-Path $BinDir "..")).Path
$BaseLayer = Join-Path $AtlasRoot "layers\base"
$ScriptDir = Join-Path $BaseLayer ".atlas\scripts"

function Die([string]$msg) {
    Write-Error "atlas: $msg"
    exit 1
}

# Find a Python that actually runs. On Windows `python3` is frequently the
# Store alias stub that prints an install nag and errors; probe with --version.
function Find-Python {
    foreach ($cand in @("python3", "python", "py")) {
        $cmd = Get-Command $cand -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        try {
            $null = & $cand --version 2>$null
            if ($LASTEXITCODE -eq 0) { return $cand }
        } catch {
            # candidate is present but not runnable (Store stub) -- keep looking
        }
    }
    Die "no working Python 3 found (need python3/python/py on PATH)"
}

# Quote a single argument per the Windows C-runtime rules (the same rules
# CommandLineToArgvW uses), so paths and --task strings with spaces or quotes
# survive being reassembled into a command line by Start-Process.
function Quote-WinArg {
    param([string]$Arg)
    if ($Arg -eq "") { return '""' }
    if ($Arg -notmatch '[\s"]') { return $Arg }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    $backslashes = 0
    foreach ($ch in $Arg.ToCharArray()) {
        if ($ch -eq '\') {
            $backslashes++
        } elseif ($ch -eq '"') {
            [void]$sb.Append('\' * ($backslashes * 2 + 1))
            [void]$sb.Append('"')
            $backslashes = 0
        } else {
            if ($backslashes -gt 0) { [void]$sb.Append('\' * $backslashes); $backslashes = 0 }
            [void]$sb.Append($ch)
        }
    }
    if ($backslashes -gt 0) { [void]$sb.Append('\' * ($backslashes * 2)) }
    [void]$sb.Append('"')
    return $sb.ToString()
}

# Return a file to use as the child's stdin, written BOM-free. With no piped
# text this is a guaranteed-empty file: feeding an empty stdin (rather than the
# inherited console/pipe) stops atlas_evidence.py from blocking on
# sys.stdin.read() when run non-interactively (CI, scripts, piped shells) -- it
# sees EOF at once and records "no test output supplied". When the launcher was
# itself fed a pipeline (e.g. `pytest | atlas.ps1 evidence ...`), that captured
# text is written to the file so it reaches the Python script intact. Using a
# real file for -RedirectStandardInput avoids the UTF-8 BOM that PowerShell
# injects when a native command's stdin comes from a pipeline.
function Get-StdinFile {
    param([string]$Text)
    if (-not $script:StdinFile) {
        $script:StdinFile = Join-Path ([System.IO.Path]::GetTempPath()) `
            ("atlas-stdin-" + [System.Guid]::NewGuid().ToString("N") + ".txt")
    }
    # Use an explicit zero-length byte[] for the empty case -- @() unrolls to
    # $null through the WriteAllBytes call and throws ArgumentNullException.
    if ([string]::IsNullOrEmpty($Text)) {
        $bytes = New-Object 'byte[]' 0
    } else {
        $bytes = (New-Object System.Text.UTF8Encoding($false)).GetBytes($Text)
    }
    [System.IO.File]::WriteAllBytes($script:StdinFile, $bytes)
    return $script:StdinFile
}

# Invoke a Python script with forwarded args and propagate its exit code.
# Redirects the child's stdin (empty, or the launcher's piped input when
# -ForwardStdin is set for `evidence`), stdout, and stderr to temp files, then
# re-emits stdout on the PowerShell success stream and stderr on the host. This
# keeps the launcher's output both visible AND capturable/redirectable (e.g.
# `atlas.ps1 audit > report.txt`), matching how the POSIX bin/atlas writes to
# stdout. The parameter is $Argv, not $Args -- $Args is a reserved PowerShell
# automatic variable and cannot be bound as a function parameter.
function Invoke-Py {
    param(
        [string]$Script,
        [string[]]$Argv,
        [switch]$ForwardStdin
    )
    if (-not (Test-Path $Script)) { Die "internal error: missing script $Script" }
    if ($null -eq $Argv) { $Argv = @() }
    $all = @($Script) + $Argv
    $quoted = ($all | ForEach-Object { Quote-WinArg $_ }) -join ' '
    $stdinText = if ($ForwardStdin -and $script:PipedText -and $script:PipedText.Trim()) {
        $script:PipedText
    } else { "" }
    $stdinFile = Get-StdinFile -Text $stdinText
    $outFile = [System.IO.Path]::GetTempFileName()
    $errFile = [System.IO.Path]::GetTempFileName()
    # Ask Python to emit UTF-8 so re-reading the captured files is lossless
    # regardless of the console code page.
    $prevPyIo = $env:PYTHONIOENCODING
    $env:PYTHONIOENCODING = "utf-8"
    try {
        $proc = Start-Process -FilePath $script:Py -ArgumentList $quoted `
            -RedirectStandardInput $stdinFile -RedirectStandardOutput $outFile `
            -RedirectStandardError $errFile -NoNewWindow -Wait -PassThru
        $code = $proc.ExitCode
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        $out = [System.IO.File]::ReadAllText($outFile, $utf8)
        $err = [System.IO.File]::ReadAllText($errFile, $utf8)
        if ($out.Length -gt 0) { Write-Output $out.TrimEnd("`r", "`n") }
        if ($err.Length -gt 0) { [Console]::Error.WriteLine($err.TrimEnd("`r", "`n")) }
    } finally {
        if ($null -eq $prevPyIo) { Remove-Item Env:\PYTHONIOENCODING -ErrorAction SilentlyContinue }
        else { $env:PYTHONIOENCODING = $prevPyIo }
        Remove-Item $stdinFile, $outFile, $errFile -Force -ErrorAction SilentlyContinue
    }
    exit $code
}

# Split forwarded $Rest into a single positional DIR (default: cwd) plus the
# passthrough flags, so a bare `atlas doctor` works and `atlas doctor DIR` works.
function Split-DirAndFlags {
    param([string[]]$InputArgv)
    $dir = (Get-Location).Path
    $flags = New-Object System.Collections.Generic.List[string]
    $sawDir = $false
    for ($i = 0; $i -lt $InputArgv.Count; $i++) {
        $a = $InputArgv[$i]
        if ($a -like "-*") {
            # a flag: keep it and its value (the Python scripts use "--flag value")
            $flags.Add($a)
        } elseif (-not $sawDir -and ($flags.Count -eq 0)) {
            # leading bareword before any flag => the target DIR
            $dir = $a
            $sawDir = $true
        } else {
            # a value that belongs to the preceding flag
            $flags.Add($a)
        }
    }
    return @{ Dir = $dir; Flags = $flags.ToArray() }
}

# --- list --------------------------------------------------------------------
# Report commands (list, audit) write to the success stream via Write-Output so
# their output is capturable and redirectable, matching the POSIX bin/atlas.
function Cmd-List {
    Write-Output "Atlas layers:"
    Get-ChildItem -Path (Join-Path $AtlasRoot "layers") -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Write-Output "  - $($_.Name)" }
    Write-Output "Atlas recipes:"
    Write-Output "  - base   (base only)   [v0]"
    Write-Output "Roadmap (not in v0): fullstack-app, hardware-embedded, ml-data-backend"
}

# --- install (PowerShell port of install.sh, copy-only) ----------------------
function Cmd-Install {
    param([string[]]$Argv)
    $recipe = "base"
    $target = (Get-Location).Path
    for ($i = 0; $i -lt $Argv.Count; $i++) {
        switch ($Argv[$i]) {
            "--recipe" { $recipe = $Argv[$i + 1]; $i++ }
            "--target" { $target = $Argv[$i + 1]; $i++ }
            default    { Die "unknown install arg: $($Argv[$i])" }
        }
    }
    if ($recipe -ne "base") { Die "v0 supports only --recipe base (got: $recipe)" }
    if (-not (Test-Path $BaseLayer -PathType Container)) { Die "source layer not found: $BaseLayer" }
    if (-not (Test-Path $target -PathType Container))    { Die "target dir not found: $target" }
    $target = (Resolve-Path $target).Path

    $stamp     = Get-Date -Format "yyyyMMdd-HHmmss"
    $backupDir = Join-Path $target ".atlas\backups\$stamp"

    Write-Host "Atlas install"
    Write-Host "  source: $BaseLayer"
    Write-Host "  target: $target"
    Write-Host "  recipe: $recipe"
    Write-Host "  policy: copy-only, no sudo, no global installs, no API keys, no MCP"
    Write-Host ""

    # Copy every file from the base layer into the target, backing up any file
    # that would be overwritten. Excludes __pycache__ and *.pyc build artifacts.
    $srcRoot = (Resolve-Path $BaseLayer).Path
    $files = Get-ChildItem -Path $srcRoot -Recurse -File |
        Where-Object { $_.FullName -notmatch '[\\/]__pycache__[\\/]' -and $_.Extension -ne ".pyc" }

    foreach ($srcfile in $files) {
        $rel     = $srcfile.FullName.Substring($srcRoot.Length).TrimStart('\', '/')
        $dest    = Join-Path $target $rel
        $destdir = Split-Path $dest -Parent
        if (-not (Test-Path $destdir)) { New-Item -ItemType Directory -Path $destdir -Force | Out-Null }
        if (Test-Path $dest) {
            $bdir = Join-Path $backupDir (Split-Path $rel -Parent)
            if (-not (Test-Path $bdir)) { New-Item -ItemType Directory -Path $bdir -Force | Out-Null }
            Copy-Item -Path $dest -Destination $bdir -Force
            Write-Host "  backup + overwrite: $rel"
        } else {
            Write-Host "  copy: $rel"
        }
        Copy-Item -Path $srcfile.FullName -Destination $dest -Force
    }

    # Read the layer version from the source manifest (stdlib Python, matches install.sh).
    $manifestPath = Join-Path $srcRoot "manifest.json"
    $layerVersion = "0.0.0"
    if (Test-Path $manifestPath) {
        try {
            $layerVersion = (Get-Content -Raw -Path $manifestPath | ConvertFrom-Json).version
            if (-not $layerVersion) { $layerVersion = "0.0.0" }
        } catch { $layerVersion = "0.0.0" }
    }

    $atlasDir = Join-Path $target ".atlas"
    if (-not (Test-Path $atlasDir)) { New-Item -ItemType Directory -Path $atlasDir -Force | Out-Null }
    $lockPath = Join-Path $atlasDir "manifest.lock.json"

    # Emit the lock file byte-for-byte compatible with install.sh (2-space indent,
    # same key order and boolean policy block; version quoted as a string).
    $lock = @"
{
  "atlasLockVersion": "1",
  "recipe": "$recipe",
  "layers": [
    { "name": "base", "version": "$layerVersion" }
  ],
  "installedAt": "$stamp",
  "policy": {
    "copyOnly": true,
    "symlinks": false,
    "globalInstalls": false,
    "apiKeys": false,
    "mcp": false,
    "dependencyInstalls": false
  },
  "backupDir": ".atlas/backups/$stamp"
}
"@
    # Write UTF-8 without BOM so the file matches the shell installer's output.
    [System.IO.File]::WriteAllText($lockPath, ($lock -replace "`r`n", "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-Host ""
    Write-Host "  wrote: .atlas/manifest.lock.json"

    Write-Host ""
    Write-Host "Running setup evals (atlas verify)..."
    Write-Host ""
    $verify = Join-Path $target ".atlas\evals\verify.py"
    & $script:Py $verify $target
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Error "install: setup evals reported failures (see above)."
        exit 1
    }
    Write-Host ""
    Write-Host "Atlas base installed. Audit it: docs/atlas/audit.md"
}

# --- verify ------------------------------------------------------------------
function Cmd-Verify {
    param([string[]]$Argv)
    $target = if ($Argv.Count -ge 1 -and $Argv[0]) { $Argv[0] } else { (Get-Location).Path }
    $verify = Join-Path $target ".atlas\evals\verify.py"
    if (-not (Test-Path $verify)) {
        Die "no Atlas install found at $target (run: atlas install --recipe base)"
    }
    & $script:Py $verify $target
    exit $LASTEXITCODE
}

# --- audit (PowerShell port of cmd_audit) ------------------------------------
function Cmd-Audit {
    param([string[]]$Argv)
    $target = if ($Argv.Count -ge 1 -and $Argv[0]) { $Argv[0] } else { (Get-Location).Path }
    $atlasDir = Join-Path $target ".atlas"
    if (-not (Test-Path $atlasDir -PathType Container)) { Die "no Atlas install found at $target" }
    $target = (Resolve-Path $target).Path
    Write-Output "== Atlas install at $target =="

    $lock = Join-Path $target ".atlas\manifest.lock.json"
    if (Test-Path $lock) {
        Write-Output "-- manifest.lock.json --"
        Write-Output ((Get-Content -Raw -Path $lock).TrimEnd("`r", "`n"))
    } else {
        Write-Output "WARNING: .atlas/manifest.lock.json missing (install may be incomplete or hand-edited)"
    }

    # Gather installed files across the agent/config trees, excluding backups.
    $roots = @(".atlas", ".claude", ".codex", ".agents") | ForEach-Object { Join-Path $target $_ }
    $allFiles = @()
    foreach ($r in $roots) {
        if (Test-Path $r) {
            $allFiles += Get-ChildItem -Path $r -Recurse -File -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -notmatch '[\\/]\.atlas[\\/]backups[\\/]' }
        }
    }
    # Normalize to forward-slash repo-relative paths for stable matching/printing.
    $prefix = $target.TrimEnd('\', '/')
    $rel = $allFiles | ForEach-Object {
        $_.FullName.Substring($prefix.Length).TrimStart('\', '/').Replace('\', '/')
    }

    # Anchor with (^|/) so repo-relative paths (no leading slash) still match --
    # the shell audit greps absolute paths, which always have a leading slash.
    $skills  = $rel | Where-Object { $_ -match '(^|/)skills/[^/]+/SKILL\.md$' } | Sort-Object
    $agents  = $rel | Where-Object { $_ -match '(^|/)\.claude/agents/.*\.md$' } | Sort-Object
    $scripts = $rel | Where-Object { $_ -match '(^|/)\.atlas/scripts/.*\.py$' } | Sort-Object

    Write-Output "-- summary --"
    Write-Output "  installed files: $($rel.Count)"
    Write-Output "  skills detected: $($skills.Count)"
    Write-Output "  agents detected: $($agents.Count)"
    Write-Output "  scripts detected: $($scripts.Count)"

    Write-Output "-- detected skills --"
    if ($skills.Count) { $skills | ForEach-Object { Write-Output "$_" } } else { Write-Output "  (none found)" }

    Write-Output "-- detected agents --"
    if ($agents.Count) { $agents | ForEach-Object { Write-Output "$_" } } else { Write-Output "  (none found)" }

    Write-Output "-- detected scripts --"
    if ($scripts.Count) { $scripts | ForEach-Object { Write-Output "$_" } } else { Write-Output "  (none found)" }

    Write-Output "-- expected-file check --"
    $missing = 0
    foreach ($f in @("CLAUDE.md", "AGENTS.md", ".claude/settings.json", ".codex/config.toml",
                     ".atlas/scripts/guard_precommand.py", ".atlas/evals/verify.py")) {
        if (-not (Test-Path (Join-Path $target $f))) {
            Write-Output "  WARNING: expected file missing: $f"
            $missing++
        }
    }
    if ($missing -eq 0) { Write-Output "  all core expected files present" }

    Write-Output "-- local override check --"
    $backupsRoot = Join-Path $target ".atlas\backups"
    if (Test-Path $backupsRoot) {
        $nBackups = (Get-ChildItem -Path $backupsRoot -Directory -ErrorAction SilentlyContinue |
            Measure-Object).Count
        if ($nBackups -gt 0) {
            Write-Output "  NOTE: $nBackups backup snapshot(s) present under .atlas/backups/ --"
            Write-Output "  this repo had pre-existing or previously-installed files overwritten."
            Write-Output "  Diff a backup against the current file if you suspect a local edit was lost."
        } else {
            Write-Output "  no backups present (no overwrite has occurred yet)"
        }
    }

    Write-Output "-- guard patterns (read the source: .atlas/scripts/guard_precommand.py) --"
    Write-Output "See docs/atlas/safety-policy.md and docs/atlas/audit.md."
}

# --- context / doctor / evidence / handoff / update (Python passthrough) -----
function Cmd-Passthrough {
    param([string]$ScriptName, [string[]]$Argv, [switch]$UpdateStyle, [switch]$ForwardStdin)
    $scriptPath = Join-Path $ScriptDir $ScriptName
    if ($UpdateStyle) {
        # atlas_update.py needs --source; DIR is positional and defaults to cwd.
        $split = Split-DirAndFlags -InputArgv $Argv
        $py = @("--source", $BaseLayer, $split.Dir) + $split.Flags
        Invoke-Py -Script $scriptPath -Argv $py -ForwardStdin:$ForwardStdin
    } else {
        $split = Split-DirAndFlags -InputArgv $Argv
        $py = @($split.Dir) + $split.Flags
        Invoke-Py -Script $scriptPath -Argv $py -ForwardStdin:$ForwardStdin
    }
}

# --- doctor (positional DIR only) --------------------------------------------
function Cmd-Doctor {
    param([string[]]$Argv)
    $target = if ($Argv.Count -ge 1 -and $Argv[0]) { $Argv[0] } else { (Get-Location).Path }
    Invoke-Py -Script (Join-Path $ScriptDir "atlas_doctor.py") -Argv @($target)
}

# --- short flow: start / check / done ----------------------------------------
# Thin wrappers over atlas_flow.py. Default the target to cwd and forward the
# rest of the arguments. `check` may run and read piped test output, so it
# forwards stdin like `evidence` does.
function Cmd-Flow {
    param([string]$Sub, [string[]]$Argv, [switch]$ForwardStdin)
    $target = (Get-Location).Path
    $py = @($Sub, $target) + $Argv
    Invoke-Py -Script (Join-Path $ScriptDir "atlas_flow.py") -Argv $py -ForwardStdin:$ForwardStdin
}

# --- main --------------------------------------------------------------------
$script:Py = Find-Python

if (-not $Command) { Cmd-List; exit 0 }
if ($null -eq $Rest) { $Rest = @() }

switch ($Command) {
    # short flow
    "start"    { Cmd-Flow -Sub "start" -Argv $Rest }
    "check"    { Cmd-Flow -Sub "check" -Argv $Rest -ForwardStdin }
    "done"     { Cmd-Flow -Sub "done"  -Argv $Rest }
    # full commands
    "install"  { Cmd-Install  -Argv $Rest }
    "verify"   { Cmd-Verify   -Argv $Rest }
    "list"     { Cmd-List }
    "audit"    { Cmd-Audit    -Argv $Rest }
    "doctor"   { Cmd-Doctor   -Argv $Rest }
    "context"  { Cmd-Passthrough -ScriptName "atlas_context.py"  -Argv $Rest }
    "evidence" { Cmd-Passthrough -ScriptName "atlas_evidence.py" -Argv $Rest -ForwardStdin }
    "handoff"  { Cmd-Passthrough -ScriptName "atlas_handoff.py"  -Argv $Rest }
    "update"   { Cmd-Passthrough -ScriptName "atlas_update.py"   -Argv $Rest -UpdateStyle }
    { $_ -in @("-h", "--help", "help") } {
        Write-Output "usage: atlas {start `"task`"|check|done|install --recipe base|verify|list|audit|doctor|context|evidence|handoff|update} [DIR]"
    }
    default { Die "unknown command: $Command (try: atlas.ps1 --help)" }
}
