@echo off
setlocal

for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8010 ^| findstr LISTENING') do (
    echo Stopping old AI Auditor server on port 8010, PID %%a
    taskkill /PID %%a /F >nul 2>nul
)

cd /d "C:\ai_auditor\python_backend"
start "AI Auditor Server" cmd /k "venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8010"
start "" "http://127.0.0.1:8010/?variant=b"
exit /b 0
