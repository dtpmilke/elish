shutdown /a 2>&1 | Out-Null
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence|default'
Write-VolumeCache -DriveLetter C; Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
'uptime since: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
'synced'
