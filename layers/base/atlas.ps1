<#
  ATLAS launcher shim (installed at your repo root).
  Forwards to the packaged native CLI through .atlas\atlas.ps1:

    .\atlas.ps1 task start "Describe the task"
    .\atlas.ps1 task status
    .\atlas.ps1 task finish --test-results tests.log

  See .atlas\atlas.ps1 for the full command list. Safe to delete if you prefer
  calling .\.atlas\atlas.ps1 directly.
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
$AtlasArguments = @($Command) + @($Rest) | Where-Object { $null -ne $_ -and $_ -ne "" }
$PipedText = ((@($PipelineInput) + @($input)) | Out-String)
if ($PipedText -and $PipedText.Trim()) {
    $PipedText | & (Join-Path $PSScriptRoot ".atlas\atlas.ps1") @AtlasArguments
} else {
    & (Join-Path $PSScriptRoot ".atlas\atlas.ps1") @AtlasArguments
}
exit $LASTEXITCODE
