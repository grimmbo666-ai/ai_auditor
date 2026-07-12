$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendPath = Join-Path $ProjectRoot "python_backend"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment (.venv) not found." -ForegroundColor Red
    Write-Host "Create it with: python -m venv .venv" -ForegroundColor Yellow
    exit 1
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Starting AI Auditor Backend..." -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan

Set-Location $BackendPath

& $VenvPython -m uvicorn app.main:app --reload
