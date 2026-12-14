$path = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$testFile = "$path\test_write.tmp"
$canCreate = $false
try {
    [System.IO.File]::WriteAllText($testFile, "test")
    $canCreate = $true
    Remove-Item $testFile -Force
} catch {
    $canCreate = $_.Exception.Message
}

@{
    DriverStorePath = $path
    CanWriteDirectly = $canCreate
    AclOwner = (Get-Acl $path).Owner
} | ConvertTo-Json | Set-Content 'C:\elish\test_perm.json'
