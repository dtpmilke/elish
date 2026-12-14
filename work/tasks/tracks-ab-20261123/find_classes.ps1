Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.PSChildName
        DriverDesc = $_.GetValue('DriverDesc')
        MatchingDeviceId = $_.GetValue('MatchingDeviceId')
        ProviderName = $_.GetValue('ProviderName')
        DriverVersion = $_.GetValue('DriverVersion')
        UBWCEnable = $_.GetValue('UBWCEnable')
    }
} | ConvertTo-Json | Set-Content 'C:\elish\classes.json'
