$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = $PSScriptRoot
$log = Join-Path $root 'run.log'
$etl = Join-Path $root 'qcdx-gmu.etl'
$session = 'ElishQcdxGmuOneShot'
$instance = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$relative = 'System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$baseline = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
$candidate = 'AE858EFDC401C0BA54E6EB7620993735259EB1179CC1E2BBEB74CDDFB54FDD54'
$signer = 'C663BC6B433D4BE12AAD567BD1E5A4D01245DBCD'

function Write-Step([string]$Message) {
    Add-Content -LiteralPath $log -Value "$((Get-Date).ToString('o')) $Message" -Encoding UTF8
}

function Copy-Driver([string]$SourceDirectory, [string]$ExpectedHash) {
    & robocopy.exe $SourceDirectory (Split-Path -Parent $installed) qcdxkm8250.sys /B /COPY:DAT /IS /IT /R:0 /W:0 /NJH /NJS /NP |
        ForEach-Object { Write-Step $_ }
    $code = $LASTEXITCODE
    $actual = (Get-FileHash -LiteralPath $installed).Hash
    if ($code -ge 8 -or $actual -ne $ExpectedHash -or (Get-Acl -LiteralPath $installed).Sddl -ne $acl) {
        throw "Driver copy verification failed (Robocopy $code, SHA-256 $actual)."
    }
}

if ($env:COMPUTERNAME -ine 'EL') { throw 'Wrong tablet.' }
if (Test-Path -LiteralPath $log) { throw 'This capture can only run once.' }
Write-Step 'START'

$tracing = $false
$restore = $false
try {
    $service = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
    if (($service.ImagePath -replace '^\\SystemRoot\\','') -ine $relative -or $service.Start -ne 3) { throw 'Unexpected QCDX service configuration.' }
    $installed = Join-Path $env:SystemRoot $relative
    for ($entry = Get-Item -LiteralPath $installed; $entry -and $entry.FullName.Length -ge $env:SystemRoot.Length; $entry = $(if ($entry -is [IO.FileInfo]) { $entry.Directory } else { $entry.Parent })) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected link in driver path.' }
    }
    $acl = (Get-Acl -LiteralPath $installed).Sddl
    if ((Get-FileHash -LiteralPath $installed).Hash -ne $baseline) { throw 'Installed baseline hash changed.' }
    $node = Get-PnpDevice -PresentOnly -InstanceId $instance
    if ($node.Class -ne 'Display' -or $node.ConfigManagerErrorCode -ne 43) { throw 'Unexpected Adreno state.' }

    $backup = Join-Path $root 'backup'
    New-Item -Path $backup -ItemType Directory -Force | Out-Null
    Copy-Item -LiteralPath $installed -Destination (Join-Path $backup 'qcdxkm8250.sys')
    if ((Get-FileHash -LiteralPath "$backup\qcdxkm8250.sys").Hash -ne $baseline) { throw 'Backup hash mismatch.' }
    $test = Join-Path $root 'candidate'
    if ((Get-FileHash -LiteralPath "$test\qcdxkm8250.sys").Hash -ne $candidate) { throw 'Diagnostic hash mismatch.' }
    $baseSignature = Get-AuthenticodeSignature -LiteralPath $installed
    $testSignature = Get-AuthenticodeSignature -LiteralPath "$test\qcdxkm8250.sys"
    if ($baseSignature.SignerCertificate.Thumbprint -ne $signer -or $testSignature.SignerCertificate.Thumbprint -ne $signer -or
        $baseSignature.Status -ne $testSignature.Status -or $baseSignature.StatusMessage -ne $testSignature.StatusMessage) {
        throw "Diagnostic signature differs from baseline in Windows ($($testSignature.Status) vs $($baseSignature.Status))."
    }
    Write-Step "BACKUP_VERIFIED=$baseline"

    & logman.exe start $session -ets -o $etl -f bincirc -max 16 -p '{be491bba-e5b9-4ec1-bbc3-d439deb7df48}' 0xffffffffffffffff 0xff |
        ForEach-Object { Write-Step $_ }
    if ($LASTEXITCODE -ne 0) { throw 'ETW session did not start.' }
    $tracing = $true
    $restore = $true
    Copy-Driver $test $candidate
    Write-Step "INSTALLED=$candidate"

    $process = Start-Process -FilePath "$env:SystemRoot\System32\pnputil.exe" -ArgumentList @('/restart-device', ('"{0}"' -f $instance)) -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $root 'pnp.txt') -RedirectStandardError (Join-Path $root 'pnp-error.txt')
    if (!$process.WaitForExit(25000)) {
        Stop-Process -InputObject $process -ErrorAction SilentlyContinue
        throw 'Adreno restart timed out.'
    }
    Write-Step "PNPUTIL_EXIT=$($process.ExitCode)"
    Start-Sleep -Seconds 2
} catch {
    Write-Step "TEST_ERROR=$($_.Exception.Message)"
} finally {
    if ($tracing) {
        & logman.exe stop $session -ets | ForEach-Object { Write-Step $_ }
        Write-Step "ETW_STOP_EXIT=$LASTEXITCODE"
    }
    if ($restore) {
        try {
            $current = (Get-FileHash -LiteralPath $installed).Hash
            if ($current -ne $baseline) { Copy-Driver $backup $baseline }
            Write-Step "ROLLBACK_VERIFIED=$baseline"
        } catch {
            Write-Step "ROLLBACK_ERROR=$($_.Exception.Message)"
            throw
        }
    }
    Write-Step 'FINISHED'
}
