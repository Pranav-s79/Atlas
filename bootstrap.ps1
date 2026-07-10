<#
.SYNOPSIS
  Atlas remote bootstrap for Windows PowerShell (5.1) and PowerShell 7+.

.DESCRIPTION
  The PowerShell counterpart to bootstrap.sh. Downloads an Atlas source archive
  into a temporary directory, then invokes the unchanged copy-only installer
  (bin\atlas.ps1) from that archive. No sudo, global installs, dependencies,
  API keys, or MCP configuration.

  It downloads the GitHub .zip source archive and extracts it with the built-in
  Expand-Archive, so it needs neither curl nor tar -- only PowerShell and a
  working Python 3 (which the installer requires).

.PARAMETER Target
  Existing target repository to install Atlas into. Defaults to the current
  directory.

.PARAMETER Ref
  GitHub ref to fetch: a branch (refs/heads/main), tag (refs/tags/vX.Y.Z), or
  commit SHA. Defaults to $env:ATLAS_REF or refs/heads/main.

.EXAMPLE
  .\bootstrap.ps1 -Target C:\path\to\your\repo

.EXAMPLE
  .\bootstrap.ps1 -Target C:\path\to\your\repo -Ref refs/tags/v1.0.0

.NOTES
  Atlas does not recommend piping a downloaded script straight into execution.
  Review the downloaded script, and prefer a fixed tag or commit when
  repeatability matters.
#>
[CmdletBinding()]
param(
    [string]$Target = (Get-Location).Path,
    [string]$Ref = $(if ($env:ATLAS_REF) { $env:ATLAS_REF } else { "refs/heads/main" })
)

$ErrorActionPreference = "Stop"
$Repo = "Pranav-s79/Atlas"

function Die([string]$msg) {
    Write-Error "atlas bootstrap: $msg"
    exit 1
}

# --- Validate inputs (parity with bootstrap.sh's ref allowlist) --------------
if (-not (Test-Path $Target -PathType Container)) { Die "target directory not found: $Target" }
$Target = (Resolve-Path $Target).Path

if ([string]::IsNullOrEmpty($Ref) -or $Ref -match '\.\.' -or $Ref -notmatch '^[A-Za-z0-9._/-]+$') {
    Die "unsafe GitHub ref: $Ref"
}

# --- Prefer TLS 1.2 on Windows PowerShell 5.1 (7+ negotiates automatically) ---
try {
    [Net.ServicePointManager]::SecurityProtocol =
        [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {
    # Older/newer runtimes may not expose this; the request below still tries.
}

# --- Work in a throwaway temp directory, cleaned up on exit ------------------
$Tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("atlas-bootstrap-" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Tmp -Force | Out-Null

try {
    $Archive = Join-Path $Tmp "atlas.zip"
    $Extract = Join-Path $Tmp "extract"
    $Url = "https://github.com/$Repo/archive/$Ref.zip"

    Write-Host "Atlas bootstrap"
    Write-Host "  archive: $Url"
    Write-Host "  target: $Target"
    Write-Host "  policy: download source archive, then copy-only install"

    try {
        # -UseBasicParsing keeps this working on stock Windows PowerShell 5.1
        # without Internet Explorer's engine being configured.
        Invoke-WebRequest -Uri $Url -OutFile $Archive -UseBasicParsing
    } catch {
        Die "download failed: $($_.Exception.Message)"
    }
    if (-not (Test-Path $Archive)) { Die "download failed" }

    New-Item -ItemType Directory -Path $Extract -Force | Out-Null
    try {
        Expand-Archive -Path $Archive -DestinationPath $Extract -Force
    } catch {
        Die "archive extraction failed: $($_.Exception.Message)"
    }

    # GitHub zip archives contain a single top-level "<repo>-<ref>" directory.
    $srcRoot = Get-ChildItem -Path $Extract -Directory | Select-Object -First 1
    if (-not $srcRoot) { Die "archive did not contain a source directory" }

    $launcher = Join-Path $srcRoot.FullName "bin\atlas.ps1"
    if (-not (Test-Path $launcher)) { Die "archive does not contain the Atlas PowerShell CLI (bin\atlas.ps1)" }

    & $launcher install --recipe base --target $Target
    exit $LASTEXITCODE
} finally {
    Remove-Item -Path $Tmp -Recurse -Force -ErrorAction SilentlyContinue
}
