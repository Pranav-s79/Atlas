<#
.SYNOPSIS
  Atlas -- in-repo launcher (installed copy). Run it from your repo root.

.DESCRIPTION
  This is the launcher that ships INTO a repo when Atlas is installed, so you
  do not need to clone Atlas or point at a long path. It dispatches to the
  Python scripts that live next to it in .atlas\scripts\.

  Short flow (recommended):
    .\atlas.ps1 start "Describe the task"   doctor + Dossier; remembers the task
    .\atlas.ps1 check                       auto-runs your tests -> evidence
    .\atlas.ps1 done                        writes the handoff

  Full commands (unchanged): doctor, context, evidence, handoff, audit,
  verify, update.

  Requires Python 3 on PATH (python / py / python3). No Git Bash needed.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Command,
    [Parameter(ValueFromPipeline = $true)]
    [string[]]$PipelineInput,
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"
$PipedText = ($input | Out-String)

# .atlas/ is this script's directory; scripts live under .atlas/scripts/.
$AtlasDir  = $PSScriptRoot
$ScriptDir = Join-Path $AtlasDir "scripts"
$Repo      = (Resolve-Path (Join-Path $AtlasDir "..")).Path

function Die([string]$m) { Write-Error "atlas: $m"; exit 1 }

function Find-Python {
    foreach ($c in @("python", "py", "python3")) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        try { $null = & $c --version 2>$null; if ($LASTEXITCODE -eq 0) { return $c } } catch {}
    }
    Die "no working Python 3 found (need python/py/python3 on PATH)"
}
$Py = Find-Python

if ($null -eq $Rest) { $Rest = @() }
if (-not $Command) {
    Write-Output "usage: atlas {start `"task`"|check|done|doctor|context|evidence|handoff|audit|verify|update}"
    exit 0
}

function Invoke-Script([string]$ScriptName, [string[]]$Argv, [switch]$ForwardStdin) {
    $path = Join-Path $ScriptDir $ScriptName
    if (-not (Test-Path $path)) { Die "missing $ScriptName (is Atlas fully installed?)" }
    if ($ForwardStdin -and $PipedText -and $PipedText.Trim()) {
        $tmp = [System.IO.Path]::GetTempFileName()
        [System.IO.File]::WriteAllText($tmp, $PipedText, (New-Object System.Text.UTF8Encoding($false)))
        try { Get-Content -Raw $tmp | & $Py $path @Argv } finally { Remove-Item $tmp -Force -ErrorAction SilentlyContinue }
    } else {
        & $Py $path @Argv
    }
    exit $LASTEXITCODE
}

switch ($Command) {
    # --- short flow ---
    "start"    { Invoke-Script "atlas_flow.py" (@("start", $Repo) + $Rest) }
    "check"    { Invoke-Script "atlas_flow.py" (@("check", $Repo) + $Rest) }
    "done"     { Invoke-Script "atlas_flow.py" (@("done", $Repo) + $Rest) }
    # --- full commands (dispatch straight to the scripts) ---
    "doctor"   { Invoke-Script "atlas_doctor.py"   (@($Repo) + $Rest) }
    "context"  { Invoke-Script "atlas_context.py"  (@($Repo) + $Rest) }
    "evidence" { Invoke-Script "atlas_evidence.py" (@($Repo) + $Rest) -ForwardStdin }
    "handoff"  { Invoke-Script "atlas_handoff.py"  (@($Repo) + $Rest) }
    "update"   { Invoke-Script "atlas_update.py"   (@("--source", $ScriptDir, $Repo) + $Rest) }
    "verify"   {
        $v = Join-Path $AtlasDir "evals\verify.py"
        if (-not (Test-Path $v)) { Die "verify.py not found" }
        & $Py $v $Repo; exit $LASTEXITCODE
    }
    "audit" {
        # audit is documented via docs; point users at the source launcher for
        # the full audit report, or read the manifest directly.
        $lock = Join-Path $AtlasDir "manifest.lock.json"
        if (Test-Path $lock) { Get-Content -Raw $lock | Write-Output }
        else { Write-Output "no .atlas/manifest.lock.json found" }
        exit 0
    }
    { $_ -in @("-h", "--help", "help") } {
        Write-Output "usage: atlas {start `"task`"|check|done|doctor|context|evidence|handoff|audit|verify|update}"
    }
    default { Die "unknown command: $Command (try: atlas --help)" }
}
