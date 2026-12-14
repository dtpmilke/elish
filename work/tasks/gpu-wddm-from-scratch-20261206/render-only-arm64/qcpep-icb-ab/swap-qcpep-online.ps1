param([switch]$Rollback)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
if ((hostname) -ne 'el') { throw 'Wrong tablet' }
$dir=Join-Path $env:ProgramData 'ElishQcpepIcb-20261207'
$expectedPath='System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
$service=Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\qcpep
if ($service.ImagePath -ine $expectedPath -or $service.Start -ne 0) { throw 'Unexpected qcpep service configuration' }
$path=Join-Path $env:SystemRoot $expectedPath
$baseHash='167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'
$testHash='12675DF11D333D90C6A5CA54A48C1D5236473C8E7D339B6C0EFD6076E1899E75'
$thumb='C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD'
$backup="$dir\backup"
$source="$dir\candidate"
if ((Get-FileHash "$backup\qcpep8250.sys").Hash -ne $baseHash) { throw 'Backup hash mismatch' }
$from=$baseHash
$to=$testHash
if ($Rollback) {
    $source=$backup
    $from=$testHash
    $to=$baseHash
}
if ((Get-FileHash "$source\qcpep8250.sys").Hash -ne $to) { throw 'Source hash mismatch' }
$sig=Get-AuthenticodeSignature "$source\qcpep8250.sys"
$baselineSig=Get-AuthenticodeSignature "$backup\qcpep8250.sys"
if ($sig.SignerCertificate.Thumbprint -ne $thumb -or $baselineSig.SignerCertificate.Thumbprint -ne $thumb -or $sig.Status -ne $baselineSig.Status -or $sig.StatusMessage -ne $baselineSig.StatusMessage) { throw 'Tablet source signature differs from known working baseline' }
for ($item=Get-Item -LiteralPath $path; $item -and $item.FullName.Length -ge $env:SystemRoot.Length; $item=$(if ($item -is [IO.FileInfo]) { $item.Directory } else { $item.Parent })) {
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point: $($item.FullName)" }
}
if ((Get-FileHash $path).Hash -ne $from) { throw 'Installed driver changed' }
$destination=Split-Path -Parent $path
$acl=(Get-Acl -LiteralPath $path).Sddl
& robocopy.exe $source $destination qcpep8250.sys /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP
$copyCode=$LASTEXITCODE
$actual=(Get-FileHash $path).Hash
"ROBOCOPY=$copyCode DRIVER_SHA256=$actual"
if ($actual -ne $to -or $copyCode -ge 8 -or (Get-Acl -LiteralPath $path).Sddl -ne $acl) {
    if ($actual -ne $baseHash) {
        & robocopy.exe $backup $destination qcpep8250.sys /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP
        if ((Get-FileHash $path).Hash -ne $baseHash) { throw 'Immediate restore failed. Offline recovery required before reboot.' }
    }
    throw 'Replacement failed. Baseline verified on disk.'
}