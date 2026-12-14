param([ValidateSet('caps','gl','vk')][string]$Mode)
$ErrorActionPreference='Stop'
$root='C:\Games\GPU-validation-20261125'
$program="$root\furmark\furmark.exe"
$out="$root\furmark-$Mode"
New-Item -ItemType Directory $out | Out-Null
$rc='ERROR'
try {
    $hash=(Get-FileHash -LiteralPath $program).Hash
    if ($hash -ne 'CEEC38F1B96580CEDB0AE7D45FFD3AE420B8A8BBA2196AF3F0ABD727787CFB31') { throw 'FurMark executable hash mismatch' }
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'FurMark outside interactive console' }
    $base=@('--load-plugin-gpumon','0','--no-gpumon')
    $commands = if ($Mode -eq 'caps') { @('glinfo','vkinfo') } else { @($Mode) }
    foreach ($name in $commands) {
        $args = if ($Mode -eq 'caps') {
            $base + "--$name"
        } else {
            $base + @('--demo',"furmark-$Mode",'--width','640','--height','480','--msaa','1',
                    '--benchmark','--duration-ms','10000','--max-time','12','--no-score-box')
        }
        ($args -join ' ') | Set-Content -LiteralPath "$out\$name.command"
        $p = Start-Process -FilePath $program -ArgumentList $args -WorkingDirectory (Split-Path $program) -PassThru `
            -RedirectStandardOutput "$out\$name.stdout" -RedirectStandardError "$out\$name.stderr"
        [void]$p.Handle
        if (-not $p.WaitForExit(30000)) {
            Stop-Process -Id $p.Id
            'TIMEOUT' | Set-Content -LiteralPath "$out\$name.status"
        } else {
            "EXIT=$($p.ExitCode)" | Set-Content -LiteralPath "$out\$name.status"
        }
    }
    $rc='COMPLETE'
} catch { ($_ | Out-String) | Set-Content -LiteralPath "$out\error.txt" }
finally { $rc | Set-Content -LiteralPath "$out\result.done" }
