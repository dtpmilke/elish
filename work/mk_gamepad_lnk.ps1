$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut('C:\Users\user\Desktop\Gamepad.lnk')
$s.TargetPath = 'powershell.exe'
$s.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\touch_gamepad.ps1'
$s.WorkingDirectory = 'C:\elish'
$s.Save()
Write-Host "GAMEPAD_SHORTCUT_OK"

$p = Get-Process -Name '*flatout*' -EA SilentlyContinue | Select-Object -First 1
if ($p) {
    Write-Host "FlatOut2: PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,1))s Resp=$($p.Responding)"
} else {
    Write-Host "FlatOut2: not running"
}
