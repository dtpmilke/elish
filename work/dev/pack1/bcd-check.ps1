$ErrorActionPreference = 'Continue'
'S: exists: ' + (Test-Path S:\EFI\Microsoft\Boot\BCD)
if (-not (Test-Path S:\EFI\Microsoft\Boot\BCD)) { 'ESP не смонтирован'; Get-Partition -DiskNumber 0 -PartitionNumber 35 | Select-Object PartitionNumber,DriveLetter,Size | Format-List | Out-String }
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum all 2>&1' | Select-String 'identifier|description|debug|bootsequence|displayorder|default' 
