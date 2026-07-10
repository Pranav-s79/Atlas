<# Installed compatibility shim. The packaged Python CLI owns dispatch. #>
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
$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$Python = $null
foreach ($Candidate in @("python", "py", "python3")) {
    if (-not (Get-Command $Candidate -ErrorAction SilentlyContinue)) { continue }
    try {
        & $Candidate --version *> $null
        if ($LASTEXITCODE -eq 0) { $Python = $Candidate; break }
    } catch {}
}
if (-not $Python) { Write-Error "atlas: no working Python 3 found"; exit 1 }

$ArgumentFile = [System.IO.Path]::GetTempFileName()
$AtlasArguments = @($Command) + @($Rest) | Where-Object { $null -ne $_ -and $_ -ne "" }
$Forwarded = @("--repo", $Repo) + @($AtlasArguments)
$Json = ConvertTo-Json -InputObject $Forwarded -Compress
[System.IO.File]::WriteAllText($ArgumentFile, $Json, (New-Object System.Text.UTF8Encoding($false)))
try {
    $PipedText = ((@($PipelineInput) + @($input)) | Out-String)
    if ($PipedText -and $PipedText.Trim()) {
        $PipedText | & $Python -m atlas_cli._powershell_bridge $ArgumentFile
    } else {
        & $Python -m atlas_cli._powershell_bridge $ArgumentFile
    }
    exit $LASTEXITCODE
} finally {
    Remove-Item -LiteralPath $ArgumentFile -Force -ErrorAction SilentlyContinue
}
