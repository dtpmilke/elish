$ErrorActionPreference = 'Stop'
$control = 'HKLM:\SYSTEM\CurrentControlSet'
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$os = Get-CimInstance Win32_OperatingSystem
"TIME=$(Get-Date -Format o) BOOT=$($os.LastBootUpTime.ToString('o'))"
"BOOT_OPTIONS=$((Get-ItemProperty "$control\Control").SystemStartOptions)"
"QCDX_START=$((Get-ItemProperty "$control\Services\QCDX").Start)"
"QCDX_OVERRIDE=$(Test-Path "$control\Services\QCDX\StartOverride")"
"DRIVER_SHA1=$((Get-FileHash -Algorithm SHA1 $sys).Hash)"
"ARM_SHA1=$((Get-FileHash -Algorithm SHA1 'C:\elish\gpu\gpu-arm.ps1').Hash)"
"ARMED=$(Test-Path 'C:\elish\gpu\armed')"
"GPU_OK=$(Test-Path 'C:\elish\gpu\gpu-ok')"
"ELISHUSB_START=$((Get-ItemProperty "$control\Services\elishusb").Start)"
"USB_CONFIG_FLAGS=$((Get-ItemProperty "$control\Enum\ACPI\QCOM0597\0").ConfigFlags)"
"DISABLE_EXTERNAL=$((Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY').DisableExternal)"
Get-CimInstance Win32_PnPEntity | Where-Object PNPDeviceID -Like '*DEV_253A*' |
    ForEach-Object { "GPU=$($_.PNPDeviceID) STATUS=$($_.Status) PROBLEM=$($_.ConfigManagerErrorCode)" }
Get-ChildItem 'C:\Windows\LiveKernelReports' -Filter '*.dmp' -Recurse -ErrorAction SilentlyContinue |
    Where-Object LastWriteTime -GE $os.LastBootUpTime | ForEach-Object { "DUMP=$($_.FullName)" }
Get-WinEvent -FilterHashtable @{ LogName='System'; StartTime=$os.LastBootUpTime; Id=4101,1001,41,6008 } -ErrorAction SilentlyContinue |
    ForEach-Object { "EVENT=$($_.TimeCreated.ToString('o')) ID=$($_.Id) PROVIDER=$($_.ProviderName)" }
