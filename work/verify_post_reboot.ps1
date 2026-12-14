# verify_post_reboot.ps1

Write-Output "=== 1. Checking Scheduler\EnablePreemption ==="
$sched = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler" -ErrorAction SilentlyContinue
Write-Output "EnablePreemption: $($sched.EnablePreemption)"

Write-Output "=== 2. Checking DWM OverlayTestMode ==="
$dwm = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\Dwm" -ErrorAction SilentlyContinue
Write-Output "OverlayTestMode: $($dwm.OverlayTestMode)"

Write-Output "=== 3. Checking Vulkan & OpenCL Registration ==="
$vkReg = Get-ItemProperty "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers" -ErrorAction SilentlyContinue
$clReg = Get-ItemProperty "HKLM:\SOFTWARE\Khronos\OpenCL\Vendors" -ErrorAction SilentlyContinue
Write-Output "Vulkan Reg Count: $(($vkReg.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' }).Count)"
Write-Output "OpenCL Reg Count: $(($clReg.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' }).Count)"

Write-Output "=== 4. Launching Edge via User Session ==="
$flags = "--disable-features=DirectCompositionVideoOverlays,UseOverlaysForVideo,DCompPresenter --enable-gpu-rasterization --enable-zero-copy"
$url = "https://www.youtube.com/watch?v=M7lc1UVf-VE"

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command `"Start-Process 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' -ArgumentList '$flags $url'`""
Register-ScheduledTask -TaskName 'elish-post-test' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-post-test'

Start-Sleep -Seconds 8
Unregister-ScheduledTask -TaskName 'elish-post-test' -Confirm:$false -ErrorAction SilentlyContinue

$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpu) {
    Write-Output "GPU PID: $($gpu.ProcessId)"
    Write-Output "GPU CommandLine: $($gpu.CommandLine)"
    $m = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
    if ($m.Success) {
        Write-Output "Crash count: $($m.Groups[1].Value)"
    } else {
        Write-Output "Crash count: 0"
    }
    $glOff = $gpu.CommandLine -match '--use-gl=disabled'
    Write-Output "GL Disabled: $glOff"
} else {
    Write-Output "No GPU process found"
}
