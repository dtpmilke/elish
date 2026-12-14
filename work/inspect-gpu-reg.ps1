$ErrorActionPreference = 'Continue'
$k = Get-Item 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
Write-Host "=== 0003 Values ==="
$k.GetValueNames() | ForEach-Object {
    $val = $k.GetValue($_)
    if ($_ -match 'Sleep|Ifpc|IFPC|Power|Hang|Timeout|Tdr|DDR|UBWC|Gmem|Perf|A6x|PDC|GMU') {
        Write-Host "$_ = $val"
    }
}

Write-Host "=== QCOM Registry Values ==="
Get-ChildItem 'HKLM:\SOFTWARE\QCOM' -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
    $sk = $_
    foreach ($vn in $sk.GetValueNames()) {
        Write-Host "$($sk.Name) \ $vn = $($sk.GetValue($vn))"
    }
}
