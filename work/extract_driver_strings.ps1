param([string]$FilePath)

if (-not (Test-Path $FilePath)) {
    Write-Error "File not found: $FilePath"
    exit 1
}

$bytes = [System.IO.File]::ReadAllBytes($FilePath)

# ASCII
$strAscii = [System.Text.Encoding]::ASCII.GetString($bytes)
$m1 = [regex]::Matches($strAscii, '[A-Za-z0-9_\\\.]{4,80}')

# Unicode
$strUni = [System.Text.Encoding]::Unicode.GetString($bytes)
$m2 = [regex]::Matches($strUni, '[A-Za-z0-9_\\\.]{4,80}')

$all = @()
$all += $m1 | ForEach-Object { $_.Value }
$all += $m2 | ForEach-Object { $_.Value }

$interesting = $all | Where-Object { 
    $_ -match 'Registry|QCOM|DxKMD|DisableDCVS|MinClamp|MaxClamp|PState|ForceActive|PowerCollapse|Preempt|Shader|UBWC' 
} | Select-Object -Unique

Write-Host "Found $($interesting.Count) registry/config strings in $FilePath"
$interesting | Select-Object -First 80 | Format-Table -AutoSize | Out-String | Write-Host
