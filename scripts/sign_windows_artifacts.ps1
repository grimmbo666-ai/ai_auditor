param(
    [string]$PortableExePath,
    [string]$InstallerExePath,
    [string]$PfxPath = $env:AI_AUDITOR_SIGNING_PFX,
    [string]$PfxPassword = $env:AI_AUDITOR_SIGNING_PASSWORD,
    [string]$CertificateThumbprint = $env:AI_AUDITOR_SIGNING_THUMBPRINT,
    [string]$TimestampUrl = $(if ($env:AI_AUDITOR_TIMESTAMP_URL) { $env:AI_AUDITOR_TIMESTAMP_URL } else { "http://timestamp.digicert.com" })
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path "$PSScriptRoot\.."

if (-not $PortableExePath -and -not $InstallerExePath) {
    $PortableExePath = Join-Path $ProjectRoot "dist\AI Auditor.exe"
    $InstallerExePath = Join-Path $ProjectRoot "dist\installer\AI-Auditor-Setup-1.0.1.exe"
}

function Find-SignTool {
    $command = Get-Command "signtool.exe" -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }

    $windowsKits = Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"
    if (Test-Path $windowsKits) {
        $candidate = Get-ChildItem -Path $windowsKits -Filter "signtool.exe" -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match "\\x64\\signtool\.exe$" } |
            Sort-Object FullName -Descending |
            Select-Object -First 1
        if ($candidate) {
            return $candidate.FullName
        }
    }

    throw "signtool.exe was not found. Install Windows SDK or add signtool.exe to PATH."
}

function Assert-FileExists([string]$Path, [string]$Label) {
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "$Label not found: $Path"
    }
}

function Invoke-SignTool([string]$FilePath) {
    Write-Host "Signing: $FilePath" -ForegroundColor Cyan

    if ($PfxPath) {
        Assert-FileExists $PfxPath "PFX certificate"
        $args = @("sign", "/fd", "SHA256", "/td", "SHA256", "/tr", $TimestampUrl, "/f", $PfxPath)
        if ($PfxPassword) {
            $args += @("/p", $PfxPassword)
        }
        $args += $FilePath
    } elseif ($CertificateThumbprint) {
        $args = @("sign", "/fd", "SHA256", "/td", "SHA256", "/tr", $TimestampUrl, "/sha1", $CertificateThumbprint, $FilePath)
    } else {
        throw "No signing certificate configured. Set AI_AUDITOR_SIGNING_PFX or AI_AUDITOR_SIGNING_THUMBPRINT."
    }

    & $SignTool @args
    if ($LASTEXITCODE -ne 0) {
        throw "signtool sign failed for $FilePath with exit code $LASTEXITCODE"
    }

    & $SignTool verify /pa /v $FilePath
    if ($LASTEXITCODE -ne 0) {
        throw "signtool verify failed for $FilePath with exit code $LASTEXITCODE"
    }
}

# Fail-closed for release builds: when AI_AUDITOR_REQUIRE_SIGNING=1 (CI
# sets it for release tags), a missing certificate must fail the build
# instead of silently producing an unsigned artifact.
# See docs/CODE_SIGNING.md.
if (-not $PfxPath -and -not $CertificateThumbprint) {
    if ($env:AI_AUDITOR_REQUIRE_SIGNING -eq "1") {
        throw "Code signing is required (AI_AUDITOR_REQUIRE_SIGNING=1) but no certificate is configured. Set AI_AUDITOR_SIGNING_PFX or AI_AUDITOR_SIGNING_THUMBPRINT. See docs/CODE_SIGNING.md. Refusing to ship an unsigned release artifact."
    }
    Write-Warning "SKIPPING CODE SIGNING: no certificate configured (AI_AUDITOR_SIGNING_PFX / AI_AUDITOR_SIGNING_THUMBPRINT). Acceptable only for local development builds; set AI_AUDITOR_REQUIRE_SIGNING=1 for release builds. See docs/CODE_SIGNING.md."
    exit 0
}

$SignTool = Find-SignTool
Write-Host "Using signtool: $SignTool" -ForegroundColor DarkGray

if ($PortableExePath) {
    Assert-FileExists $PortableExePath "Portable executable"
    Invoke-SignTool $PortableExePath
}
if ($InstallerExePath -and (Test-Path -LiteralPath $InstallerExePath)) {
    Invoke-SignTool $InstallerExePath
}

Write-Host "Windows artifacts signed and verified." -ForegroundColor Green
