$tbDir = 'C:\elish\TBVGPE'
Remove-Item $tbDir -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive -Path 'C:\elish\TBVGPE_clean.zip' -DestinationPath $tbDir -Force
Remove-Item 'C:\elish\TBVGPE_clean.zip' -Force -ErrorAction SilentlyContinue

$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut('C:\Users\user\Desktop\TBVGPE.lnk')
$lnk.TargetPath = "$tbDir\TBVGPE.exe"
$lnk.WorkingDirectory = $tbDir
$lnk.IconLocation = "$tbDir\Assets\Icons\tbvgpe.ico"
$lnk.Save()

Unregister-ScheduledTask -TaskName 'test_tbvgpe' -Confirm:$false -ErrorAction SilentlyContinue
Write-Host 'TBVGPE installed as a separate optional shortcut. Gamepad.lnk is reserved for the touch overlay.'
