# find_tray_button.ps1
$taskScript = @'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes

$tray = [System.Windows.Automation.AutomationElement]::RootElement.FindFirst(
    [System.Windows.Automation.TreeScope]::Children,
    (New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ClassNameProperty, "Shell_TrayWnd"
    ))
)

if ($tray) {
    # Find all buttons in taskbar
    $buttons = $tray.FindAll(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
            [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
            [System.Windows.Automation.ControlType]::Button
        ))
    )
    $list = @()
    foreach ($b in $buttons) {
        $rect = $b.Current.BoundingRectangle
        $list += [PSCustomObject]@{
            Name = $b.Current.Name
            AutomationId = $b.Current.AutomationId
            X = [int]$rect.X
            Y = [int]$rect.Y
            Width = [int]$rect.Width
            Height = [int]$rect.Height
        }
    }
    $list | ConvertTo-Json | Set-Content 'C:\elish\tray_buttons.json'
} else {
    "NO_TRAY" | Set-Content 'C:\elish\tray_buttons.json'
}
'@

$taskScript | Set-Content -Encoding UTF8 'C:\elish\run_tray.ps1'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\run_tray.ps1'
Register-ScheduledTask -TaskName 'elish-tray' -Action $act -User 'user' -Force | Out-Null
Start-ScheduledTask -TaskName 'elish-tray'

for ($i=0; $i -lt 30; $i++) {
    if (Test-Path 'C:\elish\tray_buttons.json') { break }
    Start-Sleep -Milliseconds 500
}

Unregister-ScheduledTask -TaskName 'elish-tray' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item 'C:\elish\run_tray.ps1' -Force -ErrorAction SilentlyContinue

if (Test-Path 'C:\elish\tray_buttons.json') {
    Get-Content 'C:\elish\tray_buttons.json'
}
