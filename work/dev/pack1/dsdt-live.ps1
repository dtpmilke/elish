$ErrorActionPreference = 'Continue'
$k = Get-ChildItem 'HKLM:\HARDWARE\ACPI\DSDT' -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.GetValueNames() -contains '00000000' } | Select-Object -First 1
if ($k) { $b = $k.GetValue('00000000'); 'DSDT bytes: ' + $b.Length
  $sha = [Security.Cryptography.SHA1]::Create(); ([BitConverter]::ToString($sha.ComputeHash($b)) -replace '-','').ToLower()
  [IO.File]::WriteAllBytes('C:\elish\diag\dsdt-live.aml', $b) } else { 'нет ключа DSDT' }
