$p = "HKLM:\SOFTWARE\elish"
if (-not (Test-Path $p)) { New-Item -Path $p -Force | Out-Null }
$cur = (Get-ItemProperty -Path $p -Name "Brightness" -ErrorAction SilentlyContinue).Brightness
Write-Output "Current registry Brightness: $cur"
# Toggle to trigger registry change event in elishbl Worker
Set-ItemProperty -Path $p -Name "Brightness" -Value 76 -Type DWord
Start-Sleep -Milliseconds 200
Set-ItemProperty -Path $p -Name "Brightness" -Value 75 -Type DWord
Write-Output "Triggered Brightness key event in HKLM:\SOFTWARE\elish"
