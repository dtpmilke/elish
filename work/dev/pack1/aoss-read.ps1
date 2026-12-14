$p = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst
'Sleep_T=' + [DateTime]::FromFileTimeUtc([int64]$p.Sleep_T).ToLocalTime().ToString('s') + ' aosd=' + $p.Sleep_aosd_Count + ' cxsd=' + $p.Sleep_cxsd_Count + ' ddr=' + $p.Sleep_ddr_Count + ' apssValid=' + $p.Sleep_apss_Valid
Get-Date -Format s
