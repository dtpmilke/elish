'=== HKLM RUN ==='
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' -EA SilentlyContinue | Format-List
'=== HKCU RUN ==='
Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' -EA SilentlyContinue | Format-List
'=== STARTUP FOLDERS ==='
Get-ChildItem "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup", "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup" -EA SilentlyContinue | Select-Object FullName
'=== RECENT TDR / DISPLAY EVENTS ==='
$bt = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$bt} -EA SilentlyContinue | Where-Object { $_.ProviderName -match 'Display|Dxgkrnl|Graphics|qcdx' } | Select-Object TimeCreated, Id, ProviderName, Message | Format-List
