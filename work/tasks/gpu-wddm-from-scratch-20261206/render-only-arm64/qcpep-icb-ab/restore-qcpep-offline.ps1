$ErrorActionPreference='Stop'
$baseHash='167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'
$testHash='12675DF11D333D90C6A5CA54A48C1D5236473C8E7D339B6C0EFD6076E1899E75'
$backup=Join-Path $PSScriptRoot 'backup\qcpep8250.sys'
if ((Get-FileHash -LiteralPath $backup).Hash -ne $baseHash) { throw 'Incorrect rollback source' }
$disks=@(Get-Disk | Where-Object { $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288 })
if ($disks.Count -ne 1) { throw 'Tablet Mass Storage disk not found' }
$part=Get-Partition -DiskNumber $disks[0].Number -PartitionNumber 36
if ($part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or $part.Size -ne 70472675328) { throw 'Windows partition identity changed' }
$added=$false
try {
 if (-not [char]::IsLetter($part.DriveLetter)) {
  Add-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AssignDriveLetter
  $added=$true
  $part=Get-Partition -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber
 }
 $mount="$($part.DriveLetter):\"
 $win=Join-Path $mount 'Windows'
 $path=Join-Path $win 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
 for ($item=Get-Item -LiteralPath $path; $item -and $item.FullName.Length -ge $win.Length; $item=$(if ($item -is [IO.FileInfo]) { $item.Directory } else { $item.Parent })) {
  if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point: $($item.FullName)" }
 }
 $actual=(Get-FileHash -LiteralPath $path).Hash
 if ($actual -eq $testHash) {
  $acl=(Get-Acl -LiteralPath $path).Sddl
  & robocopy.exe (Split-Path -Parent $backup) (Split-Path -Parent $path) qcpep8250.sys /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP
  if ($LASTEXITCODE -ge 8 -or (Get-FileHash -LiteralPath $path).Hash -ne $baseHash -or (Get-Acl -LiteralPath $path).Sddl -ne $acl) { throw 'Offline rollback verification failed' }
 } elseif ($actual -ne $baseHash) { throw 'Unexpected qcpep on tablet disk' }
 Write-VolumeCache -DriveLetter $part.DriveLetter
 "OFFLINE_ROLLBACK_VERIFIED=$baseHash"
} finally {
 if ($added -and $mount) { Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AccessPath $mount }
}