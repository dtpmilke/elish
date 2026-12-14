$ErrorActionPreference = 'Stop'
$root = 'C:\Games\Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)'
$expected = @(
    '377B2E03B2F0CA7CCE2DDFCBF9A8CF85711F7671CF3364653307F4D3206093FD',
    'BEA9F70D56D695F5C29AC23BFD999BCC0AD3561A5F2450C9C605BC6F173C9A44'
)
foreach ($disc in 1,2) {
    $files = @(Get-ChildItem -LiteralPath (Join-Path $root "Disc $disc") -File -Filter '*.bin')
    if ($files.Count -ne 1 -or (Get-FileHash -LiteralPath $files[0].FullName).Hash -ne $expected[$disc-1]) {
        throw "Disc $disc verification failed"
    }
    "DISC_${disc}_SHA256_OK"
}
$files = @(Get-ChildItem -LiteralPath $root -Recurse -File)
if ($files.Count -ne 8) { throw "Unexpected file count: $($files.Count)" }
"COPY_OK FILES=$($files.Count) PATH=$root"
