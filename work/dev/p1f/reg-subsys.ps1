foreach ($root in 'HKLM:\SYSTEM\CurrentControlSet\Services','HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI','HKLM:\SOFTWARE\QCOM','HKLM:\SYSTEM\CurrentControlSet\Control\Class') {
  Get-ChildItem -Path $root -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match 'SubsystemLoad|GFXSUC' -or $_.Name -match 'SubsystemLoad' } | ForEach-Object {
    $_.Name; try { (Get-ItemProperty -LiteralPath $_.PSPath).PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | ForEach-Object { '    ' + $_.Name + ' = ' + $_.Value } } catch {} } }
'done'
