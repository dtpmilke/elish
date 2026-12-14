# sleepmode-reg.ps1 [-Write] [-Remove] — E1cu: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\A6x\SleepMode (DWORD).
# Без ключей — только чтение (SHA qcdx, Start, состояние DxKMD). -Write: SleepMode=0 + Flush + перечитать.
# -Remove: откат — удалить только значение SleepMode; ключ A6x удаляется, только если он пуст.
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -and $Remove) { throw 'Write и Remove одновременно' }
if ($Write) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey('SOFTWARE\QCOM\Drivers\DxKMD\A6x')
  $k.SetValue('SleepMode', 0, [Microsoft.Win32.RegistryValueKind]::DWord)
  $k.Flush(); $k.Close()
}
if ($Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SOFTWARE\QCOM\Drivers\DxKMD\A6x', $true)
  if ($k) {
    $k.DeleteValue('SleepMode', $false)
    $empty = ($k.ValueCount -eq 0 -and $k.SubKeyCount -eq 0); $k.Flush(); $k.Close()
    if ($empty) { [Microsoft.Win32.Registry]::LocalMachine.DeleteSubKey('SOFTWARE\QCOM\Drivers\DxKMD\A6x', $false) }
  }
}
if ($Write -or $Remove) {
  "--- DxKMD after:"
  if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
}
