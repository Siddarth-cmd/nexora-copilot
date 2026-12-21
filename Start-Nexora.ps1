param([switch]$Open, [switch]$Rebuild, [switch]$KeepAlive, [switch]$Foreground)
. "$PSScriptRoot\Nexora-Tools.ps1"
$url = "http://127.0.0.1:18080"
if (Test-NexoraReady) {
    Write-Output "Already running at $url"
} else {
    foreach ($tool in "postgres","initdb","pg_ctl") {
        if (!(Test-Path "$env:NEXORA_PG_BIN\$tool.exe")) { throw "Set NEXORA_PG_BIN to PostgreSQL bin directory" }
    }
    & $python -c "import asyncpg, alembic, uvicorn, fastapi, jwt, docx, pymupdf; from zoneinfo import ZoneInfo; ZoneInfo('Asia/Kolkata')"
    if ($LASTEXITCODE) { throw "Check backend dependencies" }
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect("127.0.0.1",18080) } catch [System.Net.Sockets.SocketException] {}
    $busy = $client.Connected
    $client.Dispose()
    if ($busy) {
        throw "Port 18080 in use. Check existing service with Check-Nexora.ps1"
    }
    $marker = "$frontend\dist\.local-build-18080"
    if ($Rebuild -or !(Test-Path $marker) -or !(Test-Path "$frontend\dist\index.html")) {
        Push-Location $frontend
        try {
            if (!(Test-Path "node_modules\.bin\vite.cmd")) { throw "Run npm ci in frontend first" }
            & cmd.exe /d /c "set VITE_API_BASE_URL=$url&&set VITE_SUPABASE_URL=$url&&set VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_local_only&&npm run build"
            if ($LASTEXITCODE) { throw "Local build failed" }
            Set-Content $marker "desktop"
        } finally { Pop-Location }
    }
    New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
    $log = Join-Path $dataDir "launcher.log"
    if ($Foreground) {
        Write-Output "Running backend in foreground. Use Stop Nexora in a second CMD."
        & $python -u $entry
        if ($LASTEXITCODE) { throw "Foreground backend exited with code $LASTEXITCODE." }
        return
    }
    $workerId = & $python $entry --background
    if ($LASTEXITCODE -or "$workerId" -notmatch '^[0-9]+$') { throw "Cannot start desktop process" }
    $worker = Get-Process -Id ([int]$workerId) -ErrorAction SilentlyContinue
    if ($worker) { $null = $worker.Handle } # Retain exit status for early failure diagnostics.
    $deadline = [DateTime]::UtcNow.AddSeconds(180)
    $lastStage = ""
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        $state = Get-NexoraStartupState
        if ($state -and $state.pid -eq [int]$workerId -and $state.stage -ne $lastStage) {
            $lastStage = $state.stage
            Write-Output "Starting Nexora: $lastStage"
        }
        if (!$worker -or $worker.HasExited) {
            $exitCode = "unavailable"
            try { if ($worker -and $null -ne $worker.ExitCode) { $exitCode = $worker.ExitCode } } catch {}
            Show-NexoraStartupState
            throw "Startup worker exited before readiness (exit code $exitCode)."
        }
        if (Test-NexoraReady) { $ready = $true; break }
        Start-Sleep -Milliseconds 500
    }
    if (!$ready) {
        Show-NexoraStartupState
        & $python $entry --stop
        throw "Readiness deadline reached. Startup cancellation requested. See launcher.log."
    }
    Write-Output "Ready at $url (PID $($worker.Id))"
}
if ($Open) {
    try { Start-Process "$url/login" -ErrorAction Stop }
    catch { Write-Warning "Browser launch unavailable. Open $url/login manually. Nexora will remain running." }
}

if ($KeepAlive) {
    Write-Output "Nexora will stay attached to this launcher. Use Stop Nexora to shut down cleanly."
    while (Test-NexoraReady) {
        Start-Sleep -Seconds 5
    }
    Write-Output "Nexora has stopped or is no longer reachable. Run Check Nexora for diagnostics."
}


