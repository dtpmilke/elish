New-Item -Path 'HKCU:\SOFTWARE\Microsoft\Avalon.Graphics' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\SOFTWARE\Microsoft\Avalon.Graphics' -Name 'DisableHWAcceleration' -Value 1 -Type DWord
Start-Process -FilePath 'C:\elish\TBVGPE\TBVGPE.exe' -WorkingDirectory 'C:\elish\TBVGPE'
