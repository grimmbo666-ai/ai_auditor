$ErrorActionPreference = "Stop"
$files = @(
    "$PSScriptRoot\build_windows_app.ps1",
    "$PSScriptRoot\sign_windows_artifacts.ps1",
    "$PSScriptRoot\smoke_test_release.ps1"
)

foreach ($file in $files) {
    $tokens = $null
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($file, [ref]$tokens, [ref]$errors) > $null
    if ($errors.Count -gt 0) {
        $errors | ForEach-Object { Write-Error ("$file`: $($_.Message)") }
        exit 1
    }
    Write-Output "Parsed: $file"
}
