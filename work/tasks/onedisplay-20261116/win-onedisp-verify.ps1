# win-onedisp-verify.ps1 - DRAFT, read-only, runs ON the tablet (interactive session via itask, like startshot2.ps1).
# Prints what Windows sees: display-class devices, monitor devices, active screens.
# Expected after the change: ONE monitor/screen (1600x2560 panel); the ELISHDOD display device stays in Error (not started, unrelated).
$ErrorActionPreference = 'Continue'
"--- Display class (adapters)"
Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | Format-Table Status, Class, FriendlyName, InstanceId -AutoSize | Out-String -Width 200
"--- Monitor class"
Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | Format-Table Status, FriendlyName, InstanceId -AutoSize | Out-String -Width 200
"--- Screens (needs interactive desktop)"
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Screen]::AllScreens | ForEach-Object { '{0} primary={1} bounds={2}' -f $_.DeviceName, $_.Primary, $_.Bounds }
"--- WMI active monitors"
Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue | ForEach-Object { '{0} active={1}' -f $_.InstanceName, $_.Active }
