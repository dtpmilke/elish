# e1g-reg.ps1 [-Write] [-Remove] — E1g: проверка состояния и DxKMD\VIDEO\DisableVideo=1.
# Без ключей — только чтение. -Write: записать DWORD 1 + Flush + перечитать. -Remove: откат (удалить значение).
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
"armed = " + (Test-Path C:\elish\gpu\armed) + $(if (Test-Path C:\elish\gpu\armed) { ' (' + (Get-Content C:\elish\gpu\armed) + ')' })
"elishbat Guard = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat -EA SilentlyContinue).Guard
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -or $Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey('SOFTWARE\QCOM\Drivers\DxKMD\VIDEO')
  if ($Write) { $k.SetValue('DisableVideo', 1, [Microsoft.Win32.RegistryValueKind]::DWord) }
  if ($Remove) { $k.DeleteValue('DisableVideo', $false) }
  $k.Flush(); $k.Close()
  "--- DxKMD after:"
  cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1'
}
