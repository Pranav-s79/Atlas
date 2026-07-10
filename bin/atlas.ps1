<#
.SYNOPSIS
  Compatibility shim for an ATLAS source checkout.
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
$AtlasRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$Python = $null
foreach ($Candidate in @("python", "py", "python3")) {
    if (-not (Get-Command $Candidate -ErrorAction SilentlyContinue)) { continue }
    try {
        & $Candidate --version *> $null
        if ($LASTEXITCODE -eq 0) { $Python = $Candidate; break }
    } catch {}
}
if (-not $Python) { Write-Error "atlas: no working Python 3 found"; exit 1 }

$OldPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = if ($OldPythonPath) { "$AtlasRoot;$OldPythonPath" } else { $AtlasRoot }
try {
    $ArgumentFile = [System.IO.Path]::GetTempFileName()
    $AtlasArguments = @($Command) + @($Rest) | Where-Object { $null -ne $_ -and $_ -ne "" }
    $Json = ConvertTo-Json -InputObject @($AtlasArguments) -Compress
    [System.IO.File]::WriteAllText($ArgumentFile, $Json, (New-Object System.Text.UTF8Encoding($false)))
    $PipedText = ((@($PipelineInput) + @($input)) | Out-String)
    try {
        if ($PipedText -and $PipedText.Trim()) {
            $PipedText | & $Python -m atlas_cli._powershell_bridge $ArgumentFile
        } else {
            # Pipe an empty pipeline instead of inheriting this shell's stdin:
            # an inherited handle that never closes makes the CLI's stdin read
            # block forever under CI/automation. The empty pipe closes at once
            # (PowerShell may emit only a UTF-8 BOM, which the CLI strips).
            @() | & $Python -m atlas_cli._powershell_bridge $ArgumentFile
        }
        exit $LASTEXITCODE
    } finally {
        Remove-Item -LiteralPath $ArgumentFile -Force -ErrorAction SilentlyContinue
    }
} finally {
    $env:PYTHONPATH = $OldPythonPath
}
