$keys = @('0002', '0003')
$out = @{}
foreach ($k in $keys) {
    $p = "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\$k"
    $obj = Get-ItemProperty $p -EA SilentlyContinue
    $dict = @{}
    foreach ($prop in $obj.PSObject.Properties) {
        if ($prop.Name -notmatch '^PS') {
            $dict[$prop.Name] = $prop.Value
        }
    }
    $out[$k] = $dict
}
$out | ConvertTo-Json -Depth 4 | Set-Content 'C:\elish\class_details.json'
