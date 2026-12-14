$out = @()
$out += '=== dbgsettings'
$out += (cmd /c 'bcdedit /dbgsettings 2>&1')
$out += '=== current'
$out += (cmd /c 'bcdedit /enum {current} 2>&1' | Select-String -Pattern 'debug|bootmenu|description|identifier' | ForEach-Object { $_.ToString() })
$out += '=== bootmgr'
$out += (cmd /c 'bcdedit /enum {bootmgr} 2>&1' | Select-String -Pattern 'bootsequence|default|timeout' | ForEach-Object { $_.ToString() })
$out += '=== start'
$out += (cmd /c 'reg query "HKLM\SYSTEM\CurrentControlSet\Services\QCDX" /v Start 2>&1')
$out | Out-File -Encoding utf8 C:\elish\pkg\dbg.txt
'done'
