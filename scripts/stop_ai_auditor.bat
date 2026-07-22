@echo off
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8010 ^| findstr LISTENING') do (
    echo Stopping AI Auditor server on port 8010, PID %%a
    taskkill /PID %%a /F >nul 2>nul
)
exit /b 0
