param(
    [Parameter(Mandatory = $true)]
    [string]$AppExe,

    [Parameter(Mandatory = $true)]
    [string]$UninstallCmd
)

$ErrorActionPreference = "Stop"

$Shell = New-Object -ComObject WScript.Shell
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\AI Auditor"
$DesktopDir = [Environment]::GetFolderPath("DesktopDirectory")

New-Item -ItemType Directory -Force -Path $StartMenuDir | Out-Null

function New-AppShortcut {
    param(
        [string]$Path,
        [string]$Target
    )

    $Shortcut = $Shell.CreateShortcut($Path)
    $Shortcut.TargetPath = $Target
    $Shortcut.WorkingDirectory = Split-Path -Parent $Target
    $Shortcut.IconLocation = $Target
    $Shortcut.Description = "AI Auditor"
    $Shortcut.Save()
}

New-AppShortcut -Path (Join-Path $StartMenuDir "AI Auditor.lnk") -Target $AppExe
New-AppShortcut -Path (Join-Path $DesktopDir "AI Auditor.lnk") -Target $AppExe
New-AppShortcut -Path (Join-Path $StartMenuDir "Uninstall AI Auditor.lnk") -Target $UninstallCmd
