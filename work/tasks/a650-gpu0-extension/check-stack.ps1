# Build a separate offline stack from verified build outputs. No signing or PnP changes.
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $kit='C:\Program Files (x86)\Windows Kits\10'
    $infverif=Join-Path $kit 'Tools\10.0.26100.0\x64\InfVerif.exe'
    $inf2cat=Join-Path $kit 'bin\10.0.26100.0\x86\Inf2Cat.exe'
    $lab=Join-Path $PSScriptRoot 'gpu0-lab-unsigned'
    New-Item -ItemType Directory -Force $lab | Out-Null
    $root='render-only-arm64\package'
    $files=@('ElishA650Render.sys','a650_gmu.bin','a650_sqe.fw','LICENSE.qcom','NOTICE.txt')
    $inputs=@('ElishGpu0Lab.inf','render-only-arm64\out\ElishGpu0Lower.sys')
    $inputs+=@($files | ForEach-Object {Join-Path $root $_})
    $allow=@($inputs | ForEach-Object {Split-Path $_ -Leaf})+'ElishGpu0Lab.cat'
    foreach($item in Get-ChildItem -Force -LiteralPath $lab){
        if($item.Name -notin $allow -or $item.PSIsContainer){throw "Unexpected file $item"}
    }
    foreach($path in $inputs){
        Copy-Item -LiteralPath $path -Destination $lab -Force
        $copy=Join-Path $lab (Split-Path $path -Leaf)
        if((Get-FileHash $copy).Hash -ne (Get-FileHash $path).Hash){throw "Copy mismatch $copy"}
    }
    foreach($flag in '/w','/h'){
        & $infverif $flag (Join-Path $lab 'ElishGpu0Lab.inf')
        if($LASTEXITCODE){throw "InfVerif $flag failed"}
        "PASS InfVerif $flag"
    }
    & $inf2cat "/driver:$lab" /os:10_GE_ARM64 /uselocaltime /verbose
    if($LASTEXITCODE){throw 'Inf2Cat failed'}
    python -B check-stack.py
    if($LASTEXITCODE){throw 'Package topology failed'}
    Get-FileHash -Algorithm SHA256 (Join-Path $lab '*.sys'),(Join-Path $lab '*.cat'),(Join-Path $lab '*.inf') | Format-List Path,Hash
} finally { Pop-Location }
