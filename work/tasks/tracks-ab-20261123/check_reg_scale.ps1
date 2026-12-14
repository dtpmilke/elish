Write-Host "=== SEARCH REGISTRY FOR SilverPerfScale ==="
$paths = @(
    'HKLM:\SYSTEM\CurrentControlSet\Control\Power',
    'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep',
    'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss',
    'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens'
)
foreach ($p in $paths) {
    if (Test-Path $p) {
        Get-ChildItem $p -Recurse -EA SilentlyContinue | ForEach-Object {
            $props = Get-ItemProperty $_.PSPath -EA SilentlyContinue
            foreach ($prop in $props.PSObject.Properties) {
                if ($prop.Name -match 'Scale|Silver|Perf|IPC') {
                    Write-Host "$($_.PSPath) -> $($prop.Name) = $($prop.Value)"
                }
            }
        }
    }
}
