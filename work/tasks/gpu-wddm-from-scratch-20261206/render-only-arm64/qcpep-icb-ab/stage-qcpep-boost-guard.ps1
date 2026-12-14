param([Parameter(Mandatory)][ValidateSet('lpi','merged')][string]$Variant)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = $PSScriptRoot
$log = Join-Path $root 'stage.log'
$baseline = '167CA99636E9A955D2249E423009C1787026BDB756EBD1BD289EA3041A06D648'
$guard = '6CDA252D358AF1F5B0E21ABCCEF109A47B7F5DCDAE117E38B5C773DCECAFCD50'
$combined = '5CC241139149C3D51415017B4E0D99BB09471DD0CA1B1E9779A74505362A701F'
$signer = 'C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD'

function Write-Step([string]$Message) {
    Add-Content -LiteralPath $log -Value "$((Get-Date).ToString('o')) $Message" -Encoding UTF8
}

if ($env:COMPUTERNAME -ine 'EL') { throw 'Wrong tablet.' }
if (Test-Path -LiteralPath $log) { throw 'Stage already attempted.' }
$key = 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep'
$relative = 'System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
$service = Get-ItemProperty $key
if ($service.ImagePath -ine $relative -or $service.Start -ne 0 -or
    (Get-ItemProperty "$key\Parameters").EnableProcessorManagement -ne 0) { throw 'Unexpected qcpep configuration.' }
$path = Join-Path $env:SystemRoot $relative
$parent = Split-Path -Parent $path
for ($entry = Get-Item -LiteralPath $path; $entry -and $entry.FullName.Length -ge $env:SystemRoot.Length; $entry = $(if ($entry -is [IO.FileInfo]) { $entry.Directory } else { $entry.Parent })) {
    if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected link in driver path.' }
}
$from = if ($Variant -eq 'lpi') { $baseline } else { $guard }
$to = if ($Variant -eq 'lpi') { $guard } else { $combined }
if ((Get-FileHash $path).Hash -ne $from) { throw 'Unexpected installed driver hash.' }
$candidate = Join-Path $root 'candidate'
$file = Join-Path $candidate 'qcpep8250.sys'
if ((Get-FileHash $file).Hash -ne $to) { throw 'Candidate hash mismatch.' }
$a = Get-AuthenticodeSignature -LiteralPath $path
$b = Get-AuthenticodeSignature -LiteralPath $file
if ($a.SignerCertificate.Thumbprint -ne $signer -or $b.SignerCertificate.Thumbprint -ne $signer -or
    $a.Status -ne $b.Status -or $a.StatusMessage -ne $b.StatusMessage) { throw 'Candidate signature differs from baseline in Windows.' }

$backup = Join-Path $root 'backup'
New-Item $backup -ItemType Directory | Out-Null
Copy-Item -LiteralPath $path -Destination "$backup\qcpep8250.sys"
if ((Get-FileHash "$backup\qcpep8250.sys").Hash -ne $from) { throw 'Backup driver hash mismatch.' }
& reg.exe save HKLM\SYSTEM "$backup\SYSTEM.hiv" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed.' }
Write-Step "DRIVER_BACKUP_SHA256=$from"
Write-Step "SYSTEM_BACKUP_SHA256=$((Get-FileHash "$backup\SYSTEM.hiv").Hash)"

$acl = (Get-Acl -LiteralPath $path).Sddl
function Copy-Verified([string]$Directory, [string]$Expected) {
    & robocopy.exe $Directory $parent qcpep8250.sys /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP |
        ForEach-Object { Write-Step $_ }
    if ($LASTEXITCODE -ge 8 -or (Get-FileHash $path).Hash -ne $Expected -or (Get-Acl $path).Sddl -ne $acl) {
        throw 'Driver copy did not verify.'
    }
}
try {
    Copy-Verified $candidate $to
    Write-Step "INSTALLED_SHA256=$to"
} catch {
    if ((Get-FileHash $path).Hash -ne $from) { Copy-Verified $backup $from }
    Write-Step "RESTORED_SHA256=$from"
    throw
}
Get-Content -LiteralPath $log
