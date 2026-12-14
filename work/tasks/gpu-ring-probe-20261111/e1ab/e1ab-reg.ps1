# e1ab-reg.ps1 [-Write] [-Remove] — E1ab: HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DCVS\Enable (DWORD). Без ключей — только чтение.
param([switch]$Write, [switch]$Remove)
$ErrorActionPreference = 'Stop'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
"armed = " + (Test-Path C:\elish\gpu\armed)
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Write -or $Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey('SOFTWARE\QCOM\Drivers\DxKMD\DCVS')
  if ($Write) { $k.SetValue('Enable', 1, [Microsoft.Win32.RegistryValueKind]::DWord) }
  if ($Remove) { $k.DeleteValue('Enable', $false) }
  $k.Flush(); $k.Close()
  "--- DxKMD after:"
  cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1'
}
