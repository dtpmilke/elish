$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $kit='C:\Program Files (x86)\Windows Kits\10'
    $lab=Join-Path $PSScriptRoot 'extension-unsigned'
    $sys='render-only-arm64\out\ElishGpu0Lower.sys'
    $map=Get-Content 'render-only-arm64\out\ElishGpu0Lower.map' -Raw
    foreach ($symbol in 'ElishGpu0OptionalStartStatus','ElishGpu0Start','ElishProbeMmu1V1') {
        if ($map -notmatch "\s$symbol\s") {throw "Missing $symbol"}
    }
    New-Item -ItemType Directory -Force $lab | Out-Null
    foreach($item in Get-ChildItem -LiteralPath $lab -Force) {
        if($item.PSIsContainer -or $item.Name -notin 'ElishGpu0Extension.inf','ElishGpu0Lower.sys','ElishGpu0Extension.cat'){throw "Unexpected $item"}
    }
    foreach($path in 'ElishGpu0Extension.inf',$sys){
        Copy-Item -LiteralPath $path -Destination $lab -Force
        if((Get-FileHash $path).Hash -ne (Get-FileHash (Join-Path $lab (Split-Path $path -Leaf))).Hash){throw "Mismatch $path"}
    }
    $inf=Join-Path $lab 'ElishGpu0Extension.inf'
    foreach($flag in '/w','/h'){
        & "$kit\Tools\10.0.26100.0\x64\InfVerif.exe" $flag $inf
        if($LASTEXITCODE){throw "InfVerif $flag failed"}
        "PASS InfVerif $flag"
    }
    & "$kit\bin\10.0.26100.0\x86\Inf2Cat.exe" "/driver:$lab" /os:10_GE_ARM64 /uselocaltime
    if($LASTEXITCODE){throw 'Inf2Cat failed'}
    if(!(Test-Path "$lab\ElishGpu0Extension.cat")){throw 'Missing catalog'}
    python -B check-extension.py
    if($LASTEXITCODE){throw 'Extension test failed'}
    Get-ChildItem $lab -File | Get-FileHash | Format-List Path,Hash
} finally { Pop-Location }
