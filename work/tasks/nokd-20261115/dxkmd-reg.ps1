# dxkmd-reg.ps1 -Sub <подключ под DxKMD> -Name <значение> [-Value N | -Remove] — DWORD в HKLM\SOFTWARE\QCOM\Drivers\DxKMD\<Sub>.
# Без -Value/-Remove — только чтение (SHA qcdx, Start, всё дерево DxKMD).
# -Value N: записать DWORD + Flush + перечитать. -Remove: удалить только это значение; пустые подключи удаляются снизу вверх до DxKMD.
# Путь qcdx: DxKMD\GRAPHICS\<секция> (разбор 0x26c770/0x26e3d0, E1cw подтвердил ForceActive). Снимок реестра — при StartDevice ⇒ писать до gpu-arm.
param([Parameter(Mandatory = $true)][string]$Sub, [Parameter(Mandatory = $true)][string]$Name, [int]$Value = -1, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = 'SOFTWARE\QCOM\Drivers\DxKMD'
"QCDX Start = " + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Recurse -Filter qcdxkm8250.sys -EA SilentlyContinue |
  ForEach-Object { "sys " + (Get-FileHash $_.FullName -Algorithm SHA1).Hash + " " + $_.FullName }
"--- DxKMD before:"
if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
if ($Value -ge 0 -and $Remove) { throw 'Value и Remove одновременно' }
$full = $root + '\' + $Sub
if ($Value -ge 0) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($full)
  $k.SetValue($Name, $Value, [Microsoft.Win32.RegistryValueKind]::DWord)
  $k.Flush(); $k.Close()
  "WROTE $full\$Name = $Value"
}
if ($Remove) {
  $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($full, $true)
  if ($k) {
    $k.DeleteValue($Name, $false); $k.Flush(); $k.Close()
    "REMOVED $full\$Name"
    $p = $full
    while ($p -ne $root) {
      $kk = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($p)
      if (-not $kk) { break }
      $empty = ($kk.ValueCount -eq 0 -and $kk.SubKeyCount -eq 0); $kk.Close()
      if (-not $empty) { break }
      [Microsoft.Win32.Registry]::LocalMachine.DeleteSubKey($p, $false); "DELETED empty $p"
      $p = $p.Substring(0, $p.LastIndexOf('\'))
    }
  } else { "key absent: $full" }
}
if ($Value -ge 0 -or $Remove) {
  "--- DxKMD after:"
  if (Test-Path HKLM:\SOFTWARE\QCOM\Drivers\DxKMD) { cmd /c 'reg query HKLM\SOFTWARE\QCOM\Drivers\DxKMD /s 2>&1' } else { 'DxKMD key absent' }
}
