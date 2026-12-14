param([switch]$ResumePaused,[switch]$NativeQemu,[switch]$SoftwareCpu,[switch]$Headless,[switch]$FixedProbe,[switch]$CertUtil,[switch]$Lifecycle,[switch]$TraceDxgStart,[switch]$VirtioDisplay,[ValidateSet('poststart','caps','capstrace')][string]$Followup)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot 'runtime'
$qemu = Join-Path $runtime 'qemu-system-x86_64.exe'
$disk = Join-Path $PSScriptRoot $(if ($VirtioDisplay) { 'Elish-Qemu-VirtioDisplay-x64.qcow2' } elseif ($Followup) { "Elish-Qemu-$Followup-x64.qcow2" } elseif ($Lifecycle) { 'Elish-Qemu-Lifecycle-x64.qcow2' } elseif ($CertUtil) { 'Elish-Qemu-CertUtil-x64.qcow2' } elseif ($FixedProbe) { 'Elish-Qemu-PciRetry-x64.qcow2' } elseif ($NativeQemu) { 'Elish-Qemu-Fresh-x64.qcow2' } else { 'Elish-Qemu-Smoke-x64.vhdx' })
$diskFormat = if ($VirtioDisplay -or $NativeQemu -or $FixedProbe -or $CertUtil -or $Lifecycle -or $Followup) { 'qcow2' } else { 'vhdx' }
$port = 'ElishA6xxQemuSmoke'
$qmpPort = 47219
$efi = @(Get-ChildItem -LiteralPath $runtime -File -Recurse -Filter 'edk2-x86_64-code.fd' | Select-Object -First 2)
$vars = @(Get-ChildItem -LiteralPath $runtime -File -Recurse -Filter 'edk2-i386-vars.fd' | Select-Object -First 2)
if ($efi.Count -ne 1 -or $vars.Count -ne 1) { throw 'Non-secure OVMF code or variable template missing.' }
$vmVars = Join-Path $PSScriptRoot $(if ($VirtioDisplay) { 'qemu-virtio-display-ovmf-vars.fd' } elseif ($Followup) { "qemu-$Followup-ovmf-vars.fd" } elseif ($Lifecycle) { 'qemu-lifecycle-ovmf-vars.fd' } elseif ($CertUtil) { 'qemu-certutil-ovmf-vars.fd' } elseif ($FixedProbe) { 'qemu-retry-ovmf-vars.fd' } elseif ($NativeQemu) { 'qemu-fresh-ovmf-vars.fd' } else { 'qemu-ovmf-vars.fd' })
if (-not (Test-Path -LiteralPath $vmVars)) { Copy-Item -LiteralPath $vars[0].FullName -Destination $vmVars }
$diskReady = if ($VirtioDisplay) { 'QEMU_VIRTIO_DISPLAY_READY' } elseif ($Followup) { "QEMU_${Followup}_READY" } elseif ($Lifecycle) { 'QEMU_LIFECYCLE_READY' } elseif ($CertUtil) { 'QEMU_CERTUTIL_READY' } elseif ($FixedProbe) { 'QEMU_PCI_RETRY_READY' } elseif ($NativeQemu) { 'QEMU_QCOW2_READY' } else { 'QEMU_GUEST_DISK_READY' }
$prepareLog = if ($VirtioDisplay -or $FixedProbe -or $CertUtil -or $Lifecycle -or $Followup) { 'probe-retry.log' } else { 'prepare-disk.log' }
if (-not (Select-String -LiteralPath (Join-Path $PSScriptRoot $prepareLog) -SimpleMatch $diskReady -Quiet) -or
    -not (Test-Path -LiteralPath $disk)) { throw 'Guest disk setup did not complete.' }
