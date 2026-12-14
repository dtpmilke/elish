Write-Host "=== SEARCHING FOR PERF/SCALE SETTINGS IN SUB_PROCESSOR ==="
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerSettings\54533251-82be-4824-96c1-47b60b740d00' | ForEach-Object {
    $p = (Get-ItemProperty $_.PSPath -EA SilentlyContinue)
    $name = $p.FriendlyName
    $desc = $p.Description
    if ($name -match 'эффектив|производит|scale|ipc|silver|gold|масштаб|floor' -or $desc -match 'scale|ipc|silver|gold') {
        Write-Host "$($_.PSChildName) | $name"
    }
}

Write-Host "=== SEARCHING IN QCPEP & ELISHEPSS ==="
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss\Parameters' -EA SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power' -EA SilentlyContinue | Format-List
