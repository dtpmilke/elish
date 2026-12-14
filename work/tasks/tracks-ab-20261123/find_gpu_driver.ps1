Get-PnpDevice -Class Display | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0000' | Select-Object DriverDesc, DriverVersion, ProviderName, InfPath, MatchingDeviceId | Format-List
Get-ChildItem -Path C:\Windows\System32\DriverStore\FileRepository -Filter "*qcdx*.sys" -Recurse -EA SilentlyContinue | Select-Object FullName, Length, LastWriteTime | Format-List
Get-ChildItem -Path C:\Windows\System32\drivers -Filter "*qcdx*" -EA SilentlyContinue | Select-Object FullName, Length, LastWriteTime | Format-List
