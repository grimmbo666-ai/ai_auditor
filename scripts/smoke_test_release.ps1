param(
    [string]$PortableExePath,
    [string]$InstallerExePath,
    [string]$ChecksumsFilePath
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
$PortableExe = if ($PortableExePath) { $PortableExePath } else { Join-Path $ProjectRoot "dist\AI Auditor.exe" }
$InstallerExe = if ($InstallerExePath) { $InstallerExePath } else { Join-Path $ProjectRoot "dist\installer\AI-Auditor-Setup-1.0.1.exe" }
$ChecksumsFile = if ($ChecksumsFilePath) { $ChecksumsFilePath } else { Join-Path $ProjectRoot "release\AI-Auditor-1.0.0-MVP\checksums.txt" }
$BaseUrl = "http://127.0.0.1:8010"
$HealthUrl = "$BaseUrl/api/health"
$DiagnosticsUrl = "$BaseUrl/api/diagnostics"
$AnalyzeUrl = "$BaseUrl/api/analyze"
$StartedProcess = $null
$TempDir = $null

function Write-Step($Message) {
    Write-Host "[smoke] $Message" -ForegroundColor Cyan
}

function Assert-True($Condition, $Message) {
    if (-not $Condition) {
        throw $Message
    }
}

function Assert-PathExists($Path, $Description) {
    Assert-True (Test-Path -LiteralPath $Path) "$Description not found: $Path"
}

function Get-ExpectedHash($AssetName) {
    $line = Get-Content -LiteralPath $ChecksumsFile | Where-Object { $_ -match "\s$([regex]::Escape($AssetName))$" } | Select-Object -First 1
    Assert-True $line "Hash for $AssetName not found in $ChecksumsFile"

    $parts = $line -split "\s+"
    Assert-True ($parts.Length -ge 3) "Invalid checksum line for ${AssetName}: $line"
    return $parts[1].ToUpperInvariant()
}

function Assert-Sha256($Path, $AssetName) {
    $expected = Get-ExpectedHash $AssetName
    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToUpperInvariant()
    Assert-True ($actual -eq $expected) "SHA256 mismatch for $AssetName. Expected $expected, got $actual"
    Write-Host "[ok] SHA256 $AssetName $actual" -ForegroundColor Green
}

function Invoke-Http($Method, $Url, $Headers) {
    try {
        if ($Headers) {
            return Invoke-WebRequest -UseBasicParsing -Method $Method -Uri $Url -Headers $Headers -TimeoutSec 15
        }
        return Invoke-WebRequest -UseBasicParsing -Method $Method -Uri $Url -TimeoutSec 15
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) {
            return $_.Exception.Response
        }
        throw
    }
}

function Get-StatusCode($Response) {
    return [int]$Response.StatusCode
}

function Get-HeaderValue($Response, $Name) {
    if (-not $Response.Headers) {
        return $null
    }

    $value = $Response.Headers[$Name]
    if ($value -is [array]) {
        return ($value -join ",")
    }
    return $value
}

