$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive

function Test-VcLaunch($label) {
    Write-Output "=== VC TEST: $label ==="
    taskkill /F /IM gta-vc.exe 2>$null | Out-Null
    Remove-Item "C:\elish\vc_exit.txt" -ErrorAction SilentlyContinue
    $runner = @"
@echo off
cd /d "$vcDir"
gta-vc.exe
echo EXIT=%ERRORLEVEL% > C:\elish\vc_exit.txt
"@
    Set-Content -Path "C:\elish\run_vc_wrap.cmd" -Value $runner -Encoding ASCII
    $act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c C:\elish\run_vc_wrap.cmd'
    Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Force | Out-Null
    Start-ScheduledTask -TaskName 'run_vc'
    Start-Sleep -Seconds 6

    $proc = Get-Process -Name 'gta-vc' -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Output "ALIVE! PID=$($proc.Id) RAM=$([math]::Round($proc.WorkingSet64/1MB))MB CPU=$([math]::Round($proc.CPU,2))s Title='$($proc.MainWindowTitle)' Responding=$($proc.Responding)"
        # Check child/popup windows via enum_windows if present
        if (Test-Path "C:\elish\enum_windows.ps1") {
            $actE = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c powershell.exe -ExecutionPolicy Bypass -File C:\elish\enum_windows.ps1 > C:\elish\enum_out.txt 2>&1'
            Register-ScheduledTask -TaskName 'enum_win' -Action $actE -Principal $pr -Force | Out-Null
            Start-ScheduledTask -TaskName 'enum_win'
            Start-Sleep -Seconds 2
            if (Test-Path "C:\elish\enum_out.txt") {
                Get-Content "C:\elish\enum_out.txt" | Select-String -Pattern "gta|vice|error|cannot|video|warning" -CaseSensitive:$false
            }
        }
        return $true
    } else {
        $exitInfo = if (Test-Path "C:\elish\vc_exit.txt") { Get-Content "C:\elish\vc_exit.txt" -Raw } else { "NO EXIT FILE (did not finish or failed to launch)" }
        Write-Output "EXITED! $($exitInfo.Trim())"
        return $false
    }
}

# Check any logs created by ASI loader / SilentPatch
Write-Output "=== Existing logs in VC dir ==="
Get-ChildItem $vcDir -Recurse -Include *.log,*.txt -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt (Get-Date).AddHours(-2) } | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize

# Test A: Current (WidescreenFix + SilentPatch in scripts\)
$ok = Test-VcLaunch "A: WidescreenFix + SilentPatch"

# Test B: Only SilentPatch (disable WidescreenFix temporarily)
if (-not $ok) {
    if (Test-Path "$vcDir\scripts\GTAVC.WidescreenFix.asi") {
        Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi" "GTAVC.WidescreenFix.asi.bak" -Force
    }
    $ok = Test-VcLaunch "B: SilentPatch only (no WidescreenFix)"
}

# Test C: Only SilentPatch with UseD3D8to9=0 (native D3D8 or Win11 D3D8->D3D9)
if (-not $ok) {
    $gIni = "$vcDir\scripts\global.ini"
    if (Test-Path $gIni) {
        (Get-Content $gIni -Raw) -replace 'UseD3D8to9=1', 'UseD3D8to9=0' | Set-Content $gIni -NoNewline
    }
    $ok = Test-VcLaunch "C: SilentPatch only + UseD3D8to9=0"
    # Restore UseD3D8to9=1 if failed
    if (-not $ok -and (Test-Path $gIni)) {
        (Get-Content $gIni -Raw) -replace 'UseD3D8to9=0', 'UseD3D8to9=1' | Set-Content $gIni -NoNewline
    }
}

# Capture screen if alive
if ($ok) {
    powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
}

# Check recent Application crashes
Write-Output "=== Recent App Crashes ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddMinutes(-3)} -MaxEvents 5 -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(350, $_.Message.Length)))"
    Write-Output "---"
}

Write-Output ""
Write-Output "=========================================="
Write-Output "=== USB OTG FIX (QCOM0597 RoleSwitch) ==="
Write-Output "=========================================="
$ursKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Write-Output "Current RoleSwitchMode: $((Get-ItemProperty $ursKey -Name RoleSwitchMode -ErrorAction SilentlyContinue).RoleSwitchMode)"

# Try RoleSwitchMode = 0 (Automatic via Type-C / qcusbctcpm) first
Set-ItemProperty -Path $ursKey -Name "RoleSwitchMode" -Value 0 -Type DWord
Write-Output "Set RoleSwitchMode = 0 (Auto), restarting ACPI\QCOM0597\0..."
Disable-PnpDevice -InstanceId "ACPI\QCOM0597\0" -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 2
Enable-PnpDevice -InstanceId "ACPI\QCOM0597\0" -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 3

$hostDev = Get-PnpDevice | Where-Object { $_.InstanceId -like 'URS\VEN_QCOM&DEV_0597*HOST*' }
$funcDev = Get-PnpDevice | Where-Object { $_.InstanceId -like 'URS\VEN_QCOM&DEV_0597*FUNCTION*' }
Write-Output "After Mode=0 -> HOST: $($hostDev.Status) | FUNCTION: $($funcDev.Status)"

if ($hostDev.Status -ne 'OK') {
    Write-Output "HOST not active in Auto mode (0). Switching to RoleSwitchMode = 1 (Force Host)..."
    Set-ItemProperty -Path $ursKey -Name "RoleSwitchMode" -Value 1 -Type DWord
    Disable-PnpDevice -InstanceId "ACPI\QCOM0597\0" -Confirm:$false -ErrorAction Continue
    Start-Sleep -Seconds 2
    Enable-PnpDevice -InstanceId "ACPI\QCOM0597\0" -Confirm:$false -ErrorAction Continue
    Start-Sleep -Seconds 4
}

Write-Output "=== USB Devices after OTG fix ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.Class -in @('USB', 'USBDevice', 'USBFunctionController', 'HIDClass', 'Mouse', 'Keyboard', 'DiskDrive', 'Media') -or
    $_.InstanceId -like 'USB\*' -or
    $_.InstanceId -like 'URS\*'
} | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
