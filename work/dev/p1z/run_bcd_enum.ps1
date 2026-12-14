$tn = "elish-bcd-enum"
$outf = "C:\elish\gpu\bcd_enum.txt"
$cmd = "cmd.exe /c bcdedit.exe /store S:\EFI\Microsoft\Boot\BCD /enum all /v > $outf 2>&1"
$act = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c bcdedit.exe /store S:\EFI\Microsoft\Boot\BCD /enum all /v > $outf 2>&1"
$pr = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue

if (Test-Path $outf) {
    Get-Content $outf
} else {
    Write-Output "Output file not found"
}
