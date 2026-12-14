# Runs on the tablet over SSH. Expect a fresh temporary NODEBUG boot.
$ErrorActionPreference = 'Stop'
$control = 'HKLM:\SYSTEM\CurrentControlSet'
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$gpuId = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$arm = 'C:\elish\gpu\gpu-arm.ps1'
$work = 'C:\elish\gpu'
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
function Get-GpuProblem {
    (Get-PnpDeviceProperty -InstanceId $gpuId -KeyName DEVPKEY_Device_ProblemCode).Data
}
function Measure-State {
    $os = Get-CimInstance Win32_OperatingSystem
    "TIME=$(Get-Date -Format o) BOOT=$($boot.ToString('o')) GPU_PROBLEM=$(Get-GpuProblem)"
    "MEMORY_PHYSICAL=$((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory) VISIBLE_KB=$($os.TotalVisibleMemorySize)"
    Get-WinEvent -FilterHashtable @{ LogName='System'; StartTime=$boot; Id=4101,1001,41,6008 } -ErrorAction SilentlyContinue |
        ForEach-Object { "EVENT=$($_.TimeCreated.ToString('o')) ID=$($_.Id) PROVIDER=$($_.ProviderName)" }
    Get-ChildItem 'C:\Windows\LiveKernelReports' -Filter '*.dmp' -Recurse -ErrorAction SilentlyContinue |
        Where-Object LastWriteTime -GE $boot | ForEach-Object { "DUMP=$($_.FullName)" }
}

$options = (Get-ItemProperty "$control\Control").SystemStartOptions
$driver = (Get-FileHash -Algorithm SHA1 $sys).Hash
$usbStart = (Get-ItemProperty "$control\Services\elishusb").Start
$usbFlags = (Get-ItemProperty "$control\Enum\ACPI\QCOM0597\0").ConfigFlags
$external = (Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY').DisableExternal
"BOOT_OPTIONS=$options DRIVER_SHA1=$driver ELISHUSB_START=$usbStart USB_CONFIG_FLAGS=$usbFlags DISABLE_EXTERNAL=$external"
if ($options -notmatch '\bNODEBUG\b' -or $driver -ne '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931' -or
    $usbStart -ne 4 -or $usbFlags -ne 1 -or $external -ne 4 -or (Get-GpuProblem) -ne 32 -or
    (Get-ItemProperty "$control\Services\QCDX").Start -ne 4 -or
    (Test-Path "$control\Services\QCDX\StartOverride") -or (Test-Path "$work\armed") -or
    (Test-Path "$work\gpu-ok") -or (Get-FileHash -Algorithm SHA1 $arm).Hash -ne '0917B8A8F89C24CF293355E5EE2F2D075D5EE31C') {
    throw 'Baseline gate failed before GPU arm'
}

Measure-State
$fw = & 'C:\Users\user\fw.ps1' | Out-String
$fw
if ($fw -notmatch '(?m)^SOID.*val=64 01 00 00\s*$' -or $fw -notmatch 'DM0H: True') {
    throw 'Firmware gate failed before GPU arm'
}

$armTime = Get-Date
"ARM_TIME=$($armTime.ToString('o'))"
try {
    & $arm
    if ((Get-GpuProblem) -ne 0) { throw 'GPU did not reach ProblemCode 0' }
    $log = "$work\d3d11-draw.log"
    # Round start offsets mirror the observed control within a few seconds.
    $offsets = @(47, 146, 179, 211)
    for ($index = 0; $index -lt $offsets.Count; $index++) {
        $delay = [Math]::Max(0, ($armTime.AddSeconds($offsets[$index]) - (Get-Date)).TotalSeconds)
        Start-Sleep -Seconds ([int]$delay)
        $started = Get-Date
        "ROUND=$($index + 1) START=$($started.ToString('o'))"
        & "$work\runexe.ps1"
        $deadline = (Get-Date).AddSeconds(28)
        do {
            Start-Sleep -Seconds 2
            $file = Get-Item $log -ErrorAction SilentlyContinue
            $lines = if ($file -and $file.LastWriteTime -ge $started) { Get-Content $log }
        } until (($lines -match '^EXITCODE=') -or (Get-Date) -ge $deadline)
        $lines
        if (-not ($lines -match '^EXITCODE=0$') -or @($lines -match 'Readback OK').Count -ne 8 -or
            -not ($lines -match '^Selected Qualcomm/Adreno candidate')) { throw 'D3D11 round failed or incomplete' }
    }
    $delay = [Math]::Max(0, ($armTime.AddSeconds(240) - (Get-Date)).TotalSeconds)
    Start-Sleep -Seconds ([int]$delay)
    Measure-State
    if ((Get-GpuProblem) -ne 0) { throw 'GPU left ProblemCode 0 during the test' }
    'CONTROL_PASS'
} finally {
    & $arm -Disarm
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\elish\pkg\autostart-prep.ps1' -Cancel
    if ($LASTEXITCODE -ne 0 -or (Test-Path "$work\armed")) { throw 'Disarm or flush not confirmed' }
    shutdown.exe /r /t 0
}