function Test-HealthAlreadyRunning() {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Method Get -Uri $HealthUrl -TimeoutSec 2
        return ([int]$response.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Wait-ForHealth() {
    $deadline = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Method Get -Uri $HealthUrl -TimeoutSec 3
            if ([int]$response.StatusCode -eq 200) {
                return $response
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    }

    throw "Timed out waiting for $HealthUrl"
}

function Invoke-UploadExpectStatus($Path, $ExpectedStatus) {
    Add-Type -AssemblyName System.Net.Http

    $client = New-Object System.Net.Http.HttpClient
    $content = New-Object System.Net.Http.MultipartFormDataContent
    $stream = [System.IO.File]::OpenRead($Path)

    try {
        $fileContent = New-Object System.Net.Http.StreamContent($stream)
        $content.Add($fileContent, "file", [System.IO.Path]::GetFileName($Path))
        if (-not [string]::IsNullOrWhiteSpace($SessionToken)) {
            $client.DefaultRequestHeaders.Add("X-AI-Auditor-Session", $SessionToken)
        }
        $response = $client.PostAsync($AnalyzeUrl, $content).GetAwaiter().GetResult()
        $status = [int]$response.StatusCode
        Assert-True ($status -eq $ExpectedStatus) "Upload $Path returned HTTP $status, expected $ExpectedStatus"
        Write-Host "[ok] Upload validation returned HTTP $status for $([System.IO.Path]::GetFileName($Path))" -ForegroundColor Green
    } finally {
        $stream.Dispose()
        $content.Dispose()
        $client.Dispose()
    }
}

function Invoke-RequestWithHost($Url, $HostName) {
    $request = [System.Net.HttpWebRequest][System.Net.WebRequest]::Create($Url)
    $request.Method = "GET"
    $request.Host = $HostName
    $request.Timeout = 15000

    try {
        $response = $request.GetResponse()
        try {
            return [int]$response.StatusCode
        } finally {
            $response.Dispose()
        }
    } catch [System.Net.WebException] {
        if ($_.Exception.Response) {
            $response = $_.Exception.Response
            try {
                return [int]$response.StatusCode
            } finally {
                $response.Dispose()
            }
        }
        throw
    }
}

try {
    Write-Step "Checking release artifacts"
    Assert-PathExists $PortableExe "Portable executable"
    Assert-PathExists $InstallerExe "Installer executable"
    Assert-PathExists $ChecksumsFile "Checksums file"
    Assert-Sha256 $PortableExe "AI.Auditor.exe"
    Assert-Sha256 $InstallerExe "AI-Auditor-Setup-1.0.1.exe"

    Write-Step "Checking that AI Auditor is not already listening on port 8010"
    Assert-True (-not (Test-HealthAlreadyRunning)) "$HealthUrl already responds. Close the running AI Auditor instance before smoke testing so the script can clean up only what it starts."

    Write-Step "Starting portable app"
    $StartedProcess = Start-Process -FilePath $PortableExe -PassThru
    $healthResponse = Wait-ForHealth

    # Локальный API требует токен сессии; лаунчер пишет его в user-data файл.
    $SessionToken = $env:AI_AUDITOR_SESSION_TOKEN
    if ([string]::IsNullOrWhiteSpace($SessionToken)) {
        $tokenPath = Join-Path $env:LOCALAPPDATA "AI Auditor\session_token.txt"
        Assert-PathExists $tokenPath "Session token file"
        $SessionToken = (Get-Content -LiteralPath $tokenPath -Raw).Trim()
    }
    Assert-True (-not [string]::IsNullOrWhiteSpace($SessionToken)) "Session token is empty"
    $AuthHeaders = @{ "X-AI-Auditor-Session" = $SessionToken }
    Write-Host "[ok] Session token loaded (not printed)" -ForegroundColor Green

    Write-Step "Checking /api/health"
    $health = $healthResponse.Content | ConvertFrom-Json
    Assert-True ($health.status -eq "ok") "Unexpected /api/health response: $($healthResponse.Content)"
    Write-Host "[ok] /api/health" -ForegroundColor Green

    Write-Step "Checking /api/diagnostics"
    $unauthStatus = 0
    try {
        Invoke-WebRequest -UseBasicParsing -Method Get -Uri $DiagnosticsUrl -TimeoutSec 15 | Out-Null
    } catch [System.Net.WebException] {
        $unauthStatus = [int]$_.Exception.Response.StatusCode
    }
    Assert-True ($unauthStatus -eq 401) "Unauthenticated /api/diagnostics returned $unauthStatus, expected 401"
    Write-Host "[ok] Unauthenticated API call rejected with HTTP 401" -ForegroundColor Green

    $diagnosticsResponse = Invoke-WebRequest -UseBasicParsing -Method Get -Uri $DiagnosticsUrl -Headers $AuthHeaders -TimeoutSec 15
    $diagnostics = $diagnosticsResponse.Content | ConvertFrom-Json
    Assert-True ($diagnostics.status -eq "ok") "Unexpected /api/diagnostics status: $($diagnosticsResponse.Content)"
    Assert-True ($diagnostics.desktop_mode -eq $true) "Expected diagnostics.desktop_mode=true: $($diagnosticsResponse.Content)"
    Assert-True ($null -ne $diagnostics.ocr.installed_languages) "Expected diagnostics.ocr.installed_languages: $($diagnosticsResponse.Content)"
    Assert-True ($null -ne $diagnostics.ocr.missing_languages) "Expected diagnostics.ocr.missing_languages: $($diagnosticsResponse.Content)"
    Write-Host "[ok] /api/diagnostics desktop_mode=true" -ForegroundColor Green
    Write-Host "[ok] OCR language diagnostics: installed=$($diagnostics.ocr.installed_languages -join ',') missing=$($diagnostics.ocr.missing_languages -join ',')" -ForegroundColor Green

    Write-Step "Checking packaged legal and licensing routes"
    foreach ($route in @("/legal/eula", "/legal/privacy", "/legal/third-party")) {
        $legalResponse = Invoke-WebRequest -UseBasicParsing -Method Get -Uri "$BaseUrl$route" -TimeoutSec 15
        Assert-True ([int]$legalResponse.StatusCode -eq 200) "$route returned HTTP $([int]$legalResponse.StatusCode)"
        Assert-True (-not [string]::IsNullOrWhiteSpace($legalResponse.Content)) "$route returned an empty document"
        Write-Host "[ok] $route" -ForegroundColor Green
    }

    $licenseResponse = Invoke-WebRequest -UseBasicParsing -Method Get -Uri "$BaseUrl/api/license" -Headers $AuthHeaders -TimeoutSec 15
    $licenseState = $licenseResponse.Content | ConvertFrom-Json
    Assert-True ([int]$licenseResponse.StatusCode -eq 200) "/api/license returned HTTP $([int]$licenseResponse.StatusCode)"
    Assert-True ($licenseState.status -eq "not_configured") "Expected license status not_configured without an issuer public key: $($licenseResponse.Content)"
    Write-Host "[ok] /api/license not_configured without an issuer key" -ForegroundColor Green

    Write-Step "Checking CORS allowlist"
    $localCors = Invoke-Http "OPTIONS" $HealthUrl @{ "Origin" = "http://127.0.0.1:8010"; "Access-Control-Request-Method" = "GET" }
    $localAllowOrigin = Get-HeaderValue $localCors "Access-Control-Allow-Origin"
    Assert-True ($localAllowOrigin -eq "http://127.0.0.1:8010") "Expected local CORS allow-origin, got '$localAllowOrigin'"

    $externalCors = Invoke-Http "OPTIONS" $HealthUrl @{ "Origin" = "http://evil.example"; "Access-Control-Request-Method" = "GET" }
    $externalAllowOrigin = Get-HeaderValue $externalCors "Access-Control-Allow-Origin"
    Assert-True ([string]::IsNullOrEmpty($externalAllowOrigin)) "External origin unexpectedly received CORS allow-origin: $externalAllowOrigin"
    Write-Host "[ok] CORS local origin allowed, external origin blocked" -ForegroundColor Green

    Write-Step "Checking Host hardening"
    $badHostStatus = Invoke-RequestWithHost $HealthUrl "evil.example"
    Assert-True ($badHostStatus -eq 400) "Bad Host returned HTTP $badHostStatus, expected 400"
    Write-Host "[ok] Bad Host rejected with HTTP 400" -ForegroundColor Green

    Write-Step "Checking upload validation"
    $TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("ai-auditor-smoke-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $TempDir | Out-Null

    $unsupportedFile = Join-Path $TempDir "unsupported.exe"
    [System.IO.File]::WriteAllText($unsupportedFile, "not a real executable")
    Invoke-UploadExpectStatus $unsupportedFile 400

    $oversizedFile = Join-Path $TempDir "oversized.txt"
    $oversizedStream = [System.IO.File]::Create($oversizedFile)
    try {
        $oversizedStream.SetLength((25 * 1024 * 1024) + 1)
    } finally {
        $oversizedStream.Dispose()
    }
    Invoke-UploadExpectStatus $oversizedFile 413

    Write-Host "[smoke] Release smoke test passed" -ForegroundColor Green
} finally {
    if ($TempDir -and (Test-Path -LiteralPath $TempDir)) {
        Remove-Item -LiteralPath $TempDir -Recurse -Force -ErrorAction SilentlyContinue
    }

    if ($StartedProcess -and -not $StartedProcess.HasExited) {
        Write-Step "Stopping portable app process $($StartedProcess.Id)"
        Stop-Process -Id $StartedProcess.Id -Force -ErrorAction SilentlyContinue
    }
}
