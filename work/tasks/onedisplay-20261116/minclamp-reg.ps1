# minclamp-reg.ps1 [-Write] [-Remove] — AS3: потолок частоты GPU через PMCL-контроль GRAPHICS_FREQ_CONTROL (CLAMP-REG.md).
# Ключ: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL, MinClampPstate (DWORD) = 5  (pstate 0 = 670 МГц; 5 = 315 МГц = perf 4).
# Читается прямо (bl 0x26e3d0 @0x262098, подключ "<компонент>\<имя контроля>"), один раз при старте устройства.
# -Write: удалить AutoEnableStablePowerState из DxKMD\GRAPHICS (откат AS2; ключ не применялся) и записать MinClampPstate=5 + Flush + перечитать.
# -Remove: удалить MinClampPstate; пустые GRAPHICS_FREQ_CONTROL и GRAPHICS удалить. Без ключей — только чтение.
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$base = 'SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS'
$sub = $base + '\GRAPHICS_FREQ_CONTROL'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -and $Remove) { throw 'Write и Remove одновременно' }
if ($Write) {
  $g = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($base)
  $g.DeleteValue('AutoEnableStablePowerState', $false)
  $g.Flush(); $g.Close()
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($sub)
  $k.SetValue('MinClampPstate', 5, [Microsoft.Win32.RegistryValueKind]::DWord)
  $k.Flush(); $k.Close()
}
if ($Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($sub, $true)
  if ($k) {
    $k.DeleteValue('MinClampPstate', $false)
    $empty = ($k.ValueCount -eq 0 -and $k.SubKeyCount -eq 0); $k.Flush(); $k.Close()
    if ($empty) { [Microsoft.Win32.Registry]::LocalMachine.DeleteSubKey($sub, $false) }
  }
  $g = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($base, $true)
  if ($g) {
    $empty = ($g.ValueCount -eq 0 -and $g.SubKeyCount -eq 0); $g.Close()
    if ($empty) { [Microsoft.Win32.Registry]::LocalMachine.DeleteSubKey($base, $false) }
  }
}
if ($Write -or $Remove) {
  "--- DxKMD after:"
  if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
}
