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

Write-Host "Local API requires a session token. After startup open:"
Write-Host "  http://127.0.0.1:8010/?variant=b#token=<contents of %LOCALAPPDATA%\AI Auditor\session_token.txt>"
Write-Host "Desktop launcher (dist\AI Auditor.exe) opens the token URL automatically."

& $VenvPython -m uvicorn main:app --host 127.0.0.1 --port 8010 --reload
