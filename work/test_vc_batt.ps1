$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

function Capture-Now([string]$OutPath) {
    $cap = @"
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class DpiU { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[DpiU]::SetProcessDPIAware() | Out-Null
`$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
`$bmp = New-Object System.Drawing.Bitmap `$b.Width, `$b.Height
`$g = [System.Drawing.Graphics]::FromImage(`$bmp)
`$g.CopyFromScreen(`$b.Location, [System.Drawing.Point]::Empty, `$b.Size)
`$bmp.Save('$OutPath', [System.Drawing.Imaging.ImageFormat]::Png)
`$g.Dispose(); `$bmp.Dispose()
"@
    [IO.File]::WriteAllText("C:\elish\cap_now.ps1", $cap, [Text.Encoding]::ASCII)
    $act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_now.ps1'
    Register-ScheduledTask -TaskName 'cap_now' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
    Start-ScheduledTask -TaskName 'cap_now'
    Start-Sleep -Seconds 3
    Unregister-ScheduledTask -TaskName 'cap_now' -Confirm:$false -EA SilentlyContinue | Out-Null
}

function Run-VcTest([string]$Name) {
    Write-Host ">>> TEST: $Name"
    Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
    taskkill /F /IM gta-vc.exe 2>$null | Out-Null
    Start-Sleep -Milliseconds 500
    Remove-Item "C:\elish\vc_exit.txt" -EA SilentlyContinue

    $bat = "@echo off`r`ncd /d `"$vcDir`"`r`ngta-vc.exe`r`necho EXIT=%ERRORLEVEL% > C:\elish\vc_exit.txt`r`n"
    [IO.File]::WriteAllText("C:\elish\run_vc_wrap.cmd", $bat, [Text.Encoding]::ASCII)

    $act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c C:\elish\run_vc_wrap.cmd'
    Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
    Start-ScheduledTask -TaskName 'run_vc'
    Start-Sleep -Seconds 7

    $p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
    if ($p) {
        Write-Host "RESULT: ALIVE! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)' Resp=$($p.Responding)"
        return $true
    } else {
        $ex = if (Test-Path "C:\elish\vc_exit.txt") { (Get-Content "C:\elish\vc_exit.txt" -Raw).Trim() } else { "NO_EXIT_FILE" }
        Write-Host "RESULT: EXITED ($ex)"
        return $false
    }
}

# Ensure both SilentPatch and WidescreenFix are enabled for Test 1
if (Test-Path "$vcDir\scripts\GTAVC.WidescreenFix.asi.bak") { Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi.bak" "GTAVC.WidescreenFix.asi" -Force }
if (Test-Path "$vcDir\scripts\SilentPatchVC.asi.bak") { Rename-Item "$vcDir\scripts\SilentPatchVC.asi.bak" "SilentPatchVC.asi" -Force }

$ok = Run-VcTest "1: WidescreenFix + SilentPatch + UseD3D8to9=1"
if ($ok) {
    # Press ESC/Enter to skip intro if needed
    $sk = 'Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait("{ESC}"); Start-Sleep -Milliseconds 800; [System.Windows.Forms.SendKeys]::SendWait("{ENTER}")'
    [IO.File]::WriteAllText("C:\elish\sk.ps1", $sk, [Text.Encoding]::ASCII)
    $actS = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\sk.ps1'
    Register-ScheduledTask -TaskName 'sk_now' -Action $actS -Principal $pr -Settings $cfg -Force | Out-Null
    Start-ScheduledTask -TaskName 'sk_now'
    Start-Sleep -Seconds 4
    Unregister-ScheduledTask -TaskName 'sk_now' -Confirm:$false -EA SilentlyContinue | Out-Null
    $p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
    if ($p) {
        Write-Host "AFTER SKIP: ALIVE! RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)'"
    }
    Capture-Now "C:\elish\vc_test.png"
    $fi = Get-Item "C:\elish\vc_test.png" -EA SilentlyContinue
    Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
} else {
    # Test 2: SilentPatch only
    Rename-Item "$vcDir\scripts\GTAVC.WidescreenFix.asi" "GTAVC.WidescreenFix.asi.bak" -Force
    $ok = Run-VcTest "2: SilentPatch only + UseD3D8to9=1"
    if ($ok) {
        Capture-Now "C:\elish\vc_test.png"
        $fi = Get-Item "C:\elish\vc_test.png" -EA SilentlyContinue
        Write-Host "Screenshot: $($fi.Length) bytes at $($fi.LastWriteTime)"
    }
}

Write-Host "=== Recent App Crashes ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2; StartTime=(Get-Date).AddMinutes(-2)} -MaxEvents 4 -EA SilentlyContinue | ForEach-Object {
    Write-Host "$($_.TimeCreated) [$($_.ProviderName)] $($_.Message.Substring(0, [Math]::Min(300, $_.Message.Length)))"
}
