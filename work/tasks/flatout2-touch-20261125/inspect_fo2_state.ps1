$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms

Write-Output "=== SCREEN & DPI ==="
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
Write-Output "PrimaryScreen: $($b.Width)x$($b.Height)"

Write-Output "=== GPU & QCDX & VIGEM & AUDIO ==="
Get-PnpDevice | Where-Object { $_.FriendlyName -match 'Adreno|Display|ViGEm|Xbox|Touch|Novatek' -or $_.Service -match 'qcdx|vigem|nvtbb' } | Select-Object Status, Class, FriendlyName, Service, InstanceId | Format-Table -AutoSize | Out-String | Write-Output
Get-Service | Where-Object { $_.Name -match 'qcdx|vigem|Audio' } | Select-Object Name, Status, StartType | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== SHORTCUTS DETAILS ==="
$wsh = New-Object -ComObject WScript.Shell
foreach ($lnkName in @('FlatOut 2.lnk','Gamepad.lnk','TBVGPE.lnk')) {
    $p = "C:\Users\user\Desktop\$lnkName"
    if (Test-Path $p) {
        $sc = $wsh.CreateShortcut($p)
        Write-Output "$lnkName -> Target=$($sc.TargetPath) Args=$($sc.Arguments) WorkDir=$($sc.WorkingDirectory)"
    }
}

Write-Output "=== OPTIONS.CFG ==="
if (Test-Path 'C:\Games\FlatOut 2\Savegame\options.cfg') {
    Get-Content 'C:\Games\FlatOut 2\Savegame\options.cfg' | Out-String | Write-Output
}

Write-Output "=== DEVICE.CFG ==="
if (Test-Path 'C:\Games\FlatOut 2\Savegame\device.cfg') {
    $bytes = [IO.File]::ReadAllBytes('C:\Games\FlatOut 2\Savegame\device.cfg')
    Write-Output "Len=$($bytes.Length)"
    for ($i = 0; $i -lt $bytes.Length; $i += 4) {
        $v = [BitConverter]::ToInt32($bytes, $i)
        if ($v -ne 0 -or ($i -ge 116 -and $i -le 168)) {
            Write-Output ("off {0,3}: {1} (0x{2:X8})" -f $i, $v, $v)
        }
    }
}

Write-Output "=== DUMPS & FO2 LOGS IN C:\elish ==="
Get-ChildItem 'C:\elish\dumps' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Get-ChildItem 'C:\elish' -Filter '*fo2*' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
Get-ChildItem 'C:\elish' -Filter '*pad*' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== FO2 EVENT LOGS (Application) ==="
Get-WinEvent -FilterHashtable @{LogName='Application'} -MaxEvents 200 -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'FlatOut2|elishpad|TBVGPE' } | Select-Object -First 15 TimeCreated, Id, LevelDisplayName, @{N='Msg';E={($_.Message -replace "`r`n",' ' )}} | Format-Table -Wrap -AutoSize | Out-String | Write-Output

Write-Output "=== DGVOODOO2 & DIRECTX FILES ==="
Get-ChildItem 'C:\Games\dgVoodoo2' -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 25 FullName, Length | Format-Table -AutoSize | Out-String | Write-Output
