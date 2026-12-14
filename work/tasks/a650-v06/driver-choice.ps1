$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {throw 'Wrong host'}
$os=Get-CimInstance Win32_OperatingSystem
"BOOT=$($os.LastBootUpTime.ToString('o')) BUILD=$($os.BuildNumber)"
$gpu=Get-PnpDevice | Where-Object InstanceId -like 'ACPI\VEN_QCOM&DEV_253A*'
foreach($d in $gpu){
    "NODE=$($d.InstanceId) PRESENT=$($d.Present) STATUS=$($d.Status) PROBLEM=$($d.Problem)"
    if ($d.Present) {
        & pnputil.exe /enum-devices /instanceid $d.InstanceId /drivers /resources /deviceids
        "PNPUTIL=$LASTEXITCODE"
    }
}
$log=Join-Path $env:windir 'INF\setupapi.dev.log'
if(Test-Path $log){
    Select-String -LiteralPath $log -Pattern '(^>>>.*DEV_253A|qcdx8250\.inf|qcdxkm8250\.sys|DEV_253A.*REV_0D1E)' |
      Select-Object -Last 25 | ForEach-Object {"SETUP $($_.LineNumber) $($_.Line.Trim())"}
}