$existing = @(Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" | Where-Object {
    $_.ExecutablePath -eq $qemu -and $_.CommandLine -like "*path=$port *" -and $_.CommandLine -match ' -S$'
})
if (($ResumePaused -and $existing.Count -ne 1) -or (-not $ResumePaused -and $existing.Count)) {
    throw 'Unexpected dedicated QEMU process inventory.'
}
$tag = Get-Date -Format 'yyyyMMdd-HHmmss'
$log = Join-Path $PSScriptRoot "kd-qemu-$tag.log"
$resources = if ($Headless) { @('-smp 2', '-m 4096', '-display none') } else { @('-smp 4', '-m 8192') }
$video = if ($VirtioDisplay) { @('-vga none', '-device virtio-vga,disable-legacy=on,id=elish-vio') }
    else { @('-vga std', '-device virtio-gpu-pci,disable-legacy=on') }
$qemuArgs = @(
    '-name Elish-Qemu-Smoke-x64',
    '-machine q35,smm=off',
    $(if (-not $SoftwareCpu) { '-accel whpx' }),
    '-accel tcg,thread=multi',
    '-cpu max'
) + $resources + $video + @(
    '-nic none',
    ('-drive "if=pflash,format=raw,readonly=on,file={0}"' -f $efi[0].FullName),
    ('-drive "if=pflash,format=raw,file={0}"' -f $vmVars),
    ('-drive "if=ide,format={0},file={1}"' -f $diskFormat,$disk),
    "-chardev pipe,id=kd,path=$port",
    '-serial chardev:kd',
    ('-serial "file:{0}"' -f (Join-Path $PSScriptRoot "guest-com2-$tag.log")),
    "-qmp tcp:127.0.0.1:${qmpPort},server=on,wait=off",
    '-S'
) | Where-Object { $_ }
if ($ResumePaused) {
    $vm = Get-Process -Id $existing[0].ProcessId
} else {
    $vm = Start-Process -FilePath $qemu -ArgumentList $qemuArgs -WorkingDirectory $runtime -WindowStyle Normal -PassThru `
        -RedirectStandardError (Join-Path $PSScriptRoot "qemu-$tag.err.log")
}
$python = (Get-Command python.exe).Source
$argsKd = '"{0}" "{1}"' -f (Join-Path $PSScriptRoot 'Run-QemuKd.py'), (Split-Path -Leaf $log)
if ($TraceDxgStart) { $argsKd += ' dxg-start' }
$debugger = Start-Process -FilePath $python -ArgumentList $argsKd -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
$client = [Net.Sockets.TcpClient]::new()
try {
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    do {
        try { $client.Connect('127.0.0.1', $qmpPort); break } catch {
            if ($vm.HasExited -or [DateTime]::UtcNow -ge $deadline) { throw }
            Start-Sleep -Milliseconds 500
        }
    } while ($true)
    $stream = $client.GetStream()
    $reader = [IO.StreamReader]::new($stream)
    $writer = [IO.StreamWriter]::new($stream)
    $writer.AutoFlush = $true
    function Read-Qmp {
        $read = $reader.ReadLineAsync()
        if (-not $read.Wait(9000) -or -not $read.Result) { throw 'QMP response timed out.' }
        $read.Result | ConvertFrom-Json
    }
    function Invoke-Qmp([string]$command) {
        $writer.WriteLine((@{ execute = $command } | ConvertTo-Json -Compress))
        do { $response = Read-Qmp } while ($response.event)
        if ($response.error) { throw $response.error.desc }
        $response.return
    }
    $hello = Read-Qmp
    if (-not $hello.QMP) { throw 'Unexpected QMP peer.' }
    Invoke-Qmp 'qmp_capabilities' | Out-Null
    Invoke-Qmp 'query-pci' | ConvertTo-Json -Depth 16 | Set-Content -LiteralPath (Join-Path $PSScriptRoot "qemu-pci-$tag.json")
    Invoke-Qmp 'cont' | Out-Null
    Write-Output "QEMU_PID=$($vm.Id) KD_SUPERVISOR_PID=$($debugger.Id) KD_LOG=$log"
} finally {
    $client.Dispose()
}
