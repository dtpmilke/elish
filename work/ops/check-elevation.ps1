$ErrorActionPreference = 'Continue'

$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$p  = New-Object Security.Principal.WindowsPrincipal($id)
$isAdmin = $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Write-Output ("User = " + $id.Name)
Write-Output ("IsElevatedAdmin = " + $isAdmin)

Write-Output "--- integrity SIDs ---"
$id.Groups | Where-Object { $_.Value -like "S-1-16-*" } | ForEach-Object {
  $lvl = switch ($_.Value) {
    "S-1-16-12288" { "HIGH (elevated)" }
    "S-1-16-8192"  { "MEDIUM (not elevated)" }
    "S-1-16-4096"  { "LOW" }
    default { "other" }
  }
  Write-Output ("  " + $_.Value + " = " + $lvl)
}

Write-Output "--- Administrators group (S-1-5-32-544) enabled? ---"
$adminSid = New-Object Security.Principal.SecurityIdentifier("S-1-5-32-544")
try {
  $inAdmin = $p.IsInRole($adminSid)
  Write-Output ("IsInRole(Administrators) = " + $inAdmin)
} catch {
  Write-Output ("err: " + $_.Exception.Message)
}

Write-Output "=== DONE ==="
