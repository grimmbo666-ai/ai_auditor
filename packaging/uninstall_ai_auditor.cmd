@echo off
setlocal

set "APP_DIR=%LOCALAPPDATA%\Programs\AI Auditor"
set "RUNTIME_DIR=%LOCALAPPDATA%\AI Auditor"
set "DESKTOP_LINK=%USERPROFILE%\Desktop\AI Auditor.lnk"
set "ONEDRIVE_DESKTOP_LINK=%USERPROFILE%\OneDrive\Desktop\AI Auditor.lnk"
set "START_MENU_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\AI Auditor"
set "CLEANUP_SCRIPT=%TEMP%\ai_auditor_uninstall_%RANDOM%%RANDOM%.cmd"

if /I "%~1"=="--help" goto :help
if /I "%~1"=="/help" goto :help
if /I "%~1"=="/?" goto :help

pushd "%TEMP%" >nul 2>nul
taskkill /IM "AI Auditor.exe" /F >nul 2>nul

(
    echo @echo off
    echo ping 127.0.0.1 -n 2 ^>nul
    echo if exist "%DESKTOP_LINK%" del /F /Q "%DESKTOP_LINK%" ^>nul 2^>nul
    echo if exist "%ONEDRIVE_DESKTOP_LINK%" del /F /Q "%ONEDRIVE_DESKTOP_LINK%" ^>nul 2^>nul
    echo if exist "%START_MENU_DIR%" rmdir /S /Q "%START_MENU_DIR%" ^>nul 2^>nul
    echo if exist "%APP_DIR%" rmdir /S /Q "%APP_DIR%" ^>nul 2^>nul
    if /I "%~1"=="--remove-data" echo if exist "%RUNTIME_DIR%" rmdir /S /Q "%RUNTIME_DIR%" ^>nul 2^>nul
    echo del /F /Q "%%~f0" ^>nul 2^>nul
) > "%CLEANUP_SCRIPT%"

start "" /MIN "%CLEANUP_SCRIPT%"

echo AI Auditor has been removed.
if /I not "%~1"=="--remove-data" echo Runtime data was kept at: %RUNTIME_DIR%
exit /b 0

:help
echo Usage: uninstall_ai_auditor.cmd [--remove-data]
echo.
echo Removes AI Auditor app files and shortcuts for the current user.
echo By default runtime data is kept at: %RUNTIME_DIR%
echo Use --remove-data to remove runtime data as well.
exit /b 0
