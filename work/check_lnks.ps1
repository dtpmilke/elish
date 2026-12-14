$wsh = New-Object -ComObject WScript.Shell
Get-ChildItem "$env:USERPROFILE\Desktop\*.lnk" | ForEach-Object {
    $sc = $wsh.CreateShortcut($_.FullName)
    [PSCustomObject]@{
        Name = $_.Name
        TargetPath = $sc.TargetPath
        WorkingDirectory = $sc.WorkingDirectory
    }
} | Format-Table -AutoSize
