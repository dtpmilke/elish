# bwclamp-reg.ps1 [-Write] [-Remove] — AS4: потолок ПОЛОСЫ GPU: DxKMD\GRAPHICS\GRAPHICS_BW_CONTROL\MinClampPstate=7 (bw = 10 − pstate ⇒ bw ≤ 3). Потолок частоты (GRAPHICS_FREQ_CONTROL\MinClampPstate=5) не трогает.
# Ключ: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_BW_CONTROL, MinClampPstate (DWORD) = 7 (CLAMP-REG.md: P007, 11 pstate, слот j=3).
# Читается прямо (bl 0x26e3d0 @0x262098, подключ "<компонент>\<имя контроля>"), один раз при старте устройства.
# -Write: записать MinClampPstate=7 + Flush + перечитать.
# -Remove: удалить MinClampPstate в GRAPHICS_BW_CONTROL; пустой подключ удалить. Без ключей — только чтение.
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$base = 'SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS'
$sub = $base + '\GRAPHICS_BW_CONTROL'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -and $Remove) { throw 'Write и Remove одновременно' }
if ($Write) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($sub)
  $k.SetValue('MinClampPstate', 7, [Microsoft.Win32.RegistryValueKind]::DWord)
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
