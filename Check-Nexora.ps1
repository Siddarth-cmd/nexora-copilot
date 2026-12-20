. "$PSScriptRoot\Nexora-Tools.ps1"
if (!(Test-NexoraReady)) {
    Write-Output "Expected local address: http://127.0.0.1:18080"
    if (!(Test-Path "$dataDir\instance")) { Write-Output "No active launcher identity in $dataDir" }
    try {
        $health = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:18080/api/v1/health" -TimeoutSec 3
        Write-Output "HTTP health responded $($health.StatusCode); database or instance check failed."
    } catch { Write-Output "HTTP health was unreachable. Start Nexora and keep its launcher open." }
    Show-NexoraStartupState
    throw "Check database and application logs in $dataDir"
}
Write-Output "Nexora ready. Instance, process, schema, database and frontend checks passed."

Push-Location (Join-Path $PSScriptRoot "backend")
try {
    & $python -m app.services.ocr_check
    if ($LASTEXITCODE -ne 0) { Write-Warning "Text-based resume uploads remain available." }
} finally { Pop-Location }


