Write-Host "Running chkntfs /x c:..."
cmd.exe /c "chkntfs /x c:"
$be = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name 'BootExecute' -ErrorAction SilentlyContinue
[PSCustomObject]@{
    BootExecute = $be.BootExecute
} | ConvertTo-Json
