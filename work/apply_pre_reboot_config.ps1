# apply_pre_reboot_config.ps1

Write-Output "=== 1. Setting Scheduler\EnablePreemption = 0 ==="
$schedKey = "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler"
if (-not (Test-Path $schedKey)) { New-Item -Path $schedKey -Force | Out-Null }
Set-ItemProperty -Path $schedKey -Name "EnablePreemption" -Value 0 -Type DWord -Force
Write-Output "Scheduler\EnablePreemption set to 0"

Write-Output "=== 2. Ensuring DWM OverlayTestMode = 5 (No MPO) ==="
$dwmKey = "HKLM:\SOFTWARE\Microsoft\Windows\Dwm"
if (-not (Test-Path $dwmKey)) { New-Item -Path $dwmKey -Force | Out-Null }
Set-ItemProperty -Path $dwmKey -Name "OverlayTestMode" -Value 5 -Type DWord -Force
Set-ItemProperty -Path $dwmKey -Name "OverlayMinFPS" -Value 0 -Type DWord -Force
Write-Output "DWM OverlayTestMode set to 5"

Write-Output "=== 3. Ensuring Vulkan & OpenCL Registrations ==="
$qcdxDir = (Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*\qcdx8250.inf").DirectoryName
$vkJsonPath = Join-Path $qcdxDir "qcvk_icd_arm64x.json"
$clDllPath = Join-Path $qcdxDir "OpenCL_adreno.dll"

$vkKeys = @("HKLM:\SOFTWARE\Khronos\Vulkan\Drivers", "HKLM:\SOFTWARE\WOW6432Node\Khronos\Vulkan\Drivers")
foreach ($k in $vkKeys) {
    if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
    Set-ItemProperty -Path $k -Name $vkJsonPath -Value 0 -Type DWord -Force
}

$clKeys = @("HKLM:\SOFTWARE\Khronos\OpenCL\Vendors", "HKLM:\SOFTWARE\WOW6432Node\Khronos\OpenCL\Vendors")
foreach ($k in $clKeys) {
    if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
    Set-ItemProperty -Path $k -Name $clDllPath -Value 0 -Type DWord -Force
}
Write-Output "Vulkan ICD and OpenCL vendors registered"

Write-Output "=== 4. Resetting Edge Crash Counters ==="
Stop-Process -Name "msedge" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $json = Get-Content $lsPath -Raw | ConvertFrom-Json
    $json.variations_crash_streak = 0
    if ($json.browser) {
        $json.browser.enabled_labs_experiments = @("enable-gpu-rasterization@1")
    }
    $json | ConvertTo-Json -Depth 32 | Set-Content $lsPath -Encoding UTF8
    Write-Output "Reset variations_crash_streak in Local State"
}

Write-Output "=== 5. Updating Edge Shortcuts ==="
$wsh = New-Object -ComObject WScript.Shell
$flags = "--disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo,DCompPresenter --enable-gpu-rasterization --enable-zero-copy"

$shortcutPaths = @(
    "C:\Users\Public\Desktop\Microsoft Edge.lnk",
    "C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Microsoft Edge.lnk",
    "C:\Users\user\AppData\Roaming\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\Microsoft Edge.lnk"
)
foreach ($lnk in $shortcutPaths) {
    if (Test-Path $lnk) {
        try {
            $sc = $wsh.CreateShortcut($lnk)
            $sc.Arguments = $flags
            $sc.Save()
            Write-Output "Updated: $lnk"
        } catch {
            Write-Output "Failed: $lnk"
        }
    }
}
