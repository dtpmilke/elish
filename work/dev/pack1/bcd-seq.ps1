$ErrorActionPreference = 'Continue'
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum {bootmgr} 2>&1' | Select-String 'bootsequence|default|displayorder'
Write-VolumeCache -DriveLetter C
Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
'ok'
