$out = @{}

# 1. FontCache files
$out['FontCache'] = Get-ChildItem -Path 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache' -EA SilentlyContinue | Select-Object Name, Length, LastWriteTime

# 2. FontCache Service
$out['FontCacheService'] = Get-Service -Name 'FontCache', 'FontCache3.0.0.0' -EA SilentlyContinue | Select-Object Name, Status, StartType

# 3. Class 0002 / 0003 keys
$out['Class_0002_UBWC'] = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002' -EA SilentlyContinue).UBWCEnable
$out['Class_0003_UBWC'] = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003' -EA SilentlyContinue).UBWCEnable

# 4. Volume C dirty status
$fsutil = & fsutil dirty query C:
$out['Fsutil'] = $fsutil

# 5. nvtbb service parameters
$out['nvtbb_params'] = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\nvtbb\Parameters' -EA SilentlyContinue

$out | ConvertTo-Json -Depth 3 | Set-Content 'C:\elish\diag_step2.json'
