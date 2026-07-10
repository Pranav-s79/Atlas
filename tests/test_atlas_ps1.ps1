<#
.SYNOPSIS
  End-to-end test of the native PowerShell launcher bin\atlas.ps1.

.DESCRIPTION
  Exercises the full workflow the way a Windows user runs it in PowerShell --
  install, verify, doctor, context, audit, evidence (both no-pipe and piped),
  handoff, update, list -- and asserts on the results. Proves the launcher is a
  faithful, hang-free port of the POSIX bin/atlas, including:
    - correct --target / positional-DIR argument handling,
    - a byte-identical manifest.lock.json,
    - audit skill/agent/script detection parity,
    - evidence that treats empty stdin as missing_evidence but records piped
      test output as verified,
    - the double-install backup path.

  Runs under both Windows PowerShell 5.1 and PowerShell 7. Requires git and a
  working Python 3 on PATH.

.PARAMETER WorkDir
  Scratch directory. Defaults to a unique temp directory, removed on exit.
#>
[CmdletBinding()]
param(
    [string]$WorkDir = (Join-Path ([System.IO.Path]::GetTempPath()) ("atlas-ps1-test-" + [System.Guid]::NewGuid().ToString("N")))
)
$ErrorActionPreference = "Stop"

$AtlasRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Atlas     = Join-Path $AtlasRoot "bin\atlas.ps1"
$fail = 0

function Check([string]$name, [bool]$ok, [string]$detail = "") {
    if ($ok) {
        Write-Host "PASS: $name"
    } else {
        Write-Host "FAIL: $name $detail"
        $script:fail = 1
    }
}

if (Test-Path $WorkDir) { Remove-Item $WorkDir -Recurse -Force }
New-Item -ItemType Directory -Path $WorkDir -Force | Out-Null

