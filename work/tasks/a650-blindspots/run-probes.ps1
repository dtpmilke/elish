$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    foreach ($name in 'baseline','candidate') {
        $source = '../a650-v07/src'
        $options = @('-std=c11','-Wall','-Wextra','-Werror')
        if ($name -eq 'candidate') {
            $source = 'src'
            $options += '-DCHECK_CANDIDATE'
        }
        & clang @options probe.c "$source/a650_render.c" "$source/a650_gmu_fw.c" "$source/a6xx_hw.c" -o "probe-$name.exe"
        if ($LASTEXITCODE) { throw "compile failed $name" }
        & "./probe-$name.exe" | Tee-Object -FilePath "probe-$name.log"
        if ($LASTEXITCODE) { throw "changed result $name" }
    }
    if (Compare-Object (Get-Content probe-baseline.log) (Get-Content probe-candidate.log) -SyncWindow 0) {
        throw 'Non-HFI results differ'
    }
} finally {
    Pop-Location
}
