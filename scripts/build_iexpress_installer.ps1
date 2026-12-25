$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
$DistDir = Join-Path $ProjectRoot "dist"
$ExePath = Join-Path $DistDir "AI Auditor.exe"
$PayloadDir = Join-Path $ProjectRoot "build\installer_payload"
$InstallerDir = Join-Path $DistDir "installer"
$InstallerPath = Join-Path $InstallerDir "AI-Auditor-Setup-1.0.1.exe"
$SedPath = Join-Path $ProjectRoot "build\ai_auditor_iexpress.sed"
$IExpress = Join-Path $env:WINDIR "System32\iexpress.exe"

if (-not (Test-Path $ExePath)) {
    throw "Portable executable not found: $ExePath. Run scripts\build_windows_app.ps1 first."
}

if (-not (Test-Path $IExpress)) {
    throw "IExpress was not found at $IExpress."
}

New-Item -ItemType Directory -Force -Path $PayloadDir, $InstallerDir | Out-Null
Copy-Item -Force $ExePath (Join-Path $PayloadDir "AI Auditor.exe")
Copy-Item -Force (Join-Path $ProjectRoot "packaging\install_ai_auditor.cmd") (Join-Path $PayloadDir "install_ai_auditor.cmd")
Copy-Item -Force (Join-Path $ProjectRoot "packaging\create_shortcuts.ps1") (Join-Path $PayloadDir "create_shortcuts.ps1")
Copy-Item -Force (Join-Path $ProjectRoot "packaging\uninstall_ai_auditor.cmd") (Join-Path $PayloadDir "uninstall_ai_auditor.cmd")

$SedContent = @"
[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=0
HideExtractAnimation=1
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=
DisplayLicense=
FinishMessage=
TargetName=..\dist\installer\AI-Auditor-Setup-1.0.1.exe
FriendlyName=AI Auditor Setup
AppLaunched=install_ai_auditor.cmd
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
SourceFiles=SourceFiles
[Strings]
FILE0="AI Auditor.exe"
FILE1="install_ai_auditor.cmd"
FILE2="create_shortcuts.ps1"
FILE3="uninstall_ai_auditor.cmd"
[SourceFiles]
SourceFiles0=installer_payload
[SourceFiles0]
%FILE0%=
%FILE1%=
%FILE2%=
%FILE3%=
"@

Set-Content -Path $SedPath -Value $SedContent -Encoding ASCII

Write-Host "Building per-user setup executable with IExpress..." -ForegroundColor Cyan
# Run from the build directory with relative paths in the SED file.
# Absolute paths break here when the profile path contains spaces
# (e.g. C:\Users\FPS x Portal\...): IExpress mis-parses them and
# silently produces no installer at all.
# Start-Process -Wait: iexpress.exe is a GUI-subsystem app - invoking
# it with & returns immediately and leaves $LASTEXITCODE unset, which
# must not be mistaken for a failure (or a success).
$buildDir = Split-Path $SedPath
$proc = Start-Process -FilePath $IExpress -ArgumentList "/N", "/Q", (Split-Path $SedPath -Leaf) -WorkingDirectory $buildDir -Wait -PassThru
if ($proc.ExitCode -ne 0) {
    throw "IExpress failed with exit code $($proc.ExitCode). SED file: $SedPath"
}

for ($attempt = 0; $attempt -lt 30; $attempt++) {
    if (Test-Path $InstallerPath) {
        break
    }
    Start-Sleep -Seconds 1
}

if (-not (Test-Path $InstallerPath)) {
    Write-Host "--- SED file used ---" -ForegroundColor Yellow
    Get-Content -LiteralPath $SedPath | Write-Host
    throw "Installer was not created: $InstallerPath"
}

Write-Host "Installer created: $InstallerPath" -ForegroundColor Green
