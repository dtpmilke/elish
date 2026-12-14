param(
    [Parameter(Mandatory=$true)]
    [string]$ScriptPath
)

$targetFile = Split-Path $ScriptPath -Leaf
$remotePath = "C:/elish/$targetFile"

# Copy to tablet
scp -i C:\elish-pc\secrets\elish_ed25519 -o StrictHostKeyChecking=no $ScriptPath "user@192.0.2.1:$remotePath"
if ($LASTEXITCODE -ne 0) {
    Write-Error "SCP failed"
    exit 1
}

# Run on tablet
ssh -i C:\elish-pc\secrets\elish_ed25519 -o StrictHostKeyChecking=no user@192.0.2.1 "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\$targetFile"
