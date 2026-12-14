$events = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-PnP'} -MaxEvents 50
foreach ($e in $events) {
    if ($e.Message -match 'ACPI' -or $e.Message -match 'SCSS' -or $e.Message -match '2521' -or $e.Message -match 'fail') {
        Write-Host "[$($e.TimeCreated)] ($($e.Id)) $($e.Message)"
    }
}
