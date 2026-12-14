Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | 
    Select-Object ProcessId, CommandLine | 
    ForEach-Object {
        $type = "browser (main)"
        if ($_.CommandLine -match '--type=([^\s]+)') {
            $type = $matches[1]
        }
        [PSCustomObject]@{
            PID = $_.ProcessId
            Type = $type
            CommandLine = ($_.CommandLine.Substring(0, [math]::Min(120, $_.CommandLine.Length)))
        }
    } | Format-Table -AutoSize | Out-String | Write-Host
