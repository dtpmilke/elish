# kd-link.ps1 — after tablet reboot: bring host USB-NIC up and pin 169.254.2.3/16
# Target dbgsettings poll HOST=169.254.2.3 PORT=50005; host must own that IP.
$ifName = 'Ethernet 2'
$kdIp   = '169.254.2.3'
$log = "$env:TEMP\kd-link.log"
"--- $(Get-Date -Format o) start" | Out-File $log

# 1) wait for link up to 120s
$up = $false
for ($i = 0; $i -lt 24; $i++) {
  $a = Get-NetAdapter -Name $ifName -ErrorAction SilentlyContinue
  if ($a -and $a.Status -eq 'Up') { $up = $true; break }
  Start-Sleep 5
}
"link up: $up" | Out-File $log -Append
if (-not $up) { "FAIL: no link"; exit 1 }

# 2) drop APIPA, pin static kd IP
Remove-NetIPAddress -InterfaceAlias $ifName -AddressFamily IPv4 -Confirm:$false -ErrorAction SilentlyContinue
New-NetIPAddress -InterfaceAlias $ifName -IPAddress $kdIp -PrefixLength 16 -Confirm:$false -ErrorAction Stop | Out-Null
Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias $ifName | Format-Table InterfaceAlias,IPAddress -AutoSize | Out-File $log -Append
"OK" | Out-File $log -Append
