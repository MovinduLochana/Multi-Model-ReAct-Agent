# ==============================================================================
# Ashen Era Lore Master — Full-Stack Launcher (FastAPI + Next.js 16)
# ==============================================================================

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "     ASHEN ERA LORE MASTER -- FULL STACK LAUNCHER" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

# 1. Start FastAPI Backend in background
$PythonExe = Join-Path $ScriptDir "code\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Host "[ERROR] Python venv not found at code\.venv\Scripts\python.exe" -ForegroundColor Red
    exit 1
}

Write-Host "[1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProcess = Start-Process -FilePath $PythonExe -ArgumentList "-m uvicorn api:app --host 127.0.0.1 --port 8000" -WorkingDirectory (Join-Path $ScriptDir "code") -PassThru

# 2. Start Next.js Frontend
Write-Host "[2/2] Starting Next.js Frontend on http://localhost:3000 ..." -ForegroundColor Green
Set-Location (Join-Path $ScriptDir "web")

# Launch browser after a 2-second warm-up
Start-Process "http://localhost:3000"

try {
    bun run dev
} finally {
    Write-Host "`nStopping FastAPI Backend (PID: $($BackendProcess.Id))..." -ForegroundColor Yellow
    Stop-Process -Id $BackendProcess.Id -Force -ErrorAction SilentlyContinue
}