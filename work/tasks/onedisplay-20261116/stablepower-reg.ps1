# stablepower-reg.ps1 [-Write] [-Remove] — AS2: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS, значение AutoEnableStablePowerState (DWORD)=1: фиксированное P-состояние GPU (потолок частоты), чтение тем же путём 0x26e3d0, что ForceActive/DisableExternal (0x261618).
# Путь по разбору 0x26c770/0x26e3d0: DxKMD\<ENGINE=GRAPHICS>\... (E1ab/E1cu писали без GRAPHICS — не читалось).
# Без ключей — только чтение (SHA qcdx, Start, дерево DxKMD). -Write: AutoEnableStablePowerState=1 + Flush + перечитать.
# -Remove: откат — удалить только значение AutoEnableStablePowerState; ключ GRAPHICS удаляется, только если пуст и создан этим скриптом (пуст).
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -and $Remove) { throw 'Write и Remove одновременно' }
if ($Write) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey('SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS')
  $k.SetValue('AutoEnableStablePowerState', 1, [Microsoft.Win32.RegistryValueKind]::DWord)
  $k.Flush(); $k.Close()
}
if ($Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS', $true)
  if ($k) {
    $k.DeleteValue('AutoEnableStablePowerState', $false)
    $empty = ($k.ValueCount -eq 0 -and $k.SubKeyCount -eq 0); $k.Flush(); $k.Close()
    if ($empty) { [Microsoft.Win32.Registry]::LocalMachine.DeleteSubKey('SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS', $false) }
  }
}
if ($Write -or $Remove) {
  "--- DxKMD after:"
  if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
}
