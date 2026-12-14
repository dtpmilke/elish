# bench_ui_latency.ps1
Add-Type -AssemblyName System.Windows.Forms

$res = [ordered]@{}

# Test 1: Start Menu Open/Close
$sw = [System.Diagnostics.Stopwatch]::StartNew()
[System.Windows.Forms.SendKeys]::SendWait("^{ESC}") # Open Start
Start-Sleep -Milliseconds 400
$sw.Stop()
$res['Start_Menu_Open_ms'] = $sw.ElapsedMilliseconds

$sw.Restart()
[System.Windows.Forms.SendKeys]::SendWait("^{ESC}") # Close Start
Start-Sleep -Milliseconds 200
$sw.Stop()
$res['Start_Menu_Close_ms'] = $sw.ElapsedMilliseconds

# Test 2: System Settings Open/Close
$sw.Restart()
$p = Start-Process "ms-settings:" -PassThru
$opened = $false
for ($i=0; $i -lt 20; $i++) {
    if (Get-Process SystemSettings -ErrorAction SilentlyContinue) {
        $opened = $true
        break
    }
    Start-Sleep -Milliseconds 100
}
$sw.Stop()
$res['Settings_Launch_ms'] = $sw.ElapsedMilliseconds

Start-Sleep -Milliseconds 1000

$sw.Restart()
Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
$sw.Stop()
$res['Settings_Close_ms'] = $sw.ElapsedMilliseconds

$res | ConvertTo-Json
