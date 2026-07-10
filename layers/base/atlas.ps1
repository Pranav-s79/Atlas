<#
  Atlas launcher shim (installed at your repo root).
  Just forwards to .atlas\atlas.ps1 so you can run, from this folder:

    .\atlas.ps1 start "Describe the task"
    .\atlas.ps1 check
    .\atlas.ps1 done

  See .atlas\atlas.ps1 for the full command list. Safe to delete if you prefer
  calling .\.atlas\atlas.ps1 directly.
#>
& (Join-Path $PSScriptRoot ".atlas\atlas.ps1") @args
exit $LASTEXITCODE
