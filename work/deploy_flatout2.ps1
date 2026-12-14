$ErrorActionPreference = 'Stop'
$sshOpts = @("-o","BatchMode=yes","-o","ConnectTimeout=10","-o","HostKeyAlias=192.0.2.1","-o","UserKnownHostsFile=C:/elish-pc/secrets/known_hosts.elish","-i","C:/elish-pc/secrets/elish_ed25519")
$target = "user@192.0.2.1"

Write-Host "=== 1. Creating C:\Games\FO2_setup on tablet ==="
& ssh @sshOpts $target "mkdir C:\Games\FO2_setup 2>nul & exit /b 0"

Write-Host "=== 2. Copying FlatOut 2 GOG installer (2.78 GB) via SCP ==="
& scp @sshOpts "C:/Users/localuser/Downloads/FlatOut 2/setup_flatout_2_1.0_(26697).exe" "${target}:C:/Games/FO2_setup/"
& scp @sshOpts "C:/Users/localuser/Downloads/FlatOut 2/setup_flatout_2_1.0_(26697)-1.bin" "${target}:C:/Games/FO2_setup/"

Write-Host "=== 3. Running silent GOG install to C:\Games\FlatOut 2 ==="
$installScript = @'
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
'@
Set-Content -Path C:\elish-pc\work\run_fo2_install.ps1 -Value $installScript -Encoding UTF8
& powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\tools\remote-ps.ps1 -Address 192.0.2.1 -ScriptPath C:\elish-pc\work\run_fo2_install.ps1
