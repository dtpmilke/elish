# test_subpages.ps1
$pages = @('ms-settings:display', 'ms-settings:about', 'ms-settings:colors')
$results = [ordered]@{}

foreach ($pg in $pages) {
    Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    Start-Process $pg
    for ($i = 0; $i -lt 30; $i++) {
        $p = Get-Process SystemSettings -ErrorAction SilentlyContinue
        if ($p -and $p.MainWindowHandle -ne 0) { break }
        Start-Sleep -Milliseconds 100
    }
    $sw.Stop()
    $results[$pg] = "$($sw.ElapsedMilliseconds) ms"
    Stop-Process -Name SystemSettings -Force -ErrorAction SilentlyContinue
}

$results | ConvertTo-Json
