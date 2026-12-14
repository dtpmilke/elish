$ErrorActionPreference = 'Continue'
Register-CimIndicationEvent -Namespace root/wmi -ClassName WmiMonitorBrightnessEvent -SourceIdentifier 'BrtEvt' -ErrorAction Stop
Start-Sleep -Milliseconds 200
$m = Get-WmiObject -Namespace root/wmi -Class WmiMonitorBrightnessMethods
$m.WmiSetBrightness(1, 65)
Start-Sleep -Milliseconds 800
$ev = Get-Event -SourceIdentifier 'BrtEvt' -ErrorAction SilentlyContinue
Unregister-Event -SourceIdentifier 'BrtEvt' -ErrorAction SilentlyContinue
if ($ev) {
    "EVENT_RECEIVED: " + $ev.SourceEventArgs.NewEvent.Brightness
} else {
    "NO_EVENT"
}
