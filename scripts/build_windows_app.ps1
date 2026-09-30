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
}

if ($env:AI_AUDITOR_SIGNING_ENABLED -eq "1") {
    Write-Host "Signing installer..." -ForegroundColor Cyan
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ProjectRoot\scripts\sign_windows_artifacts.ps1" -PortableExePath "" -InstallerExePath $InstallerExePath
    if ($LASTEXITCODE -ne 0) {
        throw "Code signing failed with exit code $LASTEXITCODE. Check certificate configuration and signtool output."
    }
} else {
    Write-Host "Skipping code signing. Set AI_AUDITOR_SIGNING_ENABLED=1 and configure a real code-signing certificate to sign release artifacts." -ForegroundColor Yellow
}
