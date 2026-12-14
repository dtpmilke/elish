$log = 'C:\elish\inspect.txt'
"=== Start Inspect ===" | Out-File -Encoding utf8 $log

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$root = [System.Windows.Automation.AutomationElement]::RootElement
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, 'Настройки')
$win = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
if (-not $win) {
    "Settings window not found" | Out-File -Append -Encoding utf8 $log
    exit 0
}

"Found Settings window: $($win.Current.Name)" | Out-File -Append -Encoding utf8 $log

$condSlider = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Slider)
$sliders = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condSlider)
foreach ($s in $sliders) {
    $pat = $s.GetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern)
    "Slider Name: '$($s.Current.Name)', Value: $($pat.Current.Value), Min: $($pat.Current.Minimum), Max: $($pat.Current.Maximum)" | Out-File -Append -Encoding utf8 $log
}

$condText = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
$texts = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condText)
foreach ($t in $texts) {
    if ($t.Current.Name -match 'яркост|монитор|внешн|автомат|освещен|цвет') {
        "Text: $($t.Current.Name)" | Out-File -Append -Encoding utf8 $log
    }
}
