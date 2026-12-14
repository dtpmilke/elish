$dx = Get-PnpDevice -Class Display | Select-Object FriendlyName, InstanceId, Status, Problem
"Display device: $($dx.FriendlyName) [$($dx.Status)] Problem=$($dx.Problem)"

$p = Get-Process taskmgr -ErrorAction SilentlyContinue
if ($p) {
    "Taskmgr PID=$($p.Id) Responding=$($p.Responding)"
}
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers' -Name TdrLevel, TdrDelay, TdrDdiDelay -ErrorAction SilentlyContinue
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name FlushTLBOnEverySubmit -ErrorAction SilentlyContinue
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler' -Name EnablePreemption -ErrorAction SilentlyContinue
