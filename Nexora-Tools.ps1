$ErrorActionPreference = "Stop"
$workspace = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $PSScriptRoot "backend"
$frontend = Join-Path $PSScriptRoot "frontend"
$entry = Join-Path $backend "local_workspace.py"
if (!(Test-Path $entry) -or !(Test-Path "$frontend\package.json")) { throw "Incomplete Nexora checkout" }
if ($env:APP_ENV -and $env:APP_ENV -notin @("development","test")) { throw "Desktop mode is for development and test only" }
$dataName = if ($env:APP_ENV -eq "test") { "phase1-local" } else { "student-local" }
$dataDir = Join-Path $workspace $dataName
$python = "$backend\.venv\Scripts\python.exe"
if (!(Test-Path $python)) { $python = "$workspace\av\Scripts\python.exe" }
if (!(Test-Path $python)) { throw "Install backend dependencies in backend\.venv first" }
if (!$env:NEXORA_PG_BIN) { $env:NEXORA_PG_BIN = "$workspace\package\native\bin" }
function Test-NexoraReady {
    if (!(Test-Path "$dataDir\instance")) { return $false }
    try {
        $url = "http://127.0.0.1:18080"
        $identity = Invoke-RestMethod "$url/local/instance" -TimeoutSec 3
        if ($identity.id -ne (Get-Content "$dataDir/instance" -Raw)) { return $false }
        foreach ($path in "/api/v1/health","/api/v1/ready","/login") {
            $response = Invoke-WebRequest -UseBasicParsing "$url$path" -TimeoutSec 6
            if ($response.StatusCode -ne 200) { return $false }
        }
        return $true
    } catch { return $false }
}
function Get-NexoraStartupState {
    try {
        Get-Content (Join-Path $dataDir "startup-state.json") -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
    } catch { $null }
}
function Show-NexoraStartupState {
    $state = Get-NexoraStartupState
    if ($state) {
        Write-Output "Last startup stage: $($state.stage) (PID $($state.pid))"
        if ($state.db_port) { Write-Output "Local PostgreSQL port: $($state.db_port)" }
        if ($state.error) { Write-Output "Startup error: $($state.error)" }
    }
    Write-Output "Launcher log: $(Join-Path $dataDir 'launcher.log')"
    $pg = Get-ChildItem -LiteralPath $dataDir -Filter 'postgres-*.log' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($pg) { Write-Output "PostgreSQL log: $($pg.FullName)" }
}
