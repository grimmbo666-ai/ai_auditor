$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
$BackendDir = Join-Path $ProjectRoot "python_backend"
$VenvPython = Join-Path $BackendDir "venv\Scripts\python.exe"
$SpecFile = Join-Path $ProjectRoot "packaging\ai_auditor_windows.spec"
$InstallerScript = Join-Path $ProjectRoot "packaging\installer.iss"
$InstallerExePath = Join-Path $ProjectRoot "dist\installer\AI-Auditor-Setup-1.0.1.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Python venv not found: $VenvPython. Install backend dependencies first."
}

# Release builds are fail-closed: with AI_AUDITOR_REQUIRE_SIGNING=1 the
# build refuses to start unless signing is enabled. The signing script
# additionally refuses to skip when no certificate is configured.
# See docs/CODE_SIGNING.md.
if ($env:AI_AUDITOR_REQUIRE_SIGNING -eq "1" -and $env:AI_AUDITOR_SIGNING_ENABLED -ne "1") {
    throw "AI_AUDITOR_REQUIRE_SIGNING=1 but AI_AUDITOR_SIGNING_ENABLED is not '1'. Configure a real code-signing certificate (docs/CODE_SIGNING.md) or unset AI_AUDITOR_REQUIRE_SIGNING for a local development build."
}

Write-Host "Building AI Auditor desktop executable..." -ForegroundColor Cyan
& $VenvPython -m pip install --upgrade pyinstaller
& $VenvPython -m PyInstaller --clean --noconfirm --distpath "$ProjectRoot\dist" --workpath "$ProjectRoot\build\pyinstaller" $SpecFile
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE. Close running AI Auditor.exe instances and try again."
}

$ExePath = Join-Path $ProjectRoot "dist\AI Auditor.exe"
if (-not (Test-Path $ExePath)) {
    throw "Build failed: $ExePath was not created."
}

Write-Host "Executable created: $ExePath" -ForegroundColor Green

if ($env:AI_AUDITOR_SIGNING_ENABLED -eq "1") {
    Write-Host "Signing portable executable before embedding it in the installer..." -ForegroundColor Cyan
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ProjectRoot\scripts\sign_windows_artifacts.ps1" -PortableExePath $ExePath -InstallerExePath ""
    if ($LASTEXITCODE -ne 0) {
        throw "Portable executable signing failed with exit code $LASTEXITCODE."
    }
}

$Inno = Get-Command "iscc.exe" -ErrorAction SilentlyContinue
if (-not $Inno) {
    $KnownInnoPaths = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    foreach ($KnownInnoPath in $KnownInnoPaths) {
        if (Test-Path $KnownInnoPath) {
            $Inno = Get-Item $KnownInnoPath
            break
        }
    }
}

if ($Inno) {
    Write-Host "Building installer with Inno Setup..." -ForegroundColor Cyan
    $InnoPath = if ($Inno.Source) { $Inno.Source } else { $Inno.FullName }
    & $InnoPath $InstallerScript
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup failed with exit code $LASTEXITCODE."
    }
    Write-Host "Installer output: $ProjectRoot\dist\installer" -ForegroundColor Green
} else {
    Write-Host "Inno Setup was not found. Install it to create the setup .exe:" -ForegroundColor Yellow
    Write-Host "https://jrsoftware.org/isdl.php" -ForegroundColor Yellow
    Write-Host "The portable app executable is ready at: $ExePath" -ForegroundColor Green
    Write-Host "Building fallback per-user installer with Windows IExpress..." -ForegroundColor Cyan
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ProjectRoot\scripts\build_iexpress_installer.ps1"
    if ($LASTEXITCODE -ne 0) {
        throw "IExpress installer build failed with exit code $LASTEXITCODE. Install Inno Setup 6 (https://jrsoftware.org/isdl.php) for the supported installer path, or inspect build\ai_auditor_iexpress.sed."
    }
}

if ($env:AI_AUDITOR_SIGNING_ENABLED -eq "1") {
    Write-Host "Signing installer..." -ForegroundColor Cyan
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ProjectRoot\scripts\sign_windows_artifacts.ps1" -PortableExePath "" -InstallerExePath $InstallerExePath
    if ($LASTEXITCODE -ne 0) {
        throw "Code signing failed with exit code $LASTEXITCODE. Check certificate configuration and signtool output."
    }
} else {
    Write-Host "Skipping code signing (development build). Release builds: set AI_AUDITOR_REQUIRE_SIGNING=1 together with AI_AUDITOR_SIGNING_ENABLED=1 and configure a real certificate. See docs/CODE_SIGNING.md." -ForegroundColor Yellow
}
