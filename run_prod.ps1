# Ashen Era Lore Master - Production Launcher
# SLIIT Codefest 2026 AI Challenge

param (
    [switch]$Rebuild,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$CodeDir = Join-Path $ScriptDir "code"
$WebDir = Join-Path $ScriptDir "web"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "     ASHEN ERA LORE MASTER - PRODUCTION LAUNCHER" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. Resolve Python Interpreter
$PythonExe = Join-Path $CodeDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
}

if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
    Write-Host "[ERROR] Python interpreter could not be located in $PythonExe or PATH." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Using Python: $PythonExe" -ForegroundColor Green

# 2. Check / Build Frontend
$NextBuildDir = Join-Path $WebDir ".next"
if ($Rebuild -or -not (Test-Path $NextBuildDir)) {
    Write-Host "[INFO] Building Next.js production bundle..." -ForegroundColor Yellow
    Push-Location $WebDir
    try {
        bun run build
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[ERROR] Next.js build failed." -ForegroundColor Red
            exit 1
        }
        Write-Host "[OK] Next.js build complete." -ForegroundColor Green
    }
    finally {
        Pop-Location
    }
} else {
    Write-Host "[OK] Production build exists (.next)." -ForegroundColor Green
}

# 3. Clean up any existing processes on ports 8000 / 3000
function Stop-PortProcess([int]$Port) {
    $conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($conn in $conns) {
        $pidToKill = $conn.OwningProcess
        if ($pidToKill -gt 0) {
            Write-Host "[INFO] Stopping existing process $pidToKill on port $Port..." -ForegroundColor Gray
            Stop-Process -Id $pidToKill -Force -ErrorAction SilentlyContinue
        }
    }
}

Stop-PortProcess -Port $BackendPort
Stop-PortProcess -Port $FrontendPort

# 4. Launch FastAPI Backend
Write-Host "[INFO] Starting FastAPI Backend on http://127.0.0.1:$BackendPort ..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $CodeDir `
    -PassThru

# 5. Launch Next.js Production Server
Write-Host "[INFO] Starting Next.js Production Server on http://localhost:$FrontendPort ..." -ForegroundColor Yellow
$frontendProcess = Start-Process -FilePath "bun" `
    -ArgumentList "next", "start", "-p", "$FrontendPort" `
    -WorkingDirectory $WebDir `
    -PassThru

# 6. Wait for Services to become healthy
Write-Host "[INFO] Waiting for services to initialize..." -ForegroundColor Gray

$backendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/api/health" -Method Get -TimeoutSec 2 -ErrorAction Stop
        if ($res.status -eq "healthy") {
            $backendReady = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 800
    }
}

if ($backendReady) {
    Write-Host "[OK] FastAPI Backend is ONLINE (200 OK)" -ForegroundColor Green
} else {
    Write-Host "[WARN] FastAPI Backend took longer than expected to report healthy." -ForegroundColor Yellow
}

$frontendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $res = Invoke-WebRequest -Uri "http://localhost:$FrontendPort" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        if ($res.StatusCode -eq 200) {
            $frontendReady = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 800
    }
}

if ($frontendReady) {
    Write-Host "[OK] Next.js Frontend is ONLINE (http://localhost:$FrontendPort)" -ForegroundColor Green
} else {
    Write-Host "[WARN] Next.js Frontend took longer than expected to respond." -ForegroundColor Yellow
}

# 7. Open Browser
Write-Host ""
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  Web UI: http://localhost:$FrontendPort" -ForegroundColor Green
Write-Host "  FastAPI Docs: http://127.0.0.1:$BackendPort/docs" -ForegroundColor Green
Write-Host "  Press Ctrl+C to terminate both servers." -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host ""

Start-Process "http://localhost:$FrontendPort"

try {
    while ($true) {
        if ($backendProcess.HasExited) {
            Write-Host "[WARN] Backend process exited unexpectedly." -ForegroundColor Red
            break
        }
        if ($frontendProcess.HasExited) {
            Write-Host "[WARN] Frontend process exited unexpectedly." -ForegroundColor Red
            break
        }
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host "`n[INFO] Shutting down production services..." -ForegroundColor Yellow
    if ($backendProcess -and -not $backendProcess.HasExited) {
        Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($frontendProcess -and -not $frontendProcess.HasExited) {
        Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    Stop-PortProcess -Port $BackendPort
    Stop-PortProcess -Port $FrontendPort
    Write-Host "[OK] All services stopped cleanly." -ForegroundColor Green
}
