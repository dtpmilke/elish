$ErrorActionPreference = 'Continue'
$out = New-Object System.Collections.Generic.List[string]
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$before = (Get-ItemProperty $k -ErrorAction SilentlyContinue).Start
$out.Add("Start before = $before")
try {
    Set-ItemProperty -Path $k -Name Start -Value 3 -Type DWord -ErrorAction Stop
    $out.Add("Start set to 3: OK")
} catch {
    $out.Add("Set-ItemProperty FAILED: " + $_.Exception.Message)
}
$after = (Get-ItemProperty $k -ErrorAction SilentlyContinue).Start
$out.Add("Start after = $after")
$out.Add("whoami = " + [Security.Principal.WindowsIdentity]::GetCurrent().Name)
$out | Out-File -FilePath 'C:\elish\pkg\start3.txt' -Encoding UTF8
Write-Output 'ok'
