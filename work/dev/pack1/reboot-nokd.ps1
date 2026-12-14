$o = cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence|default'
"bootmgr: " + (($o | ForEach-Object { $_.Line.Trim() }) -join ' | ')
if ($o -match 'bootsequence') { 'bootsequence ЕСТЬ - снимаю'; cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /deletevalue {bootmgr} bootsequence 2>&1' }
Write-VolumeCache -DriveLetter C; Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
shutdown /r /t 3 /c "sleep baseline no-kd"
'reboot issued'
