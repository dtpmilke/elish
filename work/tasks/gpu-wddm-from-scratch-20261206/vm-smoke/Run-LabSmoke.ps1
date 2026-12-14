#Requires -Version 5.1
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$vmId = [guid]'bb6c83f2-2bc3-40c9-ae8a-38285e3e5e70'
$vm = Get-VM -Id $vmId
if ($vm.Name -ne 'Elish-A6xx-Smoke-x64' -or $vm.State -ne 'Running') {
    throw 'The dedicated VM must be running.'
}
$probe = Join-Path $PSScriptRoot 'Invoke-GuestSmoke.ps1'
$tag = Get-Date -Format 'yyyyMMdd-HHmmss'
$kdLog = Join-Path $PSScriptRoot "kd-guest-$tag.log"
$progress = Join-Path $PSScriptRoot "lab-$tag.log"
Start-Transcript -Path $progress -NoClobber | Out-Null

function Open-GuestSession {
    param([PSCredential]$Credential, [int]$TimeoutSeconds)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        try { return New-PSSession -VMId $vmId -Credential $Credential -ErrorAction Stop }
        catch {
            if ((Get-Date) -ge $deadline) { throw }
            Start-Sleep -Seconds 4
        }
    } while ($true)
}

try {
    $session = $null
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        Write-Host "AWAITING_GUEST_CREDENTIAL attempt=$attempt"
        $cred = Get-Credential -Message 'Use the full GUEST COMPUTER\USER name shown by whoami INSIDE the VM.'
        if (-not $cred) { throw 'Guest credential dialog was cancelled.' }
        try {
            $session = Open-GuestSession -Credential $cred -TimeoutSeconds 0
            break
        } catch {
            Write-Host "GUEST_CONNECT_FAILED $($_.Exception.Message)"
            if ($attempt -eq 3) { throw }
        }
    }
    try {
        Invoke-Command -Session $session -ScriptBlock {
            $os = Get-CimInstance Win32_OperatingSystem
            $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
            if ($os.BuildNumber -ne '26100' -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or
                -not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
                throw 'Guest must be Windows x64 26100 with a local administrator.'
            }
            Write-Host "GUEST_READY build=$($os.BuildNumber) computer=$env:COMPUTERNAME"
        }
    } finally { Remove-PSSession $session }

    if (-not (Get-VMSnapshot -VM $vm -Name 'Before-A6xx-test' -ErrorAction SilentlyContinue)) {
        Stop-VM -VM $vm
        & $probe -Phase DebugFirmware
    }
    $session = Open-GuestSession -Credential $cred -TimeoutSeconds 180
    $ready = Invoke-Command -Session $session -ScriptBlock {
        Test-Path 'C:\ElishA6xxSmoke\LabSigner.cer'
    }
    Remove-PSSession $session
    if (-not $ready) { & $probe -Phase Prepare -GuestCredential $cred }

    $kd = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\Debuggers\x64\kd.exe'
    $kdInit = Join-Path $PSScriptRoot 'guest-kd-init.kd'
    $kdArgs = '-n -d -k com:pipe,port=\\.\pipe\ElishA6xxSmoke,resets=0,reconnect -logou "{0}" -cf "{1}"' -f $kdLog,$kdInit
    $debugger = Start-Process -FilePath $kd -ArgumentList $kdArgs -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru
    Write-Host "KD_PID=$($debugger.Id)"
    Stop-VM -VM $vm
    Start-VM -VM $vm

    $deadline = (Get-Date).AddMinutes(3)
    do {
        if ($debugger.HasExited) { throw 'The dedicated KD process exited. Check the KD log.' }
        if ((Test-Path -LiteralPath $kdLog) -and
            (Select-String -LiteralPath $kdLog -Pattern '^ELISH_VM_KD_ARMED\s*$' -Quiet)) { break }
        if ((Get-Date) -ge $deadline) { throw 'The guest KD trace was not armed. Driver installation was skipped.' }
        Start-Sleep -Seconds 3
    } while ($true)
    Write-Host 'KD_ARMED_STARTING_PNP'
    $session = Open-GuestSession -Credential $cred -TimeoutSeconds 150
    Remove-PSSession $session
    & $probe -Phase Probe -GuestCredential $cred
    Write-Host 'GUEST_PROBE_FINISHED'
} catch {
    Write-Host "LAB_ERROR=$($_.Exception.Message)"
    throw
} finally {
    Stop-Transcript | Out-Null
}
