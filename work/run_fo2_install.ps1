$ErrorActionPreference = 'Continue'
$exe = 'C:\Games\FO2_setup\setup_flatout_2_1.0_(26697).exe'
Write-Host "Starting InnoSetup silent install..."
$p = Start-Process -FilePath $exe -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/DIR="C:\Games\FlatOut 2"' -Wait -PassThru
Write-Host "Installer exit code: $($p.ExitCode)"
if (Test-Path 'C:\Games\FlatOut 2\FlatOut2.exe') {
    Write-Host "FlatOut2.exe FOUND!"
    $wsh = New-Object -ComObject WScript.Shell
    $sc = $wsh.CreateShortcut('C:\Users\user\Desktop\FlatOut 2.lnk')
    $sc.TargetPath = 'C:\Games\FlatOut 2\FlatOut2.exe'
    $sc.WorkingDirectory = 'C:\Games\FlatOut 2'
    $sc.Save()
    Write-Host "Created Desktop shortcut FlatOut 2.lnk"
    # Clean up 2.8 GB installer
    Remove-Item 'C:\Games\FO2_setup' -Recurse -Force -EA SilentlyContinue
    Write-Host "Cleaned up C:\Games\FO2_setup"
} else {
    Write-Host "WARNING: FlatOut2.exe not found in C:\Games\FlatOut 2"
    Get-ChildItem 'C:\Games\FlatOut 2' -EA SilentlyContinue | Select-Object Name, Length
}
