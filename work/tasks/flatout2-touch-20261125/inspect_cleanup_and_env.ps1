$ErrorActionPreference = 'Continue'
Write-Output "=== C:\Games sizes ==="
Get-ChildItem C:\Games -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.PSIsContainer) {
        $sz = (Get-ChildItem $_.FullName -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
        [PSCustomObject]@{ Name=$_.Name; Type='Dir'; SizeMB=[math]::Round($sz/1MB,1) }
    } else {
        [PSCustomObject]@{ Name=$_.Name; Type='File'; SizeMB=[math]::Round($_.Length/1MB,1) }
    }
} | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== C:\elish sizes ==="
Get-ChildItem C:\elish -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.PSIsContainer) {
        $sz = (Get-ChildItem $_.FullName -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
        [PSCustomObject]@{ Name=$_.Name; SizeMB=[math]::Round($sz/1MB,1) }
    } else {
        [PSCustomObject]@{ Name=$_.Name; Type='File'; SizeMB=[math]::Round($_.Length/1MB,1) }
    }
} | Format-Table -AutoSize | Out-String | Write-Output

Write-Output "=== Stores / Tools / OpenGL ICD / Runtimes ==="
Get-Command winget, curl.exe, aria2c -ErrorAction SilentlyContinue | Select-Object Name,Source | Format-Table -AutoSize | Out-String | Write-Output
Get-ChildItem 'C:\Program Files (x86)\Steam','C:\Program Files\Epic Games','C:\Program Files\EA Games' -ErrorAction SilentlyContinue | Select-Object FullName | Out-String | Write-Output
Get-AppxPackage *WindowsStore*,*Gaming*,*Xbox* -ErrorAction SilentlyContinue | Select-Object Name,Version | Format-Table -AutoSize | Out-String | Write-Output
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\OpenGLDrivers*' -ErrorAction SilentlyContinue | Out-String | Write-Output
Get-ChildItem 'C:\Windows\System32\*ogl*','C:\Windows\System32\*vulkan*','C:\Windows\SysWOW64\*ogl*' -ErrorAction SilentlyContinue | Select-Object Name,Length | Format-Table -AutoSize | Out-String | Write-Output
