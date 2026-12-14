$path = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$res = @{}
try {
    $fs = [System.IO.File]::Open($path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::ReadWrite)
    $res['CanOpenReadWrite'] = $true
    $fs.Close()
} catch {
    $res['CanOpenReadWrite'] = $_.Exception.Message
}

try {
    # Test if move file with MoveFileEx or Move-Item works
    # We can check handle sharing mode
    $res['Attributes'] = (Get-Item $path).Attributes.ToString()
} catch {
    $res['Attributes'] = $_.Exception.Message
}

$res | ConvertTo-Json | Set-Content 'C:\elish\test_lock.json'
