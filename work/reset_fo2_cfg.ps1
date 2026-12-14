taskkill /F /IM FlatOut2.exe 2>$null | Out-Null
Remove-Item "C:\Games\FlatOut 2\Savegame\device.cfg" -Force -EA SilentlyContinue
Write-Host "Stopped FlatOut2 and reset device.cfg so setup dialog appears on next launch"
