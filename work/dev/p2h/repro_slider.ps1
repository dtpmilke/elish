$ErrorActionPreference = 'Continue'
$G = 'aded5e82-b909-4619-9949-f5d71dac0bcb'
$events = New-Object System.Collections.ArrayList
$sub = Register-CimIndicationEvent -Namespace root\wmi -ClassName WmiMonitorBrightnessEvent -SourceIdentifier brt -Action {
    [void]$Event.MessageData.Add(('{0:HH:mm:ss.fff} EVT {1}' -f (Get-Date), $Event.SourceEventArgs.NewEvent.Brightness))
} -MessageData $events

function Read-State($tag) {
    $cur = (Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object -First 1).CurrentBrightness
    $q = powercfg /q SCHEME_CURRENT SUB_VIDEO $G | Select-String '0x0000'
    $ac = [Convert]::ToInt32(($q[-2].ToString() -split ':')[-1].Trim(), 16)
    $dc = [Convert]::ToInt32(($q[-1].ToString() -split ':')[-1].Trim(), 16)
    $reg = (Get-ItemProperty HKLM:\SOFTWARE\elish -EA SilentlyContinue).Brightness
    [void]$events.Add(('{0:HH:mm:ss.fff} {1}: WMI={2} AC={3} DC={4} REG={5}' -f (Get-Date), $tag, $cur, $ac, $dc, $reg))
}

Read-State 'start'
foreach ($v in 30, 70, 90, 50) {
    powercfg /setacvalueindex SCHEME_CURRENT SUB_VIDEO $G $v
    powercfg /setdcvalueindex SCHEME_CURRENT SUB_VIDEO $G $v
    powercfg /setactive SCHEME_CURRENT
    Start-Sleep -Milliseconds 300; Read-State "set$v+0.3s"
    Start-Sleep -Seconds 2;        Read-State "set$v+2.3s"
}
Unregister-Event brt -EA SilentlyContinue
$events | ForEach-Object { $_ }
'=== elishbl.log ==='
Get-Content C:\Windows\elishbl.log -Tail 12
'=== sync.log ==='
Get-Content C:\elish\brightness-sync.log -Tail 12
