$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive

function Run-VcTest([string]$Name) {
    Write-Output ">>> TEST: $Name"
    taskkill /F /IM gta-vc.exe 2>$null | Out-Null
    Start-Sleep -Milliseconds 500
    Remove-Item "C:\elish\vc_exit.txt" -ErrorAction SilentlyContinue

    $bat = "@echo off`r`ncd /d `"$vcDir`"`r`ngta-vc.exe`r`necho EXIT=%ERRORLEVEL% > C:\elish\vc_exit.txt`r`n"
    [IO.File]::WriteAllText("C:\elish\run_vc_wrap.cmd", $bat, [Text.Encoding]::ASCII)

    $act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c C:\elish\run_vc_wrap.cmd'
    Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Force | Out-Null
    Start-ScheduledTask -TaskName 'run_vc'
    Start-Sleep -Seconds 6

    $p = Get-Process -Name 'gta-vc' -ErrorAction SilentlyContinue
    if ($p) {
        Write-Output "RESULT: ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
        # Check open windows
        if (Test-Path "C:\elish\enum_windows.ps1") {
            $actE = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c powershell.exe -ExecutionPolicy Bypass -File C:\elish\enum_windows.ps1 > C:\elish\enum_out.txt 2>&1'
            Register-ScheduledTask -TaskName 'enum_win' -Action $actE -Principal $pr -Force | Out-Null
            Start-ScheduledTask -TaskName 'enum_win'
            Start-Sleep -Seconds 2
            if (Test-Path "C:\elish\enum_out.txt") {
                Write-Output "--- Open windows ---"
                Get-Content "C:\elish\enum_out.txt" | Select-Object -First 25
            }
        }
        return $true
    } else {
        $ex = if (Test-Path "C:\elish\vc_exit.txt") { (Get-Content "C:\elish\vc_exit.txt" -Raw).Trim() } else { "NO_EXIT_FILE" }
        Write-Output "RESULT: EXITED ($ex)"
        return $false
    }
}

Write-Output "=== Scripts dir ==="
Get-ChildItem "$vcDir\scripts" | Select-Object Name, Length | Format-Table -AutoSize

# Test 1: WidescreenFix + SilentPatch + UseD3D8to9=1
$ok = Run-VcTest "1: WidescreenFix + SilentPatch + UseD3D8to9=1"

# Test 2: SilentPatch only + UseD3D8to9=1
if (-not $ok) {
    if (Test-Path "$vcDir\scripts\GTAVC.WidescreenFix.asi") {
        Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi" "GTAVC.WidescreenFix.asi.bak" -Force
    }
    $ok = Run-VcTest "2: SilentPatch only + UseD3D8to9=1"
}

# Test 3: SilentPatch only + UseD3D8to9=0
if (-not $ok) {
    $gIni = "$vcDir\scripts\global.ini"
    if (Test-Path $gIni) {
        (Get-Content $gIni -Raw) -replace 'UseD3D8to9=1', 'UseD3D8to9=0' | Set-Content $gIni -NoNewline
    }
    $ok = Run-VcTest "3: SilentPatch only + UseD3D8to9=0"
    if (-not $ok -and (Test-Path $gIni)) {
        (Get-Content $gIni -Raw) -replace 'UseD3D8to9=0', 'UseD3D8to9=1' | Set-Content $gIni -NoNewline
    }
}

# Test 4: Restore WidescreenFix, disable SilentPatch, try UseD3D8to9=0
if (-not $ok) {
    if (Test-Path "$vcDir\scripts\GTAVC.WidescreenFix.asi.bak") {
        Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi.bak" "GTAVC.WidescreenFix.asi" -Force
    }
    if (Test-Path "$vcDir\scripts\SilentPatchVC.asi") {
        Rename-Item "$vcDir\scripts\SilentPatchVC.asi" "SilentPatchVC.asi.bak" -Force
    }
    $ok = Run-VcTest "4: WidescreenFix only + UseD3D8to9=1"
}

if ($ok) {
    Write-Output "=== Capturing screen (game alive) ==="
    powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
}

Write-Output "=== Recent App Crashes (last 5m) ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 5 -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(350, $_.Message.Length)))"
    Write-Output "---"
}

Write-Output "=== USB OTG: pnputil restart ACPI\QCOM0597\0 ==="
$ursKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Write-Output "RoleSwitchMode = $((Get-ItemProperty $ursKey -Name RoleSwitchMode).RoleSwitchMode)"
pnputil /restart-device "ACPI\QCOM0597\0"
Start-Sleep -Seconds 4
Get-PnpDevice | Where-Object { $_.InstanceId -like 'URS\VEN_QCOM&DEV_0597*' -or $_.InstanceId -eq 'ACPI\QCOM0597\0' -or ($_.Status -eq 'OK' -and $_.InstanceId -like 'USB\*') } | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
