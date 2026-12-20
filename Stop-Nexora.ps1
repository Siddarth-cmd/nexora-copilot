. "$PSScriptRoot\Nexora-Tools.ps1"
& $python $entry --stop
if ($LASTEXITCODE) { throw "Shutdown failed. No unrelated process was stopped." }
Write-Output "Nexora stopped or already inactive."
