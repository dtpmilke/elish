$ErrorActionPreference = 'Continue'
Write-Host "=== SYSTEM & OS ==="
$os = Get-CimInstance Win32_OperatingSystem
Write-Host "OS: $($os.Caption) Build=$($os.BuildNumber) FreeRAM_MB=$([int]($os.FreePhysicalMemory/1024)) TotalRAM_MB=$([int]($os.TotalVisibleMemorySize/1024))"
Write-Host "CPU cores: $env:NUMBER_OF_PROCESSORS"

Write-Host "=== DISPLAY & TOUCH & GPU & INPUT PNP ==="
Get-PnpDevice | Where-Object { $_.Class -in 'Display','HIDClass','Mouse','Keyboard','System','SoftwareDevice' -and ($_.FriendlyName -match 'Adreno|Qualcomm|Touch|Novatek|ViGEm|Xbox|HID|USB' -or $_.Status -ne 'OK') } | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize

Write-Host "=== RUNNING PROCESSES (USER) ==="
Get-Process | Where-Object { $_.ProcessName -match 'FlatOut|elish|TBVGPE|Touch|Gamepad|python|powershell' } | Select-Object ProcessName, Id, SessionId, CPU, Responding | Format-Table -AutoSize

Write-Host "=== C:\Games\FlatOut 2 ==="
Get-ChildItem 'C:\Games\FlatOut 2' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
Write-Host "--- FlatOut2.exe SHA1 ---"
Get-FileHash 'C:\Games\FlatOut 2\FlatOut2.exe*' -Algorithm SHA1 -ErrorAction SilentlyContinue | Select-Object Path, Hash | Format-Table -AutoSize
Write-Host "--- Savegame ---"
Get-ChildItem 'C:\Games\FlatOut 2\Savegame' -Recurse -ErrorAction SilentlyContinue | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize

Write-Host "=== C:\Games (other) & C:\elish ==="
Get-ChildItem 'C:\Games' -ErrorAction SilentlyContinue | Select-Object Name | Format-Table -AutoSize
Get-ChildItem 'C:\elish' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Select-Object -First 40 | Format-Table -AutoSize

Write-Host "=== Desktop Shortcuts ==="
$wsh = New-Object -ComObject WScript.Shell
Get-ChildItem 'C:\Users\user\Desktop\*.lnk' -ErrorAction SilentlyContinue | ForEach-Object {
    $sc = $wsh.CreateShortcut($_.FullName)
    [PSCustomObject]@{ Name=$_.Name; Target=$sc.TargetPath; Args=$sc.Arguments; WorkDir=$sc.WorkingDirectory }
} | Format-Table -AutoSize

Write-Host "=== Recent Application Errors (last 10) ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; Level=2} -MaxEvents 10 -ErrorAction SilentlyContinue | Select-Object TimeCreated, Id, ProviderName, @{N='Msg';E={($_.Message -split "`n")[0]}} | Format-Table -AutoSize
