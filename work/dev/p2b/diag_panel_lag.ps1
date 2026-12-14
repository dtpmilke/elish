'=== CPU & POWER ==='
Get-CimInstance Win32_Processor | Select-Object Name, CurrentClockSpeed, MaxClockSpeed, LoadPercentage | Format-Table -AutoSize
'=== SHELL & BRIGHTNESS ==='
Get-Process ShellHost, ShellExperienceHost, dwm, explorer, powershell -EA SilentlyContinue | Select-Object ProcessName, Id, @{N='CPU_s';E={[math]::Round($_.CPU,1)}}, @{N='MB';E={[math]::Round($_.WorkingSet64/1MB,0)}} | Format-Table -AutoSize
'=== BRIGHTNESS SCRIPT ==='
$t = Get-ScheduledTask -TaskName elish-brightness-sync -EA SilentlyContinue
if ($t) { $t.Actions | Select-Object Execute, Arguments | Format-List }
'=== GPU DXKMD KEYS ==='
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -EA SilentlyContinue | Format-List DDRHighestBankBit, UBWCEnable, GmemSize, PreventPowerCollapse, ForceActive
Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -EA SilentlyContinue | Format-List FlushTLBOnEverySubmit
