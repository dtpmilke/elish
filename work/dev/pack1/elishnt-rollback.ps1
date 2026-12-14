$cmd = "$env:SystemRoot\Temp\elishnt_system.cmd"
if (Test-Path $cmd) {
  Remove-Item "$env:SystemRoot\Temp\elishnt_system.done" -ErrorAction SilentlyContinue
  $null = cmd /c "schtasks /create /tn elishnt_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" uninstall"" /f 2>&1"
  $null = cmd /c "schtasks /run /tn elishnt_setup 2>&1"
  $t0 = Get-Date; while (-not (Test-Path "$env:SystemRoot\Temp\elishnt_system.done") -and ((Get-Date) - $t0).TotalSeconds -lt 40) { Start-Sleep -Milliseconds 500 }
  $null = cmd /c "schtasks /delete /tn elishnt_setup /f 2>&1"
}
Remove-Item -Recurse -Force 'HKLM:\SYSTEM\CurrentControlSet\Services\elishnt' -ErrorAction SilentlyContinue
Rename-Item "$env:SystemRoot\System32\drivers\elishnt.sys" 'elishnt.sys.rolled' -ErrorAction SilentlyContinue
'rolled back; reboot'
