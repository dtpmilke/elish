$ErrorActionPreference = "Continue"

Write-Host "=== 1. Dismissing modal dialogs in Session 1 ==="
taskkill /F /IM gta-vc.exe 2>$null
taskkill /F /IM WerFault.exe 2>$null
$pressEnter = @'
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait("{ENTER}")
'@
$pressEnter | Set-Content -Encoding ASCII 'C:\elish\press_enter.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-ExecutionPolicy Bypass -File C:\elish\press_enter.ps1'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'press_enter' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'press_enter'
Start-Sleep 2
Unregister-ScheduledTask -TaskName 'press_enter' -Confirm:$false 2>$null

Write-Host "=== 2. Installing all Visual C++ Redistributables via winget ==="
$vcPackages = @(
    "Microsoft.VCRedist.2015+.x86",
    "Microsoft.VCRedist.2015+.arm64",
    "Microsoft.VCRedist.2015+.x64",
    "Microsoft.VCRedist.2013.x86",
    "Microsoft.VCRedist.2012.x86",
    "Microsoft.VCRedist.2010.x86",
    "Microsoft.VCRedist.2008.x86",
    "Microsoft.VCRedist.2005.x86"
)

foreach ($pkg in $vcPackages) {
    Write-Host "Installing $pkg..."
    winget install --id $pkg --silent --accept-source-agreements --accept-package-agreements
}

Write-Host "=== 3. Downloading and Installing Microsoft DirectX End-User Runtimes (June 2010) ==="
$dxUrl = "https://download.microsoft.com/download/8/4/A/84A35BF1-DAFE-4AE8-82AF-AD2AE20B6B14/directx_Jun2010_redist.exe"
$dxInstaller = "C:\Games\directx_Jun2010_redist.exe"
$dxExtractDir = "C:\Games\dxredist"

if (-not (Test-Path $dxInstaller)) {
    Write-Host "Downloading DirectX redist from Microsoft (95 MB)..."
    curl.exe -L -o $dxInstaller $dxUrl
}

if (Test-Path $dxInstaller) {
    Write-Host "Extracting DirectX setup files..."
    if (-not (Test-Path $dxExtractDir)) { New-Item -ItemType Directory -Path $dxExtractDir | Out-Null }
    Start-Process -FilePath $dxInstaller -ArgumentList "/Q /T:$dxExtractDir" -Wait
    
    if (Test-Path "$dxExtractDir\DXSETUP.exe") {
        Write-Host "Running DXSETUP.exe /silent..."
        Start-Process -FilePath "$dxExtractDir\DXSETUP.exe" -ArgumentList "/silent" -Wait
        Write-Host "DirectX installation completed!"
    }
}

Write-Host "=== 4. Capture screenshot to verify desktop ==="
powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1

Write-Host "=== All Runtimes Setup Completed ==="
