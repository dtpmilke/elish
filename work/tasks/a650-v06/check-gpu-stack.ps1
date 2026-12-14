$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {throw 'Wrong host'}
"BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))"
$base=Join-Path $env:windir 'System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
foreach ($name in 'qcdx8250.inf','qcdx8250.cat','qcdxkm8250.sys','qcdxkmsuc8250.mbn','qcdxkmsuc8280.mbn') {
    $path=Join-Path $base $name
    if(Test-Path -LiteralPath $path) { "$name=$((Get-FileHash -LiteralPath $path).Hash)" } else { "Missing $name" }
}
$gfx=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters\SubsystemLoad\GFXSUC'
foreach($field in 'MemoryReservation','MemoryAlignment','MemoryAddress'){
    if($null -ne $gfx.$field){'GFXSUC {0}=0x{1:X8}' -f $field,$gfx.$field}
}
$pep=Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters'
foreach($field in 'DisableBwMonBusDCVS','DisableCCI','DisableCPUVdd','EnableBCL','EnableLTVR'){
    "QCPEP $field=$($pep.$field)"
}
