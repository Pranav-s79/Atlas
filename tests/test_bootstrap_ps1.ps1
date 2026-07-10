<#
.SYNOPSIS
  Offline validation of bootstrap.ps1's extract-and-install path.

.DESCRIPTION
  The PowerShell counterpart to tests/test_curl_bootstrap.sh. It builds a local
  zip of the current Atlas checkout, then drives the same extract -> locate
  CLI -> copy-only install path that bootstrap.ps1 performs after a download,
  without any network access. Proves that a bootstrapped archive installs the
  base layer into a fresh target.

.PARAMETER WorkDir
  Scratch directory for the test. Defaults to a unique temp directory.
#>
[CmdletBinding()]
param(
    [string]$WorkDir = (Join-Path ([System.IO.Path]::GetTempPath()) ("atlas-boot-test-" + [System.Guid]::NewGuid().ToString("N")))
)
$ErrorActionPreference = "Stop"

$AtlasRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (Test-Path $WorkDir) { Remove-Item $WorkDir -Recurse -Force }
New-Item -ItemType Directory -Path $WorkDir -Force | Out-Null

try {
    # 1. Build a zip whose single top-level folder mirrors a GitHub source archive.
    $stage   = Join-Path $WorkDir "stage"
    $srcName = "Atlas-local"
    $srcDir  = Join-Path $stage $srcName
    New-Item -ItemType Directory -Path $srcDir -Force | Out-Null
    # Copy the checkout, excluding .git and any local backups/artifacts.
    Copy-Item -Path (Join-Path $AtlasRoot "*") -Destination $srcDir -Recurse -Force `
        -Exclude @(".git")
    $zip = Join-Path $WorkDir "atlas.zip"
    Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zip -Force

    # 2. Extract exactly as bootstrap.ps1 does.
    $extract = Join-Path $WorkDir "extract"
    New-Item -ItemType Directory -Path $extract -Force | Out-Null
    Expand-Archive -Path $zip -DestinationPath $extract -Force
    $root = Get-ChildItem -Path $extract -Directory | Select-Object -First 1
    if (-not $root) { Write-Error "FAIL: archive did not contain a source directory"; exit 1 }

    $launcher = Join-Path $root.FullName "bin\atlas.ps1"
    if (-not (Test-Path $launcher)) { Write-Error "FAIL: extracted archive has no bin\atlas.ps1"; exit 1 }

    # 3. Install into a fresh target from the extracted CLI.
    $target = Join-Path $WorkDir "target"
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    & $launcher install --recipe base --target $target | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Error "FAIL: install exited $LASTEXITCODE"; exit 1 }

    # 4. Assert the base layer landed with the expected pinned version.
    $lock = Join-Path $target ".atlas\manifest.lock.json"
    $verify = Join-Path $target ".atlas\evals\verify.py"
    if (-not (Test-Path $lock))   { Write-Error "FAIL: manifest.lock.json missing"; exit 1 }
    if (-not (Test-Path $verify)) { Write-Error "FAIL: verify.py missing"; exit 1 }
    $version = (Get-Content -Raw -Path $lock | ConvertFrom-Json).layers[0].version
    $expected = (Get-Content -Raw -Path (Join-Path $AtlasRoot "layers\base\manifest.json") | ConvertFrom-Json).version
    if ($version -ne $expected) {
        Write-Error "FAIL: installed version '$version' != source '$expected'"; exit 1
    }

    Write-Host "PASS: bootstrap.ps1 extract-and-install path installed base layer v$version"
    Write-Host "test_bootstrap_ps1: ALL CHECKS PASSED"
} finally {
    Remove-Item $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
}
