# runexe.ps1 - запуск codex-теста d3d11-draw-arm64.exe как одноразовой задачи планировщика (SYSTEM); stdout -> C:\elish\gpu\d3d11-draw.log, код возврата -> последняя строка
$tn = 'elish-d3d11draw'
$inner = 'C:\elish\gpu\runexe-inner.ps1'
Set-Content -Path $inner -Encoding ASCII -Value @'
Set-Location C:\elish\gpu
$o = & C:\elish\gpu\d3d11-draw-arm64.exe 2>&1
$code = $LASTEXITCODE
$o | Out-File -FilePath C:\elish\gpu\d3d11-draw.log -Encoding utf8
Add-Content -Path C:\elish\gpu\d3d11-draw.log -Value ("EXITCODE=" + $code)
'@
Remove-Item C:\elish\gpu\d3d11-draw.log -ErrorAction SilentlyContinue
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File $inner"
$pr = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
'task started ' + (Get-Date -f s)