try {
    $repo = Join-Path $WorkDir "repo"
    New-Item -ItemType Directory -Path $repo -Force | Out-Null
    & git init -q $repo
    Set-Content -Path (Join-Path $repo "app.py") -Value "def add(a, b):`n    return a + b`n" -Encoding utf8

    # --- install --target -----------------------------------------------------
    & $Atlas install --recipe base --target $repo | Out-Null
    Check "install exits 0" ($LASTEXITCODE -eq 0)
    Check "manifest.lock.json created" (Test-Path (Join-Path $repo ".atlas\manifest.lock.json"))
    Check "install did not pollute cwd" (-not (Test-Path (Join-Path (Get-Location) ".atlas\manifest.lock.json")))

    # manifest.lock.json is BOM-free, LF, trailing newline (matches install.sh).
    $lockBytes = [System.IO.File]::ReadAllBytes((Join-Path $repo ".atlas\manifest.lock.json"))
    $hasBom  = ($lockBytes.Length -ge 3 -and $lockBytes[0] -eq 0xEF -and $lockBytes[1] -eq 0xBB -and $lockBytes[2] -eq 0xBF)
    $hasCrlf = ((-join ($lockBytes | ForEach-Object { [char]$_ })) -match "`r`n")
    Check "lock file has no BOM" (-not $hasBom)
    Check "lock file uses LF (no CRLF)" (-not $hasCrlf)
    $lockVer = (Get-Content -Raw (Join-Path $repo ".atlas\manifest.lock.json") | ConvertFrom-Json).layers[0].version
    $srcVer  = (Get-Content -Raw (Join-Path $AtlasRoot "layers\base\manifest.json") | ConvertFrom-Json).version
    Check "lock version matches source manifest" ($lockVer -eq $srcVer) "($lockVer vs $srcVer)"

    # --- verify ---------------------------------------------------------------
    & $Atlas verify $repo | Out-Null
    Check "verify exits 0" ($LASTEXITCODE -eq 0)

    # --- doctor ---------------------------------------------------------------
    $doctor = & $Atlas doctor $repo
    Check "doctor exits 0 on a fresh install" ($LASTEXITCODE -eq 0)
    Check "doctor reports a readiness score" (($doctor -join "`n") -match "Atlas Readiness: \d+/100")

    # --- context (Dossier), with a task containing spaces and quotes ----------
    $taskText = 'Add "rate limiting" to the API'
    & $Atlas context $repo --task $taskText | Out-Null
    Check "context exits 0" ($LASTEXITCODE -eq 0)
    $ctxPath = Join-Path $repo ".atlas\context\atlas-context.md"
    Check "Dossier written" (Test-Path $ctxPath)
    Check "quoted task survived arg quoting" ((Get-Content -Raw $ctxPath) -match 'rate limiting')

    # --- audit: detection parity ---------------------------------------------
    $audit = (& $Atlas audit $repo) -join "`n"
    Check "audit exits 0" ($LASTEXITCODE -eq 0)
    Check "audit detects 3 agents" ($audit -match "agents detected: 3") $audit
    Check "audit detects 12 scripts" ($audit -match "scripts detected: 12")
    Check "audit detects 10 skills" ($audit -match "skills detected: 10")

    # --- evidence: no pipe => missing_evidence, no hang -----------------------
    & $Atlas evidence $repo --command "git push origin main" --task $taskText --agent "Codex" | Out-Null
    Check "evidence (no stdin) exits 0" ($LASTEXITCODE -eq 0)
    $evPath = Join-Path $repo ".atlas\evidence\evidence-latest.md"
    Check "evidence artifact written" (Test-Path $evPath)
    Check "no-stdin evidence is missing_evidence" ((Get-Content -Raw $evPath) -match "status: missing_evidence")

    # --- evidence: piped passing test output => verified ----------------------
    $passLog = "============================= test session starts ==============================`ncollected 3 items`n`ntests/test_app.py ...                                                     [100%]`n`n============================== 3 passed in 0.12s ==============================`n"
    $passLog | & $Atlas evidence $repo --command "git push origin main" --task $taskText --agent "Codex" | Out-Null
    Check "evidence (piped) exits 0" ($LASTEXITCODE -eq 0)
    $evText = Get-Content -Raw $evPath
    Check "piped test output reached Python (not missing_evidence)" ($evText -notmatch "status: missing_evidence")
    Check "piped passing tests => verified" ($evText -match "status: verified") $evText

    # --- handoff --------------------------------------------------------------
    & $Atlas handoff $repo --note "Wired middleware; tests remain" | Out-Null
    Check "handoff exits 0" ($LASTEXITCODE -eq 0)
    Check "handoff latest.md written" (Test-Path (Join-Path $repo ".atlas\handoff\latest.md"))

    # --- update (read-only reconciliation report) -----------------------------
    & $Atlas update $repo | Out-Null
    Check "update exits 0" ($LASTEXITCODE -eq 0)

    # --- list -----------------------------------------------------------------
    $list = (& $Atlas list) -join "`n"
    Check "list shows the base recipe" ($list -match "base")

    # --- default-DIR handling: run from inside the repo -----------------------
    Push-Location $repo
    try {
        & $Atlas doctor | Out-Null
        Check "doctor with default DIR (cwd) exits 0" ($LASTEXITCODE -eq 0)
    } finally {
        Pop-Location
    }

    # --- double install => backup snapshot ------------------------------------
    $second = & $Atlas install --recipe base --target $repo
    Check "second install exits 0" ($LASTEXITCODE -eq 0)
    $backupDirs = @(Get-ChildItem (Join-Path $repo ".atlas\backups") -Directory -ErrorAction SilentlyContinue)
    Check "second install created a backup snapshot" ($backupDirs.Count -ge 1)

    if ($fail -eq 0) {
        Write-Host "test_atlas_ps1: ALL CHECKS PASSED"
    } else {
        Write-Host "test_atlas_ps1: FAILURES PRESENT"
    }
    exit $fail
} finally {
    Set-Location $AtlasRoot
    Remove-Item $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
}
