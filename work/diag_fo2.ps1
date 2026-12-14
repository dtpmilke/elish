Write-Output "=== WER Reports ==="
Get-ChildItem "C:\ProgramData\Microsoft\Windows\WER\ReportArchive","C:\ProgramData\Microsoft\Windows\WER\ReportQueue","C:\Users\user\AppData\Local\CrashDumps" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 10 Name,LastWriteTime,FullName | Format-Table -AutoSize

Write-Output "=== device.cfg (172 bytes) ==="
$b = [IO.File]::ReadAllBytes("C:\Games\FlatOut 2\Savegame\device.cfg")
Write-Output ("Len=" + $b.Length)
for ($i = 0; $i -lt $b.Length; $i += 4) {
    $v = [BitConverter]::ToInt32($b, $i)
    if ($v -ne 0 -or ($i -ge 116 -and $i -le 168)) {
        Write-Output ("off {0,3}: {1}" -f $i, $v)
    }
}

Write-Output "=== options.cfg ==="
Get-Content "C:\Games\FlatOut 2\Savegame\options.cfg" -ErrorAction SilentlyContinue
