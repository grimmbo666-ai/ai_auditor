param(
    [switch]$Build
)

# AI Auditor - Windows security verification runner.
# Runs scripts\verify_windows_security.py (DPAPI + token/HTTP checks in a
# throwaway profile), then proves the code-signing gate: release mode must
# FAIL without a certificate, development mode must warn and skip.
# Add -Build to also run the full PyInstaller build afterwards.
# Exit code 0 = everything passed. Please copy the full console output.

$ErrorActionPreference = "Continue"
$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
$PyScript = Join-Path $ProjectRoot "scripts\verify_windows_security.py"
$SignScript = Join-Path $ProjectRoot "scripts\sign_windows_artifacts.ps1"

function Test-PythonImports([string]$File, [string[]]$PrefixArgs) {
    & $File @PrefixArgs -c "import fastapi, cryptography, httpx, reportlab, docx, pdfplumber, pypdfium2, openpyxl, multipart, requests, uvicorn" 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

$Launchers = @(
    @{ File = (Join-Path $ProjectRoot "python_backend\venv\Scripts\python.exe"); PrefixArgs = @() },
    @{ File = "py"; PrefixArgs = @("-3.12") },
    @{ File = "python"; PrefixArgs = @() }
)

$PythonFile = $null
$PythonArgs = @()
foreach ($launcher in $Launchers) {
    $exe = $launcher.File
    $exists = $false
    if (Test-Path $exe) { $exists = $true }
    elseif (Get-Command $exe -ErrorAction SilentlyContinue) { $exists = $true }
    if (-not $exists) { continue }
    if (Test-PythonImports $exe $launcher.PrefixArgs) {
        $PythonFile = $exe
        $PythonArgs = $launcher.PrefixArgs
        break
    }
}

if (-not $PythonFile) {
    Write-Host "No suitable Python found (backend dependencies are not installed there)." -ForegroundColor Red
    Write-Host "Create the project venv and install dependencies:"
    Write-Host "  python -m venv python_backend\venv"
    Write-Host "  python_backend\venv\Scripts\python.exe -m pip install --require-hashes -r python_backend\requirements.lock"
    Write-Host "  python_backend\venv\Scripts\python.exe -m pip install -r python_backend\requirements-dev.txt"
    Write-Host "Then re-run this script."
    exit 2
}

Write-Host "Using Python: $PythonFile $PythonArgs" -ForegroundColor DarkGray
Write-Host "`n=== 1/3 DPAPI + HTTP security checks ===" -ForegroundColor Cyan
& $PythonFile @PythonArgs $PyScript
$pyExit = $LASTEXITCODE

Write-Host "`n=== 2/3 Code-signing gate ===" -ForegroundColor Cyan
Remove-Item Env:AI_AUDITOR_SIGNING_PFX, Env:AI_AUDITOR_SIGNING_THUMBPRINT -ErrorAction SilentlyContinue

$env:AI_AUDITOR_REQUIRE_SIGNING = "1"
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SignScript -PortableExePath "dummy.exe"
$gateRequired = $LASTEXITCODE
if ($gateRequired -ne 0) {
    Write-Host "[PASS] release mode (REQUIRE_SIGNING=1) fails without a certificate" -ForegroundColor Green
} else {
    Write-Host "[FAIL] release mode must fail without a certificate, but exited 0" -ForegroundColor Red
}

$env:AI_AUDITOR_REQUIRE_SIGNING = "0"
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SignScript -PortableExePath "dummy.exe"
$gateDev = $LASTEXITCODE
if ($gateDev -eq 0) {
    Write-Host "[PASS] development mode (REQUIRE_SIGNING=0) warns and skips signing" -ForegroundColor Green
} else {
    Write-Host "[FAIL] development mode should exit 0 (got $gateDev)" -ForegroundColor Red
}
Remove-Item Env:AI_AUDITOR_REQUIRE_SIGNING -ErrorAction SilentlyContinue

Write-Host "`n=== 3/3 Real profile token file (advisory, informational) ===" -ForegroundColor Cyan
$realToken = Join-Path $env:LOCALAPPDATA "AI Auditor\session_token.txt"
if (Test-Path $realToken) {
    $len = (Get-Content -LiteralPath $realToken -Raw).Trim().Length
    Write-Host "token file exists in real profile, length $len (content never printed)"
} else {
    Write-Host "token file not present yet - it is created on first app start (normal before first launch)"
}

$buildExit = 0
if ($Build) {
    Write-Host "`n=== Extra: full PyInstaller build (scripts\build_windows_app.ps1) ===" -ForegroundColor Cyan
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $ProjectRoot "scripts\build_windows_app.ps1")
    $buildExit = $LASTEXITCODE
    $portableExe = Join-Path $ProjectRoot "dist\AI Auditor.exe"
    $installerExe = Get-ChildItem -Path (Join-Path $ProjectRoot "dist\installer") -Filter "AI-Auditor-Setup-*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (Test-Path $portableExe) {
        Write-Host "[PASS] portable executable built: dist\AI Auditor.exe" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] portable executable missing: dist\AI Auditor.exe" -ForegroundColor Red
        $buildExit = 1
    }
    if ($installerExe) {
        Write-Host "[PASS] installer built: $($installerExe.FullName)" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] installer missing in dist\installer - install Inno Setup 6 (https://jrsoftware.org/isdl.php) or fix the IExpress fallback" -ForegroundColor Red
        $buildExit = 1
    }
} else {
    Write-Host "`nSkipped full build. Re-run with -Build to also test the PyInstaller build."
}

$ok = ($pyExit -eq 0) -and ($gateRequired -ne 0) -and ($gateDev -eq 0) -and ($buildExit -eq 0)
Write-Host "`n================ SUMMARY ================"
if ($ok) {
    Write-Host "ALL CHECKS PASSED" -ForegroundColor Green
    exit 0
}
Write-Host "SOME CHECKS FAILED - copy the full output above and send it back" -ForegroundColor Red
exit 1
