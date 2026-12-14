$out = powercfg /qh SCHEME_CURRENT SUB_PROCESSOR
$out | Out-File -FilePath 'C:\elish\sub_proc.txt' -Encoding UTF8
$epp = $out | Select-String -Pattern 'PERFEPP|Энергоэффектив|производительн|36687f9e' -Context 2,5
$epp | Format-List | Out-String | Write-Host
