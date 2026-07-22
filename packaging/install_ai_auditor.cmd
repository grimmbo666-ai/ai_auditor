@echo off
setlocal

set "APP_DIR=%LOCALAPPDATA%\Programs\AI Auditor"
set "APP_EXE=%APP_DIR%\AI Auditor.exe"

if not exist "%APP_DIR%" mkdir "%APP_DIR%"
copy /Y "%~dp0AI Auditor.exe" "%APP_EXE%" >nul

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_shortcuts.ps1" -AppExe "%APP_EXE%"

start "" "%APP_EXE%"
exit /b 0
