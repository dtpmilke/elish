try {
    reg load HKLM\OFFLINE_SYSTEM C:\elish-pc\work\SYSTEM_HIVE
    Write-Host '--- Select ---'
    Get-ItemProperty 'HKLM:\OFFLINE_SYSTEM\Select'
    
    $cs = 'ControlSet001'
    Write-Host '--- PGCM ---'
    Get-ItemProperty "HKLM:\OFFLINE_SYSTEM\$cs\Enum\ACPI\QCOM251B\`2&daba3ff&0\Device Parameters\PGCM"
    
    Write-Host '--- SubsystemLoad ---'
    Get-ChildItem "HKLM:\OFFLINE_SYSTEM\$cs\Enum\ACPI\QCOM251B\`2&daba3ff&0\Device Parameters\SubsystemLoad" | ForEach-Object {
        $name = $_.PSChildName
        Write-Host "Subsystem: $name"
        Get-ItemProperty "HKLM:\OFFLINE_SYSTEM\$cs\Enum\ACPI\QCOM251B\`2&daba3ff&0\Device Parameters\SubsystemLoad\$name"
    }
    
    Write-Host '--- HWDRIPS ---'
    Get-ChildItem "HKLM:\OFFLINE_SYSTEM\$cs\Enum\ACPI\QCOM2519\`2&daba3ff&0\Device Parameters\HWDRIPS" | ForEach-Object {
        $name = $_.PSChildName
        Write-Host "HWDRIPS: $name"
        Get-ItemProperty "HKLM:\OFFLINE_SYSTEM\$cs\Enum\ACPI\QCOM2519\`2&daba3ff&0\Device Parameters\HWDRIPS\$name"
    }
} finally {
    [gc]::Collect()
    reg unload HKLM\OFFLINE_SYSTEM
}
